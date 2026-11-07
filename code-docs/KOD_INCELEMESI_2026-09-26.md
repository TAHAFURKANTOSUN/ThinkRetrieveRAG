# Kod İncelemesi — 2026-09-26

Kapsam: `c950fa2 thinkretrieve entegrasyonu` commit'indeki kodun tamamı
(`app/`, `tools/`, `frontend/`, `tests/`).

Yöntem:
- Tüm kod okundu.
- Bulgular sahte OpenSearch/GLM ile küçük deneylerle yeniden üretildi.
- Arayüz headless Chromium'da sahte bir backend'e karşı çalıştırıldı.
  SSE akışı bayt bayt bölünerek de gönderildi.
- `mcnemar_p`, `scipy.stats.binomtest` ile karşılaştırıldı.

Test durumu: 6 paketin tamamı geçiyor, **372/372**.

- hybrid 37
- chunking 58
- bench_metrics 31
- qa_memory 110
- verifier 89
- thinkretrieve 47

Etiketler:
- **[D]** Doğrulandı: çalıştırılıp gösterildi.
- **[O]** Olası: kod okunarak çıkarıldı.

## Özet

| Öncelik | Adet | Konu |
|---|---|---|
| YÜKSEK | 4 | Örnek hafızasında onay kapısı delinmesi, ölçüm verisinin bütünlüğü |
| ORTA | 10 | İçerik kaybı, kesik cevap, GLM format düşüşü, ölçüm adaleti, arayüz yarışları |
| DÜŞÜK | ~20 | Kenar durumlar, küçük tutarsızlıklar |

**Sıradaki adım benchmark'ı yeniden üretip koşmak** (`bench_generate` →
`qa_seed --doc` → `bench_run --modes tts,sicl,rand,tr`). Bu yüzden 2–4
numaralı YÜKSEK bulgular ve 8–9 numaralı ORTA bulgular o koşudan önce
düzeltilmeli. Aksi halde çıkan tablo yanlış sorular üzerinden hesaplanmış
olur.

---

## YÜKSEK

### 1. Otomatik kayıt, elle düzeltilmiş/onaylı örneğin üzerine yazıyor [D]

**Yer:** `app/qa_memory.py:381-411` (`add_example`), `app/main.py:870-892`
(`remember_answer`)

Canlı sohbette PASS alan bir cevap, aynı soru kimliğine (`qa_id_for`)
sahip mevcut kaydın **üzerine yazılıyor**. `QA_AUTO_APPROVE=false` olsa
bile önceki kayıt onaylıysa durum "approved" kalıyor. Bu yüzden
incelenmemiş canlı cevap, hiçbir admin onayı olmadan hemen örnek olarak
kullanılmaya başlıyor.

Deney (`QA_AUTO_APPROVE=false`):

```
once : manual   approved  "ELLE DUZELTILMIS: Kira sozlesmesi yazili..."
sonra: verified approved  "CANLI (incelenmemis) cevap: kiraci her z..."
created_at 1000 -> şimdiki zaman
```

İki ek etki var:
- `source`, `documents` ve `created_at` da ezilir.
- `status` alanı olmayan eski kayıtlar ters yönde bozulur. Bu kayıtlar
  bugüne kadar onaylı sayılıyordu (arama yalnızca `pending` olanları
  dışlıyor). Aynı soru canlıda PASS alınca cevapları değişiyor,
  kendileri `pending` durumuna düşüyor ve aramadan kayboluyor. Deneyde
  doğrulandı.
- `public_qa` bu durumda arayüze `stored_pending: true` gönderiyor
  (`main.py:906`). Oysa kayıt aslında onaylı olarak yazıldı.

**Öneri:** Kayıt zaten varsa ve kaynağı `manual`/`generated` ya da durumu
onaylıysa otomatik kayıt ona dokunmasın. Yalnızca kullanım sayacı
güncellenebilir. Canlı cevap istenirse ayrı bir `pending` öneri olarak
saklansın, örneğin `proposed_answer` alanında ya da ayrı bir kimlikle.

### 2. Benchmark sonuçları bayat satırlarla karışıyor [D]

**Yer:** `tools/bench_run.py:551-579` (resume), `ozetle` (~969),
`tools/bench_generate.py:567, 594, 604`

- `--resume` satırları yalnızca `id` ile eşliyor. `ozetle` ise
  `results.jsonl` içindeki her satırı, güncel veri setine bakmadan
  özetliyor.
