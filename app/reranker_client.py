"""
Reranker client.

Kaggle'daki FastAPI (:8000) /rerank endpoint'ini ngrok tunnel'i
uzerinden cagirir. O endpoint istegi 127.0.0.1:8001'deki
bge-reranker-v2-m3 servisine proxy'ler.

Tasarim karari:
Reranker cokerse retrieval komple durmasin. Rerank basarisiz
olursa vektor arama sirasi (OpenSearch skoru) ile devam edilir.
"""

import os

import requests

from dotenv import load_dotenv


load_dotenv()


RERANKER_URL = os.getenv("RERANKER_URL", "").strip().rstrip("/")

RERANKER_API_KEY = os.getenv("RERANKER_API_KEY", "").strip()

RERANKER_TIMEOUT = float(
    os.getenv("RERANKER_TIMEOUT", "120")
)


_session = requests.Session()

_session.headers.update({
    "Content-Type": "application/json",
    "User-Agent": "rag-system/1.0",
    # ngrok free plan tarayici uyari sayfasini atlar
    "ngrok-skip-browser-warning": "true",
})


def _headers():

    headers = {}

    if RERANKER_API_KEY:
        headers["Authorization"] = f"Bearer {RERANKER_API_KEY}"

    return headers


def rerank(
    query: str,
    hits: list,
    top_k: int = 5
):

    if not hits:
        return []

    if not RERANKER_URL:

        print(
            "UYARI: RERANKER_URL tanimli degil. "
            "Rerank atlaniyor, vektor sirasi kullaniliyor."
        )

        return hits[:top_k]


    documents = [
        hit["_source"].get("text", "")
        for hit in hits
    ]


    try:

        response = _session.post(

            RERANKER_URL,

            headers=_headers(),

            json={
                "query": query,
                "documents": documents,
                "top_k": top_k,
            },

            timeout=RERANKER_TIMEOUT,
        )

        if response.status_code == 401:

            raise RuntimeError(
                "Reranker 401. RERANKER_API_KEY, Kaggle'daki "
                "T1_API_KEY ile ayni olmali."
            )

        if response.status_code == 404:

            raise RuntimeError(
                "Reranker 404. ngrok tuneli kapali olabilir "
                "(ERR_NGROK_3200) veya RERANKER_URL sonunda "
                "/rerank eksik."
            )

        response.raise_for_status()

        data = response.json()

    except (requests.RequestException, RuntimeError, ValueError) as exc:

        print(
            "Reranker hatasi, vektor sirasi kullaniliyor:",
            repr(exc)
        )

        return hits[:top_k]


    ranked_hits = []

    for result in data.get("results", []):

        original_index = result.get("index")

        if (
            not isinstance(original_index, int)
            or not 0 <= original_index < len(hits)
        ):
            continue

        hit = dict(hits[original_index])

        hit["_rerank_score"] = result.get("score")

        ranked_hits.append(hit)


    if not ranked_hits:

        print(
            "UYARI: Reranker bos sonuc dondu, "
            "vektor sirasi kullaniliyor."
        )

        return hits[:top_k]


    return ranked_hits
