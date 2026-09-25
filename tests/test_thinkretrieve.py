"""
ThinkRetrieve olcum altyapisi testleri (OpenSearch/T1/GLM gerekmez).

    python -m tests.test_thinkretrieve

Kapsam:
    1. McNemar, esik taramasi, mod ozeti (tools/bench_run.py)
    2. modlari_calistir: bes mod, sizinti korumasi, puanlama
    3. verifier.grade_against_gold
    4. bench_gold: gurultu filtresi + altin cevap uretimi
    5. qa_decontam: filtre + denetim/silme
"""

import importlib.util
import io
import json
import os
import sys
import tempfile
from contextlib import redirect_stdout


BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if BASE not in sys.path:
    sys.path.insert(0, BASE)

os.environ.setdefault("HF_TOKEN", "test")
os.environ["GLM_API_URL"] = "http://mock/v1"
os.environ["GLM_MODEL"] = "mock"
os.environ["QA_QUERY_MODE"] = "qa"
os.environ["QA_EXCLUDE_SOURCES"] = ""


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


def yukle(ad, yol):
    spec = importlib.util.spec_from_file_location(ad, os.path.join(BASE, yol))
    modul = importlib.util.module_from_spec(spec)
    sys.modules[ad] = modul
    spec.loader.exec_module(modul)
    return modul


import numpy as np                             # noqa: E402

import app.embeddings.mursit as mursit         # noqa: E402


class Emb:
    """Kelime-torbasi vektoru (normalize): ortak kelime -> benzerlik."""

    def encode(self, text, batch_size=32):
        if isinstance(text, list):
            return np.stack([self.encode(t) for t in text])
        import hashlib
        import re
        v = np.zeros(128, dtype="float32")
        for w in re.findall(r"\w+", (text or "").lower()):
            v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 128] += 1
        n = np.linalg.norm(v)
        return v / n if n else v


mursit.get_mursit = lambda: Emb()

sys.argv = ["test"]
br = yukle("bench_run_mod", "tools/bench_run.py")


# ============================================================
title("1. McNemar, esik taramasi, mod ozeti")
# ============================================================

check("McNemar b=10 c=0 -> p=2/1024", abs(br.mcnemar_p(10, 0) - 2 / 1024) < 1e-12,
      br.mcnemar_p(10, 0))
check("McNemar b=c -> p=1", br.mcnemar_p(5, 5) == 1.0)
check("McNemar bos -> 1", br.mcnemar_p(0, 0) == 1.0)
check("McNemar simetrik", br.mcnemar_p(3, 9) == br.mcnemar_p(9, 3))

satirlar = [
    # st yanlis, tr dogru, benzerlik yuksek
    {"zorluk": "zor", "dogru_st": False, "dogru_tts": False, "dogru_rand": False,
     "dogru_sicl": False, "dogru_tr": True, "tr_benzerlik": 0.72},
    {"zorluk": "zor", "dogru_st": False, "dogru_tts": True, "dogru_rand": False,
     "dogru_sicl": False, "dogru_tr": True, "tr_benzerlik": 0.65},
    # st dogru, tr yanlis, benzerlik dusuk
    {"zorluk": "kolay", "dogru_st": True, "dogru_tts": True, "dogru_rand": True,
     "dogru_sicl": True, "dogru_tr": False, "tr_benzerlik": 0.45},
    {"zorluk": "kolay", "dogru_st": True, "dogru_tts": True, "dogru_rand": True,
     "dogru_sicl": True, "dogru_tr": True, "tr_benzerlik": 0.55},
    # puanlanamayan (altin yok)
    {"zorluk": "orta", "dogru_st": None, "dogru_tr": None},
]

tarama = {e["esik"]: e for e in br.esik_taramasi(satirlar)}
check("esik 0.60: iki soruda tr, dogruluk %100",
      tarama[0.6]["dogruluk"] == 100.0 and tarama[0.6]["tetiklenme"] == 50.0, tarama[0.6])
check("esik 0.40: her soruda tr, dogruluk %75",
      tarama[0.4]["dogruluk"] == 75.0 and tarama[0.4]["tetiklenme"] == 100.0, tarama[0.4])
check("esik 0.80: hic tr, dogruluk = st (%50)",
      tarama[0.8]["dogruluk"] == 50.0 and tarama[0.8]["tetiklenme"] == 0.0, tarama[0.8])

oz = br.mod_ozeti(satirlar)
check("mod ozeti: 5 mod", set(oz["dogruluk"]) == {"st", "tts", "sicl", "rand", "tr"},
      oz["dogruluk"])