- `bench_generate` `dataset.jsonl` ve **gözden geçirilmiş**
  `dataset_review.csv` dosyalarını **yedek almadan** eziyor, kimlikleri
  de `q0001`'den yeniden başlatıyor.

Deney: set aynı kimliklerle yeniden üretilip `--resume` ile koşuldu.
Çıktı "3 soru zaten yapilmis, 1 soru calistirilacak" oldu ve
`summary.json` 3 ESKİ soruyu 1 yeni soruyla birleştirdi. CSV'de elle
reddedilmiş `q0001,0` satırı `q0001,1,<yeni soru>` oldu.

**Öneri:**
- `bench_generate` yazmadan önce `.bak.<zaman>` alsın, tıpkı `bench_gold`
  gibi.
- Her sonuç satırına sorunun içerik özeti yazılsın, örneğin
  `sha1(soru + altin_cevap)`. Resume ve `ozetle` bu özeti tutmayan ya da
  artık veri setinde olmayan satırları atlasın.

### 3. Puanlama başarısız olunca soru "yapıldı" sayılıyor [D]

**Yer:** `tools/bench_run.py:430-443, 561`

GLM puanlaması başarısız olabiliyor. Örneğin OpenRouter'ın ücretsiz
günlük kotası (50) bitebilir. Her soru 1 + mod sayısı kadar GLM çağrısı
harcıyor. Puanlama başarısız olunca satır `dogru_*=None` ile yazılıyor
ve tamamlanmış sayılıyor.

- `--resume` bu satırları bir daha puanlamıyor, oysa `cevap_<mod>` zaten
  kayıtlı.
- Koşu durmuyor. Mod başına yaklaşık 60 sn T1 zamanı harcamaya devam
  ediyor.

Deneyde kota 4 puandan sonra bitti. 5 satır da yazıldı. Kota geri
geldiğinde resume 0 soru çalıştırdı ve özette mod başına n=2 kaldı.

**Öneri:**
- `puan_durum_<mod>` "ok" değilse satır tamamlanmamış sayılsın.
- Ayrı bir `--regrade` bayrağı yalnızca puanlamayı tekrarlasın. Bunu
  kayıtlı cevaplardan yapsın, T1 çağrısı olmadan.
- Kota hatasında (`rate_limited_day`) koşu durdurulsun.

### 4. CSV'deki altın cevap düzeltmeleri yok sayılıyor, sonra siliniyor [D]

**Yer:** `tools/bench_gold.py:180-184, 269-273`,
`tools/bench_run.py:88-117`

Her iki araç da kullanıcıya "`altin_cevap`'ı CSV'de düzelt" diyor. Ama:

- `bench_run` altın cevabı yalnızca JSONL'den okuyor.
- `bench_gold` CSV'den yalnızca `keep` değerini alıyor, sonra CSV'yi
  JSONL'den yeniden yazıyor. Böylece düzeltme kalıcı olarak kayboluyor
  (yedek dışında).

Deney: CSV'ye "DUZELTILMIS…" yazıldı. Puanlama yine "YANLIS…" ile
yapıldı. `bench_gold` çalışınca CSV tekrar "YANLIS…" oldu.

**Öneri:** Ortak bir `veri_seti_oku()` yazılsın. CSV'deki `keep` ve
`altin_cevap` JSONL'nin üzerine uygulansın. Üç araç da
(`bench_run`, `bench_gold`, `qa_decontam`) bunu kullansın. Böylece 9.
bulgudaki tutarsızlık da çözülür.

---

## ORTA

### 5. `strip_citations` içerik siliyor [D]

**Yer:** `app/qa_memory.py:266-288`

- `_ATIF_KAYNAK_N` (`\bKAYNAK\s*\d+\b[^\n]*`) "KAYNAK n" ifadesinden
  sonra satırın **geri kalanını** siliyor.
- `_ATIF_PARANTEZ` içinde "belge" ya da "kaynak" geçen her parantezi
  siliyor.

```
"KAYNAK 1'e göre dava beş yıllık zamanaşımına tabidir ve süre ..."  ->  ''
"Senet (adi belge niteliğinde) tanzim edilir."  ->  "Senet tanzim edilir."
"Kira bedeli (kaynak: sözleşme) aylık ödenir." ->  "Kira bedeli aylık ödenir."
```

Örneklerin "Çözüm yolu" kısmı boşalabilir ya da anlam kaybedebilir.

