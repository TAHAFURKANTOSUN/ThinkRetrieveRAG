import os
import uuid

from pathlib import Path

from .parser import extract_document

from app.chunking.aware import (
    aware_chunk_document
)

from app.embeddings.mursit import (
    MursitEmbedding
)

from app.opensearch.documents import (
    index_document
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

        self.embedding_model = (
            MursitEmbedding()
        )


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


        # ====================================================
        # 3. PARENT INDEXING
        # ====================================================

        for parent in parents:

            parent["file_type"] = (
                Path(
                    original_name
                ).suffix.lower()
            )

            parent["file_size"] = (
                file_size
            )

            index_document(
                parent
            )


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
        # 5. CHILD INDEXING
        # ====================================================

        for child, embedding in zip(

            children,

            embeddings

        ):

            child["file_type"] = (
                Path(
                    original_name
                ).suffix.lower()
            )

            child["file_size"] = (
                file_size
            )

            index_document(

                child,

                embedding
            )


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