check("mod ozeti: puanlanmayan dislanir", oz["dogruluk"]["st"]["n"] == 4)
st_tr = next(c for c in oz["karsilastirma"] if c["taban"] == "st" and c["yontem"] == "tr")
check("st->tr: yardim 2, zarar 1", (st_tr["yardim"], st_tr["zarar"]) == (2, 1), st_tr)
check("tts->tr karsilastirmasi var",
      any(c["taban"] == "tts" and c["yontem"] == "tr" for c in oz["karsilastirma"]))
check("zorluk kirilimi", oz["zorluk"]["zor"]["tr"] == 100.0 and oz["zorluk"]["zor"]["st"] == 0.0,
      oz["zorluk"])
check("mod kosulmamissa None", br.mod_ozeti([{"dogru_st": None}]) is None)

cikti = io.StringIO()
with redirect_stdout(cikti):
    br.modlari_yazdir(oz)
check("yazdirma cokmez", "THINKRETRIEVE" in cikti.getvalue())


# ============================================================
title("2. modlari_calistir")
# ============================================================

from app import qa_memory                       # noqa: E402

cagrilar = {"refine": [], "t1": [], "grade": [], "find": [], "rand": []}


class FakeQA:
    QA_MAX_EXAMPLES = 2
    QA_MAX_STEPS = 2
    qa_id_for = staticmethod(qa_memory.qa_id_for)
    build_sicl_messages = staticmethod(qa_memory.build_sicl_messages)

    @staticmethod
    def find_similar(soru, k=None, min_similarity=None, exclude_ids=None, draft=None):
        cagrilar["find"].append({"k": k, "min": min_similarity,
                                 "exclude": list(exclude_ids or []), "draft": draft})
        havuz = [{"qa_id": f"e{i}", "question": f"Ornek {i}?", "answer": f"Cozum {i}",
                  "similarity": 0.9 - i * 0.1} for i in range(5)]
        return [e for e in havuz if e["qa_id"] not in (exclude_ids or [])][: (k or 5)]

    @staticmethod
    def random_examples(k=None, exclude_ids=None):
        cagrilar["rand"].append(list(exclude_ids or []))
        return [{"qa_id": "r1", "question": "Rastgele?", "answer": "Rastgele cozum"}]


class T1Err(Exception):
    pass


def fake_refine(soru, context, cevap, ornekler):
    cagrilar["refine"].append([e["qa_id"] for e in ornekler])
    return f"{cevap}+{len(ornekler)}", ornekler[:2], None, ""


def fake_t1(messages, temperature=0.2):
    cagrilar["t1"].append(messages[-1]["content"])
    return {"content": "SICL cevabi"}


def fake_grade(soru, altin, cevap):
    cagrilar["grade"].append(cevap)
    return {"dogru": "+" in cevap or cevap == "SICL cevabi", "puan": 1.0,
            "gerekce": "", "durum": "ok"}


bag = {"qa_memory": FakeQA, "refine_step": fake_refine, "chat_with_t1": fake_t1,
       "T1Error": T1Err, "grade": fake_grade, "SYSTEM_PROMPT": "S",
       "build_user_prompt": lambda c, q: f"CTX:{c}\nQ:{q}"}

kayit = {"soru": "Fesih nasil yapilir?", "altin_cevap": "Yazili bildirimle."}
out = br.modlari_calistir(kayit, "baglam", "ST", ["st", "tts", "sicl", "rand", "tr"], bag)

kendi = qa_memory.qa_id_for(kayit["soru"])
check("tum modlar cevap uretti",
      all(out.get(f"cevap_{m}") for m in ("tts", "sicl", "rand", "tr")), out.keys())
check("tts orneksiz", cagrilar["refine"][0] == [])
check("rand kendi sorusunu dislar", cagrilar["rand"][0] == [kendi])
check("sicl: 3 ornek, esiksiz, kendi dislanir",
      cagrilar["find"][0]["k"] == 3 and cagrilar["find"][0]["min"] == -1.0
      and kendi in cagrilar["find"][0]["exclude"] and len(out["sicl_ornek"]) == 3,
      cagrilar["find"][0])
check("sicl ornekleri ilk istekte", "BENZER SORULAR" in cagrilar["t1"][0])
tr_find = cagrilar["find"][1:]
check("tr: 2 adim", len(tr_find) == 2 and out["cevap_tr"] == "ST+5+3", (tr_find, out.get("cevap_tr")))
check("tr: ilk adim sorgusu ara cevapla (QA-QA)", tr_find[0]["draft"] == "ST")
check("tr: ikinci adim onceki orneklere kapali",
      {"e0", "e1"} <= set(tr_find[1]["exclude"]), tr_find[1])
check("tr: esiksiz calisir, benzerlik kaydedilir",
      tr_find[0]["min"] == -1.0 and out["tr_benzerlik"] == 0.9)
