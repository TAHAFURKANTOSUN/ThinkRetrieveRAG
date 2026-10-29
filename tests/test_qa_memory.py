"""
Soru-cevap hafizasi + "ara cevap -> ornekle son cevap" akisi testleri.
OpenSearch, embedding modeli, T1 ve GLM gerekmez (hepsi sahte).

Calistir:
    python -m tests.test_qa_memory
"""

import json
import re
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
os.environ["QA_AUTO_APPROVE"] = "true"   # eski testler; bekleme ayrica test ediliyor
os.environ["QA_MAX_STEPS"] = "1"
os.environ["QA_QUERY_MODE"] = "qa"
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

    def put_mapping(self, index, body):
        pass


class NotFound(Exception):
    pass


class FakeClient:
    """QA index'i icin: index/search (knn cos, must_not source)."""

    def __init__(self):
        self.store = {}
        self.indices = FakeIndices(self.store)

    def index(self, index, id, body, refresh=False):
        self.store.setdefault(index, {})[id] = dict(body)

    def get(self, index, id, _source_includes=None):
        doc = self.store.get(index, {}).get(id)
        if doc is None:
            raise NotFound(id)
        if _source_includes:
            doc = {k: v for k, v in doc.items() if k in _source_includes}
        return {"_source": dict(doc)}

    def delete(self, index, id, refresh=False):
        self.store.get(index, {}).pop(id)

    def delete_by_query(self, index, body, refresh=False):
        ids = body["query"]["terms"]["qa_id"]
        n = 0
        for i in ids:
            if self.store.get(index, {}).pop(i, None) is not None:
                n += 1
        return {"deleted": n}

    def update(self, index, id, body, retry_on_conflict=0):
        doc = self.store[index][id]
        doc["use_count"] = (doc.get("use_count") or 0) + 1
        doc["last_used_at"] = body["script"]["params"]["t"]

    def update_by_query(self, index, body, refresh=False):
        ids = body["query"]["terms"]["qa_id"]
        n = 0
        for i in ids:
            doc = self.store.get(index, {}).get(i)
            if doc is not None:
                doc["status"] = body["script"]["params"]["s"]
                n += 1
        return {"updated": n}

    # --- kucuk bir OpenSearch sorgu yorumlayicisi (testler icin) ---

    def _match(self, doc, q):
        if q and "knn" in q:
            # lucene efficient filtering: filtre aramadan ONCE uygulanir
            spec = next(iter(q["knn"].values()))
            return self._match(doc, spec.get("filter"))
        if not q or "match_all" in q:
            return True
        if "function_score" in q:
            return self._match(doc, q["function_score"].get("query"))
        if "term" in q:
            (f, v), = q["term"].items()
            return doc.get(f) == v
        if "terms" in q:
            (f, vs), = q["terms"].items()
            return doc.get(f) in vs
        if "range" in q:
            (f, r), = q["range"].items()
            val = doc.get(f)
            return val is not None and all(
                (op == "gt" and val > x) or (op == "gte" and val >= x)
                for op, x in r.items())
        if "match" in q:
            (f, spec), = q["match"].items()
            return spec["query"].lower() in (doc.get(f) or "").lower()
        if "bool" in q:
            b = q["bool"]
            if not all(self._match(doc, x) for x in b.get("must", [])):
                return False
            if not all(self._match(doc, x) for x in b.get("filter", [])):
                return False
            if any(self._match(doc, x) for x in b.get("must_not", [])):
                return False
            sh = b.get("should", [])
            if sh and sum(self._match(doc, x) for x in sh) < b.get(
                    "minimum_should_match", 1):
                return False
            return True
        raise ValueError(f"desteklenmeyen sorgu: {q}")

    @staticmethod
    def _knn_vector(q):
        if isinstance(q, dict):
            if "knn" in q:
                return q["knn"]["embedding"]["vector"]
            for v in q.values():
                r = FakeClient._knn_vector(v)
                if r is not None:
                    return r
        if isinstance(q, list):
            for v in q:
                r = FakeClient._knn_vector(v)
                if r is not None:
                    return r
        return None

    def search(self, index, body):
        docs = [d for d in self.store.get(index, {}).values()
                if self._match(d, body.get("query"))]
        vector = self._knn_vector(body.get("query"))
        if vector is not None:
            v = np.array(vector)
            hits = [{"_score": (1 + float(np.dot(v, np.array(d["embedding"])))) / 2,
                     "_source": d} for d in docs]
            hits.sort(key=lambda h: h["_score"], reverse=True)
            return {"hits": {"hits": hits[:body["size"]]}}
        for spec in reversed(body.get("sort", [])):
            field, opt = next(iter(spec.items()))
            if isinstance(opt, str):
                opt = {"order": opt}
            docs.sort(key=lambda d: (d.get(field) is None, d.get(field) or 0),
                      reverse=opt["order"] == "desc")
        total = len(docs)
        start = body.get("from", 0)
        docs = docs[start:start + body["size"]]
        fields = body.get("_source")
        return {"hits": {"total": {"value": total}, "hits": [
            {"_source": ({k: d.get(k) for k in fields} if isinstance(fields, list)
                         else dict(d)), "sort": [d.get("qa_id")]}
            for d in docs]}}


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
      "YALNIZCA yöntem rehberidir" in msgs[-1]["content"])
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
    if "BENZER SORU VE ÇÖZÜM YOLU" in messages[-1]["content"]
    else {"content": "Ara cevap."}
)
cevap = M.chat(M.ChatRequest(message="Fesih hakki kimde?", top_k=5))
check("blocking: son cevap donuyor", cevap.answer == "Blocking son cevap.",
      cevap.answer)
