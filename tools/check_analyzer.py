"""
Canli OpenSearch uzerinde turkish_legal analyzer'ini dogrular.

Neden gerekli:
Lucene'in Turkce stemmer'i Python'daki snowballstemmer'dan daha
agresif davraniyor (kanun->kan, isim->is, sure->sur). Analiz
zinciri bu yuzden sinonim + keyword_marker ile kuruldu ve
davranisin dogrulanmasi ancak canli index uzerinde mumkun.
Script _analyze API'sini cagirip hangi kelime ciftlerinin
gercekten eslestigini gosterir.

Calistir (index olusturulduktan SONRA):

    python tools/check_analyzer.py

Ciktida ESLESMEDI varsa: tools/gen_synonyms.py icindeki
TERIMLER sozlugune eksik yuzey bicimini ekle.
YANLIS pozitif varsa: ilgili kelimeyi kanonik terim olarak
TERIMLER'e ekle (keyword_marker onu stemmer'dan korur).
Her iki durumda da:
    python -m app.create_index --force
"""

import os
import sys

from dotenv import load_dotenv


load_dotenv()

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if BASE not in sys.path:
    sys.path.insert(0, BASE)


from app.opensearch.client import (      # noqa: E402
    get_client,
    OPENSEARCH_INDEX
)


ANALYZER = "turkish_legal"


# (sorgu kelimesi, belgedeki kelime) - eslesmesi beklenenler
CIFTLER = [
    # onceki turda ESLESMEDI cikan
    ("hüküm", "hükümleri"),
    ("hüküm", "hükümlerin"),
    ("hüküm", "hükmen"),
    ("fesih", "feshi"),
    ("fesih", "feshin"),
    ("fesih", "feshedilmesi"),
    ("hüküm", "hükmü"),
    ("hüküm", "hükümleri"),
    ("akit", "akdi"),
    ("nakil", "nakli"),
    ("isim", "ismi"),
    ("emir", "emri"),
    ("sözleşme", "sözleşmenin"),
    ("sözleşme", "sözleşmeleri"),
    ("madde", "maddesi"),
    ("bildirim", "bildirimin"),
    ("kanun", "kanunun"),
    ("borç", "borcu"),
    ("ceza", "cezası"),
    ("dava", "davası"),
    ("tazminat", "tazminatın"),
    # diakritiksiz yazim (asciifolding)
    ("sozlesme", "sözleşme"),
    ("fesih", "fesıh"),
    # eslesMEMESI gerekenler asagida
]


# Bunlar eslesMEMELI - yanlis pozitif kontrolu
ESLESMEMELI = [
    # onceki turda YANLIS cikan (keyword_marker ile cozulmeli)
    ("kanun", "kan"),
    ("kanun", "kanaat"),
    ("isim", "iş"),
    ("isim", "işi"),
    ("süre", "sur"),
    ("süre", "sürat"),
    ("borç", "borsa"),
    ("hukuk", "hüküm"),
    ("dava", "davet"),
    ("dava", "davul"),
    ("hak", "hakem"),
    ("sözleşme", "tazminat"),
]


# Sorun cikarsa teshis icin token dokumu
DOKUM = [
    "kanun", "kanunun", "kan", "kanaat",
    "isim", "ismi", "iş", "işi",
    "süre", "süresi", "sur", "sürat",
    "hüküm", "hükmü", "hükümleri", "hukuk",
    "fesih", "feshi", "feshedilmesi",
    "dava", "davası", "davet",
    "hak", "hakkı", "hakem",
    "sözleşme", "sözleşmenin", "sozlesme",
]


def tokens(client, text):

    result = client.indices.analyze(
        index=OPENSEARCH_INDEX,
        body={"analyzer": ANALYZER, "text": text},
    )

    return [t["token"] for t in result.get("tokens", [])]


def main():

    client = get_client()

    if not client.indices.exists(index=OPENSEARCH_INDEX):
        raise SystemExit(
            f"'{OPENSEARCH_INDEX}' index'i yok.\n"
            "Once olustur: python -m app.create_index"
        )

    # Analyzer tanimli mi
    try:
        tokens(client, "test")
    except Exception as exc:
        raise SystemExit(
            f"'{ANALYZER}' analyzer'i bulunamadi: {exc!r}\n\n"
            "Index eski mapping ile olusturulmus. Yeniden olustur:\n"
            "    python -m app.create_index --force\n"
            "sonra belgeleri tekrar yukle."
        )

    print("=" * 74)
    print(f"ESLESMESI BEKLENENLER  (analyzer: {ANALYZER})")
    print("=" * 74)

    hata = 0

    for sorgu, belge in CIFTLER:

        a = set(tokens(client, sorgu))
        b = set(tokens(client, belge))

        ortak = a & b

        if ortak:
            print(f"  [OK]        {sorgu:14} ~ {belge:16} -> {sorted(ortak)}")
        else:
            hata += 1
            print(
                f"  [ESLESMEDI] {sorgu:14} ~ {belge:16} "
                f"-> {sorted(a)} vs {sorted(b)}"
            )

    print()
    print("=" * 74)
    print("ESLESMEMESI GEREKENLER  (yanlis pozitif kontrolu)")
    print("=" * 74)

    yanlis = 0

    for sorgu, belge in ESLESMEMELI:

        a = set(tokens(client, sorgu))
        b = set(tokens(client, belge))

        ortak = a & b

        if ortak:
            yanlis += 1
            print(
                f"  [YANLIS]    {sorgu:14} ~ {belge:16} "
                f"-> ortak: {sorted(ortak)}"
            )
        else:
            print(f"  [OK]        {sorgu:14} != {belge}")

    print()
    print("=" * 74)
    print("TOKEN DOKUMU  (sorun olursa bu ciktiyi paylas)")
    print("=" * 74)

    for kelime in DOKUM:
        print(f"  {kelime:16} -> {tokens(client, kelime)}")

    print()
    print("=" * 74)
    print(f"eslesmeyen: {hata}   yanlis pozitif: {yanlis}")
    print("=" * 74)

    if hata or yanlis:
        print()
        print("Duzelttikten sonra:")
        print("    python tools/gen_synonyms.py --check")
        print("    python -m app.create_index --force")
        print("    # belgeleri tekrar yukle")
        print()

    if hata:
        print()
        print("Eslesmeyen cift -> gen_synonyms.py TERIMLER icinde")
        print("ilgili kanonigin cekim listesine o bicimi ekle.")

    if yanlis:
        print()
        print("Yanlis pozitif -> gen_synonyms.py TERIMLER icine")
        print("o kelimeyi KANONIK terim olarak ekle; keyword_marker")
        print("onu stemmer'dan korur ve cakisma biter.")

    return 1 if (hata or yanlis) else 0


if __name__ == "__main__":
    sys.exit(main())
