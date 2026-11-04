"""
ThinkRetrieve ornek bankasi: denetim ve ornek hafizasina yukleme.

Makalede (Singh vd., 2026) ornek bankasi, degerlendirme setlerinden
arindirilmis, ADIM ADIM COZUMLU sabit bir korpus. Bu sistemdeki
karsiligi bank/ornek_bankasi.md: her ornek bir soru ve
"Ilgili hukum -> Sartlar -> Uygulama -> Sonuc" bicimli bir cozum yolu.

    python tools/qa_bank.py                     # bicim + sozcuk duzeyi sizinti denetimi
    python tools/qa_bank.py --embed             # + Mursit kosinus denetimi (makale: > 0.90)
    python tools/qa_bank.py --load              # temiz ornekleri hafizaya yukle
    python tools/qa_bank.py --load --replace    # once eski banka kayitlarini sil
    python tools/qa_bank.py --load --pending    # admin onayina kadar beklesin
    python tools/qa_bank.py --report bank/DENETIM.md

Denetim (makale Bolum 4 ve Ek A, G, H karsiligi):

1. Bicim: bes alan, zorluk, soru >= 50 ve cozum >= 100 karakter
   (makaledeki filtre), atif (sayfa / "KAYNAK n" / belge adi) yok,
   banka icinde ayni soru iki kez yok.
2. Tam eslesme: degerlendirme sorusuyla ayni kimlik (qa_id_for).
3. Sozcuk duzeyi yakinlik: soru-soru kok kumesi Jaccard benzerligi.
4. Metin kopyasi: degerlendirme sorusunun kaynak_metin'i ya da
   altin_cevap'i ile ardisik 8 ortak sozcuk (cevap sizintisi).
5. --embed / --load: QA-QA embedding ile kosinus > esik
   (tools/qa_decontam.py ile ayni metin ve esik).

Isaretlenen ornekler yuklenmez. Bicim hatasi varsa hicbir sey
yuklenmez (cikis kodu 1).
"""

import argparse
import importlib.util
import os
import re
import sys

import numpy as np

from dotenv import load_dotenv


load_dotenv()

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if BASE not in sys.path:
    sys.path.insert(0, BASE)


from app import qa_memory                  # noqa: E402


BANKA_YOLU = os.path.join(BASE, "bank", "ornek_bankasi.md")

# (anahtar, md etiketi) - cozum metni bu sirayla kurulur
ALANLAR = (
    ("soru", "Soru"),
    ("hukum", "İlgili hüküm"),
    ("sartlar", "Şartlar"),
    ("uygulama", "Uygulama"),
    ("sonuc", "Sonuç"),
)

ZORLUKLAR = ("kolay", "orta", "zor")

# Makale: cozum >= 100, soru >= 50 karakter
MIN_SORU = 50
MIN_COZUM = 100

# Soru-soru kok Jaccard; ustu "ayni soru" sayilir
SOZCUK_ESIK = float(os.getenv("QA_BANK_LEXICAL_THRESHOLD", "0.50"))

# Bu kadar ardisik ortak sozcuk = metinden kopya
NGRAM = int(os.getenv("QA_BANK_NGRAM", "8"))

# Sonuc ile altin cevap kok Jaccard; ustu "ayni cevap" sayilir
ALTIN_ESIK = 0.60

# Banka icinde birbirine bu kadar benzeyen sorular uyarilir
IC_TEKRAR_ESIK = 0.70

ESIK = float(os.getenv("QA_DECONTAM_THRESHOLD", "0.90"))


def _qa_decontam():
    yol = os.path.join(BASE, "tools", "qa_decontam.py")
    spec = importlib.util.spec_from_file_location("tools_qa_decontam", yol)
    modul = importlib.util.module_from_spec(spec)
    sys.modules["tools_qa_decontam"] = modul
    spec.loader.exec_module(modul)
    return modul


# ============================================================
# OKUMA VE BICIM
# ============================================================

_BASLIK = re.compile(r"^##\s+(\S+)\s+·\s+(\S+)\s+·\s+(\S+)\s*$")
_ALAN = re.compile(r"^\*\*(.+?):\*\*\s*(.*)$")


