"""
Veri setindeki chunk_id'leri MEVCUT index'e yeniden baglar.

    python tools/bench_relink.py              # kuru calisma, hicbir sey yazmaz
    python tools/bench_relink.py --apply      # dataset.jsonl'i gunceller


============================================================
NEDEN GEREKLI
============================================================

chunk_id ve parent_id her index'lemede yeniden uretiliyor:

    app/chunking/aware.py
        "chunk_id": f"child_{uuid.uuid4().hex}"
        parent_id  = f"parent_{uuid.uuid4().hex}"

uuid4 rastgele. Yani `python -m app.create_index --force` calistirip
belgeleri yeniden yukledigin anda veri setindeki BUTUN id'ler artik
var olmayan chunk'lari gosteriyor.

Belirti - retrieval mukemmel calisirken metrikler tam sifir:

    Recall@1..10     %0.0
    chunk_hit        %0.0
    parent_hit       %0.0
    sayfa_hit       %65.5      <-- retrieval CALISIYOR
    hic bulunamayan %100.0

sayfa_hit calisiyor cunku sayfa numarasi ve belge adi index'lemeden
etkilenmiyor. Calisan bir retriever 58 sorunun 58'inde birden tam
sifir alamaz; bu bir id uyusmazligidir, retrieval hatasi degil.


============================================================
NASIL CALISIYOR
============================================================

dataset.jsonl her kayitta `kaynak_metin` tutuyor (chunk metninin ilk
600 karakteri). Bu metin index'lemeden etkilenmiyor. Script her soru
icin:

    1. kaynak_metin ile index'te arama yapar
       (ayni belgeyle sinirli, sadece child chunk'lar)
    2. adaylari kaynak_metin ile kelime ortusmesine gore puanlar
    3. esigi gecen en iyi adayin id'lerini yazar

Chunking DEGISMIS olsa bile calisir: yeni chunk'in metni eskisiyle
birebir ayni olmak zorunda degil, yeterince ortusmesi yeterli. Bu
sayede C4/C5/C6 gibi chunking duzeltmelerinden sonra veri setini ve
elle gozden gecirme emegini bastan uretmek gerekmiyor.

Esigi gecemeyen sorular `keep=0` yapilir - o chunk artik mevcut
degil (ornegin gurultu filtresine takilmis ya da baska bir chunk'a
karismis olabilir).
"""

import argparse
import csv
import json
import os
import re
import shutil
import sys
import time

from dotenv import load_dotenv


load_dotenv()

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if BASE not in sys.path:
    sys.path.insert(0, BASE)


from app.opensearch.client import (      # noqa: E402
    get_client,
    OPENSEARCH_INDEX,
)


OUT_DIR = os.path.join(BASE, "benchmark")

# Bu oranin altinda kalan eslesmeler kabul edilmez
VARSAYILAN_ESIK = 0.55

# Her soru icin index'ten kac aday cekilecek
ADAY_SAYISI = 25


# ============================================================
# METIN KARSILASTIRMA
# ============================================================

def _sadelestir(metin):
    cevrim = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosucgiosu")
    return (metin or "").translate(cevrim).lower()


def kelimeler(metin):
    return _sadelestir(
        re.sub(r"[^\w\s]", " ", metin or "")
    ).split()


def ortusme(kaynak, aday):
    """kaynak_metin'in kac kelimesi aday chunk'ta geciyor.

    Yon onemli: kaynak_metin chunk'in ILK 600 karakteri, aday ise
    tam chunk. Yani aday kaynaktan uzun olabilir. Bu yuzden oran
    KAYNAK uzerinden hesaplaniyor - Jaccard degil, kapsama.

    C6 duzeltmesinden sonra chunk'larin basinda bolum basligi oneki
    var; bu adayi uzatiyor ama kapsama oranini dusurmuyor.
    """

    k = kelimeler(kaynak)

    if not k:
        return 0.0

    a = set(kelimeler(aday))

    if not a:
        return 0.0

    return sum(1 for kelime in k if kelime in a) / len(k)


# ============================================================
# INDEX SORGUSU
# ============================================================

