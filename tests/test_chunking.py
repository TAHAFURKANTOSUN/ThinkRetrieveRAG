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
    SEGMENT_MIN_ICERIK,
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


# split_sections dogrudan.
# NOT: govde SEGMENT_MIN_ICERIK'ten uzun olmali, yoksa segment
# iceriksiz sayilip bir sonrakine tasinir (bkz. asagidaki bolum).
G1 = "birinci bolumun govdesi " + "a" * 60
G2 = "ikinci bolumun govdesi " + "b" * 60

segmentler = split_sections(
    ["BASLIK A", G1, "BASLIK B", G2],
    "Document",
)

check("split_sections iki segment uretti", len(segmentler) == 2,
      [(ad, len(sat)) for ad, sat in segmentler])

check("segment adlari dogru",
      [ad for ad, _ in segmentler] == ["BASLIK A", "BASLIK B"],
      [ad for ad, _ in segmentler])

# Sayfa basindaki basliksiz metin ONCEKI bolume ait olmali;
# kisa olsa bile ileri tasinip yanlis basligin altina yazilmamali.
onceki = split_sections(["sayfadan devam eden cumle.", "BASLIK"], "ONCEKI")

check("baslik oncesi metin baslangic bolumunu alir",
      onceki[0][0] == "ONCEKI", onceki)

check("baslik oncesi metin ileri tasinmadi",
      "sayfadan devam eden cumle." in onceki[0][1], onceki)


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
# ICERIKSIZ BASLIK BIRLESTIRME  (C5 regresyonu)
# ============================================================

title("Ardisik basliklar sadece-baslik chunk uretmiyor")

# Ilk C5 surumu her basligi kosulsuz yeni segment yapiyordu.
# Canli sorguda ortaya cikan sonuc:
#     section='5. Normatiflik'  text='5. Normatiflik'  (14 karakter)
# Bu chunk'lar index'i kirletiyor ve "madde 5" gibi sorgularda
# ARTICLE_BOOST ile yukari cikip gercek icerigi bastiriyordu.

ardisik = (
    "5. Normatiflik\n"
    "6. Genellik\n"
    "7. Baglayicilik\n\n"
    "Hukuk kurallari yukaridaki ozellikleri tasir. " + "x" * 250
)

sonuc = aware_chunk_document(
    [{"page": 26, "text": ardisik}], "d", "k.pdf"
)

minik = [
    c for c in sonuc["children"]
    if len(c["text"]) < SEGMENT_MIN_ICERIK
]

check("sadece basliktan olusan chunk yok", not minik,
      [(c["section"], c["text"]) for c in minik])

govde = " ".join(c["text"] for c in sonuc["children"])

for baslik in ("5. Normatiflik", "6. Genellik", "7. Baglayicilik"):
    check(f"{baslik!r} kaybolmadi", baslik in govde)

check("son baslik section oldu",
      sonuc["children"][0]["section"] == "7. Baglayicilik",
      sonuc["children"][0]["section"])


# Icerikli basliklar HALA ayrilmali - birlestirme fazla agresif olmasin
ayri = (
    "BIRINCI BOLUM\n"
    "Sozlesmenin kurulmasi hakkinda metin. " + "x" * 200 + "\n\n"
    "IKINCI BOLUM\n"
    "Sozlesmenin feshi hakkinda metin. " + "y" * 200
)

sonuc = aware_chunk_document([{"page": 1, "text": ayri}], "d", "k.pdf")

bolumler = {p["section"] for p in sonuc["parents"]}

check("icerikli basliklar ayri segmentte kaliyor",
      bolumler == {"BIRINCI BOLUM", "IKINCI BOLUM"}, bolumler)


# Sadece basliklardan olusan sayfa: hicbir satir kaybolmamali
sonuc = aware_chunk_document(
    [{"page": 1, "text": "BASLIK A\nBASLIK B\nBASLIK C"}],
    "d", "k.pdf",
)

govde = " ".join(c["text"] for c in sonuc["children"])

check("tamami baslik olan sayfada satir kaybolmuyor",
      all(b in govde for b in ("BASLIK A", "BASLIK B", "BASLIK C")),
      govde)


# split_sections dogrudan
segmentler = split_sections(
    ["5. Normatiflik", "6. Genellik", "7. X", "icerik " + "z" * 60],
    "Document",
)

check("iceriksiz basliklar tek segmentte birlesti",
      len(segmentler) == 1, [(a, len(b)) for a, b in segmentler])

