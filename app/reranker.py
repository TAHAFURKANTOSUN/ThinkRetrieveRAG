import os

from sentence_transformers import CrossEncoder


MODEL_NAME = os.getenv(
    "RERANKER_MODEL",
    "BAAI/bge-reranker-v2-m3"
)

DEVICE = os.getenv(
    "RERANKER_DEVICE",
    "cuda"
)


print(f"Loading reranker: {MODEL_NAME}")

reranker = CrossEncoder(
    MODEL_NAME,
    device=DEVICE,
    max_length=512
)

print("Reranker loaded.")


def rerank(
    query: str,
    hits: list,
    top_k: int = 5
):

    if not hits:
        return []

    pairs = []

    for hit in hits:

        text = hit["_source"].get(
            "text",
            ""
        )

        pairs.append([
            query,
            text
        ])

    scores = reranker.predict(
        pairs,
        convert_to_numpy=True
    )

    ranked = []

    for hit, score in zip(
        hits,
        scores
    ):

        hit = dict(hit)

        hit["_rerank_score"] = float(score)

        ranked.append(hit)

    ranked.sort(
        key=lambda x: x["_rerank_score"],
        reverse=True
    )

    return ranked[:top_k]