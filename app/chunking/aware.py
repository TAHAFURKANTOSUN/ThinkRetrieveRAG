import hashlib
import re
import uuid


# ============================================================
# CONFIG
# ============================================================

PARENT_MAX_CHARS = 3500
CHILD_MAX_CHARS = 900

CHILD_MIN_CHARS = 150

# Bir satirin baslik sayilabilmesi icin ust uzunluk siniri.
# Bundan uzunsa numarali liste maddesi ya da normal cumledir.
HEADING_MAX_CHARS = 90

# Bir segmentin kendi basina chunk olabilmesi icin baslik DISINDA
# en az bu kadar karakter icermesi gerekir. Altinda kalirsa
# satirlari BIR SONRAKI segmente tasinir - atilmaz.
SEGMENT_MIN_ICERIK = 40

# Her child chunk'in basina "<bolum>\n\n" oneki konsun mu.
# Basligi gomme vektorune ve BM25'e tasir; basligin kendisiyle
# sorulan sorularda ("sozlesmenin feshi nedir") recall'i artirir.
HEADING_PREFIX = True


# ============================================================
# HELPERS
# ============================================================

def clean_text(text: str) -> str:

    text = text.replace(
        "\r\n",
        "\n"
    )

    text = text.replace(
        "\r",
        "\n"
    )

    # Fazla boşlukları azalt
    text = re.sub(
        r"[ \t]+",
        " ",
        text
    )

    # 3+ newline -> 2 newline
    text = re.sub(
        r"\n{3,}",
        "\n\n",
        text
    )

    return text.strip()


def is_heading(line: str) -> bool:

    line = line.strip()

    if not line:
        return False

    # Markdown heading
    if re.match(
        r"^#{1,6}\s+",
        line
    ):
        return True

    # ----------------------------------------------------------
    # Cumle ortasinda kesilmis satirlar baslik DEGIL.
    #
    # C5 duzeltmesinden sonra her baslik bir segment siniri
    # olusturuyor; yanlis pozitif artik sadece section alanini
    # bozmuyor, paragrafi de ikiye boluyor. Bu yuzden iki ucuz
    # eleme eklendi:
    #   - virgul/noktali virgulle biten satir devam ediyordur
    #   - cok uzun satir baslik degil, liste maddesi ya da cumledir
    # ----------------------------------------------------------

    if line.endswith((",", ";")):
        return False

    if len(line) > HEADING_MAX_CHARS:
        return False

    # Numaralı başlık:
    #   1. Giriş
    #   1.1 Özel Hukukun Tanımı
    #   2.3.1 Alt Başlık
    #
    # Sayidan SONRA harf gelmesi sart. Aksi halde "1 / 5",
    # "3 - 7" gibi sayfa gostergeleri de baslik sayiliyordu.

    numara = re.match(r"^\d+(\.\d+)*[\.\)]?\s+", line)

    if numara:

        kalan = line[numara.end():].strip()

        # "1. Bu maddede belirtilen yukumlulukler sunlardir." gibi
        # numarali liste maddeleri baslik degil. Baslik cumle
        # noktasiyla bitmez.
        if (
            sum(1 for ch in kalan if ch.isalpha()) >= 2
            and not kalan.endswith(".")
        ):
            return True

    # Tamamı büyük harf olan kısa satırlar
    #
    # DIKKAT: "line.upper() == line" tek basina yetmiyor.
    # Rakam ve noktalama isaretlerinin buyuk harfi kendisidir:
    #     "4".upper()    == "4"     -> True
    #     "12.".upper()  == "12."   -> True
    #     "- - -".upper() == "- - -" -> True
    # Bu yuzden PDF'lerdeki sayfa numaralari ve ayrac satirlari
    # bolum basligi sanilyordu. Sonuc: chunk'larin section
    # alanina "4", "21", "12." gibi degerler yaziliyordu ve
    # hem T1'in gordugu "Bolum:" bilgisi hem de BM25'in
    # section.text boost'u cop veriye uyguluyordu.
    #
    # Cozum: satirda gercek harf olmasini sart kos.

    harfler = [ch for ch in line if ch.isalpha()]

    if (
        len(line) < 120
        and len(harfler) >= 3          # en az uc harf olmali
        and line.upper() == line
        and len(line.split()) <= 12
    ):
        return True

    return False


def normalize_heading(line: str):

    line = line.strip()

    line = re.sub(
        r"^#{1,6}\s*",
        "",
        line
    )

    return line.strip()


# ============================================================
# PARAGRAPH SPLIT
# ============================================================

