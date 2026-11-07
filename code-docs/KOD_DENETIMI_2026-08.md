# rag-system — Kod Denetimi ve 1000 Soruluk Benchmark Planı

**21 Ağustos 2026** · HEAD `25e99c4` · 10.497 satır Python, 29 modül · 18 bulgu

Kapsam: `app/`, `tools/`, `tests/`, `frontend/app.js`.
C4, C5, C6 ve Ö1 ilgili fonksiyonlar izole edilip çalıştırılarak doğrulandı.
Ölçüm kanıtları `benchmark/results.jsonl`, `summary.json`, `dataset.jsonl`.

---

## Durum panosu

| Ölçüt | Değer | Not |
|---|---|---|
| Geçerli satır (son koşu) | **0 / 5** | T1 tüneli koptu → retrieval verisi de çöpe gitti |
| Raporlanan recall@5 | **%0,0** | Gerçek değil; sıfır bölme yerine sıfır yazılmış |
| rerank maksimum süre | **120,2 sn** | = `RERANKER_TIMEOUT`. Sessizce vektör sırasına düşmüş |
| Soru üretim verimi | **58 / 100** | Tek belgeden; 1000 için ~10 belge gerekiyor |
| Gizli anahtar sızıntısı | **yok** | `.env*` gitignore'da, geçmişte de temiz |
| Test kapsamı | **3 betik** | pytest yok, CI yok |

---

## KRİTİK — 1000 soruluk ölçümü geçersiz kılar

Bunlar "sistem çöküyor" hataları değil. Daha kötüsü: sistem çalışıyormuş gibi görünüp
**yanlış sayı üretiyor**. 58 soruda gözle yakalanabilir, 1000 soruda yakalanamaz.

### C1 — Bozulma sessiz: rerank / BM25 / GLM çöktüğünde neyin ölçüldüğü kaydedilmiyor
`app/retrieval.py`, `app/reranker_client.py`

`rerank()` zaman aşımına uğrarsa `hits[:top_k]` döndürüyor — yani *rerank edilmemiş vektör
sırası*. Sonuç satırında bunu belirten hiçbir alan yok. BM25 hata verirse `bm25_hits = []`
olup vector-only'e düşüyor; tek ipucu `aday_bm25=0`. Metrikler "hibrit sistem" etiketiyle
raporlanıyor.

```
q0001   t_rerank=120.18   RERANKER_TIMEOUT=120 → tam zaman aşımı
q0002   t_rerank= 68.38
q0003   t_rerank=  0.13   ← aynı koşuda, aynı yapılandırma
```

Aynı koşuda rerank süresi 0,13 sn ile 120 sn arasında geziniyor. 1000 soruda bu, sonucun
bilinmeyen bir yüzdesinin farklı bir sistemi ölçtüğü anlamına gelir.

**Düzeltme:**

```python
# reranker_client.py
last_status = {"ok": False, "reason": None}

def rerank(query, hits, top_k=5):
    last_status.update({"ok": False, "reason": None})
    ...
    except (...) as exc:
        last_status["reason"] = repr(exc)[:120]
        return hits[:top_k]
    ...
    last_status["ok"] = True
    return ranked_hits
```

`retrieve()` bunu `last_timings["rerank_ok"]` / `["bm25_ok"]` olarak kopyalasın,
`bench_run` her satıra yazsın, özet bozulmuş satır oranını ayrı raporlasın.

---

### C2 — T1 hatası, başarılı retrieval verisini de siliyor
`tools/bench_run.py`

```python
gecerli = [s for s in satirlar if "hata" not in s]
```

`satir["hata"]` hem retrieval hem T1 hem GLM hatasında set ediliyor. Son koşuda 5 sorunun
5'inde de **retrieval tamamen başarılıydı** (rank, timing, aday sayıları hepsi yazılmış) ama
T1 tüneli koptuğu için `gecerli=0` oldu:

```json
"soru_sayisi": 5, "gecerli": 0, "hatali": 5,
"recall@5": 0.0, "mrr": 0, "ortalama_rank": null
```

1000 soruluk koşuda T1'in %10'unda kopması normal. Bu kod o durumda retrieval sonuçlarının
da %10'unu atar — sessizce yanlı örneklem.

**Düzeltme:**

```python
satir["hata_retrieval"] = ...   # sadece retrieval çöktüyse
satir["hata_t1"]        = ...   # sadece cevap üretimi çöktüyse

retrieval_gecerli = [s for s in satirlar if "hata_retrieval" not in s]
cevap_gecerli     = [s for s in retrieval_gecerli if "hata_t1" not in s]
```

