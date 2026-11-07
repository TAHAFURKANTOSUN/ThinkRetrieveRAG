# rag-system — kod incelemesi

Tarih: 14 Ağustos 2026 · Kapsam: `app/`, `frontend/`, `create_index.py`, `.env.example`, `docker-compose.yml`

Bulgular ciddiyet sırasına göre. Her biri için dosya, satır ve uygulanacak yama var.

---

## 🔴 1. `main.py` yanlış T1 client'ını import ediyor — streaming hiç kullanılmıyor

**`app/main.py:7`**

```python
from app.t1_client import chat_with_t1
```

`t1_client_streaming.py` dosyasına yazılan her şey — SSE, keep-alive, retry, `T1_STREAM`, `T1_THINKING`, tunnel hata açıklamaları — **ölü kod**. `/api/v1/chat` hâlâ eski `t1_client.py`'yi kullanıyor ve o dosya:

- `stream` alanını **hiç göndermiyor** → notebook non-stream dalına düşüyor
- `thinking` alanını **hiç göndermiyor** → notebook varsayılanı (`False`) kurtarıyor, ama kontrol sende değil
- `max_tokens=1024` sabit → `.env`'deki `T1_MAX_TOKENS=768` yok sayılıyor
- `timeout=180` tek değer → connect ve read aynı, retry yok
- `T1_API_URL` yoksa `AttributeError: 'NoneType' object has no attribute 'rstrip'`

Cloudflare'de aldığın 524'ün asıl sebebi büyük ihtimalle buydu: notebook streaming'i destekliyordu ama uygulama hiç istemiyordu.

**Yama:**

```python
# app/main.py:7
from app.t1_client_streaming import chat_with_t1, T1Error
```

ve `main.py:256`'daki çağrıdan `max_tokens=1024`'ü kaldır (`.env` yönetsin):

```python
    t1_result = chat_with_t1(
        messages=[...],
        temperature=0.2,
    )
```

`app/t1_client.py`'yi sil ya da `_legacy_t1_client.py` olarak yeniden adlandır ki bir daha yanlışlıkla import edilmesin.

---

## 🔴 2. `retrieval.py` `top_k` parametresini yok sayıyor

**`app/retrieval.py:25-29` ve `122-126`**

```python
def retrieve(query, top_k=5, candidate_k=20):
    ...
    child_hits = rerank(query=query, hits=child_hits, top_k=5)   # ← sabit 5
```

`main.py` `request.top_k`'yı iletiyor, `test_retrieval.py` da öyle — ikisi de hiçbir şey yapmıyor. API'de `top_k: 20` göndersen bile 5 alıyorsun.

**Yama:**

```python
    child_hits = rerank(query=query, hits=child_hits, top_k=top_k)
```

---

## 🔴 3. Rerank sıralaması parent'lara taşınmıyor

**`app/retrieval.py:165-228`**

Reranker child'ları skora göre sıralıyor, sen `parent_ids`'i o sırayla topluyorsun — ama sonra OpenSearch'e `terms` filtresi atıyorsun. `terms` bir **filter**; tüm dokümanlar constant score alıyor, dönüş sırası Lucene doc-id sırası, yani pratikte rastgele.

Sonuç: `main.py:84 build_context()` `[KAYNAK 1]`'i en alakalı parent'a değil, index'e ilk giren parent'a veriyor. LLM'e verdiğin bağlamın başı, en alakasız parça olabiliyor. Bu, cevap kalitesini doğrudan düşürür — modeller bağlamın başına ve sonuna daha çok ağırlık verir.

**Yama** (`parents` listesini oluşturduktan sonra):

```python
        by_id = {
            hit["_source"]["chunk_id"]: hit["_source"]
            for hit in parent_response["hits"]["hits"]
        }

        # rerank sirasini koru
        parents = [
            by_id[parent_id]
            for parent_id in parent_ids
            if parent_id in by_id
        ]
```

---

## 🟠 4. `reranker_client.py` import sırasına bağımlı ve `.env.example`'da tanımsız

**`app/reranker_client.py:5`**

```python
RERANKER_URL = os.environ["RERANKER_URL"]
```

