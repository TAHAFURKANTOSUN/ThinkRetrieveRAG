# Kod İncelemesi — 2026-09-22

Kapsam: `app/`, `frontend/`, `tests/`, yapılandırma ve depo hijyeni.
İnceleme statik okumayla yapıldı; kod çalıştırılmadı (OpenSearch / Kaggle
uçları erişilebilir değil).

## Genel değerlendirme

Sistem iyi düşünülmüş. Özellikle üç şey öne çıkıyor:

- **Bozulma görünür kılınmış.** `rerank_ok` / `bm25_ok` bayrakları,
  `RERANK_CANDIDATES >= havuz` tutarlılık uyarısı ve `timings` sözlüğü,
  "sessizce kötüleşen RAG" sınıfındaki hataları yakalıyor. Bu, çoğu
  projede olmayan bir olgunluk.
- **Hata dayanıklılığı tutarlı.** `glm_client` ve `reranker_client`
  exception fırlatmıyor, geri düşüş yolları tanımlı; GLM veya reranker
  çökünce RAG ayakta kalıyor.
- **Yorumlar ölçümle destekli.** "Recall@5 %85.7 -> %76.8" gibi
  gerekçeler, kararların neden öyle alındığını koruyor.

Aşağıdaki bulgular bu temelin üzerine.

---

## 1. Güvenlik

### 1.1 Hiçbir endpoint'te kimlik doğrulama yok — YÜKSEK
`app/main.py` içindeki tüm route'lar açık. `DELETE /api/v1/documents/{id}`
ile herhangi biri tüm indeksi boşaltabilir, `POST .../upload` ile belge
enjekte edebilir. Frontend aynı origin'den mount edildiği için sistem
"lokal" gibi duruyor, ama uvicorn `0.0.0.0`'a bağlanırsa ya da ngrok'a
açılırsa koruma sıfır.

Öneri: tek bir API key `Depends` bağımlılığı yeterli.

```python
from fastapi import Depends, Header

API_KEY = os.getenv("APP_API_KEY", "")

def require_key(x_api_key: str = Header(default="")):
    if API_KEY and x_api_key != API_KEY:
        raise HTTPException(401, "Geçersiz API anahtarı.")

@app.delete("/api/v1/documents/{document_id}",
            dependencies=[Depends(require_key)])
```

En azından yazma uçlarında (upload, delete) zorunlu olmalı.

### 1.2 İç hata mesajı istemciye sızıyor — ORTA
`upload_document`: `detail=str(e)[:300]`. OpenSearch hataları ve dosya
yolları doğrudan HTTP gövdesine gidiyor. Loga tam hali, istemciye genel
mesaj + bir korelasyon kimliği daha doğru.

### 1.3 Yükleme içerik doğrulaması yok — ORTA/DÜŞÜK
Uzantı beyaz listesi var, içerik kontrolü yok. `.pdf` uzantılı rastgele
bayt doğrudan `fitz.open()`'a gidiyor. Kimlik doğrulama eklenirse risk
büyük ölçüde kapanır; kapanmazsa magic-byte kontrolü ekle.

### 1.4 `verify_certs=False` — DÜŞÜK
`app/opensearch/client.py` SSL'i tamamen kapatıyor. Lokalde sorun değil;
OpenSearch başka makineye taşınırsa `.env`'den açılabilir olmalı.

### 1.5 Frontend'de escape edilmemiş interpolasyon — DÜŞÜK
`frontend/app.js:684` — `onclick="deleteDocument('${item.id}')"`.
`item.id` sunucu tarafı uuid4 olduğu için şu an sömürülemez, ama aynı
fonksiyonun diğer tüm alanları `escapeHtml()`'den geçiyor; bu tek
istisna. `dataset.id` + `addEventListener` ile inline handler'ı kaldır.

Not: `.env` git'te izlenmiyor, `.gitignore` doğru kurulmuş ve `.env.example`
içindeki anahtarlar gerçek değerlerden farklı. Bu taraf temiz.

