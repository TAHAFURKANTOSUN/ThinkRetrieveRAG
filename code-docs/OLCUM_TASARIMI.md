# Benchmark Ölçüm Tasarımı

Hangi testler uygulanıyor, neden, ve her birinin **söyleyemediği** ne.

İki ayrı katman var ve karıştırılmamalı:

| Katman | Ne | Nerede |
|---|---|---|
| **Ölçüm testleri** | Sistemin kalitesini ölçen metrikler | `tools/bench_run.py` |
| **Regresyon testleri** | O metriklerin doğru hesaplandığını koruyan testler | `tests/` — 102 kontrol |

İkincisi olmadan birincisi güvenilmez. Denetimde çıkan C1–C3 tam olarak buydu:
metrikler çalışıyordu ama **yanlış şeyi** ölçüyorlardı ve bunu fark etmenin bir yolu yoktu.

---

## KATMAN 1 — Ölçüm testleri

### 1.1 Retrieval

#### `recall@k` — k = 1, 3, 5, 10

**Ne cevaplıyor:** Doğru chunk, döndürülen ilk k sonucun içinde mi?

```
recall@k = |{ s : rank(s) ≤ k }| / N
```

**Neden dört farklı k:** Tek bir k yanıltıcı. `recall@1` ile `recall@5` arasındaki
fark doğrudan reranker'ın işini ne kadar iyi yaptığını söyler — aday havuzunda doğru
cevap var ama en üste çıkaramıyorsa bu fark açılır. `recall@10 ≈ recall@5` ise aday
sayısını artırmanın faydası yok demektir.

**Söyleyemediği:** Cevabın doğru olup olmadığı. Doğru chunk 1. sırada gelse bile T1
onu kullanmayabilir. Bunun için `parent_hit` ve cevap kalitesi katmanı gerekiyor.

#### `mrr` ve `ndcg@k`

```
mrr     = (1/N) · Σ 1/rank
ndcg@k  = 1/log₂(rank+1)   (rank ≤ k ise, değilse 0)
```

**Dürüst not — bu ikisi burada neredeyse aynı bilgiyi taşıyor.** Tek doğru belge
olduğu için IDCG = 1 ve NDCG doğrudan rank'ın bir fonksiyonuna indirgeniyor. Hem MRR
hem NDCG rank ile kesin azalan, yani **sıra bilgileri özdeş (Spearman = 1,0)**. Fark
sadece indirim eğrisinin dikliğinde:

| rank | 1 | 2 | 3 | 5 | 10 |
|---|---|---|---|---|---|
| MRR | 1,00 | 0,50 | 0,33 | 0,20 | 0,10 |
| NDCG | 1,00 | 0,63 | 0,50 | 0,39 | 0,29 |

MRR üst sıraları çok daha sert ödüllendiriyor. İkisini birden raporlamak zarar vermez
ama **ikisi ayrı kanıt değil** — bir yapılandırma diğerine göre MRR'de iyiyse NDCG'de
de iyidir, tersi olamaz. Raporda tek sayı isteniyorsa MRR yeterli.

#### Üç kademeli isabet — `chunk_hit` · `parent_hit` · `sayfa_hit`

Bu, denetimdeki C3 ve Ö4'ün sonucu. Tek bir isabet metriği iki ayrı hatayı gizliyordu.

| Metrik | Ne soruyor | Neden var |
|---|---|---|
| `chunk_hit` | Tam olarak beklenen child geldi mi? | Katı ölçüt, üst sınır |
| `parent_hit` | Doğru parent **context'e girdi mi**? | **Asıl metrik** — T1'in gerçekten gördüğü şey |
| `sayfa_hit` | Doğru belge+sayfa context'te mi? | Yumuşak ölçüt, alt sınır |

**Neden `chunk_hit` tek başına yetmiyor:** Parent-child mimarisinde aynı parent'ın
komşu child'ları çoğu zaman aynı bilgiyi paylaşıyor. Sistem "eşit derecede doğru ama
farklı" bir chunk döndürdüğünde katı ölçüt 0 puan veriyor. 58 soruda gözle telafi
edilir, 1000 soruda edilmez.