def aday_bul(client, kaynak_metin, belge):
    """kaynak_metin'e benzeyen child chunk'lari getirir."""

    filtreler = [{"term": {"chunk_type": "child"}}]

    if belge:
        filtreler.append({"term": {"document_name": belge}})

    # match_phrase degil match: chunking degistiyse birebir ifade
    # bulunmayabilir, ama kelimeler duruyordur.
    body = {
        "size": ADAY_SAYISI,
        "_source": [
            "chunk_id", "parent_id", "document_name",
            "page", "section", "text",
        ],
        "query": {
            "bool": {
                "must": [{
                    "match": {
                        "text": {
                            "query": kaynak_metin[:900],
                            "operator": "or",
                        }
                    }
                }],
                "filter": filtreler,
            }
        },
    }

    return client.search(
        index=OPENSEARCH_INDEX, body=body
    )["hits"]["hits"]


def en_iyi_eslesme(client, kayit, esik):
    """Doner: (yeni_kayit_alanlari, oran, sebep)

    yeni_kayit_alanlari None ise eslesme bulunamadi.
    """

    kaynak = kayit.get("kaynak_metin") or ""

    if len(kaynak) < 40:
        return None, 0.0, "kaynak_metin cok kisa"

    try:
        hits = aday_bul(client, kaynak, kayit.get("beklenen_belge"))
    except Exception as exc:                     # noqa: BLE001
        return None, 0.0, f"sorgu hatasi: {exc!r}"

    if not hits:
        return None, 0.0, "aday yok"

    puanli = []

    for hit in hits:
        source = hit.get("_source") or {}
        puanli.append((ortusme(kaynak, source.get("text")), source))

    puanli.sort(key=lambda p: p[0], reverse=True)

    oran, source = puanli[0]

    if oran < esik:
        return None, oran, f"en iyi aday esigin altinda (%{100*oran:.0f})"

    # Ikinci aday cok yakinsa hangisinin dogru oldugu belirsiz
    ikinci = puanli[1][0] if len(puanli) > 1 else 0.0

    belirsiz = (oran - ikinci) < 0.05 and ikinci >= esik

    return (
        {
            "beklenen_chunk_id": source.get("chunk_id"),
            "beklenen_parent_id": source.get("parent_id"),
            "beklenen_sayfa": source.get("page"),
            "beklenen_bolum": source.get("section"),
        },
        oran,
        "belirsiz (ikinci aday cok yakin)" if belirsiz else None,
    )


# ============================================================
# ANA AKIS
# ============================================================