check("5 mod puanlandi", len(cagrilar["grade"]) == 5 and out["dogru_tr"] is True)
check("st de puanlandi", out["dogru_st"] is False)


def kotu_refine(*a):
    raise T1Err("HTTP 503")


bag2 = dict(bag, refine_step=kotu_refine)
out2 = br.modlari_calistir(kayit, "baglam", "ST", ["st", "tts"], bag2)
check("T1 hatasi -> hata_tts + dogru_tts None",
      out2.get("hata_tts") and out2["dogru_tts"] is None, out2)


# ============================================================
title("3. grade_against_gold")
# ============================================================

from app import verifier, glm_client            # noqa: E402

_eski = glm_client.chat_json
glm_client.chat_json = lambda *a, **k: (True, {"dogru": True, "puan": 0.9, "gerekce": "ayni"}, None)
g = verifier.grade_against_gold("S?", "Altin", "Cevap")
check("dogru cevap", g["dogru"] is True and g["puan"] == 0.9 and g["durum"] == "ok", g)
glm_client.chat_json = lambda *a, **k: (True, {"ok": 1}, None)
check("karar alani yok -> None", verifier.grade_against_gold("S?", "A", "C")["dogru"] is None)
glm_client.chat_json = lambda *a, **k: (False, None, "rate_limited_minute: x")
g = verifier.grade_against_gold("S?", "A", "C")
check("GLM hatasi -> None + durum", g["dogru"] is None and g["durum"].startswith("rate"), g)
glm_client.chat_json = _eski
check("altin yok -> None", verifier.grade_against_gold("S?", "", "C")["dogru"] is None)
check("bos cevap -> yanlis", verifier.grade_against_gold("S?", "A", " ")["dogru"] is False)


# ============================================================
title("4. bench_gold")
# ============================================================

gold = yukle("bench_gold_mod", "tools/bench_gold.py")
bg = yukle("bench_generate_mod", "tools/bench_generate.py")

gurultu = [
    {"soru": "İkinci öğrenme faaliyetinin başladığı sayfa numarası kaçtır?", "kaynak_metin": "..."},
    {"soru": "Bu modülü alabilmek için önceden hangi modül alınmalıdır?", "kaynak_metin": "..."},
    {"soru": "Materyal hangi kurumca dağıtılır?",
     "kaynak_metin": "Millî Eğitim Bakanlığınca ücretsiz olarak verilmiştir."},
]
temiz = [
    {"soru": "Devletin taraf olduğu ilişkiler hangi şartla kamu hukukuna girer?",
     "kaynak_metin": "Devlet kamu gücüne dayanarak hareket ediyorsa...", "beklenen_bolum": "AMAÇ"},
    {"soru": "Tahliye davası hangi mahkemede görülür?",
     "kaynak_metin": "Sulh hukuk mahkemesi...", "beklenen_bolum": "ÖLÇME VE DEĞERLENDİRME"},
]
check("gurultu yakalanir", all(gold.gurultu_mu(k, bg) for k in gurultu),
      [gold.gurultu_mu(k, bg) for k in gurultu])
check("gercek soru bolum adina ragmen elenmez",
      not any(gold.gurultu_mu(k, bg) for k in temiz), [gold.gurultu_mu(k, bg) for k in temiz])

glm_client.chat_json = lambda *a, **k: (True, {"altin_cevap": "Yazili bildirimle yapilir.", "cevaplanabilir": True}, None)
check("altin uretimi", gold.altin_uret({"soru": "S?", "kaynak_metin": "m"}) == ("Yazili bildirimle yapilir.", None))
glm_client.chat_json = lambda *a, **k: (True, {"altin_cevap": "", "cevaplanabilir": False}, None)
check("cevaplanamaz -> hata", gold.altin_uret({"soru": "S?", "kaynak_metin": "m"})[1] == "metin soruyu cevaplamiyor")
glm_client.chat_json = _eski

# uc uca: gecici benchmark klasorunde
tmp = tempfile.mkdtemp()
gold.OUT_DIR = tmp
with open(os.path.join(tmp, "dataset.jsonl"), "w", encoding="utf-8") as f:
    for i, k in enumerate(gurultu[:1] + temiz, start=1):
        f.write(json.dumps({"id": f"q{i:04d}", "keep": 1, **k}, ensure_ascii=False) + "\n")
glm_client.chat_json = lambda *a, **k: (True, {"altin_cevap": "Altin cevap metni burada.", "cevaplanabilir": True}, None)
glm_client.is_enabled = lambda: True
sys.argv = ["bench_gold", "--drop-noise", "--rpm", "0"]
with redirect_stdout(io.StringIO()):
    gold.main()