- Modül seviyesinde, `load_dotenv()` çağırmadan okuyor. Şu an çalışıyor çünkü `retrieval.py` önce `app.embeddings.mursit`'i import ediyor ve **o dosya** `load_dotenv()` yapıyor (`mursit.py:7`). Yani yan etkiye bağlı bir tesadüf. `retrieval.py`'deki import sırası değişirse veya biri `reranker_client`'ı tek başına import ederse `KeyError: 'RERANKER_URL'`.
- `.env.example`'da **yok**. Repoyu klonlayan biri `cp .env.example .env` yapıp doğrudan çakılıyor.
- Hata mesajı da yok — çıplak `KeyError`.

**Yama:**

```python
import os
import requests
from dotenv import load_dotenv

load_dotenv()

RERANKER_URL = os.getenv("RERANKER_URL", "").strip()
RERANKER_API_KEY = os.getenv("RERANKER_API_KEY", "")
RERANKER_TIMEOUT = float(os.getenv("RERANKER_TIMEOUT", "120"))


def rerank(query, hits, top_k=5):

    if not hits:
        return []

    if not RERANKER_URL:
        # reranker yoksa sistemi komple durdurma, vektor sirasiyla devam et
        print("UYARI: RERANKER_URL tanimli degil, rerank atlaniyor.")
        return hits[:top_k]

    headers = {"ngrok-skip-browser-warning": "true"}

    if RERANKER_API_KEY:
        headers["Authorization"] = f"Bearer {RERANKER_API_KEY}"

    try:
        response = requests.post(
            RERANKER_URL,
            headers=headers,
            json={
                "query": query,
                "documents": [h["_source"].get("text", "") for h in hits],
                "top_k": top_k,
            },
            timeout=RERANKER_TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()

    except requests.RequestException as exc:
        print("Reranker hatasi, vektor sirasi kullaniliyor:", repr(exc))
        return hits[:top_k]

    ranked = []

    for result in data["results"]:
        hit = dict(hits[result["index"]])
        hit["_rerank_score"] = result["score"]
        ranked.append(hit)

    return ranked
```

`Authorization` header'ı gerekli çünkü yeni notebook'ta `/rerank` proxy'si artık Bearer key istiyor (eskiden tünel üzerinden **herkese açıktı**).

---

## 🟠 5. Upload endpoint'i event loop'u bloklıyor

**`app/main.py:354`**

```python
async def upload_document(file: UploadFile = File(...)):
    ...
    result = document_service.process_document(...)   # senkron, GPU'da embedding
```

`async def` içinde senkron bir işi `await` etmeden çağırıyorsun. FastAPI bunu threadpool'a atmıyor — doğrudan event loop'ta çalıştırıyor. 200 sayfalık bir PDF yüklerken **tüm sunucu** donuyor: `/health` cevap vermiyor, `/api/v1/chat` sıraya giriyor, frontend'in polling'i timeout alıyor.

**Yama:** `async` kelimesini kaldır. FastAPI senkron endpoint'leri otomatik olarak threadpool'da çalıştırır.

```python
@app.post("/api/v1/documents/upload")
def upload_document(file: UploadFile = File(...)):
```

(`shutil.copyfileobj(file.file, buffer)` zaten senkron API kullanıyor, uyumlu.)

---

## 🟠 6. Index'lenen doküman anında aranamıyor

**`app/opensearch/documents.py:27`**

`client.index(...)` çağrısında `refresh` yok. OpenSearch varsayılan refresh aralığı **1 saniye**, ama bulk yük altında gecikebiliyor. Kullanıcı belgeyi yükleyip hemen soru sorduğunda "bu soruyu cevaplayacak yeterli bilgi bulunamadı" alıyor.

**Yama:** `service.py:189`'da indeksleme bittikten sonra bir kez refresh at:

```python
from app.opensearch.client import get_client, OPENSEARCH_INDEX
...
        get_client().indices.refresh(index=OPENSEARCH_INDEX)

        print(f"[{document_id}] Indexing complete.")
```

Her doküman için `refresh=True` verme — segment patlaması yapar.

---

## 🟡 7. Chunk'lar tek tek index'leniyor

**`app/documents/service.py:113-183`**

