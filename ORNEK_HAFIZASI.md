# Örnek Hafızası: ara cevap → benzer örnekler → son cevap

## Akış

```
soru → retrieval → T1 ARA CEVAP (ekranda akar)
                        │
                        ▼
      QA hafızasında benzer sorular (QA_MIN_SIMILARITY)
                        │
         ┌──────────────┴──────────────┐
   eşiği geçen yok                eşiği geçen var
   ara cevap = son cevap          T1 SON CEVAP (2. tur)
   (ek gecikme yok)               ekranda ara cevabın yerine geçer
         └──────────────┬──────────────┘
                        ▼
                 GLM doğrulama (son cevap üzerinde)
                        │
     PASS + güven ≥ QA_STORE_MIN_CONFIDENCE → hafızaya eklenir
```

- **Örnekler bilgi kaynağı değildir.** T1'e yalnızca benzer bir sorunun nasıl
  yapılandırıldığını, hangi noktalara değinildiğini ve atıfın nasıl yapıldığını
  gösterir. Olgular yine yalnızca yüklenen belgelerden gelir; GLM doğrulayıcı
  örnekleri kaynak saymaz.
- İkinci T1 turu cevap süresini yaklaşık ikiye katlar. Bu yüzden yalnızca eşiği
  geçen örnek varsa çalışır.
- Hafıza ayrı bir OpenSearch index'inde durur (`QA_INDEX`, varsayılan
  `rag_qa_examples`). İlk kullanımda kendiliğinden oluşturulur; belge index'ine
  dokunmaz.
- Hafıza ya da ikinci tur hata verirse akış çökmez; ara cevap kullanılır.

## Hafıza nasıl büyür

| Kaynak | Nasıl eklenir |
|---|---|
| `verified` | Canlı sohbette GLM'in PASS ve yeterli güven verdiği cevaplar (otomatik) |
| `manual` | Arayüzde cevabın altındaki "👍 Bu cevabı örneklere ekle" düğmesi |
| `generated` | `python tools/qa_seed.py --n 50` — belgelerden GLM ile üretilir, PASS almayan eklenmez |
| `benchmark` | `python tools/qa_seed.py --from-bench` — eski benchmark koşularındaki PASS cevaplar |

Aynı soru (büyük/küçük harf, noktalama ve Türkçe karakter farkı gözetilmeden)
yeniden eklenirse eski kaydın üzerine yazılır.

## Başlangıç

```bash
python tools/qa_seed.py --from-bench          # eski PASS cevaplar (~24)
python tools/qa_seed.py --n 50                # belgelerden 50 örnek (GLM)
python tools/qa_seed.py --n 20 --pipeline     # cevabı gerçek sistem (T1) yazsın; yavaş
python -m app.qa_memory                       # kayıt sayıları
python -m app.qa_memory "fesih nasıl yapılır" # en yakın örnekler + benzerlik
```

## Eşiği ayarlama

`QA_MIN_SIMILARITY=0.80` başlangıç değeridir; Mursit-Large skorları ölçülmeden
seçildi. `python -m app.qa_memory "soru"` birkaç gerçek soru için en yakın
örnekleri skoruyla listeler (`+` işaretliler eşiği geçenler). Alakasız örnekler
eşiği geçiyorsa yükseltin, benzer sorular kaçıyorsa düşürün.

## Benchmark ile ilişki

`tools/bench_run.py` bu adımı kullanmaz (tek tur T1). `--from-bench` ile
eklenen sorular benchmark veri setinden geldiği için, ileride cevap kalitesi bu
adımla ölçülecekse sızıntı olmaması adına `QA_EXCLUDE_SOURCES=benchmark` verin.

## API

- `GET /api/v1/qa/stats` — kaynağa göre kayıt sayısı
- `POST /api/v1/qa` — `{"question": "...", "answer": "..."}` elle ekleme
- `/api/v1/chat` yanıtında `qa` alanı: `refined`, `examples`, `stored`, (`refine_failed`)
- `/api/v1/chat/stream` yeni olaylar: `examples`, `replace` (`reason: "refine"`), `qa`