def bankayi_oku(yol=BANKA_YOLU):
    """Doner: (ornekler, hatalar). Ilk '## ' basligindan onceki
    metin (aciklama) yok sayilir."""

    etiketten = {etiket: anahtar for anahtar, etiket in ALANLAR}

    ornekler = []
    hatalar = []
    mevcut = None
    alan = None

    with open(yol, encoding="utf-8") as f:
        for no, satir in enumerate(f, start=1):

            satir = satir.rstrip("\n").rstrip("\r")

            if satir.startswith("## "):
                m = _BASLIK.match(satir)
                if not m:
                    hatalar.append((f"satir {no}", "baslik bicimi: "
                                    "'## <kimlik> · <konu> · <zorluk>'"))
                    mevcut, alan = None, None
                    continue
                mevcut = {"id": m[1], "konu": m[2], "zorluk": m[3],
                          "satir": no}
                ornekler.append(mevcut)
                alan = None
                continue

            if mevcut is None:
                continue

            m = _ALAN.match(satir)

            if m and m[1] in etiketten:
                alan = etiketten[m[1]]
                if alan in mevcut:
                    hatalar.append((mevcut["id"], f"'{m[1]}' iki kez"))
                mevcut[alan] = m[2].strip()
                continue

            if satir.strip() and alan:
                mevcut[alan] += " " + satir.strip()

    return ornekler, hatalar


def cozum_metni(ornek):
    """Hafizaya 'answer' olarak giden cozum yolu."""

    return "\n".join(
        f"{etiket}: {ornek.get(anahtar, '')}"
        for anahtar, etiket in ALANLAR[1:]
    )


def dogrula(ornekler):
    """Doner: (hatalar, uyarilar) - [(kimlik, mesaj)]"""

    hatalar = []
    uyarilar = []

    kimlikler = {}
    sorular = {}

    for o in ornekler:

        kimlik = o["id"]

        if kimlik in kimlikler:
            hatalar.append((kimlik, f"kimlik tekrar (satir {kimlikler[kimlik]})"))
        kimlikler.setdefault(kimlik, o["satir"])

        eksik = [etiket for anahtar, etiket in ALANLAR if not o.get(anahtar)]
        if eksik:
            hatalar.append((kimlik, "eksik alan: " + ", ".join(eksik)))
            continue

        if o["zorluk"] not in ZORLUKLAR:
            hatalar.append((kimlik, f"zorluk '{o['zorluk']}' "
                            f"({'/'.join(ZORLUKLAR)} olmali)"))

        if len(o["soru"]) < MIN_SORU:
            hatalar.append((kimlik, f"soru {len(o['soru'])} < {MIN_SORU} karakter"))

        cozum = cozum_metni(o)

        if len(cozum) < MIN_COZUM:
            hatalar.append((kimlik, f"cozum {len(cozum)} < {MIN_COZUM} karakter"))

        if qa_memory.strip_citations(cozum) != cozum.strip():
            hatalar.append((kimlik, "cozumde atif var (sayfa / KAYNAK n / belge)"))

        if len(o["soru"]) > qa_memory.QA_EXAMPLE_Q_CHARS:
            uyarilar.append((kimlik, f"soru {len(o['soru'])} karakter; istemde "
                             f"{qa_memory.QA_EXAMPLE_Q_CHARS}'e kirpilir"))

        if len(cozum) > qa_memory.QA_EXAMPLE_A_CHARS:
            uyarilar.append((kimlik, f"cozum {len(cozum)} karakter; istemde "
                             f"{qa_memory.QA_EXAMPLE_A_CHARS}'e sigmak icin ara "
                             "adimlar kisaltilir (Sonuc korunur)"))

        qa_id = qa_memory.qa_id_for(o["soru"])

        if qa_id in sorular:
            hatalar.append((kimlik, f"ayni soru {sorular[qa_id]} ile"))
        sorular.setdefault(qa_id, kimlik)

    return hatalar, uyarilar


# ============================================================
# SOZCUK DUZEYI SIZINTI DENETIMI
# ============================================================
# Embedding modeli olmadan da calisir (CI, model indirilemeyen
# ortamlar). Kosinusun yerini tutmaz; kaba ama acik bir alt sinir.

_DURAK = set("""
ve veya ile ya da de da ki mi mu mı mü bir bu su o icin gibi kadar
olan olarak olur olup olmasi olmak hangi nedir nelerdir midir mudur
nasil ne neden kim kime kimden hangisi ise ancak fakat ama daha en
cok her hic sonra once gore uzere tarafindan icinde arasinda
""".split())