---

## 2. Doğruluk ve mantık

### 2.1 Judge'a giden SOURCES, CONTEXT ile uyuşmuyor — YÜKSEK
`prepare_query()` → `build_sources(children)` **tüm** child hit'lerini
döndürüyor. Ama `build_context()` yalnızca `MAX_PARENTS=4` ve
`MAX_CONTEXT_CHARS=9000` bütçesinden geçen parent'ları yazıyor.

`verify_and_finalize(query, context, sources, draft)` ikisini birden
GLM'e veriyor. Yani judge'a "kaynaklar bunlar" diye, context'te **hiç
görmediği** chunk'lar listeleniyor. GLM'in `unsupported_claims` üretmesi
ve haksız `NEED_REVISION` / `FAIL` vermesi için doğrudan bir sebep.

Çözüm elinizde zaten var: `context_parent_ids()`. Verifier'a geçen kaynak
listesi bununla filtrelenmeli.

```python
gecerli = set(context_parent_ids(parents))
judge_sources = [s for s in sources if s.get("parent_id") in gecerli]
```

### 2.2 `top_k` ile `MAX_PARENTS` arasındaki kopukluk — ORTA
API `top_k`'yı 1..20 kabul ediyor, ama context'e en fazla 4 parent
giriyor. `top_k=20` isteyen istemci yalnızca rerank maliyeti ödüyor,
karşılığında hiçbir bağlam kazanmıyor. Ya `top_k` üst sınırını
`MAX_PARENTS`'a bağla, ya yanıtın `meta`'sında kaç parent'ın gerçekten
kullanıldığını döndür.

### 2.3 Chunk overlap yok — ORTA (retrieval kalitesi)
`create_child_chunks()` paragraf sınırında kesiyor, örtüşme bırakmıyor.
900 karakterlik pencerede bir madde metni ikiye bölündüğünde iki parça da
tek başına eksik kalıyor. 100–150 karakterlik kuyruk taşıması ucuz ve
genellikle recall'da ölçülebilir kazanç veriyor — mevcut benchmark
altyapısıyla tek ablasyonla doğrulanabilir.

### 2.4 DOCX ve PDF'te veri kaybı — ORTA
- `extract_docx()` yalnızca `document.paragraphs` okuyor. **Tablolar
  tamamen atlanıyor** (`document.tables`). Hukuk belgelerinde tablo
  içeriği (süre cetvelleri, harç tarifeleri) tam olarak aranan şey.
- Aynı fonksiyon tüm belgeyi tek `page: 1` yapıyor; kaynak gösteriminde
  sayfa bilgisi anlamsızlaşıyor ve parent bölme sayfa sınırından değil
  sadece karakterden geliyor.
- PDF'te `get_text("text")` çok sütunlu düzeni ve tabloları satır
  karıştırarak düzleştiriyor. `get_text("blocks")` + koordinat sıralaması
  daha güvenli.

### 2.5 Yinelenen belge kontrolü kırılgan — ORTA
İki ayrı zayıflık:
- Kontrol **dosya adına** bakıyor. Aynı içerik farklı adla iki kez
  indeksleniyor; güncellenmiş sürüm aynı adla geldiğinde ise
  yüklenemiyor. İçerik `sha256`'sı daha doğru bir kimlik.
- Kontrol `get_documents()`'a dayanıyor, o da `terms` agg'ında
  `"size": 1000`. 1000 belgeden sonra hem liste hem duplicate koruması
  **sessizce** eksik çalışır. Composite agg'a geç ya da en azından
  `sum_other_doc_count > 0` olduğunda uyar.

