"""
Hibrit retrieval: dense (kNN) + sparse (BM25) -> RRF -> rerank -> parent.

Akis:

    query
      |-- Mursit embedding --> OpenSearch kNN     (candidate_k)
      |-- ham metin        --> OpenSearch BM25    (bm25_candidate_k)
                                     |
                              RRF ile birlestir
                                     |
                              BGE Reranker (Kaggle)
                                     |
                              parent chunk'lar

Neden RRF (Reciprocal Rank Fusion):
kNN skoru 0-1 arasi, BM25 skoru sinirsiz. Dogrudan toplamak
bir tarafi ezer. RRF skorlari degil SIRALARI birlestirdigi
icin olcek sorunu olusmuyor:

    score(d) = w_vec / (k + rank_vec(d)) + w_bm25 / (k + rank_bm25(d))

Geri uyumluluk:
retrieve() imzasi ve donus sekli ("children"/"parents") aynen
korundu. HYBRID_ENABLED=false yapilirsa eski saf vector
davranisina doner. BM25 sorgusu hata verirse (ornegin index
eski mapping ile olusturulmussa) otomatik olarak vector-only'e
duser, sistem cokmez.
"""

import os
import re
import time

from dotenv import load_dotenv

from app.embeddings.mursit import (
    get_mursit
)
from app.opensearch.client import (
    get_client,
    OPENSEARCH_INDEX
)
from app import reranker_client
from app.reranker_client import rerank


load_dotenv()


# ============================================================
# CONFIG
# ============================================================

HYBRID_ENABLED = os.getenv(
    "HYBRID_ENABLED",
    "true"
).lower() in ("1", "true", "yes")


# RRF sabiti. Buyudukce ust siralarin avantaji azalir.
# Literaturdeki varsayilan 60.
RRF_K = int(
    os.getenv("RRF_K", "60")
)


VECTOR_WEIGHT = float(
    os.getenv("VECTOR_WEIGHT", "1.0")
)

BM25_WEIGHT = float(
    os.getenv("BM25_WEIGHT", "0.7")
)


# BM25 tarafindan kac aday cekilecek
BM25_CANDIDATE_K = int(
    os.getenv("BM25_CANDIDATE_K", "20")
)


# Madde/kanun numarasi tespit edilirse uygulanacak boost
ARTICLE_BOOST = float(
    os.getenv("ARTICLE_BOOST", "3.0")
)

SECTION_BOOST = float(
    os.getenv("SECTION_BOOST", "2.0")
)


# Rerank'e kac aday gonderilecek (fuzyon sonrasi)
RERANK_CANDIDATES = int(
    os.getenv("RERANK_CANDIDATES", "20")
)


# ============================================================
# ZAMANLAMA (benchmark icin)
# ============================================================
# retrieve() her cagrida bu sozlugu doldurur. API degismiyor;
# benchmark araclari asama sureleri icin buradan okuyor.
# Thread-safe degil - tek istekli olcum icin tasarlandi.
#
# Sureler disinda BOZULMA BAYRAKLARI da tasiniyor (C1):
#     rerank_ok  True/False/None   False -> sira rerank edilmemis
#     bm25_ok    True/False/None   False -> vector-only calisti
# None = o asama hic calistirilmadi ya da durum bilinmiyor.

last_timings = {}


SOURCE_FIELDS = [
    "document_id",
    "document_name",
    "chunk_id",
    "parent_id",
    "chunk_type",
    "text",
    "page",
    "section",
    "chunk_index",
]


# ============================================================
# MADDE / KANUN NUMARASI TESPITI
# ============================================================
# Hukuk sorularinin buyuk kismi "madde 5", "TCK 141",
# "6098 sayili kanun" gibi kaliplar iceriyor. Vector arama
# sayi eslestirmede zayif; bu kaliplari yakalayip BM25
# tarafinda boost uyguluyoruz.

_ARTICLE_PATTERNS = [
    # "madde 5", "madde 5/2", "md. 12", "m.5"
    re.compile(
        r"\b(?:madde|md\.?|m\.)\s*(\d+(?:\s*/\s*\d+)?)",
        re.IGNORECASE,
    ),
    # "5. madde", "141. maddesi"
    re.compile(
        r"\b(\d+)\s*\.\s*madde",
        re.IGNORECASE,
    ),
    # "TCK 141", "TMK 6", "TBK 27", "HMK 119"
    re.compile(
        r"\b([A-ZÇĞİÖŞÜ]{2,5})\s*(?:m\.?|madde)?\s*(\d+)",
    ),
    # "6098 sayili"
    re.compile(
        r"\b(\d{3,5})\s*say[iı]l[iı]",
        re.IGNORECASE,
    ),
]


