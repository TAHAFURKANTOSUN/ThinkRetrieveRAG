"""
Soru-cevap hafizasi (QA memory).

Pipeline'daki yeri:

    soru -> retrieval -> T1 ARA CEVAP
                              |
                              v
              QA hafizasinda BENZER SORULAR   <-- burasi
                              |
                              v
              T1 SON CEVAP (ornekler = yontem/bicim rehberi)
                              |
                              v
                        GLM dogrulama

Bu hafiza bir BILGI KAYNAGI DEGIL. Ornekler T1'e benzer bir
sorunun nasil cevaplandigini (yapi, hangi noktalara deginildigi,
madde/sayfa atfi) gosterir; olgular yine yalnizca yuklenen
belgelerden (CONTEXT) gelir. GLM dogrulayicisi da ornekleri
kaynak saymaz.

Hafiza iki yoldan buyur:
    verified   GLM'in PASS (ve yeterli guven) verdigi canli cevaplar
    generated  tools/qa_seed.py ile belgelerden uretilip GLM'den
               PASS alan soru-cevaplar
    benchmark  tools/qa_seed.py --from-bench (eski kosulardaki PASS)

Ayri bir OpenSearch index'inde durur (QA_INDEX); belge index'ine
dokunmaz. Index yoksa ilk kullanimda olusturulur.

Tasarim kurali (glm_client ile ayni): bu moduldeki arama/ekleme
fonksiyonlari exception FIRLATMAZ. Hafiza cokerse sohbet eski
tek turlu akisla devam eder.
"""

import hashlib
import logging
import os
import re
import time
import unicodedata

from dotenv import load_dotenv


load_dotenv()


logger = logging.getLogger("rag.qa")


def _flag(name, default):
    return os.getenv(name, default).lower() in ("1", "true", "yes")


# ============================================================
# CONFIG
# ============================================================

QA_ENABLED = _flag("QA_ENABLED", "true")

QA_INDEX = os.getenv("QA_INDEX", "rag_qa_examples")

# Hafizadan kac aday cekilecek / prompt'a en fazla kac ornek girecek
QA_TOP_K = int(os.getenv("QA_TOP_K", "5"))
QA_MAX_EXAMPLES = int(os.getenv("QA_MAX_EXAMPLES", "2"))

# Kosinus benzerligi esigi (-1..1). Bunun altindaki ornekler
# kullanilmaz; hic ornek kalmazsa ikinci T1 turu CALISMAZ ve ara
# cevap dogrudan son cevap olur. Mursit normalize vektor uretiyor.
#   python -m app.qa_memory "soru"   ile gercek skorlari gor.
# Olculen (Mursit-Large-TR-Retrieval, "kamu hukuku ile ozel hukuk
# nasil ayrilir"): ayni konu 0.67, yakin konu 0.50-0.52, alakasiz
# 0.30-0.42. Temel Mursit-Large'da (MLM modeli, embedding icin
# egitilmemis) her sey 0.90-0.92'ye yigiliyordu; o model icin
# hicbir esik calismaz.
QA_MIN_SIMILARITY = float(os.getenv("QA_MIN_SIMILARITY", "0.60"))

# Canli sohbette PASS alan cevaplar otomatik eklensin mi
QA_AUTO_STORE = _flag("QA_AUTO_STORE", "true")

# Otomatik ekleme icin GLM guven esigi (confidence yoksa eklenmez)
QA_STORE_MIN_CONFIDENCE = float(
    os.getenv("QA_STORE_MIN_CONFIDENCE", "0.7")
)

# Aramada dislanacak kaynaklar, virgulle. Ornegin benchmark
# sorularinin cevap olcumune sizmamasi icin: QA_EXCLUDE_SOURCES=benchmark
QA_EXCLUDE_SOURCES = [
    s.strip()
    for s in os.getenv("QA_EXCLUDE_SOURCES", "").split(",")
    if s.strip()
]

# Prompt'ta ornek basina karakter siniri
QA_EXAMPLE_Q_CHARS = int(os.getenv("QA_EXAMPLE_Q_CHARS", "300"))
QA_EXAMPLE_A_CHARS = int(os.getenv("QA_EXAMPLE_A_CHARS", "700"))

DIMENSION = int(os.getenv("MURSIT_DIMENSION", "1024"))


# ------------------------------------------------------------
# ThinkRetrieve uyumu (arXiv:2608.10928)
# ------------------------------------------------------------
# QA_QUERY_MODE:
#   qa  (varsayilan) makaledeki QA-QA: korpus vektoru = soru + cevap,
#       sorgu = soru + ARA CEVAP (Eq. 5). Makalede Q-Q'dan iyi
#       (MATH-500 %91.0 vs %90.2). Ara cevap, modelin o anki
#       "inancini" aramaya tasiyor.
#   q   eski davranis: ikisi de sadece soru.
# Mod degisirse mevcut vektorler uyumsuz kalir:
#   python -m app.qa_memory --reembed
QA_QUERY_MODE = os.getenv("QA_QUERY_MODE", "qa").strip().lower()

if QA_QUERY_MODE not in ("qa", "q"):
    QA_QUERY_MODE = "qa"

# Vektore giren cevap/ara cevap kismi (karakter)
QA_EMBED_ANSWER_CHARS = int(os.getenv("QA_EMBED_ANSWER_CHARS", "1000"))

# Ara cevap -> ornek -> son cevap dongusunun en fazla kac kez
# donecegi (makalede k adim). Her adim bir T1 cagrisi daha demek;
# T4'te ~60 sn. Her adimda daha once verilen ornekler dislanir.
QA_MAX_STEPS = max(1, int(os.getenv("QA_MAX_STEPS", "1")))

# Canli sohbette otomatik eklenen (verified) ornekler onay
# beklesin mi. Makalede korpus statik; burada GLM'in kacirdigi bir
# hata sonraki sorularda ornek olarak geri donebilir. false ->
# "pending" olarak eklenir, admin panelinden onaylanana kadar
# aramada KULLANILMAZ.
QA_AUTO_APPROVE = _flag("QA_AUTO_APPROVE", "false")