---

### C3 — `parent_hit` dokümanda yazanı ölçmüyor
`tools/bench_run.py`

`BENCHMARK.md`: *"Parent hit en kritik olanı: doğru chunk rank 3'te bulunsa bile parent'ı
context'e girmediyse T1 o bilgiyi göremez."* Ama kod bunu ölçmüyor:

```python
satir["parent_hit"] = any(
    p.get("chunk_id") == kayit.get("beklenen_parent_id")
    for p in parents          # ← retrieve()'in döndürdüğü TAM liste
)
```

`build_context()` listeyi `MAX_PARENTS=4` ile kesiyor, ayrıca `MAX_CONTEXT_CHARS=9000`
bütçesi dolunca kalanları atlıyor. `top_k=5` olduğu için **5. parent hiçbir zaman context'e
girmiyor** ama `parent_hit=True` sayılıyor.

**Düzeltme:** `build_context()` kullandığı parent id'lerini de döndürsün, metrik ona baksın.
Eskisini `parent_aday_hit` olarak sakla — ikisi arasındaki fark doğrudan "kaç doğru cevabı
context penceresi yüzünden kaybediyoruz" sorusunun cevabı.

---

### C4 — Chunking veri kaybediyor: kısa paragraflar index'e hiç girmiyor
`app/chunking/aware.py`

```python
if current and len(candidate) > CHILD_MAX_CHARS:
    if len(current) >= CHILD_MIN_CHARS:
        children.append(current.strip())
    current = paragraph          # ← else dalı yok: current kayboldu
```

Doğrudan test edildi:

```
girdi: "Madde 5 - Bu çok kritik ama kısa bir hükümdür." (46 karakter)
       + 880 karakterlik paragraf
çıktı: 1 chunk — sadece 880'lik olan.
KISA PARAGRAF KAYBOLDU MU: True
```

Hukuk metninde kısa paragraf tam olarak en değerli içeriktir: madde başlıkları, fıkra
atıfları, tanım cümleleri, istisna hükümleri. Bunlar aranabilir değil. Recall tavanı
bilinmeyen bir oranda düşük ve **hiçbir retrieval ayarı bunu düzeltemez** — veri index'te yok.

**Düzeltme:**

```python
    if len(current) >= CHILD_MIN_CHARS:
        children.append(current.strip())
        current = paragraph
    else:
        current = candidate      # küçük taşmayı kabul et, veri kaybetme
```

Sonrasında index'i `--force` ile yeniden kur ve chunk sayısındaki artışı not et.

---

### C5 — `section` metadata'sı bozuk: sayfadaki tüm içerik, sayfanın *son* başlığını alıyor
`app/chunking/aware.py`

`aware_chunk_document()` sayfadaki satırları tek geçişte tarıyor, her başlıkta
`local_section`'ı güncelliyor ve **döngü bittikten sonra** tüm sayfa içeriğini tek parça
halinde chunk'lıyor.

```
Test — tek sayfada üç başlık: "BİRİNCİ BÖLÜM" / "İKİNCİ BÖLÜM" / "ÜÇÜNCÜ BÖLÜM"
Üretilen parent → section="ÜÇÜNCÜ BÖLÜM", metin: "Sözleşmenin kurulması hakkında..."
```

Mevcut veri setinde de görünüyor: `dataset.jsonl` ilk kaydın `beklenen_bolum` değeri
`"PARA İLE SATILMAZ."`.

Etkisi iki yerde: (1) `SECTION_BOOST=2.0` ile BM25'te çöp veriye ağırlık veriliyor,
(2) `build_context()` T1'e yanlış `Bölüm:` bilgisi gösteriyor.

**Düzeltme:**

```python
segmentler, local, buf = [], current_section, []
for line in lines:
    if is_heading(line):
        if buf: segmentler.append((local, buf))
        local = normalize_heading(line)
        buf = [line]                    # başlığı metinde de tut (bkz. C6)
        continue
    buf.append(line)
if buf: segmentler.append((local, buf))

for bolum, satirlar in segmentler:
    parents, children = create_parent_chunks(
        "\n".join(satirlar).strip(), document_id, document_name, page, bolum)
```

---

### C6 — Başlık satırları chunk metninden siliniyor
`app/chunking/aware.py`

Başlık tespit edildiğinde `continue` ile atlanıyor ve `section_text`'e hiç eklenmiyor.