def extract_article_terms(query: str):
    """Sorgudaki madde/kanun referanslarini cikarir.

    Doner: arama terimleri listesi (bos olabilir)
    """

    if not query:
        return []

    terms = []

    for pattern in _ARTICLE_PATTERNS:

        for match in pattern.finditer(query):

            for group in match.groups():

                if not group:
                    continue

                value = group.strip().replace(" ", "")

                if value and value not in terms:
                    terms.append(value)

    return terms


# ============================================================
# DENSE (kNN)
# ============================================================

def _vector_search(client, query_embedding, candidate_k):

    body = {

        "size": candidate_k,

        "_source": SOURCE_FIELDS,

        "query": {

            "bool": {

                "must": [
                    {
                        "knn": {
                            "embedding": {
                                "vector": query_embedding.tolist(),
                                "k": candidate_k,
                            }
                        }
                    }
                ],

                "filter": [
                    {"term": {"chunk_type": "child"}}
                ],

            }
        },
    }

    response = client.search(
        index=OPENSEARCH_INDEX,
        body=body,
    )

    return response["hits"]["hits"]


# ============================================================
# SPARSE (BM25)
# ============================================================

def build_bm25_body(query, candidate_k, article_terms=None):
    """BM25 sorgu govdesini kurar. Test edilebilir olsun diye ayri."""

    article_terms = article_terms or []

    should = [
        {
            "multi_match": {
                "query": query,
                "fields": [
                    "text",
                    f"section.text^{SECTION_BOOST}",
                    "document_name.text",
                ],
                "type": "best_fields",
                "operator": "or",
            }
        }
    ]

    # Madde numarasi varsa hem section hem text tarafinda boost
    for term in article_terms:

        should.append({
            "match_phrase": {
                "section.text": {
                    "query": term,
                    "boost": ARTICLE_BOOST,
                }
            }
        })

        should.append({
            "match_phrase": {
                "text": {
                    "query": term,
                    "boost": ARTICLE_BOOST / 2,
                }
            }
        })

    return {

        "size": candidate_k,

        "_source": SOURCE_FIELDS,

        "query": {

            "bool": {

                "should": should,

                "minimum_should_match": 1,

                "filter": [
                    {"term": {"chunk_type": "child"}}
                ],

            }
        },
    }


def _bm25_search(client, query, candidate_k, article_terms):

    response = client.search(
        index=OPENSEARCH_INDEX,
        body=build_bm25_body(query, candidate_k, article_terms),
    )

    return response["hits"]["hits"]


# ============================================================
# RRF FUZYONU
# ============================================================

