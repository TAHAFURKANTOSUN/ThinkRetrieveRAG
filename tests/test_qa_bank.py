"""
Ornek bankasi (bank/ornek_bankasi.md, tools/qa_bank.py) testleri.
OpenSearch ve embedding modeli gerekmez (ikisi de sahte).

    python -m tests.test_qa_bank

Kapsam:
    1. Okuma ve bicim denetimi (eksik alan, zorluk, tekrar, atif)
    2. Gercek banka: bicim hatasi yok, degerlendirme setine sizinti yok
    3. Sozcuk duzeyi denetim: tam eslesme, kopya, altin cevap
    4. Embedding denetimi (kosinus > esik)
    5. Yukleme: source=bank, onay durumu, baska kaynagi ezmeme, --replace
    6. Istemde kirpma "Sonuc" adimini korur
"""

import hashlib
import importlib.util
import os
import sys
import tempfile


BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if BASE not in sys.path:
    sys.path.insert(0, BASE)

os.environ.setdefault("HF_TOKEN", "test")
os.environ["QA_ENABLED"] = "true"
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


TMP = tempfile.mkdtemp(prefix="qa_bank_test_")


def yaz(ad, metin):
    yol = os.path.join(TMP, ad)
    with open(yol, "w", encoding="utf-8") as f:
        f.write(metin)
    return yol


# ------------------------------------------------------------
# Sahte bagimliliklar
# ------------------------------------------------------------

import numpy as np                              # noqa: E402

import app.embeddings.mursit as mursit          # noqa: E402


class FakeEmbedding:
    """Ilk kelimeye gore vektor: ayni ilk kelime -> kosinus 1."""

    def encode(self, text, batch_size=32):
        v = np.zeros(64, dtype="float32")
        ilk = (text or " ").split()[0].lower()
        v[int(hashlib.md5(ilk.encode()).hexdigest(), 16) % 64] = 1.0
        return v


mursit.get_mursit = lambda: FakeEmbedding()


class NotFound(Exception):
    pass


class FakeIndices:

    def __init__(self, store):
        self.store = store
        self.refreshed = 0

    def exists(self, index):
        return index in self.store

    def create(self, index, body):
        self.store.setdefault(index, {})

    def put_mapping(self, index, body):
        pass

    def refresh(self, index):
        self.refreshed += 1


class FakeClient:

    def __init__(self):
        self.store = {}
        self.indices = FakeIndices(self.store)

    def index(self, index, id, body, refresh=False):
        self.store.setdefault(index, {})[id] = dict(body)

    def get(self, index, id, _source_includes=None):
        doc = self.store.get(index, {}).get(id)
        if doc is None:
            raise NotFound(id)
        return {"_source": dict(doc)}

    def delete_by_query(self, index, body, refresh=False):
        n = 0
        for i in body["query"]["terms"]["qa_id"]:
            if self.store.get(index, {}).pop(i, None) is not None:
                n += 1
        return {"deleted": n}

    def search(self, index, body):
        q = body.get("query") or {}
        docs = list(self.store.get(index, {}).values())
        if "term" in q:
            (f, v), = q["term"].items()
            docs = [d for d in docs if d.get(f) == v]
        if body.get("size") == 0:
            kaynak = {}
            for d in docs:
                kaynak[d.get("source")] = kaynak.get(d.get("source"), 0) + 1
            return {"aggregations": {
                "kaynak": {"buckets": [{"key": k, "doc_count": n}
                                       for k, n in kaynak.items()]},
                "kullanim": {"value": 0}, "kullanilan": {"doc_count": 0},
                "bekleyen": {"doc_count": 0}, "farkli_mod": {"doc_count": 0},
            }}
        return {"hits": {"hits": [{"_source": d} for d in docs]}}


fake = FakeClient()

import app.opensearch.client as osc             # noqa: E402

osc.get_client = lambda: fake

from app import qa_memory                       # noqa: E402

spec = importlib.util.spec_from_file_location(
    "tools_qa_bank", os.path.join(BASE, "tools", "qa_bank.py"))
qb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qb)


def ornek(kimlik, soru, konu="usul", zorluk="orta", hukum=None, sonuc=None):
    return (
        f"## {kimlik} · {konu} · {zorluk}\n"
        f"**Soru:** {soru}\n"
        f"**İlgili hüküm:** {hukum or 'HMK m. 6: Genel yetkili mahkeme davalının yerleşim yeri mahkemesidir.'}\n"
        f"**Şartlar:** Kanunda özel veya kesin yetki kuralı bulunmamalıdır.\n"
        f"**Uygulama:** Davalının yerleşim yeri esas alınır ve dava orada açılır.\n"
        f"**Sonuç:** {sonuc or 'Dava davalının yerleşim yerinde açılır.'}\n\n"
    )


