"""
Benchmark'i calistirir: her soruyu canli pipeline'dan gecirir.

    python tools/bench_run.py                # tam calistirma
    python tools/bench_run.py --limit 10     # once kucuk dene
    python tools/bench_run.py --no-answer    # sadece retrieval (hizli)
    python tools/bench_run.py --resume       # kaldigi yerden devam

Olculenler:

  RETRIEVAL
    Recall@k    dogru chunk ilk k icinde mi
    MRR         1 / dogru chunk'in sirasi
    NDCG@k      sira duyarli kalite
    Parent hit  dogru parent context'e girdi mi

  CEVAP KALITESI  (--no-answer verilmezse)
    GLM verdict dagilimi (PASS / NEED_REVISION / FAIL)
    grounded / hallucination oranlari

  GECIKME
    embedding, vector, bm25, fusion, rerank, parent,
    T1, GLM - her biri ayri

Cikti:
    benchmark/results.jsonl   ham (resume icin)
    benchmark/results.csv     tablo
    benchmark/summary.json    ozet metrikler

NOT: Tam calistirma T1 yuzunden uzun surer (~30-60 sn/soru).
150 soru ~2 saat. Kaggle session'inin acik kalmasi gerekir.
Once --limit 5 ile dene.
"""

import argparse
import csv
import json
import math
import os
import sys
import time

from dotenv import load_dotenv


load_dotenv()

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if BASE not in sys.path:
    sys.path.insert(0, BASE)


OUT_DIR = os.path.join(BASE, "benchmark")

K_DEGERLERI = (1, 3, 5, 10)


# ============================================================
# VERI SETI
# ============================================================

def dataset_yukle(limit=None):
    """dataset.jsonl + review CSV'sindeki keep filtresini uygular."""

    jsonl_yol = os.path.join(OUT_DIR, "dataset.jsonl")

    if not os.path.exists(jsonl_yol):
        raise SystemExit(
            f"{jsonl_yol} yok.\n"
            "Once uret: python tools/bench_generate.py"
        )

    kayitlar = []

    with open(jsonl_yol, encoding="utf-8") as f:
        for satir in f:
            satir = satir.strip()
            if satir:
                kayitlar.append(json.loads(satir))

    # Elle gozden gecirme sonucu
    csv_yol = os.path.join(OUT_DIR, "dataset_review.csv")

    elenen = 0

    if os.path.exists(csv_yol):

        keep = {}

        with open(csv_yol, encoding="utf-8-sig", newline="") as f:
            for satir in csv.DictReader(f):
                deger = str(satir.get("keep", "1")).strip()
                keep[satir["id"]] = deger not in ("0", "", "false", "False")

        onceki = len(kayitlar)

        kayitlar = [
            k for k in kayitlar
            if keep.get(k["id"], True)
        ]

        elenen = onceki - len(kayitlar)

        if elenen:
            print(f"Elle gozden gecirmede {elenen} soru elendi.")
        else:
            print(
                "UYARI: review CSV'sinde hicbir soru elenmemis. "
                "Gozden gecirdin mi?"
            )

    else:
        print(
            "UYARI: dataset_review.csv yok, tum sorular kullanilacak."
        )

    if limit:
        kayitlar = kayitlar[:limit]

    return kayitlar, elenen


# ============================================================
# METRIKLER
# ============================================================

def rank_bul(hits, beklenen_chunk_id):
    """Dogru chunk kacinci sirada? Yoksa None."""

    for sira, hit in enumerate(hits, start=1):

        source = hit.get("_source") or {}

        if source.get("chunk_id") == beklenen_chunk_id:
            return sira

    return None


def ndcg_at_k(rank, k):
    """Tek dogru cevap oldugu icin IDCG = 1."""

    if rank is None or rank > k:
        return 0.0

    return 1.0 / math.log2(rank + 1)


def yuzde(sayi, toplam):
    return round(100.0 * sayi / toplam, 1) if toplam else 0.0


def persentil(degerler, p):

    if not degerler:
        return None

    sirali = sorted(degerler)

    index = int(round((p / 100.0) * (len(sirali) - 1)))

    return sirali[index]


# ============================================================
# CALISTIRMA
# ============================================================

