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
    BUTCE = 10_000
    qa_id_for = staticmethod(qa_memory.qa_id_for)
    build_sicl_messages = staticmethod(qa_memory.build_sicl_messages)
    _clip = staticmethod(qa_memory._clip)

    @classmethod
    def refine_context_budget(cls, soru, sp=None, n_examples=None, draft=None):
        return cls.BUTCE + (500 if n_examples == 0 else 0)

    @classmethod
    def sicl_context_budget(cls, soru, sp, fn, n_examples=3):
        return cls.BUTCE + 200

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


gorulen_context = []


def fake_refine(soru, context, cevap, ornekler):
    cagrilar["refine"].append([e["qa_id"] for e in ornekler])
    gorulen_context.append(context)
    return f"{cevap}+{len(ornekler)}", ornekler[:2], None, ""


def fake_t1(messages, temperature=0.2):
    icerik = messages[-1]["content"]
    cagrilar["t1"].append(icerik)
    gorulen_context.append(icerik)
    return {"content": "SICL cevabi" if "BENZER SORULAR" in icerik else "ST2"}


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
check("T1 hatasi -> ayni payda: cevap = st, yedek isaretli, puan st'den",
      out2.get("hata_tts") and out2.get("yedek_tts") is True
      and out2["cevap_tts"] == "ST" and out2["dogru_tts"] == out2["dogru_st"], out2)


# ------------------------------------------------------------
title("2b. Mod adaleti: ortak context, yedek, tr adimlari (bulgu 8)")
# ------------------------------------------------------------

for v in cagrilar.values():
    v.clear()
gorulen_context.clear()

FakeQA.BUTCE = 60
uzun_ctx = "[KAYNAK 1] " + "kelime " * 60        # ~430 karakter
out3 = br.modlari_calistir(kayit, uzun_ctx, "ST", ["st", "tts", "sicl", "rand", "tr"], bag)
FakeQA.BUTCE = 10_000
check("esit context: en kucuk butceye kirpildi",
      out3["mod_context"] <= 60 and out3["mod_context"] < len(uzun_ctx), out3["mod_context"])
check("esit context: st bu context'le yeniden uretildi",
      out3.get("st_yeniden") and out3.get("cevap_st") == "ST2", out3.get("cevap_st"))
refine_ctx = [c for c in gorulen_context if not c.startswith(("CTX", "\n", "Aşağıda"))]
check("ikinci tur modlari AYNI context'i gordu",
      len(set(refine_ctx)) == 1 and len(refine_ctx[0]) == out3["mod_context"],
      [len(c) for c in refine_ctx])
check("ikinci tur ara cevabi yeni st", out3["cevap_tts"] == "ST2+0", out3["cevap_tts"])
check("sicl de ayni kirpilmis context'le",
      all(uzun_ctx not in c for c in cagrilar["t1"]))

out4 = br.modlari_calistir(kayit, uzun_ctx, "ST", ["st", "tts"], bag, esit_context=False)
check("--context canli: st yeniden uretilmez, context kirpilmaz",
      not out4.get("st_yeniden") and out4["mod_context"] == len(uzun_ctx))


class TekAdimHata(FakeQA):
    QA_MAX_STEPS = 2


adimlar = []


def ikinci_adimda_hata(soru, context, cevap, ornekler):
    adimlar.append(1)
    if len(adimlar) == 2:
        raise T1Err("HTTP 503")
    return f"{cevap}+{len(ornekler)}", ornekler[:2], None, ""


out5 = br.modlari_calistir(kayit, "baglam", "ST", ["st", "tr"],
                           dict(bag, qa_memory=TekAdimHata, refine_step=ikinci_adimda_hata))
check("tr 2. adim hatasi: 1. adimin cevabi korunur",
      out5["cevap_tr"] == "ST+5" and out5.get("tr_hata_adim") == 2
      and not out5.get("yedek_tr"), out5)
check("tr adim benzerlikleri kaydedilir",
      out5["tr_benzerlikler"] == [[0.9, 0.8]] and out5["tr_adim"] == 1, out5.get("tr_benzerlikler"))


