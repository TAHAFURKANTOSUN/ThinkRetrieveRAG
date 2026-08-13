import os

from opensearchpy import OpenSearch


INDEX_NAME = "rag_documents"

DIMENSION = int(
    os.environ["MURSIT_DIMENSION"]
)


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
# DELETE OLD INDEX
# ============================================================

if client.indices.exists(index=INDEX_NAME):

    print(
        f"Deleting existing index: {INDEX_NAME}"
    )

    client.indices.delete(
        index=INDEX_NAME
    )


# ============================================================
# INDEX SETTINGS
# ============================================================

index_body = {

    "settings": {

        "index": {

            "knn": True

        }
    },


    "mappings": {

        "properties": {

            # ------------------------------------------------
            # DOCUMENT
            # ------------------------------------------------

            "document_id": {
                "type": "keyword"
            },

            "document_name": {
                "type": "keyword"
            },


            # ------------------------------------------------
            # CHUNK RELATION
            # ------------------------------------------------

            "chunk_id": {
                "type": "keyword"
            },

            "parent_id": {
                "type": "keyword"
            },

            "chunk_type": {
                "type": "keyword"
            },


            # ------------------------------------------------
            # CONTENT
            # ------------------------------------------------

            "text": {
                "type": "text"
            },


            # ------------------------------------------------
            # METADATA
            # ------------------------------------------------

            "page": {
                "type": "integer"
            },

            "section": {
                "type": "keyword"
            },

            "chunk_index": {
                "type": "integer"
            },


            # ------------------------------------------------
            # VECTOR
            # ------------------------------------------------

            "embedding": {

                "type": "knn_vector",

                "dimension": DIMENSION

            }

        }
    }
}


# ============================================================
# CREATE
# ============================================================

response = client.indices.create(
    index=INDEX_NAME,
    body=index_body
)


print(response)
print()
print("Index created:", INDEX_NAME)
print("Embedding dimension:", DIMENSION)