def main():

    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--no-answer", action="store_true",
                        help="T1 ve GLM'i atla, sadece retrieval")
    parser.add_argument("--resume", action="store_true",
                        help="results.jsonl'de olanlari atla")
    parser.add_argument("--top-k", type=int, default=None)
    args = parser.parse_args()

    os.makedirs(OUT_DIR, exist_ok=True)

    kayitlar, elenen = dataset_yukle(args.limit)

    if not kayitlar:
        raise SystemExit("Calistirilacak soru yok.")

    # ----------------------------------------------------------
    # Resume
    # ----------------------------------------------------------

    sonuc_yol = os.path.join(OUT_DIR, "results.jsonl")

    tamamlanan = set()

    if args.resume and os.path.exists(sonuc_yol):
        with open(sonuc_yol, encoding="utf-8") as f:
            for satir in f:
                satir = satir.strip()
                if satir:
                    try:
                        tamamlanan.add(json.loads(satir)["id"])
                    except (json.JSONDecodeError, KeyError):
                        pass

        print(f"Resume: {len(tamamlanan)} soru zaten yapilmis.")

    elif os.path.exists(sonuc_yol):
        os.remove(sonuc_yol)

    kalan = [k for k in kayitlar if k["id"] not in tamamlanan]

    # ----------------------------------------------------------
    # Modulleri simdi yukle (agir importlar)
    # ----------------------------------------------------------

    import logging
    logging.getLogger("rag.glm").setLevel(logging.ERROR)
    logging.getLogger("rag.verifier").setLevel(logging.ERROR)

    import app.retrieval as retrieval          # noqa: E402
    from app.main import (                     # noqa: E402
        build_context,
        build_sources,
        build_user_prompt,
        SYSTEM_PROMPT,
        MAX_PARENTS,
        MAX_CONTEXT_CHARS,
    )

    cevap_var = not args.no_answer

    if cevap_var:
        from app.t1_client_streaming import (  # noqa: E402
            chat_with_t1, T1Error
        )
        from app import verifier               # noqa: E402
        from app import glm_client             # noqa: E402

    top_k = args.top_k or int(os.getenv("BENCH_TOP_K", "5"))

    print()
    print("=" * 70)
    print(f"{len(kalan)} soru calistirilacak  (top_k={top_k})")
    print(f"  hibrit      : {retrieval.HYBRID_ENABLED}")
    print(f"  bm25 agirlik: {retrieval.BM25_WEIGHT}")
    print(f"  rrf_k       : {retrieval.RRF_K}")
    print(f"  cevap+judge : {cevap_var}")
    if cevap_var:
        print(f"  glm         : {glm_client.is_enabled()}")
        print()
        print(f"  Tahmini sure: ~{len(kalan) * 45 / 60:.0f} dakika")
    print("=" * 70)
    print()

    baslangic = time.time()

    with open(sonuc_yol, "a", encoding="utf-8") as cikti:

        for index, kayit in enumerate(kalan, start=1):

            satir = {
                "id": kayit["id"],
                "soru": kayit["soru"],
                "tip": kayit.get("tip"),
                "zorluk": kayit.get("zorluk"),
                "beklenen_chunk_id": kayit["beklenen_chunk_id"],
                "beklenen_parent_id": kayit.get("beklenen_parent_id"),
                "beklenen_belge": kayit.get("beklenen_belge"),
            }

            # ------------------------------------------------
            # RETRIEVAL
            # ------------------------------------------------

            try:
                t0 = time.perf_counter()

                sonuc = retrieval.retrieve(
                    query=kayit["soru"],
                    top_k=top_k,
                )

                satir["retrieval_toplam"] = time.perf_counter() - t0

            except Exception as exc:      # noqa: BLE001
                satir["hata"] = f"retrieval: {exc!r}"
                cikti.write(json.dumps(satir, ensure_ascii=False) + "\n")
                cikti.flush()
                print(f"  [{index}/{len(kalan)}] HATA {exc!r}")
                continue

            children = sonuc["children"]
            parents = sonuc["parents"]

            zamanlar = dict(retrieval.last_timings)

            for anahtar in (
                "embedding", "vector_search", "bm25_search",
                "fusion", "rerank", "parent_fetch",
            ):
                satir[f"t_{anahtar}"] = zamanlar.get(anahtar)

            satir["aday_vector"] = zamanlar.get("vector_count")
            satir["aday_bm25"] = zamanlar.get("bm25_count")
            satir["aday_fused"] = zamanlar.get("fused_count")
            satir["ortak_aday"] = zamanlar.get("overlap")
            satir["madde_terimleri"] = zamanlar.get("article_terms")

            rank = rank_bul(children, kayit["beklenen_chunk_id"])

            satir["rank"] = rank
            satir["dondurulen"] = len(children)

            for k in K_DEGERLERI:
                satir[f"hit@{k}"] = bool(rank and rank <= k)
                satir[f"ndcg@{k}"] = ndcg_at_k(rank, k)

            satir["mrr"] = (1.0 / rank) if rank else 0.0

            satir["parent_hit"] = any(
                p.get("chunk_id") == kayit.get("beklenen_parent_id")
                for p in parents
            )

            # ------------------------------------------------
            # CEVAP + JUDGE
            # ------------------------------------------------

            if cevap_var:

                context = build_context(parents)
                sources = build_sources(children)

                satir["context_karakter"] = len(context)
                satir["parent_sayisi"] = len(parents)

                messages = [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user",
                     "content": build_user_prompt(context, kayit["soru"])},
                ]

                try:
                    t0 = time.perf_counter()

                    t1 = chat_with_t1(messages=messages, temperature=0.2)

                    satir["t_t1"] = time.perf_counter() - t0
                    satir["t1_ilk_token"] = t1.get("first_token_seconds")
                    satir["cevap"] = t1["content"]
                    satir["cevap_karakter"] = len(t1["content"])

                except T1Error as exc:
                    satir["hata"] = f"t1: {exc}"
                    satir["cevap"] = ""

                if satir.get("cevap"):

                    dogrulama = verifier.verify_answer(
                        query=kayit["soru"],
                        context=context,
                        draft_answer=satir["cevap"],
                        sources=sources,
                    )

                    satir["t_glm"] = dogrulama.get("latency_seconds")
                    satir["verifier_status"] = dogrulama.get("verifier_status")
                    satir["verdict"] = dogrulama.get("verdict")
                    satir["grounded"] = dogrulama.get("grounded")
                    satir["relevant"] = dogrulama.get("relevant")
                    satir["hallucination"] = dogrulama.get("hallucination")
                    satir["contradiction"] = dogrulama.get("contradiction")
                    satir["confidence"] = dogrulama.get("confidence")
                    satir["glm_reason"] = (dogrulama.get("reason") or "")[:400]
                    satir["desteksiz_iddia"] = len(
                        dogrulama.get("unsupported_claims") or []
                    )

            cikti.write(json.dumps(satir, ensure_ascii=False) + "\n")
            cikti.flush()

            # ilerleme
            gecen = time.time() - baslangic
            kalan_sure = (gecen / index) * (len(kalan) - index)

            isaret = "+" if rank and rank <= top_k else "-"
            verdict = satir.get("verdict") or ""

            print(
                f"  [{index}/{len(kalan)}] {isaret} rank={rank or '-':<4}"
                f" {verdict:<14} kalan ~{kalan_sure / 60:.0f} dk"
            )

    print()
    print("Ozetleniyor...")

    ozetle(sonuc_yol, top_k, elenen)


