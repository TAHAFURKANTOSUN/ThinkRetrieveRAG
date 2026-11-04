# Örnek Hafızası: ara cevap → benzer örnekler → son cevap

ThinkRetrieve (arXiv:2608.10928) yönteminin bu sisteme uyarlaması. Makale ile
farklar ve gerekçeler: `THINKRETRIEVE_UYUM_RAPORU.md`.

## Akış

```
soru → retrieval → T1 ARA CEVAP (ekranda akar)
                        │
       ┌────────────────▼──────────────────┐   en fazla QA_MAX_STEPS kez
       │ ara cevapla ara: Enc(soru + ara cevap)  (QA–QA)                │
       │ daha önce verilen örnekler hariç, onay bekleyenler hariç       │
       │        │                                                      │
       │  eşiği geçen yok ──► döngü biter (ek gecikme yok)             │
       │  eşiği geçen var ──► T1: "tekrar kontrol et, örneğe bak,      │
       │                       ANA NOKTALAR → CEVAP"                   │
       │                       ekranda cevabın yerine geçer            │
       └────────────────┬──────────────────┘
                        ▼
                 GLM doğrulama (son cevap üzerinde)
                        │
     PASS + güven ≥ QA_STORE_MIN_CONFIDENCE → hafızaya eklenir
                                              (QA_AUTO_APPROVE=false: onay bekler)
```

- **Örnekler bilgi kaynağı değildir.** T1'e benzer bir sorunun hangi adımlarla
  (ilgili hüküm → şartlar → uygulama → sonuç) çözüldüğünü gösterir. Olgular
  yalnızca yüklenen belgelerden gelir. Örnek cevaplarındaki sayfa/belge
  atıfları prompt'a konmadan önce silinir (`strip_citations`).
- **Arama QA–QA:** korpus vektörü `soru + cevap`, sorgu `soru + ara cevap`
  (makale Eq. 5). `QA_QUERY_MODE=q` eski davranış (yalnızca soru).
- **Makale şablonu:** T1'e "bir daha kontrol et → benzer soru ve çözüm yolu →
  asıl soruya dön" verilir; çıktı `ANA NOKTALAR:` + `CEVAP:` biçimindedir,
  kullanıcıya yalnızca CEVAP gider. Düşünme izi dışarıdan sürdürülemediği için
  (Kaggle sunucusu) örnek iz *içine* değil, bu açık adıma konur.
- **Çok adımlı:** `QA_MAX_STEPS=2` ile son cevaptan yeniden arama yapılır; aynı
  örnek ikinci kez verilmez. Her adım bir T1 çağrısı (~60 sn) ekler.
- Hafıza ya da ikinci tur hata verirse akış çökmez; son geçerli cevap kullanılır.

## Hafıza nasıl büyür

| Kaynak | Nasıl eklenir | Durum |
|---|---|---|
| `verified` | Canlı sohbette GLM PASS + yeterli güven (otomatik) | **onay bekler** (`QA_AUTO_APPROVE=false`) |
| `manual` | Sohbetteki "👍" düğmesi ya da admin panelinde "Yeni Örnek" | onaylı |
| `bank` | `python tools/qa_bank.py --load` — [`bank/ornek_bankasi.md`](bank/ornek_bankasi.md): değerlendirme setinden bağımsız, adım adım çözümlü sabit banka (makaledeki örnek bankasının karşılığı) | onaylı (`--pending` ile onay bekler) |
| `generated` | `python tools/qa_seed.py --n 50` — belgelerden, çözüm yolu biçiminde; PASS almayan ve değerlendirme setine > 0.90 benzeyen eklenmez | onaylı |
| `benchmark` | `python tools/qa_seed.py --from-bench` — **sızıntılı**, ölçümden önce silin | onaylı |

Onay bekleyen örnekler aramada kullanılmaz. Makalede örnek bankası statik;
burada GLM'in kaçırdığı bir hata benzer sorularda örnek olarak geri dönebilir.
Admin panelinde "Onay bekleyen" filtresiyle gözden geçirip onaylayın.

Aynı soru (büyük/küçük harf, noktalama ve Türkçe karakter farkı gözetilmeden)
yeniden eklenirse eski kaydın üzerine yazılır. İstisna: canlı sohbetten gelen
otomatik (`verified`) cevap, elle ya da bankadan eklenmiş örneğin üzerine yazılmaz.

## Başlangıç

```bash
python -m app.qa_memory --reembed             # mod/model değiştiyse vektörleri yenile
python tools/qa_decontam.py --drop-source benchmark --apply   # sızıntılı örnekleri sil
python tools/qa_bank.py --embed               # örnek bankası: biçim + sızıntı denetimi
python tools/qa_bank.py --load --replace      # bankayı yükle (eski banka kayıtları silinir)
python tools/qa_seed.py --n 15 --rpm 6        # belgelerden örnek (GLM kotasına dikkat)
python tools/qa_seed.py --n 20 --pipeline     # cevabı gerçek sistem (T1) yazsın; yavaş
python -m app.qa_memory                       # kayıt sayıları
python -m app.qa_memory "fesih nasıl yapılır" # en yakın örnekler + benzerlik
```

## Örnek bankası

Makalede örnek bankası (NuminaMath-1.5) değerlendirme setlerinden ayrı, adım
adım çözümlü ve **statik** bir korpus. Buradaki karşılığı
[`bank/ornek_bankasi.md`](bank/ornek_bankasi.md): özel hukuk ve hukuk usulünden
140 vaka tipi soru (17 kolay, 84 orta, 39 zor); her cevap
*İlgili hüküm → Şartlar → Uygulama → Sonuç* biçiminde.