STATUS_APPROVED = "approved"
STATUS_PENDING = "pending"


SOURCE_VERIFIED = "verified"
SOURCE_GENERATED = "generated"
SOURCE_BENCHMARK = "benchmark"
SOURCE_MANUAL = "manual"


# ============================================================
# INDEX
# ============================================================

INDEX_BODY = {
    "settings": {
        "index": {
            "knn": True,
            "knn.algo_param.ef_search": 100,
        }
    },
    "mappings": {
        "properties": {
            "qa_id": {"type": "keyword"},
            "question": {"type": "text"},
            "answer": {"type": "text", "index": False},
            "source": {"type": "keyword"},
            "documents": {"type": "keyword"},
            "verdict": {"type": "keyword"},
            "confidence": {"type": "float"},
            "created_at": {"type": "date", "format": "epoch_second"},
            "updated_at": {"type": "date", "format": "epoch_second"},
            # Admin paneli: ornek kac kez ikinci turda kullanildi
            "use_count": {"type": "integer"},
            # approved | pending (bos = approved; eski kayitlar)
            "status": {"type": "keyword"},
            # vektorun hangi modla uretildigi (qa | q)
            "embed_mode": {"type": "keyword"},
            "last_used_at": {"type": "date", "format": "epoch_second"},
            "embedding": {
                "type": "knn_vector",
                "dimension": DIMENSION,
                "method": {
                    "name": "hnsw",
                    "space_type": "cosinesimil",
                    "engine": "lucene",
                    "parameters": {"ef_construction": 128, "m": 16},
                },
            },
        }
    },
}


_index_ready = False


def _client():
    from app.opensearch.client import get_client
    return get_client()


def _embed(text):
    from app.embeddings.mursit import get_mursit
    return get_mursit().encode(text)