# ============================================================
title("1. Okuma ve bicim denetimi")
# ============================================================

S1 = "Ankara'da oturan bir alacaklı, İzmir'de oturan borçluya karşı nerede dava açar?"
S2 = "Bir kiracı kirayı ödemezse kiraya veren hangi süreyi vererek sözleşmeyi feshedebilir?"

metin = (
    "# Baslik\n\nAciklama metni yok sayilir.\n\n"
    + ornek("x001", S1)
    + ornek("x002", S2, zorluk="zor").replace(
        "**Uygulama:** Davalının yerleşim yeri esas alınır ve dava orada açılır.",
        "**Uygulama:** Davalının yerleşim yeri esas alınır\nve dava orada açılır.")
)
ornekler, hatalar = qb.bankayi_oku(yaz("iyi.md", metin))
check("iki ornek okunur, aciklama atlanir", len(ornekler) == 2 and hatalar == [],
      (len(ornekler), hatalar))
check("alanlar ve baslik bilgisi",
      ornekler[0]["id"] == "x001" and ornekler[0]["konu"] == "usul"
      and ornekler[1]["zorluk"] == "zor" and ornekler[0]["soru"] == S1)
check("cok satirli alan birlestirilir",
      ornekler[1]["uygulama"] == "Davalının yerleşim yeri esas alınır ve dava orada açılır.",
      ornekler[1]["uygulama"])
cozum = qb.cozum_metni(ornekler[0])
check("cozum metni dort adim, sirali",
      cozum.split("\n")[0].startswith("İlgili hüküm: HMK m. 6")
      and cozum.split("\n")[-1] == "Sonuç: Dava davalının yerleşim yerinde açılır."
      and len(cozum.split("\n")) == 4, cozum)
check("temiz bankada hata yok", qb.dogrula(ornekler)[0] == [])

kotu = (
    ornek("y001", S1)
    + ornek("y001", "Kısa soru?")                                   # kimlik tekrar + kisa
    + ornek("y002", S1.upper())                                     # ayni soru (normalize)
    + ornek("y003", S2, zorluk="cok_zor")                           # zorluk
    + ornek("y004", S2 + " Ayrıca", sonuc="Bkz. KAYNAK 2, Sayfa: 14.")   # atif
    + "## y005 · usul · orta\n**Soru:** " + S2 + " Eksik?\n**Şartlar:** var\n\n"
    + "## bozuk baslik\n"
)
ornekler, hatalar = qb.bankayi_oku(yaz("kotu.md", kotu))
bicim, _ = qb.dogrula(ornekler)
mesajlar = " | ".join(f"{k}: {m}" for k, m in hatalar + bicim)
check("bozuk baslik yakalanir", any("baslik bicimi" in m for _, m in hatalar), mesajlar)
check("kimlik tekrari", "y001: kimlik tekrar" in mesajlar, mesajlar)
check("kisa soru", "soru 10 < 50" in mesajlar, mesajlar)
check("normalize edilmis ayni soru", "y002: ayni soru y001" in mesajlar, mesajlar)
check("gecersiz zorluk", "y003: zorluk 'cok_zor'" in mesajlar, mesajlar)
check("atif yakalanir", "y004: cozumde atif" in mesajlar, mesajlar)
check("eksik alan", "y005: eksik alan: İlgili hüküm, Uygulama, Sonuç" in mesajlar, mesajlar)
check("bicim hatasi -> cikis kodu 1",
      qb.main(["--bank", os.path.join(TMP, "kotu.md")]) == 1)


# ============================================================
title("2. Gercek banka")
# ============================================================

banka, hatalar = qb.bankayi_oku()
bicim, uyarilar = qb.dogrula(banka)
check("bankada bicim hatasi yok", hatalar == [] and bicim == [], hatalar + bicim)
check("en az 100 ornek", len(banka) >= 100, len(banka))
check("uc zorluk da var (zor dahil)",
      {o["zorluk"] for o in banka} == {"kolay", "orta", "zor"})
check("zor orani >= %20",
      sum(o["zorluk"] == "zor" for o in banka) >= 0.2 * len(banka))
check("en az 10 konu", len({o["konu"] for o in banka}) >= 10)
check("her cozum Sonuc adimiyla biter",
      all(qb.cozum_metni(o).split("\n")[-1].startswith("Sonuç: ") for o in banka))

kayitlar = qb._qa_decontam().degerlendirme_sorulari()
check("degerlendirme seti okunur", len(kayitlar) >= 50, len(kayitlar))
denetim = qb.sozcuk_denetimi(banka, kayitlar)
isaretli = [d for d in denetim if d["isaretli"]]
check("bankada degerlendirme setine sizinti yok (sozcuk duzeyi)",
      not isaretli, isaretli[:3])