```
"BİRİNCİ BÖLÜM" parent metninde var mı?: False
```

"sözleşmenin feshi nedir" sorusunda, tam o başlığı taşıyan bölümün gövdesinde bu ifade
geçmiyorsa ne vektör ne BM25 eşleşmesi güçlü olur. Standart pratik başlığı chunk'ın başına
*eklemektir* (heading prefixing).

**Düzeltme:** C5'teki yamada `buf = [line]` başlığı zaten metinde tutuyor. Daha iyisi, her
child chunk'ın başına `f"{section}\n\n"` öneki koymak.

---

## ÖNEMLİ

### Ö1 — `extract_article_terms` yanlış pozitif üretiyor; rastgele sayılara 3× boost
`app/retrieval.py`

```
'TCK 141 nedir?'        → ['TCK', '141']   ✓
'TBMM 2023 yılında...'  → ['TBMM', '2023'] ✗
'KDV 20 oranı'          → ['KDV', '20']    ✗
'madde 5/2 ne der?'     → ['5/2']          (standard tokenizer bunu "5","2" diye böler)
```

`"20"` terimi `ARTICLE_BOOST=3.0` ile `section.text`'e, 1,5 ile `text`'e `match_phrase`
olarak ekleniyor. Her belgede geçtiği için sorgunun asıl konusunu bastırıyor.

**Düzeltme:** kısaltmayı bilinen listeyle sınırla (`TCK|TMK|TBK|HMK|CMK|İYUK|…`), yalın
sayıları tek başına terim olarak ekleme. 1000 soruluk koşuda `madde_terimleri` alanına göre
dilimlenmiş recall raporla.

### Ö2 — `--resume` unutulursa 12 saatlik koşu silinir
`tools/bench_run.py`

```python
elif os.path.exists(sonuc_yol):
    os.remove(sonuc_yol)          # ← geri dönüşü yok
```

Ayrıca `--limit` ile etkileşimi bozuk: `dataset_yukle(limit)` ilk N kaydı alıyor, sonra
resume tamamlananları atıyor → `--limit 100 --resume` ile 100 soru bittikten sonra hiçbir şey
çalışmıyor, sessizce.

**Düzeltme:** silmek yerine zaman damgalı yedek (`results.jsonl.bak.<ts>`), `--limit`'i
resume'dan *sonra* uygula.

### Ö3 — `bench_generate.py`'de resume yok; sorular en sonda yazılıyor
`tools/bench_generate.py`

1000 soru = ~1150 GLM çağrısı ≈ 2 saat. Kod bunları listede biriktirip döngü bittikten sonra
yazıyor. 950. soruda kopma → **hiçbir şey kaydedilmemiş olur.**

```python
yapilmis = set()
if args.resume and os.path.exists(jsonl_yol):
    with open(jsonl_yol, encoding="utf-8") as f:
        yapilmis = {json.loads(s)["beklenen_chunk_id"] for s in f if s.strip()}

with open(jsonl_yol, "a", encoding="utf-8") as f:
    for chunk in chunklar:
        if chunk["chunk_id"] in yapilmis:
            continue
        ...
        f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
        f.flush()
```

### Ö4 — Tek doğru chunk varsayımı recall'u sistematik olarak düşük gösteriyor
`tools/bench_run.py`

`rank_bul()` tek bir `chunk_id` arıyor. Parent-child mimarisinde aynı parent'ın 2–4 child'ı
çoğu zaman aynı bilgiyi paylaşıyor. Sistem "eşit derecede doğru ama farklı" bir chunk
döndürdüğünde 0 puan alıyor.

**Düzeltme:** üç kademeli isabet — `chunk_hit` (katı), `parent_hit` (asıl metrik, C3 ile),
`page_hit` (yumuşak). Üçü birlikte, chunking'in mi retrieval'ın mı sorun olduğunu ayırır.

### Ö5 — API'de kimlik doğrulama yok
`app/main.py`

`DELETE /api/v1/documents/{id}` ve `POST /api/v1/documents/upload` hiçbir yetkilendirme
içermiyor. Sunucu `0.0.0.0`'a açıldığı anda ağdaki herkes belge silebilir. Yüklemede boyut
sınırı yok (`shutil.copyfileobj` disk dolana kadar yazar). Hata gövdesi `detail=str(e)[:300]`
ile iç hata metnini istemciye sızdırıyor.

### Ö6 — `retrieval.last_timings` global — paralelleştirmenin önündeki engel
`app/retrieval.py`

