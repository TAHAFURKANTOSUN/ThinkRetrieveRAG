# GLM Answer Verifier Katmanı

## 1. Mevcut mimari analizi

Kodu okuduğumda bulduğum gerçek durum:

| Katman | Nerede | Dosya | Durum |
|---|---|---|---|
| Embedding | Local (CUDA) | `app/embeddings/mursit.py` | `newmindai/Mursit-Large`, 1024 boyut, normalize |
| Vector store | Local Docker | `app/opensearch/client.py` | OpenSearch, `knn_vector` + HNSW/cosinesimil |
| Retrieval | Local | `app/retrieval.py` | **Saf kNN** (`candidate_k=20`) + `chunk_type: child` filtresi |
| Reranker | Kaggle GPU | `app/reranker_client.py` | `bge-reranker-v2-m3`, ngrok `/rerank` |
| Parent fetch | Local | `app/retrieval.py` | `terms` sorgusu, rerank sırası korunuyor |
| Generation | Kaggle GPU | `app/t1_client_streaming.py` | Trendyol T1 8B, SSE |
| Orchestration | Local | `app/main.py` | `prepare_query()` → `chat_with_t1()` |

### Şemanla uyuşmayan tek nokta

Verdiğin mimaride **"Hybrid Search (Vector + BM25)"** yazıyor. Kodda BM25 yok — `retrieval.py:66-108` sadece `knn` sorgusu içeriyor, `match` / `multi_match` / `should` hiç geçmiyor.

Talimatın "hybrid search yapısını değiştirme" olduğu için **dokunmadım**. Ama bilmen gerek: şu an hybrid değil, saf dense retrieval. Ayrı bir iş olarak eklenebilir.

---

## 2. Değişen dosyalar

### Yeni

| Dosya | Sorumluluk |
|---|---|
| `app/glm_client.py` | Sadece HTTP. OpenAI uyumlu `/chat/completions`, retry, timeout, JSON ayıklama. Exception fırlatmaz. |
| `app/verifier.py` | Judge prompt'u, şema normalizasyonu, karar mantığı, T1 revizyon prompt'u. |
| `tests/mock_glm.py` | GPU'suz test için sahte GLM servisi. |
| `tests/test_verifier.py` | 59 assertion. |
| `tests/curl_tests.sh` | Manuel curl senaryoları. |

### Değişen

| Dosya | Değişiklik |
|---|---|
| `app/main.py` | `verify_and_finalize()` + `public_verification()` eklendi; `prepare_query()` artık `context` de döndürüyor; `/api/v1/verifier/health` eklendi; SSE'ye `verification` / `replace` olayları eklendi. |
| `.env.example` | GLM blokları. |
| `frontend/app.js`, `frontend/style.css` | Verdict rozeti. |

### Dokunulmayan

`retrieval.py` · `reranker_client.py` · `embeddings/mursit.py` · `opensearch/*` · `documents/*` · `chunking/aware.py` · `t1_client_streaming.py`

`retrieve()`, `rerank()`, `build_context()`, `build_sources()`, `chat_with_t1()`, `prepare_query()`, `chat()` — hepsi eski isimleriyle duruyor.

---

## 3. Yeni mimari

```
User Query
    ↓
Mursit-Large (local CUDA)
    ↓
OpenSearch kNN — candidate_k=20
    ↓
BGE Reranker (Kaggle/ngrok) — top_k=5
    ↓
Parent Retrieval (rerank sırası korunur)
    ↓
build_context() — MAX_PARENTS / MAX_CONTEXT_CHARS
    ↓
T1 (Kaggle/ngrok) ──────────────► DRAFT ANSWER
                                       ↓
                              GLM VERIFIER (judge)
                                       ↓
              ┌────────────┬───────────┴───────────┐
            PASS      NEED_REVISION               FAIL
              │            │                        │
              │            ▼                        ▼
              │      T1 REVISION            "Belgelerde yeterli
              │      (GLM feedback ile)      bilgi yok"
              │            ↓
              │      GLM FINAL VERIFY
              │            ↓
              └────────► FINAL ANSWER
                       (max 1 revizyon)
```

GLM **retrieval'dan önce çalışmıyor**, embedding veya reranker görevi yok. Sadece son katman.

---

## 4. Option B — neden ve nasıl

Spec'te istediğin gibi **Option B** uygulandı: GLM sadece judge, düzeltmeyi T1 yapıyor.

`verifier.build_revision_messages()` T1'e şunları veriyor: orijinal context, soru, önceki cevap, tespit edilen sorunlar, desteklenmeyen iddialar, gerekçe. T1 cevabı yeniden yazıyor, GLM bir kez daha doğruluyor, orada duruyor.

Tek istisna: **FAIL** durumunda GLM'in `corrected_answer` alanı kullanılıyor — ama bu bir cevap değil, "belgelerde bilgi yok" mesajı. `JUDGE_ONLY_NOTE` prompt'u GLM'e diğer durumlarda `corrected_answer`'ı `null` bırakmasını söylüyor.

`MAX_REVISIONS=1` sabit sınır. Revizyon sonrası verdict yine kötüyse ikinci tur **yapılmıyor** — sonsuz döngü imkânsız.

---

## 5. Şema garantisi

