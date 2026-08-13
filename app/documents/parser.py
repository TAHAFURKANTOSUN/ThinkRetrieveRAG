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


def extract_text(path: str):

    text = Path(path).read_text(
        encoding="utf-8",
        errors="ignore"
    )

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