check("blocking: qa alani dolu", cevap.qa and cevap.qa["refined"])


# ============================================================
title("6. Admin paneli API'si")
# ============================================================

from fastapi import HTTPException              # noqa: E402

M.chat_with_t1 = fake_t1

# kullanim sayaci: refine calisinca kullanilan ornekler +1
fesih_id = qa_memory.qa_id_for("Fesih bildirimi NASIL yapılır")
once = fake.store[qa_memory.QA_INDEX][fesih_id].get("use_count") or 0
olaylar("Fesih ne zaman sona erer?")
sonra = fake.store[qa_memory.QA_INDEX][fesih_id].get("use_count") or 0
check("refine kullanilan ornegin sayacini artirdi", sonra > once,
      (once, sonra))
check("last_used_at yazildi",
      fake.store[qa_memory.QA_INDEX][fesih_id].get("last_used_at"))

liste = M.qa_list()
check("liste: toplam dogru",
      liste["total"] == len(fake.store[qa_memory.QA_INDEX]), liste["total"])
check("liste: embedding donmez",
      all("embedding" not in i for i in liste["items"]))

check("liste: kaynak filtresi",
      all(i["source"] == "benchmark" for i in M.qa_list(source="benchmark")["items"])
      and M.qa_list(source="benchmark")["total"] == 1)

check("liste: metin aramasi",
      M.qa_list(q="tazminat")["total"] == 1)

cok = M.qa_list(sort="most_used")["items"]
check("liste: en cok kullanilan basta", cok[0]["qa_id"] == fesih_id,
      [i["qa_id"] for i in cok])

check("liste: sayfalama",
      len(M.qa_list(size=1, page=2)["items"]) == 1
      and M.qa_list(size=1, page=2)["page"] == 2)

# yeni ekleme + ayni soru 409
yeni = M.qa_add(M.QAExampleRequest(
    question="Tahliye davasi nasil acilir?",
    answer="Tahliye davasi yetkili sulh hukuk mahkemesinde acilir; belge s.5."))