Her parent ve her child için ayrı bir HTTP isteği. 200 sayfalık bir belge kolayca 1500+ chunk çıkarır → 1500 round-trip. `opensearchpy.helpers.bulk` ile bu 3-4 istek olur, indeksleme süresi ~10x düşer.

```python
from opensearchpy.helpers import bulk

actions = []

for child, embedding in zip(children, embeddings):
    child["file_type"] = Path(original_name).suffix.lower()
    child["file_size"] = file_size
    actions.append({
        "_index": OPENSEARCH_INDEX,
        "_id": child["chunk_id"],
        "_source": {**child, "embedding": embedding.tolist()},
    })

bulk(get_client(), actions, chunk_size=200, request_timeout=120)
```

---

## 🟡 8. `create_index.py` — üç ayrı sorun

**`app/create_index.py`**

1. **`load_dotenv()` yok** ama `os.environ["MURSIT_DIMENSION"]` okuyor (satır 8-10). `.env.example`'da da yok. Script doğrudan `KeyError` ile ölüyor.
2. **Koşulsuz index siler** (satır 33-41). Import edildiği anda tüm veriyi uçuruyor, onay sormuyor. `python -c "import app.create_index"` gibi bir kaza pahalıya patlıyor.
3. **`knn_vector` mapping'i eksik** (satır 124-130): `space_type` ve `method` verilmemiş, varsayılan `l2`. `mursit.py` `normalize_embeddings=True` ile normalize edilmiş vektör üretiyor; normalize vektörlerde L2 sıralaması kosinüs ile monoton uyumlu olduğu için sonuç *yanlış çıkmıyor*, ama skorlar kosinüs değil ve normalizasyonu kapattığın gün sessizce bozulur.

**Yama:**

```python
import os
import sys

from dotenv import load_dotenv

from app.opensearch.client import get_client, OPENSEARCH_INDEX

load_dotenv()

DIMENSION = int(os.environ["MURSIT_DIMENSION"])

client = get_client()

if client.indices.exists(index=OPENSEARCH_INDEX):

    if "--force" not in sys.argv:
        raise SystemExit(
            f"'{OPENSEARCH_INDEX}' zaten var. Tum veriyi silmek icin: "
            "python -m app.create_index --force"
        )

    print("Deleting existing index:", OPENSEARCH_INDEX)
    client.indices.delete(index=OPENSEARCH_INDEX)

index_body = {
    "settings": {
        "index": {
            "knn": True,
            "knn.algo_param.ef_search": 100,
        }
    },
    "mappings": {
        "properties": {
            # ... digerleri ayni ...
            "embedding": {
                "type": "knn_vector",
                "dimension": DIMENSION,
                "method": {
                    "name": "hnsw",
                    "space_type": "cosinesimil",
                    "engine": "lucene",
                    "parameters": {"ef_construction": 128, "m": 16},
                },
            },
        }
    },
}
```

Bu değişiklikten sonra index'i yeniden oluşturup belgeleri tekrar yüklemen gerekir.

---

## 🟡 9. Frontend API'ye ulaşamıyor — CORS da yok, static mount da

**`frontend/app.js:1`**

```javascript
const API_BASE = "";
```

Göreli URL, yani frontend'in API ile **aynı origin'den** servis edilmesi gerekiyor. Ama `app/main.py`'de ne `StaticFiles` mount'u var ne de `CORSMiddleware`. `frontend/index.html`'i çift tıklayıp açarsan `fetch("/api/v1/documents")` → `file:///api/v1/documents` → çakılıyor.

**En temiz çözüm** — frontend'i FastAPI'nin kendisi servis etsin (`main.py`'nin **en sonuna**, diğer route'lardan sonra):

```python
from fastapi.staticfiles import StaticFiles

app.mount(
    "/",
    StaticFiles(directory="frontend", html=True),
    name="frontend",
)
```