def sozcukler(metin):
    return qa_memory.normalize_question(metin).split()


def kokler(metin):
    """Durak sozcukleri atilmis, 5 harfe kirpilmis kokler (Turkce
    ekleri kaba bicimde ayiklar: 'mahkemesinde' -> 'mahke')."""

    return {
        w[:5] for w in sozcukler(metin)
        if len(w) > 2 and w not in _DURAK and not w.isdigit()
    }


def jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def ngramlar(metin, n=NGRAM):
    t = sozcukler(metin)
    return {tuple(t[i:i + n]) for i in range(len(t) - n + 1)}


def sozcuk_denetimi(ornekler, kayitlar):
    """Her banka ornegi icin en yakin degerlendirme sorusu.

    Doner: [{id, en_yakin, benzerlik, tam, kopya, isaretli, sebep}]
    """

    testler = []

    for k in kayitlar:
        metinler = " ".join(
            x for x in (k.get("kaynak_metin"), k.get("altin_cevap")) if x
        )
        testler.append({
            "id": k["id"],
            "qa_id": qa_memory.qa_id_for(k["soru"]),
            "kok": kokler(k["soru"]),
            "ngram": ngramlar(k["soru"] + " " + metinler),
            "altin": kokler(k.get("altin_cevap") or ""),
        })

    sonuc = []

    for o in ornekler:

        kok = kokler(o["soru"])
        qa_id = qa_memory.qa_id_for(o["soru"])
        banka_ngram = ngramlar(o["soru"] + " " + cozum_metni(o))
        sonuc_kok = kokler(o.get("sonuc") or "")

        en = {"id": None, "benzerlik": 0.0}
        tam = kopya = altin = None

        for t in testler:

            if t["qa_id"] == qa_id:
                tam = t["id"]

            b = jaccard(kok, t["kok"])
            if b > en["benzerlik"]:
                en = {"id": t["id"], "benzerlik": b}

            if kopya is None and banka_ngram & t["ngram"]:
                kopya = t["id"]

            # makale Ek G/H: soru farkli olsa da ayni altin cevabi
            # tasiyan ornek dislanir
            if (altin is None and t["altin"]
                    and jaccard(sonuc_kok, t["altin"]) >= ALTIN_ESIK):
                altin = t["id"]

        sebepler = []
        if tam:
            sebepler.append(f"tam eslesme {tam}")
        if en["benzerlik"] >= SOZCUK_ESIK:
            sebepler.append(f"soru benzerligi {en['benzerlik']:.2f} ({en['id']})")
        if kopya:
            sebepler.append(f"{NGRAM} ardisik ortak sozcuk ({kopya})")
        if altin:
            sebepler.append(f"altin cevap ortusmesi ({altin})")

        sonuc.append({
            "id": o["id"],
            "en_yakin": en["id"],
            "benzerlik": round(en["benzerlik"], 4),
            "isaretli": bool(sebepler),
            "sebep": "; ".join(sebepler),
        })

    return sonuc


def ic_tekrarlar(ornekler, esik=IC_TEKRAR_ESIK):
    """Banka icinde birbirine cok benzeyen soru ciftleri."""

    kok = [(o["id"], kokler(o["soru"])) for o in ornekler]
    ciftler = []

    for i in range(len(kok)):
        for j in range(i + 1, len(kok)):
            b = jaccard(kok[i][1], kok[j][1])
            if b >= esik:
                ciftler.append((kok[i][0], kok[j][0], round(b, 3)))

    return ciftler


# ============================================================
# EMBEDDING DENETIMI (makale: kosinus > 0.90)
# ============================================================

def embedding_denetimi(ornekler, kayitlar, esik=ESIK):
    """tools/qa_decontam.py ile ayni QA-QA metni ve esik.

    Doner: [{id, en_yakin, kosinus, isaretli, sebep}]
    """

    filtre = _qa_decontam().DekontaminasyonFiltresi(kayitlar, esik)

    sonuc = []

    for o in ornekler:
        temiz, skor, en_yakin = filtre.kontrol(o["soru"], cozum_metni(o))
        sonuc.append({
            "id": o["id"],
            "en_yakin": en_yakin,
            "kosinus": skor,
            "isaretli": not temiz,
            "sebep": "" if temiz else f"kosinus {skor} > {esik} ({en_yakin})",
        })

    return sonuc


