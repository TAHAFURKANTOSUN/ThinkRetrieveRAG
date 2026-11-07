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

Degerlendirme tarafi: benchmark/dataset.jsonl + dataset_review.csv
(tools/bench_data.py; keep=1, CSV duzeltmeleri dahil).

Benzerlik iki olcunun BUYUGU (iki taraf hep ayni bicimde kodlanir):
    1. soru <-> soru                      (her zaman)
    2. soru+cevap <-> soru+altin_cevap    (QA modunda, altin cevap varsa)

Eskiden test sorusu altin cevap yoksa yalnizca soru olarak, hafiza
ornegi ise soru+cevap olarak kodlaniyordu. Farkli metin turleri
karsilastirildigi icin kosinus sistematik dusuk cikiyor, yakin ifade
sizintilari 0.90 esiginin altinda kaliyordu (mevcut setin 58 sorusunun
hicbirinde altin cevap yoktu).
"""

import argparse
import os
import sys

import numpy as np

from dotenv import load_dotenv


load_dotenv()

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if BASE not in sys.path:
    sys.path.insert(0, BASE)

TOOLS = os.path.dirname(os.path.abspath(__file__))

if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)


from app import qa_memory                  # noqa: E402

import bench_data                          # noqa: E402


ESIK = float(os.getenv("QA_DECONTAM_THRESHOLD", "0.90"))


def degerlendirme_sorulari(yol=None):
    """keep=1 sorular (review CSV'sindeki kararlar ve duzeltmeler dahil)."""

    dizin = os.path.dirname(yol) if yol else None

    kayitlar, _ = bench_data.veri_seti_oku(dizin)

    return kayitlar


def degerlendirme_metni(kayit):
    return qa_memory.corpus_text(kayit["soru"], kayit.get("altin_cevap"))


def _vektorler(metinler):
    """Satir satir normalize edilmis (n x d) matris; bos girdide None."""

    metinler = list(metinler)

    if not metinler:
        return None

    v = np.asarray(qa_memory._embed(metinler), dtype="float32")

    if v.ndim == 1:
        v = v[None, :]

    norm = np.linalg.norm(v, axis=1, keepdims=True)
    norm[norm == 0] = 1.0

    return v / norm


class DekontaminasyonFiltresi:
    """Hafiza ornekleri ile degerlendirme sorulari arasindaki
    benzerligi olcer (tools/qa_seed.py, tools/bench_run.py kullanir)."""

    def __init__(self, kayitlar=None, esik=ESIK):

        self.esik = esik
        self.kayitlar = (
            kayitlar if kayitlar is not None else degerlendirme_sorulari()
        )

        self.idler = {
            qa_memory.qa_id_for(k["soru"]): i
            for i, k in enumerate(self.kayitlar)
        }

        # qa_seed bu pasajlardan ornek URETMEZ: retrieval altin pasaji
        # kacirdiginda cevap ornekten "odunc" alinabiliyordu.
        self.altin_parentlar = {
            k["beklenen_parent_id"] for k in self.kayitlar
            if k.get("beklenen_parent_id")
        }
        self.altin_chunklar = {
            k["beklenen_chunk_id"] for k in self.kayitlar
            if k.get("beklenen_chunk_id")
        }

        self.Q = _vektorler(k["soru"] for k in self.kayitlar)

        self.qa_modu = qa_memory.QA_QUERY_MODE == "qa"

        self.altinli = np.array([
            i for i, k in enumerate(self.kayitlar)
            if self.qa_modu and k.get("altin_cevap")
        ], dtype=int)

        self.QA = _vektorler(
            degerlendirme_metni(self.kayitlar[i]) for i in self.altinli
        )

    @property
    def matris(self):
        """Geriye uyum: eski kod bunun None olup olmadigina bakiyordu."""
        return self.Q

    def skorlar(self, sorular, cevaplar):
        """Doner: (aday x test) benzerlik matrisi. Tam eslesme = 1.0."""

        sorular = list(sorular)
        cevaplar = list(cevaplar)

        if self.Q is None or not sorular:
            return np.zeros((len(sorular), len(self.kayitlar)), dtype="float32")

        S = _vektorler(sorular) @ self.Q.T

        if self.QA is not None:
            aday_qa = _vektorler(
                qa_memory.corpus_text(q, a) for q, a in zip(sorular, cevaplar)
            )
            S[:, self.altinli] = np.maximum(
                S[:, self.altinli], aday_qa @ self.QA.T
            )

        for i, soru in enumerate(sorular):
            j = self.idler.get(qa_memory.qa_id_for(soru))
            if j is not None:
                S[i, j] = 1.0

        return S

    def kontrol(self, soru, cevap):
        """Doner: (temiz_mi, en_yuksek_benzerlik, en_yakin_soru_id)"""

        if qa_memory.qa_id_for(soru) in self.idler:
            return False, 1.0, "tam-eslesme"

        if self.Q is None:
            return True, None, None

        satir = self.skorlar([soru], [cevap])[0]
        i = int(np.argmax(satir))
        en = float(satir[i])

        return en <= self.esik, round(en, 4), self.kayitlar[i]["id"]


def hafiza_kayitlari(sadece_aranabilir=False, sayfa=500):
    """Hafizadaki kayitlar (qa_id, question, answer, source, status).

    sadece_aranabilir=True: canli aramanin gorebildikleri (onay
    bekleyenler ve QA_EXCLUDE_SOURCES haric). search_after ile
    sayfalanir; eskiden soru basina en fazla 10 kNN komsusuna ve
    size=10000'e bakiliyordu.
    """

    client = qa_memory._client()

    if not client.indices.exists(index=qa_memory.QA_INDEX):
        return []

    sorgu = (
        {"bool": {"must_not": qa_memory._search_filters()}}
        if sadece_aranabilir else {"match_all": {}}
    )

    kayitlar = []
    sonraki = None

    while True:

        body = {
            "size": sayfa,
            "_source": ["qa_id", "question", "answer", "source", "status"],
            "query": sorgu,
            "sort": [{"qa_id": "asc"}],
        }

        if sonraki:
            body["search_after"] = sonraki

        hits = client.search(index=qa_memory.QA_INDEX, body=body)["hits"]["hits"]

        if not hits:
            break

        kayitlar.extend(h["_source"] for h in hits)

        sonraki = hits[-1].get("sort") or [hits[-1]["_source"]["qa_id"]]

        if len(hits) < sayfa:
            break

    return kayitlar


def sizinti_tara(kayitlar, hafiza, esik=ESIK):
    """Doner: (S, filtre). S: (hafiza x test) benzerlik matrisi."""

    filtre = DekontaminasyonFiltresi(kayitlar, esik=esik)

    S = filtre.skorlar(
        [h.get("question") or "" for h in hafiza],
        [h.get("answer") or "" for h in hafiza],
    )

    return S, filtre


def sizinti_on_kontrol(kayitlar, esik=ESIK):
    """bench_run icin: canli aramanin gorebildigi ornekler arasinda
    bir test sorusuna esigi asan ya da birebir ayni olan var mi.

    Doner: [(test_id, qa_id, benzerlik, kaynak), ...] (buyukten kucuge)
    """

    hafiza = hafiza_kayitlari(sadece_aranabilir=True)

    if not hafiza or not kayitlar:
        return []

    S, filtre = sizinti_tara(kayitlar, hafiza, esik)

    bulunan = [
        (filtre.kayitlar[j]["id"], hafiza[i].get("qa_id"),
         round(float(S[i, j]), 4), hafiza[i].get("source"))
        for i, j in zip(*np.nonzero(S > esik))
    ]

    return sorted(bulunan, key=lambda x: -x[2])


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

    # Denetim TUM kayitlara bakar (onay bekleyenler ve dislanan
    # kaynaklar dahil): sonradan onaylanan ya da dislamasi kaldirilan
    # ornek de sizar.
    hafiza = hafiza_kayitlari()

    print(f"Degerlendirme sorusu: {len(kayitlar)}  "
          f"(altin cevapli: {sum(1 for k in kayitlar if k.get('altin_cevap'))})")
    print(f"Hafiza ornegi: {len(hafiza)}")
    print(f"Mod: {qa_memory.QA_QUERY_MODE}   esik: {args.threshold}")
    print()

    silinecek = {}
    en_yakinlar = np.array([])

    if hafiza:

        S, _ = sizinti_tara(kayitlar, hafiza, args.threshold)

        for i, h in enumerate(hafiza):
            j = int(np.argmax(S[i]))
            if S[i, j] > args.threshold:
                silinecek[h["qa_id"]] = (
                    h, kayitlar[j]["id"], round(float(S[i, j]), 4)
                )

        if args.drop_source:
            for h in hafiza:
                if h.get("source") == args.drop_source:
                    silinecek.setdefault(
                        h["qa_id"], (h, f"source={args.drop_source}", None)
                    )

        # Denetim: silinmeyecek en yakin ornek (makale Tablo 4 "retained")
        kalan = np.array(
            [h["qa_id"] not in silinecek for h in hafiza], dtype=bool
        )

        if kalan.any():
            en_yakinlar = S[kalan].max(axis=0)

    # ----------------------------------------------------------
    # Denetim tablosu
    # ----------------------------------------------------------

    print("DENETIM - her test sorusunun kalan en yakin ornegi (kosinus)")
    print("-" * 52)

    if len(en_yakinlar):
        print(f"  ortalama   {en_yakinlar.mean():.3f}")
        print(f"  p90        {np.percentile(en_yakinlar, 90):.3f}")
        print(f"  p99        {np.percentile(en_yakinlar, 99):.3f}")
        print(f"  max        {en_yakinlar.max():.3f}")
    else:
        print("  (kalan ornek yok)")

    print(f"  > esik     {len(silinecek)} ornek silinecek")
    print("-" * 52)

    for qa_id, (h, test_id, skor) in sorted(
        silinecek.items(),
        key=lambda x: -(x[1][2] if x[1][2] is not None else 2),
    )[:40]:
        print(f"  {test_id:<18} {skor if skor is not None else '  -  ':>6}  "
              f"[{h.get('source')}] {str(h.get('question'))[:60]}")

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