def ensure_index():
    """QA index'i yoksa olusturur. Doner: True/False."""

    global _index_ready

    if _index_ready:
        return True

    client = _client()

    if not client.indices.exists(index=QA_INDEX):
        client.indices.create(index=QA_INDEX, body=INDEX_BODY)
        logger.info("[QA] index olusturuldu: %s", QA_INDEX)
    else:
        # Sonradan eklenen alanlar (use_count vb.) eski index'te
        # yoksa ekle; var olan alanlar degismez.
        yeni = {
            key: INDEX_BODY["mappings"]["properties"][key]
            for key in ("updated_at", "use_count", "last_used_at",
                        "status", "embed_mode")
        }
        try:
            client.indices.put_mapping(
                index=QA_INDEX, body={"properties": yeni}
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("[QA] mapping guncellenemedi: %r", exc)

    _index_ready = True

    return True


# ============================================================
# YARDIMCILAR
# ============================================================

def normalize_question(text):
    """Ayni sorunun kucuk yazim farklarini tek kimlige indirger."""

    text = unicodedata.normalize("NFC", text or "")
    text = text.replace("I", "ı").replace("İ", "i").lower()

    # Kullanicilar Turkce karakteri bazen yazmiyor ("yapilir" /
    # "yapılır"); ikisi ayni soru sayilsin.
    text = text.translate(str.maketrans("çğıöşüâîû", "cgiosuaiu"))

    text = re.sub(r"[^\w\s]", " ", text)

    return re.sub(r"\s+", " ", text).strip()


def qa_id_for(question):
    """Soru metninden deterministik kimlik. Ayni soru yeniden
    eklenirse eski kaydin UZERINE yazilir (en guncel cevap kalir)."""

    return "qa_" + hashlib.sha1(
        normalize_question(question).encode("utf-8")
    ).hexdigest()[:32]


_ATIF_SATIRI = re.compile(
    r"^\s*[-*•]?\s*\**\s*(kaynak(lar)?|kaynakça)\s*:?\**.*$",
    re.IGNORECASE | re.MULTILINE,
)
_ATIF_PARANTEZ = re.compile(
    r"\s*\((?=[^()]*(?:belge|sayfa|s\.\s*\d|kaynak))[^()]*\)",
    re.IGNORECASE,
)
_ATIF_KAYNAK_N = re.compile(r"\bKAYNAK\s*\d+\b[^\n]*", re.IGNORECASE)
_ATIF_SAYFA = re.compile(r"\b(sayfa|s\.)\s*:?\s*\d+(\s*[-–]\s*\d+)?", re.IGNORECASE)


def strip_citations(text):
    """Ornek cevabindan belge/sayfa atiflarini cikarir.

    Ornekler YONTEM rehberi; "KAYNAK 1 (Belge: X, Sayfa: 2)" gibi
    atiflar baska bir belgenin sayfa numarasini yeni cevaba
    tasiyabiliyor (olculen: benchmark PASS cevaplarinin 25'inin
    21'inde vardi). Makaledeki cevap-sizintisi kontrolunun karsiligi.
    """

    text = text or ""

    text = _ATIF_SATIRI.sub("", text)
    text = _ATIF_KAYNAK_N.sub("", text)
    text = _ATIF_PARANTEZ.sub("", text)
    text = _ATIF_SAYFA.sub("", text)

    # Bosalan madde isaretleri ve fazla bos satirlar
    text = re.sub(r"^\s*[-*•]\s*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"[ \t]+([.,;:])", r"\1", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def corpus_text(question, answer):
    """Korpus tarafi vektor metni (makale: e_j = Enc(q_j, a_j))."""

    question = (question or "").strip()

    if QA_QUERY_MODE != "qa" or not answer:
        return question

    return question + "\n" + _clip(
        strip_citations(answer), QA_EMBED_ANSWER_CHARS
    )


def query_text(question, draft=None):
    """Sorgu tarafi vektor metni (makale: q_t = Enc(x_test, y_t))."""

    question = (question or "").strip()

    if QA_QUERY_MODE != "qa" or not (draft or "").strip():
        return question

    return question + "\n" + _clip(
        strip_citations(draft), QA_EMBED_ANSWER_CHARS
    )


def score_to_cosine(score):
    """Lucene cosinesimil skoru (1 + cos) / 2 -> cos."""

    return 2.0 * float(score) - 1.0


def _clip(text, limit):

    text = (text or "").strip()

    if len(text) <= limit:
        return text

    kirpik = text[:limit]
    sinirdan = kirpik.rsplit(" ", 1)[0]

    if len(sinirdan) >= 0.8 * len(kirpik):
        kirpik = sinirdan

    return kirpik + " [...]"


# ============================================================
# EKLEME
# ============================================================

def add_example(
    question,
    answer,
    source=SOURCE_VERIFIED,
    documents=None,
    verdict=None,
    confidence=None,
    refresh=False,
    status=None,
    preserve_existing=False,
):
    """Hafizaya bir soru-cevap ekler (ya da ayni soruyu gunceller).

    status verilmezse: verified -> QA_AUTO_APPROVE'a gore pending ya
    da approved; diger kaynaklar approved.

    preserve_existing=True (canli sohbetin otomatik kaydi): ayni soru
    zaten varsa ve kayit ONAY BEKLEYEN bir oneri degilse DOKUNULMAZ.
    Eskiden canli cevap elle duzeltilmis/onayli ornegin uzerine
    yaziliyor, onayli durumu da miras aliyordu: incelenmemis cevap
    admin onayi olmadan kullanima giriyordu. Durum alani olmayan
    eski kayitlar (onayli sayilir) da korunur.

    Doner: (ok: bool, qa_id | hata)   hata "exists" = korundu
    """

    question = (question or "").strip()
    answer = (answer or "").strip()

    if len(question) < 8 or len(answer) < 20:
        return False, "too_short"

    try:

        ensure_index()

        qa_id = qa_id_for(question)

        # Ayni soru yeniden eklenirse kullanim sayaci ve eklenme
        # zamani sifirlanmasin
        alanlar = ["use_count", "last_used_at", "status", "created_at"]

        if preserve_existing:
            # Koruma "bulunamadi"yi "okunamadi"dan ayirmali: zaman asimi
            # gibi bir hatada kayit yok sanilip ustune yazilirdi.
            try:
                onceki = _get_source_strict(qa_id, alanlar) or {}
            except Exception as exc:  # noqa: BLE001
                logger.warning("[QA] %s okunamadi, otomatik kayit "
                               "atlandi: %r", qa_id, exc)
                return False, "lookup_failed"
        else:
            onceki = _get_source(qa_id, alanlar) or {}

        if (
            preserve_existing
            and onceki
            and onceki.get("status") != STATUS_PENDING
        ):
            logger.info(
                "[QA] %s zaten var (%s), otomatik kayit dokunmadi",
                qa_id, onceki.get("status") or "approved",
            )
            return False, "exists"

        if status is None:
            if source == SOURCE_VERIFIED and not QA_AUTO_APPROVE:
                # Onaylanmis bir kayit tekrar dogrulaninca geri
                # "beklemede"ye dusmesin
                status = (
                    STATUS_APPROVED
                    if onceki.get("status") == STATUS_APPROVED
                    else STATUS_PENDING
                )
            else:
                status = STATUS_APPROVED

        body = {
            "qa_id": qa_id,
            "question": question,
            "answer": answer,
            "source": source,
            "documents": [d for d in (documents or []) if d],
            "verdict": verdict,
            "confidence": confidence,
            "created_at": onceki.get("created_at") or int(time.time()),
            "use_count": onceki.get("use_count") or 0,
            "last_used_at": onceki.get("last_used_at"),
            "status": status,
            "embed_mode": QA_QUERY_MODE,
            "embedding": _embed(corpus_text(question, answer)).tolist(),
        }

        if onceki:
            body["updated_at"] = int(time.time())

        _client().index(
            index=QA_INDEX,
            id=qa_id,
            body=body,
            refresh=refresh,
        )

        return True, qa_id

    except Exception as exc:  # noqa: BLE001

        logger.error("[QA] ekleme basarisiz: %r", exc)

        return False, repr(exc)[:200]


def _bulunamadi_mi(exc):
    """OpenSearch NotFoundError (404) mu (test sahteleri dahil)."""

    return (
        getattr(exc, "status_code", None) == 404
        or type(exc).__name__ in ("NotFoundError", "NotFound")
    )


def _get_source_strict(qa_id, includes=None):
    """Kayit yoksa None; baska her hata YUKARI firlatilir."""

    try:
        kwargs = {"index": QA_INDEX, "id": qa_id}
        if includes:
            kwargs["_source_includes"] = includes
        return _client().get(**kwargs).get("_source")
    except Exception as exc:  # noqa: BLE001
        if _bulunamadi_mi(exc):
            return None
        raise


def _get_source(qa_id, includes=None):
    """Tek kaydin _source'u; yoksa None (exception firlatmaz)."""

    try:
        kwargs = {"index": QA_INDEX, "id": qa_id}
        if includes:
            kwargs["_source_includes"] = includes
        return _client().get(**kwargs).get("_source")
    except Exception:  # noqa: BLE001  (NotFound dahil)
        return None


def should_store(answer, verification):
    """Canli cevap hafizaya otomatik eklenmeli mi."""

    if not (QA_ENABLED and QA_AUTO_STORE):
        return False

    if not verification or verification.get("verifier_status") != "ok":
        return False

    if verification.get("verdict") != "PASS":
        return False

    confidence = verification.get("confidence")

    if confidence is None or confidence < QA_STORE_MIN_CONFIDENCE:
        return False

    return bool((answer or "").strip())


# ============================================================
# ARAMA
# ============================================================

def _search_filters():
    """Aramada her zaman gecerli dislamalar."""

    must_not = [{"term": {"status": STATUS_PENDING}}]

    if QA_EXCLUDE_SOURCES:
        must_not.append({"terms": {"source": QA_EXCLUDE_SOURCES}})

    return must_not


_knn_filter_ok = True


def _knn_search(client, vector, aday, exclude_ids=()):
    """Dislamalar kNN'in ICINDE uygulanir (lucene verimli filtreleme).

    Eskiden must_not kNN'in DISINDAydi: once en yakin `aday` kayit
    getiriliyor, onay bekleyenler / dislanan kaynaklar ANCAK SONRA
    atiliyordu. Bu kayitlar (canli sorulara ve benchmark sorularina)
    en yakin komsular oldugu icin havuzu doldurup onayli ornekleri
    disarida birakiyordu. kNN filtresini desteklemeyen eski bir
    OpenSearch'te bir kez eski bicime dusulur.
    """

    global _knn_filter_ok

    must_not = _search_filters()

    if exclude_ids:
        must_not = must_not + [{"terms": {"qa_id": sorted(exclude_ids)}}]

    kaynak = ["qa_id", "question", "answer", "source", "documents"]

    if _knn_filter_ok:
        try:
            return client.search(
                index=QA_INDEX,
                body={
                    "size": aday,
                    "_source": kaynak,
                    "query": {"knn": {"embedding": {
                        "vector": vector,
                        "k": aday,
                        "filter": {"bool": {"must_not": must_not}},
                    }}},
                },
            )
        except Exception as exc:  # noqa: BLE001
            # Yalnizca "filter alani bilinmiyor" (HTTP 400) kalici
            # geri dusus sebebi; baglanti hatasi gibi gecici bir
            # hata bunu surec boyunca kapatmamali.
            if not (
                getattr(exc, "status_code", None) == 400
                and "filter" in str(exc).lower()
            ):
                raise
            _knn_filter_ok = False
            logger.warning(
                "[QA] kNN filtresi desteklenmiyor, sonradan filtreye "
                "donuluyor: %r", exc,
            )

    return client.search(
        index=QA_INDEX,
        body={
            "size": aday,
            "_source": kaynak,
            "query": {"bool": {
                "must": [{"knn": {"embedding": {"vector": vector, "k": aday}}}],
                "must_not": must_not,
            }},
        },
    )


def find_similar(
    question,
    k=None,
    min_similarity=None,
    exclude_ids=None,
    draft=None,
):
    """Soruya (ve QA modunda ara cevaba) benzer, esigi gecen
    ornekleri doner. Onay bekleyen (pending) ornekler dahil edilmez.

    Doner: [{"qa_id", "question", "answer", "source",
             "documents", "similarity"}, ...]  (benzerlige gore)
    Hata / kapali / bos hafiza -> []
    """

    if not QA_ENABLED or not (question or "").strip():
        return []

    k = k or QA_TOP_K

    threshold = (
        QA_MIN_SIMILARITY if min_similarity is None else min_similarity
    )

    exclude_ids = set(exclude_ids or [])

    try:

        client = _client()

        if not _index_ready and not client.indices.exists(index=QA_INDEX):
            return []

        vector = _embed(query_text(question, draft)).tolist()

        aday = k * 3 + len(exclude_ids)

        response = _knn_search(client, vector, aday, exclude_ids)

    except Exception as exc:  # noqa: BLE001

        logger.error("[QA] arama basarisiz: %r", exc)

        return []

    results = []

    for hit in response["hits"]["hits"]:

        source = hit["_source"]

        similarity = score_to_cosine(hit.get("_score") or 0)

        if similarity < threshold:
            continue

        if source.get("qa_id") in exclude_ids:
            continue

        results.append({
            "qa_id": source.get("qa_id"),
            "question": source.get("question"),
            "answer": source.get("answer"),
            "source": source.get("source"),
            "documents": source.get("documents") or [],
            "similarity": round(similarity, 4),
        })

    results.sort(key=lambda r: r["similarity"], reverse=True)

    return results[:k]


def random_examples(k=None, exclude_ids=None, seed=None):
    """Makaledeki "Rand" taban cizgisi: anlamsal alaka OLMADAN
    rastgele ornekler (ayni dislamalarla)."""

    k = k or QA_MAX_EXAMPLES
    exclude_ids = list(exclude_ids or [])

    try:

        must_not = _search_filters()

        if exclude_ids:
            must_not.append({"terms": {"qa_id": exclude_ids}})

        response = _client().search(
            index=QA_INDEX,
            body={
                "size": k,
                "_source": ["qa_id", "question", "answer", "source",
                            "documents"],
                "query": {
                    "function_score": {
                        "query": {"bool": {"must_not": must_not}},
                        "random_score": (
                            {"seed": seed, "field": "_seq_no"}
                            if seed is not None else {}
                        ),
                    }
                },
            },
        )

    except Exception as exc:  # noqa: BLE001

        logger.error("[QA] rastgele ornek alinamadi: %r", exc)

        return []

    return [
        {**hit["_source"], "documents": hit["_source"].get("documents") or [],
         "similarity": None}
        for hit in response["hits"]["hits"]
    ]


def approve_examples(qa_ids):
    """Onay bekleyen ornekleri onaylar. Doner: guncellenen sayi."""

    ids = [i for i in (qa_ids or []) if i]

    if not ids:
        return 0

    response = _client().update_by_query(
        index=QA_INDEX,
        body={
            "query": {"terms": {"qa_id": ids}},
            "script": {
                "lang": "painless",
                "source": "ctx._source.status = params.s",
                "params": {"s": STATUS_APPROVED},
            },
        },
        refresh=True,
    )

    return response.get("updated", 0)


def public_examples(examples):
    """Arayuze giden kisa gorunum (cevap metni gitmez)."""

    return [
        {
            "question": e["question"],
            "similarity": e["similarity"],
            "source": e["source"],
        }
        for e in examples
    ]


# ============================================================
# KULLANIM SAYACI
# ============================================================

def record_usage(qa_ids):
    """Ikinci turda kullanilan orneklerin sayacini arttirir.

    Sohbeti yavaslatmamak icin hatalar yutulur.
    """

    now = int(time.time())

    for qa_id in qa_ids or []:

        if not qa_id:
            continue

        try:
            _client().update(
                index=QA_INDEX,
                id=qa_id,
                body={
                    "script": {
                        "lang": "painless",
                        "source": (
                            "ctx._source.use_count = "
                            "(ctx._source.use_count == null ? 0 : "
                            "ctx._source.use_count) + 1; "
                            "ctx._source.last_used_at = params.t"
                        ),
                        "params": {"t": now},
                    }
                },
                retry_on_conflict=3,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("[QA] kullanim sayaci guncellenemedi: %r", exc)


# ============================================================
# YONETIM (admin paneli)
# ============================================================

LIST_FIELDS = [
    "qa_id", "question", "answer", "source", "documents", "verdict",
    "confidence", "created_at", "updated_at", "use_count", "last_used_at",
    "status",
]

SORTS = {
    "newest": [{"created_at": {"order": "desc", "unmapped_type": "long"}}],
    "oldest": [{"created_at": {"order": "asc", "unmapped_type": "long"}}],
    "most_used": [
        {"use_count": {"order": "desc", "missing": "_last",
                       "unmapped_type": "long"}},
        {"created_at": {"order": "desc", "unmapped_type": "long"}},
    ],
    "least_used": [
        {"use_count": {"order": "asc", "missing": "_first",
                       "unmapped_type": "long"}},
        {"created_at": {"order": "asc", "unmapped_type": "long"}},
    ],
    "recently_used": [
        {"last_used_at": {"order": "desc", "missing": "_last",
                          "unmapped_type": "long"}},
    ],
    "confidence": [
        {"confidence": {"order": "desc", "missing": "_last",
                        "unmapped_type": "float"}},
    ],
}


class QAError(Exception):
    """Admin islemlerinde kullaniciya gosterilecek hata."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def build_list_body(
    text=None, source=None, sort="newest", page=1, size=25, status=None,
):
    """Liste sorgusu. Test edilebilir olsun diye ayri."""

    size = max(1, min(int(size or 25), 200))
    page = max(1, int(page or 1))

    must = []
    filters = []

    text = (text or "").strip()

    if text:
        must.append({
            "bool": {
                "should": [
                    {"match": {"question": {"query": text}}},
                    {"term": {"qa_id": text}},
                ],
                "minimum_should_match": 1,
            }
        })

    if source:
        filters.append({"term": {"source": source}})

    must_not = []

    if status == STATUS_PENDING:
        filters.append({"term": {"status": STATUS_PENDING}})
    elif status == STATUS_APPROVED:
        # Eski kayitlarda alan yok -> onayli sayilir
        must_not.append({"term": {"status": STATUS_PENDING}})

    body = {
        "from": (page - 1) * size,
        "size": size,
        "track_total_hits": True,
        "_source": LIST_FIELDS,
        "query": {
            "bool": {
                "must": must or [{"match_all": {}}],
                "filter": filters,
                "must_not": must_not,
            }
        },
    }

    # Metin aramasinda varsayilan siralama alaka duzeyi
    if not (text and sort in (None, "", "relevance")):
        body["sort"] = SORTS.get(sort) or SORTS["newest"]

    return body


def list_examples(
    text=None, source=None, sort="newest", page=1, size=25, status=None,
):
    """Doner: {"total", "page", "size", "items": [...]}"""

    client = _client()

    if not client.indices.exists(index=QA_INDEX):
        return {"total": 0, "page": 1, "size": size, "items": []}

    body = build_list_body(text, source, sort, page, size, status)

    response = client.search(index=QA_INDEX, body=body)

    total = response["hits"]["total"]
    total = total.get("value", 0) if isinstance(total, dict) else total

    return {
        "total": total,
        "page": max(1, int(page or 1)),
        "size": body["size"],
        "items": [hit["_source"] for hit in response["hits"]["hits"]],
    }


def get_example(qa_id):

    source = _get_source(qa_id, LIST_FIELDS)

    if not source:
        raise QAError("Example not found.", 404)

    return source


def create_example(question, answer, source=SOURCE_MANUAL):
    """Admin/arayuzden yeni ornek. Ayni soru varsa 409."""

    question = (question or "").strip()

    if _get_source(qa_id_for(question), ["qa_id"]):
        raise QAError("This question is already in Example Memory.", 409)

    ok, detail = add_example(
        question, answer, source=source, refresh=True,
        status=STATUS_APPROVED,
    )

    if not ok:
        raise QAError(
            "The question must be at least 8 characters and the answer at least 20."
            if detail == "too_short" else "Could not add the example.",
            400 if detail == "too_short" else 500,
        )

    return detail


def update_example(qa_id, question, answer):
    """Soru/cevap metnini gunceller.

    Soru degisirse kimlik de degisir (qa_id sorudan turetiliyor):
    yeni kayit yazilir, eskisi silinir. Kaynak, belgeler, guven ve
    kullanim sayaci korunur; soru degistiyse vektor yeniden hesaplanir.
    """

    question = (question or "").strip()
    answer = (answer or "").strip()

    if len(question) < 8 or len(answer) < 20:
        raise QAError("The question must be at least 8 characters and the answer at least 20.")

    eski = _get_source(qa_id)

    if not eski:
        raise QAError("Example not found.", 404)

    yeni_id = qa_id_for(question)

    if yeni_id != qa_id and _get_source(yeni_id, ["qa_id"]):
        raise QAError("This question is already in Example Memory.", 409)

    soru_degisti = normalize_question(question) != normalize_question(
        eski.get("question")
    )

    body = dict(eski)
    body.update({
        "qa_id": yeni_id,
        "question": question,
        "answer": answer,
        "updated_at": int(time.time()),
    })

    cevap_degisti = (eski.get("answer") or "").strip() != answer

    if (
        soru_degisti
        or (cevap_degisti and QA_QUERY_MODE == "qa")
        or not body.get("embedding")
        or eski.get("embed_mode") != QA_QUERY_MODE
    ):
        body["embedding"] = _embed(corpus_text(question, answer)).tolist()
        body["embed_mode"] = QA_QUERY_MODE

    client = _client()

    client.index(index=QA_INDEX, id=yeni_id, body=body, refresh=True)

    if yeni_id != qa_id:
        client.delete(index=QA_INDEX, id=qa_id, refresh=True)

    body.pop("embedding", None)

    return body


def delete_examples(qa_ids):
    """Doner: silinen kayit sayisi."""

    ids = [i for i in (qa_ids or []) if i]

    if not ids:
        return 0

    response = _client().delete_by_query(
        index=QA_INDEX,
        body={"query": {"terms": {"qa_id": ids}}},
        refresh=True,
    )

    return response.get("deleted", 0)


def similar_for_admin(question, k=10, draft=None):
    """Benzerlik testi: esik UYGULANMADAN en yakinlar + esik bilgisi.

    QA modunda canli sohbet sorguyu soru + ARA CEVAP ile kurar;
    draft verilmezse yalnizca soruyla aranir (skorlar biraz farkli
    olabilir).
    """

    sonuclar = find_similar(
        question, k=k, min_similarity=-1.0, draft=draft
    )

    for sonuc in sonuclar:
        sonuc["passes"] = sonuc["similarity"] >= QA_MIN_SIMILARITY
        sonuc["answer"] = _clip(sonuc.get("answer"), 400)

    return {
        "threshold": QA_MIN_SIMILARITY,
        "max_examples": QA_MAX_EXAMPLES,
        "query_mode": QA_QUERY_MODE,
        "with_draft": bool((draft or "").strip()),
        "results": sonuclar,
    }


# ============================================================
# SON CEVAP PROMPT'U
# ============================================================
# Kaggle'daki T1 sunucusu MAX_INPUT_TOKENS=4000'den uzun istegi
# REDDEDIYOR. Bu istek context + ara cevap + ornekler tasidigi
# icin toplam karakter sinirlanir; butce en son context'ten kesilir
# (ara cevap zaten context'ten uretildi, olgulari tasiyor).

REFINE_MAX_PROMPT_CHARS = int(
    os.getenv("REFINE_MAX_PROMPT_CHARS", "10500")
)

REFINE_MAX_DRAFT_CHARS = int(
    os.getenv("REFINE_MAX_DRAFT_CHARS", "2200")
)

REFINE_MIN_CONTEXT_CHARS = int(
    os.getenv("REFINE_MIN_CONTEXT_CHARS", "2500")
)


# Makaledeki devam talimati (Ek K):
#   "Wait, let me check again. Here is a similar question and its
#    solution. Looking at this example: {e_t} Now coming back to the
#    original question, here are the key points I can take from
#    example question to solve the original question:"
# T1'de dusunme izi disaridan surdurulemedigi icin (Kaggle sunucusu
# add_generation_prompt=True sabit) ayni adimlar ACIK bir ciktiya
# cevrildi: once ANA NOKTALAR, sonra CEVAP. Kullaniciya yalnizca
# CEVAP kismi gider (parse_refined).

REFINE_TEMPLATE = """Soruya bir ara cevap yazdın. Bir daha kontrol et.
Aşağıda benzer bir soru ve çözüm yolu var; ona bak, sonra asıl soruya dön.

================ CONTEXT (TEK BİLGİ KAYNAĞI) ================

{context}

================ ASIL SORU ================

{query}

================ ARA CEVABIN ================

{draft}

================ BENZER SORU VE ÇÖZÜM YOLU ================

{examples}

================ GÖREV ================

Örnek YALNIZCA yöntem rehberidir: benzer bir sorunun hangi adımlarla
(ilgili hüküm → şartlar → uygulama → sonuç) çözüldüğünü gösterir.

Kurallar:
1. Olguları, sayıları, süreleri, madde numaralarını YALNIZCA CONTEXT'ten
   al. Örnekteki bilgileri bu soruya TAŞIMA.
2. Ara cevabında doğru olanı koru; örneğe bakınca atladığın bir adımı
   ya da yaptığın bir hatayı fark edersen ve CONTEXT destekliyorsa düzelt.
3. CONTEXT'te karşılığı olmayan hiçbir şeyi ekleme.
4. Örnek bu soruya uymuyorsa yok say ve ara cevabı yalnızca netleştir.

Çıktıyı TAM OLARAK şu biçimde yaz:

ANA NOKTALAR:
- (örnekten asıl soruya taşınabilecek yöntem adımları, 2-4 madde)

CEVAP:
(kullanıcıya verilecek son cevap; Türkçe, doğrudan; "örnekte",
"ara cevapta" gibi süreç ifadeleri kullanma)"""


# Makaledeki "sequential TTS" taban cizgisi: ayni ikinci tur, ORNEKSIZ
# ("Wait, let me think again"). bench_run --modes tts ile olculur.
RECHECK_TEMPLATE = """Soruya bir ara cevap yazdın. Bir daha kontrol et.

================ CONTEXT (TEK BİLGİ KAYNAĞI) ================

{context}

================ ASIL SORU ================

{query}

================ ARA CEVABIN ================

{draft}

================ GÖREV ================

Ara cevabını CONTEXT'e karşı adım adım yeniden kontrol et
(ilgili hüküm → şartlar → uygulama → sonuç).

Kurallar:
1. Olguları YALNIZCA CONTEXT'ten al; CONTEXT'te olmayan hiçbir şeyi ekleme.
2. Doğru olanı koru; atladığın bir adımı ya da hatayı düzelt.

Çıktıyı TAM OLARAK şu biçimde yaz:

ANA NOKTALAR:
- (kontrolde dikkat ettiğin 2-4 nokta)

CEVAP:
(kullanıcıya verilecek son cevap; Türkçe, doğrudan)"""


def format_examples(examples):
    """Ornekleri makaledeki [Example: q  Solution: a] bicimine
    cevirir; atiflar cikarilir (strip_citations)."""

    parts = []

    for index, example in enumerate(examples, start=1):
        parts.append(
            f"[ÖRNEK {index}]\n"
            f"Soru: {_clip(example['question'], QA_EXAMPLE_Q_CHARS)}\n"
            f"Çözüm yolu: "
            f"{_clip(strip_citations(example['answer']), QA_EXAMPLE_A_CHARS)}"
        )

    return "\n\n".join(parts)


def _butce(render, system_prompt, examples):
    """Context disindaki her sey yerlestikten sonra context'e kalan."""

    sabit = (
        len(render("", examples))
        + len(system_prompt or "")
        + len(" [...]")
    )

    return REFINE_MAX_PROMPT_CHARS - sabit


def _fit_prompt(render, context, system_prompt, examples):
    """Ornek sayisini, gerekirse azaltarak context'e yer acar;
    toplam REFINE_MAX_PROMPT_CHARS'i asmaz."""

    examples = list(examples)

    while True:

        butce = _butce(render, system_prompt, examples)

        if butce >= REFINE_MIN_CONTEXT_CHARS or len(examples) <= 1:
            break

        examples = examples[:-1]

    butce = max(REFINE_MIN_CONTEXT_CHARS, butce)

    return render(_clip(context, butce), examples), examples


def _refine_render(query, draft):

    def render(context_text, example_list):

        if not example_list:
            return RECHECK_TEMPLATE.format(
                context=context_text, query=query, draft=draft,
            )

        return REFINE_TEMPLATE.format(
            context=context_text,
            query=query,
            draft=draft,
            examples=format_examples(example_list),
        )

    return render


def _en_uzun(limit):
    """_clip(.., limit) sonrasi olabilecek en uzun metin (limit + " [...]")."""

    return _clip("x" * (limit + 1), limit)


def _en_kotu_ornekler(n):
    """Kirpma sinirindaki n ornek (butce hesabi icin)."""

    return [{
        "question": _en_uzun(QA_EXAMPLE_Q_CHARS),
        "answer": _en_uzun(QA_EXAMPLE_A_CHARS),
    }] * max(0, n)


def refine_context_budget(query, system_prompt=None, n_examples=None,
                          draft=None):
    """Ikinci tur isteginin (tts/rand/tr) context'e birakacagi karakter.

    En kotu durum: draft verilmezse REFINE_MAX_DRAFT_CHARS uzunlugunda,
    ornekler kirpma sinirinda. Olcumde (tools/bench_run.py) butun modlara
    AYNI context'i vermek icin kullanilir: eskiden tr ~4.600, tts ~7.100,
    st 9.000 karakter goruyordu ve "ornek mi yardim etti, daha kisa
    context mi zarar verdi" ayrilamiyordu.
    """

    n = QA_MAX_EXAMPLES if n_examples is None else n_examples

    taslak = (
        _clip(draft, REFINE_MAX_DRAFT_CHARS) if draft is not None
        else _en_uzun(REFINE_MAX_DRAFT_CHARS)
    )

    return max(
        REFINE_MIN_CONTEXT_CHARS,
        _butce(_refine_render(query, taslak), system_prompt,
               _en_kotu_ornekler(n)),
    )


def build_refine_messages(
    query,
    context,
    draft_answer,
    examples,
    system_prompt=None,
):
    """T1'e verilecek 'son cevap' mesajlarini kurar.

    examples bossa makaledeki TTS taban cizgisi (orneksiz yeniden
    kontrol) sablonu kullanilir.

    Toplam karakter REFINE_MAX_PROMPT_CHARS'i asmaz; butce once
    context'ten kesilir (en az REFINE_MIN_CONTEXT_CHARS kalir).

    Doner: (messages, kullanilan_ornekler)
    """

    examples = list(examples or [])[:QA_MAX_EXAMPLES]

    draft = _clip(draft_answer, REFINE_MAX_DRAFT_CHARS)

    render = _refine_render(query, draft)

    prompt, examples = _fit_prompt(render, context, system_prompt, examples)

    messages = []

    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})

    messages.append({"role": "user", "content": prompt})

    return messages, examples


_CEVAP_BASLIGI = re.compile(
    r"^\s*\**\s*CEVAP\s*\**\s*:\s*\**", re.IGNORECASE | re.MULTILINE
)
_NOKTALAR_BASLIGI = re.compile(
    r"^\s*\**\s*ANA NOKTALAR\s*\**\s*:", re.IGNORECASE | re.MULTILINE
)


def parse_refined(text):
    """"ANA NOKTALAR: ... CEVAP: ..." ciktisini ayirir.

    Doner: (cevap, ana_noktalar). Bicim tutmazsa metnin tamami cevap
    sayilir (ANA NOKTALAR blogu varsa ayiklanir).
    """

    text = (text or "").strip()

    eslesmeler = list(_CEVAP_BASLIGI.finditer(text))

    if eslesmeler:

        son = eslesmeler[-1]

        cevap = text[son.end():].strip()
        onceki = text[:son.start()]

        noktalar = _NOKTALAR_BASLIGI.sub("", onceki).strip()

        if cevap:
            return cevap, noktalar

    if _NOKTALAR_BASLIGI.search(text):
        # CEVAP basligi yok: ilk bos satirdan sonrasi cevap kabul
        parcalar = re.split(r"\n\s*\n", _NOKTALAR_BASLIGI.sub("", text), 1)
        if len(parcalar) == 2 and parcalar[1].strip():
            return parcalar[1].strip(), parcalar[0].strip()

    return text, ""


# Makaledeki "S-ICL" taban cizgisi: k ornek ILK istekte, tek tur.
SICL_BLOCK = """Aşağıda benzer soruların çözüm yolları var. Bunlar YALNIZCA
yöntem rehberidir; olguları yalnızca belgelerden al.

================ BENZER SORULAR VE ÇÖZÜM YOLLARI ================

{examples}

"""


def _sicl_render(query, user_prompt_fn):

    def render(context_text, example_list):
        blok = (
            SICL_BLOCK.format(examples=format_examples(example_list))
            if example_list else ""
        )
        return blok + user_prompt_fn(context_text, query)

    return render


def sicl_context_budget(query, system_prompt, user_prompt_fn, n_examples=3):
    """S-ICL isteginin context'e birakacagi karakter (en kotu durum)."""

    return max(
        REFINE_MIN_CONTEXT_CHARS,
        _butce(_sicl_render(query, user_prompt_fn), system_prompt,
               _en_kotu_ornekler(n_examples)),
    )


def build_sicl_messages(query, context, examples, system_prompt, user_prompt_fn):
    """Statik girdi-duzeyi ICL: ornekler ilk istege eklenir.

    user_prompt_fn(context, query) -> main.build_user_prompt.
    Doner: (messages, kullanilan_ornekler)
    """

    render = _sicl_render(query, user_prompt_fn)

    examples = list(examples or [])

    prompt, examples = _fit_prompt(render, context, system_prompt, examples)

    messages = []

    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})

    messages.append({"role": "user", "content": prompt})

    return messages, examples