def reciprocal_rank_fusion(
    ranked_lists,
    k=None,
    weights=None,
):
    """Birden fazla siralanmis hit listesini RRF ile birlestirir.

    ranked_lists : [[hit, ...], [hit, ...]]
    weights      : her listeye karsilik agirlik
    k            : RRF sabiti

    Doner: tek liste, _rrf_score ve _retrievers alanlari eklenmis.
    """

    k = RRF_K if k is None else k

    if weights is None:
        weights = [1.0] * len(ranked_lists)

    scores = {}
    payloads = {}

    for list_index, hits in enumerate(ranked_lists):

        weight = (
            weights[list_index]
            if list_index < len(weights)
            else 1.0
        )

        if weight <= 0:
            continue

        for rank, hit in enumerate(hits, start=1):

            source = hit.get("_source") or {}

            key = (
                source.get("chunk_id")
                or hit.get("_id")
            )

            if not key:
                continue

            scores[key] = scores.get(key, 0.0) + weight / (k + rank)

            if key not in payloads:
                payloads[key] = dict(hit)
                payloads[key]["_retrievers"] = []
                payloads[key]["_ranks"] = {}

            name = "vector" if list_index == 0 else "bm25"

            if name not in payloads[key]["_retrievers"]:
                payloads[key]["_retrievers"].append(name)

            payloads[key]["_ranks"][name] = rank

    fused = []

    for key, score in sorted(
        scores.items(),
        key=lambda item: item[1],
        reverse=True,
    ):

        hit = payloads[key]
        hit["_rrf_score"] = round(score, 6)

        fused.append(hit)

    return fused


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

    timings = {}
    t_baslangic = time.perf_counter()


    # ========================================================
    # 1. QUERY EMBEDDING
    # ========================================================

    t0 = time.perf_counter()

    query_embedding = embedding_model.encode(query)

    timings["embedding"] = time.perf_counter() - t0


    # ========================================================
    # 2. DENSE ARAMA
    # ========================================================

    t0 = time.perf_counter()

    vector_hits = _vector_search(
        client,
        query_embedding,
        candidate_k,
    )

    timings["vector_search"] = time.perf_counter() - t0


    # ========================================================
    # 3. SPARSE ARAMA (BM25)
    # ========================================================

    bm25_hits = []
    article_terms = []

    timings["bm25_ok"] = None       # None = hic calistirilmadi

    if HYBRID_ENABLED:

        article_terms = extract_article_terms(query)

        t0 = time.perf_counter()

        try:

            bm25_hits = _bm25_search(
                client,
                query,
                BM25_CANDIDATE_K,
                article_terms,
            )

            timings["bm25_ok"] = True

        except Exception as exc:  # noqa: BLE001

            # Index eski mapping ile olusturulmus olabilir
            # (turkish_legal analyzer / section.text yok).
            # Sistemi durdurmak yerine vector-only devam et.
            print(
                "[RETRIEVAL] BM25 basarisiz, vector-only devam "
                f"ediliyor: {exc!r}"
            )

            bm25_hits = []

            # C1: sessiz bozulma gorunur olsun. Bu bayrak
            # olmadan olcum "hibrit" etiketiyle raporlaniyor
            # ama aslinda vector-only calisiyor.
            timings["bm25_ok"] = False
            timings["bm25_reason"] = repr(exc)[:160]

        timings["bm25_search"] = time.perf_counter() - t0


    # ========================================================
    # 4. FUZYON
    # ========================================================

    t0 = time.perf_counter()

    if bm25_hits:

        child_hits = reciprocal_rank_fusion(
            [vector_hits, bm25_hits],
            weights=[VECTOR_WEIGHT, BM25_WEIGHT],
        )

        both = sum(
            1 for hit in child_hits
            if len(hit.get("_retrievers", [])) > 1
        )

        print(
            f"[RETRIEVAL] hybrid: vector={len(vector_hits)} "
            f"bm25={len(bm25_hits)} fused={len(child_hits)} "
            f"ortak={both}"
            + (f" madde={article_terms}" if article_terms else "")
        )

    else:

        child_hits = vector_hits

        print(
            f"[RETRIEVAL] vector-only: {len(child_hits)} aday"
        )


    timings["fusion"] = time.perf_counter() - t0

    timings["fused_count"] = len(child_hits)

    timings["vector_count"] = len(vector_hits)
    timings["bm25_count"] = len(bm25_hits)

    timings["overlap"] = sum(
        1 for hit in child_hits
        if len(hit.get("_retrievers", [])) > 1
    )

    timings["article_terms"] = list(article_terms)


    # Rerank'e gonderilecek aday sayisini sinirla
    child_hits = child_hits[:RERANK_CANDIDATES]


    # ========================================================
    # 5. RERANK
    # ========================================================

    t0 = time.perf_counter()

    # C1: bayat deger okunmasin diye once sifirla.
    # rerank() monkeypatch edilmisse (testler) durum None kalir,
    # yani "bilinmiyor" - yanlislikla "basarisiz" sayilmaz.
    reranker_client.reset_status()

    child_hits = rerank(
        query=query,
        hits=child_hits,
        top_k=top_k
    )

    timings["rerank"] = time.perf_counter() - t0

    timings["rerank_ok"] = reranker_client.last_status.get("ok")
    timings["rerank_reason"] = reranker_client.last_status.get("reason")

    if timings["rerank_ok"] is False:
        print(
            "[RETRIEVAL] UYARI: rerank geri dusuldu "
            f"({timings['rerank_reason']}) - sira rerank EDILMEMIS. "
            f"{timings['rerank']:.1f} sn"
        )


    # ========================================================
    # 6. PARENT IDS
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
    # 7. GET PARENTS
    # ========================================================

    parents = []

    t0 = time.perf_counter()


    if parent_ids:

        parent_query = {

            "size":
                len(parent_ids),

            "_source": SOURCE_FIELDS,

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


    timings["parent_fetch"] = time.perf_counter() - t0

    timings["total"] = time.perf_counter() - t_baslangic

    last_timings.clear()
    last_timings.update(timings)


    # ========================================================
    # 8. RETURN
    # ========================================================

    return {

        "children":
            child_hits,

        "parents":
            parents

    }