Modül bunu kabul ediyor: *"Thread-safe degil."* Şu an sorun değil (sıralı koşu) ama 1000
soruyu makul sürede koşturmanın tek yolu paralelleştirmek ve bu global o anda bozulur.

**Düzeltme:** `retrieve()` zamanlamaları doğrudan döndürsün; `last_timings` geriye dönük
uyumluluk için kalsın.

### Ö7 — Belge listesinde tür ve boyut her zaman boş
`app/opensearch/documents.py`

`top_hits` agregasyonu `_source: ["document_id", "document_name"]` istiyor ama okuma tarafı
`file_type` / `file_size` bekliyor. Tek satırlık düzeltme.

### Ö8 — Bir belgenin tüm child'ları tek `encode()` çağrısında
`app/documents/service.py`

400 sayfalık PDF ~1500 child üretir. **Düzeltme:** `encode(..., batch_size=32)` ve 1000'lik
dilimler halinde index'le.

### Ö9 — Sayfa sınırı cümleyi ortadan bölüyor
`app/chunking/aware.py`

```
sayfa 1: "Madde 12 - Kiracı, kira bedelini ödemekle yükümlüdür ve bu yükümlülük"
sayfa 2: "sözleşmenin sona ermesine kadar devam eder. Aksi hâlde tahliye edilir."
→ 2 ayrı parent, ikisi de tek başına eksik
```

Child chunk'lar arasında örtüşme de yok (standart: %10–20). Bu daha büyük bir değişiklik —
1000 soruluk benchmark'ın *ölçmesi gereken* şeylerden biri: önce ölç, sonra düzelt.

---

## KÜÇÜK NOTLAR

| # | Bulgu | Yer |
|---|---|---|
| İ1 | Testler pytest değil, elle sayaçlı betikler. CI yok. | `tests/` |
| İ2 | `_json_mode_supported` runtime'da değişen modül globali — paralelde yarış. | `glm_client.py` |
| İ3 | `BM25_WEIGHT=0` yapınca BM25 adayları fuzyondan tamamen düşüyor (belgelenmemiş). | `retrieval.py` |
| İ4 | RRF retriever adını liste indeksinden türetiyor; 3. retriever eklenirse yanlış etiketlenir. | `retrieval.py` |
| İ5 | `is_heading` yanlış pozitifleri: `"TCK 141"`, `"ANKARA"`, `"PARA İLE SATILMAZ."`. C5'ten sonra etkisi büyür. | `aware.py` |
| İ6 | `ozetle()` geçerli satır yokken bile `summary.json` yazıyor, her metriği 0,0 koyuyor. | `bench_run.py` |
| İ7 | `UPLOAD_DIR` göreli yol — farklı cwd'den başlatılırsa geçici dosyalar başka yerde birikir. | `main.py` |
| İ8 | `docker-compose.yml` var ama kurulum adımları README'de yok (README 19 bayt). | kök |
| İ9 | Son koşudaki SSL hatası (`self-signed certificate`, ngrok alan adında) araştırılmalı. | altyapı |

---

## İYİ YAPILMIŞ OLANLAR

Bunlar ölçeklendirme sırasında **korunması** gereken kararlar:

- **Sırlar temiz.** `.env`, `.env.*` ve yedekleri gitignore'da; git geçmişinde hiç görünmemişler.
- **Türkçe analiz zinciri gerçekten düşünülmüş.** Sinonim filtresinin stemmer'dan *önce* ve
  yüzey biçimleriyle yazılması, `keyword_marker` ile `kanun→kan` / `isim→iş` çakışmalarının
  önlenmesi — canlı gözlemden çıkmış çözümler. Gerekçeler `create_index.py` yorumlarında saklı.
- **İstisna fırlatmayan katman tasarımı.** `glm_client` ve `verifier` `(ok, payload, error)`
  döndürüyor; doğrulama katmanının çökmesi RAG'ı durdurmuyor.
- **Parent sırasının geri yüklenmesi.** `terms` filtresinin sabit skor döndürdüğünü fark edip
  rerank sırasını elle yeniden kurmak ince bir detay.
- **Upload endpoint'inin bilinçli olarak `def` olması** ve gerekçesinin yorumda yazması.
- **`create_index --force` koruması**, gürültü filtresi, n-gram kopya kontrolü — hepsi
  yaşanmış bir sorundan doğmuş ve gerekçesi belgelenmiş.
- **Frontend XSS'e karşı temiz.** 9 `innerHTML` kullanımının hepsi `escapeHtml()`'den geçiyor.