def main():

    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true",
                        help="dataset.jsonl'i gercekten guncelle")
    parser.add_argument("--min-overlap", type=float,
                        default=VARSAYILAN_ESIK,
                        help=f"kabul esigi (varsayilan {VARSAYILAN_ESIK})")
    parser.add_argument("--keep-unmatched", action="store_true",
                        help="eslesmeyen sorulari keep=0 YAPMA")
    args = parser.parse_args()

    jsonl_yol = os.path.join(OUT_DIR, "dataset.jsonl")

    if not os.path.exists(jsonl_yol):
        raise SystemExit(f"{jsonl_yol} yok.")

    kayitlar = []

    with open(jsonl_yol, encoding="utf-8") as f:
        for satir in f:
            satir = satir.strip()
            if satir:
                kayitlar.append(json.loads(satir))

    client = get_client()

    if not client.indices.exists(index=OPENSEARCH_INDEX):
        raise SystemExit(f"'{OPENSEARCH_INDEX}' index'i yok.")

    print()
    print("=" * 70)
    print(f"{len(kayitlar)} soru, esik %{100*args.min_overlap:.0f}")
    print(f"Mod: {'GUNCELLEME' if args.apply else 'KURU CALISMA (yazmaz)'}")
    print("=" * 70)
    print()

    baglandi = 0
    degismedi = 0
    basarisiz = []
    belirsizler = []

    for index, kayit in enumerate(kayitlar, start=1):

        eski_id = kayit.get("beklenen_chunk_id")

        yeni, oran, sebep = en_iyi_eslesme(
            client, kayit, args.min_overlap
        )

        if yeni is None:
            basarisiz.append((kayit["id"], oran, sebep))
            print(f"  [{index}/{len(kayitlar)}] {kayit['id']} "
                  f"BAGLANAMADI - {sebep}")
            continue

        if sebep:
            belirsizler.append((kayit["id"], oran, sebep))

        if yeni["beklenen_chunk_id"] == eski_id:
            degismedi += 1
        else:
            baglandi += 1

        kayit.update(yeni)
        kayit["relink_ortusme"] = round(oran, 3)

        if index % 10 == 0:
            print(f"  [{index}/{len(kayitlar)}] "
                  f"{baglandi} yeniden baglandi, "
                  f"{degismedi} zaten dogruydu, "
                  f"{len(basarisiz)} basarisiz")

    # --------------------------------------------------------
    # Eslesmeyenler
    # --------------------------------------------------------

    basarisiz_idler = {i for i, _, _ in basarisiz}

    if basarisiz and not args.keep_unmatched:
        for kayit in kayitlar:
            if kayit["id"] in basarisiz_idler:
                kayit["keep"] = 0

    # --------------------------------------------------------
    # Ozet
    # --------------------------------------------------------

    print()
    print("=" * 70)
    print("OZET")
    print("=" * 70)
    print(f"  Yeniden baglandi   {baglandi}")
    print(f"  Zaten dogruydu     {degismedi}")
    print(f"  Baglanamadi        {len(basarisiz)}"
          + ("" if args.keep_unmatched else "  -> keep=0 yapildi"))

    if belirsizler:
        print(f"  Belirsiz           {len(belirsizler)}"
              "  (ikinci aday cok yakin, gozden gecir)")
        for soru_id, oran, _ in belirsizler[:5]:
            print(f"      {soru_id}  %{100*oran:.0f}")

    if basarisiz:
        print()
        print("  Baglanamayanlar:")
        for soru_id, oran, sebep in basarisiz[:10]:
            print(f"      {soru_id}  %{100*oran:.0f}  {sebep}")
        if len(basarisiz) > 10:
            print(f"      ... ve {len(basarisiz) - 10} tane daha")

    if not args.apply:
        print()
        print("=" * 70)
        print("KURU CALISMA - hicbir dosya degismedi.")
        print("Uygulamak icin:  python tools/bench_relink.py --apply")
        print("=" * 70)
        return

    # --------------------------------------------------------
    # Yaz
    # --------------------------------------------------------

    yedek = f"{jsonl_yol}.bak.{int(time.time())}"
    shutil.copy2(jsonl_yol, yedek)

    with open(jsonl_yol, "w", encoding="utf-8") as f:
        for kayit in kayitlar:
            f.write(json.dumps(kayit, ensure_ascii=False) + "\n")

    # Review CSV'sindeki id sutunu da bayatlamasin.
    # keep degerleri soru id'sine gore eslestigi icin elle
    # gozden gecirme emegi korunuyor.
    csv_yol = os.path.join(OUT_DIR, "dataset_review.csv")

    if os.path.exists(csv_yol):

        with open(csv_yol, encoding="utf-8-sig", newline="") as f:
            satirlar = list(csv.DictReader(f))
            alanlar = satirlar[0].keys() if satirlar else []

        yeni_map = {k["id"]: k for k in kayitlar}

        for satir in satirlar:
            kaynak = yeni_map.get(satir.get("id"))
            if not kaynak:
                continue
            for alan in ("beklenen_chunk_id", "beklenen_sayfa",
                         "beklenen_bolum"):
                if alan in satir:
                    satir[alan] = kaynak.get(alan)
            # Baglanamayanlari review'da da isaretle
            if satir.get("id") in basarisiz_idler and "keep" in satir:
                satir["keep"] = 0

        shutil.copy2(csv_yol, f"{csv_yol}.bak.{int(time.time())}")

        with open(csv_yol, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(alanlar))
            writer.writeheader()
            writer.writerows(satirlar)

    print()
    print("=" * 70)
    print("GUNCELLENDI")
    print("=" * 70)
    print(f"  {jsonl_yol}")
    print(f"  yedek: {os.path.basename(yedek)}")
    print()
    print("Simdi tekrar calistir:")
    print("  python tools/bench_run.py --no-answer")
    print()
    print("Recall hala %0 ise sorun id'lerde degil - retrieval'da.")


if __name__ == "__main__":
    main()