# ============================================================
# TESHIS  (python -m app.qa_memory ["soru"])
# ============================================================

def refresh():
    """Yeni eklenenleri aninda aranabilir/sayilabilir yapar.

    OpenSearch varsayilan olarak ~1 sn sonra yeniliyor; toplu
    eklemeden hemen sonra stats() son kayitlari saymiyordu
    (24 eklendi, 22 goruldu).
    """

    try:
        _client().indices.refresh(index=QA_INDEX)
    except Exception as exc:  # noqa: BLE001
        logger.warning("[QA] refresh basarisiz: %r", exc)


def stats():
    """Hafizadaki kayit sayisi, kaynaga gore."""

    try:

        client = _client()

        if not client.indices.exists(index=QA_INDEX):
            return {"index_exists": False, "total": 0, "by_source": {}}

        response = client.search(
            index=QA_INDEX,
            body={
                "size": 0,
                "aggs": {
                    "kaynak": {"terms": {"field": "source"}},
                    "kullanim": {"sum": {"field": "use_count"}},
                    "kullanilan": {
                        "filter": {"range": {"use_count": {"gt": 0}}}
                    },
                    "bekleyen": {
                        "filter": {"term": {"status": STATUS_PENDING}}
                    },
                    "farkli_mod": {
                        "filter": {"bool": {"must_not": [
                            {"term": {"embed_mode": QA_QUERY_MODE}}
                        ]}}
                    },
                },
            },
        )

        aggs = response["aggregations"]

        by_source = {
            b["key"]: b["doc_count"]
            for b in aggs["kaynak"]["buckets"]
        }

        return {
            "index_exists": True,
            "total": sum(by_source.values()),
            "by_source": by_source,
            "total_uses": int((aggs.get("kullanim") or {}).get("value") or 0),
            "used_examples": (aggs.get("kullanilan") or {}).get("doc_count", 0),
            "pending": (aggs.get("bekleyen") or {}).get("doc_count", 0),
            # >0 ise: python -m app.qa_memory --reembed
            "stale_vectors": (aggs.get("farkli_mod") or {}).get("doc_count", 0),
            "query_mode": QA_QUERY_MODE,
            "max_steps": QA_MAX_STEPS,
            "auto_approve": QA_AUTO_APPROVE,
            "enabled": QA_ENABLED,
            "min_similarity": QA_MIN_SIMILARITY,
            "max_examples": QA_MAX_EXAMPLES,
            "auto_store": QA_AUTO_STORE,
            "store_min_confidence": QA_STORE_MIN_CONFIDENCE,
        }

    except Exception as exc:  # noqa: BLE001

        return {"error": repr(exc)[:200]}