check("yeni ornek eklendi", yeni["status"] == "success")
try:
    M.qa_add(M.QAExampleRequest(
        question="tahliye davası nasıl açılır",
        answer="Ayni sorunun farkli yazimi, tekrar eklenmemeli burada."))
    check("ayni soru 409", False)
except HTTPException as exc:
    check("ayni soru 409", exc.status_code == 409, exc.status_code)

# duzenleme: cevap degisir, id ayni, sayac korunur
guncel = M.qa_update(fesih_id, M.QAExampleRequest(
    question="Fesih bildirimi NASIL yapılır",
    answer="Duzenlenmis cevap: bildirim yazili yapilir, sayfa 4."))
check("duzenleme: id ayni", guncel["qa_id"] == fesih_id)
check("duzenleme: cevap guncellendi",
      fake.store[qa_memory.QA_INDEX][fesih_id]["answer"].startswith("Duzenlenmis"))
check("duzenleme: sayac korundu",
      fake.store[qa_memory.QA_INDEX][fesih_id]["use_count"] == sonra)
check("duzenleme: updated_at yazildi", guncel.get("updated_at"))

# duzenleme: soru degisir -> yeni id, eski silinir, sayac tasinir
tasinan = M.qa_update(fesih_id, M.QAExampleRequest(
    question="Fesih bildirimi hangi sekilde yapilir?",
    answer="Duzenlenmis cevap: bildirim yazili yapilir, sayfa 4."))
yeni_id = tasinan["qa_id"]
check("soru degisince yeni id", yeni_id != fesih_id)
check("eski kayit silindi", fesih_id not in fake.store[qa_memory.QA_INDEX])
check("sayac yeni kayda tasindi",
      fake.store[qa_memory.QA_INDEX][yeni_id]["use_count"] == sonra)
check("duzenleme cevabinda embedding yok", "embedding" not in tasinan)

# baska bir sorunun uzerine yazma 409
try:
    M.qa_update(yeni_id, M.QAExampleRequest(
        question="Tahliye davasi nasil acilir?",
        answer="Cakisan soru metni, izin verilmemeli kesinlikle."))
    check("cakisan soru 409", False)
except HTTPException as exc:
    check("cakisan soru 409", exc.status_code == 409)

try:
    M.qa_get("qa_yok")
    check("olmayan kayit 404", False)
except HTTPException as exc:
    check("olmayan kayit 404", exc.status_code == 404)

# benzerlik testi: esik uygulanmaz, passes isaretli
sim = M.qa_similar("Fesih hakki kullanimi", k=10)
check("benzerlik: esik bilgisi var", sim["threshold"] == qa_memory.QA_MIN_SIMILARITY)
check("benzerlik: esigi gecmeyenler de listelenir",
      any(not r["passes"] for r in sim["results"])
      and any(r["passes"] for r in sim["results"]))
check("benzerlik: qa_id var (duzenlemeye gecis)",
      all(r.get("qa_id") for r in sim["results"]))

# silme
toplam = len(fake.store[qa_memory.QA_INDEX])
check("tekli silme", M.qa_delete(yeni_id)["deleted"] == 1
      and len(fake.store[qa_memory.QA_INDEX]) == toplam - 1)
try:
    M.qa_delete(yeni_id)
    check("olmayani silme 404", False)
except HTTPException as exc:
    check("olmayani silme 404", exc.status_code == 404)

hepsi = list(fake.store[qa_memory.QA_INDEX])
check("toplu silme",
      M.qa_delete_many(M.QADeleteRequest(ids=hepsi[:2]))["deleted"] == 2)

# liste sorgusu yapisi (gercek OpenSearch icin)
body = qa_memory.build_list_body("fesih", "manual", "relevance", 3, 10)
check("sorgu: from/size", body["from"] == 20 and body["size"] == 10)
check("sorgu: aramada alaka siralamasi (sort yok)", "sort" not in body)
check("sorgu: kaynak filtresi",
      body["query"]["bool"]["filter"] == [{"term": {"source": "manual"}}])
