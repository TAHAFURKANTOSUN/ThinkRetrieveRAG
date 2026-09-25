from pathlib import Path

import fitz
from docx import Document


SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".txt",
    ".md"
}


def extract_pdf(path: str):

    pages = []

    document = fitz.open(path)

    try:

        for page_number, page in enumerate(
            document,
            start=1
        ):

            text = page.get_text("text")

            text = text.strip()

            if not text:
                continue

            pages.append(
                {
                    "page": page_number,
                    "text": text
                }
            )

    finally:

        document.close()

    return pages


def extract_docx(path: str):

    document = Document(path)

    paragraphs = []

    for paragraph in document.paragraphs:

        text = paragraph.text.strip()

        if text:

            paragraphs.append(text)

    return [
        {
            "page": 1,
            "text": "\n".join(paragraphs)
        }
    ]


def decode_text(raw: bytes) -> str:
    """TXT/MD baytlarini metne cevirir.

    Eskiden errors="ignore" ile UTF-8 okunuyordu: Windows-1254
    ile kaydedilmis Turkce bir dosyada "Sirket iscisi" icindeki
    s/g/i harfleri SESSIZCE siliniyordu ("irket iisi").
    Sira: BOM'lu/BOM'suz UTF-8 (katı) -> cp1254 -> latin-1.
    """

    for encoding in ("utf-8-sig", "cp1254"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue

    # latin-1 her bayti cozer; buraya pratikte dusulmez
    return raw.decode("latin-1")


def extract_text(path: str):

    text = decode_text(Path(path).read_bytes())

    return [
        {
            "page": 1,
            "text": text
        }
    ]


def extract_document(path: str):

    extension = (
        Path(path)
        .suffix
        .lower()
    )

    if extension not in SUPPORTED_EXTENSIONS:

        raise ValueError(
            f"Desteklenmeyen dosya türü: {extension}"
        )

    if extension == ".pdf":

        return extract_pdf(path)

    if extension == ".docx":

        return extract_docx(path)

    return extract_text(path)