# ============================================================
# OZET
# ============================================================

def meta_oku():
    """dataset_meta.json - hangi belgeden uretildi."""

    yol = os.path.join(OUT_DIR, "dataset_meta.json")

    if not os.path.exists(yol):
        return {}

    try:
        with open(yol, encoding="utf-8") as f:
            return json.load(f)
    except (ValueError, OSError):
        return {}


def ozetle(sonuc_yol, top_k, elenen=0):

    satirlar = []

    with open(sonuc_yol, encoding="utf-8") as f:
        for satir in f:
            satir = satir.strip()
            if satir:
                satirlar.append(json.loads(satir))

    if not satirlar:
        raise SystemExit("Sonuc yok.")

    gecerli = [s for s in satirlar if "hata" not in s]
    n = len(gecerli)

    meta = meta_oku()

    ozet = {
        "soru_sayisi": len(satirlar),
        "gecerli": n,
        "hatali": len(satirlar) - n,
        "elenen_soru": elenen,
        "top_k": top_k,
        "belge_filtresi": meta.get("belge_filtresi"),
        "kapsanan_belgeler": meta.get("kapsanan_belgeler", []),
    }

    # Sonuclardaki belgeler meta ile tutarli mi
    gorulen = sorted({
        s.get("beklenen_belge") for s in gecerli
        if s.get("beklenen_belge")
    })

    if gorulen:
        ozet["sonuclardaki_belgeler"] = gorulen

    # ---- retrieval ----
    for k in K_DEGERLERI:
        ozet[f"recall@{k}"] = yuzde(
            sum(1 for s in gecerli if s.get(f"hit@{k}")), n
        )
        ozet[f"ndcg@{k}"] = round(
            sum(s.get(f"ndcg@{k}", 0) for s in gecerli) / n, 4
        ) if n else 0

    ozet["mrr"] = round(
        sum(s.get("mrr", 0) for s in gecerli) / n, 4
    ) if n else 0

    ozet["parent_hit"] = yuzde(
        sum(1 for s in gecerli if s.get("parent_hit")), n
    )

    bulunanlar = [s["rank"] for s in gecerli if s.get("rank")]
    ozet["ortalama_rank"] = (
        round(sum(bulunanlar) / len(bulunanlar), 2)
        if bulunanlar else None
    )

    ozet["hic_bulunamayan"] = yuzde(
        sum(1 for s in gecerli if not s.get("rank")), n
    )

    # ---- hibrit katkisi ----
    ortak = [s.get("ortak_aday") for s in gecerli
             if s.get("ortak_aday") is not None]
    if ortak:
        ozet["ortalama_ortak_aday"] = round(sum(ortak) / len(ortak), 1)

    maddeli = sum(1 for s in gecerli if s.get("madde_terimleri"))
    ozet["madde_iceren_soru"] = yuzde(maddeli, n)

    # ---- cevap kalitesi ----
    yargili = [s for s in gecerli if s.get("verifier_status") == "ok"]

    ozet["judge_calisti"] = len(yargili)

    if yargili:
        m = len(yargili)

        for verdict in ("PASS", "NEED_REVISION", "FAIL"):
            ozet[f"verdict_{verdict}"] = yuzde(
                sum(1 for s in yargili if s.get("verdict") == verdict), m
            )

        ozet["grounded"] = yuzde(
            sum(1 for s in yargili if s.get("grounded")), m
        )
        ozet["hallucination"] = yuzde(
            sum(1 for s in yargili if s.get("hallucination")), m
        )
        ozet["contradiction"] = yuzde(
            sum(1 for s in yargili if s.get("contradiction")), m
        )

        guvenler = [s["confidence"] for s in yargili
                    if isinstance(s.get("confidence"), (int, float))]
        if guvenler:
            ozet["ortalama_confidence"] = round(
                sum(guvenler) / len(guvenler), 3
            )

    # verifier durum dagilimi
    durumlar = {}
    for s in gecerli:
        d = s.get("verifier_status")
        if d:
            durumlar[d] = durumlar.get(d, 0) + 1
    if durumlar:
        ozet["verifier_durumlari"] = durumlar

    # ---- gecikme ----
    asamalar = [
        ("embedding", "t_embedding"),
        ("vector_search", "t_vector_search"),
        ("bm25_search", "t_bm25_search"),
        ("fusion", "t_fusion"),
        ("rerank", "t_rerank"),
        ("parent_fetch", "t_parent_fetch"),
        ("t1", "t_t1"),
        ("glm", "t_glm"),
    ]

    gecikme = {}

    for ad, alan in asamalar:

        degerler = [
            s[alan] for s in gecerli
            if isinstance(s.get(alan), (int, float))
        ]

        if not degerler:
            continue

        gecikme[ad] = {
            "n": len(degerler),
            "ortalama": round(sum(degerler) / len(degerler), 4),
            "p50": round(persentil(degerler, 50), 4),
            "p95": round(persentil(degerler, 95), 4),
            "max": round(max(degerler), 4),
        }

    ozet["gecikme"] = gecikme

    uctan_uca = [
        (s.get("retrieval_toplam") or 0)
        + (s.get("t_t1") or 0)
        + (s.get("t_glm") or 0)
        for s in gecerli
    ]

    if uctan_uca:
        ozet["uctan_uca"] = {
            "ortalama": round(sum(uctan_uca) / len(uctan_uca), 2),
            "p50": round(persentil(uctan_uca, 50), 2),
            "p95": round(persentil(uctan_uca, 95), 2),
        }

    # ---- yaz ----
    with open(os.path.join(OUT_DIR, "summary.json"), "w",
              encoding="utf-8") as f:
        json.dump(ozet, f, ensure_ascii=False, indent=2)

    csv_yaz(satirlar)

    yazdir(ozet)

    print()
    print("Rapor icin: python tools/bench_report.py")


