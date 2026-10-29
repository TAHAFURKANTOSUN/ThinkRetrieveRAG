"""
Hibrit retrieval testleri (OpenSearch gerekmez - sahte client).

Calistir:
    python -m tests.test_hybrid
"""

import os
import sys


BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if BASE not in sys.path:
    sys.path.insert(0, BASE)


os.environ.setdefault("HF_TOKEN", "test")
os.environ.setdefault("HYBRID_ENABLED", "true")


passed = 0
failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
        print(f"  [OK]   {name}")
    else:
        failed += 1
        print(f"  [FAIL] {name}  {detail}")


def title(text):
    print()
    print("=" * 70)
    print(text)
    print("=" * 70)


# ------------------------------------------------------------
# Sahte bagimliliklar
# ------------------------------------------------------------

import numpy as np                          # noqa: E402

import app.opensearch.client as osc         # noqa: E402
import app.embeddings.mursit as mursit      # noqa: E402
import app.reranker_client as rc            # noqa: E402


class FakeEmbedding:
    def encode(self, text):
        return np.zeros(1024, dtype="float32")


mursit.get_mursit = lambda: FakeEmbedding()


def hit(chunk_id, parent_id="p1", text="metin", score=1.0, section="Madde 1"):
    return {
        "_id": chunk_id,
        "_score": score,
        "_source": {
            "chunk_id": chunk_id,
            "parent_id": parent_id,
            "chunk_type": "child",
            "document_name": "kanun.pdf",
            "page": 1,
            "section": section,
            "text": text,
        },
    }


class FakeClient:
    """kNN / BM25 / parent sorgularini ayirt eder."""

    def __init__(self, vector_ids, bm25_ids, bm25_error=False):
        self.vector_ids = vector_ids
        self.bm25_ids = bm25_ids
        self.bm25_error = bm25_error
        self.bodies = []

    def search(self, index=None, body=None):
        self.bodies.append(body)

        query = body.get("query", {}).get("bool", {})

        # parent sorgusu
        if any("terms" in f for f in query.get("filter", [])):
            ids = body["query"]["bool"]["filter"][0]["terms"]["chunk_id"]
            return {"hits": {"hits": [
                {"_source": {"chunk_id": pid, "text": f"parent {pid}",
                             "document_name": "kanun.pdf", "page": 1,
                             "section": "B"}}
                for pid in reversed(ids)          # kasten ters sirada
            ]}}

        # kNN
        if any("knn" in m for m in query.get("must", [])):
            return {"hits": {"hits": [hit(i) for i in self.vector_ids]}}

        # BM25
        if self.bm25_error:
            raise RuntimeError("no such field [section.text]")

        return {"hits": {"hits": [hit(i) for i in self.bm25_ids]}}


import app.retrieval as R                    # noqa: E402


# ============================================================
# 1. Madde / kanun numarasi tespiti
# ============================================================

title("1. Madde ve kanun numarasi tespiti")

cases = [
    ("Madde 5 ne diyor?",                    ["5"]),
    ("madde 5/2 hakkinda bilgi ver",         ["5/2"]),
    ("md. 12 nedir",                         ["12"]),
    ("m.7 uygulanir mi",                     ["7"]),
    ("141. madde neyi duzenler",             ["141"]),
    ("TCK 141 nedir",                        ["TCK", "141"]),
    ("6098 sayili kanun",                    ["6098"]),
    ("sozlesmenin feshi nasil olur",         []),
    ("tck 141 nedir",                        ["tck", "141"]),
    ("AY 10 esitlik ilkesi",                 ["AY", "10"]),
    ("İK m. 25 hakli fesih",                 ["İK", "25"]),
    ("IK 18 gecerli fesih",                  ["IK", "18"]),
    # gunluk "ay" (takvim ayi) kisaltma sayilmamali
    ("6 ay 10 gun hapis cezasi",             []),
    ("kira 3 ay 15 gun icinde odenmezse",    []),
    ("Ay 12 sonunda odeme",                  []),
]