### 2.6 Sorgu ve pasaj embedding'i ayrımı — DOĞRULANMALI
`MursitEmbedding.encode()` sorgu ile pasaj için birebir aynı yolu
kullanıyor. Mursit-Large asimetrik bir modelse (query/passage öneki ya da
`prompt_name` beklemesi), retrieval sessizce zayıflar ve bu benchmark'ta
"normal" görünür. Model kartından doğrulanmaya değer — eğer önek
gerekiyorsa, tek satırlık bir düzeltme recall'da en büyük tek kazanç
olabilir.

### 2.7 kNN filtresi ileride tuzak — DÜŞÜK
`_vector_search()` knn'i `bool.filter` ile sarıyor. Şu an parent'larda
`embedding` alanı olmadığı için filtre fiilen etkisiz ve sorun çıkmıyor.
Ama filtreye ileride `document_id` gibi bir alan eklenirse, OpenSearch
sürümüne göre post-filtering devreye girer ve `candidate_k`'dan **az**
aday döner — üstelik sessizce. `knn.filter` (efficient filtering) alt
alanı kullanmak daha güvenli.

### 2.8 Streaming'de kısmi cevap atılıyor — DÜŞÜK
`T1StreamInterrupted` `partial` taşıyor ama `chat_event_stream` onu genel
`T1Error` dalında yakalayıp yalnızca hata olayı yayınlıyor. Yarım da olsa
üretilmiş metin kullanıcıya hiç ulaşmıyor.

### 2.9 Küçük
- `select_context_parents()` içinde `print()` var; fonksiyon istek başına
  2–3 kez çağrıldığı için aynı satır tekrar tekrar basılıyor. `logger`'a
  taşı.
- Aynı fonksiyonda `text = kirpik + " [...]"` sonrası `used_chars` bütçeyi
  6 karakter aşıyor. Önemsiz, ama bütçe iddiası tam olarak doğru değil.
- `verifier._truncate()` `rsplit(" ", 1)` kullanıyor — `main.py`'de
  düzeltilmiş olan "boşluksuz metinde neredeyse her şeyi siler" hatasının
  aynısı burada duruyor.
- `UPLOAD_DIR` göreli yol; uvicorn farklı bir çalışma dizininden
  başlatılırsa dosyalar beklenmedik yere yazılır.

---

## 3. Eşzamanlılık

### 3.1 `retrieval.last_timings` thread-safe değil — ORTA
`reranker_client.last_status` bilinçli olarak thread-local yapılmış
(güzel bir düzeltme), ama `last_timings` düz modül sözlüğü olarak kalmış.
Uvicorn sync endpoint'leri threadpool'da paralel çalıştırdığı için iki
eşzamanlı sohbette biri diğerinin ölçümünü eziyor.

Dönüş değerindeki `"timings"` kopyası zaten doğru çözüm. `last_timings`'i
ya thread-local yap ya da tamamen kaldırıp çağıranları dönüş değerine
geçir — şu anki hali yanlış veri üretebilen bir "geriye uyumluluk".

### 3.2 `glm_client._format_level` kilitsiz global — DÜŞÜK
`_set_level()` eşzamanlı isteklerde yarışıyor. Pratikte merdiven tek yönlü
indiği için zararı sınırlı; yine de en kötü durumda bir istek gereksiz bir
downgrade turu harcar.

---

## 4. Yapı, test ve depo hijyeni

### 4.1 `app/` içindeki `test_*.py` dosyaları pytest'i kırar — ORTA
`app/test_index.py`, `app/test_search.py`, `app/test_opensearch.py` test
değil, elle çalıştırılan teşhis betikleri. Kökten `pytest` çalıştırıldığında
bunlar da toplanır, OpenSearch/GPU ister ve suite import aşamasında patlar.
`tools/` veya `scripts/` altına taşı (ya da `pytest.ini` ile `testpaths=tests`).

### 4.2 `pytest` bağımlılıklarda yok — ORTA
`tests/` altında 1200+ satır test var ama `requirements.txt` pytest
içermiyor. Yani `CALISTIRMA.md`'deki kurulumu izleyen biri testleri
çalıştıramıyor. `requirements-dev.txt` ekle (pytest + pytest-cov).
Ayrıca `pytest.ini` / `pyproject.toml` ile `testpaths` sabitle.

