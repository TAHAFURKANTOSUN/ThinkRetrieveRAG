# RAG Benchmark

Mevcut pipeline'ı olduğu gibi ölçer — ablasyon/karşılaştırma yok.
Üç boyut: **retrieval doğruluğu**, **cevap kalitesi**, **gecikme**.

## Üç adım

```bash
# 0. Hangi belgeler var?
python tools/bench_generate.py --list-docs

# 1. Veri seti üret — tek bir PDF'ten
python tools/bench_generate.py --doc "Özel Hukuk" --n 100

# 2. dataset_review.csv'yi aç, kötü soruların keep=0 yap

# 3. Çalıştır ve raporla
python tools/bench_run.py --limit 5      # önce küçük dene
python tools/bench_run.py                # tam koşu
python tools/bench_report.py
```

### Belge seçimi

`--list-docs` index'teki belgeleri chunk sayılarıyla listeler:

```
BELGE                                                CHUNK
==================================================================
Hukukun Temel Kavramları - Notlar.pdf                  412
Özel Hukuk Ve Hukuk Usulü.pdf                          287
```

`--doc` tam ad istemiyor; **ad parçası yeter ve Türkçe karakter /
büyük-küçük harf duyarsız**:

```bash
--doc "ozel hukuk"      # → Özel Hukuk Ve Hukuk Usulü.pdf
--doc "NOTLAR"          # → Hukukun Temel Kavramları - Notlar.pdf
--doc "hukuk"           # → HATA: birden fazla eşleşti, listeler
```

Seçilen belge `dataset_meta.json`'a yazılır, oradan `summary.json`'a
ve HTML raporun başlığına taşınır — hangi kapsamda ölçtüğün rapordan
belli olur.

**Not:** `--doc` verirsen `--n`'i belgenin chunk sayısına göre ayarla.
287 chunk'lı bir belgeden 150 soru istersen, üstelik 250 karakterin
altındakiler elenince istediğinden az soru çıkar — script uyarır.

`--doc` vermezsen eski davranış: tüm index'ten örneklenir.

## Ground truth nereden geliyor

`bench_generate.py` index'ten rastgele child chunk çekip GLM'e
"bu metinden cevaplanabilecek bir soru yaz" diyor. Soru chunk'ın
**kendisinden** türediği için hangi chunk'ın doğru cevap olduğu
tanım gereği biliniyor — retrieval metrikleri için bu yeterli.

Sentetik soruların gerçek kullanıcı sorularından kolay olma
eğilimi var. İki otomatik koruma var:

**Gürültü filtresi** — ön kapak, içindekiler, açıklamalar,
kaynakça ve modül tanıtımı chunk'ları hiç seçilmiyor. İlk
denemede 58 sorunun 8'i bu bölümlerden gelmişti ("İkinci
öğrenme faaliyetinin başladığı sayfa numarası kaçtır?" gibi).

**Kopyalama kontrolü** — soru ile kaynak metin arasında 5
kelimelik birebir örtüşme aranıyor; oran %15'i aşarsa soru
reddedilip GLM'e "kelime kopyaladın, yeniden yaz" denerek
tekrar üretiliyor. Bu şart olmadan sorular chunk'tan kopya
çıkıyor ve retrieval trivial hale geliyor — ilk koşuda
bulunan 19 sorunun **19'u da rank 1'de** gelmişti, bu işaretti.

