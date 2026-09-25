"""
Soru-cevap hafizasi + "ara cevap -> ornekle son cevap" akisi testleri.
OpenSearch, embedding modeli, T1 ve GLM gerekmez (hepsi sahte).

Calistir:
    python -m tests.test_qa_memory
"""

import json
import os
import sys


BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if BASE not in sys.path:
    sys.path.insert(0, BASE)


os.environ.setdefault("HF_TOKEN", "test")
os.environ["QA_ENABLED"] = "true"
os.environ["QA_MIN_SIMILARITY"] = "0.80"
os.environ["QA_AUTO_STORE"] = "true"
os.environ["QA_STORE_MIN_CONFIDENCE"] = "0.7"
os.environ["QA_EXCLUDE_SOURCES"] = ""
os.environ["GLM_API_URL"] = "http://mock/v1"
os.environ["GLM_MODEL"] = "mock"
os.environ["VERIFIER_ENABLED"] = "true"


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

import hashlib                                # noqa: E402

import numpy as np                            # noqa: E402

import app.embeddings.mursit as mursit        # noqa: E402


class FakeEmbedding:
    """Metnin ilk kelimesine gore vektor: ayni ilk kelime -> cos 1,
    farkli ilk kelime -> cos 0 (sabit kovalar, carpisma yok)."""

    KOVA = {"fesih": 0, "tazminat": 1, "kira": 2}

    def encode(self, text, batch_size=32):
        if isinstance(text, list):
            return np.stack([self.encode(t) for t in text])
        v = np.zeros(64, dtype="float32")
        ilk = (text or " ").split()[0].lower()
        kova = self.KOVA.get(ilk)
        if kova is None:
            kova = 3 + int(hashlib.md5(ilk.encode()).hexdigest(), 16) % 61
        v[kova] = 1.0
        return v


mursit.get_mursit = lambda: FakeEmbedding()


class FakeIndices:
    def __init__(self, store):
        self.store = store

    def exists(self, index):
        return index in self.store

    def create(self, index, body):
        self.store.setdefault(index, {})


class FakeClient:
    """QA index'i icin: index/search (knn cos, must_not source)."""

    def __init__(self):
        self.store = {}
        self.indices = FakeIndices(self.store)

    def index(self, index, id, body, refresh=False):
        self.store.setdefault(index, {})[id] = body

    def search(self, index, body):
        docs = list(self.store.get(index, {}).values())
        query = body["query"]
        exclude = []
        if "bool" in query:
            exclude = query["bool"]["must_not"][0]["terms"]["source"]
            query = query["bool"]["must"][0]
        vector = np.array(query["knn"]["embedding"]["vector"])
        hits = []
        for doc in docs:
            if doc["source"] in exclude:
                continue
            cos = float(np.dot(vector, np.array(doc["embedding"])))
            hits.append({"_score": (1 + cos) / 2, "_source": doc})
        hits.sort(key=lambda h: h["_score"], reverse=True)
        return {"hits": {"hits": hits[:body["size"]]}}


fake = FakeClient()

import app.opensearch.client as osc           # noqa: E402

osc.get_client = lambda: fake

from app import qa_memory                     # noqa: E402


# ============================================================
title("1. Kimlik ve skor donusumu")
# ============================================================

check("buyuk/kucuk + noktalama ayni kimlik",
      qa_memory.qa_id_for("Fesih NEDİR?") == qa_memory.qa_id_for("fesih nedir"))
check("farkli soru farkli kimlik",
      qa_memory.qa_id_for("fesih nedir") != qa_memory.qa_id_for("akit nedir"))
check("skor 1.0 -> cos 1", qa_memory.score_to_cosine(1.0) == 1.0)
check("skor 0.5 -> cos 0", qa_memory.score_to_cosine(0.5) == 0.0)


# ============================================================
title("2. Ekleme ve arama")
# ============================================================

check("bos hafizada arama -> []",
      qa_memory.find_similar("Fesih bildirimi nasil yapilir?") == [])

ok, qa_id = qa_memory.add_example(
    "Fesih bildirimi nasil yapilir?",
    "Fesih bildirimi yazili yapilir; Belge X, sayfa 3, madde 12.",
    source="generated",
)
check("ekleme basarili", ok, qa_id)

ok2, _ = qa_memory.add_example("kisa", "kisa")
check("cok kisa kayit reddedilir", not ok2)

qa_memory.add_example(
    "Fesih bildirimi NASIL yapılır",
    "Guncel cevap: bildirim yazili ve gerekceli yapilir, sayfa 4.",
    source="verified",
)
check("ayni soru tekrar eklenince uzerine yazilir (1 kayit)",
      len(fake.store[qa_memory.QA_INDEX]) == 1)