check("birlesen segmentte tum satirlar var",
      len(segmentler[0][1]) == 4, segmentler[0][1])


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
# 2026-09-24: bos satirsiz PDF sayfasi + deterministik ID
# ============================================================

from app.chunking.aware import (             # noqa: E402
    CHILD_MAX_CHARS,
    PARENT_MAX_CHARS,
)

# PyMuPDF get_text("text") tarzi: satirlar tek \n, bos satir yok.
# Eskiden bu sayfa TEK parent + ayni boyutta TEK child oluyordu.
satir = ("Sozlesmenin feshi halinde taraflar karsilikli edimlerini "
         "iade etmekle yukumludur ve bu sure icinde bildirim yapilir.")
pdf_sayfa = "\n".join(f"{satir} ({i})" for i in range(40))

sonuc = aware_chunk_document([{"page": 1, "text": pdf_sayfa}], "d", "t.pdf")

check("bos satirsiz sayfa birden fazla parent'a bolundu",
      len(sonuc["parents"]) >= 2, [len(p["text"]) for p in sonuc["parents"]])
check("parent'lar PARENT_MAX_CHARS'i asmiyor",
      all(len(p["text"]) <= PARENT_MAX_CHARS for p in sonuc["parents"]),
      [len(p["text"]) for p in sonuc["parents"]])
check("child'lar CHILD_MAX_CHARS'i asmiyor (onek payiyla)",
      all(len(c["text"]) <= CHILD_MAX_CHARS + 200 for c in sonuc["children"]),
      [len(c["text"]) for c in sonuc["children"]])

hepsi = " ".join(c["text"] for c in sonuc["children"])
check("bolmede satir kaybolmadi",
      all(f"({i})" in hepsi for i in range(40)))

# Tek satirlik dev paragraf (satir sonu bile yok)
dev = " ".join(f"Cumle numarasi {i} burada biter." for i in range(300))
sonuc = aware_chunk_document([{"page": 1, "text": dev}], "d", "t.pdf")
check("satir sonsuz dev metin de bolundu",
      all(len(p["text"]) <= PARENT_MAX_CHARS for p in sonuc["parents"])
      and len(sonuc["children"]) > 5)
check("dev metinde cumle kaybolmadi",
      all(f"numarasi {i} " in " ".join(c["text"] for c in sonuc["children"])
          for i in range(300)))

# Deterministik ID
a = aware_chunk_document([{"page": 1, "text": pdf_sayfa}], "d1", "a.pdf",
                         id_seed="abc")
b = aware_chunk_document([{"page": 1, "text": pdf_sayfa}], "d2", "b.pdf",
                         id_seed="abc")
c = aware_chunk_document([{"page": 1, "text": pdf_sayfa}], "d3", "c.pdf",
                         id_seed="xyz")

check("ayni tohum -> ayni chunk_id'ler",
      [x["chunk_id"] for x in a["children"]] ==
      [x["chunk_id"] for x in b["children"]])
check("ayni tohum -> ayni parent_id'ler",
      [x["chunk_id"] for x in a["parents"]] ==
      [x["chunk_id"] for x in b["parents"]])
check("farkli tohum -> farkli ID'ler",
      not set(x["chunk_id"] for x in a["children"]) &
      set(x["chunk_id"] for x in c["children"]))
check("deterministik ID'ler benzersiz",
      len({x["chunk_id"] for x in a["children"] + a["parents"]}) ==
      len(a["children"]) + len(a["parents"]))
check("ID oneki korunuyor",
      all(x["chunk_id"].startswith("child_") for x in a["children"])
      and all(x["chunk_id"].startswith("parent_") for x in a["parents"]))


# ============================================================
# 2026-09-24: TXT kodlama (cp1254)
# ============================================================

try:
    from app.documents.parser import decode_text   # noqa: E402
except ImportError:
    decode_text = None

if decode_text:
    metin = "Şirket işçiyi ğ ı ş ç ö ü İŞÇİ"
    check("cp1254 Turkce harfler korunuyor",
          decode_text(metin.encode("cp1254")) == metin)
    check("utf-8 korunuyor", decode_text(metin.encode("utf-8")) == metin)
    check("utf-8 BOM atiliyor",
          decode_text(metin.encode("utf-8-sig")) == metin)


# ============================================================
print()
print("=" * 70)
print(f"GECEN: {passed}   KALAN: {failed}")
print("=" * 70)

sys.exit(1 if failed else 0)