check("en yakin soru benzerligi esigin cok altinda",
      max(d["benzerlik"] for d in denetim) < qb.SOZCUK_ESIK,
      max(d["benzerlik"] for d in denetim))
check("banka ici yakin tekrar yok", qb.ic_tekrarlar(banka) == [],
      qb.ic_tekrarlar(banka)[:3])


# ============================================================
title("3. Sozcuk duzeyi sizinti denetimi")
# ============================================================

test_kayit = {
    "id": "q9001",
    "soru": "Kira sözleşmesinden kaynaklanan tahliye davalarında görevli mahkeme hangisidir?",
    "kaynak_metin": ("Kira ilişkisinden doğan alacak davaları da dahil olmak üzere "
                     "kiralanan taşınmazların tahliyesine ilişkin davalara sulh hukuk "
                     "mahkemesi bakar ve bu görev kamu düzenindendir."),
    "altin_cevap": "Sulh hukuk mahkemesi görevlidir.",
}
uzak = {"id": "q9002", "soru": "Vakıf hangi senetle kurulur?", "kaynak_metin": "Resmi senet."}

aday_metni = (
    ornek("z001", test_kayit["soru"])                                    # tam eslesme
    + ornek("z002", "Bir kiracının tahliyesi istendiğinde hangi mahkemeye başvurulmalı, neden?",
            hukum="Kira ilişkisinden doğan alacak davaları da dahil olmak üzere "
                  "kiralanan taşınmazların tahliyesine ilişkin davalara bakar.")   # kopya
    + ornek("z003", "Eski bir apartmanda kiracıyı çıkarmak isteyen malik hangi mahkemeye gider?",
            sonuc="Sulh hukuk mahkemesi görevlidir.")                    # altin cevap
    + ornek("z004", S1)                                                  # temiz
)
adaylar, _ = qb.bankayi_oku(yaz("aday.md", aday_metni))
sonuc = {d["id"]: d for d in qb.sozcuk_denetimi(adaylar, [test_kayit, uzak])}
check("tam eslesme isaretlenir",
      sonuc["z001"]["isaretli"] and "tam eslesme q9001" in sonuc["z001"]["sebep"],
      sonuc["z001"])
check("tam eslesmede soru benzerligi 1", sonuc["z001"]["benzerlik"] == 1.0)
check("kaynak_metin kopyasi isaretlenir",
      "ardisik ortak sozcuk (q9001)" in sonuc["z002"]["sebep"], sonuc["z002"])
check("altin cevap ortusmesi isaretlenir",
      "altin cevap ortusmesi (q9001)" in sonuc["z003"]["sebep"], sonuc["z003"])
check("ilgisiz ornek temiz", not sonuc["z004"]["isaretli"], sonuc["z004"])
check("kok: ekler kirpilir, durak sozcuk atilir",
      qb.kokler("mahkemesinde ve mahkemeye") == {"mahke"})


# ============================================================
title("4. Embedding denetimi")
# ============================================================

# FakeEmbedding: ilk kelime ayniysa kosinus 1
yakin = [{"id": "q9101", "soru": "Ankara'da bir mahkeme nerede kurulur?"}]
emb = {d["id"]: d for d in qb.embedding_denetimi(adaylar, yakin, esik=0.90)}
check("ayni vektor -> kosinus > esik, isaretli",
      emb["z004"]["isaretli"] and emb["z004"]["kosinus"] == 1.0, emb["z004"])
check("farkli vektor -> temiz",
      not emb["z002"]["isaretli"] and emb["z002"]["kosinus"] == 0.0, emb["z002"])
tablo = qb.dagilim_tablosu([d["kosinus"] for d in emb.values()])
check("dagilim tablosu (makale Tablo 4)",
      tablo["max"] == 1.0 and set(tablo) == {"ortalama", "p90", "p99", "max"}, tablo)
check("rapor kosinus satiri iceriyor",
      "QA-QA kosinüs (eşik" in qb.rapor_metni(adaylar, [], [], [], list(emb.values())))


# ============================================================
title("5. Yukleme")
# ============================================================

temizler, _ = qb.bankayi_oku(yaz("yukle.md", ornek("w001", S1) + ornek("w002", S2)))
sayac = qb.yukle(temizler)
idx = fake.store[qa_memory.QA_INDEX]
w1 = idx[qa_memory.qa_id_for(S1)]
check("iki ornek eklenir", sayac["eklenen"] == 2 and len(idx) == 2, sayac)
check("source=bank, onayli",
      w1["source"] == "bank" and w1["status"] == "approved")
check("answer = cozum yolu", w1["answer"] == qb.cozum_metni(temizler[0]))
check("embedding QA-QA metninden",
      w1["embed_mode"] == "qa" and len(w1["embedding"]) == 64)
check("yukleme sonunda refresh", fake.indices.refreshed >= 1)

