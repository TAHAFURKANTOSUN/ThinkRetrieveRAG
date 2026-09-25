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
import hashlib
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

# ============================================================
# THINKRETRIEVE KARSILASTIRMASI (arXiv:2608.10928, Tablo 1)
# ============================================================
# Ayni soru, ayni retrieval ve ayni context ile bes mod:
#   st    standart tek tur (bugunku ara cevap)
#   tts   orneksiz ikinci tur: "tekrar kontrol et" (sequential TTS)
#   sicl  3 benzer ornek ILK istekte, tek tur (static input-level ICL)
#   rand  rastgele ornekle ikinci tur (anlamsal alaka yok)
#   tr    benzer ornekle ikinci tur (ThinkRetrieve; sorgu = soru + ara
#         cevap, QA_MAX_STEPS adim, ornek tekrari yok)
# Her mod altin cevaba gore GLM ile puanlanir (verifier.grade_against_gold).
#
# tr, esik UYGULANMADAN calistirilir ve ilk adimdaki en iyi ornegin
# benzerligi kaydedilir; boylece farkli QA_MIN_SIMILARITY degerleri
# tekrar kosmadan simule edilebilir (esik_taramasi): esigi gecmeyen
# soruda canli sistem ikinci turu calistirmaz, yani sonuc = st.

MODLAR = ("st", "tts", "sicl", "rand", "tr")

ESIK_TARAMASI = (0.40, 0.50, 0.60, 0.70, 0.80)


def mcnemar_p(b, c):
    """Kesin (binom) iki yonlu McNemar p degeri.

    b: A dogru / B yanlis, c: A yanlis / B dogru.
    """

    n = b + c

    if n == 0:
        return 1.0

    k = min(b, c)

    kuyruk = sum(math.comb(n, i) for i in range(0, k + 1)) / (2 ** n)

    return min(1.0, 2 * kuyruk)


def _eslestir(satirlar, a, b):
    """Iki modun ikisinin de puanlandigi satirlar icin
    (yardim, zarar): b dogru & a yanlis / a dogru & b yanlis."""

    yardim = zarar = n = 0

    for s in satirlar:

        da, db = s.get(f"dogru_{a}"), s.get(f"dogru_{b}")

        if da is None or db is None:
            continue

        n += 1

        if db and not da:
            yardim += 1
        elif da and not db:
            zarar += 1

    return n, yardim, zarar


def esik_taramasi(satirlar, esikler=ESIK_TARAMASI):
    """tr'yi farkli esiklerle simule eder."""

    uygun = [
        s for s in satirlar
        if s.get("dogru_st") is not None and s.get("dogru_tr") is not None
    ]

    sonuc = []

    for esik in esikler:

        if not uygun:
            break

        dogru = tetik = 0

        for s in uygun:

            benzerlik = s.get("tr_benzerlik")
            calisir = benzerlik is not None and benzerlik >= esik

            tetik += calisir
            dogru += bool(s["dogru_tr"] if calisir else s["dogru_st"])

        sonuc.append({
            "esik": esik,
            "dogruluk": yuzde(dogru, len(uygun)),
            "tetiklenme": yuzde(tetik, len(uygun)),
        })

    return sonuc


def mod_ozeti(satirlar):
    """Mod basina dogruluk, yardim/zarar + McNemar, zorluk kirilimi,
    esik taramasi. Hic mod kosulmamissa None."""

    modlar = [
        m for m in MODLAR
        if any(s.get(f"dogru_{m}") is not None for s in satirlar)
    ]

    if not modlar:
        return None

    ozet = {"dogruluk": {}, "karsilastirma": [], "zorluk": {}}

    for m in modlar:

        puanli = [s for s in satirlar if s.get(f"dogru_{m}") is not None]

        ozet["dogruluk"][m] = {
            "n": len(puanli),
            "yuzde": yuzde(sum(1 for s in puanli if s[f"dogru_{m}"]), len(puanli)),
        }

    ciftler = [("st", m) for m in modlar if m != "st"]

    if "tr" in modlar:
        ciftler += [(m, "tr") for m in ("tts", "sicl", "rand") if m in modlar]

    for a, b in ciftler:

        if a not in modlar:
            continue

        n, yardim, zarar = _eslestir(satirlar, a, b)

        if not n:
            continue

        ozet["karsilastirma"].append({
            "taban": a,
            "yontem": b,
            "n": n,
            "yardim": yardim,
            "zarar": zarar,
            "net_yuzde": yuzde(yardim - zarar, n),
            "mcnemar_p": round(mcnemar_p(yardim, zarar), 4),
        })

    for zorluk in sorted({s.get("zorluk") or "-" for s in satirlar}):

        grup = [s for s in satirlar if (s.get("zorluk") or "-") == zorluk]

        ozet["zorluk"][zorluk] = {
            m: yuzde(
                sum(1 for s in grup if s.get(f"dogru_{m}")),
                sum(1 for s in grup if s.get(f"dogru_{m}") is not None),
            )
            for m in modlar
            if any(s.get(f"dogru_{m}") is not None for s in grup)
        }

    if "tr" in modlar and "st" in modlar:
        ozet["esik_taramasi"] = esik_taramasi(satirlar)

    return ozet