def _hard_split(text, max_chars):
    """Tek satirlik ama cok uzun metni cumle, olmazsa kelime
    sinirindan max_chars'i asmayan parcalara boler."""

    parcalar = []

    cumleler = re.split(r"(?<=[.!?;:])\s+", text)

    current = ""

    for cumle in cumleler:

        # Tek cumle bile sigmiyorsa kelime sinirindan kes
        while len(cumle) > max_chars:

            kesim = cumle.rfind(" ", 0, max_chars)

            if kesim < max_chars * 0.5:
                kesim = max_chars

            parca = cumle[:kesim].strip()

            if current:
                parcalar.append(current)
                current = ""

            if parca:
                parcalar.append(parca)

            cumle = cumle[kesim:].strip()

        aday = f"{current} {cumle}".strip() if current else cumle

        if current and len(aday) > max_chars:
            parcalar.append(current)
            current = cumle
        else:
            current = aday

    if current.strip():
        parcalar.append(current.strip())

    return parcalar


def _split_long_block(block, max_chars):
    """max_chars'i asan bir blogu once satir sinirindan, gerekirse
    cumle/kelime sinirindan boler.

    NEDEN: split_paragraphs sadece BOS SATIRDAN boluyor. PyMuPDF'in
    get_text("text") ciktisinda satirlar tek "\n" ile ayrildigi
    icin cogu PDF sayfasi TEK paragraf gibi geliyordu. Sonuc:
    4.700 karakterlik bir sayfa tek parent + ayni boyutta tek child
    oluyordu; PARENT_MAX_CHARS / CHILD_MAX_CHARS hic uygulanmiyordu
    ve reranker (max_length=512 token) chunk'in ~1500 karakterden
    sonrasini hic gormuyordu.
    """

    if len(block) <= max_chars:
        return [block]

    parcalar = []

    current = ""

    for line in block.split("\n"):

        line = line.strip()

        if not line:
            continue

        if len(line) > max_chars:

            if current:
                parcalar.append(current)
                current = ""

            parcalar.extend(_hard_split(line, max_chars))

            continue

        aday = f"{current}\n{line}" if current else line

        if current and len(aday) > max_chars:
            parcalar.append(current)
            current = line
        else:
            current = aday

    if current.strip():
        parcalar.append(current.strip())

    return parcalar


def split_paragraphs(text, max_chars=None):
    """Metni bos satirlardan paragraflara ayirir.

    max_chars verilirse bu siniri asan her paragraf ayrica
    bolunur (bkz. _split_long_block); hicbir metin atilmaz.
    """

    blocks = re.split(
        r"\n\s*\n",
        text
    )

    paragraphs = []

    for block in blocks:

        block = block.strip()

        if not block:
            continue

        if max_chars:
            paragraphs.extend(_split_long_block(block, max_chars))
        else:
            paragraphs.append(block)

    return paragraphs


# ============================================================
# CHUNK ID
# ============================================================
# Eskiden her chunk_id uuid4 ile uretiliyordu. Ayni belge
# yeniden indekslendiginde tum ID'ler degisiyor ve benchmark
# veri setindeki beklenen_chunk_id'ler gecersiz kaliyordu
# (olculen: ayni yapilandirmada Recall@5 48/56 -> 0/56).
#
# id_seed verilirse (DocumentService dosyanin sha256'sini
# veriyor) ID'ler icerik + sira numarasindan turetilir: ayni
# dosya ayni chunking koduyla her seferinde AYNI ID'leri alir.

def make_id_factory(id_seed=None):
    """("parent"|"child") -> chunk_id ureten fonksiyon doner."""

    if not id_seed:
        return lambda kind: f"{kind}_{uuid.uuid4().hex}"

    sayac = {"n": 0}

    def factory(kind):

        sayac["n"] += 1

        digest = hashlib.sha1(
            f"{id_seed}:{kind}:{sayac['n']}".encode("utf-8")
        ).hexdigest()

        return f"{kind}_{digest[:32]}"

    return factory


_default_id_factory = make_id_factory(None)


# ============================================================
# CHILD CHUNKING
# ============================================================

