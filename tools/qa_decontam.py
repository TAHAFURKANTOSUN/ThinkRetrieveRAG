"""
Ornek hafizasi ile degerlendirme seti arasindaki SIZINTIYI denetler
ve temizler (ThinkRetrieve makalesi, Bolum 4 ve Ek A karsiligi).

Makalede ornek bankasi (NuminaMath) degerlendirme setlerinden iki
adimda arindiriliyor: (1) tam eslesme, (2) QA-QA embedding'le
kosinus > 0.90 olan her ornek cikariliyor. Sonra her test sorusunun
en yakin korpus komsusunun benzerligi raporlaniyor (Tablo 4).

    python tools/qa_decontam.py                     # sadece denetim tablosu
    python tools/qa_decontam.py --apply             # esigi asanlari sil
    python tools/qa_decontam.py --drop-source benchmark --apply
                                                    # + benchmark kaynakli
                                                    #   tum ornekleri sil
    python tools/qa_decontam.py --threshold 0.85

Degerlendirme tarafi: benchmark/dataset.jsonl (keep=1). QA modunda
test sorusu soru + altin_cevap ile kodlanir (makaledeki gibi);
altin cevap yoksa yalnizca soru.
"""

import argparse
import json
import os
import sys

import numpy as np

from dotenv import load_dotenv


load_dotenv()

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if BASE not in sys.path:
    sys.path.insert(0, BASE)


from app import qa_memory                  # noqa: E402


ESIK = float(os.getenv("QA_DECONTAM_THRESHOLD", "0.90"))


def degerlendirme_sorulari(yol=None):
    """keep=1 sorular (review CSV'sindeki kararlar dahil)."""

    yol = yol or os.path.join(BASE, "benchmark", "dataset.jsonl")

    if not os.path.exists(yol):
        return []

    kayitlar = [json.loads(s) for s in open(yol, encoding="utf-8") if s.strip()]

    csv_yol = os.path.join(os.path.dirname(yol), "dataset_review.csv")

    if os.path.exists(csv_yol):
        import csv
        with open(csv_yol, encoding="utf-8-sig", newline="") as f:
            keep = {
                r["id"]: str(r.get("keep", "1")).strip() not in ("0", "", "false", "False")
                for r in csv.DictReader(f)
            }
        kayitlar = [k for k in kayitlar if keep.get(k["id"], True)]
    else:
        kayitlar = [k for k in kayitlar if k.get("keep", 1)]

    return kayitlar


def degerlendirme_metni(kayit):
    return qa_memory.corpus_text(kayit["soru"], kayit.get("altin_cevap"))


class DekontaminasyonFiltresi:
    """Yeni bir ornegin degerlendirme setine fazla benzeyip
    benzemedigini soyler (tools/qa_seed.py kullanir)."""

    def __init__(self, kayitlar=None, esik=ESIK):

        self.esik = esik
        self.kayitlar = kayitlar if kayitlar is not None else degerlendirme_sorulari()
        self.idler = {qa_memory.qa_id_for(k["soru"]) for k in self.kayitlar}

        if self.kayitlar:
            self.matris = np.stack([
                np.asarray(qa_memory._embed(degerlendirme_metni(k)), dtype="float32")
                for k in self.kayitlar
            ])
        else:
            self.matris = None

    def kontrol(self, soru, cevap):
        """Doner: (temiz_mi, en_yuksek_benzerlik, en_yakin_soru_id)"""

        if qa_memory.qa_id_for(soru) in self.idler:
            return False, 1.0, "tam-eslesme"

        if self.matris is None:
            return True, None, None

        v = np.asarray(
            qa_memory._embed(qa_memory.corpus_text(soru, cevap)),
            dtype="float32",
        )

        skorlar = self.matris @ v
        i = int(np.argmax(skorlar))
        en = float(skorlar[i])

        return en <= self.esik, round(en, 4), self.kayitlar[i]["id"]