check("sorgu: size ust siniri", qa_memory.build_list_body(size=10000)["size"] == 200)
check("sorgu: embedding istenmez", "embedding" not in body["_source"])


# ============================================================
title("7. ThinkRetrieve uyumu: atif, QA-QA, cikti bicimi")
# ============================================================

atifli = ("Belge bağlamına göre cevap:\n\nHukuk kuralı iki türlüdür (Belge: X.pdf, Sayfa: 2).\n"
          "Kamu hukuku devleti ilgilendirir, KAYNAK 1'e göre (s. 7).\n\n"
          "**Kaynak:**\n- KAYNAK 1 (Belge: Özel Hukuk.pdf, Sayfa: 2)")
temiz = qa_memory.strip_citations(atifli)
check("atif: sayfa numarasi kalmadi", not re.search(r"[Ss]ayfa|s\.\s*\d", temiz), temiz)
check("atif: KAYNAK n kalmadi", "KAYNAK" not in temiz.upper().replace("KAYNAKÇA", ""), temiz)
check("atif: icerik korundu", "Kamu hukuku devleti ilgilendirir" in temiz, temiz)

check("QA modu: korpus metni soru+cevap",
      qa_memory.corpus_text("Soru?", "Cevap metni") == "Soru?\nCevap metni")
check("QA modu: sorgu metni soru+ara cevap",
      qa_memory.query_text("Soru?", "Ara cevap") == "Soru?\nAra cevap")
check("QA modu: ara cevap yoksa sadece soru",
      qa_memory.query_text("Soru?", None) == "Soru?")
check("QA modu: vektor metninde atif yok",
      "Sayfa" not in qa_memory.corpus_text("S?", atifli))
eski_mod = qa_memory.QA_QUERY_MODE
qa_memory.QA_QUERY_MODE = "q"
check("Q modu: korpus metni sadece soru",
      qa_memory.corpus_text("Soru?", "Cevap") == "Soru?")
qa_memory.QA_QUERY_MODE = eski_mod

c, n = qa_memory.parse_refined("ANA NOKTALAR:\n- hüküm\n- şart\n\nCEVAP:\nSon cevap burada.")
check("parse: CEVAP ayrildi", c == "Son cevap burada." and "hüküm" in n, (c, n))
c, n = qa_memory.parse_refined("**ANA NOKTALAR:**\n- a\n\n**CEVAP:** Kalin baslikli cevap.")
check("parse: kalin basliklar", c == "Kalin baslikli cevap.", c)
c, n = qa_memory.parse_refined("Duz metin cevap.")
check("parse: bicimsiz metin aynen", c == "Duz metin cevap." and n == "")
c, n = qa_memory.parse_refined("ANA NOKTALAR:\n- a\n- b\n\nBaslıksız son cevap.")
check("parse: CEVAP basligi yoksa noktalar atilir", c == "Baslıksız son cevap.", c)
c, n = qa_memory.parse_refined(
    "ANA NOKTALAR:\n- x\n\nCEVAP:\nKiracı iki şart arar.\nCevap: Evet, fesih mümkündür.")
check("parse: govdedeki 'Cevap:' satiri gerekceyi silmez",
      c == "Kiracı iki şart arar.\nCevap: Evet, fesih mümkündür." and n == "- x", (c, n))
c, n = qa_memory.parse_refined("**ANA NOKTALAR:**\n- a\n\n**CEVAP:** b cevap.")
check("parse: kalin noktalar basligi temiz ayrilir", n == "- a", repr(n))

for satir in ("Kaynaklarda belirtildiği üzere kiracı öder.",
              "Kaynak gösterilmeden yapılan alıntı yasaktır."):
    check(f"atif: icerik cumlesi silinmez ({satir[:12]}...)",
          satir in qa_memory.strip_citations("Giriş.\n" + satir + "\nSon."))
