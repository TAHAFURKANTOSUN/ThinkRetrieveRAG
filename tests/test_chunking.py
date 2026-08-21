"""
Chunking regresyon testleri (bagimlilik gerektirmez).

Calistir:
    python -m tests.test_chunking

Kapsanan hatalar (KOD_DENETIMI_2026-08.md):

    C4  kisa paragraflar sessizce siliniyordu
    C5  sayfadaki tum icerik sayfanin SON basligini aliyordu
    C6  baslik satirlari chunk metninden tamamen siliniyordu
    I5  is_heading cumle parcalarini baslik saniyordu

Bunlarin hicbiri sistemi coktermiyordu; sessizce veri ve
metadata kaybediyorlardi. Bu yuzden test sart: bir regresyon
yine sessiz olur.
"""

import os
import sys


BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if BASE not in sys.path:
    sys.path.insert(0, BASE)


from app.chunking.aware import (          # noqa: E402
    aware_chunk_document,
    create_child_chunks,
    is_heading,
    split_sections,
    CHILD_MIN_CHARS,
)


passed = 0
failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
        print(f"  [OK]   {name}")
    else:
        failed += 1
        print(f"  [FAIL] {name}  {detail}")


def title(text):
    print()
    print("=" * 70)
    print(text)
    print("=" * 70)


def metinler(sonuc):
    return " ".join(
        c["text"] for c in sonuc["children"]
    ) + " " + " ".join(
        p["text"] for p in sonuc["parents"]
    )


# ============================================================
# C4 - VERI KAYBI
# ============================================================

title("C4. Kisa paragraf sessizce silinmiyor")

kisa = "Madde 5 - Bu cok kritik ama kisa bir hukumdur."
uzun = "A" * 880

assert len(kisa) < CHILD_MIN_CHARS, "test varsayimi bozuldu"

children = create_child_chunks(
    kisa + "\n\n" + uzun,
    {"parent_id": "p1", "section": "TEST"},
)

hepsi = " ".join(c["text"] for c in children)

check("kisa paragraf index'e girdi", kisa in hepsi,
      [c["text"][:60] for c in children])
check("uzun paragraf da duruyor", uzun in hepsi)


# 20 ardisik kisa paragraf: hicbiri kaybolmamali
metin = "\n\n".join(f"Kisa paragraf {i}." for i in range(20))

children = create_child_chunks(
    metin, {"parent_id": "p1", "section": "T"}
)

hepsi = " ".join(c["text"] for c in children)

kayip = [
    i for i in range(20)
    if f"Kisa paragraf {i}." not in hepsi
]

check("20 ardisik kisa paragrafin hicbiri kaybolmadi",
      not kayip, f"kayip={kayip}")


# Kisa + uzun + kisa + uzun deseni
karisik = "\n\n".join([
    "Kisa bir hukum.",
    "B" * 850,
    "Baska kisa hukum.",
    "C" * 850,
])

children = create_child_chunks(
    karisik, {"parent_id": "p1", "section": "T"}
)

hepsi = " ".join(c["text"] for c in children)

check("karisik desende de kayip yok",
      all(p in hepsi for p in
          ["Kisa bir hukum.", "Baska kisa hukum.", "B" * 850, "C" * 850]))

check("bos metin cokmez",
      create_child_chunks("", {"parent_id": "p", "section": "S"}) == [])


# ============================================================
# C5 - BOLUM METADATA'SI
# ============================================================

title("C5. Her segment kendi basligini aliyor")

sayfa = (
    "BIRINCI BOLUM\n"
    "Sozlesmenin kurulmasi hakkinda metin. " + "x" * 300 + "\n\n"
    "IKINCI BOLUM\n"
    "Sozlesmenin feshi hakkinda metin. " + "y" * 300 + "\n\n"
    "UCUNCU BOLUM\n"
    "Tazminat hakkinda metin. " + "z" * 300
)

sonuc = aware_chunk_document(
    [{"page": 7, "text": sayfa}], "d1", "test.pdf"
)

bolumler = {p["section"] for p in sonuc["parents"]}

check("uc ayri bolum olustu", len(bolumler) == 3, bolumler)

check("'kurulmasi' -> BIRINCI BOLUM",
      any(p["section"] == "BIRINCI BOLUM" and "kurulmasi" in p["text"]
          for p in sonuc["parents"]))

check("'feshi' -> IKINCI BOLUM",
      any(p["section"] == "IKINCI BOLUM" and "feshi" in p["text"]
          for p in sonuc["parents"]))

check("'Tazminat' -> UCUNCU BOLUM",
      any(p["section"] == "UCUNCU BOLUM" and "Tazminat" in p["text"]
          for p in sonuc["parents"]))

# Eski hatanin ta kendisi
check("ILK paragraf SON basligi ALMIYOR (eski C5 hatasi)",
      not any(p["section"] == "UCUNCU BOLUM" and "kurulmasi" in p["text"]
              for p in sonuc["parents"]))