qa_memory.create_example(
    "Elle eklenmiş bir istinaf sorusu burada duruyor mu?",
    "Elle yazılmış cevap: istinaf süresi tebliğden itibaren iki haftadır.")
manuel_id = qa_memory.qa_id_for("Elle eklenmiş bir istinaf sorusu burada duruyor mu?")
cakisan, _ = qb.bankayi_oku(yaz("cakisan.md", ornek(
    "w003", "Elle eklenmiş bir istinaf sorusu burada duruyor mu?")))
sayac = qb.yukle(cakisan)
check("baska kaynaktaki ayni soru ezilmez",
      sayac["atlanan_baska_kaynak"] == 1 and idx[manuel_id]["source"] == "manual", sayac)
sayac = qb.yukle(cakisan, force=True)
check("--force ile ustune yazilir",
      sayac["eklenen"] == 1 and idx[manuel_id]["source"] == "bank", sayac)

eski_sayi = sum(1 for d in idx.values() if d["source"] == "bank")
sayac = qb.yukle(temizler[:1], replace=True, pending=True)
bank_kayitlari = [d for d in idx.values() if d["source"] == "bank"]
check("--replace eski banka kayitlarini siler",
      sayac["silinen"] == eski_sayi and len(bank_kayitlari) == 1, (sayac, eski_sayi))
check("--pending -> status pending", bank_kayitlari[0]["status"] == "pending")

ok, detay = qa_memory.add_example(
    S1, "Otomatik doğrulanmış cevap: dava davalının yerleşim yerinde açılır.",
    source="verified", confidence=0.9)
check("otomatik cevap banka orneginin ustune yazilmaz",
      not ok and detay == "exists"
      and idx[qa_memory.qa_id_for(S1)]["source"] == "bank", (ok, detay))

once = dict(idx)
sayac = qb.yukle(temizler, dry_run=True)
check("dry-run hicbir sey yazmaz", idx == once and sayac["eklenen"] == 2)

dataset = os.path.join(TMP, "dataset.jsonl")
import json                                     # noqa: E402
with open(dataset, "w", encoding="utf-8") as f:
    f.write(json.dumps({"id": "q1", "soru": S1, "keep": 1}, ensure_ascii=False) + "\n")
cli_banka = yaz("cli.md", ornek("v001", S1) + ornek("v002", S2))
fake.store[qa_memory.QA_INDEX].clear()
kod = qb.main(["--bank", cli_banka, "--dataset", dataset, "--load",
               "--report", os.path.join(TMP, "rapor.md")])
yuklenen = {d["question"] for d in fake.store[qa_memory.QA_INDEX].values()}
check("CLI --load: isaretli (tam eslesme) yuklenmez, temiz yuklenir",
      kod == 0 and yuklenen == {S2}, yuklenen)
rapor = open(os.path.join(TMP, "rapor.md"), encoding="utf-8").read()
check("CLI rapor dosyasi yazilir",
      "v001: tam eslesme q1" in rapor and "Örnek Bankası Denetimi" in rapor)


# ============================================================
title("6. Istemde kirpma Sonuc adimini korur")
# ============================================================

uzun = ("İlgili hüküm: " + "hüküm metni " * 30 + "\nŞartlar: " + "şart " * 40
        + "\nUygulama: " + "uygulama " * 40 + "\nSonuç: Dava sulh hukukta açılır.")
kirpik = qa_memory._clip_solution(uzun, 300)
check("butceyi asmaz", len(kirpik) <= 300, len(kirpik))
check("Sonuc satiri tam korunur",
      kirpik.endswith("\nSonuç: Dava sulh hukukta açılır."), kirpik[-60:])
check("ara adimlar kisaltilir", "[...]" in kirpik and kirpik.startswith("İlgili hüküm:"))
check("kisa metin aynen", qa_memory._clip_solution("Sonuç: kısa", 300) == "Sonuç: kısa")
check("Sonuc yoksa duz kirpma",
      qa_memory._clip_solution("kelime " * 100, 100) == qa_memory._clip("kelime " * 100, 100))
cok_uzun_sonuc = "Uygulama: kısa.\nSonuç: " + "uzun sonuç " * 40
check("Sonuc butcenin yarisini asarsa duz kirpma",
      qa_memory._clip_solution(cok_uzun_sonuc, 200) == qa_memory._clip(cok_uzun_sonuc, 200))
istem = qa_memory.format_examples([{"question": "Soru?", "answer": uzun}])
check("format_examples Sonuc'u istemde tutar",
      "Sonuç: Dava sulh hukukta açılır." in istem, istem[-80:])


# ============================================================
import shutil                                   # noqa: E402

shutil.rmtree(TMP, ignore_errors=True)

print()
print("=" * 70)
print(f"GECEN: {passed}   KALAN: {failed}")
print("=" * 70)

sys.exit(1 if failed else 0)
