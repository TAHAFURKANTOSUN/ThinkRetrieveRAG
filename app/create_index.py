"""
OpenSearch index'ini olusturur.

Kullanim:

    python -m app.create_index            # index yoksa olusturur
    python -m app.create_index --force    # VARSA SILIP yeniden olusturur

--force olmadan mevcut index'e dokunmaz. Eski surum kosulsuz
siliyordu; yanlislikla import etmek tum veriyi ucuruyordu.
"""

import os
import sys

from dotenv import load_dotenv


load_dotenv()


from app.opensearch.client import (
    get_client,
    OPENSEARCH_INDEX
)


# ============================================================
# DIMENSION
# ============================================================
# newmindai/Mursit-Large icin 1024.
# Yanlis deger verirsen knn_vector mapping'i bozulur ve
# index'leme sirasinda "dimension mismatch" alirsin.

DIMENSION = int(
    os.getenv("MURSIT_DIMENSION", "1024")
)


FORCE = "--force" in sys.argv


client = get_client()


# ============================================================
# EXISTING INDEX
# ============================================================

if client.indices.exists(index=OPENSEARCH_INDEX):

    if not FORCE:

        raise SystemExit(
            f"'{OPENSEARCH_INDEX}' index'i zaten var.\n"
            "Icindeki TUM veriyi silip yeniden olusturmak icin:\n"
            "    python -m app.create_index --force"
        )

    print(
        f"Deleting existing index: {OPENSEARCH_INDEX}"
    )

    client.indices.delete(
        index=OPENSEARCH_INDEX
    )


# ============================================================
# INDEX SETTINGS
# ============================================================

index_body = {

    "settings": {

        "index": {

            "knn": True,

            # HNSW arama genisligi; recall'i artirir
            "knn.algo_param.ef_search": 100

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

            "file_type": {
                "type": "keyword"
            },

            "file_size": {
                "type": "long"
            },


            # ------------------------------------------------
            # VECTOR
            # ------------------------------------------------
            # mursit.py normalize_embeddings=True kullaniyor,
            # dolayisiyla dogru metrik kosinus. Varsayilan l2
            # normalize vektorlerde ayni sirayi veriyor ama
            # normalizasyonu kapattigin gun sessizce bozulur.

            "embedding": {

                "type": "knn_vector",

                "dimension": DIMENSION,

                "method": {

                    "name": "hnsw",

                    "space_type": "cosinesimil",

                    "engine": "lucene",

                    "parameters": {
                        "ef_construction": 128,
                        "m": 16
                    }

                }

            }

        }
    }
}


# ============================================================
# CREATE
# ============================================================

response = client.indices.create(
    index=OPENSEARCH_INDEX,
    body=index_body
)


print(response)
print()
print("Index created:", OPENSEARCH_INDEX)
print("Embedding dimension:", DIMENSION)
print("Space type:", "cosinesimil")
