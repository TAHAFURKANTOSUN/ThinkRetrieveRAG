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
QA_MIN_SIMILARITY = float(os.getenv("QA_MIN_SIMILARITY", "0.80"))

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
):
    """Hafizaya bir soru-cevap ekler (ya da ayni soruyu gunceller).

    Doner: (ok: bool, qa_id | hata)
    """

    question = (question or "").strip()
    answer = (answer or "").strip()

    if len(question) < 8 or len(answer) < 20:
        return False, "too_short"

    try:

        ensure_index()

        qa_id = qa_id_for(question)

        body = {
            "qa_id": qa_id,
            "question": question,
            "answer": answer,
            "source": source,
            "documents": [d for d in (documents or []) if d],
            "verdict": verdict,
            "confidence": confidence,
            "created_at": int(time.time()),
            "embedding": _embed(question).tolist(),
        }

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

def find_similar(question, k=None, min_similarity=None, exclude_ids=None):
    """Soruya benzer, esigi gecen ornekleri doner.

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

        vector = _embed(question).tolist()

        query = {"knn": {"embedding": {"vector": vector, "k": k * 3}}}

        if QA_EXCLUDE_SOURCES:
            query = {
                "bool": {
                    "must": [query],
                    "must_not": [
                        {"terms": {"source": QA_EXCLUDE_SOURCES}}
                    ],
                }
            }

        response = client.search(
            index=QA_INDEX,
            body={
                "size": k * 3,
                "_source": [
                    "qa_id", "question", "answer",
                    "source", "documents",
                ],
                "query": query,
            },
        )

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


REFINE_TEMPLATE = """Bir soruya ilk taslak cevabını yazdın. Şimdi aynı türden
soruların daha önce nasıl cevaplandığını gösteren örneklere bakarak
cevabını gözden geçir ve son hâlini yaz.

================ CONTEXT (TEK BİLGİ KAYNAĞI) ================

{context}

================ SORU ================

{query}

================ İLK TASLAĞIN ================

{draft}

================ BENZER SORU-CEVAP ÖRNEKLERİ ================

{examples}

================ GÖREV ================

Örnekler YALNIZCA yöntem ve biçim rehberidir:
- benzer sorularda hangi noktalara değinildiğini,
- cevabın nasıl yapılandırıldığını,
- madde/sayfa/belge atfının nasıl yapıldığını gösterir.

Kurallar:
1. Olguları, sayıları, süreleri, madde numaralarını YALNIZCA
   CONTEXT'ten al. Örneklerdeki bilgileri bu soruya TAŞIMA;
   örnekler başka belgelerden ya da başka durumlardan olabilir.
2. Taslakta doğru olan bilgileri koru; örneklere bakarak eksik
   kalan bir yönü fark edersen ve CONTEXT'te karşılığı varsa ekle.
3. CONTEXT'te karşılığı olmayan hiçbir şeyi ekleme.
4. Örnekler bu soruya uymuyorsa onları yok say ve taslağı
   yalnızca netleştir.
5. Türkçe, doğrudan ve açık yaz. Sadece son cevabı ver; "örneklere
   göre", "taslakta" gibi süreç açıklamaları yazma."""


def format_examples(examples):

    parts = []

    for index, example in enumerate(examples, start=1):
        parts.append(
            f"[ÖRNEK {index}]\n"
            f"Soru: {_clip(example['question'], QA_EXAMPLE_Q_CHARS)}\n"
            f"Cevap: {_clip(example['answer'], QA_EXAMPLE_A_CHARS)}"
        )

    return "\n\n".join(parts)


def build_refine_messages(
    query,
    context,
    draft_answer,
    examples,
    system_prompt=None,
):
    """T1'e verilecek 'son cevap' mesajlarini kurar.

    Toplam karakter REFINE_MAX_PROMPT_CHARS'i asmaz; butce once
    context'ten kesilir (en az REFINE_MIN_CONTEXT_CHARS kalir).
    """

    examples = list(examples)[:QA_MAX_EXAMPLES]

    draft = _clip(draft_answer, REFINE_MAX_DRAFT_CHARS)

    def render(context_text, example_list):
        return REFINE_TEMPLATE.format(
            context=context_text,
            query=query,
            draft=draft,
            examples=format_examples(example_list),
        )

    # Once ornek sayisini, gerekirse azaltarak context'e yer ac
    while True:

        sabit = (
            len(render("", examples))
            + len(system_prompt or "")
            + len(" [...]")
        )

        butce = REFINE_MAX_PROMPT_CHARS - sabit

        if butce >= REFINE_MIN_CONTEXT_CHARS or len(examples) <= 1:
            break

        examples = examples[:-1]

    butce = max(REFINE_MIN_CONTEXT_CHARS, butce)

    prompt = render(_clip(context, butce), examples)

    messages = []

    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})

    messages.append({"role": "user", "content": prompt})

    return messages, examples


# ============================================================
# TESHIS  (python -m app.qa_memory ["soru"])
# ============================================================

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
                "aggs": {"kaynak": {"terms": {"field": "source"}}},
            },
        )

        by_source = {
            b["key"]: b["doc_count"]
            for b in response["aggregations"]["kaynak"]["buckets"]
        }

        return {
            "index_exists": True,
            "total": sum(by_source.values()),
            "by_source": by_source,
            "enabled": QA_ENABLED,
            "min_similarity": QA_MIN_SIMILARITY,
        }

    except Exception as exc:  # noqa: BLE001

        return {"error": repr(exc)[:200]}


if __name__ == "__main__":

    import json
    import sys

    print(json.dumps(stats(), ensure_ascii=False, indent=2))

    if len(sys.argv) > 1:

        soru = " ".join(sys.argv[1:])

        print(f"\nSorgu: {soru!r}  (esik {QA_MIN_SIMILARITY})\n")

        # Esigi yok sayarak en yakinlari goster; esigi ayarlamak icin
        for ornek in find_similar(soru, k=10, min_similarity=-1.0):
            isaret = "+" if ornek["similarity"] >= QA_MIN_SIMILARITY else " "
            print(f" {isaret} {ornek['similarity']:.3f}  "
                  f"[{ornek['source']}]  {ornek['question'][:90]}")