def create_child_chunks(
    text: str,
    metadata: dict,
    id_factory=None,
):

    id_factory = id_factory or _default_id_factory

    paragraphs = split_paragraphs(text, CHILD_MAX_CHARS)

    children = []

    current = ""

    for paragraph in paragraphs:

        candidate = (
            f"{current}\n\n{paragraph}"
            if current
            else paragraph
        )

        if (
            current
            and
            len(candidate) > CHILD_MAX_CHARS
        ):

            if len(current) >= CHILD_MIN_CHARS:

                children.append(current.strip())

                current = paragraph

            else:

                # ============================================
                # VERI KAYBI DUZELTMESI
                # ============================================
                # Eski hal burada `current = paragraph` yapiyordu.
                # current, CHILD_MIN_CHARS'in altinda oldugu icin
                # listeye de eklenmemis oluyordu: paragraf HIC
                # index'lenmeden kayboluyordu.
                #
                # Hukuk metninde kisa paragraf tam olarak en
                # degerli icerik: madde basliklari, fikra atiflari,
                # tanim cumleleri, istisna hukumleri.
                #
                # Cozum: kucuk bir CHILD_MAX_CHARS tasmasini kabul
                # et. Tasma en fazla bir paragraf boyu kadardir ve
                # veri kaybindan cok daha ucuzdur.
                # ============================================

                current = candidate

        else:

            current = candidate


    if current.strip():

        children.append(
            current.strip()
        )


    result = []

    # --------------------------------------------------------
    # BASLIK ONEKI (C6)
    # --------------------------------------------------------
    # Baslik satiri segment metninin basinda zaten duruyor ama
    # segment birden fazla child'a bolununce 2. child basligi
    # kaybediyor. Oneki her child'a koyuyoruz ki hem gomme
    # vektoru hem BM25 konuyu gorebilsin.
    #
    # Onek zaten metnin basindaysa tekrar eklenmiyor.

    bolum = (metadata.get("section") or "").strip()

    onek = ""

    if (
        HEADING_PREFIX
        and bolum
        and bolum.lower() not in ("document", "-")
    ):
        onek = bolum + "\n\n"

    for index, child_text in enumerate(
        children
    ):

        metin = child_text

        if onek and not metin.lstrip().startswith(bolum):
            metin = onek + metin

        result.append(
            {
                **metadata,

                "chunk_id":
                    id_factory("child"),

                "parent_id":
                    metadata["parent_id"],

                "chunk_type":
                    "child",

                "chunk_index":
                    index,

                "text":
                    metin
            }
        )

    return result


# ============================================================
# PARENT CHUNKING
# ============================================================

def create_parent_chunks(
    page_text: str,
    document_id: str,
    document_name: str,
    page: int,
    section: str,
    id_factory=None,
):

    id_factory = id_factory or _default_id_factory

    paragraphs = split_paragraphs(
        page_text,
        PARENT_MAX_CHARS
    )

    parents = []

    current = ""

    for paragraph in paragraphs:

        candidate = (
            f"{current}\n\n{paragraph}"
            if current
            else paragraph
        )

        if (
            current
            and
            len(candidate) > PARENT_MAX_CHARS
        ):

            parent_id = id_factory("parent")

            parent = {
                "document_id":
                    document_id,

                "document_name":
                    document_name,

                "chunk_id":
                    parent_id,

                "parent_id":
                    None,

                "chunk_type":
                    "parent",

                "chunk_index":
                    len(parents),

                "page":
                    page,

                "section":
                    section,

                "text":
                    current.strip()
            }

            parents.append(parent)

            current = paragraph

        else:

            current = candidate


    if current.strip():

        parent_id = id_factory("parent")

        parents.append(
            {
                "document_id":
                    document_id,

                "document_name":
                    document_name,

                "chunk_id":
                    parent_id,

                "parent_id":
                    None,

                "chunk_type":
                    "parent",

                "chunk_index":
                    len(parents),

                "page":
                    page,

                "section":
                    section,

                "text":
                    current.strip()
            }
        )


    # --------------------------------------------------------
    # CHILDREN
    # --------------------------------------------------------

    all_children = []

    for parent in parents:

        child_metadata = {
            "document_id":
                document_id,

            "document_name":
                document_name,

            "parent_id":
                parent["chunk_id"],

            "page":
                page,

            "section":
                section
        }

        children = create_child_chunks(
            parent["text"],
            child_metadata,
            id_factory=id_factory,
        )

        all_children.extend(
            children
        )


    return parents, all_children


# ============================================================
# SAYFAYI BASLIK SEGMENTLERINE AYIR
# ============================================================

def _icerik_uzunlugu(satirlar):
    """Baslik olmayan satirlarin toplam karakter sayisi."""

    return sum(
        len(line.strip())
        for line in satirlar
        if line.strip() and not is_heading(line)
    )