`tools/qa_bank.py` yüklemeden önce denetler ve işaretlenen örneği yüklemez:

| Denetim | Makaledeki karşılığı |
|---|---|
| soru ≥ 50, çözüm ≥ 100 karakter; atıf yok | korpus filtresi |
| değerlendirme sorusuyla tam eşleşme | tam eşleşme çıkarma |
| QA-QA kosinüs > 0.90 (`--embed`, `--load`) | kosinüs > 0.90 çıkarma |
| `kaynak_metin` / `altin_cevap` ile 8 ardışık ortak sözcük; altın cevap örtüşmesi | aynı altın cevaplı örnekleri dışlama (Ek G, H) |
| soru kök Jaccard ≥ 0.50 | (embedding'siz ortam için kaba alt sınır) |

Son denetim: [`bank/DENETIM.md`](bank/DENETIM.md). Kosinüs sütunu Mursit
gerektirir: `python tools/qa_bank.py --embed --report bank/DENETIM.md`.

İstemde örnek başına `QA_EXAMPLE_A_CHARS` (varsayılan 700) karakter yer var;
bankadaki çözümlerin yarısı 700'ü biraz aşıyor (en uzunu 838). Kırpma
"Sonuç" adımını korur ve ara adımları kısaltır. Tam metin için
`QA_EXAMPLE_A_CHARS=850` yeterli.

Banka bir dil modeliyle hazırlandı; yüklemeden önce bir hukukçunun gözden
geçirmesi önerilir. Değişiklikten sonra `--load --replace` ile yeniden yükleyin.

## Eşiği ayarlama

`QA_MIN_SIMILARITY=0.60`, `newmindai/Mursit-Large-TR-Retrieval` ile tek bir
sorguda **yalnızca soru** vektörleriyle ölçüldü (aynı konu 0.67, yakın konu
0.50–0.52, alakasız 0.30–0.42). QA–QA'ya geçince skor dağılımı değişir; eşiği
benchmark'taki tarama ile yeniden seçin (`bench_run.py --modes ... tr` çıktısındaki
"QA_MIN_SIMILARITY taraması"). Temel `Mursit-Large` (MLM modeli) kullanılırsa
skorlar 0.90–0.92'ye yığılır ve hiçbir eşik çalışmaz.

## Ölçüm

`BENCHMARK.md` → "ThinkRetrieve karşılaştırması". Beş mod (ST, TTS, S-ICL,
Rand, TR) aynı soru ve bağlamla altın cevaba göre puanlanır. Benchmark kaynaklı
örnekler koşu sırasında otomatik dışlanır; soru kendisiyle eşleşmez.

## Yönetim paneli

Arayüzde sol menüdeki **🧠 Örnek Hafızası** sekmesi:

- **Özet:** toplam örnek, en az bir kez kullanılan örnek, toplam kullanım,
  geçerli benzerlik eşiği ve kaynaklara göre dağılım.
- **Benzerlik testi:** bir soru yazın; en yakın 10 örnek, eşik uygulanmadan
  skorlarıyla listelenir. Kırmızı çizgi eşiktir; yeşil kartlar sohbette ikinci
  turu tetikler. Eşiği ayarlamak için `python -m app.qa_memory "soru"` ile aynı iş.
- **Örnek listesi:** soru metninde arama, kaynak filtresi, sıralama (en yeni,
  en çok/az kullanılan, son kullanılan, güven). Soruya tıklayınca cevap açılır.
- **Düzenle / Yeni örnek:** soru veya cevap metni değiştirilebilir. Soru
  değişirse kimlik (`qa_id`) de değişir ve vektör yeniden hesaplanır; kaynak,
  güven ve kullanım sayacı korunur. Aynı soru zaten varsa kayıt reddedilir.
- **Sil:** tek tek ya da kutucuklarla seçip toplu.

**Kullanım sayacı:** bir örnek sohbette ikinci turda (son cevap) kullanıldığında
`use_count` bir artar ve `last_used_at` yazılır. Hiç kullanılmayan ya da
alakasız sorularda sürekli çıkan örnekleri ayıklamak için "En az / en çok
kullanılan" sıralamasını kullanın. Eski index'e bu alanlar ilk kullanımda
kendiliğinden eklenir.

> **Güvenlik:** panelin ve `/api/v1/qa` uçlarının kimlik doğrulaması yok.
> Proje yalnızca kendi bilgisayarınızda (localhost) çalışırken sorun değil;
> ngrok vb. ile dışarı açarsanız herkes örnekleri silip değiştirebilir.

## API

- `GET /api/v1/qa/stats` — kaynağa göre kayıt sayısı, kullanım özeti
- `GET /api/v1/qa?q=&source=&sort=&page=&size=` — liste
- `GET /api/v1/qa/similar?q=...&k=10` — benzerlik testi (eşiksiz)
- `GET /api/v1/qa/{qa_id}` — tek kayıt
- `POST /api/v1/qa` — `{"question": "...", "answer": "..."}` elle ekleme (aynı soru varsa 409)
- `PUT /api/v1/qa/{qa_id}` — düzenleme
- `DELETE /api/v1/qa/{qa_id}` — silme; `POST /api/v1/qa/delete` `{"ids": [...]}` toplu silme
- `/api/v1/chat` yanıtında `qa` alanı: `refined`, `examples`, `stored`, (`refine_failed`)
- `/api/v1/chat/stream` yeni olaylar: `examples`, `replace` (`reason: "refine"`), `qa`