GLM bozuk JSON dönerse sistem çökmemeli. `normalize_verification()` her çıktıyı garanti şemaya oturtuyor:

| Girdi | Çıktı |
|---|---|
| `"verdict": "pass"` | `"PASS"` |
| `"grounded": "true"` / `1` | `True` |
| `"confidence": "0.87"` | `0.87` |
| `"confidence": 5` / `-3` | `1.0` / `0.0` |
| `"confidence": "abc"` / yok | `None` — eşik uygulanmaz |
| `"unsupported_claims": "tek iddia"` | `["tek iddia"]` |
| `"verdict": "belki"` | bayraklardan çıkarım |

İki tutarlılık kuralı:

- `PASS` + `hallucination=true` → `NEED_REVISION`
- `PASS` + `confidence < MIN_PASS_CONFIDENCE` → `NEED_REVISION`

---

## 6. Hata toleransı

| Durum | `verifier_status` | Davranış |
|---|---|---|
| Normal | `ok` | verdict uygulanır |
| `VERIFIER_ENABLED=false` | `disabled` | T1 cevabı aynen |
| URL/model yok | `not_configured` | T1 cevabı aynen |
| Timeout | `unavailable` | T1 cevabı aynen |
| HTTP 5xx | `unavailable` | T1 cevabı aynen |
| Bozuk JSON | `invalid_json` | T1 cevabı aynen |
| T1 revizyonu başarısız | `ok` + `revision_error` | taslak korunur |

`decide()` `ok` dışındaki her statüde `"accept"` döndürüyor — yani **GLM yoksa sistem GLM eklenmeden önceki gibi davranıyor.**

Bir de: `response_format` desteklemeyen servis 400 dönerse JSON mode otomatik kapanıp aynı istek tekrarlanıyor (retry kotasını harcamadan).

---

## 7. API

Mevcut response şekli korundu, sadece `verification` eklendi:

```json
{
  "answer": "...",
  "sources": [...],
  "verification": {"verdict": "PASS", "grounded": true, "confidence": 0.94}
}
```

`DEBUG_RAG=true` → tüm alanlar (`unsupported_claims`, `reason`, `latency_seconds`, revizyon durumunda `draft_answer`).

GLM yoksa → `{"verifier_status": "unavailable"}`.

Yeni endpoint: `GET /api/v1/verifier/health` (`?probe=true` gerçek istek atar). API key hiçbir zaman dönmüyor.

SSE'ye eklenen olaylar: `verification`, `replace`.

---

## 8. Test sonuçları

```
tests/test_verifier.py    59 assertion, 59 geçti
uçtan uca pipeline        5 senaryo, hepsi geçti
frontend (Playwright)     3 rozet doğrulandı
```

Test sırasında bulduğum ve düzelttiğim iki gerçek hata:

1. `response_format` geri düşümü retry kotasını tüketiyordu — `GLM_RETRIES=0` iken geri düşüm sonrası hiç istek atılmıyordu.
2. `confidence` alanı eksikse `0.0` sayılıp her cevap `NEED_REVISION`'a düşüyordu. Artık `None` = "bilinmiyor", eşik uygulanmıyor.

---

## 8b. Reasoning modelleri (onemli)

Judge olarak bir reasoning modeli (GLM-4.5/4.6/5.x, o1 tarzi)
kullaniyorsan `max_tokens` **dusunme token'larini da kapsar.**

GLM-5.2 ile olculen gercek degerler:

| | trivial istek | gercek judge prompt'u |
|---|---|---|
| prompt karakter | 30 | 11.726 |
| prompt_tokens | 22 | 4.320 |
| reasoning_tokens | 147 | 349 |
| completion_tokens | 151 | 594 |
| sure | 1.1 sn | 4.4 sn |

`GLM_MAX_TOKENS=1024` bu is icin sinirda. Butce dusunmeye
giderse `content` bos gelir, `finish_reason="length"` olur ve
katman `verifier_status="truncated"` doner (RAG cokmez, T1
cevabi kullanilir).

Iki cozum:

```bash
GLM_MAX_TOKENS=4096                                  # pay birak
GLM_EXTRA_BODY={"thinking": {"type": "disabled"}}    # dusunmeyi kapat
```

Ikincisi tercih edilir: judge zaten yapisal karar veriyor,
reasoning'e ihtiyaci yok. Hangi ayarin gateway'inde calistigini
`python tools/check_glm.py` 8. adimi soyluyor.

## 9. Kurulum

```bash
# .env
GLM_API_URL=https://api.z.ai/api/paas/v4
GLM_API_KEY=<key>
GLM_MODEL=glm-4.6
VERIFIER_ENABLED=true
DEBUG_RAG=true          # önce açık dene

# GPU'suz test
python -m uvicorn tests.mock_glm:app --port 9100
python -m tests.test_verifier

# gerçek sistem
uvicorn app.main:app --port 8080
bash tests/curl_tests.sh
```

Log akışı:

```
[RETRIEVAL] candidates=20
[RERANK] selected=5 parents=4
[T1] draft generated
[GLM] verification started
[GLM] verdict=NEED_REVISION confidence=0.91 grounded=False hallucination=True
[GLM] revision requested
[T1] revision generated
[GLM] final verification=PASS
```