class BosHafiza(FakeQA):
    @staticmethod
    def find_similar(*a, **k):
        return []


for v in cagrilar.values():
    v.clear()
out6 = br.modlari_calistir(kayit, "baglam", "ST", ["st", "tr"], dict(bag, qa_memory=BosHafiza))
check("ornek yoksa tr = st (ikinci tur yok), tek puanlama",
      out6["cevap_tr"] == "ST" and out6["tr_adim"] == 0
      and out6["dogru_tr"] == out6["dogru_st"] and len(cagrilar["grade"]) == 1,
      (out6, cagrilar["grade"]))

# Durust esik taramasi: 2. ornek esigin altindaysa belirsiz
tarama2 = {e["esik"]: e for e in br.esik_taramasi([
    {"dogru_st": False, "dogru_tr": True, "tr_benzerlikler": [[0.72, 0.65]]},
    {"dogru_st": False, "dogru_tr": True, "tr_benzerlikler": [[0.72, 0.41]]},
    {"dogru_st": True, "dogru_tr": False, "tr_benzerlikler": [[0.30, 0.20]]},
    {"dogru_st": True, "dogru_tr": True, "tr_benzerlikler": []},
])}
check("esik 0.60: kullanilan ornegi esik alti olan soru belirsiz",
      tarama2[0.6]["belirsiz"] == 1 and tarama2[0.6]["n"] == 3
      and tarama2[0.6]["tetiklenme"] == round(100 / 3, 1), tarama2[0.6])
check("esik 0.40: iki ornek de gecer -> tr",
      tarama2[0.4]["belirsiz"] == 0 and tarama2[0.4]["tetiklenme"] == 50.0, tarama2[0.4])
check("esik 0.80: hic tetiklenmez, belirsiz yok",
      tarama2[0.8]["tetiklenme"] == 0.0 and tarama2[0.8]["belirsiz"] == 0, tarama2[0.8])

oz2 = br.mod_ozeti([{"dogru_st": True, "dogru_tts": True, "yedek_tts": True, "mod_context": 4000},
                    {"dogru_st": False, "dogru_tts": False, "mod_context": 5000}])
check("mod ozeti yedek sayisini ve ortak context'i raporlar",
      oz2["dogruluk"]["tts"]["yedek"] == 1 and oz2["mod_context_ortalama"] == 4500, oz2)


# ------------------------------------------------------------
title("2c. Resume / yeniden puanlama (bulgu 2 ve 3)")
# ------------------------------------------------------------

bd = sys.modules.get("bench_data") or yukle("bench_data", "tools/bench_data.py")

k1 = {"id": "q0001", "soru": "Fesih nasil yapilir?", "altin_cevap": "Yazili.",
      "beklenen_chunk_id": "c1", "beklenen_parent_id": "p1"}
tam = {"id": "q0001", "veri_imza": bd.soru_imzasi(k1), "altin_imza": bd.altin_imzasi(k1),
       "cevap": "ST", "modlar": ["st", "tr"], "dogru_st": True, "dogru_tr": False,
       "cevap_tr": "TR"}
check("tamam", br.satir_durumu(tam, k1, ["st", "tr"], True) == "tamam")
check("satir yok -> yeni", br.satir_durumu(None, k1, ["st"], True) == "yeni")
yeni_set = dict(k1, soru="Baska bir soru mu?")
check("ayni id, farkli soru (veri seti yeniden uretildi) -> yeni",
      br.satir_durumu(tam, yeni_set, ["st", "tr"], True) == "yeni")
check("puanlama basarisiz -> yalnizca puanla",
      br.satir_durumu(dict(tam, dogru_tr=None, puan_durum_tr="rate_limited_day: x"),
                      k1, ["st", "tr"], True) == "puanla")
check("altin cevap duzeltildi -> puanla",
      br.satir_durumu(tam, dict(k1, altin_cevap="Duzeltilmis altin."), ["st", "tr"], True) == "puanla")
check("yeni mod istendi -> yeni",
      br.satir_durumu(tam, k1, ["st", "tr", "tts"], True) == "yeni")
