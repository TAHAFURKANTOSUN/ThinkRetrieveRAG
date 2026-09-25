"""
Reranker client.

Kaggle'daki FastAPI (:8000) /rerank endpoint'ini ngrok tunnel'i
uzerinden cagirir. O endpoint istegi 127.0.0.1:8001'deki
bge-reranker-v2-m3 servisine proxy'ler.

Tasarim karari:
Reranker cokerse retrieval komple durmasin. Rerank basarisiz
olursa vektor arama sirasi (OpenSearch skoru) ile devam edilir.

DIKKAT - bu geri dusum SESSIZ OLMAMALI:
Uretimde "cokmemek" dogru davranis, ama benchmark'ta felaket.
Rerank zaman asimina ugradiginda dondurulen liste rerank
EDILMEMIS vektor sirasidir; olcum bunu bilmeden "hibrit sistem"
etiketiyle raporlarsa sonuclarin bilinmeyen bir yuzdesi baska
bir sistemi olcmus olur.

Olculen ornek (5 soruluk kosu):
    q0001  t_rerank=120.18   <- tam RERANKER_TIMEOUT
    q0002  t_rerank= 68.38
    q0003  t_rerank=  0.13   <- ayni kosu, ayni yapilandirma

Bu yuzden her cagri sonucunu `last_status` sozlugune yaziyor.
retrieval.py bunu okuyup timings'e tasiyor, bench_run.py da
her sonuc satirina yaziyor.
"""

import os
import time

import requests

from dotenv import load_dotenv


load_dotenv()


RERANKER_URL = os.getenv("RERANKER_URL", "").strip().rstrip("/")

RERANKER_API_KEY = os.getenv("RERANKER_API_KEY", "").strip()

RERANKER_TIMEOUT = float(
    os.getenv("RERANKER_TIMEOUT", "120")
)


# ============================================================
# SON CAGRI DURUMU  (C1 - sessiz bozulmayi gorunur kilar)
# ============================================================
# ok:
#   True  -> reranker gercekten calisti, sira rerank skorlarindan
#   False -> geri dusuldu, sira OpenSearch/RRF sirasi
#   None  -> rerank() bu istekte hic cagrilmadi (bilinmiyor)
#
# THREAD-LOCAL: uvicorn sync endpoint'leri threadpool'da paralel
# calistiriyor. Duz bir modul sozlugu iki eszamanli sohbette
# birbirinin bayragini eziyordu (A'nin rerank'i timeout, B'nin
# retrieve()'i A'nin False'unu okuyor). Her thread kendi
# kopyasini goruyor; arayuz (.get / .update / ["ok"]) ayni.

import threading

_DEFAULT = {"ok": None, "reason": None, "elapsed": None}


class _ThreadLocalStatus(threading.local):

    def __init__(self):
        self._d = dict(_DEFAULT)

    def get(self, key, default=None):
        return self._d.get(key, default)

    def update(self, mapping):
        self._d.update(mapping)

    def clear(self):
        self._d = dict(_DEFAULT)

    def __getitem__(self, key):
        return self._d[key]

    def __setitem__(self, key, value):
        self._d[key] = value

    def __iter__(self):
        return iter(self._d)

    def __len__(self):
        return len(self._d)

    def keys(self):
        return self._d.keys()

    def items(self):
        return self._d.items()

    def __repr__(self):
        return repr(self._d)


last_status = _ThreadLocalStatus()


def reset_status():
    """Her retrieve() basinda cagrilir; bayat deger okunmasin."""

    last_status.clear()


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

    reset_status()

    if not hits:
        last_status["ok"] = True
        return []

    if not RERANKER_URL:

        print(
            "UYARI: RERANKER_URL tanimli degil. "
            "Rerank atlaniyor, vektor sirasi kullaniliyor."
        )

        last_status.update({"ok": False, "reason": "not_configured"})

        return hits[:top_k]


    documents = [
        hit["_source"].get("text", "")
        for hit in hits
    ]


    basladi = time.perf_counter()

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

        last_status.update({
            "ok": False,
            "reason": repr(exc)[:160],
            "elapsed": round(time.perf_counter() - basladi, 3),
        })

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

        last_status.update({
            "ok": False,
            "reason": "empty_results",
            "elapsed": round(time.perf_counter() - basladi, 3),
        })

        return hits[:top_k]


    last_status.update({
        "ok": True,
        "reason": None,
        "elapsed": round(time.perf_counter() - basladi, 3),
    })

    return ranked_hits
