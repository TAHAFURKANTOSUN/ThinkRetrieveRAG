"""
Turkce hukuk terimlerinde unlu dusmesi (fesih->feshi) icin
stem seviyesinde sinonim kurallari uretir.

Snowball Turkce stemmer'i unlu dusmesini cozmuyor:
    fesih -> fesih   ama   feshi -> feshi   feshin -> fesh

Bu script her terim icin yuzey bicimlerini stemler ve
OpenSearch synonym filtresine verilecek kurallari yazar.
Kurallar stemmer'dan SONRA uygulanir.

Calistir:
    python tools/gen_synonyms.py
"""

import unicodedata

import snowballstemmer


stemmer = snowballstemmer.stemmer("turkish")


def fold(word):
    """asciifolding taklidi"""
    return "".join(
        ch for ch in unicodedata.normalize("NFD", word)
        if unicodedata.category(ch) != "Mn"
    )


def analyze(word):
    """lowercase(tr) -> stemmer -> asciifolding"""
    return fold(stemmer.stemWord(word.lower()))



# ============================================================
# CAKISMA KORUMASI
# ============================================================
# Kisa stem'ler alakasiz kelimeleri yakalayabiliyor:
#   kanun -> "kan"  ama "kan" kelimesi de -> "kan"
#   isim  -> "is"   ama "is/isi" de -> "is"
#   borc  -> "bor"  ama "borsa" da -> "bor"
#   sure  -> "sur"  ama "sur" da -> "sur"
#
# Bu yuzden her aday stem, terime ait OLMAYAN yaygin bir
# kelimeden de uretiliyorsa kural disi birakilir.

KORUNAN_KELIMELER = [
    # cakisma testinde yakalananlar
    "kan", "kanaat", "iş", "işi", "işlem", "işveren", "işçi",
    "bor", "borsa", "sur", "sürat", "sürek", "şah", "sahip",
    "sahne", "sahte", "istek", "davet", "davul",
    # sik gecen hukuk/genel kelimeler
    "hukuk", "hukuki", "hukuken", "mahkeme", "hakim", "hakem",
    "hakkaniyet", "kanaat", "kanal", "sure", "surec", "sonuc",
    "sart", "sekil", "sahis", "isim", "islem", "ilgili",
    "durum", "deger", "yasa", "yasal", "yasak", "yetki",
    "yetkili", "yargi", "yargitay", "yonetim", "yonetmelik",
    "tebligat", "teblig", "tescil", "tespit", "temin",
    "vekil", "vekalet", "veri", "vergi", "varlik",
    "zorunlu", "zaman", "zimni",
    "alacak", "alacakli", "borclu", "odeme", "odenek",
    "kira", "kiraci", "malik", "mulkiyet", "miras",
    "sigorta", "senet", "tapu", "ticaret", "sirket",
    "gorev", "gorus", "gerekce", "genel", "ozel",
]


def _korunan_stemler(terim_bicimleri):
    """Bu terime ait olmayan yaygin kelimelerin stem'leri."""

    kendi = {analyze(b) for b in terim_bicimleri}

    yasak = set()

    for kelime in KORUNAN_KELIMELER:

        if kelime.lower() in {b.lower() for b in terim_bicimleri}:
            continue

        stem = analyze(kelime)

        if stem and stem not in kendi or True:
            # kendi stem'i olsa bile baska kelimeden de geliyorsa
            # o stem guvensiz demektir
            yasak.add(stem)

    return yasak


MIN_STEM_UZUNLUK = 3