check("T1 hatasi -> yeni", br.satir_durumu(dict(tam, hata_t1="x"), k1, ["st"], True) == "yeni")
check("yargic kotaya takildi, modlar kosulmamis -> yeni",
      br.satir_durumu(dict({k: v for k, v in tam.items() if k != "modlar"},
                           verifier_status="rate_limited"), k1, [], True) == "yeni")
check("yargic kotaya takildi ama modlar puanli -> satir atilmaz",
      br.satir_durumu(dict(tam, verifier_status="rate_limited"), k1, ["st", "tr"], True) == "tamam")
check("juri modeli degisti -> puanla (yarim --regrade --resume ile tamamlanir)",
      br.satir_durumu(dict(tam, juri="eski-model"), k1, ["st", "tr"], True, juri="yeni-model") == "puanla"
      and br.satir_durumu(dict(tam, juri="yeni-model"), k1, ["st", "tr"], True, juri="yeni-model") == "tamam")
check("st yeniden uretilemediyse (hata_st) -> yeni",
      br.satir_durumu(dict(tam, hata_st="HTTP 503"), k1, ["st", "tr"], True) == "yeni")

for v in cagrilar.values():
    v.clear()
yp = br.yeniden_puanla(dict(tam, dogru_tr=None, puan_durum_tr="rate_limited_day: x"),
                       dict(k1, altin_cevap="Yeni altin."), fake_grade)
check("yeniden puanlama: T1 yok, kayitli cevaplar puanlanir",
      cagrilar["grade"] == ["ST", "TR"] and cagrilar["t1"] == [] and cagrilar["refine"] == [])
check("yeniden puanlama: hata kodu temizlenir, altin imzasi guncellenir",
      yp["puan_durum_tr"] is None and yp["altin_imza"] == bd.altin_imzasi(dict(k1, altin_cevap="Yeni altin.")))
for v in cagrilar.values():
    v.clear()
yp2 = br.yeniden_puanla(dict(tam, st_yeniden=True, cevap_st="ST_KISA"), k1, fake_grade, juri="m1")
check("yeniden puanlama: esit context'te st = yeniden uretilen cevap",
      cagrilar["grade"][0] == "ST_KISA" and yp2["juri"] == "m1", cagrilar["grade"])

tmp_sonuc = tempfile.mkdtemp()
yol = os.path.join(tmp_sonuc, "results.jsonl")
with open(yol, "w", encoding="utf-8") as f:
    for r in [dict(tam, dogru_tr=None), dict(tam, dogru_tr=True),
              {"id": "q0002", "veri_imza": "eski", "rank": 1}]:
        f.write(json.dumps(r) + "\n")
guncel, bayat = bd.guncel_satirlar(bd.sonuclari_oku(yol), [k1, dict(k1, id="q0002", soru="Yeni soru?")])
check("ozet: ayni id icin SON satir, imzasi tutmayan disarida",
      len(guncel) == 1 and guncel[0]["dogru_tr"] is True and bayat == 1, (guncel, bayat))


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


# ------------------------------------------------------------
title("4b. Ortak veri seti okuyucusu (bulgu 4 ve 9)")
# ------------------------------------------------------------

import csv                                       # noqa: E402

bd = yukle("bench_data", "tools/bench_data.py")

check("keep: FALSE / 0.0 / hayir -> ele",
      [bd.keep_coz(v) for v in ("FALSE", "0.0", "hayır", "0", False, 0)] == [False] * 6)
check("keep: TRUE / 1 / evet -> tut",
      [bd.keep_coz(v, False) for v in ("TRUE", "1", "evet", 1.0)] == [True] * 4)
check("keep: bos hucre -> JSONL'deki karar",
      bd.keep_coz("", True) is True and bd.keep_coz("  ", False) is False
      and bd.keep_coz(None, False) is False)

tmp2 = tempfile.mkdtemp()
with open(os.path.join(tmp2, "dataset.jsonl"), "w", encoding="utf-8") as f:
    for r in [{"id": "q0001", "soru": "Fesih nasil olur?", "altin_cevap": "YANLIS altin.", "keep": 1},
              {"id": "q0002", "soru": "Temyiz suresi nedir?", "altin_cevap": "Iki hafta.", "keep": 0},
              {"id": "q0003", "soru": "Istinaf nedir?", "keep": 1}]:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