**Öneri:**
- Yalnızca köşeli ya da parantezli atıf kalıplarını silin:
  `\[KAYNAK\s*\d+[^\]]*\]`, `\(KAYNAK\s*\d+[^)]*\)`, `KAYNAK\s*\d+'?(e|a|de|da)?\s+göre,?`.
- Parantez kuralı yalnızca `(… sayfa N …)` / `(… s. N …)` biçimine
  uygulansın.
- Sonuç çok kısalırsa (örneğin orijinalin %50'sinden az) orijinal metin
  kullanılsın.

### 6. Kesik ikinci tur/revizyon, tam ara cevabın yerine geçiyor [D kod / O etki]

**Yer:** `app/main.py:751-784` (`refine_step`), `:646-676` (revizyon),
`app/t1_client_streaming.py:361-368`

- `main.py` T1'in `finish_reason` / `truncated` alanlarına **hiç
  bakmıyor**. Bu alanlar için grep sonucu boş.
- İkinci tur hem ANA NOKTALAR hem CEVAP üretiyor ve `T1_MAX_TOKENS`
  varsayılanı 768. Uzun bir ara cevabın ardından CEVAP yarıda
  kesilebilir. Kesik metin, tam olan ara cevabın yerine `replace` ile
  kullanıcıya gider. Aynısı revizyonda ve kopan akışta da oluyor
  (≥200 karakter kısmi cevap "başarılı" dönüyor).

`parse_refined` kenar durumları [D]:

```
"ANA NOKTALAR:\n- ...\n\nCEVAP:"        -> son cevap "CEVAP:"
"ANA NOKTALAR:\n\n- a\n- b"             -> son cevap "- a\n- b" (noktalar cevap sanılıyor)
"...CEVAP:\nKiracı yazılı yapar.\nCevap: evet" -> "evet"   (asıl cevap atılıyor)
```

**Öneri:**
- `finish_reason == "length"` ya da `truncated` gelirse ikinci tur
  sonucu reddedilsin, ara cevap korunsun. Revizyon için de aynısı
  geçerli.
- `parse_refined` **ilk** CEVAP başlığını kullansın.
- Cevap 20 karakterden kısaysa ya da yalnızca başlıktan oluşuyorsa
  `None` dönsün.
- İkinci tur çağrısına ayrı ve daha yüksek bir `max_tokens` verilsin.

### 7. İlgisiz bir HTTP 400, GLM'in yapılandırılmış çıktısını kalıcı kapatıyor [D]

**Yer:** `app/glm_client.py:596-619`

`auto` modda her 400/422 bir format düşüşü sayılıyor ve `_set_level` ile
**süreç boyunca** kalıcı oluyor. Bağlam aşımı, geçersiz model adı gibi
formatla ilgisiz bir 400 bile tek çağrıda iki basamak indiriyor.

```
gönderilen formatlar: ['json_schema', 'json_object', None]
sonraki çağrılar için seviye: none
```

Bundan sonra sunucu yeniden başlayana kadar hakem çağrıları `strict`
şema olmadan gider. Daha çok `invalid_json` çıkar.

**Öneri:**
- Yalnızca hata gövdesi `response_format`, `json_schema`, `structured` ya
  da `schema` içeriyorsa düşülsün.
- Kalıcı düşüş için aynı seviyede art arda 2 hata beklensin.

### 8. Modlar adil karşılaştırılmıyor [D]

**Yer:** `app/qa_memory.py:1070-1093` (`_fit_prompt`),
`tools/bench_run.py:284-289, 392-425, esik_taramasi 234-265`

- **Farklı context:** 9000 karakterlik context ile her modun gördüğü
  context uzunluğu:

  | Mod | Context |
  |---|---|
  | st | 9000 |
  | tts | ~7600 |
  | tr / rand | ~5000 |

  TR ile TTS arasındaki fark, örneklerin etkisiyle context kırpmasının
  etkisini birbirine karıştırıyor. Altın parent KAYNAK 3/4'teyse
  yalnızca tr'de kesilebilir.
- **Farklı payda:** Bir modun T1 çağrısı başarısız olursa soru o modun
  paydasından düşüyor. Canlı sistemdeki gibi ara cevaba geri düşülmüyor.
  Uzun prompt'lu sicl/tr 4000 token sınırına daha sık takıldığı için
  bu kayıp rastgele değil. Deneyde st %60 (n=10), tr %100 (n=6) çıktı;
  eşleştirilmiş McNemar ise 0 yardım / 0 zarar, p=1 verdi.
- **Eşik taraması:** tr eşiksiz koşuyor ve en iyi 2 örneği veriyor.
  Tarama ise yalnızca en iyi 1 örneğin benzerliğine bakıyor. 0.65 ve
  0.31 benzerlikli iki örnek birlikte kullanıldı, tarama bunu "0.60
  eşiğinde canlı sonuç" diye saydı.

**Öneri:**
- Tüm modlar için context aynı bütçeye (en küçük olana) sabitlensin,
  ya da `REFINE_MAX_PROMPT_CHARS` ölçümde yükseltilsin.
- Başarısız mod cevabı st cevabına geri düşsün ve ayrı bir sütunda
  sayılsın.
- tr ölçümü canlıdaki eşikle (ya da taranan her eşik için ayrı) yapılsın.

### 9. Sızıntı kontrolü ile ölçüm farklı soru kümelerine bakıyor [D/O]

**Yer:** `tools/bench_run.py:88-117`, `tools/qa_decontam.py:66-73, 104`

- CSV yokken `bench_run` JSONL'deki `keep=0` işaretini yok sayıyor, ama
  `qa_decontam` ve `qa_seed` sayıyor. Mevcut veri setinde bench 58 soru
  ölçüyor, dekontaminasyon 56 soruya bakıyor. `q0011` ve `q0037`
  ölçülüyor ama hiç dekontamine edilmiyor. [D]
- `keep` değeri de tutarsız okunuyor. `FALSE` (Excel çıktısı) ve `0.0`
  "tut" sayılıyor, boş hücre "ele" sayılıyor. [D]
- `altin_cevap` yoksa (mevcut setin tamamında durum bu) test tarafı
  yalnızca soruyu kodluyor, hafıza tarafı soru+cevabı. Kosinüs
  sistematik olarak düşük çıkıyor ve yakın ifade sızıntıları 0.90
  eşiğinin altında kalıyor. [O]
- `qa_seed`, benchmark'ın `beklenen_parent_id` pasajlarından da örnek
  üretebiliyor. Retrieval kaçırdığında tr/sicl cevabı örnekten
  alabilir. [O]

### 10. Arayüz: düzenleme penceresi yanlış örneğe yazabiliyor [D]

**Yer:** `frontend/app.js:2317-2361` (`openMemoryModal`)

Gelen GET cevabı `memState.editing` ile karşılaştırılmıyor. Senaryo:
A'nın düzenleme penceresi açılır, GET yavaştır. Kullanıcı pencereyi
kapatıp B'yi açar. B'nin cevabı önce, A'nınki sonra gelir. Pencerede
A'nın metni durur, ama Kaydet `PUT /api/v1/qa/<B>` gönderir. B'nin
kaydı A'nın metnini alır. A'nın kimliği boştaysa B, A'nın kimliğine
taşınıp siliniyor.

Aynı tür yarış liste aramasında da var (`app.js:2109-2136`). Yavaş
gelen eski arama cevabı yeni aramanın sonuçlarını eziyor [D].

**Öneri:** Her istek için bir sayaç (`reqId`) tutulsun. Cevap geldiğinde
güncel değilse yok sayılsın.

### 11. Arayüz: boş `cleaned_answer` ham `<think>` metnini bırakıyor [D]

**Yer:** `frontend/app.js:1336`, `app/main.py:1072`

Çıktı yalnızca kapanmamış bir `<think>` bloğuysa backend
`cleaned_answer: ""` gönderiyor. `if (event.meta && event.meta.cleaned_answer)`
boş dizgeyi "yok" sayıyor:

- Balonda düşünme metni kalıyor.
- "Model boş cevap döndü" yedeği hiç devreye girmiyor.
- 👍 "örneklere ekle" düğmesi bu metni **onaylı** örnek olarak
  kaydedebiliyor.

Aynı düğme FAIL durumundaki "belgelerde bilgi yok" mesajı için de
çıkıyor.

**Öneri:**
- Koşul `"cleaned_answer" in event.meta` olsun.
- 👍 düğmesi yalnızca `verdict === "PASS"` iken gösterilsin.

### 12. Arayüz: toplu yükleme ilk hatada kilitleniyor [D]

**Yer:** `frontend/app.js:518-554`

Senaryo: [a.pdf, büyük.pdf (413), c.pdf] yüklenir. a yüklenir, büyük.pdf
hata verir, c hiç gönderilmez. a kuyrukta kalır. Tekrar denemede a 409
("zaten yüklü") döner ve döngü yine durur. Kuyruk elle temizlenene kadar
yükleme ilerlemiyor.

**Öneri:** Hata veren dosya işaretlenip atlansın, başarılı olanlar
kuyruktan çıkarılsın, sonda belge listesi yenilensin.

### 13. Hakem: FAIL iki farklı durumu birleştiriyor [O]

**Yer:** `app/verifier.py:144-147, 589-620`, `app/main.py:625-632`

FAIL iki durumu kapsıyor: "context yetersiz" ve "cevap tamamen
desteksiz". İkinci durumda context cevabı içerse bile kullanıcı
"belgelerde yeterli bilgi yok" mesajını görüyor ve revizyon denenmiyor.

İki ek sorun var:
- Mesaj GLM'in `corrected_answer` alanından geliyorsa doğrulanmadan
  gösteriliyor.
- İkinci tur (ThinkRetrieve) cevabı FAIL alırsa, PASS alabilecek ara
  cevaba geri dönülmüyor. İkinci tur canlıda cevabı kötüleştirebilir ve
  bunun bir telafisi yok.

**Öneri:**
- Şemaya `context_sufficient` alanı eklensin. Yetersizlik yoksa FAIL
  revizyona yönlendirilsin.
- İkinci tur FAIL alırsa ara cevap da doğrulansın, ya da ikinci tur
  cevabı yalnızca PASS alırsa kullanılsın.

### 14. `find_similar`: dışlanan kayıtlar aday havuzunu dolduruyor [O]

**Yer:** `app/qa_memory.py:508-517`

kNN önce `k·3 + len(exclude)` (15) aday getiriyor. `must_not` (pending,
dışlanan kaynaklar) ancak **bundan sonra** uygulanıyor. Otomatik kayıtla
biriken `pending` kayıtlar, sık sorulan soruların en yakın komşuları.
Ölçümde `benchmark` kaynaklı kayıtlar da test sorularının en yakın
komşuları. Bu kayıtlar havuzu doldurunca onaylı örnekler dışarıda
kalıyor ve `tr_benzerlik` düşük ölçülüyor.

**Öneri:** Lucene motoru verimli filtrelemeyi destekliyor. Filtre kNN'in
içine taşınsın:
`{"knn": {"embedding": {"vector": v, "k": aday, "filter": {"bool": {"must_not": [...]}}}}}`.

---

## DÜŞÜK

**Çekirdek**
- `public_qa`: Önceki adım başarılı olsa bile sonraki adımdaki bir hata
  `refine_failed` bayrağını koyuyor (`main.py:909`). Yalnızca
  `QA_MAX_STEPS>1` olduğunda görülür. `bench_run` da aynı durumda
  1. adımın başarılı cevabını atıyor (`bench_run.py:407-422`).
- `_fit_prompt`: Soru çok uzunsa context tabanı
  (`REFINE_MIN_CONTEXT_CHARS`) toplam sınırı aşıyor. T1 isteği
  reddediyor ve ikinci tur sessizce kayboluyor.
- `reranker_client.rerank`: Sonuç `top_k`'ya kırpılmıyor ve skora göre
  sıralanmıyor. Sunucu tüm adayları döndürürse 120 child ve 120 parent
  sorgusu oluşur (`reranker_client.py:217-258`).
- `delete_examples`: Index yoksa 500 veriyor. Belge silinince o belgeden
  üretilen örnekler hafızada kalıyor.
- Yükleme ad kontrolü `get_documents()` kullanıyor (terms `size: 1000`).
  1000 belgenin üstünde isim çakışması kaçar.
- `glm_client.health()`: `max_tokens=32` ile reasoning modelleri
  kesilir. Servis çalışsa bile "unavailable" görünebilir.
- `MURSIT_DEVICE` varsayılanı `cuda`. CUDA'sız makinede açık bir hata
  mesajı yok.

**Araçlar**
- `bench_run.py:713`: `beklenen_chunk_id` olmayan kayıtta `KeyError`
  veriyor, oysa `altin_kontrol` bu durumu tolere ediyor [D].
- `bench_gold`: Altın cevap `kaynak_metin` üzerinden üretiliyor, bu da
  child'ın ilk 600 karakteri (child en fazla 900 karakter). Mevcut
  setteki 58 kaydın 56'sında metin kesik [D].
- `bench_generate`: Orta/zor sorular parent metninden yazılıyor, ama
  altın hedef tek bir child. Kardeş child bulunduğunda chunk
  düzeyindeki recall bunu kaçırma sayıyor [O].
- `size=n*4` / `n*12` 10000'i aşarsa hata veriyor. `qa_decontam` soru
  başına yalnızca 10 komşuya bakıyor.

**Arayüz**
- Doğrulayıcı kapalıyken "…gözden geçiriliyor" durum satırı temizlenmiyor
  (`app.js:1308-1311`). Bu satırı yalnızca `verification` olayı
  temizliyor [D].
- Cevap akarken Enter'a basmak yeni soruyu göndermiyor, mevcut cevabı
  durduruyor [D].
- Son sayfadaki tek satır silinince pager "26–25 / 25" gösteriyor [D].
  Filtre ya da sayfa değişince seçim korunuyor ve toplu silme görünmeyen
  satırları siliyor [O].
- Belgeler sayfasındaki "↻ Yenile" düğmesine bağlı bir dinleyici yok [D].
- `onclick="deleteDocument('${item.id}')"` kaçışsız. Kimlikler uuid4
  olduğu için bugün istismar edilemez. `data-id` ve delegasyona
  geçilmesi iyi olur.
- `index.html:465,472` hâlâ `.doc` kabul ediyor, oysa backend
  reddediyor. `verification.revision_failed` alanı arayüzde
  kullanılmıyor.

**Depo**
- Çalışma ağacındaki 67 dosya yalnızca satır sonu (CRLF) farkı yüzünden
  "M" görünüyor. `git diff --ignore-cr-at-eol` boş.
  `.gitattributes` (`* text=auto eol=lf` ya da `eol=crlf`) ve tek
  seferlik `git add --renormalize .` bunu kalıcı çözer.
- Önceki incelemeden açık kalanlar:
  - `retrieval.last_timings` thread-safe değil. Yeni kod `timings`
    dönüşünü kullanıyor.
  - DOCX tabloları okunmuyor.
  - `print` ve `logging` karışık kullanılıyor.
  - `app/test_*.py`.

---

## Sağlam bulunanlar

- `mcnemar_p`: b,c ≤ 39 ve n=1300 için `scipy.stats.binomtest` ile birebir.
- SSE ayrıştırma sağlam:
  - bayt bayt bölünmüş UTF-8,
  - tek parçada birden çok olay,
  - CRLF satır sonları,
  - `done`'dan sonra gelen `replace`,
  - kısmi metinden sonra gelen `error`.
- XSS: Sunucu, LLM ve belge metinlerinin tamamı `escapeHtml` ya da
  `textContent` üzerinden geçiyor. `<img onerror>` denemesi metin olarak
  göründü.
- `qa_id` her yerde `encodeURIComponent` ile, sorgu dizgeleri
  `URLSearchParams` ile kuruluyor.
- `update_example` kimlik değişimi (yeni kayıt + eskisini silme),
  `reembed_all` sayfalaması, `approve_examples`.
- `qa_decontam --apply` eşik yönü tutarlı: `>` siliyor, `<=` tutuyor.
  Yalnızca bulunan kimlikler siliniyor.
- `Yavaslatici` / `HizSiniri`, 429 kapsam ayrımı (dakika/gün/upstream).
- RRF, parent sırasının korunması, `rerank_ok` / `bm25_ok` bayrakları,
  yükleme yarıda kalınca yetim chunk temizliği.

## Önerilen sıra

1. **Ölçümden önce:**
   - 1 (onay kapısı)
   - 2, 3, 4 (bench veri bütünlüğü)
   - 8 ve 9 (mod adaleti, ortak veri seti okuyucusu)
2. **Canlı kalite:**
   - 5 (`strip_citations`)
   - 6 (kesik cevap)
   - 7 (GLM format düşüşü)
   - 13 (FAIL ayrımı)
   - 14 (kNN filtresi)
3. **Arayüz:** 10, 11, 12, ardından düşük öncelikli kalemler.


---

## Durum (2026-09-26, aynı gün)

Ölçümü bozan bulgular düzeltildi: **1, 2, 3, 4, 8, 9** ve bunlara bağlı
düşük öncelikliler (`bench_run` `beklenen_chunk_id` KeyError, tr'de sonraki
adım hatasının önceki adımı silmesi, `qa_decontam` 10 komşu / 10000 sınırı,
kNN sonrası filtre — bulgu 14). Ayrıntı: `THINKRETRIEVE_UYUM_RAPORU.md` §8.1,
`BENCHMARK.md`. 6 takımda 427 test geçiyor.

Açık: 5, 6, 7, 10–13 ve kalan düşük öncelikli kalemler.