def csv_yaz(satirlar):

    alanlar = []
    for s in satirlar:
        for k in s:
            if k not in alanlar:
                alanlar.append(k)

    yol = os.path.join(OUT_DIR, "results.csv")

    with open(yol, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=alanlar,
                                extrasaction="ignore")
        writer.writeheader()
        for s in satirlar:
            writer.writerow({
                k: (json.dumps(v, ensure_ascii=False)
                    if isinstance(v, (list, dict)) else v)
                for k, v in s.items()
            })


def yazdir(ozet):

    print()
    print("=" * 62)
    print("KAPSAM")
    print("=" * 62)

    if ozet.get("belge_filtresi"):
        print(f"  Belge              {ozet['belge_filtresi']}")
    else:
        belgeler = ozet.get("sonuclardaki_belgeler") or []
        print(f"  Belge              TUMU ({len(belgeler)} belge)")
        for ad in belgeler[:6]:
            print(f"                     - {ad}")

    print()
    print("=" * 62)
    print("RETRIEVAL")
    print("=" * 62)
    print(f"  soru sayisi        {ozet['gecerli']}"
          f"  (hatali {ozet['hatali']}, elenen {ozet['elenen_soru']})")

    for k in K_DEGERLERI:
        print(f"  Recall@{k:<3}          %{ozet[f'recall@{k}']:<6}"
              f"  NDCG@{k}: {ozet[f'ndcg@{k}']}")

    print(f"  MRR                {ozet['mrr']}")
    print(f"  Parent hit         %{ozet['parent_hit']}")
    print(f"  Ortalama rank      {ozet['ortalama_rank']}")
    print(f"  Hic bulunamayan    %{ozet['hic_bulunamayan']}")

    if "ortalama_ortak_aday" in ozet:
        print(f"  Ortak aday         {ozet['ortalama_ortak_aday']}"
              "  (iki retriever'in da buldugu)")

    if ozet.get("judge_calisti"):
        print()
        print("=" * 62)
        print(f"CEVAP KALITESI  ({ozet['judge_calisti']} yargi)")
        print("=" * 62)
        print(f"  PASS               %{ozet.get('verdict_PASS')}")
        print(f"  NEED_REVISION      %{ozet.get('verdict_NEED_REVISION')}")
        print(f"  FAIL               %{ozet.get('verdict_FAIL')}")
        print(f"  Grounded           %{ozet.get('grounded')}")
        print(f"  Hallucination      %{ozet.get('hallucination')}")
        print(f"  Contradiction      %{ozet.get('contradiction')}")
        if "ortalama_confidence" in ozet:
            print(f"  Ort. confidence    {ozet['ortalama_confidence']}")

    if ozet.get("gecikme"):
        print()
        print("=" * 62)
        print("GECIKME (saniye)")
        print("=" * 62)
        print(f"  {'asama':<16}{'ort':>8}{'p50':>8}{'p95':>8}{'max':>8}")
        for ad, d in ozet["gecikme"].items():
            print(f"  {ad:<16}{d['ortalama']:>8.3f}{d['p50']:>8.3f}"
                  f"{d['p95']:>8.3f}{d['max']:>8.3f}")

        if "uctan_uca" in ozet:
            u = ozet["uctan_uca"]
            print(f"  {'UCTAN UCA':<16}{u['ortalama']:>8.2f}"
                  f"{u['p50']:>8.2f}{u['p95']:>8.2f}")


if __name__ == "__main__":
    main()
