import os

from sentence_transformers import SentenceTransformer
from app.opensearch.client import (
    get_client,
    OPENSEARCH_INDEX
)
from app.reranker import rerank


MODEL_NAME = os.getenv(
    "MURSIT_MODEL",
    "newmindai/Mursit-Large"
)

DEVICE = os.getenv(
    "MURSIT_DEVICE",
    "cuda"
)


# ============================================================
# MURSIT
# ============================================================

embedding_model = SentenceTransformer(

    MODEL_NAME,

    token=os.environ["HF_TOKEN"],

    device=DEVICE
)


# ============================================================
# RETRIEVAL
# ============================================================

def retrieve(
    query: str,
    top_k: int = 5,
    candidate_k: int = 20
):

    client = get_client()


    # ========================================================
    # 1. QUERY EMBEDDING
    # ========================================================

    query_embedding = (
        embedding_model.encode(

            query,

            normalize_embeddings=True,

            convert_to_numpy=True
        )
    )


    # ========================================================
    # 2. CHILD VECTOR SEARCH
    # ========================================================

    search_body = {

        "size": candidate_k,

        "_source": [

            "document_id",
            "document_name",
            "chunk_id",
            "parent_id",
            "chunk_type",
            "text",
            "page",
            "section",
            "chunk_index"

        ],

        "query": {

            "bool": {

                "must": [

                    {
                        "knn": {

                            "embedding": {

                                "vector":
                                    query_embedding.tolist(),

                                "k":
                                    candidate_k

                            }

                        }

                    }

                ],

                "filter": [

                    {
                        "term": {

                            "chunk_type":
                                "child"

                        }

                    }

                ]

            }

        }

    }


    response = client.search(

        index=OPENSEARCH_INDEX,

        body=search_body

    )


    child_hits = response["hits"]["hits"]
    child_hits = rerank(
    query=query,
    hits=child_hits,
    top_k=top_k
)


    # ========================================================
    # 3. PARENT IDS
    # ========================================================

    parent_ids = []

    for hit in child_hits:

        source = hit["_source"]

        parent_id = source.get(
            "parent_id"
        )

        if (

            parent_id

            and

            parent_id not in parent_ids

        ):

            parent_ids.append(
                parent_id
            )


    # ========================================================
    # 4. GET PARENTS
    # ========================================================

    parents = []


    if parent_ids:

        parent_query = {

            "size":
                len(parent_ids),

            "_source": [

                "document_id",
                "document_name",
                "chunk_id",
                "parent_id",
                "chunk_type",
                "text",
                "page",
                "section",
                "chunk_index"

            ],

            "query": {

                "bool": {

                    "filter": [

                        {

                            "terms": {

                                "chunk_id":
                                    parent_ids

                            }

                        }

                    ]

                }

            }

        }


        parent_response = client.search(

            index=OPENSEARCH_INDEX,

            body=parent_query

        )


        parents = [

            hit["_source"]

            for hit in
            parent_response["hits"]["hits"]

        ]


    # ========================================================
    # 5. RETURN
    # ========================================================

    return {

        "children":
            child_hits,

        "parents":
            parents

    }