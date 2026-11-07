# rag-system — Çalıştırma Kılavuzu

Sistemi sıfırdan ayağa kaldırma, her oturumda tekrarlanan adımlar, doğrulama ve
sorun giderme.

---

## Mimari: hangi parça nerede çalışıyor

Bu sistemin en kafa karıştırıcı yanı üç ayrı yerde çalışması. Sorunların çoğu
"hangi parça düştü" sorusunu yanlış cevaplamaktan çıkıyor.

| Parça | Nerede | Port | Uçucu mu |
|---|---|---|---|
| OpenSearch | Docker, senin makinen | 9200 | Hayır — `opensearch_data` volume'unda kalıcı |
| Mursit embedding | Senin makinen, GPU | — | Hayır — uvicorn içinde |
| FastAPI + frontend | Senin makinen | 8080 | Hayır |
| T1 (Trendyol-LLM-8B) | Kaggle notebook | 8000 | **Evet — her oturumda yeniden** |
| BGE reranker | Kaggle notebook | 8001 | **Evet** |
| ngrok tüneli | Kaggle → dışarı | 443 | **Evet — URL değişir** |
| GLM verifier | Harici servis (Z.AI / cordatus / kendi vLLM'in) | — | Sağlayıcıya bağlı |

Kaggle tarafı uçucu: oturum kapandığında T1, reranker ve tünel gider. Kalıcı kurulum
bir kez, Kaggle adımları her oturumda.

```
tarayıcı → :8080 FastAPI ──→ :9200 OpenSearch      (lokal)
                    │
                    ├──→ Mursit embedding           (lokal GPU)
                    │
                    ├──→ ngrok ──→ Kaggle :8000 T1
                    │                     :8001 reranker
                    │
                    └──→ GLM verifier                (harici)
```

---

## A. Tek seferlik kurulum

### 1. Python ortamı

```bash
cd ~/rag-system
python3 -m venv .venv
source .venv/bin/activate #linux
.\.venv\Scripts\Activate.ps1 #windows
# torch varsayılan olarak CPU sürümü gelir. GPU için ÖNCE bunu kur:
pip install torch --index-url https://download.pytorch.org/whl/cu124

pip install -r requirements.txt
```

GPU kontrolü — `MURSIT_DEVICE=cuda` ayarlıysa bu `True` dönmeli:

```bash
python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

`False` dönerse ya CUDA'lı torch kurulmamıştır ya sürücü eksiktir. CPU'da da çalışır
ama embedding çok yavaşlar — `.env`'de `MURSIT_DEVICE=cpu` yap.

### 2. OpenSearch

```bash
docker compose up -d
sleep 30
curl -s localhost:9200 | head -5
```

Notlar:

- Heap 4 GB'a sabit (`OPENSEARCH_JAVA_OPTS=-Xms4g -Xmx4g`). Makinede en az 8 GB RAM olmalı.
- Güvenlik eklentisi kapalı (`DISABLE_SECURITY_PLUGIN=true`) — **sadece lokal geliştirme için**.
  9200'ü dışarı açma.
- Veri `opensearch_data` adlı named volume'da. `docker compose down` veriyi silmez;
  `docker compose down -v` **siler**.

### 3. `.env`

```bash
cp .env.example .env
```

Doldurulması zorunlu olanlar:

| Anahtar | Not |
|---|---|
| `HF_TOKEN` | Mursit modeli gated |
| `T1_API_URL` | ngrok kök adresi — **sonunda `/v1` OLMAYACAK** |
| `T1_API_KEY` | Kaggle notebook'undaki değerle **birebir** aynı |
| `RERANKER_URL` | `$T1_API_URL/rerank` |
| `RERANKER_API_KEY` | `T1_API_KEY` ile aynı |
| `MURSIT_DIMENSION` | Mursit-Large için `1024` |
| `GLM_API_URL` | Kök adres — sonuna `/chat/completions` ekleme |

`T1_API_URL` ve `RERANKER_URL` her Kaggle oturumunda değişir (statik ngrok alan adı
kullanmıyorsan). B bölümüne bak.

### 4. Index

```bash
python -m app.create_index
```

Zaten varsa dokunmaz. **İçindeki veriyi silip yeniden kurmak için** `--force` gerekir:

```bash
python -m app.create_index --force
```

Türkçe analiz zincirini doğrula (index oluşturulduktan sonra):

```bash
python tools/check_analyzer.py
```

`ESLESMEDI` satırları varsa `tools/gen_synonyms.py` içindeki `TERIMLER` sözlüğüne
eksik yüzey biçimini ekle, sonra `--force` ile index'i yeniden kur.

---

## B. Her Kaggle oturumunda

Kaggle oturumu 12 saatte düşer, GPU kotası haftalık 30 saat. Oturum her düştüğünde
bu bölüm baştan.

### 1. `notebook_ngrok.ipynb`'yi Kaggle'a yükle ve sırayla çalıştır

Hücre sırası önemli — atlama:

| Hücre | Ne yapıyor |
|---|---|
| 1. GPU kontrol | 2× T4 görünüyor mu |
| 2. Bağımlılıklar | pip kurulumları |
| 3. Secrets | HF token, ngrok token |
| 4. HF login | |
| 5. Sabitler | **`T1_API_KEY` burada tanımlı — `.env`'dekiyle aynı olmalı** |
| 6. Reranker server dosyası | |
| 7. Reranker'ı başlat | `:8001` ayağa kalkar |
| 8. Tokenizer + T1 modeli | ~5-10 dk, model indiriliyor |
| 9. FastAPI (T1 + reranker proxy) | |
| 10. Uvicorn'u başlat | `:8000` |
| 11. Lokal test | Tünelden önce içeriden doğrula |
| 12. ngrok tüneli | **URL burada üretiliyor** |
| 13. Public health + rerank testi | |
| 14. Tünel üzerinden streaming testi | |
| 15. `rag-system/.env` çıktısı | Kopyalanacak satırlar burada |

### 2. `.env`'i güncelle

15. hücrenin çıktısındaki `T1_API_URL` ve `RERANKER_URL` satırlarını `.env`'e yapıştır.

> **Bu adımı tamamen ortadan kaldırabilirsin.** Notebook `NGROK_DOMAIN` ayarlıysa statik
> alan adı kullanıyor ve URL bir daha değişmiyor — 15. hücrenin çıktısı bunu söylüyor.
> ngrok free planında bir statik alan adı hakkın var. Bunu bir kez ayarlarsan `.env`
> güncelleme ve sunucu yeniden başlatma döngüsü tamamen biter. 1000 soruluk bir koşuya
> girmeden önce yapılmaya değer.

> **Statik alan adı yoksa sunucuyu yeniden başlatmayı unutma.** `app/reranker_client.py` ve
> `app/t1_client_streaming.py` ngrok adresini **modül seviyesinde** okuyor. `.env`'i
> değiştirmek çalışan sunucuyu etkilemez, `--reload` da `.env` değişikliğini görmez.
> Uvicorn'u durdurup yeniden başlatman gerekir.

### 3. Doğrula

```bash
python check_setup.py
```

Yedi adımı sırayla kontrol eder ve her hata için ne yapılacağını yazar. Kırmızı adım
varsa altındaki `YAPILACAK` satırını uygula ve tekrar çalıştır.

```bash
python check_setup.py --embed    # embedding modelini de yükleyip boyut doğrular
python check_setup.py --chat     # uçtan uca tek soru sorar (yavaş)
```

GLM ayrı olarak test edilir — RAG sunucusuna hiç dokunmaz, sorunun GLM'de mi
entegrasyonda mı olduğunu ayırır:

```bash
python tools/check_glm.py
```

---

## C. Uygulamayı çalıştır

```bash
source .venv/bin/activate
uvicorn app.main:app --port 8080
```

Sonra tarayıcıda: **http://127.0.0.1:8080**

Frontend `app/main.py` içinden mount ediliyor, ayrı sunucu gerekmiyor. `frontend/app.js`
göreli URL kullandığı için (`API_BASE = ""`) frontend'i dosyadan açmak **çalışmaz** —
API ile aynı origin'den servis edilmeli.

**Açılışın neden yavaş olduğu:** `app/main.py` modül seviyesinde `DocumentService()`
oluşturuyor, o da `get_mursit()` çağırıyor. Yani Mursit-Large **sunucu açılırken**
yükleniyor, ilk isteği beklemiyor. İlk açılışta 30-60 saniye normal (model diskten
değil de HF'den iniyorsa daha uzun).

**`--reload` hakkında:** her kod değişikliğinde model baştan yükleniyor. Kod
yazmıyorsan `--reload` verme.

Dışarıdan erişim gerekiyorsa `--host 0.0.0.0` ekle — ama **API'de kimlik doğrulama yok**
(denetim raporu Ö5): belge silme ve yükleme uçları açık. Yerel ağda bile dikkatli ol.

### Sağlık kontrolleri

```bash
curl -s localhost:8080/health
curl -s localhost:8080/api/v1/stats
curl -s "localhost:8080/api/v1/verifier/health?probe=true"   # GLM'e gerçek istek atar
```

`/api/v1/stats` index'teki belge, child ve parent sayısını döner — ilk teşhis noktası.

---

## D. Belge yükle

Arayüzden sürükle-bırak, ya da:

```bash
curl -X POST localhost:8080/api/v1/documents/upload \
  -F "file=@/yol/belge.pdf"
```

Desteklenen: `.pdf`, `.docx`, `.txt`, `.md`.

Yükleme senkron: metin çıkarma → chunking → embedding → bulk index → refresh.
Büyük bir PDF birkaç dakika sürebilir. Endpoint bilinçli olarak `def` (`async def`
değil) — böylece FastAPI onu threadpool'a atıyor ve GPU embedding'i event loop'u
bloklamıyor.

Kontrol:

```bash
curl -s localhost:8080/api/v1/documents | python -m json.tool
python tools/bench_generate.py --list-docs        # belge başına chunk sayısı
```

---

## E. Chunking düzeltmelerinden sonra: index'i yeniden kur

C4/C5/C6 düzeltmeleri uygulandıysa **mevcut index hâlâ eski veriyle dolu.**
Düzeltmeler ancak yeniden indeksledikten sonra etkili olur.

```bash
# 1. Önceki durumu not al — karşılaştırma için
python tools/bench_generate.py --list-docs

# 2. Index'i sıfırla
python -m app.create_index --force

# 3. Analiz zincirini doğrula
python tools/check_analyzer.py

# 4. Belgeleri yeniden yükle (arayüzden ya da curl ile)

# 5. Yeni chunk sayısını karşılaştır
python tools/bench_generate.py --list-docs
```

5. adımdaki artış, C4'ün (kısa paragrafların sessizce silinmesi) ne kadar veri
kurtardığının doğrudan ölçüsü. Bu sayıyı bir yere yaz — benchmark'ın taban çizgisi
buna göre değişecek.

---

## F. Benchmark koşusu

Ayrıntılı gerekçe ve iki katmanlı tasarım için `KOD_DENETIMI_2026-08.md`. Operasyonel
sıra:

```bash
# 1. Soru üret (GLM gerekir, T1 gerekmez)
python tools/bench_generate.py --list-docs
python tools/bench_generate.py --doc "Özel Hukuk" --n 150

# 2. benchmark/dataset_review.csv'yi aç, kötü soruların keep hücresini 0 yap
#    Hepsini okuma — 20-30 tanesini örnekle, kalite iyiyse geç

# 3. Önce küçük dene
python tools/bench_run.py --limit 5

# 4. Katman 1: sadece retrieval (hızlı, T1 gerekmez)
python tools/bench_run.py --no-answer --resume

# 5. Katman 2: cevap kalitesi (yavaş, Kaggle açık kalmalı)
python tools/bench_run.py --resume

# 6. Rapor
python tools/bench_report.py
xdg-open benchmark/report.html
```

**Raporda ilk bakılacak yer SAĞLIK bloğu.** Rerank ya da BM25 sorularının %95'inden
azında çalıştıysa altındaki recall/MRR sayıları amaçlanan sistemi değil, sessizce
bozulmuş bir sistemi tarif ediyor. Kırmızı şerit görüyorsan önce onu çöz.

Uzun koşuları `tmux`/`screen` içinde çalıştır:

```bash
tmux new -s bench
python tools/bench_run.py --resume
# Ctrl-B, D ile ayrıl;  tmux attach -t bench ile dön
```

`--resume` `results.jsonl`'de olanları atlar. Vermezsen dosya **silinmez**, zaman
damgalı yedeğe alınır (`results.jsonl.bak.<ts>`).

### Testler

```bash
python -m tests.test_chunking          # chunking regresyonları  (34 kontrol)
python -m tests.test_bench_metrics     # ölçüm doğruluğu         (31 kontrol)
python -m tests.test_hybrid            # hibrit retrieval        (37 kontrol)
```

Üçü de dış servis gerektirmez (OpenSearch, T1, GLM olmadan çalışır).

API uçlarını canlı test etmek için:

```bash
bash tests/curl_tests.sh
```

GLM olmadan verifier'ı denemek için sahte GLM:

```bash
python -m uvicorn tests.mock_glm:app --port 9100
# .env:  GLM_API_URL=http://127.0.0.1:9100/v1
```

---

## G. Sorun giderme

### HTTP kodları — `app/t1_client_streaming.py` bunları zaten açıklıyor

| Kod | Anlamı | Ne yapmalı |
|---|---|---|
| 401 | API key uyuşmuyor | Kaggle 5. hücredeki `T1_API_KEY` ile `.env`'deki aynı mı |
| 402 | ngrok kotası doldu | Free plan: 1 GB/ay trafik, 20.000 istek/ay |
| 404 | Tünel kapalı (`ERR_NGROK_3200`) | Kaggle 12. hücreyi tekrar çalıştır, `.env`'i güncelle, **uvicorn'u yeniden başlat** |
| 429 | ngrok rate limit | Kısa süre bekle |
| 502 | Tünel ayakta, Kaggle uvicorn'u ölü | 10. hücre hâlâ çalışıyor mu |
| 503 | GPU belleği doldu (OOM) | `T1_MAX_TOKENS` ya da `MAX_CONTEXT_CHARS` düşür |
| 504 | Upstream timeout | Kaggle oturumu düşmüş olabilir |

### Sık karşılaşılanlar

**"Yüklenen belgelerde bu soruyu cevaplayacak yeterli bilgi bulunamadı"**
Retrieval hiç parent döndürmemiş. `curl -s localhost:8080/api/v1/stats` ile index'te
gerçekten chunk var mı bak.

**Arayüzde buton çalışmıyor gibi**
Tarayıcı `app.js`'in eski kopyasını tutuyor. `main.py` statik dosyalara `no-store`
gönderiyor ama yine de sert yenile (Ctrl-Shift-R).

**`dimension mismatch` index'lerken**
`.env`'deki `MURSIT_DIMENSION` ile index mapping'i uyuşmuyor. `check_setup.py --embed`
gerçek boyutu söyler; `.env`'i düzelt ve `--force` ile index'i yeniden kur.

**Rerank çok yavaş (60-120 sn)**
`RERANKER_TIMEOUT` varsayılanı 120 sn ve zaman aşımında sistem sessizce rerank'siz
devam ediyordu — artık `rerank_ok=False` olarak kaydediliyor. Bu değeri **15 sn'ye
indir**: yavaş bir rerank zaten işe yaramıyor, sadece koşuyu uzatıyor. Kalıcı çözüm
için `app/reranker.py`'deki lokal CrossEncoder'a geçmeyi düşün — ağ round-trip'i
tamamen kalkar ve benchmark tekrarlanabilir olur.

**GLM "kesildi" / `truncated` diyor**
Reasoning modellerinde `max_tokens` düşünme token'larını da kapsıyor.
`GLM_MAX_TOKENS`'ı artır (4096 rahat pay bırakıyor) ya da `tools/check_glm.py` ile
düşünmeyi kapatan gövde alanlarını dene.

**BM25 çalışmıyor gibi**
Index eski mapping ile oluşturulmuşsa `turkish_legal` analyzer ve `section.text` alanı
yok; sistem sessizce vector-only'e düşüyor (artık `bm25_ok=False` kaydediliyor).
`python -m app.create_index --force` gerekiyor.

---

## H. Kapatma

```bash
# API: Ctrl-C

# OpenSearch — veri KORUNUR
docker compose down

# OpenSearch — veri SİLİNİR
docker compose down -v
```

Kaggle tarafında 17. hücre (`Kapatma`) tüneli ve süreçleri kapatır. Kapatmasan da
oturum süresi dolunca kendiliğinden düşer.

---

## Hızlı referans

```bash
# Günlük başlangıç
docker compose up -d
# → Kaggle notebook'u çalıştır, .env'i güncelle
python check_setup.py
uvicorn app.main:app --port 8080

# Index'i sıfırla
python -m app.create_index --force

# Teşhis
python check_setup.py --embed --chat
python tools/check_glm.py
python tools/check_analyzer.py
curl -s localhost:8080/api/v1/stats

# Benchmark
python tools/bench_generate.py --doc "..." --n 150
python tools/bench_run.py --no-answer --resume
python tools/bench_report.py

# Testler
python -m tests.test_chunking
python -m tests.test_bench_metrics
python -m tests.test_hybrid
```