---

## 1000 SORU: GERÇEKLİK KONTROLÜ

Mevcut mimariyle 1000 soruyu **tek koşuda uçtan uca çalıştırmak mümkün değil.**

| Aşama | Soru başı | 1000 soru | Engel |
|---|---|---|---|
| Soru üretimi (GLM) | ~6 sn | ~2 saat | Resume yok (Ö3) |
| Retrieval | 0,2–1 sn | 5–17 dk | Rerank sağlıklıysa; değilse 33 saat (C1) |
| T1 cevap üretimi | 30–60 sn | **8–17 saat** | Kaggle oturumu 12 saatte düşer |
| GLM hakemlik | 5–10 sn | 1,5–3 saat | Kota |
| **Uçtan uca** | ~45 sn | **~12,5 saat** | Kaggle + ngrok bunu ayakta geçmez |

**Asıl kısıt süre değil, chunk arzı.** `bench_generate.py` her soruyu farklı bir child
chunk'tan üretiyor. Mevcut tek belge 287 chunk içeriyor ve 100 istekten 58 soru çıkardı
(%58 verim). 1000 soru için elemelerden sonra ≥1000, elemeden önce ~1700–2000 uygun chunk
gerekiyor → index'te **en az 8–10 orta boy belge**. Tek belgeyle 1000 soru üretilemez.

`chunk_cek()` tek aramada `size = hedef × 4` istiyor. `--n 1000` → `size=4000`, hâlâ
varsayılan `max_result_window=10000` altında ama tek yanıtta ~4 MB metin döner; `--n 2500`'de
sınıra çarpar. Belge başına kota ile örnekleme hem bunu hem tek belgenin veri setine hâkim
olmasını çözer.

---

## ÖNERİLEN TASARIM: İKİ KATMANLI BENCHMARK

Retrieval ucuz, cevap üretimi pahalı. İkisini aynı örneklem büyüklüğünde ölçmek zorunda
değilsin — zaten farklı sorulara cevap veriyorlar.

| | Katman 1 — Retrieval | Katman 2 — Cevap kalitesi |
|---|---|---|
| Soru sayısı | 1000 | 200 (katmanlı alt örneklem) |
| Komut | `bench_run.py --no-answer` | `bench_run.py --resume` |
| Süre | 5–17 dk | ~2,5 saat |
| Bağımlılık | OpenSearch + Mursit + reranker | + T1 (Kaggle) + GLM |
| Ölçtüğü | Recall@k, MRR, NDCG@k, parent/context hit | PASS/FAIL, grounded, hallucination |
| %80 için 95% GA | ±%2,5 | ±%5,5 |
| Tekrarlanabilirlik | Ayar değiştir, 10 dk sonra yeniden koş | Yalnızca büyük değişikliklerde |

Asıl kazanç istatistik değil **iterasyon hızı**: `BM25_WEIGHT`, `RRF_K`, `RERANK_CANDIDATES`
ayarlarını 10 dakikada 1000 soruda deneyebilirsin. 58 soruluk mevcut sette %80 recall'un
güven aralığı ±%10,3 — yani %75 ile %85 arasındaki hiçbir farkı ayırt edemiyorsun. Şu ana
kadarki ayar denemelerinin çoğu muhtemelen gürültüydü.