for satir in ("Kaynak: X.pdf", "**Kaynaklar:** X", "- Kaynakça", "Kaynakça"):
    check(f"atif satiri silinir ({satir})",
          qa_memory.strip_citations("A\n" + satir) == "A",
          repr(qa_memory.strip_citations("A\n" + satir)))

m, u = qa_memory.build_refine_messages("S?", "ctx", "taslak", [])
check("orneksiz -> TTS (yeniden kontrol) sablonu",
      "BENZER" not in m[-1]["content"] and "yeniden kontrol" in m[-1]["content"] and u == [])
m, u = qa_memory.build_refine_messages("S?", "ctx", "taslak",
                                        [{"question": "Q", "answer": "A (Sayfa: 3) cozum"}])
check("ornekli sablonda 'Çözüm yolu' ve atifsiz",
      "Çözüm yolu: A cozum" in m[-1]["content"], m[-1]["content"][-400:])
check("sablon ANA NOKTALAR/CEVAP istiyor",
      "ANA NOKTALAR:" in m[-1]["content"] and "CEVAP:" in m[-1]["content"])

sm, su = qa_memory.build_sicl_messages(
    "Fesih nedir?", uzun_context, ornekler, "S" * 500, M.build_user_prompt)
check("S-ICL: ornekler ilk istekte",
      "BENZER SORULAR VE ÇÖZÜM YOLLARI" in sm[-1]["content"]
      and "================ QUESTION" in sm[-1]["content"])
check("S-ICL: butce asilmiyor",
      sum(len(x["content"]) for x in sm) <= qa_memory.REFINE_MAX_PROMPT_CHARS)


# ============================================================
title("8. Otomatik ekleme onay bekler (QA_AUTO_APPROVE=false)")
# ============================================================

qa_memory.QA_AUTO_APPROVE = False
ok, pid = qa_memory.add_example(
    "Temyiz suresi ne kadardir?",
    "Temyiz suresi teblig tarihinden itibaren iki haftadir, belgeye gore.",
    source="verified", confidence=0.9)
check("verified -> pending", fake.store[qa_memory.QA_INDEX][pid]["status"] == "pending")
check("pending aramada kullanilmaz",
      all(r["qa_id"] != pid for r in qa_memory.find_similar("Temyiz nasil yapilir?", min_similarity=-1)))
_yakalanan = []
_eski_search = fake.search
fake.search = lambda index, body: (_yakalanan.append(body), _eski_search(index, body))[1]
qa_memory.find_similar("Temyiz nasil yapilir?")
fake.search = _eski_search
_q = _yakalanan[-1]["query"]
check("pending dislamasi knn'in kendi filtresinde (sonradan degil)",
      "knn" in _q and "bool" not in _q
      and {"term": {"status": "pending"}} in
      _q["knn"]["embedding"]["filter"]["bool"]["must_not"], _q)
check("pending listede filtrelenir",
      [i["qa_id"] for i in M.qa_list(status="pending")["items"]] == [pid])
check("pending rastgele ornekte de yok",
      all(r["qa_id"] != pid for r in qa_memory.random_examples(k=50)))
check("onayla", M.qa_approve(M.QADeleteRequest(ids=[pid]))["approved"] == 1)
check("onaydan sonra aramada",
      any(r["qa_id"] == pid for r in qa_memory.find_similar("Temyiz nasil yapilir?")))
qa_memory.add_example(
    "Temyiz suresi ne kadardir?",
    "Guncel: temyiz suresi teblig tarihinden itibaren iki haftadir.",
    source="verified", confidence=0.9)
check("onayli kayit tekrar dogrulaninca pending'e dusmez",
      fake.store[qa_memory.QA_INDEX][pid]["status"] == "approved")
mid = qa_memory.create_example("Istinaf yoluna nasil basvurulur?",
                               "Istinaf basvurusu karari veren mahkemeye dilekceyle yapilir.")