# Kanonik terim -> yuzey bicimleri
# (unlu dusmesi / unsuz yumusamasi olan hukuk terimleri)
TERIMLER = {
    "fesih": [
        "fesih", "feshi", "feshin", "feshe", "feshit",
        "feshedilme", "feshedilmesi", "feshedilir",
        "feshetmek", "feshedilen",
    ],
    "hukum": [
        "hüküm", "hükmü", "hükmün", "hükme", "hükümler",
        "hükümleri", "hükümlerin", "hükmen",
    ],
    "akit": [
        "akit", "akdi", "akdin", "akde", "akitler", "akitleri",
    ],
    "nakil": [
        "nakil", "nakli", "naklin", "nakle", "nakiller",
    ],
    "sahis": [
        "şahıs", "şahsı", "şahsın", "şahsa", "şahıslar",
    ],
    "isim": [
        "isim", "ismi", "ismin", "isme", "isimler",
    ],
    "emir": [
        "emir", "emri", "emrin", "emre", "emirler",
    ],
    "hak": [
        "hak", "hakkı", "hakkın", "hakka", "haklar", "hakları",
    ],
    "sozlesme": [
        "sözleşme", "sözleşmesi", "sözleşmenin", "sözleşmeye",
        "sözleşmeler", "sözleşmeleri",
    ],
    "madde": [
        "madde", "maddesi", "maddenin", "maddeye", "maddeler",
        "maddeleri",
    ],
    "bildirim": [
        "bildirim", "bildirimi", "bildirimin", "bildirime",
        "bildirimler", "bildirimleri",
    ],
    "kanun": [
        "kanun", "kanunu", "kanunun", "kanuna", "kanunlar",
        "kanunları",
    ],
    "karar": [
        "karar", "kararı", "kararın", "karara", "kararlar",
        "kararları",
    ],
    "taraf": [
        "taraf", "tarafı", "tarafın", "tarafa", "taraflar",
        "tarafların",
    ],
    "borc": [
        "borç", "borcu", "borcun", "borca", "borçlar", "borçları",
    ],
    "zarar": [
        "zarar", "zararı", "zararın", "zarara", "zararlar",
    ],
    "yukumluluk": [
        "yükümlülük", "yükümlülüğü", "yükümlülüğün",
        "yükümlülükler", "yükümlülükleri",
    ],
    "suc": [
        "suç", "suçu", "suçun", "suça", "suçlar", "suçları",
    ],
    "ceza": [
        "ceza", "cezası", "cezanın", "cezaya", "cezalar",
    ],
    "dava": [
        "dava", "davası", "davanın", "davaya", "davalar",
    ],
    "sure": [
        "süre", "süresi", "sürenin", "süreye", "süreler",
    ],
    "tazminat": [
        "tazminat", "tazminatı", "tazminatın", "tazminata",
        "tazminatlar",
    ],
    "ihbar": [
        "ihbar", "ihbarı", "ihbarın", "ihbara", "ihbarlar",
    ],
    "iptal": [
        "iptal", "iptali", "iptalin", "iptale",
    ],
    "temyiz": [
        "temyiz", "temyizi", "temyizin", "temyize",
    ],
}


def build_rules():

    rules = []
    stats = []

    for kanonik, bicimler in TERIMLER.items():

        yasak = _korunan_stemler(bicimler)

        stemler = []
        atilan = []

        for bicim in bicimler:

            stem = analyze(bicim)

            if not stem or stem in stemler:
                continue

            if len(stem) < MIN_STEM_UZUNLUK:
                atilan.append(f"{stem}(kisa)")
                continue

            if stem in yasak:
                atilan.append(f"{stem}(cakisma)")
                continue

            stemler.append(stem)

        # Zaten tek stem'e iniyorsa kurala gerek yok
        if len(stemler) <= 1:
            stats.append((kanonik, len(bicimler), len(stemler), False, atilan))
            continue

        rules.append(f"{','.join(stemler)} => {kanonik}")
        stats.append((kanonik, len(bicimler), len(stemler), True, atilan))

    return rules, stats


if __name__ == "__main__":

    rules, stats = build_rules()

    print("=" * 78)
    print(f"{'TERIM':14} {'BICIM':>6} {'STEM':>5}  {'KURAL':9} ATILAN")
    print("=" * 78)

    for kanonik, n_bicim, n_stem, kural, atilan in stats:
        print(
            f"{kanonik:14} {n_bicim:>6} {n_stem:>5}  "
            f"{'evet' if kural else 'gereksiz':9} "
            f"{', '.join(atilan) if atilan else '-'}"
        )

    print()
    print("=" * 72)
    print(f"{len(rules)} sinonim kurali uretildi")
    print("=" * 72)
    print()

    for rule in rules:
        print(f'    "{rule}",')