def split_sections(lines, baslangic_bolumu):
    """Satirlari (bolum_adi, satirlar) segmentlerine ayirir.

    ONCEKI HAL (C5 hatasi):
    Sayfadaki tum satirlar tek geciste taranip local_section
    her baslikta guncelleniyordu, ama chunk'lama DONGU BITTIKTEN
    SONRA tek parca halinde yapiliyordu. Sonuc: sayfanin en
    basindaki paragraf, sayfanin en SONUNDAKI basligin adini
    tasiyordu.

    Gercek ornek (dataset.jsonl q0001):
        beklenen_bolum = "PARA ILE SATILMAZ."
    ...bir hukuk metni parcasi icin.

    Baslik satiri segmentin metninde DE tutuluyor (C6): eskiden
    `continue` ile atlanip tamamen siliniyordu, yani "SOZLESMENIN
    FESHI" ifadesi hicbir chunk govdesinde gecmiyordu.

    ------------------------------------------------------------
    ICERIKSIZ BASLIK BIRLESTIRME
    ------------------------------------------------------------
    Ilk C5 surumu her basligi kosulsuz yeni segment yapiyordu.
    Ardisik basliklarda (alt bolum listeleri, icindekiler benzeri
    bloklar) bu, SADECE BASLIKTAN OLUSAN chunk'lar uretiyordu:

        section='5. Normatiflik'   text='5. Normatiflik'   (14 karakter)
        section='6. Genellik'      text='6. Genellik'      (11 karakter)

    Bunlar index'i kirletiyor ve "madde 5" gibi sorgularda
    ARTICLE_BOOST ile yukari cikip gercek icerigi bastiriyor.

    Cozum: bir segmentte baslik disinda SEGMENT_MIN_ICERIK
    karakterden az metin varsa segment yayinlanmaz; satirlari
    bir sonraki segmente TASINIR. Hicbir satir atilmaz, sadece
    icerikli bir komsuya baglanir.

    Doner: [(bolum_adi, [satir, ...]), ...]
    """

    segmentler = []

    bolum = baslangic_bolumu

    tampon = []

    # Icerigi yetersiz oldugu icin ileri tasinan satirlar
    bekleyen = []

    # tampon kendi basligiyla mi basladi?
    tampon_baslikli = False

    for line in lines:

        if is_heading(line):

            dolu = any(satir.strip() for satir in tampon)

            # Ileri tasima SADECE kendi basligi olan segmentler
            # icin gecerli. Sayfanin basindaki basliksiz metin
            # ONCEKI bolume ait; ileri tasinirsa bir sonraki
            # basligin altina yanlis etiketle yazilir.
            yeterli = (
                _icerik_uzunlugu(tampon) >= SEGMENT_MIN_ICERIK
                or (dolu and not tampon_baslikli)
            )

            if yeterli:

                segmentler.append((bolum, bekleyen + tampon))

                bekleyen = []

            else:

                # Bu segmentte anlamli icerik yok. Satirlari at
                # DEGIL, bir sonraki segmente tasi.
                bekleyen = bekleyen + tampon

            bolum = normalize_heading(line)

            # C6: basligi metinde tut
            tampon = [line]

            tampon_baslikli = True

            continue

        tampon.append(line)

    # Son segment: icerigi yetersiz olsa bile atilamaz,
    # tasinacak bir sonraki segment yok.
    if bekleyen or [x for x in tampon if x.strip()]:
        segmentler.append((bolum, bekleyen + tampon))

    return segmentler


# ============================================================
# FULL DOCUMENT CHUNKING
# ============================================================

def aware_chunk_document(
    pages,
    document_id,
    document_name,
    id_seed=None,
):
    """id_seed: verilirse chunk_id'ler deterministik olur
    (bkz. make_id_factory). Verilmezse eski uuid4 davranisi."""

    id_factory = make_id_factory(id_seed)

    all_parents = []

    all_children = []

    current_section = "Document"


    for page_data in pages:

        page = page_data["page"]

        text = clean_text(
            page_data["text"]
        )

        if not text:
            continue


        # ----------------------------------------------------
        # Sayfayi baslik segmentlerine ayir (C5)
        # ----------------------------------------------------

        segmentler = split_sections(
            text.split("\n"),
            current_section,
        )


        for bolum, satirlar in segmentler:

            content = "\n".join(satirlar).strip()

            if not content:
                continue

            parents, children = create_parent_chunks(

                content,

                document_id,

                document_name,

                page,

                bolum,

                id_factory=id_factory,
            )

            all_parents.extend(
                parents
            )

            all_children.extend(
                children
            )

            # Bir sonraki sayfa bu bolumun devami olabilir
            current_section = bolum


    return {
        "parents": all_parents,
        "children": all_children
    }