qa_memory.add_example(
    "Tazminat nasil hesaplanir?",
    "Tazminat belgeye gore zarar uzerinden hesaplanir, sayfa 9.",
    source="benchmark",
)

benzer = qa_memory.find_similar("Fesih suresi nedir?")
check("benzer soru bulundu", len(benzer) == 1, benzer)
check("benzerlik esigi gecildi", benzer and benzer[0]["similarity"] >= 0.8)
check("en guncel cevap geldi", benzer and "Guncel" in benzer[0]["answer"])

check("esik altindaki ornek donmez",
      qa_memory.find_similar("Tazminat", min_similarity=0.8) != [] and
      qa_memory.find_similar("Kira bedeli nedir?") == [])

qa_memory.QA_EXCLUDE_SOURCES = ["benchmark"]
check("dislanan kaynak aramada gorunmez",
      qa_memory.find_similar("Tazminat miktari?") == [])
qa_memory.QA_EXCLUDE_SOURCES = []

check("public_examples cevap metnini tasimaz",
      all("answer" not in e for e in qa_memory.public_examples(benzer)))


# Arama patlarsa exception degil []
class BrokenClient(FakeClient):
    def search(self, index, body):
        raise RuntimeError("opensearch down")


osc.get_client = lambda: BrokenClient()
check("arama hatasi -> [] (cokmez)",
      qa_memory.find_similar("Fesih nedir?") == [])


class BrokenIndexClient(FakeClient):
    def index(self, index, id, body, refresh=False):
        raise RuntimeError("opensearch down")


osc.get_client = lambda: BrokenIndexClient()
check("ekleme hatasi -> False (cokmez)",
      qa_memory.add_example("Soru nedir acaba?", "x " * 30)[0] is False)
osc.get_client = lambda: fake


# ============================================================
title("3. Otomatik ekleme kurallari")
# ============================================================

ok_v = {"verifier_status": "ok", "verdict": "PASS", "confidence": 0.9}

check("PASS + guven 0.9 -> eklenir", qa_memory.should_store("cevap", ok_v))
check("NEED_REVISION -> eklenmez",
      not qa_memory.should_store("cevap", {**ok_v, "verdict": "NEED_REVISION"}))
check("dusuk guven -> eklenmez",
      not qa_memory.should_store("cevap", {**ok_v, "confidence": 0.5}))
check("guven yok -> eklenmez",
      not qa_memory.should_store("cevap", {**ok_v, "confidence": None}))
check("GLM yok -> eklenmez",
      not qa_memory.should_store("cevap", {"verifier_status": "unavailable"}))


# ============================================================
title("4. Son cevap prompt'u T1 sinirina sigmali")
# ============================================================

uzun_context = "Sözleşmenin feshi ileriye etkili sona erdirmedir. " * 400
ornekler = [
    {"question": "Soru " * 200, "answer": "Cevap " * 800,
     "similarity": 0.9, "source": "verified"},
    {"question": "Ikinci", "answer": "Ikinci cevap " * 300,
     "similarity": 0.85, "source": "verified"},
    {"question": "Ucuncu", "answer": "x " * 100,
     "similarity": 0.82, "source": "verified"},
]

msgs, kullanilan = qa_memory.build_refine_messages(
    "Fesih nedir?", uzun_context, "Taslak " * 1000, ornekler,
    system_prompt="S" * 500,
)
toplam = sum(len(m["content"]) for m in msgs)

check(f"toplam <= REFINE_MAX_PROMPT_CHARS ({toplam})",
      toplam <= qa_memory.REFINE_MAX_PROMPT_CHARS)
check("en fazla QA_MAX_EXAMPLES ornek", len(kullanilan) <= qa_memory.QA_MAX_EXAMPLES)
check("context hala var", "Sözleşmenin feshi" in msgs[-1]["content"])
check("ornek bolumu var", "[ÖRNEK 1]" in msgs[-1]["content"])
check("rehber kurali prompt'ta",
      "YALNIZCA yöntem ve biçim rehberidir" in msgs[-1]["content"])
check("Turkce karaktersiz yazim ayni kimlik",
      qa_memory.qa_id_for("Şahıs nasıl başvurur?") ==
      qa_memory.qa_id_for("sahis nasil basvurur"))
check("suslu parantezli soru bozmaz",
      "{x}" in qa_memory.build_refine_messages(
          "{x} nedir?", "ctx", "taslak", ornekler[2:])[0][-1]["content"])


# ============================================================
title("5. main.py akisi (sahte T1 / GLM)")
# ============================================================

import app.main as M                          # noqa: E402

PARENTS = [{"chunk_id": "p1", "text": "Fesih yazili yapilir.",
            "document_name": "Kanun.pdf", "page": 3, "section": "Fesih"}]
