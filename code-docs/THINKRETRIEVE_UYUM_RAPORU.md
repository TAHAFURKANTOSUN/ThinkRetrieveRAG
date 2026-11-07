# ThinkRetrieve Uyum Raporu — 2026-09-25

Kaynak makale: *ThinkRetrieve: Retrieval-Augmented Reasoning Traces for
Test-Time Scaling* (Singh vd., arXiv:2608.10928v1, 11 Ağu 2026).

Kapsam: makalenin yöntemi, veri seti ve değerlendirme düzeni ile
ThinkRetrieveRAG'in (`app/`, `tools/`, `benchmark/`, `frontend/`) karşılaştırılması;
tüm testlerin çalıştırılması; yapılması gerekenler.

---

## 1. Özet

- **Fikir taşınmış, mekanizma taşınmamış.** Sistem makalenin ana döngüsünü
  (ara cevap → benzer soru-cevap örneği → cevabı gözden geçir) uyguluyor. Ama
  makale kazancın **iki** şartını ayrı ayrı gösteriyor: (1) örneğin *düşünme
  izinin içine, her adımda* enjekte edilmesi, (2) örneğin anlamsal olarak alakalı
  olması. Sistemde yalnızca ikincisi var. Örnek, ayrı bir ikinci çağrıda,
  bir kez ve düşünme kapalıyken veriliyor. Bu, makaledeki **S-ICL** taban
  çizgisine (statik, girişte örnek) daha yakın. S-ICL makalede kazanç
  göstermiyor ve standart düşünme (ST) ile TTS düzeyinde kalıyor (Tablo 1).
- **Veri seti benzemiyor.** Makalede iki ayrı veri var: adım adım çözümlü,
  değerlendirme setinden arındırılmış **örnek bankası** (309.609 örnek) ve
  **altın cevaplı değerlendirme setleri**. Sistemde tek bir veri seti var
  (`benchmark/dataset.jsonl`, 58 soru). Bu set retrieval için kurulmuş, altın
  cevabı yok. Örnek hafızasındaki 24 örneğin **24'ü de** bu setin sorularından
  geliyor. Değerlendirme yapılırsa doğrudan sızıntı olur.
- **Etkiyi ölçen bir şey yok.** `tools/bench_run.py` ikinci turu (örnekle son
  cevap) hiç çalıştırmıyor. Doğruluk da altın cevaba karşı ölçülmüyor. Bu
  haliyle "ThinkRetrieve işe yarıyor" ya da "yaramıyor" denemez.
- **Kod sağlam.** 5 test takımında 292 test geçti. Derleme ve JS sözdizimi
  temiz.

---

## 2. Makale: ne yapıyor

| Öğe | Makaledeki hali |
|---|---|
| Döngü | Model bir adım düşünür → `Final Answer:` ile ara cevap `y_t` üretir → `q_t = Enc(x_test, y_t)` ile top-1 örnek aranır → örnek **düşünme izinin içine** eklenir → düşünmeye devam edilir. Bütçe `B` bitene kadar tekrarlanır (Alg. 1). |
| Adım sınırı | Model `</think>` üretince ya da bütçe dolunca. Hiç durmayan modellerde sabit aralıkla zorlanır. |
| Sorgu / korpus | QA–QA: sorgu = soru + ara cevap, korpus = soru + çözüm. Q–Q'ya göre MATH-500'de %91,0'a %90,2 (Şekil 7). |
| Enjeksiyon şablonu | "Wait, let me check again. Here is a similar question and its solution. Looking at this example: {örnek} Now coming back to the original question, here are the key points I can take from example question to solve the original question:" (Ek K) |
| Örnek bankası | NuminaMath-1.5 sentetik kısmı, **adım adım çözümlü**. Tam eşleşme ve kosinüs > 0,90 olanlar çıkarıldıktan sonra **309.609** örnek. SciQ için kendi eğitim bölümü. |
| Dekontaminasyon denetimi | Hiçbir test sorusunun > 0,90 komşusu yok. Ayrıca test sorusuyla aynı altın cevabı taşıyan örnekler dışlanarak yeniden koşulmuş (Ek G, H). |
| Bütçe / adım sayısı | `B = 22.528` token. Qwen3-4B'de soru başına ortalama enjeksiyon sayısı, bütçeye göre 0,1 ile 14,8 arasında (Tablo 8). |
| Modeller | 1,5B–8B akıl yürütme modelleri, **düşünme modunda**, sıcaklık 0,6. |
| Değerlendirme | Altın cevaba göre doğruluk. 3 tohum. Taban çizgileri: ST, TTS ("Wait" ile uzatma), S-ICL (k=3, statik), Rand (rastgele örnek). Ek olarak entropi ve McNemar ile yardım/zarar analizi. |
| Maliyet | Aynı bütçede daha az üretilen token. Duvar saati olarak yaklaşık +%6. |
| Makalenin kendi sınırları | Korpus kapsamına bağımlı. Yanıltıcı bir örneğe "emin ama yanlış" kilitlenebilir. Alan dışı genelleme kanıtlanmamış (Bölüm 7). |

