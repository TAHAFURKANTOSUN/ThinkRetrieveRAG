import os
import uuid

from pathlib import Path

from .parser import extract_document

from app.chunking.aware import (
    aware_chunk_document
)

from app.embeddings.mursit import (
    get_mursit
)

from app.opensearch.documents import (
    bulk_index_documents,
    refresh_index
)


UPLOAD_DIR = os.getenv(
    "UPLOAD_DIR",
    "uploads"
)


class DocumentService:

    def __init__(self):

        Path(
            UPLOAD_DIR
        ).mkdir(
            parents=True,
            exist_ok=True
        )

        self.embedding_model = get_mursit()

    def process_document(
        self,
        file_path: str,
        original_name: str,
        file_size: int
    ):

        document_id = (
            str(uuid.uuid4())
        )


        # ====================================================
        # 1. TEXT EXTRACTION
        # ====================================================

        print(
            f"[{document_id}] Extracting text..."
        )

        pages = extract_document(
            file_path
        )


        if not pages:

            raise ValueError(
                "Belgeden metin çıkarılamadı."
            )


        # ====================================================
        # 2. AWARE CHUNKING
        # ====================================================

        print(
            f"[{document_id}] Chunking..."
        )

        chunks = aware_chunk_document(

            pages,

            document_id,

            original_name
        )


        parents = chunks["parents"]

        children = chunks["children"]


        if not children:

            raise ValueError(
                "Belgeden child chunk oluşturulamadı."
            )


        print(
            f"[{document_id}] "
            f"Parents: {len(parents)}, "
            f"Children: {len(children)}"
        )


        file_type = (
            Path(
                original_name
            ).suffix.lower()
        )


        # ====================================================
        # 3. PARENT INDEXING (bulk)
        # ====================================================

        for parent in parents:

            parent["file_type"] = file_type

            parent["file_size"] = file_size


        bulk_index_documents(parents)


        # ====================================================
        # 4. CHILD EMBEDDING
        # ====================================================

        child_texts = [

            child["text"]

            for child in children

        ]


        print(
            f"[{document_id}] "
            "Creating embeddings..."
        )


        embeddings = (
            self.embedding_model.encode(
                child_texts
            )
        )


        # ====================================================
        # 5. CHILD INDEXING (bulk)
        # ====================================================

        for child in children:

            child["file_type"] = file_type

            child["file_size"] = file_size


        bulk_index_documents(
            children,
            list(embeddings)
        )


        # ====================================================
        # 6. REFRESH
        # ====================================================
        # Bu olmadan yeni yuklenen belge birkac saniye
        # aranamiyor; kullanici hemen soru sorunca
        # "yeterli bilgi bulunamadi" cevabi geliyor.

        refresh_index()


        print(
            f"[{document_id}] "
            "Indexing complete."
        )


        return {

            "document_id":
                document_id,

            "document_name":
                original_name,

            "parents":
                len(parents),

            "children":
                len(children),

            "pages":
                len(pages)
        }