with open(os.path.join(tmp2, "dataset_review.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["id", "keep", "soru", "altin_cevap", "not"])
    w.writeheader()
    w.writerow({"id": "q0001", "keep": "1", "soru": "Fesih nasil olur?",
                "altin_cevap": "DUZELTILMIS altin cevap.", "not": "kontrol edildi"})
    w.writerow({"id": "q0002", "keep": "", "soru": "", "altin_cevap": ""})
    w.writerow({"id": "q0003", "keep": "FALSE", "soru": "", "altin_cevap": ""})

with open(os.path.join(tmp2, "dataset_review.csv"), encoding="utf-8-sig", newline="") as f:
    satirlar_csv = list(csv.DictReader(f))


def csv_yaz_test(satirlar_csv):
    with open(os.path.join(tmp2, "dataset_review.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(satirlar_csv[0]))
        w.writeheader()
        w.writerows(satirlar_csv)


satirlar_csv[0]["altin_cevap"] = "Satir 1.\nSatir 2."
csv_yaz_test(satirlar_csv)
check("CSV duzeltmesinde satir sonlari korunur",
      bd.veri_seti_oku(tmp2)[0][0]["altin_cevap"] == "Satir 1.\nSatir 2.")
satirlar_csv[0]["altin_cevap"] = "DUZELTILMIS altin cevap."
csv_yaz_test(satirlar_csv)

aktif, bilgi = bd.veri_seti_oku(tmp2)
check("CSV duzeltmesi okunur, bos keep JSONL kararini korur, FALSE eler",
      [k["id"] for k in aktif] == ["q0001"] and aktif[0]["altin_cevap"] == "DUZELTILMIS altin cevap."
      and bilgi["duzeltilen"]["altin_cevap"] == 1 and bilgi["elenen"] == 2, (aktif, bilgi))

# bench_gold CSV'yi yeniden yazarken duzeltmeyi ve ek sutunu korur
gold.OUT_DIR = tmp2
glm_client.chat_json = lambda *a, **k: (True, {"altin_cevap": "Uretilen altin cevap metni.", "cevaplanabilir": True}, None)
sys.argv = ["bench_gold", "--rpm", "0"]
with redirect_stdout(io.StringIO()):
    gold.main()
glm_client.chat_json = _eski
with open(os.path.join(tmp2, "dataset_review.csv"), encoding="utf-8-sig", newline="") as f:
    csv_sonra = {r["id"]: r for r in csv.DictReader(f)}
jsonl_sonra = {r["id"]: r for r in bd.jsonl_oku(os.path.join(tmp2, "dataset.jsonl"))}
check("bench_gold: CSV'deki altin duzeltmesi silinmez, JSONL'ye de islenir",
      csv_sonra["q0001"]["altin_cevap"] == "DUZELTILMIS altin cevap."
      and jsonl_sonra["q0001"]["altin_cevap"] == "DUZELTILMIS altin cevap.", csv_sonra["q0001"])
check("bench_gold: CSV'deki ek sutun (not) korunur",
      csv_sonra["q0001"].get("not") == "kontrol edildi", list(csv_sonra["q0001"]))
check("bench_gold: elenmis soruya altin uretilmez",
      not jsonl_sonra["q0003"].get("altin_cevap") and csv_sonra["q0003"]["keep"] == "0")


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

# Altin cevabi OLMAYAN test sorusu: eskiden test tarafi yalniz soru,
# hafiza tarafi soru+cevap kodlaniyordu ve yakin ifade kaciyordu.
altinsiz = [{"id": "q9", "soru": "Tapu iptal davasi hangi mahkemede acilir?",
             "beklenen_parent_id": "p9", "beklenen_chunk_id": "c9"}]
f2 = dc.DekontaminasyonFiltresi(altinsiz, esik=0.90)
uzun = "Asliye hukuk mahkemesi gorevlidir; tasinmazin bulundugu yer mahkemesi yetkilidir. " * 3
eski_yontem = float(np.dot(Emb().encode(altinsiz[0]["soru"]),
                           Emb().encode(qa_memory.corpus_text(
                               "Tapu iptal davasi hangi mahkemede acilir acaba?", uzun))))
t, b, y = f2.kontrol("Tapu iptal davasi hangi mahkemede acilir acaba?", uzun)
check("altinsiz test sorusunda yakin ifade yakalanir (soru<->soru)",
      not t and b > 0.9 and eski_yontem < 0.9, (b, round(eski_yontem, 3)))
check("altin pasajlar qa_seed icin isaretli",
      f2.altin_parentlar == {"p9"} and f2.altin_chunklar == {"c9"})


# denetim/silme: sahte OpenSearch (match_all / must_not + search_after)
class DC:
    def __init__(self):
        self.store = {}
        self.indices = type("I", (), {"exists": lambda s, index: True})()

    @staticmethod
    def _uyar(d, q):
        if "match_all" in q:
            return True
        for kosul in q["bool"].get("must_not", []):
            if "term" in kosul and all(d.get(f) == v for f, v in kosul["term"].items()):
                return False
            if "terms" in kosul and all(d.get(f) in v for f, v in kosul["terms"].items()):
                return False
        return True

    def search(self, index, body):
        docs = sorted((d for d in self.store.values() if self._uyar(d, body["query"])),
                      key=lambda d: d["qa_id"])
        if body.get("search_after"):
            docs = [d for d in docs if d["qa_id"] > body["search_after"][0]]
        return {"hits": {"hits": [{"_source": d, "sort": [d["qa_id"]]}
                                  for d in docs[:body["size"]]]}}


fc = DC()
for qid, q, a, src in [
    ("x1", "Kira sozlesmesi nasil feshedilir ki?", "Yazili bildirimle feshedilir.", "generated"),
    ("x2", "Tapu tescili nasil yapilir?", "Tapu mudurlugunde yapilir.", "generated"),
    ("x3", "Temyiz suresi ne kadardir?", "Iki haftadir.", "benchmark"),
]:
    fc.store[qid] = {"qa_id": qid, "question": q, "answer": a, "source": src}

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

check("hafiza sayfalanarak okunur",
      [h["qa_id"] for h in dc.hafiza_kayitlari(sayfa=2)] == ["x1", "x2", "x3"])

# bench_run on kontrolu: aranabilir ornekler (dislanan kaynak haric)
qa_memory.QA_EXCLUDE_SOURCES = ["benchmark"]
on = dc.sizinti_on_kontrol(degerlendirme)
qa_memory.QA_EXCLUDE_SOURCES = []
check("on kontrol: yalnizca aranabilir sizinti (x1), dislanan benchmark (x3) sayilmaz",
      [(t_id, q_id) for t_id, q_id, _, _ in on] == [("q1", "x1")], on)
fc.store["x1"]["status"] = "pending"
check("on kontrol: onay bekleyen ornek de sayilmaz",
      [q_id for _, q_id, _, _ in dc.sizinti_on_kontrol(degerlendirme)] == ["x3"])
fc.store["x1"].pop("status")

sys.argv = ["qa_decontam", "--apply"]
with redirect_stdout(io.StringIO()):
    dc.main()
check("parafraz ve tam eslesme silindi, farkli kaldi",
      set(silinen) == {"x1", "x3"}, silinen)

silinen.clear()
del fc.store["x1"]
del fc.store["x3"]
fc.store["x4"] = {"qa_id": "x4", "question": "Alakasiz benchmark sorusu", "source": "benchmark",
                  "answer": "zzz yyy"}
sys.argv = ["qa_decontam", "--drop-source", "benchmark", "--apply"]
with redirect_stdout(io.StringIO()):
    dc.main()
check("--drop-source benchmark hepsini siler", silinen == ["x4"], silinen)


print()
print("=" * 70)
print(f"GECEN: {passed}   KALAN: {failed}")
print("=" * 70)

sys.exit(1 if failed else 0)