---

## 3. Bileşen bileşen karşılaştırma

| Bileşen | Makale | Sistemde (`app/main.py`, `app/qa_memory.py`) | Durum |
|---|---|---|---|
| Ara cevap | Her adım sınırında, düşünme izinin içinde | T1'in tam taslak cevabı (`T1_THINKING=false`) | Kısmi |
| Retrieval sorgusu | `Enc(soru, ara cevap)` (QA–QA) | `Enc(soru)`. Ara cevap sorguya girmiyor (`find_examples(query)`) | **Eksik** |
| Korpus vektörü | `Enc(soru, çözüm)` | `Enc(soru)` (`add_example`, `_embed(question)`) | **Eksik** |
| Seçim | Her adımda top-1, eşik yok, aynı örnek tekrar verilmez | En çok 2 örnek, eşik 0,60, tek sefer | Makul uyarlama (korpus küçük) |
| Enjeksiyon yeri | Düşünme izinin **içi**, devam talimatıyla | Ayrı ikinci çağrı, user mesajında | **Eksik**. Bu, makaledeki S-ICL'e denk ve orada kazanç yok. |
| Tekrar | k adım | 1 | **Eksik** |
| Devam talimatı | "check again → key points I can take" | Kurallı gözden geçirme talimatı | Kısmi |
| Model modu | Düşünme açık, sıcaklık 0,6 | Düşünme kapalı, sıcaklık 0,2. T1 sunucusu `/think` destekliyor ama **asistan mesajını sürdürmeyi desteklemiyor** (`add_generation_prompt=True` sabit). | **Engel** |
| Örnek içeriği | Adım adım çözüm (yöntem) | Nihai cevap. Kaynak benchmark koşusundaki 25 PASS cevabın 21'inde sayfa/kaynak atfı var, yalnızca 2'sinde gerekçe ifadesi var | **Eksik** |
| Korpus büyüklüğü | 309.609 | 24 | Kapsam çok düşük |
| Dekontaminasyon | Tam eşleşme + kosinüs > 0,90 çıkarma, denetim | Yok. 24 örneğin 24'ü değerlendirme sorusu | **Kritik** |
| Cevap sızıntısı kontrolü | Aynı altın cevaplı örnek dışlanır | Yok. Örnek cevapları olgu ve sayfa numarası taşıyor | **Eksik** |
| Korpusun büyümesi | Statik | GLM PASS alan cevaplar otomatik ekleniyor | Sisteme özgü. **Risk** (bkz. 6.9) |
| Doğrulama katmanı | Yok | GLM judge | Sisteme özgü (artı) |
| Encoder | E5-Large (encoder'a duyarsız, Şekil 6) | Mursit-Large-TR-Retrieval | ✓ |
| Değerlendirme | Altın cevaba göre doğruluk, 4 taban çizgisi, McNemar | Retrieval metrikleri ve GLM kararı. İkinci tur ölçülmüyor. | **Eksik** |

**En önemli ayrım.** Makaledeki kazanç "örneğe bakıp düşünmeye devam etmek"
mekanizmasından geliyor. Girişte statik örnek vermek (S-ICL) ve girişte RAG,
düz düşünmeyle aynı sonucu veriyor (Tablo 1, Şekil 6: girişte RAG %88,8,
retrieval'sız %89,1). Sistemdeki ikinci tur, T1'e örnekleri yeni bir istekte
veriyor. Bu S-ICL'e çok daha yakın. Yani makalenin sonuçları sisteme doğrudan
aktarılamaz.

---

## 4. Veri seti karşılaştırması

| | Makale | Sistem |
|---|---|---|
| Veri setinin rolü | Ayrı ayrı örnek bankası + değerlendirme setleri | Tek set (`dataset.jsonl`): retrieval değerlendirmesi |
| Değerlendirme boyutu | GSM-8K (8.788), MATH-500 (500), AIME 2025 (30), SciQ | 58 soru (56 `keep=1`) |
| Altın cevap | Var, doğrulanabilir (sayı / seçenek) | **Yok.** Alanlar: `soru`, `tip`, `zorluk`, `beklenen_chunk_id/parent_id/sayfa/bolum`, `kaynak_metin` (≤600 karakter) |
| Kaynak | İnsan yapımı benchmark'lar | Tek belgeden (`Özel Hukuk Ve Hukuk Usulü.pdf`) GLM ile sentetik. Sayfa başına tam 1 soru (seed 42) |
| Örnek bankası çözüm biçimi | Adım adım | Örnek hafızasında nihai cevap + "KAYNAK 1 (…Sayfa: 2)" atıfları |
| Gürültü | Filtreli (çözüm ≥100, soru ≥50 karakter) | q0001–q0003 kapak ve içindekiler soruları (ör. "İkinci öğrenme faaliyetinin başladığı sayfa numarası kaçtır?") hâlâ setin içinde |
| Dağılım | Konu ve zorluk katmanlı | tip: kavram 19, madde 14, tanım 13, prosedür 12. Zorluk: orta 44, kolay 14, **zor 0** |
| Sızıntı | 0/500 soru > 0,90 | Örnek hafızası = değerlendirme soruları (24/24) |

**Benzeyen tek taraf:** sentetik üretim fikri. Makalenin örnek bankası da
sentetik. Ama makale sentetik veriyi *örnek bankası* olarak kullanıyor ve
değerlendirme setinden arındırıyor. Sistemde sentetik set hem değerlendirme
hem örnek bankası oldu.

**Zorluk notu.** Makalede kazanç en çok zor sorularda (AIME, MATH seviye 5).
Kolay ya da doygun sorularda etki nötr (Ek F). Setin hiç "zor" sorusu
olmaması, etki olsa bile görünmemesine yol açar.

---

## 5. Test sonuçları

Çalıştırılan (sahte OpenSearch, T1 ve GLM ile; güncel kodun kopyası üzerinde):

| Takım | Sonuç |
|---|---|
| `tests.test_hybrid` | 37/37 |
| `tests.test_chunking` | 58/58 |
| `tests.test_bench_metrics` | 31/31 |
| `tests.test_qa_memory` (ara cevap → örnek → son cevap, admin API) | 77/77 |
| `tests.test_verifier` (mock GLM ile) | 89/89 |
| `compileall`, `app.js` sözdizimi | temiz |

Doğrulanan davranışlar: örnek yoksa ikinci tur çalışmıyor; T1 hata verirse
ara cevap korunuyor; son cevap isteği 10.500 karakter bütçesine sığıyor;
GLM son cevabı doğruluyor; PASS alan cevap hafızaya ekleniyor ve kullanım
sayacı artıyor.

**Test edilemeyen:** sizin OpenSearch, Kaggle T1 ve OpenRouter uçlarınız bu
ortamdan erişilebilir değil. Bu yüzden gerçek doğruluk, gecikme ve model
davranışı ölçülmedi. Mevcut `benchmark/summary.json` (Recall@5 %0) de geçersiz:
index yeniden kurulduğu için beklenen chunk ID'leri artık yok.
`bench_run.py`'nin ön kontrolü bunu artık yakalıyor.

---

## 6. Yapılması gerekenler

### Önce ölçüm (P0): bunlar olmadan makaleye uyumun faydası bilinemez

1. **Altın cevaplı değerlendirme seti.**
   - Veri setine `altin_cevap` alanı ekleyin. `kaynak_metin`'den GLM ile
     üretip elle gözden geçirin.
   - q0001–q0003'ü çıkarın.
   - Birden fazla belge ekleyin. "Zor" sorular da olsun: çok adımlı, birden fazla
     maddeyi birleştiren, istisna içeren.
   - Hedef: en az 100 soru. Makaledeki gibi zorluk katmanlı rapor için bu şart.
2. **Örnek bankasını değerlendirme setinden ayırın.**
   - `source=benchmark` olan 24 örneği silin. Admin panelinde kaynak filtresi
     "Benchmark" → hepsini seç → sil.
   - Bankayı değerlendirme dışı sorulardan kurun: `qa_seed.py`, farklı seed ya
     da farklı belgelerle.
   - Makaledeki gibi **dekontaminasyon adımı** ekleyin: değerlendirme
     sorularına kosinüs > 0,90 olan örnekler bankadan çıkarılsın. Maksimum,
     ortalama ve p90 benzerliği gösteren denetim tablosu (makaledeki Tablo 4)
     raporlansın.
3. **`bench_run.py`'ye makaledeki karşılaştırma düzenini ekleyin.**
   Aynı soru ve bağlamla beş mod:
   - `ST`: tek tur (bugünkü taslak)
   - `TTS`: örneksiz ikinci tur ("tekrar kontrol et")
   - `S-ICL`: 3 örnek ilk istekte
   - `Rand`: rastgele örnekle ikinci tur
   - `TR`: benzer örnekle ikinci tur

   Doğruluğu GLM ile altın cevaba karşı doğru/yanlış olarak ölçün.
   Soru başına yardım/zarar sayılarını ve McNemar testini (makaledeki Ek F)
   raporlayın. `TR` > `TTS` ve `TR` > `Rand` değilse sonraki adımlara geçmeye
   gerek yok.
4. **Jüri modelini kotasız bir modele alın.** Bütün ölçüm GLM'e dayanıyor.
   Ücretsiz modelin 429 hataları ölçümü bozar.

### Makaleye yaklaştırma (P1): her birini 3. maddedeki düzenle ölçün

5. **QA–QA sorgu.** Sorguyu `soru + ara cevap`, korpus vektörünü
   `soru + cevap` olarak kurun (`qa_memory.find_similar`, `add_example`).
   Değişiklik küçük. Mevcut örneklerin vektörlerini yeniden hesaplamak gerekir.
   Eşik de yeniden ayarlanmalı.
6. **Örnekleri "çözüm yolu" biçimine çevirin.** Örnek hafızasının amacı yöntem
   göstermek olduğu için cevap yerine şu yapıyı tutun: *ilgili hüküm → şartlar →
   uygulama → sonuç*. Sayfa ve belge atıflarını örnekten çıkarın; kaynak
   cevapların 25'inin 21'inde var. Bu, örnekten olgu taşıma (cevap sızıntısı) riskini
   de azaltır.
7. **Devam talimatını makaledeki şablona yaklaştırın.** Önce "örnekten bu
   soruya taşınabilecek ana noktalar" listelensin, sonra cevap yazılsın.
   Mevcut kurallar (olgu yalnızca CONTEXT'ten) korunsun.
8. **İki adımlı döngü (k=2) ve tekrar engeli.** Son cevaptan yeni bir ara cevap
   çıkarın, yeniden arayın; aynı örneği ikinci kez vermeyin. T1'in 4.000
   token girdi sınırı nedeniyle k=2'nin üstü pratik değil.
9. **Otomatik büyüme döngüsünü denetim altına alın.** Makalede korpus statik.
   Sistemde GLM PASS alan her cevap bankaya giriyor. GLM'in kaçırdığı bir hata,
   sonraki benzer sorularda örnek olarak geri gelir. Makalenin sınırlılık
   bölümündeki "yanıltıcı örneğe emin şekilde kilitlenme" riski budur.
   Öneriler:
   - `verified` kayıtlar admin onayına kadar "beklemede" kalsın.
   - Ya da değerlendirmede `QA_EXCLUDE_SOURCES=verified` kullanılsın.
10. **Eşiği altın setle ayarlayın.** 0,60 tek bir sorguyla belirlendi.
    3. maddedeki düzenle 0,50 / 0,60 / 0,70 taranmalı. Ayrıca ikinci turun
    tetiklenme oranı ile gecikme birlikte raporlanmalı.

### Gerçek "iz içi" ThinkRetrieve (P2): altyapı değişikliği; ancak P0 ölçümleri umut verirse

11. **T1 sunucusuna asistan mesajını sürdürme desteği.** Kaggle notebook'undaki
    sunucu `add_generation_prompt=True` ile sabit. Şunları eklemek gerekir:
    - `continue_final_message=True` ile yarım kalmış bir `<think>` bloğunu
      sürdürebilen bir uç
    - bir "ara cevap al" çağrısı (`</think>` + `Final Answer:`)
    - örneği `<think>` içine ekleyip devam ettirme

    Kısıt: T4'te 4.000 token girdi sınırı ve ~8–12 token/sn hız. Makaledeki
    22K'lık bütçe burada mümkün değil. Hedef en fazla 2 enjeksiyon olmalı.
12. **Düşünme modunu açın** (`T1_THINKING=true`). Böylece ara cevap, düşünme
    izinin bir ürünü olur. Bugünkü hız ve bütçe ile gecikme artar; bunu da
    3. maddedeki düzenle ölçün.

---

## 7. Beklenti notu

Makalenin alanı, doğrulanabilir cevapları olan matematik ve bilim soruları.
Arkasında 300 binlik alanla eşleşen bir korpus ve uzun düşünme izleri var.
Makale kendi sınırlılık bölümünde alan dışına genellemenin açık bir soru
olduğunu söylüyor. Hukuki belge soru-cevabında cevap zaten getirilen bağlama
dayanıyor. Örneklerin katkısı daha çok "nasıl yapılandırılır / neye dikkat
edilir" tarafında olacaktır. Bu yüzden önerilen sıra şu: önce ölçüm (P0),
sonra küçük uyarlamalar (P1), en son altyapı değişikliği (P2).

---

## 8. Uygulama durumu (2026-09-25, aynı gün)

| # | Öneri | Durum | Nerede |
|---|---|---|---|
| 1 | Altın cevaplı değerlendirme seti | **Kodda hazır.** Veri üretimi sizde | `bench_generate.py` artık `altin_cevap` üretiyor ve kolay/orta/zor sorularını sırayla istiyor; zor sorular parent metninden üretiliyor. `bench_gold.py` eski sete altın cevap ekliyor ve q0001–q0003'ü eliyor (dry-run: tam bu 3 soru). |
| 2 | Örnek bankasını ayırma ve dekontaminasyon | **Kodda hazır.** Silme sizde | `qa_decontam.py`: denetim tablosu (ortalama, p90, p99, max), > 0,90 ve tam eşleşme silme, `--drop-source benchmark`. `qa_seed.py` üretim sırasında aynı filtreyi uyguluyor. `--from-bench` sızıntı uyarısı veriyor. |
| 3 | ST / TTS / S-ICL / Rand / TR karşılaştırması | **Hazır** | `bench_run.py --modes`. Altın cevaba göre GLM puanı (`verifier.grade_against_gold`), yardım/zarar, kesin McNemar, zorluk kırılımı, eşik taraması. Benchmark kaynaklı örnekler koşuda otomatik dışlanıyor. |
| 4 | Jüriyi kotasız modele alma | **Sizde** | `.env` → `GLM_MODEL` (önerilen `z-ai/glm-5.3-flash`) |
| 5 | QA–QA sorgu | **Hazır** (varsayılan) | `QA_QUERY_MODE=qa`. Mevcut vektörler için `python -m app.qa_memory --reembed` gerekiyor. |
| 6 | Çözüm yolu biçimi, atıfsız örnek | **Hazır** | Prompt'a girerken atıflar siliniyor (`strip_citations`). Yeni üretilen örnekler "hüküm → şartlar → uygulama → sonuç" biçiminde. |
| 7 | Makale devam şablonu | **Hazır** | "Bir daha kontrol et → örnek → ANA NOKTALAR → CEVAP". Kullanıcıya yalnızca CEVAP gidiyor. |
| 8 | k adım + tekrar engeli | **Hazır** | `QA_MAX_STEPS` (varsayılan 1). Her adımda kullanılmış örnekler dışlanıyor. |
| 9 | Otomatik büyümeye onay | **Hazır** | `QA_AUTO_APPROVE=false`: `verified` kayıtlar `pending` olarak ekleniyor ve aramada kullanılmıyor. Admin panelinde filtre ve onay düğmesi var. |
| 10 | Eşiği altın setle ayarlama | **Hazır**; koşu sizde | `bench_run` özetinde "QA_MIN_SIMILARITY taraması" |
| 11–12 | İz içi enjeksiyon, düşünme modu | **Yapılmadı** | Öneride şarta bağlanmıştı: P0 ölçümleri `tr`'nin `tts` ve `rand`'e göre anlamlı kazanç verdiğini gösterirse. |

**Testler:** 6 takımda 372 test geçti; yeni `tests.test_thinkretrieve` 47 test.
`bench_run` sahte retrieval, T1 ve GLM ile uçtan uca koşturuldu: beş mod, özet
ve eşik taraması üretildi. Gerçek servislerle koşulmadı.

### 8.1 Kod incelemesi sonrası düzeltmeler (2026-09-26)

`KOD_INCELEMESI_2026-09-26.md` bulgularından ölçümü bozanlar:

| Bulgu | Düzeltme |
|---|---|
| 1. Otomatik kayıt onaylı/elle düzeltilmiş örneğin üzerine yazıyordu | `add_example(preserve_existing=True)`: canlı kayıt ve `qa_seed` var olan kayda dokunmaz; yalnızca bekleyen öneriyi günceller. Eklenme zamanı korunur. |
| 2. Bayat sonuç satırları | Her satırda `veri_imza` (soru + beklenen chunk); resume, özet ve rapor yalnızca güncel sete ait son satırı kullanır. `bench_generate` yazmadan önce yedek alır. |
| 3. Puanlanamayan satır "yapıldı" sayılıyordu | Resume onları T1'e gitmeden yeniden puanlar; GLM günlük kotası dolunca koşu durur; `--regrade`. |
| 4. CSV'deki altın cevap düzeltmeleri yok sayılıp siliniyordu | Ortak okuyucu `tools/bench_data.py`; `bench_gold` düzeltmeleri ve ek sütunları korur. |
| 8. Modlar farklı context görüyordu, başarısız mod paydadan düşüyordu, eşik taraması yanlıştı | `--context esit` (varsayılan): tüm modlar aynı context; başarısız mod = st (`yedek`); tarama tüm kullanılan örneklere bakar, simüle edilemeyenler "belirsiz". |
| 9. Sızıntı kontrolü farklı soru kümesi ve farklı metin türleriyle çalışıyordu | Aynı okuyucu; soru↔soru + soru+cevap↔soru+altın; `bench_run` ön kontrolü; `qa_seed` altın pasajları atlar; kNN dışlamaları kNN'in içinde. |

**Testler:** 6 takımda 427 test geçti (`test_qa_memory` 124, `test_thinkretrieve`
88). `bench_run.main()` sahte servislerle 8 senaryoda uçtan uca koşturuldu.