SOURCES = [{"document": "Kanun.pdf", "parent_id": "p1", "chunk_id": "c1"}]


def fake_prepare(message, top_k):
    ctx = M.build_context(PARENTS)
    return [{"role": "user", "content": "x"}], SOURCES, PARENTS, ctx


def fake_stream(messages, temperature=0.2, max_tokens=None):
    yield "delta", "Ara "
    yield "delta", "cevap."
    yield "done", {"finish_reason": "stop"}


t1_calls = []


def fake_t1(messages, temperature=0.2, **kw):
    t1_calls.append(messages)
    return {"content": "Son cevap, orneklerle duzenlendi."}


verify_calls = []


def fake_verify(query, context, draft, sources):
    verify_calls.append(draft)
    return {"verifier_status": "ok", "verdict": "PASS",
            "confidence": 0.95, "grounded": True}


M.prepare_query = fake_prepare
M.stream_chat_with_t1 = fake_stream
M.chat_with_t1 = fake_t1
M.verifier.verify_answer = fake_verify
M.glm_client.is_enabled = lambda: True
M.verifier.VERIFIER_ENABLED = True


def olaylar(soru):
    out = []
    for parca in M.chat_event_stream(soru, 5):
        veri = parca[len("data: "):].strip()
        if veri != "[DONE]":
            out.append(json.loads(veri))
    return out


# 5a: benzer ornek VAR -> ikinci tur + replace + dogrulama son cevapta
t1_calls.clear()
verify_calls.clear()
ev = olaylar("Fesih ne zaman gecerli olur?")
tipler = [e["type"] for e in ev]

check("examples olayi geldi", "examples" in tipler, tipler)
check("refine replace olayi geldi",
      any(e["type"] == "replace" and e["reason"] == "refine" for e in ev), tipler)
check("replace ara cevaptan SONRA",
      tipler.index("replace") > tipler.index("done"))
check("ikinci T1 cagrisi yapildi", len(t1_calls) == 1)
check("GLM son cevabi dogruladi",
      verify_calls == ["Son cevap, orneklerle duzenlendi."], verify_calls)
qa_ev = [e for e in ev if e["type"] == "qa"]
check("qa olayi: refined=True", qa_ev and qa_ev[0]["qa"]["refined"])
check("PASS cevap hafizaya eklendi", qa_ev and qa_ev[0]["qa"]["stored"])
check("hafizada yeni soru var",
      qa_memory.qa_id_for("Fesih ne zaman gecerli olur?")
      in fake.store[qa_memory.QA_INDEX])

# 5b: benzer ornek YOK -> tek tur, replace yok, GLM ara cevabi dogrular
t1_calls.clear()
verify_calls.clear()
ev = olaylar("Kira bedeli artisi nasil belirlenir?")
tipler = [e["type"] for e in ev]

check("ornek yoksa examples olayi yok", "examples" not in tipler, tipler)
check("ornek yoksa ikinci T1 cagrisi yok", t1_calls == [])
check("ornek yoksa replace yok", "replace" not in tipler)
check("GLM ara cevabi dogruladi", verify_calls == ["Ara cevap."], verify_calls)


# 5c: ikinci tur hata verirse ara cevap kalir
def broken_t1(messages, temperature=0.2, **kw):
    raise M.T1Error("HTTP 503. OOM")


M.chat_with_t1 = broken_t1
verify_calls.clear()
ev = olaylar("Fesih bildirimi kime yapilir?")
tipler = [e["type"] for e in ev]
qa_ev = [e for e in ev if e["type"] == "qa"]

check("T1 hatasinda replace yok", "replace" not in tipler, tipler)
check("T1 hatasinda error olayi yok (akis cokmez)", "error" not in tipler)
check("T1 hatasinda ara cevap dogrulandi", verify_calls == ["Ara cevap."])
check("qa.refine_failed isaretli",
      qa_ev and qa_ev[0]["qa"].get("refine_failed"))
M.chat_with_t1 = fake_t1

# 5d: blocking /chat
M.chat_with_t1 = lambda messages, temperature=0.2, **kw: (
    {"content": "Blocking son cevap."}
    if "BENZER SORU-CEVAP" in messages[-1]["content"]
    else {"content": "Ara cevap."}
)
cevap = M.chat(M.ChatRequest(message="Fesih hakki kimde?", top_k=5))
check("blocking: son cevap donuyor", cevap.answer == "Blocking son cevap.",
      cevap.answer)
check("blocking: qa alani dolu", cevap.qa and cevap.qa["refined"])


print()
print("=" * 70)
print(f"GECEN: {passed}   KALAN: {failed}")
print("=" * 70)

sys.exit(1 if failed else 0)