**Neden `parent_hit` düzeltildi:** Eskiden `retrieve()`'in döndürdüğü **tam listeye**
bakıyordu. Ama `MAX_PARENTS=4 < top_k=5` ve karakter bütçesi de kesiyor — 5. parent
hiçbir zaman context'e girmiyor ama `True` sayılıyordu. Artık `select_context_parents()`
ile gerçek context ölçülüyor.

**Üçünün birlikte okunması ne söyler:**

- `chunk_hit` düşük, `sayfa_hit` yüksek → **chunking sorunu**. Doğru bölge bulunuyor
  ama chunk sınırları anlamlı bütünler oluşturmuyor.
- `chunk_hit` ≈ `parent_hit` ≈ `sayfa_hit`, hepsi düşük → **retrieval sorunu**.
  Embedding ya da BM25 doğru bölgeyi hiç bulamıyor.
- `chunk_hit` yüksek, `parent_hit` düşük → **context penceresi sorunu**. Aşağıdaki
  metrik tam olarak bunu ölçüyor.

#### `context_penceresinde_kayip` — türetilmiş metrik

```
= |{ s : parent_aday_hit(s) ∧ ¬parent_hit(s) }| / N
```

Doğru parent aday listesindeydi ama `MAX_PARENTS` ya da `MAX_CONTEXT_CHARS` kesmesi
yüzünden T1'e hiç ulaşmadı. **Doğrudan aksiyon üreten tek metrik:** yüksekse
`MAX_PARENTS`'ı 4'ten 5'e çıkarmak ya da `MAX_CONTEXT_CHARS`'ı yükseltmek anında
kazanç sağlar. Retrieval'a hiç dokunmadan.

Bu ikisinin farkını raporlamak, `parent_aday_hit`'in tek başına raporlanmasından çok
daha faydalı — o yüzden ikisi de tutuluyor ama fark hesaplanıp ayrıca yazılıyor.

#### `hic_bulunamayan` ve `ortalama_rank`

`hic_bulunamayan` = doğru chunk döndürülen sonuçların hiçbirinde yok. `ortalama_rank`
**sadece bulunanlar üzerinden** hesaplanıyor — bulunamayanlar dahil edilseydi metrik
anlamsızlaşırdı (sonsuz rank). İkisi birlikte okunmalı: `ortalama_rank=1,2` ama
`hic_bulunamayan=%40` demek, "bulduğunda hemen buluyor, ama sık sık hiç bulamıyor" demek.

#### `ortalama_ortak_aday` — hibridin katkı sinyali

Vector ve BM25'in ikisinin birden bulduğu chunk sayısı. Sıfıra yakınsa iki retriever
tamamen farklı şeyler buluyor — RRF füzyonu gerçekten çalışıyor. Aday sayısına yakınsa
BM25 vector'ün bulduğunu tekrar buluyor, yani **hibrit ek bilgi katmıyor** ve
`BM25_WEIGHT` boşuna maliyet.

### 1.2 Sağlık — metrik değil, ön koşul

Bu blok denetimdeki C1'in sonucu ve **rapordaki ilk bakılacak yer.**

| Alan | Anlamı |
|---|---|
| `rerank_calisti` | Rerank soruların yüzde kaçında gerçekten çalıştı |
| `bm25_calisti` | BM25 yüzde kaçında çalıştı |
| `bozulmus_satir` | En az birinin geri düştüğü satır oranı |

**Neden gerekli:** `rerank()` zaman aşımına uğradığında `hits[:top_k]` döndürüyordu —
yani rerank *edilmemiş* vektör sırası. Sistem çökmüyor, sonuç üretiliyor, metrikler
hesaplanıyor. Ama ölçülen sistem amaçlanan sistem değil. Gerçek koşudan:

```
q0001   t_rerank=120.18   ← tam RERANKER_TIMEOUT
q0002   t_rerank= 68.38
q0003   t_rerank=  0.13   ← aynı koşu, aynı yapılandırma
```