def reembed_all(batch=200):
    """Tum orneklerin vektorunu QA_QUERY_MODE'a gore yeniden uretir.

    Mod degistiginde (q <-> qa) ya da embedding modeli
    degistiginde gerekir. Doner: guncellenen kayit sayisi.
    """

    client = _client()

    if not client.indices.exists(index=QA_INDEX):
        return 0

    ensure_index()

    toplam = 0
    sonraki = None

    while True:

        body = {
            "size": batch,
            "_source": ["qa_id", "question", "answer"],
            "query": {"match_all": {}},
            "sort": [{"qa_id": "asc"}],
        }

        if sonraki:
            body["search_after"] = sonraki

        hits = client.search(index=QA_INDEX, body=body)["hits"]["hits"]

        if not hits:
            break

        for hit in hits:

            src = hit["_source"]

            client.update(
                index=QA_INDEX,
                id=src["qa_id"],
                body={"doc": {
                    "embedding": _embed(
                        corpus_text(src.get("question"), src.get("answer"))
                    ).tolist(),
                    "embed_mode": QA_QUERY_MODE,
                }},
            )

            toplam += 1

        sonraki = hits[-1].get("sort") or [hits[-1]["_source"]["qa_id"]]

        if len(hits) < batch:
            break

    refresh()

    return toplam


if __name__ == "__main__":

    import json
    import sys

    if "--reembed" in sys.argv:
        print(f"Vektorler yeniden uretiliyor (mod: {QA_QUERY_MODE})...")
        print(f"Guncellenen: {reembed_all()}")
        sys.argv.remove("--reembed")

    print(json.dumps(stats(), ensure_ascii=False, indent=2))

    if len(sys.argv) > 1:

        soru = " ".join(sys.argv[1:])

        print(f"\nSorgu: {soru!r}  (esik {QA_MIN_SIMILARITY})\n")

        # Esigi yok sayarak en yakinlari goster; esigi ayarlamak icin
        for ornek in find_similar(soru, k=10, min_similarity=-1.0):
            isaret = "+" if ornek["similarity"] >= QA_MIN_SIMILARITY else " "
            print(f" {isaret} {ornek['similarity']:.3f}  "
                  f"[{ornek['source']}]  {ornek['question'][:90]}")
