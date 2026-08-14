import os
import requests


RERANKER_URL = os.environ["RERANKER_URL"]


def rerank(
    query: str,
    hits: list,
    top_k: int = 5
):

    if not hits:
        return []


    documents = []

    for hit in hits:

        text = hit["_source"].get(
            "text",
            ""
        )

        documents.append(text)


    response = requests.post(

        RERANKER_URL,

        json={

            "query": query,

            "documents": documents,

            "top_k": top_k

        },

        timeout=120

    )


    response.raise_for_status()

    data = response.json()


    ranked_hits = []


    for result in data["results"]:

        original_index = result["index"]

        hit = dict(
            hits[original_index]
        )

        hit["_rerank_score"] = (
            result["score"]
        )

        ranked_hits.append(hit)


    return ranked_hits