for query, expected in cases:
    got = R.extract_article_terms(query)
    check(
        f"'{query[:34]}'",
        all(e in got for e in expected) and (bool(expected) == bool(got)),
        f"beklenen={expected} bulunan={got}",
    )


# ============================================================
# 2. RRF fuzyonu
# ============================================================

title("2. RRF fuzyonu")

vector = [hit("a"), hit("b"), hit("c")]
bm25 = [hit("c"), hit("d"), hit("a")]

fused = R.reciprocal_rank_fusion([vector, bm25], k=60, weights=[1.0, 1.0])

ids = [h["_source"]["chunk_id"] for h in fused]

check("tum benzersiz dokumanlar var", set(ids) == {"a", "b", "c", "d"}, ids)
check("skorlar azalan sirada",
      all(fused[i]["_rrf_score"] >= fused[i + 1]["_rrf_score"]
          for i in range(len(fused) - 1)))

a = next(h for h in fused if h["_source"]["chunk_id"] == "a")
b = next(h for h in fused if h["_source"]["chunk_id"] == "b")
c = next(h for h in fused if h["_source"]["chunk_id"] == "c")
d = next(h for h in fused if h["_source"]["chunk_id"] == "d")

check("iki listede olan 'a' tek listede olan 'b'yi geciyor",
      a["_rrf_score"] > b["_rrf_score"])
check("'a' iki retriever isaretli", set(a["_retrievers"]) == {"vector", "bm25"})
check("'b' sadece vector", a["_ranks"]["vector"] == 1 and b["_retrievers"] == ["vector"])
check("'d' sadece bm25", d["_retrievers"] == ["bm25"])

# elle hesap: a = 1/61 + 1/63, c = 1/63 + 1/61  -> esit
check("simetrik durumda skorlar esit",
      abs(a["_rrf_score"] - c["_rrf_score"]) < 1e-9,
      f"a={a['_rrf_score']} c={c['_rrf_score']}")

beklenen_a = 1 / 61 + 1 / 63
check("RRF formulu dogru", abs(a["_rrf_score"] - beklenen_a) < 1e-6,
      f"{a['_rrf_score']} != {beklenen_a}")

# agirlik etkisi
agirlikli = R.reciprocal_rank_fusion([vector, bm25], k=60, weights=[1.0, 0.0])
check("bm25 agirligi 0 -> sadece vector sonuclari",
      {h["_source"]["chunk_id"] for h in agirlikli} == {"a", "b", "c"})

check("bos liste cokmez", R.reciprocal_rank_fusion([[], []]) == [])


# ============================================================
# 3. BM25 sorgu govdesi
# ============================================================

title("3. BM25 sorgu govdesi")

body = R.build_bm25_body("sozlesmenin feshi", 20, [])
should = body["query"]["bool"]["should"]

check("child filtresi var",
      body["query"]["bool"]["filter"] == [{"term": {"chunk_type": "child"}}])
check("multi_match var", "multi_match" in should[0])
check("section.text boostlu",
      any("section.text^" in f for f in should[0]["multi_match"]["fields"]))
check("madde yokken ekstra clause yok", len(should) == 1)

body = R.build_bm25_body("Madde 5 ne diyor", 20, ["5"])
should = body["query"]["bool"]["should"]

check("madde varken clause eklendi", len(should) == 3, len(should))
check("section.text phrase boost",
      should[1]["match_phrase"]["section.text"]["boost"] == R.ARTICLE_BOOST)
check("text phrase daha dusuk boost",
      should[2]["match_phrase"]["text"]["boost"] < R.ARTICLE_BOOST)


# ============================================================
# 4. Uctan uca retrieve()
# ============================================================

title("4. retrieve() - hibrit")

