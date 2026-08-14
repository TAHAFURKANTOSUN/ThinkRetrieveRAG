import os
from app.embeddings.mursit import (
    get_mursit
)
from app.opensearch.client import (
    get_client,
    OPENSEARCH_INDEX
)
from app.reranker_client import rerank




# ============================================================
# MURSIT
# ============================================================




# ============================================================
# RETRIEVAL
# ============================================================

def retrieve(
    query: str,
    top_k: int = 5,
    candidate_k: int = 20
):

    client = get_client()
    embedding_model = get_mursit()


    # ========================================================
    # 1. QUERY EMBEDDING
    # ========================================================

    query_embedding = embedding_model.encode(
    query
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

    # top_k artik cagirandan geliyor (eskiden sabit 5 idi)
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


        # ====================================================
        # ONEMLI: "terms" bir filter, tum dokumanlar ayni
        # constant score aliyor -> donus sirasi rastgele.
        # Rerank sirasini korumak icin parent_ids sirasina
        # gore yeniden diziyoruz. Aksi halde build_context()
        # [KAYNAK 1]'i en alakali parent'a vermiyor.
        # ====================================================

        by_chunk_id = {

            hit["_source"]["chunk_id"]: hit["_source"]

            for hit in
            parent_response["hits"]["hits"]

            if hit["_source"].get("chunk_id")

        }


        parents = [

            by_chunk_id[parent_id]

            for parent_id in parent_ids

            if parent_id in by_chunk_id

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