def modlari_calistir(kayit, context, st_cevap, modlar, bag):
    """Bir soru icin istenen modlari uretir ve altin cevaba gore
    puanlar. bag: gerekli fonksiyon/modul referanslari (import
    maliyeti main'de odeniyor, testte sahtelenebilsin diye).

    Doner: satira eklenecek alanlar.
    """

    soru = kayit["soru"]
    altin = kayit.get("altin_cevap")
    qa = bag["qa_memory"]

    # Kendi sorusu ornek olarak gelmesin (tam eslesme sizintisi)
    kendi = [qa.qa_id_for(soru)]

    out = {}

    cevaplar = {"st": st_cevap}

    for mod in modlar:

        if mod == "st":
            continue

        t0 = time.perf_counter()

        try:

            if mod == "tts":

                cevap, _, hata, _ = bag["refine_step"](soru, context, st_cevap, [])

            elif mod == "rand":

                ornekler = qa.random_examples(k=qa.QA_MAX_EXAMPLES, exclude_ids=kendi)
                out["rand_ornek"] = [e.get("qa_id") for e in ornekler]
                cevap, _, hata, _ = bag["refine_step"](soru, context, st_cevap, ornekler)

            elif mod == "sicl":

                ornekler = qa.find_similar(
                    soru, k=3, min_similarity=-1.0, exclude_ids=kendi
                )[:3]
                out["sicl_ornek"] = [e.get("qa_id") for e in ornekler]
                messages, _ = qa.build_sicl_messages(
                    soru, context, ornekler,
                    bag["SYSTEM_PROMPT"], bag["build_user_prompt"],
                )
                cevap = bag["chat_with_t1"](messages=messages, temperature=0.2)["content"]
                hata = None

            elif mod == "tr":

                cevap, hata = st_cevap, None
                kullanilan = list(kendi)
                out["tr_ornek"] = []

                for adim in range(qa.QA_MAX_STEPS):

                    ornekler = qa.find_similar(
                        soru, draft=cevap, min_similarity=-1.0,
                        exclude_ids=kullanilan,
                    )

                    if not ornekler:
                        break

                    if adim == 0:
                        out["tr_benzerlik"] = ornekler[0]["similarity"]

                    yeni, used, hata, _ = bag["refine_step"](soru, context, cevap, ornekler)

                    if hata:
                        break

                    kullanilan += [e.get("qa_id") for e in used]
                    out["tr_ornek"] += [e.get("qa_id") for e in used]
                    cevap = yeni

            else:
                continue

        except bag["T1Error"] as exc:
            cevap, hata = None, str(exc)

        out[f"t_{mod}"] = round(time.perf_counter() - t0, 2)

        if hata or not cevap:
            out[f"hata_{mod}"] = str(hata or "bos")[:200]
            cevaplar[mod] = None
            continue

        cevaplar[mod] = cevap
        out[f"cevap_{mod}"] = cevap

    # Puanlama (altin cevap yoksa dogru_* = None, olcumden dislanir)
    for mod, cevap in cevaplar.items():

        if cevap is None:
            out[f"dogru_{mod}"] = None
            continue

        puan = bag["grade"](soru, altin, cevap)

        out[f"dogru_{mod}"] = puan["dogru"]
        out[f"puan_{mod}"] = puan["puan"]

        if puan["durum"] != "ok":
            out[f"puan_durum_{mod}"] = puan["durum"]

    return out