def en_yakin_komsular(kayit, k=10):
    """Degerlendirme sorusunun hafizadaki en yakin ornekleri
    (onay bekleyenler ve dislanan kaynaklar DAHIL)."""

    vektor = qa_memory._embed(degerlendirme_metni(kayit)).tolist()

    response = qa_memory._client().search(
        index=qa_memory.QA_INDEX,
        body={
            "size": k,
            "_source": ["qa_id", "question", "source"],
            "query": {"knn": {"embedding": {"vector": vektor, "k": k}}},
        },
    )

    return [
        {**hit["_source"],
         "similarity": round(qa_memory.score_to_cosine(hit["_score"]), 4)}
        for hit in response["hits"]["hits"]
    ]


def kaynaga_gore_idler(kaynak):

    response = qa_memory._client().search(
        index=qa_memory.QA_INDEX,
        body={"size": 10000, "_source": ["qa_id"],
              "query": {"term": {"source": kaynak}}},
    )

    return [h["_source"]["qa_id"] for h in response["hits"]["hits"]]


def main():

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--threshold", type=float, default=ESIK)
    parser.add_argument("--apply", action="store_true",
                        help="esigi asan ornekleri gercekten sil")
    parser.add_argument("--drop-source", default=None,
                        help="bu kaynaktaki TUM ornekleri de sil (orn. benchmark)")
    args = parser.parse_args()

    client = qa_memory._client()

    if not client.indices.exists(index=qa_memory.QA_INDEX):
        raise SystemExit("Ornek hafizasi bos (index yok).")

    kayitlar = degerlendirme_sorulari()

    if not kayitlar:
        raise SystemExit("benchmark/dataset.jsonl yok ya da bos.")

    print(f"Degerlendirme sorusu: {len(kayitlar)}  "
          f"(altin cevapli: {sum(1 for k in kayitlar if k.get('altin_cevap'))})")
    print(f"Mod: {qa_memory.QA_QUERY_MODE}   esik: {args.threshold}")
    print()

    en_yakinlar = []
    silinecek = {}

    for kayit in kayitlar:

        komsular = en_yakin_komsular(kayit)

        tam = qa_memory.qa_id_for(kayit["soru"])

        for komsu in komsular:
            if komsu["qa_id"] == tam or komsu["similarity"] > args.threshold:
                silinecek.setdefault(komsu["qa_id"], (komsu, kayit["id"]))

        # Denetim: silinmeyecek en yakin komsu (makale Tablo 4 "retained")
        kalan = [
            c for c in komsular
            if c["qa_id"] != tam and c["similarity"] <= args.threshold
        ]

        en_yakinlar.append(kalan[0]["similarity"] if kalan else None)

    if args.drop_source:
        for qa_id in kaynaga_gore_idler(args.drop_source):
            silinecek.setdefault(
                qa_id, ({"qa_id": qa_id, "question": "(kaynak)",
                         "source": args.drop_source, "similarity": None},
                        f"source={args.drop_source}")
            )

    # ----------------------------------------------------------
    # Denetim tablosu
    # ----------------------------------------------------------

    degerler = np.array([x for x in en_yakinlar if x is not None])

    print("DENETIM - her test sorusunun kalan en yakin ornegi (kosinus)")
    print("-" * 52)

    if len(degerler):
        print(f"  ortalama   {degerler.mean():.3f}")
        print(f"  p90        {np.percentile(degerler, 90):.3f}")
        print(f"  p99        {np.percentile(degerler, 99):.3f}")
        print(f"  max        {degerler.max():.3f}")
    else:
        print("  (kalan ornek yok)")

    print(f"  > esik     {len(silinecek)} ornek silinecek")
    print("-" * 52)

    for qa_id, (komsu, test_id) in sorted(
        silinecek.items(), key=lambda x: -(x[1][0]["similarity"] or 2)
    )[:40]:
        skor = komsu["similarity"]
        print(f"  {test_id:<18} {skor if skor is not None else '  -  ':>6}  "
              f"[{komsu.get('source')}] {str(komsu.get('question'))[:60]}")

    if not silinecek:
        print("\nTemiz: hicbir ornek esigi asmiyor.")
        return

    if not args.apply:
        print("\n(Denetim modu) Silmek icin --apply ekleyin.")
        return

    silinen = qa_memory.delete_examples(list(silinecek))

    print(f"\nSilinen: {silinen}")


if __name__ == "__main__":
    main()