# ============================================================
# RAPOR
# ============================================================

def dagilim_tablosu(degerler):
    """Makale Tablo 4: en yakin komsu benzerliginin dagilimi."""

    d = np.array([x for x in degerler if x is not None], dtype="float64")

    if not len(d):
        return None

    return {
        "ortalama": round(float(d.mean()), 3),
        "p90": round(float(np.percentile(d, 90)), 3),
        "p99": round(float(np.percentile(d, 99)), 3),
        "max": round(float(d.max()), 3),
    }


def rapor_metni(ornekler, uyarilar, sozcuk, ic, embed=None):

    satirlar = ["# Örnek Bankası Denetimi", ""]

    zorluk = {z: sum(1 for o in ornekler if o["zorluk"] == z) for z in ZORLUKLAR}
    konular = {}
    for o in ornekler:
        konular[o["konu"]] = konular.get(o["konu"], 0) + 1

    satirlar += [
        f"Örnek: **{len(ornekler)}**  ·  "
        + "  ·  ".join(f"{z}: {n}" for z, n in zorluk.items()),
        "",
        "Konular: " + ", ".join(f"{k} ({n})" for k, n in sorted(konular.items())),
        "",
        "## Değerlendirme setine yakınlık",
        "",
        "Her banka örneğinin en yakın değerlendirme sorusuna benzerliği "
        "(makale Tablo 4 karşılığı).",
        "",
        "| Ölçü | ortalama | p90 | p99 | max | işaretli |",
        "|---|---|---|---|---|---|",
    ]

    t = dagilim_tablosu([s["benzerlik"] for s in sozcuk])
    if t:
        satirlar.append(
            f"| Soru kök Jaccard (eşik {SOZCUK_ESIK}) | {t['ortalama']} | "
            f"{t['p90']} | {t['p99']} | {t['max']} | "
            f"{sum(s['isaretli'] for s in sozcuk)} |"
        )

    if embed is not None:
        t = dagilim_tablosu([s["kosinus"] for s in embed])
        if t:
            satirlar.append(
                f"| QA-QA kosinüs (eşik {ESIK}) | {t['ortalama']} | "
                f"{t['p90']} | {t['p99']} | {t['max']} | "
                f"{sum(s['isaretli'] for s in embed)} |"
            )
    else:
        satirlar.append(
            "| QA-QA kosinüs | — | — | — | — | `--embed` ile ölçülür |"
        )

    satirlar += ["", "### En yakın 10 çift (sözcük düzeyi)", "",
                 "| Banka | Değerlendirme | Jaccard |", "|---|---|---|"]

    for s in sorted(sozcuk, key=lambda x: -x["benzerlik"])[:10]:
        satirlar.append(f"| {s['id']} | {s['en_yakin']} | {s['benzerlik']:.3f} |")

    isaretli = [s for s in sozcuk + (embed or []) if s["isaretli"]]

    satirlar += ["", "## İşaretlenen örnekler", ""]

    if isaretli:
        satirlar += [f"- {s['id']}: {s['sebep']}" for s in isaretli]
    else:
        satirlar.append(
            "Yok. Tam eşleşme, eşiği aşan soru benzerliği, "
            f"{NGRAM} sözcüklük metin kopyası ya da altın cevap örtüşmesi bulunmadı."
        )

    satirlar += ["", "## Banka içi benzer sorular", ""]
    satirlar += ([f"- {a} ~ {b} ({x})" for a, b, x in ic] or ["Yok."])

    satirlar += ["", "## Uyarılar", ""]
    satirlar += ([f"- {k}: {m}" for k, m in uyarilar] or ["Yok."])

    return "\n".join(satirlar) + "\n"


# ============================================================
# YUKLEME
# ============================================================

