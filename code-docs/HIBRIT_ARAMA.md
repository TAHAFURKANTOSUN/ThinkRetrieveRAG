# Hibrit Arama (Vector + BM25)

## Ne değişti

Önceden `retrieval.py` **saf kNN** yapıyordu. Artık iki retriever paralel çalışıp
Reciprocal Rank Fusion ile birleşiyor:

```
query ──┬── Mursit embedding → OpenSearch kNN   (candidate_k=20)
        └── ham metin        → OpenSearch BM25  (BM25_CANDIDATE_K=20)
                                      │
                            RRF (skor değil SIRA birleşimi)
                                      │
                            RERANK_CANDIDATES=20
                                      │
                            BGE Reranker (Kaggle) → top_k=5
                                      │
                            Parent chunk'lar (rerank sırası korunur)
```

`retrieve(query, top_k, candidate_k)` imzası ve `{"children", "parents"}` dönüş
şekli **aynen korundu**. `main.py`, `verifier.py`, reranker, embedding, parent
mantığı hiç değişmedi.

## Neden RRF

kNN skoru 0–1 arası, BM25 skoru sınırsız. Doğrudan toplamak bir tarafı ezer.
RRF skorları değil **sıraları** birleştirir:

```
score(d) = w_vec / (k + rank_vec) + w_bm25 / (k + rank_bm25)
```

OpenSearch plugin'i gerekmiyor, ağırlıklar `.env`'den ayarlanıyor, her adım
loglanabiliyor.

## Türkçe analyzer — dürüst tablo

Ankette "feshedilmesi ↔ fesih eşleşir" demiştim, **yanlıştı**. Ölçtüm:
Snowball Türkçe stemmer'ı ünlü düşmesini çözmüyor.

| Kelime grubu | Stemmer tek başına |
|---|---|
| tazminat, tazminatın, tazminatı | tam toplanıyor |
| yükümlülük, yükümlülüğü | tam toplanıyor |
| sözleşme, sözleşmenin, sözleşmeler | 4/5 |
| madde, maddesi, maddenin | 3/4 |
| **fesih, feshi, feshin** | **1/5** |
| **hüküm, hükmü, hükümler** | **1/5** |
| **akit, akdi** | **2/4** |

Bu yüzden stemmer'dan **sonra** stem seviyesinde sinonim filtresi ekledim.
Kurallar `tools/gen_synonyms.py` ile üretiliyor ve çakışan stem'ler otomatik
eleniyor:

```
kan → kanun    elendi   ("kan" kelimesi de "kan" stem'ine iniyor)
is  → isim     elendi   ("iş/işi" de "is" stem'ine iniyor)
bor → borç     elendi   ("borsa" da "bor" stem'ine iniyor)
sur → süre     elendi   ("sur" da "sur" stem'ine iniyor)
```

25 terimden 16 temiz kural kaldı.

Analyzer zinciri:

```
standard tokenizer
  → apostrophe          (Ankara'da → Ankara)
  → lowercase(turkish)  (İ/I sorununu doğru çözer)
  → stop(_turkish_)
  → stemmer(turkish)
  → asciifolding        (sozlesme == sözleşme)
  → turkish_legal_synonyms
```

Kalan morfolojik varyasyonu **vector arama yakalıyor** — hibrit aramanın var olma
sebebi tam olarak bu: BM25 kesin terim ve sayı, vector semantik ve morfoloji.

## Madde numarası boost'u

Sorguda madde/kanun kalıbı varsa `section.text` ve `text` alanlarına phrase boost:

| Sorgu | Yakalanan |
|---|---|
| `Madde 5 ne diyor?` | `5` |
| `madde 5/2 hakkında` | `5/2` |
| `md. 12 nedir` | `12` |
| `141. madde neyi düzenler` | `141` |
| `TCK 141 nedir` | `TCK`, `141` |
| `6098 sayılı kanun` | `6098` |
| `sözleşmenin feshi nasıl olur` | (yok — boost uygulanmaz) |

## Zorunlu adım: yeniden index

Mapping değişti (`turkish_legal` analyzer, `section.text`, `document_name.text`).
Mevcut index bu ayarları **almaz**:

```bash
python -m app.create_index --force
# sonra belgeleri tekrar yükle
python tools/check_analyzer.py      # analyzer'ı canlı doğrula
```

`check_analyzer.py` gerçek OpenSearch'te `_analyze` API'sini çağırıp 20 kelime
çiftinin eşleşip eşleşmediğini, ayrıca 6 yanlış-pozitif kontrolünü gösterir.
Sinonim kuralları Python stemmer'ıyla üretildi; Lucene'in çıktısı birebir aynı
olmayabilir, o yüzden bu kontrolü çalıştır.

## Güvenlik ağı

| Durum | Davranış |
|---|---|
| Index eski mapping'de | BM25 hata verir → **vector-only devam**, sistem çökmez |
| `HYBRID_ENABLED=false` | BM25 sorgusu hiç atılmaz, eski davranış |
| `BM25_WEIGHT=0` | Füzyon sadece vector sonuçlarını döndürür |

## Ayarlar

```bash
HYBRID_ENABLED=true
RRF_K=60                # büyüdükçe üst sıraların avantajı azalır
VECTOR_WEIGHT=1.0
BM25_WEIGHT=0.7         # BM25'e daha az güven (analyzer sınırlı)
BM25_CANDIDATE_K=20
RERANK_CANDIDATES=20    # artırmak recall'i yükseltir, Kaggle'ı yavaşlatır
ARTICLE_BOOST=3.0
SECTION_BOOST=2.0
```

## Test

```
tests/test_hybrid.py    37 assertion — RRF formülü, madde regex,
                        sorgu gövdesi, fallback, HYBRID_ENABLED=false,
                        parent sırası regresyonu
```

Log çıktısı:

```
[RETRIEVAL] hybrid: vector=20 bm25=20 fused=31 ortak=9 madde=['5']
[RERANK] selected=31 parents=4
```

`ortak` sayısı iki retriever'ın da bulduğu chunk sayısı — düşükse iki yöntem
farklı şeyler buluyor demektir, hibrit aramadan en çok fayda o durumda gelir.
