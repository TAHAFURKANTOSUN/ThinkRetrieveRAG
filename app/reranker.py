"""
Lokal (in-process) reranker.

NOT: Normal akis bunu KULLANMIYOR. app/retrieval.py uzaktaki
Kaggle reranker'ini app/reranker_client.py uzerinden cagiriyor.

Bu modul, Kaggle olmadan lokal calismak istedigin durumlar icin
duruyor. Kullanmak istersen retrieval.py'deki importu degistir:

    # from app.reranker_client import rerank
    from app.reranker import rerank

Model artik import aninda degil, ilk rerank() cagrisinda
yukleniyor; boylece dosyayi yanlislikla import etmek ~2 GB
indirme ve CUDA zorunlulugu tetiklemiyor.
"""

import os


MODEL_NAME = os.getenv(
    "RERANKER_MODEL",
    "BAAI/bge-reranker-v2-m3"
)

DEVICE = os.getenv(
    "RERANKER_DEVICE",
    "cuda"
)


_reranker = None


def get_reranker():

    global _reranker

    if _reranker is None:

        from sentence_transformers import CrossEncoder

        print(f"Loading reranker: {MODEL_NAME} on {DEVICE}")

        # ONEMLI: CrossEncoder'a token= GECIRME.
        # SentenceTransformer'in aksine CrossEncoder.__init__
        # 'token' kabul etmiyor:
        #   TypeError: unexpected keyword argument 'token'
        # Gerek de yok - huggingface_hub HF_TOKEN environment
        # degiskenini kendiliginden okuyor.
        _reranker = CrossEncoder(
            MODEL_NAME,
            device=DEVICE,
            max_length=512
        )

        print("Reranker loaded.")

    return _reranker


def rerank(
    query: str,
    hits: list,
    top_k: int = 5
):

    if not hits:
        return []

    model = get_reranker()

    pairs = [
        [query, hit["_source"].get("text", "")]
        for hit in hits
    ]

    scores = model.predict(
        pairs,
        convert_to_numpy=True,
        show_progress_bar=False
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
