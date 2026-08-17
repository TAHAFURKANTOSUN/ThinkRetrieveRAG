"""
Turkce hukuk terimleri icin OpenSearch analiz kurallari uretir.

    python tools/gen_synonyms.py            # kurallari yazdir
    python tools/gen_synonyms.py --check    # cakisma kontrolu

============================================================
NEDEN BOYLE
============================================================

Ilk surumde kurallara ZATEN STEMLENMIS bicimler yazilmisti
("hukmu", "feshedilmes"). Canli OpenSearch testi gosterdi ki
sinonim filtresi HIC calismiyordu, cunku:

    OpenSearch sinonim kurallarini zincirdeki onceki
    filtrelerle YENIDEN ANALIZ EDIYOR.

Stemlenmis bir kural tekrar stemlenince calisma anindaki
token'la eslesmiyor. Cozum: kurallara YUZEY BICIMI yaz ve
sinonim filtresini stemmer'dan ONCE koy.

Ikinci bulgu: Lucene'in Turkce stemmer'i cok agresif ve
alakasiz kelimeleri ayni koke indiriyor:

    kanun -> kan    kan -> kan     (cakisma)
    isim  -> is     is  -> is      (cakisma)
    sure  -> sur    sur -> sur     (cakisma)

Bunu sinonimle duzeltmek imkansiz. Cozum: kanonik terimleri
keyword_marker ile isaretleyip stemmer'in onlara dokunmasini
engellemek.

============================================================
ZINCIR
============================================================

    standard tokenizer
      -> apostrophe              Ankara'da -> Ankara
      -> lowercase(turkish)      I/i sorunu
      -> stop(_turkish_)
      -> turkish_legal_synonyms  cekimli bicim -> kanonik bicim
      -> turkish_protected       kanonik terimleri isaretle
      -> stemmer(turkish)        isaretlileri ATLAR
      -> asciifolding            sozlesme == sözleşme

Kapsam disindaki kelimeler eskisi gibi stemmer'a giriyor;
bu tablo sadece hukuk terimlerini deterministik yapiyor.
"""

import sys


# ============================================================
# KANONIK TERIM -> CEKIMLI YUZEY BICIMLERI
# ============================================================
# Kanonik bicim keyword_marker ile korunur (stemlenmez).
# Cekimli bicimler sinonimle kanonige cevrilir.
#
# Boylece davranis stemmer'in ne yaptigindan BAGIMSIZ hale
# geliyor - Lucene surumu degisse bile bozulmaz.