**Alternatif** — ayrı portta servis edeceksen CORS aç (`app = FastAPI(...)` satırından hemen sonra):

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        o.strip()
        for o in os.getenv("CORS_ORIGINS", "").split(",")
        if o.strip()
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)
```

---

## 🟡 10. `t1_client_streaming.py` hata mesajları Cloudflare'e göre yazılmış

**`app/t1_client_streaming.py:117-140`**

ngrok'a geçtikten sonra bu tablo yanıltıcı:

- `524` → ngrok'ta **hiç olmuyor** (origin timeout yok)
- `1033` → Cloudflare hata kodu; hiçbir zaman HTTP status olarak gelmiyordu, ölü dal
- `404` → "Endpoint yok, T1_API_URL sonunda /v1/... olmamali" deniyor. **ngrok'ta 404 en sık "tünel kapalı" demek** (`ERR_NGROK_3200`). Yanlış yöne bakarsın.

**Yama:**

```python
RETRY_STATUS = {404, 429, 500, 502, 503, 504}

hints = {
    404: (
        "ngrok tuneli kapali (ERR_NGROK_3200) ya da yol yanlis. "
        "Kaggle notebook'unda tunnel hucresini tekrar calistir, "
        "T1_API_URL'i guncelle. URL sonunda /v1/... olmamali."
    ),
    401: (
        "API key uyusmuyor. Kaggle'daki T1_API_KEY ile .env'deki "
        "T1_API_KEY birebir ayni olmali."
    ),
    402: "ngrok kotasi doldu (1 GB/ay veya 20.000 istek/ay).",
    429: "ngrok rate limit. Biraz bekleyip tekrar dene.",
    502: "Tunnel ayakta ama Kaggle'daki uvicorn cevap vermiyor.",
    504: "Upstream timeout. Kaggle session dusmus olabilir.",
}
```

Ayrıca `_session.headers`'a şunu ekle — ngrok free plan tarayıcı uyarı sayfasını atlatır:

```python
_session.headers.update({
    ...
    "ngrok-skip-browser-warning": "true",
})
```

---

## 🟡 11. Stream retry'ı yarım cevabı baştan üretiyor

**`app/t1_client_streaming.py:278-322`**

Stream 400 token yayınladıktan sonra koparsa, retry döngüsü isteği **sıfırdan** yeniden başlatıyor. Ücret açısından sorun yok (kendi GPU'n) ama kullanıcı 2x bekliyor ve `GEN_LOCK` iki kez tutuluyor.

En azından hiç token gelmediyse retry yap, geldiyse eldekiyle dön:

```python
        except requests.exceptions.ChunkedEncodingError as exc:
            if partial_content:
                return {"content": partial_content, "finish_reason": "length"}
            last_error = T1Error(f"Tunnel baglantisi koptu: {exc!r}")
```

---

## 🟢 12. Küçük notlar

| Dosya | Not |
|---|---|
| `app/main.py:280` | `max_tokens=1024` hard-coded, `.env`'deki `T1_MAX_TOKENS=768` ezilyor |
| `app/main.py:454` | `except Exception` → 500 + `str(e)` gövdeye basılıyor; iç hata detayı public API'ye sızıyor |
| `app/main.py:294` | `sources` `children`'dan, `context` `parents`'tan üretiliyor — kasıtlıysa sorun yok ama `_rerank_score` kaynak listesine hiç yazılmıyor, sadece `_score` yazılıyor |
| `docker-compose.yml:13` | `DISABLE_SECURITY_PLUGIN=true` + port 9200 host'a açık. Makinen dışa açıksa OpenSearch komple korumasız |
| `docker-compose.yml:14` | `-Xms4g -Xmx4g` — 8 GB RAM'li makinede OOM riski |
| `README.md` | Tek satır (`# ThinkRetrieveRAG`) ve klasör adı `rag-system` ile uyuşmuyor. Kurulum adımları yok |
| `app/chunking/aware.py` | `PARENT_MAX_CHARS=3500`, 5 parent → ~17.500 karakter ≈ 5-6k token bağlam. `max_tokens=768` ile birlikte T4 x2'de prefill'i uzatıyor. Parent sayısını 3'e düşürmeyi dene |

---

## Uygulama sırası

1. **1, 2, 3** — cevap kalitesini doğrudan etkiliyor, hepsi tek satırlık
2. **4, 10** — ngrok'a geçişin gerektirdiği zorunlu değişiklikler
3. **5, 6** — upload akışını kullanılabilir hale getiriyor
4. **9** — frontend'i çalıştırıyor
5. **7, 8, 11, 12** — performans ve dayanıklılık

İstersen 1-6 ve 9-10'u doğrudan dosyalara uygulayayım.