Elle eleme adımı hâlâ gerekli: metne bağımlı ("yukarıdaki
paragrafta") ve aşırı genel soruları at.

Hepsini tek tek okuma. 20-30 tanesini örnekle; kalite iyiyse
gerisini geç. Amaç sistematik bozuk soruları elemek.

## Ölçülenler

**Retrieval** — doğru chunk döndürülen sonuçlarda kaçıncı sırada?

| Metrik | Anlamı |
|---|---|
| Recall@k | doğru chunk ilk k içinde mi |
| MRR | 1 / doğru chunk'ın sırası, ortalaması |
| NDCG@k | sıra duyarlı kalite (rank 1 = 1.0, rank 2 = 0.63) |
| Parent hit | doğru parent T1'e giden context'e girdi mi |
| Ortak aday | vector ve BM25'in ikisinin de bulduğu chunk sayısı |

`Parent hit` en kritik olanı: doğru chunk rank 3'te bulunsa bile
parent'ı context'e girmediyse T1 o bilgiyi göremez.

**Cevap kalitesi** — GLM verifier'ı hakem olarak kullanır.
Ekstra kod yok, zaten kurulu katman: PASS / NEED_REVISION / FAIL
dağılımı, grounded ve hallucination oranı.

**Gecikme** — her aşama ayrı: embedding, vector, bm25, fusion,
rerank, parent_fetch, T1, GLM. `retrieval.py` içindeki
`last_timings` sözlüğünden okunuyor; API değişmedi.

## Süre

| Mod | 150 soru |
|---|---|
| `--no-answer` (sadece retrieval) | ~5 dakika |
| tam (T1 + GLM) | ~2 saat |

T1 cevap başına 30-60 sn. Kaggle session'ının açık kalması gerekir.
Kopmaya karşı `--resume` var — `results.jsonl`'de olanları atlar.

## Çıktılar

```
benchmark/dataset.jsonl        üretilen sorular
benchmark/dataset_meta.json    hangi belgeden, kaç soru
benchmark/dataset_review.csv   elle gözden geçirdiğin dosya
benchmark/results.jsonl        ham sonuçlar (resume için)
benchmark/results.csv          tablo
benchmark/summary.json         özet metrikler
benchmark/report.html          grafikli rapor
```

`report.html` tek dosya, harici bağımlılığı yok, açık/koyu tema
destekliyor ve her grafiğin altında tablo görünümü var.

## Nasıl okunur

**Recall@5 düşükse** retrieval sorunu — `BM25_WEIGHT`, `RRF_K`,
`candidate_k` ayarlarına bak, `tools/check_analyzer.py` çalıştır.

**Recall iyi ama PASS düşükse** sorun T1 tarafında — context'e
doğru bilgi giriyor ama model kullanamıyor. `MAX_CONTEXT_CHARS`
ve system prompt'a bak.

**Hallucination yüksekse** GLM belgede olmayan iddialar
yakalıyor. `MIN_PASS_CONFIDENCE`'ı yükseltmeyi düşün.

**"Hiç bulunamayan" yüksekse** ya chunking ya embedding sorunu;
o soruların `kaynak_metin`'ine bakıp chunk'ların anlamlı bütünler
olup olmadığını kontrol et.

## Not

Ablasyon (vector-only vs hibrit, reranker'lı vs reranker'sız)
istemedin ama altyapı hazır: `.env`'de `HYBRID_ENABLED=false`
yapıp `bench_run.py`'yi tekrar çalıştırırsan iki `summary.json`
karşılaştırılabilir.


## ThinkRetrieve karşılaştırması (cevap doğruluğu)

Makaledeki (arXiv:2608.10928, Tablo 1) düzen: aynı soru, aynı retrieval ve aynı
bağlamla beş mod; her biri **altın cevaba göre** GLM hakemiyle doğru/yanlış.

| Mod | Ne yapar |
|---|---|
| `st` | Tek tur (bugünkü ara cevap) |
| `tts` | Örneksiz ikinci tur: "tekrar kontrol et" |
| `sicl` | 3 benzer örnek **ilk** istekte, tek tur |
| `rand` | Rastgele örnekle ikinci tur |
| `tr` | Benzer örnekle ikinci tur (ThinkRetrieve; QA–QA, `QA_MAX_STEPS`) |

Hazırlık (bir kez):

```bash
python tools/bench_generate.py --doc "..." --n 100   # altın cevaplı, zorluk katmanlı yeni set
#   ya da eski sete ekle:
python tools/bench_gold.py --drop-noise              # altın cevap + kapak/içindekiler sorularını ele
#   dataset_review.csv'de altin_cevap sütununu gözden geçir
python tools/qa_decontam.py --drop-source benchmark --apply   # örnek bankasını arındır
python tools/qa_decontam.py                          # denetim tablosu (max < 0.90 olmalı)
```

Koşu:

```bash
python tools/bench_run.py --modes tts,sicl,rand,tr --limit 20   # önce küçük
python tools/bench_run.py --modes tts,sicl,rand,tr              # tamamı
```

Maliyet: soru başına 5 T1 çağrısı (~5 dk T4'te) + 5 GLM puanlaması + 1 GLM
doğrulaması. 56 soru ≈ 4–5 saat; `--resume` ile kaldığı yerden devam eder.

Çıktı (`summary.json` → `modlar`):

- **dogruluk**: mod başına %.
- **karsilastirma**: `st→tr`, `tts→tr`, `rand→tr`… için yardım/zarar sayıları ve
  kesin McNemar p (makale Ek F).
- **zorluk**: kolay/orta/zor kırılımı (makalede kazanç zor sorularda).
- **esik_taramasi**: `tr` eşiksiz koşulur, ilk örneğin benzerliği kaydedilir;
  0.40–0.80 eşikleri için doğruluk ve ikinci turun tetiklenme oranı
  simüle edilir → `QA_MIN_SIMILARITY` seçimi.

**Okuma:** `tr`, `tts`'i ve `rand`'i geçmiyorsa kazanç örneklerden değil, ikinci
bir "kontrol et" turundan ya da şanstan geliyordur. Bu durumda örnek hafızası
yerine yalnızca `tts` benzeri bir ikinci tur yeterli olabilir.

**Sızıntı koruması:** koşu sırasında `benchmark` kaynaklı örnekler otomatik
dışlanır (`--allow-leak` ile kapatılır) ve her soru kendi kimliğiyle eşleşen
örneği göremez. Parafrazlara karşı koruma `qa_decontam.py`'dir.