TERIMLER = {

    # --- unlu dusmesi olanlar (stemmer'in en cok zorlandigi) ---

    "fesih": [
        "feshi", "feshin", "feshe", "feshde", "feshden",
        "fesihler", "fesihleri",
        "feshedilme", "feshedilmesi", "feshedilmesini",
        "feshedilir", "feshedilen", "feshetmek", "feshederek",
    ],

    "hüküm": [
        "hükmü", "hükmün", "hükme", "hükümde", "hükümden",
        "hükümler", "hükümleri", "hükümlerin", "hükümlere",
        "hükmen", "hükümsüz",
    ],

    "akit": [
        "akdi", "akdin", "akde", "akitte", "akitten",
        "akitler", "akitleri", "akitlerin",
    ],

    "nakil": [
        "nakli", "naklin", "nakle", "nakilde", "nakilden",
        "nakiller", "nakilleri",
    ],

    "isim": [
        "ismi", "ismin", "isme", "isimde", "isimden",
        "isimler", "isimleri", "isimlerin",
    ],

    "emir": [
        "emri", "emrin", "emre", "emirde", "emirden",
        "emirler", "emirleri",
    ],

    "şahıs": [
        "şahsı", "şahsın", "şahsa", "şahısta", "şahıstan",
        "şahıslar", "şahısları", "şahısların",
    ],

    "hak": [
        "hakkı", "hakkın", "hakka", "hakta", "haktan",
        "haklar", "hakları", "hakların", "haklara",
    ],

    # --- stemmer'in cakisma yarattigi terimler ---

    "kanun": [
        "kanunu", "kanunun", "kanuna", "kanunda", "kanundan",
        "kanunlar", "kanunları", "kanunların", "kanunlara",
        "kanuni",
    ],

    "süre": [
        "süresi", "sürenin", "süreye", "sürede", "süreden",
        "süreler", "süreleri", "sürelerin",
    ],

    "dava": [
        "davası", "davanın", "davaya", "davada", "davadan",
        "davalar", "davaları", "davaların",
    ],

    "bildirim": [
        "bildirimi", "bildirimin", "bildirime", "bildirimde",
        "bildirimden", "bildirimler", "bildirimleri",
        "bildirimlerin",
    ],

    # --- duzenli ama garanti altina alinanlar ---

    "sözleşme": [
        "sözleşmesi", "sözleşmenin", "sözleşmeye", "sözleşmede",
        "sözleşmeden", "sözleşmeler", "sözleşmeleri",
        "sözleşmelerin", "sözleşmeye",
    ],

    "madde": [
        "maddesi", "maddenin", "maddeye", "maddede", "maddeden",
        "maddeler", "maddeleri", "maddelerin",
    ],

    "tazminat": [
        "tazminatı", "tazminatın", "tazminata", "tazminatta",
        "tazminattan", "tazminatlar", "tazminatları",
    ],

    "ceza": [
        "cezası", "cezanın", "cezaya", "cezada", "cezadan",
        "cezalar", "cezaları", "cezaların", "cezai",
    ],

    "borç": [
        "borcu", "borcun", "borca", "borçta", "borçtan",
        "borçlar", "borçları", "borçların", "borçlu",
    ],

    "zarar": [
        "zararı", "zararın", "zarara", "zararda", "zarardan",
        "zararlar", "zararları",
    ],

    "taraf": [
        "tarafı", "tarafın", "tarafa", "tarafta", "taraftan",
        "taraflar", "tarafları", "tarafların", "taraflara",
    ],

    "karar": [
        "kararı", "kararın", "karara", "kararda", "karardan",
        "kararlar", "kararları", "kararların",
    ],

    "yükümlülük": [
        "yükümlülüğü", "yükümlülüğün", "yükümlülüğe",
        "yükümlülükler", "yükümlülükleri", "yükümlülüklerin",
    ],

    "suç": [
        "suçu", "suçun", "suça", "suçta", "suçtan",
        "suçlar", "suçları", "suçların", "suçlu",
    ],

    "ihbar": [
        "ihbarı", "ihbarın", "ihbara", "ihbarda", "ihbardan",
        "ihbarlar", "ihbarları",
    ],

    "iptal": [
        "iptali", "iptalin", "iptale", "iptalde", "iptalden",
    ],

    "temyiz": [
        "temyizi", "temyizin", "temyize", "temyizde",
    ],

    "mahkeme": [
        "mahkemesi", "mahkemenin", "mahkemeye", "mahkemede",
        "mahkemeden", "mahkemeler", "mahkemeleri",
    ],

    "alacak": [
        "alacağı", "alacağın", "alacağa", "alacaklar",
        "alacakları", "alacaklı",
    ],

    "kira": [
        "kirası", "kiranın", "kiraya", "kirada", "kiradan",
        "kiralar", "kiraları", "kiracı",
    ],

    "vekalet": [
        "vekaleti", "vekaletin", "vekalete", "vekaletname",
    ],

    "tebligat": [
        "tebligatı", "tebligatın", "tebligata", "tebligatta",
    ],

    "yönetmelik": [
        "yönetmeliği", "yönetmeliğin", "yönetmeliğe",
        "yönetmelikler", "yönetmelikleri",
    ],
}


def build():
    """Sinonim kurallari ve korunacak kelimeleri uretir."""

    synonyms = []
    protected = []

    for kanonik, cekimler in TERIMLER.items():

        protected.append(kanonik)

        # tekrarlari at, kanonigi LHS'e koyma
        benzersiz = []

        for form in cekimler:
            if form != kanonik and form not in benzersiz:
                benzersiz.append(form)

        if not benzersiz:
            continue

        synonyms.append(f"{','.join(benzersiz)} => {kanonik}")

    return synonyms, protected


def check():
    """Ayni yuzey biciminin iki terime birden yazilmasini yakalar."""

    sahip = {}
    hata = 0

    for kanonik, cekimler in TERIMLER.items():

        for form in [kanonik] + cekimler:

            form = form.lower()

            if form in sahip and sahip[form] != kanonik:
                print(
                    f"  CAKISMA: '{form}' hem '{sahip[form]}' "
                    f"hem '{kanonik}' altinda"
                )
                hata += 1
            else:
                sahip[form] = kanonik

    # kanonik bir terim baska bir terimin cekimi olmasin
    for kanonik in TERIMLER:
        for diger, cekimler in TERIMLER.items():
            if diger != kanonik and kanonik in cekimler:
                print(
                    f"  CAKISMA: '{kanonik}' kanonik ama "
                    f"'{diger}' altinda cekim olarak da var"
                )
                hata += 1

    print(f"  terim: {len(TERIMLER)}   toplam yuzey bicimi: {len(sahip)}")
    print(f"  cakisma: {hata}")

    return hata


if __name__ == "__main__":

    if "--check" in sys.argv:
        sys.exit(1 if check() else 0)

    synonyms, protected = build()

    print("=" * 72)
    print(f"{len(synonyms)} sinonim kurali, {len(protected)} korunan kelime")
    print("=" * 72)
    print()
    print("TURKISH_LEGAL_SYNONYMS = [")
    for rule in synonyms:
        print(f'    "{rule}",')
    print("]")
    print()
    print("TURKISH_PROTECTED_WORDS = [")
    for word in protected:
        print(f'    "{word}",')
    print("]")
