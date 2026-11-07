"""
Benchmark veri setini ve sonuc dosyasini OKUMA/YAZMA icin ortak kod.

Neden ayri modul (kod incelemesi 2026-09-26, bulgu 2, 4 ve 9):

    bench_run, bench_gold, qa_decontam ve qa_seed ayni veri setini
    FARKLI okuyordu:
      - review CSV yokken bench_run JSONL'deki keep=0'i yok sayiyor,
        qa_decontam sayiyordu: ayni kosuda 58 soru olculup 56'si
        dekontamine ediliyordu.
      - "FALSE" (Excel) ve "0.0" tut, bos hucre ele sayiliyordu.
      - Kullaniciya "altin_cevap'i CSV'de duzelt" deniyordu ama hicbir
        arac CSV'deki altin_cevap'i okumuyordu; bench_gold CSV'yi
        JSONL'den yeniden yazip duzeltmeyi SILIYORDU.
      - --resume ve ozet satirlari yalnizca id ile eslestiriyordu:
        veri seti yeniden uretilince (id'ler yine q0001...) ESKI
        sorularin sonuclari yeni sorularinmis gibi sayiliyordu.

Kurallar:
    - Tek dogruluk kaynagi: dataset.jsonl + dataset_review.csv.
      CSV'deki elle verilmis kararlar JSONL'nin UZERINE uygulanir:
        keep         bos hucre = JSONL'deki deger
        soru         bos degilse CSV kazanir
        altin_cevap  bos degilse CSV kazanir
    - Yazarken once yedek (.bak.<zaman>); CSV'ye eklenmis ek sutunlar
      (gozden geciren notlari vb.) korunur.
    - Sonuc satirlari soru icerigi imzasiyla (veri_imza) eslesir.
"""

import csv
import hashlib
import json
import os
import shutil
import time


BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

OUT_DIR = os.path.join(BASE, "benchmark")

JSONL_ADI = "dataset.jsonl"
CSV_ADI = "dataset_review.csv"
META_ADI = "dataset_meta.json"

CSV_ALANLARI = [
    "id", "keep", "soru", "altin_cevap", "tip", "zorluk",
    "beklenen_belge", "beklenen_sayfa", "beklenen_bolum",
    "ngram_ortusme", "kaynak_metin", "beklenen_chunk_id",
]

# CSV'de elle duzeltilebilen metin alanlari
DUZELTILEBILIR = ("soru", "altin_cevap")

_HAYIR = {"0", "0.0", "false", "hayir", "hayır", "no", "n", "h"}
_EVET = {"1", "1.0", "true", "evet", "yes", "y", "e"}


def _dizin(out_dir):
    return out_dir or OUT_DIR


def keep_coz(deger, varsayilan=True):
    """keep hucresini yorumlar.

    bos / None / tanimsiz -> varsayilan (JSONL'deki karar)
    0, 0.0, false, FALSE, hayir, no -> False
    1, 1.0, true, TRUE, evet, yes   -> True
    """

    if deger is None:
        return varsayilan

    if isinstance(deger, bool):
        return deger

    if isinstance(deger, (int, float)):
        return deger != 0

    metin = str(deger).strip().lower()

    if metin in _HAYIR:
        return False

    if metin in _EVET:
        return True

    return varsayilan


def jsonl_oku(yol):

    if not os.path.exists(yol):
        return []

    with open(yol, encoding="utf-8") as f:
        return [json.loads(s) for s in f if s.strip()]


def csv_oku(yol):
    """Doner: (sutunlar, {id: satir})"""

    if not os.path.exists(yol):
        return [], {}

    with open(yol, encoding="utf-8-sig", newline="") as f:
        okuyucu = csv.DictReader(f)
        satirlar = {
            (s.get("id") or "").strip(): s
            for s in okuyucu if (s.get("id") or "").strip()
        }
        return list(okuyucu.fieldnames or []), satirlar


def veri_seti_oku(out_dir=None, sadece_aktif=True):
    """dataset.jsonl + review CSV kararlari.

    Doner: (kayitlar, bilgi)
      bilgi = {"toplam", "aktif", "elenen", "csv": bool,
               "duzeltilen": {"soru": n, "altin_cevap": n},
               "csv_disi": [JSONL'de olmayan CSV id'leri]}

    Her kayitta "keep" 1/0'a normalize edilir.
    """

    dizin = _dizin(out_dir)

    kayitlar = jsonl_oku(os.path.join(dizin, JSONL_ADI))

    _, csv_satirlari = csv_oku(os.path.join(dizin, CSV_ADI))

    duzeltilen = {alan: 0 for alan in DUZELTILEBILIR}

    for kayit in kayitlar:

        aktif = keep_coz(kayit.get("keep"), True)

        satir = csv_satirlari.get(kayit.get("id"))

        if satir is not None:

            aktif = keep_coz(satir.get("keep"), aktif)

            for alan in DUZELTILEBILIR:

                deger = str(satir.get(alan) or "").strip()

                # Bosluk farki duzeltme sayilmaz; satir sonlari korunur
                if deger and " ".join(deger.split()) != " ".join(
                    str(kayit.get(alan) or "").split()
                ):
                    kayit[alan] = deger
                    duzeltilen[alan] += 1

        kayit["keep"] = 1 if aktif else 0

    idler = {k.get("id") for k in kayitlar}

    bilgi = {
        "toplam": len(kayitlar),
        "aktif": sum(1 for k in kayitlar if k["keep"]),
        "csv": bool(csv_satirlari),
        "duzeltilen": duzeltilen,
        "csv_disi": sorted(i for i in csv_satirlari if i not in idler),
    }

    bilgi["elenen"] = bilgi["toplam"] - bilgi["aktif"]

    if sadece_aktif:
        kayitlar = [k for k in kayitlar if k["keep"]]

    return kayitlar, bilgi


