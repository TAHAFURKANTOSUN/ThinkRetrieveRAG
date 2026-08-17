"""
Canli OpenSearch uzerinde turkish_legal analyzer'ini dogrular.

Neden gerekli:
Sinonim kurallari Python'daki snowballstemmer ile uretildi.
Lucene'in Turkce stemmer'i ayni Snowball algoritmasini kullaniyor
ama birebir ayni cikti garantisi yok. Bu script gercek index
uzerinde _analyze API'sini cagirip hangi kelime ciftlerinin
gercekten eslestigini gosterir.

Calistir (index olusturulduktan SONRA):

    python tools/check_analyzer.py

Ciktida ESLESMEDI cikan bir cift varsa tools/gen_synonyms.py
icindeki TERIMLER sozlugune yuzey bicimini ekleyip index'i
yeniden olustur.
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
    ("kanun", "kan"),
    ("isim", "iş"),
    ("borç", "borsa"),
    ("süre", "sur"),
    ("hukuk", "hüküm"),
    ("sözleşme", "tazminat"),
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
    print(f"eslesmeyen: {hata}   yanlis pozitif: {yanlis}")
    print("=" * 74)

    if hata:
        print()
        print("Eslesmeyen ciftler icin tools/gen_synonyms.py icindeki")
        print("TERIMLER sozlugune yuzey bicimini ekle, sonra:")
        print("    python tools/gen_synonyms.py     # kurallari gor")
        print("    python -m app.create_index --force")

    if yanlis:
        print()
        print("Yanlis pozitifler icin gen_synonyms.py icindeki")
        print("KORUNAN_KELIMELER listesine ilgili kelimeyi ekle.")

    return 1 if (hata or yanlis) else 0


if __name__ == "__main__":
    sys.exit(main())
