from opensearchpy import OpenSearch

import os

from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv


# ============================================================
# CONFIG
# ============================================================

MODEL_NAME = "newmindai/Mursit-Large"

INDEX_NAME = "rag_documents"


# ============================================================
# CLIENT
# ============================================================

client = OpenSearch(
    hosts=[
        {
            "host": "localhost",
            "port": 9200
        }
    ],

    use_ssl=False,

    verify_certs=False,

    ssl_show_warn=False
)


# ============================================================
# MODEL
# ============================================================
load_dotenv()

model = SentenceTransformer(
    MODEL_NAME,

    token=os.getenv("HF_TOKEN"),

    device="cuda"
)


# ============================================================
# TEST DATA
# ============================================================

parents = [

    {
        "document_id": "doc_001",

        "document_name":
            "RAG Test Dokümanı",

        "chunk_id":
            "parent_001",

        "parent_id":
            None,

        "chunk_type":
            "parent",

        "text":
            """
            Retrieval-Augmented Generation sistemlerinde
            retrieval aşaması büyük önem taşır.

            Sistem önce kullanıcı sorgusunu embedding
            vektörüne dönüştürür ve ilgili doküman parçalarını
            arar.
            """,

        "page": 1,

        "section":
            "RAG",

        "chunk_index": 0
    },


    {
        "document_id": "doc_001",

        "document_name":
            "RAG Test Dokümanı",

        "chunk_id":
            "parent_002",

        "parent_id":
            None,

        "chunk_type":
            "parent",

        "text":
            """
            Parent-child retrieval yönteminde arama küçük
            child chunk'lar üzerinde gerçekleştirilir.

            Ancak sonuç olarak child chunk'ın bağlı olduğu
            daha geniş parent context alınabilir.
            """,

        "page": 2,

        "section":
            "Parent Child Retrieval",

        "chunk_index": 1
    }
]


children = [

    {
        "document_id": "doc_001",

        "document_name":
            "RAG Test Dokümanı",

        "chunk_id":
            "child_001",

        "parent_id":
            "parent_001",

        "chunk_type":
            "child",

        "text":
            "RAG sistemleri kullanıcı sorgusunu embedding vektörüne dönüştürür.",

        "page": 1,

        "section":
            "RAG",

        "chunk_index": 0
    },


    {
        "document_id": "doc_001",

        "document_name":
            "RAG Test Dokümanı",

        "chunk_id":
            "child_002",

        "parent_id":
            "parent_002",

        "chunk_type":
            "child",

        "text":
            "Parent-child retrieval aramayı küçük child chunk'lar üzerinde gerçekleştirir.",

        "page": 2,

        "section":
            "Parent Child Retrieval",

        "chunk_index": 1
    },


    {
        "document_id": "doc_001",

        "document_name":
            "RAG Test Dokümanı",

        "chunk_id":
            "child_003",

        "parent_id":
            "parent_002",

        "chunk_type":
            "child",

        "text":
            "İlgili child bulunduğunda bağlı olduğu parent context alınabilir.",

        "page": 2,

        "section":
            "Parent Child Retrieval",

        "chunk_index": 2
    }
]


# ============================================================
# EMBEDDINGS
# ============================================================

child_texts = [
    x["text"]
    for x in children
]


embeddings = model.encode(

    child_texts,

    normalize_embeddings=True,

    convert_to_numpy=True
)


# ============================================================
# INDEX PARENTS
# ============================================================

for parent in parents:

    client.index(
        index=INDEX_NAME,
        id=parent["chunk_id"],
        body=parent
    )


# ============================================================
# INDEX CHILDREN
# ============================================================

for child, embedding in zip(
    children,
    embeddings
):

    child["embedding"] = embedding.tolist()

    client.index(
        index=INDEX_NAME,
        id=child["chunk_id"],
        body=child
    )


client.indices.refresh(
    index=INDEX_NAME
)


print("Test documents indexed.")

print(
    "Document count:",
    client.count(
        index=INDEX_NAME
    )["count"]
)