def bilgiyi_yazdir(bilgi):

    if not bilgi["toplam"]:
        return

    parca = [f"{bilgi['aktif']}/{bilgi['toplam']} soru aktif"]

    if bilgi["elenen"]:
        parca.append(f"{bilgi['elenen']} elenmis (keep=0)")

    duz = {k: v for k, v in bilgi["duzeltilen"].items() if v}

    if duz:
        parca.append("CSV'den duzeltme: " + ", ".join(
            f"{k} {v}" for k, v in duz.items()))

    print("Veri seti: " + "; ".join(parca))

    if not bilgi["csv"]:
        print("UYARI: dataset_review.csv yok; JSONL'deki keep kullaniliyor.")

    if bilgi["csv_disi"]:
        print(f"UYARI: CSV'de JSONL'de olmayan {len(bilgi['csv_disi'])} id var "
              f"(ornek: {bilgi['csv_disi'][:3]}); yok sayildi.")


def yedekle(out_dir=None, adlar=(JSONL_ADI, CSV_ADI, META_ADI), zaman=None):
    """Var olan dosyalari <ad>.bak.<zaman> olarak kopyalar. Doner: zaman."""

    dizin = _dizin(out_dir)
    zaman = zaman or int(time.time())

    for ad in adlar:
        yol = os.path.join(dizin, ad)
        if os.path.exists(yol):
            shutil.copy2(yol, f"{yol}.bak.{zaman}")

    return zaman


def veri_seti_yaz(kayitlar, out_dir=None, yedek=True, meta=None,
                  ek_sutunlari_koru=True):
    """JSONL + review CSV yazar (TUM kayitlar, keep=0 dahil).

    CSV'de CSV_ALANLARI disinda sutun varsa (notlar vb.) id'ye gore
    korunur. Yepyeni bir set yazilirken (bench_generate) koruma
    kapatilir: ayni id artik baska bir soru.
    Doner: yedek zamani ya da None.
    """

    dizin = _dizin(out_dir)
    os.makedirs(dizin, exist_ok=True)

    zaman = yedekle(dizin) if yedek else None

    jsonl_yol = os.path.join(dizin, JSONL_ADI)
    csv_yol = os.path.join(dizin, CSV_ADI)

    eski_sutunlar, eski_satirlar = (
        csv_oku(csv_yol) if ek_sutunlari_koru else ([], {})
    )

    ek_sutunlar = [s for s in eski_sutunlar if s and s not in CSV_ALANLARI]

    with open(jsonl_yol, "w", encoding="utf-8") as f:
        for kayit in kayitlar:
            temiz = {k: v for k, v in kayit.items() if not k.startswith("_")}
            f.write(json.dumps(temiz, ensure_ascii=False) + "\n")

    with open(csv_yol, "w", encoding="utf-8-sig", newline="") as f:

        writer = csv.DictWriter(f, fieldnames=CSV_ALANLARI + ek_sutunlar)
        writer.writeheader()

        for kayit in kayitlar:
            satir = {k: kayit.get(k) for k in CSV_ALANLARI}
            eski = eski_satirlar.get(kayit.get("id")) or {}
            satir.update({k: eski.get(k) for k in ek_sutunlar})
            writer.writerow(satir)

    if meta is not None:
        with open(os.path.join(dizin, META_ADI), "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)

    return zaman


# ============================================================
# SONUC SATIRLARI
# ============================================================

def _sha(metin):
    return hashlib.sha1(metin.encode("utf-8")).hexdigest()[:12]


def soru_imzasi(kayit):
    """Retrieval + cevap uretimini etkileyen alanlarin imzasi.

    Soru metni ya da beklenen chunk degisirse eski sonuc gecersizdir
    (yeniden uretilmis veri setinde ayni id baska bir soru olabilir).
    """

    return _sha("\x1f".join([
        " ".join(str(kayit.get("soru") or "").split()),
        str(kayit.get("beklenen_chunk_id") or ""),
        str(kayit.get("beklenen_parent_id") or ""),
    ]))


def altin_imzasi(kayit):
    """Puanlamayi etkileyen altin cevabin imzasi (yoksa None)."""

    altin = " ".join(str(kayit.get("altin_cevap") or "").split())

    return _sha(altin) if altin else None


def sonuclari_oku(yol):

    if not os.path.exists(yol):
        return []

    satirlar = []

    with open(yol, encoding="utf-8") as f:
        for satir in f:
            satir = satir.strip()
            if not satir:
                continue
            try:
                satirlar.append(json.loads(satir))
            except json.JSONDecodeError:
                continue

    return satirlar


def son_satirlar(satirlar):
    """Ayni id icin EN SON yazilan satir (yeniden puanlama satiri
    eskisinin yerine gecer). Ilk gorulme sirasi korunur."""

    son = {}

    for satir in satirlar:
        son[satir.get("id")] = satir

    return list(son.values())


def guncel_satirlar(satirlar, kayitlar):
    """Yalnizca guncel veri setindeki (aktif) sorulara ait ve soru
    imzasi tutan satirlar. Doner: (guncel, bayat_sayisi)."""

    imzalar = {k["id"]: soru_imzasi(k) for k in kayitlar}

    guncel = []
    bayat = 0

    for satir in son_satirlar(satirlar):

        imza = satir.get("veri_imza")

        if imza is not None and imzalar.get(satir.get("id")) == imza:
            guncel.append(satir)
        else:
            bayat += 1

    return guncel, bayat