check("manuel ekleme (admin) dogrudan onayli",
      fake.store[qa_memory.QA_INDEX][mid]["status"] == "approved")
ok, detay = qa_memory.add_example(
    "Istinaf yoluna nasil basvurulur?",
    "Otomatik: istinaf basvurusu iki hafta icinde dilekceyle yapilir.",
    source="verified", confidence=0.9)
check("otomatik cevap manuel ornegin ustune yazilmaz",
      not ok and detay == "exists"
      and fake.store[qa_memory.QA_INDEX][mid]["source"] == "manual"
      and fake.store[qa_memory.QA_INDEX][mid]["answer"].startswith("Istinaf basvurusu"),
      (ok, detay))
gid = qa_memory.add_example(
    "Tebligat nasil yapilir?",
    "Tebligat kanunda belirtilen usule gore yapilir, belgeye gore.",
    source="generated")[1]
check("uretilmis ornek onayli", fake.store[qa_memory.QA_INDEX][gid]["status"] == "approved")
qa_memory.add_example(
    "Tebligat nasil yapilir?",
    "Otomatik: tebligat memur eliyle ya da elektronik yolla yapilir.",
    source="verified", confidence=0.9)
check("uretilmis ornegin onayi otomatik cevaba gecmez (pending)",
      fake.store[qa_memory.QA_INDEX][gid]["status"] == "pending"
      and fake.store[qa_memory.QA_INDEX][gid]["source"] == "verified")
ev = olaylar("Temyiz kararina itiraz nasil olur?")
qa_ev = [e for e in ev if e["type"] == "qa"]
check("sohbette otomatik ekleme 'onay bekliyor' bildiriyor",
      qa_ev and qa_ev[0]["qa"].get("stored_pending") is True, qa_ev)
qa_memory.QA_AUTO_APPROVE = True


# ============================================================
title("9. Cok adimli dongu (QA_MAX_STEPS=2) ve tekrar engeli")
# ============================================================

qa_memory.add_example("Kira sozlesmesi nasil feshedilir?",
                      "Kira sozlesmesi bildirim suresine uyularak yazili bildirimle feshedilir.",
                      source="generated")
qa_memory.add_example("Kira bedeli nasil artirilir?",
                      "Kira bedeli sozlesmedeki ve kanundaki sinirlar icinde artirilir.",
                      source="generated")

gomulen = []
_eski_embed = qa_memory._embed
qa_memory._embed = lambda t: (gomulen.append(t), _eski_embed(t))[1]

cagrilar = []


def adimli_t1(messages, temperature=0.2, **kw):
    cagrilar.append(messages[-1]["content"])
    return {"content": f"ANA NOKTALAR:\n- nokta\n\nCEVAP:\nAdim {len(cagrilar)} cevabi."}


M.chat_with_t1 = adimli_t1
qa_memory.QA_MAX_STEPS = 2
_eski_max = qa_memory.QA_MAX_EXAMPLES
qa_memory.QA_MAX_EXAMPLES = 1
ev = olaylar("Kira artisi ne kadar olabilir?")
qa_memory.QA_MAX_STEPS = 1
qa_memory.QA_MAX_EXAMPLES = _eski_max
qa_memory._embed = _eski_embed
tipler = [e["type"] for e in ev]
replaces = [e for e in ev if e["type"] == "replace"]
ex_ev = [e for e in ev if e["type"] == "examples"]

check("2 adim -> 2 T1 cagrisi", len(cagrilar) == 2, len(cagrilar))
check("2 replace olayi, son cevap 2. adim",
      len(replaces) == 2 and replaces[-1]["content"] == "Adim 2 cevabi.", replaces)
check("kullaniciya ANA NOKTALAR gitmez",
      all("ANA NOKTALAR" not in r["content"] for r in replaces))
check("tekrar engeli: adimlarda farkli ornek",
      len(ex_ev) == 2 and ex_ev[0]["examples"][0]["question"] != ex_ev[1]["examples"][0]["question"],
      [e["examples"] for e in ex_ev])