# ============================================================
# ON KONTROL: beklenen chunk'lar index'te var mi
# ============================================================
# Belge yeniden yuklenince (ya da index --force ile yeniden
# kurulunca) eski chunk_id'ler yok olur. Bu kontrol yokken kosu
# yine calisiyor ve %0 recall'u GERCEK sonucmus gibi yaziyordu:
# benchmark/summary.json'daki son kosu, 48/56 bulan kosuyla
# ayni yapilandirmada 0/56 cikti.

BENCH_MIN_ALTIN = float(os.getenv("BENCH_MIN_ALTIN", "0.9"))


def altin_kontrol(kayitlar):

    beklenen = sorted({
        k["beklenen_chunk_id"] for k in kayitlar
        if k.get("beklenen_chunk_id")
    })

    if not beklenen:
        return

    from app.opensearch.client import (    # noqa: E402
        get_client,
        OPENSEARCH_INDEX,
    )

    bulunan = set()

    for i in range(0, len(beklenen), 1000):

        parca = beklenen[i:i + 1000]

        cevap = get_client().search(
            index=OPENSEARCH_INDEX,
            body={
                "size": len(parca),
                "_source": ["chunk_id"],
                "query": {"terms": {"chunk_id": parca}},
            },
        )

        bulunan.update(
            h["_source"].get("chunk_id")
            for h in cevap["hits"]["hits"]
        )

    oran = len(bulunan) / len(beklenen)

    print(
        f"On kontrol: beklenen {len(beklenen)} chunk'in "
        f"{len(bulunan)} tanesi index'te (%{oran * 100:.1f})."
    )

    if oran < BENCH_MIN_ALTIN:
        raise SystemExit(
            "DURDURULDU: beklenen chunk'larin cogu index'te yok.\n"
            "Belge yeniden yuklenmis ya da index yeniden kurulmus\n"
            "olabilir; bu haliyle olcum %0'a yakin cikar ve yaniltir.\n"
            "Cozum: python tools/bench_relink.py  (ya da veri setini\n"
            "yeniden uret). Yine de calistirmak icin: --skip-check"
        )


