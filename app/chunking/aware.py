import re
import uuid


# ============================================================
# CONFIG
# ============================================================

PARENT_MAX_CHARS = 3500
CHILD_MAX_CHARS = 900

CHILD_MIN_CHARS = 150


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

    # Numaralı başlık:
    #   1. Giriş
    #   1.1 Özel Hukukun Tanımı
    #   2.3.1 Alt Başlık
    #
    # Sayidan SONRA harf gelmesi sart. Aksi halde "1 / 5",
    # "3 - 7" gibi sayfa gostergeleri de baslik sayiliyordu.

    numara = re.match(r"^\d+(\.\d+)*[\.\)]?\s+", line)

    if numara:

        kalan = line[numara.end():]

        if sum(1 for ch in kalan if ch.isalpha()) >= 2:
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

def split_paragraphs(text):

    blocks = re.split(
        r"\n\s*\n",
        text
    )

    return [
        block.strip()
        for block in blocks
        if block.strip()
    ]


# ============================================================
# CHILD CHUNKING
# ============================================================

def create_child_chunks(
    text: str,
    metadata: dict
):

    paragraphs = split_paragraphs(text)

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

            current = candidate


    if current.strip():

        children.append(
            current.strip()
        )


    result = []

    for index, child_text in enumerate(
        children
    ):

        result.append(
            {
                **metadata,

                "chunk_id":
                    f"child_{uuid.uuid4().hex}",

                "parent_id":
                    metadata["parent_id"],

                "chunk_type":
                    "child",

                "chunk_index":
                    index,

                "text":
                    child_text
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
    section: str
):

    paragraphs = split_paragraphs(
        page_text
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

            parent_id = (
                f"parent_{uuid.uuid4().hex}"
            )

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

        parent_id = (
            f"parent_{uuid.uuid4().hex}"
        )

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
            child_metadata
        )

        all_children.extend(
            children
        )


    return parents, all_children


# ============================================================
# FULL DOCUMENT CHUNKING
# ============================================================

def aware_chunk_document(
    pages,
    document_id,
    document_name
):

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
        # Detect sections
        # ----------------------------------------------------

        lines = text.split("\n")

        section_text = []
        local_section = current_section


        for line in lines:

            if is_heading(line):

                local_section = normalize_heading(
                    line
                )

                continue

            section_text.append(line)


        content = "\n".join(
            section_text
        ).strip()


        if not content:
            continue


        parents, children = create_parent_chunks(

            content,

            document_id,

            document_name,

            page,

            local_section
        )


        all_parents.extend(
            parents
        )

        all_children.extend(
            children
        )

        current_section = local_section


    return {
        "parents": all_parents,
        "children": all_children
    }