### 4.3 Ölü ve yinelenmiş dosyalar
- `app/t1_client.py` — `t1_client_streaming.py` ile değişmiş, ama duruyor.
  `main.py` artık onu import etmiyor. Sil ya da neden durduğunu yaz
  (`reranker.py`'de olduğu gibi — orada gerekçe var, iyi).
- Üç notebook (`notebook29d22c3d21.ipynb`, `notebook_ngrok.ipynb`,
  `notebook_ngrok_1.ipynb`, toplam ~160 KB) — hangisinin güncel olduğu
  belli değil. Tek bir `notebooks/kaggle_server.ipynb` bırak.
- `benchmark/*.bak.178*` — 13 adet zaman damgalı yedek repoda. `.gitignore`'a
  `*.bak.*` ekle ve mevcutları temizle.
- `Turkce_Hukuk_RAG_ChatBot_Sunum.pptx` (622 KB) — ikili dosya git'te;
  sunum güncellendikçe depo şişer.

### 4.4 `print()` / `logging` karışımı — DÜŞÜK
`main.py` hem `logger.info` hem `print` kullanıyor; `retrieval.py` ve
`reranker_client.py` tamamen `print`. Üretimde stdout toplanmıyorsa
`[RETRIEVAL] UYARI: rerank geri dusuldu` gibi **en kritik** bozulma
sinyalleri kayboluyor. Tek kanala geç — hepsini `logging`'e.

### 4.5 `main.py` 1255 satır
Route tanımları, sistem promptu, context bütçesi ve GLM orkestrasyonu tek
dosyada. Ayırması kolay ve kazancı net:
- `app/prompts.py` — `SYSTEM_PROMPT`, `build_user_prompt`, `build_context`
- `app/pipeline.py` — `prepare_query`, `verify_and_finalize`
- `app/api/` — route'lar

### 4.6 Biçimlendirme
Dikey boşluk kullanımı çok agresif: tek bir dict literal'i 30+ satıra
yayılıyor (`app/opensearch/documents.py:get_documents` gövdesi buna örnek).
1255 satırlık `main.py`'nin kabaca yarısı boş satır. Etkisi somut: ekranda
aynı anda daha az mantık görünüyor, diff'ler gerçekte olandan büyük
görünüyor. `black` / `ruff format` ile tek bir standarda bağlamak, kod
gözden geçirmeyi hissedilir biçimde kolaylaştırır.

İkinci bir tutarlılık noktası: tanımlayıcılarda Türkçe/İngilizce karışık
(`kalan`, `secilen`, `tampon`, `bekleyen` ile `child_hits`, `parents`,
`budget` yan yana). Proje tek kişilikse sorun değil; ekip büyüyecekse bir
dil seçmek gerekir.

---

## Öncelik sırası

| # | Bulgu | Etki |
|---|---|---|
| 1 | Judge'a context dışı kaynakların verilmesi (2.1) | Yanlış FAIL/REVISION — doğruluğu doğrudan bozuyor |
| 2 | Kimlik doğrulama yokluğu (1.1) | Dışa açılınca veri kaybı |
| 3 | `last_timings` thread-safe değil (3.1) | Eşzamanlı kullanımda yanlış ölçüm |
| 4 | DOCX tabloları ve `size: 1000` sınırı (2.4, 2.5) | Sessiz veri kaybı |
| 5 | `app/test_*.py` + pytest eksikliği (4.1, 4.2) | Test altyapısı fiilen çalışmıyor |
| 6 | Embedding query/passage ayrımı (2.6) | Doğrulanırsa en büyük recall kazancı |
| 7 | Chunk overlap (2.3) | Ölçülebilir recall kazancı |

İlk üçü birkaç saatlik iş ve hepsi mevcut testlerle doğrulanabilir.