def main():

    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--no-answer", action="store_true",
                        help="T1 ve GLM'i atla, sadece retrieval")
    parser.add_argument("--resume", action="store_true",
                        help="results.jsonl'de olanlari atla")
    parser.add_argument("--top-k", type=int, default=None)
    parser.add_argument("--skip-check", action="store_true",
                        help="beklenen chunk_id on kontrolunu atla")
    parser.add_argument("--modes", default="",
                        help="ThinkRetrieve karsilastirmasi: virgullu "
                             "st,tts,sicl,rand,tr (bos = sadece st). "
                             "Altin cevap gerektirir.")
    parser.add_argument("--allow-leak", action="store_true",
                        help="benchmark kaynakli ornekleri DISLAMA "
                             "(sizintili olcum; onerilmez)")
    args = parser.parse_args()

    os.makedirs(OUT_DIR, exist_ok=True)

    # O2: --limit RESUME'DAN SONRA uygulanacak. Eskiden
    # dataset_yukle(limit) ilk N kaydi aliyordu, sonra resume
    # tamamlananlari atiyordu: "--limit 100 --resume" ile 100
    # soru bittikten sonra hicbir sey calismiyordu, sessizce.
    kayitlar, elenen = dataset_yukle(None)

    if not kayitlar:
        raise SystemExit("Calistirilacak soru yok.")

    # ON KONTROL - onceki sonuclar yedege alinmadan ONCE.
    if not args.skip_check:
        altin_kontrol(kayitlar)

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

        # O2: 1000 soruluk kosu ~12 saat. Tek unutulmus --resume
        # bayragi yuzunden bunu silmek kabul edilemez.
        # Silmek yerine zaman damgali yedek al.
        yedek = f"{sonuc_yol}.bak.{int(time.time())}"
        os.replace(sonuc_yol, yedek)
        print(f"Onceki sonuclar yedeklendi: {os.path.basename(yedek)}")

    kalan = [k for k in kayitlar if k["id"] not in tamamlanan]

    if args.limit:
        kalan = kalan[:args.limit]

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
        judge_sources,
        select_context_parents,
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

    modlar = [m.strip() for m in args.modes.split(",") if m.strip()]

    bilinmeyen = [m for m in modlar if m not in MODLAR]

    if bilinmeyen:
        raise SystemExit(f"Bilinmeyen mod: {bilinmeyen}. Gecerli: {MODLAR}")

    if modlar and not cevap_var:
        raise SystemExit("--modes cevap uretimi gerektirir (--no-answer ile olmaz).")

    if modlar and "st" not in modlar:
        modlar.insert(0, "st")

    bag = None

    if modlar:

        from app import qa_memory               # noqa: E402
        from app.main import refine_step        # noqa: E402

        altinsiz = sum(1 for k in kalan if not k.get("altin_cevap"))

        if altinsiz:
            print(f"UYARI: {altinsiz} soruda altin_cevap yok; bu sorular "
                  "dogruluk olcumunden dislanir.\n"
                  "       Tamamlamak icin: python tools/bench_gold.py")

        # Sizinti korumasi: benchmark kaynakli ornekler dislanir
        if not args.allow_leak and "benchmark" not in qa_memory.QA_EXCLUDE_SOURCES:
            qa_memory.QA_EXCLUDE_SOURCES = list(qa_memory.QA_EXCLUDE_SOURCES) + ["benchmark"]

        # Toplu kosu: 429'da bekle (canli sohbette 0)
        glm_client.GLM_RATE_LIMIT_WAIT = max(glm_client.GLM_RATE_LIMIT_WAIT, 90)

        bag = {
            "qa_memory": qa_memory,
            "refine_step": refine_step,
            "chat_with_t1": chat_with_t1,
            "T1Error": T1Error,
            "grade": verifier.grade_against_gold,
            "SYSTEM_PROMPT": SYSTEM_PROMPT,
            "build_user_prompt": build_user_prompt,
        }

        print(f"Modlar: {', '.join(modlar)}  (soru basina {len(modlar)} "
              f"cevap + {len(modlar)} puanlama; T1 ~60 sn/cagri)")
        print(f"Ornek dislama: {qa_memory.QA_EXCLUDE_SOURCES or '-'}  "
              f"sorgu modu: {qa_memory.QA_QUERY_MODE}  adim: {qa_memory.QA_MAX_STEPS}")

    top_k = args.top_k or int(os.getenv("BENCH_TOP_K", "5"))

    # --------------------------------------------------------
    # YAPILANDIRMA PARMAK IZI
    # --------------------------------------------------------
    # Farkli ayarlarla uretilmis satirlarin ayni results.jsonl
    # icinde karismasi mumkundu ve fark edilmiyordu. Artik her
    # satirda hangi yapilandirmayla olculdugu yaziyor; ablasyon
    # karsilastirmalarinda bunu grupla.

    yapilandirma = {
        "hybrid": retrieval.HYBRID_ENABLED,
        "rrf_k": retrieval.RRF_K,
        "vector_w": retrieval.VECTOR_WEIGHT,
        "bm25_w": retrieval.BM25_WEIGHT,
        "vector_cand": retrieval.VECTOR_CANDIDATE_K,
        "bm25_cand": retrieval.BM25_CANDIDATE_K,
        "rerank_cand": retrieval.RERANK_CANDIDATES,
        "article_boost": retrieval.ARTICLE_BOOST,
        "top_k": top_k,
        "max_parents": MAX_PARENTS,
        "max_context": MAX_CONTEXT_CHARS,
        "cevap": cevap_var,
    }

    yapilandirma_imza = hashlib.sha1(
        json.dumps(yapilandirma, sort_keys=True).encode()
    ).hexdigest()[:10]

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
                "beklenen_sayfa": kayit.get("beklenen_sayfa"),
                "yapilandirma": yapilandirma_imza,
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

                # C2: asama bazli hata alani. Eskiden tek bir
                # "hata" alani vardi ve ozetleme onu goren her
                # satiri atiyordu - T1 koptugunda BASARILI
                # retrieval verisi de cope gidiyordu.
                satir["hata_retrieval"] = f"{exc!r}"

                cikti.write(json.dumps(satir, ensure_ascii=False) + "\n")
                cikti.flush()
                print(f"  [{index}/{len(kalan)}] HATA {exc!r}")
                continue

            children = sonuc["children"]
            parents = sonuc["parents"]

            # O6: once cagriya ait kopya; eski retrieve() imzasi
            # icin last_timings'e dus.
            zamanlar = dict(
                sonuc.get("timings") or retrieval.last_timings
            )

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

            # ------------------------------------------------
            # BOZULMA BAYRAKLARI (C1)
            # ------------------------------------------------
            # rerank_ok=False  -> sira rerank EDILMEMIS
            # bm25_ok=False    -> hibrit degil, vector-only
            # None             -> o asama hic calistirilmadi
            #
            # Bu satirlar "hatali" degil; sonuc uretildi. Ama
            # ozette ayri raporlaniyorlar cunku olculen sistem
            # amaclanan sistem degil.

            satir["vector_dolu"] = zamanlar.get("vector_dolu")
            satir["bm25_dolu"] = zamanlar.get("bm25_dolu")
            satir["rerank_kirpilan"] = zamanlar.get("rerank_kirpilan")

            satir["rerank_ok"] = zamanlar.get("rerank_ok")
            satir["bm25_ok"] = zamanlar.get("bm25_ok")

            if zamanlar.get("rerank_reason"):
                satir["rerank_sebep"] = zamanlar["rerank_reason"]

            if zamanlar.get("bm25_reason"):
                satir["bm25_sebep"] = zamanlar["bm25_reason"]

            satir["bozulma"] = (
                zamanlar.get("rerank_ok") is False
                or zamanlar.get("bm25_ok") is False
            )

            rank = rank_bul(children, kayit["beklenen_chunk_id"])

            satir["rank"] = rank
            satir["dondurulen"] = len(children)

            for k in K_DEGERLERI:
                satir[f"hit@{k}"] = bool(rank and rank <= k)
                satir[f"ndcg@{k}"] = ndcg_at_k(rank, k)

            satir["mrr"] = (1.0 / rank) if rank else 0.0

            # ------------------------------------------------
            # UC KADEMELI ISABET  (C3 + O4)
            # ------------------------------------------------
            # chunk_hit   katı  : tam olarak beklenen child geldi
            # parent_hit  orta  : dogru parent CONTEXT'E GIRDI
            # sayfa_hit   yumusak: dogru belge+sayfa context'te
            #
            # Neden uc kademe:
            #   - chunk_hit tek dogru cevap varsayiyor. Ayni
            #     parent'in komsu child'i cogu zaman ayni bilgiyi
            #     tasiyor; sistem "esit derecede dogru ama farkli"
            #     bir chunk dondurdugunde 0 puan aliyordu.
            #   - parent_hit ESKIDEN retrieve()'in dondurdugu TAM
            #     listeye bakiyordu. Ama MAX_PARENTS=4 < top_k=5
            #     ve karakter butcesi de kesiyor: 5. parent asla
            #     context'e girmiyor ama True sayiliyordu.
            #     Artik select_context_parents() ile GERCEK context.
            #
            # Ucunun birlikte okunmasi chunking mi retrieval mi
            # sorunu oldugunu ayirir.

            satir["chunk_hit"] = bool(rank)

            context_parents = [
                parent for parent, _ in select_context_parents(parents)
            ]

            context_ids = [
                p.get("chunk_id") for p in context_parents
            ]

            satir["context_parent_sayisi"] = len(context_parents)

            satir["parent_hit"] = (
                kayit.get("beklenen_parent_id") in context_ids
            )

            # Eski metrik: aday listesinde var miydi? Ikisi
            # arasindaki fark = context penceresi yuzunden
            # kaybedilen dogru cevap orani.
            satir["parent_aday_hit"] = any(
                p.get("chunk_id") == kayit.get("beklenen_parent_id")
                for p in parents
            )

            beklenen_sayfa = kayit.get("beklenen_sayfa")
            beklenen_belge = kayit.get("beklenen_belge")

            satir["sayfa_hit"] = (
                beklenen_sayfa is not None
                and any(
                    p.get("page") == beklenen_sayfa
                    and p.get("document_name") == beklenen_belge
                    for p in context_parents
                )
            )

            # ------------------------------------------------
            # CEVAP + JUDGE
            # ------------------------------------------------

            if cevap_var:

                context = build_context(parents)
                sources = judge_sources(build_sources(children), parents)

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
                    # C2: retrieval basariliydi, sadece cevap
                    # uretimi coktu. Retrieval metrikleri
                    # gecerli kalmali.
                    satir["hata_t1"] = f"{exc}"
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

                # ThinkRetrieve karsilastirmasi (ayni context)
                if modlar and satir.get("cevap"):

                    satir["zorluk"] = kayit.get("zorluk")
                    satir.update(
                        modlari_calistir(kayit, context, satir["cevap"], modlar, bag)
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

    # ==========================================================
    # IKI AYRI GECERLILIK KOVASI  (C2)
    # ==========================================================
    # Eskiden tek kova vardi:
    #     gecerli = [s for s in satirlar if "hata" not in s]
    # ve "hata" hem retrieval hem T1 hem GLM hatasinda set
    # ediliyordu. Sonuc: T1 tuneli koptugunda BASARILI retrieval
    # verisi de atiliyordu.
    #
    # Gercek ornek - 5 soruluk kosu, 5'inde de retrieval calisti:
    #     "gecerli": 0, "recall@5": 0.0, "ortalama_rank": null
    #
    # 1000 soruluk kosuda T1'in %10'unda kopmasi normal; o
    # durumda retrieval sonuclarinin da %10'u atilirdi ve
    # ortaya yanli bir orneklem cikardi.

    retrieval_gecerli = [
        s for s in satirlar
        if "hata_retrieval" not in s and "hata" not in s
    ]

    cevap_gecerli = [
        s for s in retrieval_gecerli
        if "hata_t1" not in s and s.get("cevap")
    ]

    gecerli = retrieval_gecerli
    n = len(gecerli)

    # ==========================================================
    # I6: gecerli satir yokken ozet YAZMA
    # ==========================================================
    # Eskiden her metrigi 0,0 koyup summary.json yaziyordu.
    # "kosu basarisiz" ile "sistem gercekten kotu" ayirt
    # edilemiyordu.

    if n == 0:
        print()
        print("=" * 62)
        print("OZET YAZILMADI - hicbir satirda retrieval basarili olmadi.")
        print("=" * 62)
        print(f"  toplam satir      {len(satirlar)}")

        sebepler = {}
        for s in satirlar:
            sebep = (
                s.get("hata_retrieval")
                or s.get("hata")
                or s.get("hata_t1")
                or "bilinmiyor"
            )
            anahtar = str(sebep)[:70]
            sebepler[anahtar] = sebepler.get(anahtar, 0) + 1

        print("  hata dagilimi:")
        for sebep, adet in sorted(
            sebepler.items(), key=lambda i: -i[1]
        )[:5]:
            print(f"    {adet:>4}x  {sebep}")

        print()
        print("  summary.json'a DOKUNULMADI (onceki kosu korundu).")
        csv_yaz(satirlar)
        return

    meta = meta_oku()

    ozet = {
        "soru_sayisi": len(satirlar),
        "gecerli": n,
        "retrieval_gecerli": n,
        "cevap_gecerli": len(cevap_gecerli),
        "hatali": len(satirlar) - n,
        "hata_retrieval": sum(
            1 for s in satirlar
            if "hata_retrieval" in s or "hata" in s
        ),
        "hata_t1": sum(1 for s in satirlar if "hata_t1" in s),
        "elenen_soru": elenen,
        "top_k": top_k,
        "belge_filtresi": meta.get("belge_filtresi"),
        "kapsanan_belgeler": meta.get("kapsanan_belgeler", []),
    }

    # ==========================================================
    # BOZULMA RAPORU  (C1)
    # ==========================================================
    # Bu metrikler hangi sistemi olctugumuzu soyluyor. Rapora
    # bakarken ILK BAKILACAK yer burasi: oranlar dusukse asagidaki
    # recall/MRR sayilari amaclanan sistemi degil, bozulmus bir
    # sistemi tarif ediyor.

    def _oran(alan):
        bilinen = [
            s for s in gecerli if s.get(alan) is not None
        ]
        if not bilinen:
            return None
        return yuzde(
            sum(1 for s in bilinen if s.get(alan)), len(bilinen)
        )

    ozet["saglik"] = {
        "rerank_calisti": _oran("rerank_ok"),
        "bm25_calisti": _oran("bm25_ok"),
        "bozulmus_satir": yuzde(
            sum(1 for s in gecerli if s.get("bozulma")), n
        ),
    }

    # Yapilandirma karisimi kontrolu
    imzalar = {}
    for s in gecerli:
        imza = s.get("yapilandirma")
        if imza:
            imzalar[imza] = imzalar.get(imza, 0) + 1

    if imzalar:
        ozet["yapilandirma_imzalari"] = imzalar

        if len(imzalar) > 1:
            print()
            print(
                "UYARI: sonuclar BIRDEN FAZLA yapilandirmadan "
                f"geliyor ({len(imzalar)} farkli imza). Ozet "
                "karisik veri uzerinden hesaplandi."
            )
            for imza, adet in imzalar.items():
                print(f"    {imza}  {adet} satir")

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

    # Uc kademeli isabet (C3 + O4)
    ozet["chunk_hit"] = yuzde(
        sum(1 for s in gecerli if s.get("chunk_hit")), n
    )

    ozet["parent_hit"] = yuzde(
        sum(1 for s in gecerli if s.get("parent_hit")), n
    )

    ozet["parent_aday_hit"] = yuzde(
        sum(1 for s in gecerli if s.get("parent_aday_hit")), n
    )

    # Aday listesinde vardi ama context'e giremedi:
    # dogrudan "context penceresi yuzunden kaybedilen" orani
    ozet["context_penceresinde_kayip"] = yuzde(
        sum(
            1 for s in gecerli
            if s.get("parent_aday_hit") and not s.get("parent_hit")
        ),
        n,
    )

    sayfali = [
        s for s in gecerli if s.get("beklenen_sayfa") is not None
    ]

    if sayfali:
        ozet["sayfa_hit"] = yuzde(
            sum(1 for s in sayfali if s.get("sayfa_hit")), len(sayfali)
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

    # ---- aday havuzu teshisi ----
    dolu_v = [s for s in gecerli if s.get("vector_dolu") is not None]
    if dolu_v:
        ozet["vector_havuz_dolu"] = yuzde(
            sum(1 for s in dolu_v if s.get("vector_dolu")), len(dolu_v)
        )

    dolu_b = [s for s in gecerli if s.get("bm25_dolu") is not None]
    if dolu_b:
        ozet["bm25_havuz_dolu"] = yuzde(
            sum(1 for s in dolu_b if s.get("bm25_dolu")), len(dolu_b)
        )

    kirp = [
        s["rerank_kirpilan"] for s in gecerli
        if isinstance(s.get("rerank_kirpilan"), (int, float))
    ]
    if kirp:
        ozet["rerank_gormedigi_aday"] = round(sum(kirp) / len(kirp), 1)

    maddeli = sum(1 for s in gecerli if s.get("madde_terimleri"))
    ozet["madde_iceren_soru"] = yuzde(maddeli, n)

    # ---- cevap kalitesi ----
    yargili = [
        s for s in cevap_gecerli if s.get("verifier_status") == "ok"
    ]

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

    modlar_ozet = mod_ozeti(satirlar)

    if modlar_ozet:
        ozet["modlar"] = modlar_ozet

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

    # ==========================================================
    # SAGLIK - ILK BAKILACAK YER  (C1)
    # ==========================================================
    # Asagidaki recall/MRR sayilari ancak bu oranlar yuksekse
    # amaclanan sistemi tarif eder.

    saglik = ozet.get("saglik") or {}

    print()
    print("=" * 62)
    print("SAGLIK  (once buraya bak)")
    print("=" * 62)

    def _yaz(etiket, deger, esik=95.0):
        if deger is None:
            print(f"  {etiket:<18} -       (calistirilmadi)")
            return
        isaret = "" if deger >= esik else "   <<< DUSUK"
        print(f"  {etiket:<18} %{deger}{isaret}")

    _yaz("Rerank calisti", saglik.get("rerank_calisti"))
    _yaz("BM25 calisti", saglik.get("bm25_calisti"))

    bozuk = saglik.get("bozulmus_satir")
    if bozuk:
        print(f"  {'Bozulmus satir':<18} %{bozuk}   <<< bu satirlarda"
              " olculen sistem amaclanan sistem DEGIL")

    print(f"  {'Retrieval hatasi':<18} {ozet.get('hata_retrieval', 0)}")
    print(f"  {'T1/cevap hatasi':<18} {ozet.get('hata_t1', 0)}"
          "   (retrieval metrikleri yine de gecerli)")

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
    print(f"  Ortalama rank      {ozet['ortalama_rank']}")
    print(f"  Hic bulunamayan    %{ozet['hic_bulunamayan']}")

    print()
    print("  ISABET (kati -> yumusak)")
    print(f"    chunk_hit        %{ozet.get('chunk_hit')}"
          "   tam beklenen child")
    print(f"    parent_hit       %{ozet.get('parent_hit')}"
          "   dogru parent CONTEXT'E girdi")
    if ozet.get("sayfa_hit") is not None:
        print(f"    sayfa_hit        %{ozet['sayfa_hit']}"
              "   dogru belge+sayfa context'te")

    kayip = ozet.get("context_penceresinde_kayip")
    if kayip:
        print(f"    aday listede vardi ama context'e giremedi: %{kayip}")
        print(f"      (parent_aday_hit %{ozet.get('parent_aday_hit')}"
              f" -> parent_hit %{ozet.get('parent_hit')})")
        print("      MAX_PARENTS / MAX_CONTEXT_CHARS'i yukseltmeyi dusun")

    if ozet.get("rerank_gormedigi_aday"):
        print()
        print("  ADAY HAVUZU")
        print(f"    vector havuz dolu  %{ozet.get('vector_havuz_dolu')}"
              "   (tavana dayaniyorsa VECTOR_CANDIDATE_K'yi arttir)")
        print(f"    bm25 havuz dolu    %{ozet.get('bm25_havuz_dolu')}"
              "   (BM25_CANDIDATE_K)")
        print(f"    reranker'in HIC gormedigi aday: "
              f"{ozet['rerank_gormedigi_aday']}"
              "   <<< RERANK_CANDIDATES kirpiyor")

    if "ortalama_ortak_aday" in ozet:
        print(f"  Ortak aday         {ozet['ortalama_ortak_aday']}"
              "  (iki retriever'in da buldugu)")

    if ozet.get("judge_calisti"):
        print()
        print("=" * 62)
        print(f"CEVAP KALITESI  ({ozet['judge_calisti']} yargi"
              f" / {ozet.get('cevap_gecerli', 0)} cevap)")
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

    if ozet.get("modlar"):
        modlari_yazdir(ozet["modlar"])


MOD_ADLARI = {
    "st": "ST   (tek tur)",
    "tts": "TTS  (orneksiz 2. tur)",
    "sicl": "S-ICL (statik ornek)",
    "rand": "Rand (rastgele ornek)",
    "tr": "TR   (ThinkRetrieve)",
}


def modlari_yazdir(m):

    print()
    print("=" * 62)
    print("THINKRETRIEVE KARSILASTIRMASI  (altin cevaba gore dogruluk)")
    print("=" * 62)

    for mod, d in m["dogruluk"].items():
        print(f"  {MOD_ADLARI.get(mod, mod):<26} %{d['yuzde']:<6} (n={d['n']})")

    if m.get("karsilastirma"):
        print()
        print(f"  {'karsilastirma':<16}{'n':>4}{'yardim':>8}{'zarar':>7}"
              f"{'net':>8}{'McNemar p':>12}")
        for c in m["karsilastirma"]:
            print(f"  {c['taban'] + ' -> ' + c['yontem']:<16}{c['n']:>4}"
                  f"{c['yardim']:>8}{c['zarar']:>7}"
                  f"{('%' + str(c['net_yuzde'])):>8}{c['mcnemar_p']:>12}")

    if m.get("zorluk"):
        print()
        for z, d in m["zorluk"].items():
            print(f"  zorluk={z:<8} " + "  ".join(
                f"{k}=%{v}" for k, v in d.items()))

    if m.get("esik_taramasi"):
        print()
        print("  QA_MIN_SIMILARITY taramasi (tr esigi gecmezse st):")
        for e in m["esik_taramasi"]:
            print(f"    esik {e['esik']:.2f}  dogruluk %{e['dogruluk']:<6}"
                  f" ikinci tur %{e['tetiklenme']}")

    print()
    print("  Okuma: TR, TTS ve Rand'i gecmiyorsa kazanc ornekten degil")
    print("  ikinci turdan ya da sanstandir (makale Tablo 1 mantigi).")


if __name__ == "__main__":
    main()