# Bolum sayfalar arasinda devam ediyor mu
sonuc = aware_chunk_document([
    {"page": 1, "text": "FESIH HUKUMLERI\nIlk paragraf. " + "a" * 300},
    {"page": 2, "text": "Devam eden paragraf. " + "b" * 300},
], "d", "t.pdf")

check("sayfa 2 onceki sayfanin bolumunu devraldi",
      all(p["section"] == "FESIH HUKUMLERI" for p in sonuc["parents"]),
      [(p["page"], p["section"]) for p in sonuc["parents"]])


# split_sections dogrudan
segmentler = split_sections(
    ["BASLIK A", "govde 1", "BASLIK B", "govde 2"],
    "Document",
)

check("split_sections iki segment uretti", len(segmentler) == 2,
      segmentler)

check("segment adlari dogru",
      [ad for ad, _ in segmentler] == ["BASLIK A", "BASLIK B"],
      [ad for ad, _ in segmentler])

check("baslik oncesi metin baslangic bolumunu alir",
      split_sections(["girisi", "BASLIK"], "ONCEKI")[0][0] == "ONCEKI",
      split_sections(["girisi", "BASLIK"], "ONCEKI"))


# ============================================================
# C6 - BASLIK METINDE
# ============================================================

title("C6. Baslik chunk metninde duruyor")

sonuc = aware_chunk_document(
    [{"page": 1, "text": sayfa}], "d1", "test.pdf"
)

check("baslik parent metninde",
      any("BIRINCI BOLUM" in p["text"] for p in sonuc["parents"]))

check("baslik child metninde",
      any("IKINCI BOLUM" in c["text"] for c in sonuc["children"]))


# Uzun bolum birden fazla child'a bolunuyor: hepsinde onek olmali
uzun_bolum = "BOLUM ADI\n" + "\n\n".join(
    f"Paragraf {i}. " + "q" * 400 for i in range(5)
)

sonuc = aware_chunk_document(
    [{"page": 1, "text": uzun_bolum}], "d", "t.pdf"
)

oneksiz = [
    c["text"][:40] for c in sonuc["children"]
    if not c["text"].startswith("BOLUM ADI")
]

check(f"tum child'larda baslik oneki ({len(sonuc['children'])} child)",
      not oneksiz, oneksiz)

check("onek tekrarlanmiyor",
      all(c["text"].count("BOLUM ADI") == 1 for c in sonuc["children"]),
      [c["text"].count("BOLUM ADI") for c in sonuc["children"]])


# ============================================================
# I5 - is_heading DARALTMASI
# ============================================================

title("I5. is_heading cumle parcalarini baslik saymiyor")

durumlar = [
    # (satir, baslik_mi)
    ("BIRINCI BOLUM", True),
    ("1.2 Giris", True),
    ("# Markdown Baslik", True),
    ("PARA ILE SATILMAZ.", True),
    ("SOZLESMENIN FESHI", True),

    ("Madde 12 - Kiraci, kira bedelini odemekle yukumludur ve bu",
     False),
    ("1. Bu maddede belirtilen yukumlulukler sunlardir.", False),
    ("SOZLESMENIN TARAFLARI, YUKUMLULUKLERI,", False),
    ("Bu bir normal cumledir.", False),
    ("", False),
]

for satir, bekleniyor in durumlar:
    check(f"is_heading({satir[:44]!r}) == {bekleniyor}",
          is_heading(satir) == bekleniyor,
          f"bulunan={is_heading(satir)}")


# ============================================================
# GENEL SAGLAMLIK
# ============================================================

title("Genel saglamlik")

check("bos sayfa cokmez",
      aware_chunk_document(
          [{"page": 1, "text": ""}], "d", "t")["parents"] == [])

check("sadece baslikten olusan sayfa",
      len(aware_chunk_document(
          [{"page": 1, "text": "SADECE BASLIK"}],
          "d", "t")["parents"]) == 1)

check("bos sayfa listesi",
      aware_chunk_document([], "d", "t") ==
      {"parents": [], "children": []})

sonuc = aware_chunk_document(
    [{"page": 1, "text": sayfa}], "d", "t.pdf"
)

check("her child'in parent'i gercekten var",
      all(
          c["parent_id"] in {p["chunk_id"] for p in sonuc["parents"]}
          for c in sonuc["children"]
      ))

check("chunk_id'ler benzersiz",
      len({c["chunk_id"] for c in sonuc["children"]}) ==
      len(sonuc["children"]))

check("child metinleri bos degil",
      all(c["text"].strip() for c in sonuc["children"]))


# ============================================================
print()
print("=" * 70)
print(f"GECEN: {passed}   KALAN: {failed}")
print("=" * 70)

sys.exit(1 if failed else 0)