check("ikinci adim sorgusu 1. adim cevabini iceriyor (QA-QA)",
      any("Kira artisi" in t and "Adim 1 cevabi" in t for t in gomulen),
      [t[:60] for t in gomulen])
check("ilk adim sorgusu ara cevabi iceriyor",
      any("Kira artisi" in t and "Ara cevap." in t for t in gomulen))
qa_ev = [e for e in ev if e["type"] == "qa"]
check("qa.steps = 2", qa_ev and qa_ev[0]["qa"]["steps"] == 2)
M.chat_with_t1 = fake_t1


# ============================================================
title("10a. Ortak kirpma kurali (text_utils.clip_at_word)")
# ============================================================

from app.text_utils import clip_at_word       # noqa: E402

check("sinir altinda aynen", clip_at_word("kisa metin", 50) == "kisa metin")
check("kelime sinirindan keser",
      clip_at_word("bir iki uc dort bes alti", 12) == "bir iki uc [...]")
check("boslugu yakin degilse sert keser",
      clip_at_word("a " + "x" * 40, 20) == "a " + "x" * 18 + " [...]")
check("verifier isareti", M.verifier._truncate("birinci ikinci ucuncu", 16)
      == "birinci ikinci [...kesildi]")
check("qa_memory once bosluklari kirpar",
      qa_memory._clip("   birinci ikinci ucuncu   ", 16) == "birinci ikinci [...]")
_eski_max = M.MAX_CONTEXT_CHARS
M.MAX_CONTEXT_CHARS = 230
_sec = M.select_context_parents([{"text": "kelime " * 100}])
M.MAX_CONTEXT_CHARS = _eski_max
check("context butcesi ayni kurali kullanir",
      _sec[0][1] == clip_at_word("kelime " * 100, 230), _sec[0][1][-20:])


# ============================================================
title("10. Kesik (stream koptu) cevap hafizaya girmez")
# ============================================================

PASS = {"verifier_status": "ok", "verdict": "PASS", "confidence": 0.95}
once = len(fake.store[qa_memory.QA_INDEX])
check("remember_answer truncated -> eklenmez",
      M.remember_answer("Kesik cevap sorusu nedir?", "Yarim kalan uzun bir cevap metni...",
                        PASS, SOURCES, truncated=True) is False
      and len(fake.store[qa_memory.QA_INDEX]) == once)


def kesik_stream(messages, temperature=0.2, max_tokens=None):
    yield "delta", "Yarim kalan cevap metni burada kesildi"
    yield "done", {"finish_reason": "interrupted", "truncated": True,
                   "interrupted": "ChunkedEncodingError()"}


M.stream_chat_with_t1 = kesik_stream
ev = olaylar("Zamanasimi suresi kesilir mi?")
qa_ev = [e for e in ev if e["type"] == "qa"]
check("stream: kesik cevap saklanmaz",
      qa_ev and qa_ev[0]["qa"].get("stored") is False
      and qa_memory.qa_id_for("Zamanasimi suresi kesilir mi?")
      not in fake.store[qa_memory.QA_INDEX], qa_ev)
M.stream_chat_with_t1 = fake_stream

M.chat_with_t1 = lambda messages, temperature=0.2, **kw: {
    "content": "Yarim kalan blok cevap", "truncated": True}
r = M.chat(M.ChatRequest(message="Hak dusurucu sure nedir?"))
check("blocking: kesik cevap saklanmaz",
      r.qa and r.qa.get("stored") is False
      and qa_memory.qa_id_for("Hak dusurucu sure nedir?")
      not in fake.store[qa_memory.QA_INDEX], r.qa)
M.chat_with_t1 = fake_t1


print()
print("=" * 70)
print(f"GECEN: {passed}   KALAN: {failed}")
print("=" * 70)

sys.exit(1 if failed else 0)
