"""
Benchmark olcum dogrulugu testleri (OpenSearch/T1/GLM gerekmez).

Calistir:
    python -m tests.test_bench_metrics

Kapsanan hatalar (KOD_DENETIMI_2026-08.md):

    C1  rerank/BM25 sessizce geri dustugunde olcum bunu
        kaydetmiyordu -> "hibrit sistem" etiketiyle baska bir
        sistem raporlaniyordu
    C2  T1 hatasi BASARILI retrieval verisini de siliyordu
        (gercek kosuda: 5 soruda retrieval calisti, ozet
         recall@5=0.0 yazdi)
    C3  parent_hit context'e degil, kesilmeden onceki aday
        listesine bakiyordu
    I6  gecerli satir yokken bile summary.json yaziliyordu

Bu testler "sistem cokuyor mu" degil, "olctugumuz sey dogru mu"
sorusunu kontrol eder.
"""

import importlib.util
import json
import math
import os
import shutil
import sys
import tempfile


BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if BASE not in sys.path:
    sys.path.insert(0, BASE)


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
# bench_run.py'yi paket olmadan yukle
# ------------------------------------------------------------

_spec = importlib.util.spec_from_file_location(
    "bench_run", os.path.join(BASE, "tools", "bench_run.py")
)

bench_run = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bench_run)


TMP = tempfile.mkdtemp(prefix="bench_test_")

bench_run.OUT_DIR = TMP


def yaz_sonuclar(satirlar):
    yol = os.path.join(TMP, "results.jsonl")
    with open(yol, "w", encoding="utf-8") as f:
        for satir in satirlar:
            f.write(json.dumps(satir, ensure_ascii=False) + "\n")
    return yol


def ozeti_oku():
    with open(os.path.join(TMP, "summary.json"), encoding="utf-8") as f:
        return json.load(f)


def satir(
    index,
    rank=1,
    t1_hata=False,
    rerank_ok=True,
    bm25_ok=True,
    parent_hit=None,
    parent_aday_hit=None,
):
    """Gercekci bir sonuc satiri uretir."""

    kayit = {
        "id": f"q{index:04d}",
        "soru": f"soru {index}",
        "beklenen_chunk_id": f"c{index}",
        "beklenen_parent_id": f"p{index}",
        "beklenen_belge": "kanun.pdf",
        "beklenen_sayfa": 3,
        "yapilandirma": "cfg0000001",
        "rank": rank,
        "dondurulen": 5,
        "mrr": (1.0 / rank) if rank else 0.0,
        "chunk_hit": bool(rank),
        "parent_hit": bool(rank) if parent_hit is None else parent_hit,
        "parent_aday_hit": (
            bool(rank) if parent_aday_hit is None else parent_aday_hit
        ),
        "sayfa_hit": bool(rank),
        "context_parent_sayisi": 4,
        "rerank_ok": rerank_ok,
        "bm25_ok": bm25_ok,
        "bozulma": (rerank_ok is False or bm25_ok is False),
        "t_embedding": 0.05,
        "t_rerank": 0.2,
        "retrieval_toplam": 0.4,
    }

    for k in (1, 3, 5, 10):
        kayit[f"hit@{k}"] = bool(rank and rank <= k)
        kayit[f"ndcg@{k}"] = (
            1.0 / math.log2(rank + 1) if (rank and rank <= k) else 0.0
        )

    if t1_hata:
        kayit["hata_t1"] = "Tunnel baglantisi koptu"
    else:
        kayit["cevap"] = "cevap metni"
        kayit["verifier_status"] = "ok"
        kayit["verdict"] = "PASS"
        kayit["grounded"] = True

    return kayit


# ============================================================
# C2 - ANA SENARYO
# ============================================================

title("C2. T1 coktugunde retrieval metrikleri korunuyor")

print("  Gercek kosu: 5 soruda da retrieval calisti, T1 tuneli")
print("  koptu. Eski kod recall@5=0.0 yaziyordu.")
print()

yol = yaz_sonuclar([
    satir(i, rank=(i % 3) + 1, t1_hata=True) for i in range(1, 6)
])

bench_run.ozetle(yol, top_k=5, elenen=0)

ozet = ozeti_oku()

check("retrieval_gecerli = 5 (eskiden 0)",
      ozet["retrieval_gecerli"] == 5, ozet["retrieval_gecerli"])

check("recall@5 = %100 (eskiden %0)",
      ozet["recall@5"] == 100.0, ozet["recall@5"])

check("MRR sifir degil", ozet["mrr"] > 0, ozet["mrr"])

check("ortalama_rank hesaplandi",
      ozet["ortalama_rank"] is not None)

check("cevap_gecerli = 0", ozet["cevap_gecerli"] == 0)

check("hata_t1 = 5", ozet["hata_t1"] == 5)

check("hata_retrieval = 0", ozet["hata_retrieval"] == 0)

check("cevap kalitesi bolumu bos", ozet.get("judge_calisti", 0) == 0)


title("C2. Retrieval hatasi retrieval metriklerinden ELENIYOR")

yol = yaz_sonuclar([
    satir(1, rank=1),
    satir(2, rank=1),
    {"id": "q0003", "hata_retrieval": "ConnectionError()"},
])

bench_run.ozetle(yol, top_k=5, elenen=0)
ozet = ozeti_oku()

check("retrieval_gecerli = 2", ozet["retrieval_gecerli"] == 2)
check("hata_retrieval = 1", ozet["hata_retrieval"] == 1)