rerank_input = {}
rc.rerank = lambda query, hits, top_k=5: (
    rerank_input.update({"n": len(hits), "hits": hits}) or hits[:top_k]
)
R.rerank = rc.rerank

fake = FakeClient(vector_ids=["a", "b", "c"], bm25_ids=["c", "d", "e"])
osc.get_client = lambda: fake
R.get_client = lambda: fake

result = R.retrieve("Madde 5 sozlesmenin feshi", top_k=3)

check(
    "donus sekli korunmus (+timings)",
    {"children", "parents"} <= set(result)
    and isinstance(result.get("timings"), dict)
    and result["timings"] is not R.last_timings,
    set(result),
)
check("kNN + BM25 + parent = 3 sorgu", len(fake.bodies) == 3, len(fake.bodies))
check("rerank'e fuzyonlanmis liste gitti", rerank_input["n"] == 5, rerank_input["n"])
check("children top_k kadar", len(result["children"]) == 3)
check("_rrf_score eklenmis", "_rrf_score" in result["children"][0])
check("_retrievers eklenmis", "_retrievers" in result["children"][0])


# ============================================================
# 5. BM25 patlarsa vector-only'e dusme
# ============================================================

title("5. BM25 hatasi -> vector-only fallback")

fake = FakeClient(vector_ids=["a", "b", "c"], bm25_ids=[], bm25_error=True)
osc.get_client = lambda: fake
R.get_client = lambda: fake

result = R.retrieve("Madde 5", top_k=3)

check("sistem cokmedi", isinstance(result, dict))
check("vector sonuclari dondu", len(result["children"]) == 3)
check("children eski sekilde (_rrf_score yok)",
      "_rrf_score" not in result["children"][0])


# ============================================================
# 6. HYBRID_ENABLED=false
# ============================================================

title("6. HYBRID_ENABLED=false -> eski davranis")

R.HYBRID_ENABLED = False

fake = FakeClient(vector_ids=["a", "b", "c"], bm25_ids=["x", "y"])
osc.get_client = lambda: fake
R.get_client = lambda: fake

result = R.retrieve("Madde 5", top_k=3)

check("BM25 sorgusu hic atilmadi", len(fake.bodies) == 2, len(fake.bodies))
check("sadece vector sonuclari",
      [h["_source"]["chunk_id"] for h in result["children"]] == ["a", "b", "c"])

R.HYBRID_ENABLED = True


# ============================================================
# 7. Parent sirasi rerank sirasini koruyor mu
# ============================================================

title("7. Parent sirasi (regresyon)")

def hit_p(cid, pid):
    h = hit(cid)
    h["_source"]["parent_id"] = pid
    return h


class ParentClient(FakeClient):
    def search(self, index=None, body=None):
        self.bodies.append(body)
        query = body.get("query", {}).get("bool", {})
        if any("terms" in f for f in query.get("filter", [])):
            ids = body["query"]["bool"]["filter"][0]["terms"]["chunk_id"]
            return {"hits": {"hits": [
                {"_source": {"chunk_id": pid, "text": f"parent {pid}"}}
                for pid in sorted(ids)        # alfabetik = rerank sirasi degil
            ]}}
        if any("knn" in m for m in query.get("must", [])):
            return {"hits": {"hits": [
                hit_p("c1", "p3"), hit_p("c2", "p1"), hit_p("c3", "p2")
            ]}}
        return {"hits": {"hits": []}}


fake = ParentClient([], [])
osc.get_client = lambda: fake
R.get_client = lambda: fake
R.rerank = lambda query, hits, top_k=5: hits[:top_k]

result = R.retrieve("soru", top_k=3)
sira = [p["chunk_id"] for p in result["parents"]]

check("parent sirasi child sirasini takip ediyor", sira == ["p3", "p1", "p2"], sira)


# ============================================================
print()
print("=" * 70)
print(f"GECEN: {passed}   KALAN: {failed}")
print("=" * 70)

sys.exit(1 if failed else 0)
