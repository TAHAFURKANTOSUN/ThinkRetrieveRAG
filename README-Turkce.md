# ThinkRetrieveRAG

Türkçe hukuk belgeleri üzerinde çalışan hibrit RAG sistemi.

```
Mursit-Large → OpenSearch (kNN + BM25 → RRF) → BGE Reranker → parent chunk → T1 → GLM Verifier
```

| Katman | Model / servis | Nerede |
|---|---|---|
| Embedding | `newmindai/Mursit-Large` (1024 boyut) | Lokal GPU |
| Arama | OpenSearch, `turkish_legal` analyzer | Docker, `:9200` |
| Rerank | `BAAI/bge-reranker-v2-m3` | Kaggle, ngrok üzerinden |
| Üretim | `Trendyol/Trendyol-LLM-8B-T1` | Kaggle, ngrok üzerinden |
| Doğrulama | GLM (OpenAI uyumlu herhangi bir servis) | Harici |

## Hızlı başlangıç

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env        # HF_TOKEN, T1_API_URL, RERANKER_URL, GLM_* doldur
docker compose up -d
python -m app.create_index

python check_setup.py       # 7 adımlık kurulum kontrolü
uvicorn app.main:app --port 8080
```

Sonra: **http://127.0.0.1:8080**

Ayrıntılı adımlar, Kaggle notebook sırası ve sorun giderme için
**[`CALISTIRMA.md`](CALISTIRMA.md)**.

## Belgeler

| Dosya | İçerik |
|---|---|
| [`CALISTIRMA.md`](CALISTIRMA.md) | Kurulum, çalıştırma, sorun giderme |
| [`KOD_DENETIMI_2026-08.md`](KOD_DENETIMI_2026-08.md) | Kod incelemesi ve 1000 soruluk benchmark planı |
| [`BENCHMARK.md`](BENCHMARK.md) | Benchmark araçlarının kullanımı |
| [`OLCUM_TASARIMI.md`](OLCUM_TASARIMI.md) | Hangi metrikler, neden, ve neyi söyleyemedikleri |
| [`HIBRIT_ARAMA.md`](HIBRIT_ARAMA.md) | Vector + BM25 füzyonu, RRF |
| [`GLM_VERIFIER.md`](GLM_VERIFIER.md) | Doğrulama katmanı |

## Testler

```bash
python -m tests.test_chunking          # chunking regresyonları   34 kontrol
python -m tests.test_bench_metrics     # ölçüm doğruluğu          31 kontrol
python -m tests.test_hybrid            # hibrit retrieval         37 kontrol
```

Üçü de dış servis gerektirmez — OpenSearch, T1 ve GLM olmadan çalışır.

## Yapı

```
app/
  main.py                FastAPI, chat + streaming + belge uçları
  retrieval.py           hibrit arama, RRF füzyonu
  chunking/aware.py      parent-child chunking, bölüm tespiti
  embeddings/mursit.py   embedding singleton
  reranker_client.py     Kaggle reranker istemcisi
  t1_client_streaming.py T1 istemcisi (SSE)
  verifier.py            GLM grounding judge
  create_index.py        OpenSearch mapping + Türkçe analiz zinciri
tools/
  bench_generate.py      sentetik soru üretimi
  bench_run.py           benchmark koşusu ve metrikler
  bench_report.py        tek dosyalık HTML rapor
  check_glm.py           GLM teşhisi
  check_analyzer.py      Türkçe analyzer doğrulaması
frontend/                tek sayfa arayüz, API ile aynı origin'den mount
```