title("C2. Eski 'hata' alani hala saygi goruyor (geriye donuk)")

yol = yaz_sonuclar([
    satir(1, rank=1),
    {"id": "q0002", "hata": "eski format hatasi"},
])

bench_run.ozetle(yol, top_k=5, elenen=0)

check("eski format satiri elendi", ozeti_oku()["retrieval_gecerli"] == 1)


# ============================================================
# I6 - BOS OZET KORUMASI
# ============================================================

title("I6. Hicbir satir gecerli degilse summary.json'a dokunulmuyor")

yol = yaz_sonuclar([satir(1, rank=1)])
bench_run.ozetle(yol, top_k=5, elenen=0)
onceki = ozeti_oku()

yol = yaz_sonuclar([
    {"id": "q1", "hata_retrieval": "ConnectionError()"},
    {"id": "q2", "hata_retrieval": "ConnectionError()"},
])

bench_run.ozetle(yol, top_k=5, elenen=0)

check("summary.json degismedi (onceki kosu korundu)",
      ozeti_oku() == onceki)

check("results.csv yine de yazildi",
      os.path.exists(os.path.join(TMP, "results.csv")))


# ============================================================
# C1 - SAGLIK ORANLARI
# ============================================================

title("C1. Bozulma oranlari raporlaniyor")

yol = yaz_sonuclar([
    satir(1, rank=1),
    satir(2, rank=1, rerank_ok=False),
    satir(3, rank=1, rerank_ok=False),
    satir(4, rank=1),
    satir(5, rank=1, bm25_ok=False),
])

bench_run.ozetle(yol, top_k=5, elenen=0)
ozet = ozeti_oku()

check("rerank_calisti = %60", ozet["saglik"]["rerank_calisti"] == 60.0,
      ozet["saglik"])

check("bm25_calisti = %80", ozet["saglik"]["bm25_calisti"] == 80.0,
      ozet["saglik"])

check("bozulmus_satir = %60", ozet["saglik"]["bozulmus_satir"] == 60.0,
      ozet["saglik"])


title("C1. Calistirilmamis asama None kalir, %0 DEGIL")

yol = yaz_sonuclar([
    satir(i, rank=1, bm25_ok=None) for i in range(1, 4)
])

bench_run.ozetle(yol, top_k=5, elenen=0)

check("bm25 hic calismadiysa None",
      ozeti_oku()["saglik"]["bm25_calisti"] is None,
      ozeti_oku()["saglik"])


# ============================================================
# C3 - CONTEXT PENCERESI
# ============================================================

title("C3. Aday listesinde var ama context'e giremedi olcumu")

yol = yaz_sonuclar([
    # adayda var, context'e giremedi (MAX_PARENTS kesmesi)
    satir(1, rank=1, parent_hit=False, parent_aday_hit=True),
    satir(2, rank=1),
])

bench_run.ozetle(yol, top_k=5, elenen=0)
ozet = ozeti_oku()

check("parent_aday_hit = %100", ozet["parent_aday_hit"] == 100.0)
check("parent_hit = %50 (gercek context)", ozet["parent_hit"] == 50.0)
check("context_penceresinde_kayip = %50",
      ozet["context_penceresinde_kayip"] == 50.0)

check("uc kademeli isabet ozette",
      all(k in ozet for k in ("chunk_hit", "parent_hit", "sayfa_hit")),
      [k for k in ("chunk_hit", "parent_hit", "sayfa_hit")
       if k not in ozet])


# ============================================================
# YAPILANDIRMA KARISIMI
# ============================================================

title("Farkli yapilandirmalarin karismasi tespit ediliyor")

a = satir(1, rank=1)
b = satir(2, rank=1)
b["yapilandirma"] = "cfg0000002"

yol = yaz_sonuclar([a, b])
bench_run.ozetle(yol, top_k=5, elenen=0)

check("iki imza da kaydedildi",
      len(ozeti_oku()["yapilandirma_imzalari"]) == 2,
      ozeti_oku()["yapilandirma_imzalari"])


# ============================================================
# METRIK YARDIMCILARI
# ============================================================

title("Metrik yardimcilari")

check("ndcg@k rank 1 -> 1.0", bench_run.ndcg_at_k(1, 5) == 1.0)
check("ndcg@k rank 2 -> 0.63",
      abs(bench_run.ndcg_at_k(2, 5) - 0.6309) < 0.001)
check("ndcg@k k disi -> 0", bench_run.ndcg_at_k(9, 5) == 0.0)
check("ndcg@k bulunamadi -> 0", bench_run.ndcg_at_k(None, 5) == 0.0)

check("yuzde sifir bolme", bench_run.yuzde(0, 0) == 0.0)
check("persentil bos liste", bench_run.persentil([], 50) is None)
check("persentil p50", bench_run.persentil([1, 2, 3, 4, 5], 50) == 3)

hitler = [{"_source": {"chunk_id": "a"}}, {"_source": {"chunk_id": "b"}}]
check("rank_bul bulur", bench_run.rank_bul(hitler, "b") == 2)
check("rank_bul bulamaz", bench_run.rank_bul(hitler, "z") is None)


# ============================================================
shutil.rmtree(TMP, ignore_errors=True)

print()
print("=" * 70)
print(f"GECEN: {passed}   KALAN: {failed}")
print("=" * 70)

sys.exit(1 if failed else 0)