glm_client.chat_json = _eski
yazilan = [json.loads(s) for s in open(os.path.join(tmp, "dataset.jsonl"), encoding="utf-8")]
check("gurultu keep=0", yazilan[0]["keep"] == 0 and "gurultu" in yazilan[0]["elenme_sebebi"])
check("digerlerine altin cevap", all(k.get("altin_cevap") for k in yazilan[1:]))
check("elenmis soruya altin cevap uretilmez", not yazilan[0].get("altin_cevap"))
check("review CSV yazildi (altin_cevap sutunu)",
      "altin_cevap" in open(os.path.join(tmp, "dataset_review.csv"), encoding="utf-8-sig").readline())
check("yedek alindi", any(".bak." in f for f in os.listdir(tmp)))


# ============================================================
title("5. qa_decontam")
# ============================================================

dc = yukle("qa_decontam_mod", "tools/qa_decontam.py")

degerlendirme = [
    {"id": "q1", "soru": "Kira sozlesmesi nasil feshedilir?", "altin_cevap": "Yazili bildirimle feshedilir."},
    {"id": "q2", "soru": "Temyiz suresi ne kadardir?", "altin_cevap": "Iki haftadir."},
]
filtre = dc.DekontaminasyonFiltresi(degerlendirme, esik=0.90)
t, b, y = filtre.kontrol("Kira sözleşmesi nasıl feshedilir", "baska cevap")
check("tam eslesme (normalize) yakalanir", not t and y == "tam-eslesme")
t, b, y = filtre.kontrol("Kira sozlesmesi nasil feshedilir ki?", "Yazili bildirimle feshedilir.")
check("parafraz (>0.90) yakalanir", not t and b > 0.9, b)
t, b, y = filtre.kontrol("Tapu tescili nasil yapilir?", "Tapu mudurlugunde yapilir.")
check("farkli soru gecer", t, b)

# denetim/silme: sahte OpenSearch
class DC:
    def __init__(self):
        self.store = {}
        self.indices = type("I", (), {"exists": lambda s, index: True})()
        self.silinen = []

    def search(self, index, body):
        q = body["query"]
        if "term" in q:
            return {"hits": {"hits": [{"_source": {"qa_id": i}} for i, d in self.store.items()
                                      if d["source"] == q["term"]["source"]]}}
        v = np.array(q["knn"]["embedding"]["vector"])
        hits = sorted(({"_score": (1 + float(v @ np.array(d["embedding"]))) / 2,
                        "_source": d} for d in self.store.values()),
                      key=lambda h: -h["_score"])
        return {"hits": {"hits": hits[:body["size"]]}}


fc = DC()
emb = Emb()
for qid, q, a, src in [
    ("x1", "Kira sozlesmesi nasil feshedilir ki?", "Yazili bildirimle feshedilir.", "generated"),
    ("x2", "Tapu tescili nasil yapilir?", "Tapu mudurlugunde yapilir.", "generated"),
    ("x3", "Temyiz suresi ne kadardir?", "Iki haftadir.", "benchmark"),
]:
    fc.store[qid] = {"qa_id": qid, "question": q, "source": src,
                     "embedding": emb.encode(qa_memory.corpus_text(q, a)).tolist()}

qa_memory._client = lambda: fc
dc.degerlendirme_sorulari = lambda yol=None: degerlendirme
silinen = []
qa_memory.delete_examples = lambda ids: (silinen.extend(ids), len(ids))[1]

sys.argv = ["qa_decontam"]
with redirect_stdout(io.StringIO()) as cikti:
    dc.main()
metin = cikti.getvalue()
check("denetim modu silmez", silinen == [])
check("denetim tablosu", "DENETIM" in metin and "ortalama" in metin, metin[:300])

sys.argv = ["qa_decontam", "--apply"]
with redirect_stdout(io.StringIO()):
    dc.main()
check("parafraz ve tam eslesme silindi, farkli kaldi",
      set(silinen) == {"x1", "x3"}, silinen)

silinen.clear()
del fc.store["x1"]
del fc.store["x3"]
fc.store["x4"] = {"qa_id": "x4", "question": "Alakasiz benchmark sorusu", "source": "benchmark",
                  "embedding": emb.encode("zzz yyy").tolist()}
sys.argv = ["qa_decontam", "--drop-source", "benchmark", "--apply"]
with redirect_stdout(io.StringIO()):
    dc.main()
check("--drop-source benchmark hepsini siler", silinen == ["x4"], silinen)


print()
print("=" * 70)
print(f"GECEN: {passed}   KALAN: {failed}")
print("=" * 70)

sys.exit(1 if failed else 0)
