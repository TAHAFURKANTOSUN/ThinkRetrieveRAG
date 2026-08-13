import os

from opensearchpy import OpenSearch

from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv
load_dotenv()


MODEL_NAME = "newmindai/Mursit-Large"

INDEX_NAME = "rag_documents"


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


model = SentenceTransformer(
    MODEL_NAME,

    token=os.environ["HF_TOKEN"],

    device="cuda"
)


query = "Parent child retrieval nasıl çalışır?"


# ============================================================
# QUERY EMBEDDING
# ============================================================

query_embedding = model.encode(
    query,

    normalize_embeddings=True,

    convert_to_numpy=True
)


# ============================================================
# KNN SEARCH
# ============================================================

search_body = {

    "size": 5,

    "query": {

        "bool": {

            "filter": [

                {
                    "term": {
                        "chunk_type": "child"
                    }
                }

            ],

            "must": [

                {

                    "knn": {

                        "embedding": {

                            "vector":
                                query_embedding.tolist(),

                            "k": 5

                        }

                    }

                }

            ]

        }

    }

}


response = client.search(
    index=INDEX_NAME,
    body=search_body
)


# ============================================================
# RESULTS
# ============================================================

print()
print("=" * 60)
print("SEARCH RESULTS")
print("=" * 60)


for hit in response["hits"]["hits"]:

    source = hit["_source"]

    print()
    print("Score:", hit["_score"])

    print(
        "Chunk:",
        source["chunk_id"]
    )

    print(
        "Parent:",
        source["parent_id"]
    )

    print(
        "Text:",
        source["text"]
    )