**Karşılaştırma yaparken:** iki yapılandırmayı **aynı soru setiyle** koştur ve eşleştirilmiş
test uygula (McNemar — yalnızca birinin bulup diğerinin bulamadığı soruları sayar).
Her satıra yapılandırma parmak izi yaz (`hybrid/rrf_k/bm25_w/rerank_cand/top_k` hash'i);
farklı ayarlarla üretilmiş satırların aynı `results.jsonl`'de karışması şu an mümkün ve
fark edilmez.

---

## SIRALI YOL HARİTASI

**1. Kritik chunking hatalarını düzelt ve index'i yeniden kur.**
C4 (veri kaybı), C5 (section), C6 (başlıklar). Index'i değiştirdikleri için her şeyden önce
gelmeli — sonra düzeltirsen veri setini ve tüm ölçümleri baştan üretmen gerekir.

```bash
python -m app.create_index --force
# belgeleri yeniden yükle, chunk sayısındaki artışı not et
```

**2. Ölçüm doğruluğunu düzelt.**
C1 (bozulma bayrakları), C2 (aşama bazlı geçerlilik), C3 (context_hit), Ö4 (üç kademeli
isabet), İ6 (boş özet yazma). Bunlar olmadan üretilecek 1000 satır güvenilmez.

**3. Reranker gecikmesini çöz — tek başına en büyük risk.**
120 sn ile 0,13 sn arasında gezinen bir bileşenle 1000 soru koşturulamaz. Önce ölç: 20
adaylık bir `/rerank` isteğini 50 kez atıp p50/p95 çıkar. `RERANKER_TIMEOUT`'u 120'den
**15 sn'ye indir** — yavaş bir rerank zaten işe yaramıyor, sadece koşuyu uzatıyor.
Alternatif: `app/reranker.py`'deki lokal CrossEncoder'a geç, ağ round-trip'i tamamen kalkar.

**4. Index'e belge ekle, chunk arzını doğrula.** Hedef ≥2000 child chunk.

```bash
python tools/bench_generate.py --list-docs
```

**5. `bench_generate.py`'ye resume + belge kotası ekle.** Ö3'teki yama. Belge başına en fazla
`ceil(n / belge_sayısı × 1,5)` soru — tek büyük PDF'in 1000 sorunun 600'ünü üretmesini engelle.

**6. 1000 soruyu üret ve örnekleyerek gözden geçir.**

```bash
python tools/bench_generate.py --n 1000 --seed 42 --resume
```

1000 soruyu tek tek okuma. `dataset_review.csv`'den **rastgele 60 tane** örnekle (tip ve
zorluk dengeli), kötü oranını hesapla. %10'un altındaysa gerisini geç. Örneklem oranını
`dataset_meta.json`'a yaz ki raporda "n=1000, elle doğrulanan 60, hata oranı %X" diyebilesin.

**7. Katman 1: retrieval koşusu.**

```bash
python tools/bench_run.py --no-answer --resume
python tools/bench_report.py
```

Rapora bakarken **önce bozulma oranını kontrol et** (C1'den gelen `rerank_ok` / `bm25_ok`
yüzdeleri). %95'in altındaysa sonuçlar geçersiz, 3. adıma dön. Sonra `ngram_ortusme`'ye göre
dilimlenmiş recall'a bak — düşük örtüşmeli (<%5) sorularda recall belirgin düşüyorsa
benchmark anlambilimi değil kelime örtüşmesini ölçüyor demektir.

**8. Katman 2: 200 soruluk cevap kalitesi alt kümesi.**
Rastgele değil **katmanlı** örnekle: zorluk (kolay/orta/zor) × retrieval sonucu (rank 1 /
rank 2–5 / bulunamadı) çaprazından dengeli çek. Bulunamayanları dahil etmek şart — T1'in
yanlış context'le ne yaptığını ancak orada görürsün. `screen`/`tmux` içinde koştur.

**9. Ablasyon.** Katman 1 ucuz olduğu için artık gerçekten yapılabilir. Aynı 1000 soruyla:

- `HYBRID_ENABLED=false` → vector-only taban çizgisi
- `BM25_WEIGHT` ∈ {0,3 · 0,7 · 1,0}
- `RERANK_CANDIDATES` ∈ {10 · 20 · 40}
- `ARTICLE_BOOST=0` → Ö1'deki boost gerçekten yardım ediyor mu
- reranker kapalı → BGE'nin katkısı kaç puan

Her koşunun `summary.json`'ını ayrı dosyaya al (`summary_<yapılandırma>.json`), McNemar ile
karşılaştır.

---

## ÖRNEKLEM BÜYÜKLÜĞÜ NE KAZANDIRIYOR

Gerçek recall %80 varsayımıyla, 95% güven aralığının yarı genişliği:

| n | ± yarı genişlik | Ayırt edilen fark | Yorum |
|---|---|---|---|
| 58 | ±%10,3 | ~20 puan | Mevcut durum — çoğu ayar denemesi gürültü |
| 150 | ±%6,4 | ~13 puan | Belgede hedeflenen |
| 200 | ±%5,5 | ~11 puan | Katman 2 için yeterli |
| **1000** | **±%2,5** | **~5 puan** | Katman 1 — ayar farkları görünür hâle gelir |

Sağdaki sütun bağımsız iki örneklem içindir. Aynı soru setiyle eşleştirilmiş karşılaştırmada
(McNemar) ayırt edilebilen fark çok daha küçük — 1000 soruda 2 puanlık farklar bile anlamlı
çıkabilir. Bu yüzden ablasyonları **mutlaka aynı veri setiyle** koştur.