Bu oranlar %95'in altındaysa altındaki bütün recall/MRR sayıları geçersiz. Metrik
değil, metriklerin geçerlilik koşulu.

`None` değeri **`%0` demek değil** — "o aşama hiç çalıştırılmadı" demek
(`HYBRID_ENABLED=false` gibi). Ayrımı korumak önemli, yoksa kapalı bir özellik bozuk
görünür.

### 1.3 Cevap kalitesi

GLM verifier hakem olarak kullanılıyor. Ekstra kod yok — zaten kurulu katman.

| Metrik | Ne ölçüyor |
|---|---|
| `verdict_PASS / NEED_REVISION / FAIL` | Hakem kararlarının dağılımı |
| `grounded` | Cevap context ile destekleniyor mu |
| `hallucination` | Context'te olmayan iddia var mı |
| `contradiction` | Cevap context ile çelişiyor mu |
| `ortalama_confidence` | Hakemin kendi güveni |

> **Dairesellik uyarısı — bu benchmark'ın en zayıf noktası.**
> Soruları yazan da GLM, cevapları yargılayan da GLM. Aynı model ailesi hem sınavı
> hazırlıyor hem notlandırıyor. Soru üretiminin kaçırdığı bir belirsizliği hakem de
> kaçırır; soru yazarken yaptığı yorumu hakem de doğru sayar.
>
> Bu sayılar **T1'in cevap kalitesi hakkında bir sinyal**, ama bağımsız bir ölçüm
> değil. Yayınlanacak bir sonuçta bunu açıkça belirtmek gerekir. Bağımsızlaştırmak
> için: hakemi farklı bir model ailesinden seç, ya da 50 soruluk bir alt kümeyi elle
> etiketleyip hakemle uyumunu (Cohen's κ) ölç.

`judge_calisti` ayrı raporlanıyor: GLM ulaşılamadığında ya da JSON döndüremediğinde o
satır cevap kalitesi hesabına girmiyor. `verifier_durumlari` sözlüğü hangi sebeple
kaç satırın düştüğünü gösteriyor (`unavailable`, `truncated`, `invalid_json`).

### 1.4 Gecikme

Sekiz aşama ayrı ayrı ölçülüyor: `embedding`, `vector_search`, `bm25_search`,
`fusion`, `rerank`, `parent_fetch`, `t1`, `glm`.

**Neden ortalama değil p50 + p95 + max:** Gecikme dağılımı simetrik değil.
Yukarıdaki rerank örneğinde ortalama ~63 sn çıkar ve bu hiçbir gerçek isteği tarif
etmez — istekler ya 0,1 sn ya 120 sn. p95 kuyruğu, p50 tipik durumu, `max` en kötü
durumu gösteriyor. Üçü birlikte dağılımın şeklini veriyor.

**Neden aşama aşama:** Uçtan uca 45 saniyeyse bunun 30'u T1 ise yapacak bir şey yok;
30'u rerank ise acil bir sorun var. Toplam sayı bu ayrımı gizliyor.

### 1.5 Dilimleme — asıl bilgi burada

Ortalamalar yanıltıcı. Her sonuç satırında dilimleme için gereken alanlar var:

| Alan | Hangi soruyu cevaplıyor |
|---|---|
| `ngram_ortusme` | **Benchmark anlambilimi mi ölçüyor, kelime örtüşmesini mi?** Düşük örtüşmeli (<%5) sorularda recall belirgin düşüyorsa sistem eşanlamlıyı değil birebir kelimeyi buluyor demektir. |
| `madde_terimleri` | `ARTICLE_BOOST=3.0` gerçekten yardım ediyor mu? Madde numarası içeren ve içermeyen soruların recall'unu karşılaştır. |
| `zorluk` / `tip` | GLM'in kendi etiketleri. Zayıf sinyal ama ücretsiz. |
| `beklenen_belge` | Tek bir belge sonuçlara hâkim mi? |
| `yapilandirma` | Farklı ayarlarla üretilmiş satırlar karışmış mı? |

`yapilandirma` her satıra yazılan bir hash (`hybrid/rrf_k/bm25_w/rerank_cand/top_k/…`).
Özet birden fazla imza görürse uyarı basıyor — eskiden farklı ayarlarla üretilmiş
satırların aynı `results.jsonl`'de karışması mümkündü ve fark edilmiyordu.

---

## Ne ölçmüyor — bilerek ya da bilmeyerek

Bu bölüm, sonuçları savunurken sorulacak soruların listesi.

### Cevaplanamaz soru yok — en büyük boşluk

`bench_generate.py` her soruyu bir chunk'tan üretiyor. Yani **her soru tanım gereği
cevaplanabilir.** Bir RAG sisteminin en kritik güvenlik özelliği — belgeler cevabı
içermiyorsa "bilmiyorum" demesi — hiç ölçülmüyor.

`verdict_FAIL` oranı raporlanıyor ama karşılaştırılacak bir ground truth yok: FAIL'in
doğru mu yanlış mı olduğunu bilmiyoruz.

**Eklemek zor değil — bir belgeyi dışarıda bırak:**

```bash
# 1. Bir belgeyi index'ten çıkar, sorularını ondan üret
python tools/bench_generate.py --doc "Ayrilan Belge" --n 100
mv benchmark/dataset.jsonl benchmark/dataset_negatif.jsonl

# 2. O belgeyi index'ten sil
curl -X DELETE localhost:8080/api/v1/documents/<id>

# 3. Koştur — doğru davranış: NO_CONTEXT_ANSWER ya da verdict=FAIL
```

Ölçülecek sayı: **yanlış cevap verme oranı** — belgede olmayan bir soruya emin bir
cevap üretilen satırların yüzdesi. Hukuk alanında bu, recall'dan daha kritik bir metrik.

### Diğer boşluklar

| Ölçülmüyor | Neden önemli |
|---|---|
| İnsan alaka etiketi | Ground truth tamamen sentetik. 50 soruluk elle etiketli bir alt küme hem hakemi hem soru üreticisini kalibre eder. |
| Çok adımlı sorular | Her soru tek chunk'tan cevaplanıyor. İki farklı maddeyi birleştirmeyi gerektiren soru yok. |
| Hakem güvenilirliği | GLM'in kararları hiç doğrulanmadı. Aynı soruyu iki kez sorup tutarlılığa bakmak ilk adım. |
| Eşzamanlılık altında gecikme | Ölçüm tamamen sıralı. Gerçek kullanımda paralel istekler var, `last_timings` zaten thread-safe değil (Ö6). |
| Belge çeşitliliği | Tek belge ölçüldüyse sonuç o belgenin diline özgü olabilir. `sonuclardaki_belgeler` bunu görünür kılıyor. |

---

## KATMAN 2 — Regresyon testleri

Ölçüm testleri sistemi ölçüyor. Bu testler **ölçümün kendisini** ölçüyor.

Gerekçe: C1–C6 hatalarının hiçbiri sistemi çökertmiyordu. Sessizce yanlış sayı
üretiyorlardı. Bir regresyon de sessiz olacaktır — o yüzden test şart.

Üçü de dış servis gerektirmez: OpenSearch, T1 ve GLM olmadan çalışır.

### `tests/test_chunking.py` — 34 kontrol

| Bölüm | Kontrol | Neyi koruyor |
|---|---|---|
| C4 | 5 | Kısa paragrafların sessizce silinmemesi. Doğrudan senaryo: 46 karakterlik bir madde + 880 karakterlik paragraf → ikisi de index'te olmalı. 20 ardışık kısa paragraf ve karışık desen de test ediliyor. |
| C5 | 9 | Her segmentin kendi başlığını alması. Üç başlıklı tek sayfada üç ayrı bölüm oluşmalı ve ilk paragraf **son başlığı almamalı** — eski hatanın ta kendisi ayrı bir kontrol. Bölümün sayfalar arası devam etmesi de test ediliyor. |
| C6 | 4 | Başlığın chunk metninde durması. Uzun bölüm birden fazla child'a bölündüğünde **hepsinde** önek olmalı ve önek tekrarlanmamalı. |
| İ5 | 10 | `is_heading` daraltması. Beş gerçek başlık `True`, beş cümle parçası `False` dönmeli. C5'ten sonra yanlış pozitif bir başlık paragrafı ikiye böleceği için bu testler kritik. |
| Genel | 6 | Boş sayfa, boş liste, sadece başlıktan oluşan sayfa; her child'ın parent'ının gerçekten var olması; `chunk_id` benzersizliği. |

### `tests/test_bench_metrics.py` — 31 kontrol

| Bölüm | Kontrol | Neyi koruyor |
|---|---|---|
| C2 ana senaryo | 8 | **Gerçek koşunun yeniden üretimi:** 5 soruda retrieval çalıştı, T1 tüneli koptu. Eski kod `recall@5=0.0` yazıyordu; test artık `%100` beklıyor. `cevap_gecerli=0`, `hata_t1=5`, `hata_retrieval=0` ayrı ayrı doğrulanıyor. |
| C2 retrieval hatası | 2 | Retrieval gerçekten çöktüğünde satırın **elenmesi** — düzeltme ters yöne kaçmasın. |
| C2 geriye dönük | 1 | Eski `hata` alanını taşıyan sonuç dosyaları hâlâ doğru okunuyor. |
| İ6 | 2 | Hiçbir satır geçerli değilse `summary.json`'a **dokunulmaması**. Önceki koşunun özeti korunmalı; `results.csv` yine de yazılmalı. |
| C1 sağlık | 3 | Bozulma oranlarının doğru hesaplanması (%60 rerank, %80 BM25, %60 bozulmuş satır). |
| C1 `None` | 1 | Çalıştırılmamış aşamanın `None` kalması, `%0` olmaması. |
| C3 | 4 | Aday listesinde olup context'e giremeyen parent'ın ölçülmesi. `parent_aday_hit=%100` iken `parent_hit=%50` → `context_penceresinde_kayip=%50`. |
| Yapılandırma | 1 | Karışık imzaların tespiti. |
| Yardımcılar | 9 | `ndcg_at_k`, `yuzde`, `persentil`, `rank_bul` — sıfır bölme, boş liste, bulunamama gibi kenar durumlar. |

### `tests/test_hybrid.py` — 37 kontrol (mevcut)

Denetimden önce vardı, düzeltmelerden sonra da geçiyor.

| Bölüm | Kontrol |
|---|---|
| Madde/kanun numarası tespiti | 8 |
| RRF füzyonu — formül, ağırlık, simetri, boş liste | 10 |
| BM25 sorgu gövdesi — filtre, boost, madde clause'ları | 7 |
| Uçtan uca `retrieve()` | 6 |
| BM25 hatası → vector-only geri düşüm | 3 |
| `HYBRID_ENABLED=false` | 2 |
| Parent sırası regresyonu | 1 |

Bu dosya `R.rerank`'i monkeypatch ediyor. C1 bayrakları bu yüzden `None` (bilinmiyor)
dönecek şekilde tasarlandı — yamalanmış bir rerank yanlışlıkla "başarısız" sayılmıyor.

---

## Hangisini ne zaman koşturursun

| Ne zaman | Komut | Süre |
|---|---|---|
| Her kod değişikliğinden sonra | `python -m tests.test_chunking`<br>`python -m tests.test_bench_metrics`<br>`python -m tests.test_hybrid` | saniyeler |
| Chunking'e dokunduysan | + index'i `--force` ile yeniden kur | dakikalar |
| Ayar denemesi (`BM25_WEIGHT`, `RRF_K`, …) | `bench_run.py --no-answer --resume` | 5–17 dk |
| Büyük değişiklikten sonra | `bench_run.py --resume` (200 soruluk alt küme) | ~2,5 saat |
| Yayınlanacak sonuç | + negatif kontrol seti + elle etiketli alt küme | yarım gün |

Ölçüm koşusuna başlamadan önce **regresyon testleri geçmeli.** Yoksa ölçtüğün şey
sistemin kalitesi değil, ölçüm kodundaki bir hata olabilir — denetimde tam olarak bu
oldu.