def yukle(ornekler, replace=False, pending=False, force=False, dry_run=False):
    """Ornekleri hafizaya source=bank olarak yazar.

    Baska kaynaktan (manual, verified, ...) ayni soru varsa
    ustune yazilmaz (--force haric). Doner: sayac sozlugu.
    """

    sayac = {"eklenen": 0, "atlanan_baska_kaynak": 0, "hata": 0, "silinen": 0}

    if dry_run:
        sayac["eklenen"] = len(ornekler)
        return sayac

    qa_memory.ensure_index()

    if replace:
        eski = _qa_decontam().kaynaga_gore_idler(qa_memory.SOURCE_BANK)
        sayac["silinen"] = qa_memory.delete_examples(eski) if eski else 0

    status = qa_memory.STATUS_PENDING if pending else qa_memory.STATUS_APPROVED

    for o in ornekler:

        onceki = qa_memory._get_source(
            qa_memory.qa_id_for(o["soru"]), ["source"]
        )

        if (onceki and onceki.get("source") != qa_memory.SOURCE_BANK
                and not force):
            sayac["atlanan_baska_kaynak"] += 1
            print(f"  - {o['id']}: ayni soru '{onceki.get('source')}' "
                  "kaynagiyla hafizada, atlandi (--force)")
            continue

        ok, detay = qa_memory.add_example(
            o["soru"],
            cozum_metni(o),
            source=qa_memory.SOURCE_BANK,
            documents=[],
            status=status,
        )

        if ok:
            sayac["eklenen"] += 1
        else:
            sayac["hata"] += 1
            print(f"  - {o['id']}: {detay}")

    qa_memory._client().indices.refresh(index=qa_memory.QA_INDEX)

    return sayac


# ============================================================
# CLI
# ============================================================

def main(argv=None):

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--bank", default=BANKA_YOLU)
    parser.add_argument("--dataset", default=None,
                        help="degerlendirme seti (varsayilan benchmark/dataset.jsonl)")
    parser.add_argument("--embed", action="store_true",
                        help="Mursit ile kosinus denetimi")
    parser.add_argument("--threshold", type=float, default=ESIK)
    parser.add_argument("--load", action="store_true",
                        help="temiz ornekleri hafizaya yukle (--embed icerir)")
    parser.add_argument("--replace", action="store_true",
                        help="yuklemeden once source=bank kayitlarini sil")
    parser.add_argument("--pending", action="store_true",
                        help="admin onayina kadar beklesin (status=pending)")
    parser.add_argument("--force", action="store_true",
                        help="baska kaynaktaki ayni sorunun ustune yaz")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--report", default=None,
                        help="denetim raporunu bu dosyaya yaz (markdown)")
    args = parser.parse_args(argv)

    ornekler, hatalar = bankayi_oku(args.bank)
    bicim_hatalari, uyarilar = dogrula(ornekler)
    hatalar += bicim_hatalari

    print(f"Banka: {os.path.relpath(args.bank, BASE)}  ({len(ornekler)} ornek)")

    if hatalar:
        print("\nBICIM HATALARI")
        for kimlik, mesaj in hatalar:
            print(f"  {kimlik}: {mesaj}")
        return 1

    kayitlar = _qa_decontam().degerlendirme_sorulari(args.dataset)

    print(f"Degerlendirme sorusu: {len(kayitlar)}")

    sozcuk = sozcuk_denetimi(ornekler, kayitlar)
    ic = ic_tekrarlar(ornekler)

    embed = None
    if args.embed or args.load:
        embed = embedding_denetimi(ornekler, kayitlar, args.threshold)

    metin = rapor_metni(ornekler, uyarilar, sozcuk, ic, embed)

    print()
    print(metin)

    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            f.write(metin)
        print(f"Rapor: {args.report}")

    isaretli = {s["id"] for s in sozcuk + (embed or []) if s["isaretli"]}

    if not args.load:
        return 0

    temiz = [o for o in ornekler if o["id"] not in isaretli]

    print(f"\nYukleniyor: {len(temiz)} ornek "
          f"({len(isaretli)} isaretli disarida)"
          + ("  [dry-run]" if args.dry_run else ""))

    sayac = yukle(temiz, replace=args.replace, pending=args.pending,
                  force=args.force, dry_run=args.dry_run)

    print("  " + "  ".join(f"{k}={v}" for k, v in sayac.items()))

    if not args.dry_run:
        kaynaklar = qa_memory.stats().get("by_source", {})
        print(f"  hafiza: {kaynaklar}")
        if kaynaklar.get(qa_memory.SOURCE_BENCHMARK):
            print("  UYARI: hafizada degerlendirme setinden gelen "
                  "source=benchmark ornekleri var (dogrudan sizinti). "
                  "Silmek icin:\n"
                  "    python tools/qa_decontam.py --drop-source benchmark --apply")

    return 0


if __name__ == "__main__":
    sys.exit(main())
