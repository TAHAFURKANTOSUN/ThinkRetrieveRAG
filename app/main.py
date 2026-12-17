import json
import logging
import os
import shutil

from pydantic import BaseModel, Field

from pathlib import Path

from fastapi import (
    FastAPI,
    UploadFile,
    File,
    HTTPException
)

from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles

from dotenv import load_dotenv


# ============================================================
# ONEMLI: load_dotenv() app.* importlarindan ONCE calismali.
# app.reranker_client ve app.create_index modul seviyesinde
# environment okuyor.
# ============================================================

load_dotenv()


from app.retrieval import retrieve

# Streaming client. Eski app.t1_client stream/thinking alanlarini
# hic gondermiyordu ve max_tokens'i 1024'e sabitliyordu.
from app.t1_client_streaming import (
    chat_with_t1,
    stream_chat_with_t1,
    clean_response,
    T1Error,
)

from app.documents.service import (
    DocumentService,
    DuplicateDocumentError,
)

from app.opensearch.documents import (
    get_documents,
    delete_document
)

# GLM dogrulama katmani. Bu importlar RAG'i etkilemez;
# GLM yapilandirilmamissa modul yuklenir ama pasif kalir.
from app import verifier
from app import glm_client

# Soru-cevap hafizasi: ara cevap -> benzer ornekler -> son cevap.
# Hafiza yoksa / bossa / kapaliysa akis eski tek turlu hale doner.
from app import qa_memory


# ============================================================
# LOGGING
# ============================================================

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(message)s",
)

logger = logging.getLogger("rag.pipeline")


# Verification detaylarini response'a koy
DEBUG_RAG = os.getenv(
    "DEBUG_RAG",
    "false"
).lower() in ("1", "true", "yes")


app = FastAPI(
    title="RAG Document API",
    version="1.1.0"
)


# ============================================================
# CORS
# ============================================================
# frontend/ ayri bir portta servis ediliyorsa .env icine
# CORS_ORIGINS=http://localhost:5500,http://127.0.0.1:5500
# yaz. Bos birakirsan sadece asagidaki static mount calisir.

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "").split(",")
    if origin.strip()
]


if CORS_ORIGINS:

    app.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


# ============================================================
# STATIK DOSYA ONBELLEGI
# ============================================================
# Tarayici app.js / style.css'in eski kopyasini tutunca
# HTML yenilense bile sohbet dinleyicileri yuklenmiyor ve
# "buton calismiyor" gibi gorunuyor. Gelistirme sirasinda
# statik dosyalari hic cache'leme.

@app.middleware("http")
async def no_store_for_assets(request, call_next):

    response = await call_next(request)

    path = request.url.path

    if path == "/" or path.endswith((".html", ".js", ".css")):

        response.headers["Cache-Control"] = (
            "no-store, no-cache, must-revalidate"
        )

        response.headers["Pragma"] = "no-cache"

    return response


UPLOAD_DIR = Path(
    os.getenv(
        "UPLOAD_DIR",
        "uploads"
    )
)


UPLOAD_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# Tek dosya ust siniri. Eskiden shutil.copyfileobj disk dolana
# kadar yaziyordu.
MAX_UPLOAD_BYTES = int(
    float(os.getenv("MAX_UPLOAD_MB", "50")) * 1024 * 1024
)


# ============================================================
# SERVICE
# ============================================================

document_service = (
    DocumentService()
)


# ============================================================
# HEALTH
# ============================================================

@app.get("/health")
def health():

    return {
        "status": "ok",
        "verifier": (
            "on"
            if (verifier.VERIFIER_ENABLED and glm_client.is_enabled())
            else "off"
        ),
    }


@app.get("/api/v1/verifier/health")
def verifier_health(probe: bool = False):
    """GLM katmaninin durumu.

    probe=true verilirse GLM'e gercek bir istek atar.
    API key hicbir zaman donmez.
    """

    if probe:
        return glm_client.health() | {
            "verifier_enabled": verifier.VERIFIER_ENABLED,
            "max_revisions": verifier.MAX_REVISIONS,
        }

    return verifier.status()

class ChatRequest(BaseModel):

    message: str = Field(max_length=4000)

    # Sinirsizdi; top_k=10000 reranker'a ve parent sorgusuna
    # oldugu gibi gidiyordu.
    top_k: int = Field(default=5, ge=1, le=20)

class ChatResponse(BaseModel):

    answer: str

    sources: list

    # GLM dogrulama katmani. Kapaliyken None kalir,
    # yani mevcut istemciler etkilenmez.
    verification: dict | None = None

    # Soru-cevap hafizasi: kullanilan benzer ornekler ve ara
    # cevabin gozden gecirilip gecirilmedigi. Hafiza kapaliyken None.
    qa: dict | None = None


class QAExampleRequest(BaseModel):

    question: str = Field(min_length=8, max_length=2000)

    answer: str = Field(min_length=20, max_length=8000)


class QADeleteRequest(BaseModel):

    ids: list[str] = Field(min_length=1, max_length=500)

# ============================================================
# CONTEXT LIMITLERI
# ============================================================
# Kaggle'daki prefill logits tensoru context uzunluguyla
# dogru orantili buyuyor (uzunluk x vocab x 2 byte) ve
# 2x T4'te OOM'un bir numarali sebebi bu.
#
#   aware.py PARENT_MAX_CHARS = 3500
#   top_k = 5  ->  ~17.500 karakter  ->  ~6.000 token
#   6.000 x 128.256 x 2 byte = ~1.5 GiB sadece logits icin
#
# Token basina ~2.9 karakter (Turkce) varsayimiyla
# 9.000 karakter ~ 3.100 token; sistem promptu ve soru ile
# birlikte Kaggle tarafindaki 4.000 token limitinin altinda.

MAX_PARENTS = int(
    os.getenv("MAX_PARENTS", "4")
)

MAX_CONTEXT_CHARS = int(
    os.getenv("MAX_CONTEXT_CHARS", "9000")
)


def select_context_parents(parents):
    """build_context()'in GERCEKTEN kullanacagi parent'lari doner.

    MAX_PARENTS kesmesi ve MAX_CONTEXT_CHARS butcesi burada
    uygulaniyor; build_context() sadece bicimlendirme yapiyor.

    NEDEN AYRI FONKSIYON (C3):
    Benchmark'taki "parent_hit" metrigi retrieve()'in donduru
    TAM listeye bakiyordu. Ama top_k=5 iken MAX_PARENTS=4 oldugu
    icin 5. parent hicbir zaman context'e girmiyor; ayrica
    karakter butcesi 3-4. parent'i da kesebiliyor. Yani metrik
    BENCHMARK.md'de yazani ("parent'i context'e girdi mi")
    olcmuyordu.

    Ayni kesme mantigini iki yerde tutmamak icin tek kaynak
    burasi; bench_run.py da bunu cagiriyor.

    Doner: [(parent, context'e giren metin), ...]
    """

    secilen = []

    used_chars = 0

    # parents zaten rerank sirasinda; bastan kesince
    # en alakali olanlar kaliyor
    parents = parents[:MAX_PARENTS]

    for index, parent in enumerate(
        parents,
        start=1
    ):

        text = parent.get("text", "") or ""

        # Karakter butcesi dolduysa dur
        kalan = MAX_CONTEXT_CHARS - used_chars

        if kalan <= 200:
            # Fonksiyon istek basina 2-3 kez cagriliyor; print
            # ayni satiri tekrar tekrar basiyordu.
            logger.debug(
                "Context limiti doldu, %s parent atlandi.",
                len(parents) - index + 1,
            )
            break

        if len(text) > kalan:

            kirpik = text[:kalan]

            # Kelime sinirindan kes. AMA: kesme noktasi yakininda
            # bosluk yoksa rsplit metni neredeyse sifira indirir
            # (uzun tablo/numara dizileri, bosluksuz OCR ciktilari).
            # Bu durumda sert kesme daha az bilgi kaybettirir.
            sinirdan = kirpik.rsplit(" ", 1)[0]

            if len(sinirdan) >= 0.8 * len(kirpik):
                kirpik = sinirdan

            text = kirpik + " [...]"

        used_chars += len(text)

        secilen.append((parent, text))

    return secilen


def context_parent_ids(parents):
    """select_context_parents()'in secikleri chunk_id listesi."""

    return [
        parent.get("chunk_id")
        for parent, _ in select_context_parents(parents)
        if parent.get("chunk_id")
    ]


def judge_sources(sources, parents):
    """Verifier'a verilecek kaynaklar: SADECE context'e girenler.

    build_sources() retrieve'in dondurdugu TUM child'lari
    listeliyor; ama context'e en fazla MAX_PARENTS parent ve
    MAX_CONTEXT_CHARS butcesi giriyor. Judge'a context'te hic
    gormedigi kaynaklar listelenince haksiz unsupported_claims /
    NEED_REVISION / FAIL uretebiliyordu. Arayuze giden liste
    degismiyor; bu filtre sadece dogrulama icin.
    """

    gecerli = set(context_parent_ids(parents))

    return [
        source for source in sources
        if source.get("parent_id") in gecerli
    ]


def build_context(parents):

    context_parts = []

    for index, (parent, text) in enumerate(
        select_context_parents(parents),
        start=1
    ):

        document_name = parent.get(
            "document_name",
            "Bilinmeyen belge"
        )

        page = parent.get(
            "page",
            "-"
        )

        section = parent.get(
            "section",
            "-"
        )

        context_parts.append(

            f"""
[KAYNAK {index}]

Belge: {document_name}
Sayfa: {page}
Bölüm: {section}

İçerik:
{text}
""".strip()

        )


    return "\n\n".join(
        context_parts
    )

SYSTEM_PROMPT = """
Sen Türkçe çalışan bir kurumsal RAG chatbotusun.

Kullanıcı sorularını yalnızca sana verilen
belge bağlamına dayanarak cevapla.

Kurallar:

1. Context dışındaki bilgileri kullanma.
2. Bilgi uydurma.
3. Context soruyu cevaplamaya yeterli değilse
   bunu açıkça belirt.
4. Türkçe cevap ver.
5. Gereksiz tekrar yapma.
6. Cevabı anlaşılır ve doğrudan ver.
7. Kaynaklarda bulunan sayfa ve belge bilgilerini
   gerektiğinde belirt.
"""


NO_CONTEXT_ANSWER = (
    "Yüklenen belgelerde bu soruyu cevaplayacak "
    "yeterli bilgi bulunamadı."
)


def build_user_prompt(context, query):

    return f"""
Aşağıdaki belgelerden elde edilen context'i kullanarak
kullanıcının sorusunu cevapla.

================ CONTEXT ================

{context}

================ QUESTION ================

{query}

==========================================

Cevabını Türkçe ver.
"""


def build_sources(children):

    sources = []

    for child in children:

        source = child["_source"]

        sources.append({

            "document":
                source.get("document_name"),

            "page":
                source.get("page"),

            "section":
                source.get("section"),

            "chunk_id":
                source.get("chunk_id"),

            "parent_id":
                source.get("parent_id"),

            "score":
                child.get("_score"),

            "rerank_score":
                child.get("_rerank_score"),

            "preview":
                (source.get("text") or "")[:300],

        })

    return sources


def prepare_query(message, top_k):
    """Retrieval + prompt hazirligi.

    /api/v1/chat ve /api/v1/chat/stream ayni yolu kullansin diye
    ortak fonksiyona alindi.

    Doner: (messages, sources, parents, context)
    parents bossa messages None olur.

    context, GLM verifier'a da verilecegi icin geri donduruluyor.
    """

    retrieval = retrieve(
        query=message,
        top_k=top_k
    )

    children = retrieval["children"]
    parents = retrieval["parents"]

    logger.info("[RETRIEVAL] candidates=%s", len(children))
    logger.info("[RERANK] selected=%s parents=%s",
                len(children), len(parents))

    sources = build_sources(children)

    if not parents:
        return None, sources, parents, ""

    context = build_context(parents)

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_user_prompt(context, message)},
    ]

    return messages, sources, parents, context


def clean_message(message):

    query = (message or "").strip()

    if not query:
        raise HTTPException(
            status_code=400,
            detail="The message cannot be empty."
        )

    return query


# ============================================================
# GLM DOGRULAMA ORKESTRASYONU
# ============================================================
# Pipeline:
#     T1 draft -> GLM judge -> (NEED_REVISION) -> T1 revision
#                           -> GLM final verification
#
# Option B: duzeltmeyi GLM degil T1 yapiyor. GLM sadece
# feedback veriyor. Revizyon sayisi MAX_REVISIONS ile sinirli
# (varsayilan 1), sonsuz dongu olusmaz.


def public_verification(verification):
    """Response'a konacak verification gorunumu.

    DEBUG_RAG=false -> sadece ozet
    DEBUG_RAG=true  -> tum alanlar
    """

    if not verification:
        return None

    if verification.get("verifier_status") != "ok":

        # Neyin ters gittigi arayuzde de gorunsun; aksi halde
        # "yanit vermedi" disinda hicbir ipucu kalmiyor.
        out = {
            "verifier_status": verification.get("verifier_status")
        }

        if DEBUG_RAG and verification.get("error"):
            out["error"] = verification["error"]

        return out

    if DEBUG_RAG:
        return verification

    return {
        "verdict": verification.get("verdict"),
        "grounded": verification.get("grounded"),
        "confidence": verification.get("confidence"),
        # Arayuz "Duzeltildi" rozetini revizyonun sonucuna gore
        # secebilsin diye; eskiden bu bilgi sadece DEBUG_RAG ile
        # cikiyordu.
        "revised": bool(verification.get("revised")),
        "previous_verdict": verification.get("previous_verdict"),
        # Revizyon istendi ama T1 uretemedi (ornegin context
        # siniri). Eskiden sadece loga yaziliyordu; kullanici
        # NEED_REVISION rozetli ama DUZELTILMEMIS cevabi goruyordu.
        "revision_failed": bool(verification.get("revision_error")),
    }


def verify_and_finalize(
    query,
    context,
    sources,
    draft_answer,
    revise=True,
):
    """Taslagi dogrular, gerekiyorsa bir kez revize ettirir.

    Doner: (final_answer, verification, revision_count)

    GLM ulasilamazsa T1 cevabi oldugu gibi doner - RAG cokmez.
    """

    verification = verifier.verify_answer(
        query, context, draft_answer, sources
    )

    action = verifier.decide(verification)

    # --------------------------------------------------------
    # PASS ya da GLM yok
    # --------------------------------------------------------

    if action == "accept":
        return draft_answer, verification, 0

    # --------------------------------------------------------
    # FAIL -> belge yetersizligi
    # --------------------------------------------------------

    if action == "insufficient":

        logger.info("[GLM] verdict=FAIL -> belge yetersizligi mesaji")

        return (
            verifier.insufficient_answer(verification),
            verification,
            0,
        )

    # --------------------------------------------------------
    # NEED_REVISION
    # --------------------------------------------------------

    if not revise or verifier.MAX_REVISIONS < 1:
        return draft_answer, verification, 0

    logger.info("[GLM] revision requested")

    try:

        revision = chat_with_t1(
            messages=verifier.build_revision_messages(
                query,
                context,
                draft_answer,
                verification,
                system_prompt=SYSTEM_PROMPT,
            ),
            temperature=0.1,
        )

        revised_answer = (revision.get("content") or "").strip()

    except T1Error as exc:

        logger.error("[T1] revision basarisiz: %s", exc)

        # Revizyon alinamadi; elimizdeki taslakla devam
        verification["revision_error"] = str(exc)

        return draft_answer, verification, 0

    if not revised_answer:

        logger.error("[T1] revision bos dondu")

        verification["revision_error"] = "empty_revision"

        return draft_answer, verification, 0

    logger.info("[T1] revision generated")

    # --------------------------------------------------------
    # Revizyonu tekrar dogrula (revise=False -> tek tur)
    # --------------------------------------------------------

    final_verification = verifier.verify_answer(
        query, context, revised_answer, sources
    )

    final_action = verifier.decide(final_verification)

    logger.info(
        "[GLM] final verification=%s",
        final_verification.get("verdict")
        or final_verification.get("verifier_status"),
    )

    final_verification["revised"] = True

    final_verification["previous_verdict"] = (
        verification.get("verdict")
    )

    if DEBUG_RAG:
        final_verification["draft_answer"] = draft_answer

    if final_action == "insufficient":

        return (
            verifier.insufficient_answer(final_verification),
            final_verification,
            1,
        )

    # Revizyon hala sorunlu olsa bile bir tur daha yapmiyoruz
    return revised_answer, final_verification, 1


# ============================================================
# ARA CEVAP -> BENZER ORNEKLER -> SON CEVAP
# ============================================================
# Akis:
#     T1 ara cevap (kullaniciya akar)
#       -> QA hafizasinda benzer sorular (QA_MIN_SIMILARITY)
#       -> esigi gecen ornek varsa T1 son cevap (ikinci tur)
#          yoksa ara cevap = son cevap (ek gecikme yok)
#       -> GLM dogrulama (son cevap uzerinde)
#       -> PASS + yeterli guven -> hafizaya eklenir
#
# Ornekler YONTEM/BICIM rehberi; olgular yalnizca CONTEXT'ten.


def find_examples(query, draft=None, exclude_ids=None):
    """Benzer ornekleri doner; hata/kapali -> [].

    QA modunda sorgu = soru + ara cevap (makale Eq. 5).
    """

    examples = qa_memory.find_similar(
        query, draft=draft, exclude_ids=exclude_ids
    )

    logger.info(
        "[QA] benzer ornek=%s%s",
        len(examples),
        (
            " en_yakin=%.3f" % examples[0]["similarity"]
            if examples else ""
        ),
    )

    return examples


def refine_step(query, context, current_answer, examples):
    """Tek bir "ornege bak -> tekrar kontrol et" adimi.

    examples bos ise makaledeki TTS (orneksiz yeniden kontrol).
    Doner: (yeni_cevap | None, kullanilan_ornekler, hata | None,
            ana_noktalar)
    """

    messages, used = qa_memory.build_refine_messages(
        query,
        context,
        current_answer,
        examples,
        system_prompt=SYSTEM_PROMPT,
    )

    try:

        result = chat_with_t1(messages=messages, temperature=0.2)

        raw = (result.get("content") or "").strip()

    except T1Error as exc:

        logger.error("[QA] son cevap uretilemedi: %s", exc)

        return None, used, str(exc)[:200], ""

    cevap, noktalar = qa_memory.parse_refined(raw)

    if not cevap:
        return None, used, "empty", ""

    return cevap, used, None, noktalar


def thinkretrieve(query, context, draft_answer):
    """Ara cevap -> benzer ornek -> son cevap dongusu (generator).

    Makaledeki gibi her adimda: guncel cevap (ara cevap) ile arama,
    daha once verilmis ornekler dislanir, en fazla QA_MAX_STEPS adim.
    Esigi gecen ornek yoksa dongu biter (ek gecikme yok).

    Uretilen olaylar:
        ("examples", adim, ornekler)
        ("answer",   adim, cevap)
        ("error",    adim, mesaj)
        ("done",     bilgi, son_cevap)   # her zaman son olay
    """

    info = {"refined": False, "examples": [], "steps": 0}

    current = draft_answer
    kullanilan = []

    if not (draft_answer or "").strip():
        yield ("done", info, current)
        return

    for adim in range(1, qa_memory.QA_MAX_STEPS + 1):

        examples = find_examples(query, current, exclude_ids=kullanilan)

        if not examples:
            break

        yield ("examples", adim, examples[:qa_memory.QA_MAX_EXAMPLES])

        yeni, used, hata, noktalar = refine_step(
            query, context, current, examples
        )

        if hata:
            info["refine_error"] = hata
            yield ("error", adim, hata)
            break

        ids = [e.get("qa_id") for e in used if e.get("qa_id")]

        kullanilan.extend(ids)

        # Admin paneli: hangi ornekler gercekten ise yariyor
        qa_memory.record_usage(ids)

        info["refined"] = True
        info["steps"] = adim
        info["examples"].extend(qa_memory.public_examples(used))

        if DEBUG_RAG:
            info.setdefault("key_points", []).append(noktalar)

        logger.info("[QA] adim %s: %s ornekle son cevap", adim, len(used))

        current = yeni

        yield ("answer", adim, current)

    if DEBUG_RAG and info["refined"]:
        info["draft_answer"] = draft_answer

    yield ("done", info, current)


def refine_answer(query, context, draft_answer, examples=None):
    """Blocking kullanim: dongunun son cevabi. (examples artik
    kullanilmiyor; her adim kendi aramasini yapar.)

    Doner: (son_cevap, bilgi)
    """

    answer, info = draft_answer, {"refined": False, "examples": []}

    for olay in thinkretrieve(query, context, draft_answer):
        if olay[0] == "done":
            info, answer = olay[1], olay[2]

    return answer, info


def remember_answer(query, answer, verification, sources):
    """PASS alan cevabi hafizaya ekler. Doner: eklendi mi."""

    if not qa_memory.should_store(answer, verification):
        return False

    documents = sorted({
        s.get("document") for s in sources or [] if s.get("document")
    })

    ok, detail = qa_memory.add_example(
        query,
        answer,
        source=qa_memory.SOURCE_VERIFIED,
        documents=documents,
        verdict=verification.get("verdict"),
        confidence=verification.get("confidence"),
        # Elle duzeltilmis / onayli ornegin uzerine yazma
        preserve_existing=True,
    )

    if ok:
        logger.info("[QA] cevap hafizaya eklendi (%s)", detail)

    return ok


def public_qa(info, stored=False):

    if not qa_memory.QA_ENABLED:
        return None

    out = {
        "steps": info.get("steps", 0),
        "refined": bool(info.get("refined")),
        "examples": info.get("examples") or [],
        "stored": bool(stored),
        # Otomatik eklenenler admin onayina kadar kullanilmaz
        "stored_pending": bool(stored) and not qa_memory.QA_AUTO_APPROVE,
    }

    if info.get("refine_error"):
        out["refine_failed"] = True

    if DEBUG_RAG and info.get("draft_answer"):
        out["draft_answer"] = info["draft_answer"]

    return out


# ============================================================
# CHAT (blocking)
# ============================================================

@app.post(
    "/api/v1/chat",
    response_model=ChatResponse
)
def chat(
    request: ChatRequest
):

    query = clean_message(request.message)

    messages, sources, parents, context = prepare_query(
        query,
        request.top_k
    )

    if messages is None:

        return ChatResponse(
            answer=NO_CONTEXT_ANSWER,
            sources=[]
        )

    # max_tokens verilmiyor -> .env icindeki T1_MAX_TOKENS gecerli
    try:

        t1_result = chat_with_t1(
            messages=messages,
            temperature=0.2,
        )

    except T1Error as exc:

        raise HTTPException(
            status_code=502,
            detail=str(exc)
        )

    logger.info("[T1] draft generated")

    draft_answer = t1_result["content"]

    # --------------------------------------------------------
    # Benzer orneklerle son cevap (yoksa ara cevap aynen kalir)
    # --------------------------------------------------------

    answer, qa_info = refine_answer(query, context, draft_answer)

    # --------------------------------------------------------
    # GLM dogrulama katmani
    # --------------------------------------------------------

    dogrulama_kaynaklari = judge_sources(sources, parents)

    final_answer, verification, revisions = verify_and_finalize(
        query,
        context,
        dogrulama_kaynaklari,
        answer,
    )

    stored = remember_answer(
        query, final_answer, verification, dogrulama_kaynaklari
    )

    return ChatResponse(
        answer=final_answer,
        sources=sources,
        verification=public_verification(verification),
        qa=public_qa(qa_info, stored),
    )


# ============================================================
# CHAT (streaming / SSE)
# ============================================================
# Arayuzun cevabi token token gostermesi icin.
# Olay tipleri:
#   {"type":"status",  "message": "..."}
#   {"type":"sources", "sources": [...]}
#   {"type":"delta",   "content": "..."}
#   {"type":"done",    "meta": {...}}
#   {"type":"error",   "message": "..."}
# ve son satir: data: [DONE]

def _sse(payload):
    return "data: " + json.dumps(payload, ensure_ascii=False) + "\n\n"


def chat_event_stream(query, top_k):

    try:

        yield _sse({
            "type": "status",
            "message": "Searching documents..."
        })

        messages, sources, parents, context = prepare_query(query, top_k)

        yield _sse({
            "type": "sources",
            "sources": sources
        })

        if messages is None:

            yield _sse({
                "type": "delta",
                "content": NO_CONTEXT_ANSWER
            })

            yield _sse({
                "type": "done",
                "meta": {"no_context": True}
            })

            yield "data: [DONE]\n\n"
            return

        yield _sse({
            "type": "status",
            "message": f"Sections found: {len(parents)}. Writing an answer..."
        })

        buffer = []

        for kind, payload in stream_chat_with_t1(
            messages=messages,
            temperature=0.2,
        ):

            if kind == "delta":

                buffer.append(payload)

                yield _sse({
                    "type": "delta",
                    "content": payload
                })

            elif kind == "done":

                # <think> bloklari akis sirasinda ayiklanamiyor;
                # sonunda temiz metni gonderip arayuzun kendini
                # duzeltmesini sagliyoruz.
                raw = "".join(buffer)
                cleaned = clean_response(raw)

                meta = dict(payload)

                if cleaned != raw:
                    meta["cleaned_answer"] = cleaned

                yield _sse({
                    "type": "done",
                    "meta": meta
                })

        logger.info("[T1] draft generated")

        # ----------------------------------------------------
        # GLM dogrulama - taslak akisi bittikten SONRA
        # ----------------------------------------------------

        draft_answer = clean_response("".join(buffer))

        # ----------------------------------------------------
        # Ara cevap -> benzer ornekler -> son cevap
        # ----------------------------------------------------
        # Ara cevap ekranda kalir; esigi gecen ornek varsa T1
        # ikinci turu yazar ve "replace" olayi ile yerine gecer.

        answer = draft_answer
        qa_info = {"refined": False, "examples": []}

        for olay in thinkretrieve(query, context, draft_answer):

            tur = olay[0]

            if tur == "examples":

                _, adim, ornekler = olay

                yield _sse({
                    "type": "examples",
                    "step": adim,
                    "examples": qa_memory.public_examples(ornekler),
                })

                yield _sse({
                    "type": "status",
                    "message": (
                        "Refining the draft answer using "
                        f"{len(ornekler)} similar example(s)"
                        + (f" (step {adim})..." if adim > 1 else "...")
                    ),
                })

            elif tur == "answer":

                _, adim, yeni = olay

                if yeni.strip() != answer.strip():

                    yield _sse({
                        "type": "replace",
                        "content": yeni,
                        "reason": "refine",
                        "step": adim,
                    })

                answer = yeni

            elif tur == "error":

                yield _sse({
                    "type": "status",
                    "message": (
                        "Example-based refinement failed. "
                        "Using the last available answer."
                    ),
                })

            elif tur == "done":

                qa_info, answer = olay[1], olay[2]

        stored = False

        if verifier.VERIFIER_ENABLED and glm_client.is_enabled():

            yield _sse({
                "type": "status",
                "message": "Verifying the answer against the sources..."
            })

            dogrulama_kaynaklari = judge_sources(sources, parents)

            final_answer, verification, revisions = verify_and_finalize(
                query,
                context,
                dogrulama_kaynaklari,
                answer,
            )

            yield _sse({
                "type": "verification",
                "verification": public_verification(verification),
            })

            stored = remember_answer(
                query, final_answer, verification, dogrulama_kaynaklari
            )

            # Cevap degistiyse arayuzdeki metni degistir
            # (karsilastirma EKRANDAKI metinle: ara ya da son cevap)
            if final_answer.strip() != answer.strip():

                yield _sse({
                    "type": "replace",
                    "content": final_answer,
                    "reason": (
                        "revision"
                        if revisions
                        else "insufficient_context"
                    ),
                })

        qa_public = public_qa(qa_info, stored)

        if qa_public:
            yield _sse({"type": "qa", "qa": qa_public})

        yield "data: [DONE]\n\n"

    except T1Error as exc:

        yield _sse({"type": "error", "message": str(exc)})
        yield "data: [DONE]\n\n"

    except Exception as exc:  # noqa: BLE001

        print("Chat stream error:", repr(exc))

        yield _sse({
            "type": "error",
            "message": f"Unexpected error: {exc!r}"
        })

        yield "data: [DONE]\n\n"


@app.post("/api/v1/chat/stream")
def chat_stream(
    request: ChatRequest
):

    query = clean_message(request.message)

    return StreamingResponse(

        chat_event_stream(query, request.top_k),

        media_type="text/event-stream",

        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ============================================================
# UPLOAD
# ============================================================

@app.post(
    "/api/v1/documents/upload"
)
def upload_document(
    file: UploadFile = File(...)
):
    # ONEMLI: 'async def' DEGIL.
    # process_document() senkron ve GPU'da embedding uretiyor.
    # async def icinde cagrilirsa event loop blokleniyor ve
    # yukleme suresince /health dahil tum endpoint'ler donuyor.
    # Senkron 'def' -> FastAPI otomatik threadpool'a atiyor.

    if not file.filename:

        raise HTTPException(
            status_code=400,
            detail="Filename is required."
        )


    extension = (
        Path(
            file.filename
        ).suffix.lower()
    )


    allowed = {
        ".pdf",
        ".docx",
        ".txt",
        ".md"
    }


    if extension not in allowed:

        raise HTTPException(

            status_code=400,

            detail=(
                "Unsupported file format. "
                "Use PDF, DOCX, TXT, or MD."
            )
        )


    # ========================================================
    # AYNI BELGE ZATEN VAR MI
    # ========================================================
    # Her yukleme yeni document_id uretiyor; ayni PDF iki kez
    # yuklenince retrieval ayni metnin iki kopyasini donduruyor
    # ve MAX_PARENTS butcesini bosa harciyordu.

    try:
        existing = [
            d for d in get_documents()
            if d.get("name") == file.filename
        ]
    except Exception as e:  # noqa: BLE001
        print("Duplicate check error:", repr(e))
        existing = []

    if existing:

        raise HTTPException(
            status_code=409,
            detail=(
                f"'{file.filename}' is already uploaded. To upload it again, "
                "delete it from the Documents page first."
            )
        )


    # ========================================================
    # SAVE FILE
    # ========================================================

    temp_name = (
        f"upload_{os.urandom(8).hex()}"
        f"{extension}"
    )


    file_path = (
        UPLOAD_DIR /
        temp_name
    )


    try:

        file_size = 0

        with open(
            file_path,
            "wb"
        ) as buffer:

            # Parca parca kopyala; sinir asilinca dur.
            # shutil.copyfileobj sinir bilmiyor.
            while True:

                chunk = file.file.read(1024 * 1024)

                if not chunk:
                    break

                file_size += len(chunk)

                if file_size > MAX_UPLOAD_BYTES:

                    raise HTTPException(
                        status_code=413,
                        detail=(
                            "The file is too large. The limit is "
                            f"{MAX_UPLOAD_BYTES // (1024 * 1024)} MB "
                            "(MAX_UPLOAD_MB)."
                        )
                    )

                buffer.write(chunk)


        # ====================================================
        # PROCESS
        # ====================================================

        result = (
            document_service
            .process_document(

                str(file_path),

                file.filename,

                file_size
            )
        )


        return {

            "status":
                "success",

            **result
        }


    except HTTPException:

        # 413 gibi bilincli hatalar 500'e donusmesin
        raise

    except DuplicateDocumentError as exc:

        raise HTTPException(
            status_code=409,
            detail=(
                "This file's contents are already uploaded as "
                f"'{exc.existing.get('name')}'."
            )
        )

    except Exception as e:

        print(
            "Document processing error:",
            repr(e)
        )

        raise HTTPException(

            status_code=500,

            # Tam hata log'a gitti; govdeye kirpilmis hali
            detail=str(e)[:300]
        )


    finally:

        # Temporary upload file
        # OpenSearch'te veri kalıyor.

        if file_path.exists():

            file_path.unlink()


# ============================================================
# LIST DOCUMENTS
# ============================================================

@app.get(
    "/api/v1/documents"
)
def list_documents():

    try:

        documents = (
            get_documents()
        )

        return {
            "documents":
                documents
        }

    except Exception as e:

        print("List documents error:", repr(e))

        raise HTTPException(
            status_code=500,
            detail="Could not load the document list."
        )


# ============================================================
# STATS
# ============================================================

@app.get("/api/v1/stats")
def stats():
    """Arayuzdeki sayaclar icin."""

    from app.opensearch.client import (
        get_client,
        OPENSEARCH_INDEX
    )

    try:

        client = get_client()

        if not client.indices.exists(index=OPENSEARCH_INDEX):

            return {
                "index_exists": False,
                "documents": 0,
                "children": 0,
                "parents": 0,
            }

        def count(chunk_type=None):

            body = None

            if chunk_type:
                body = {
                    "query": {
                        "term": {"chunk_type": chunk_type}
                    }
                }

            return client.count(
                index=OPENSEARCH_INDEX,
                body=body
            )["count"]

        return {
            "index_exists": True,
            "documents": len(get_documents()),
            "children": count("child"),
            "parents": count("parent"),
        }

    except Exception as e:

        print("Stats error:", repr(e))

        return {
            "index_exists": False,
            "documents": 0,
            "children": 0,
            "parents": 0,
            "error": "OpenSearch'e ulaşılamıyor.",
        }


# ============================================================
# SORU-CEVAP HAFIZASI
# ============================================================

@app.get("/api/v1/qa/stats")
def qa_stats():
    """Hafizadaki ornek sayisi (kaynaga gore)."""

    return qa_memory.stats()


# Admin paneli (frontend "Örnek Hafızası" sekmesi).
# DIKKAT: kimlik dogrulama yok - proje localhost'ta calisiyor.
# ngrok vb. ile disari acilirsa bu uclar herkese acik olur.

def _qa_hata(exc):
    return HTTPException(status_code=exc.status, detail=str(exc))


@app.get("/api/v1/qa")
def qa_list(
    q: str = "",
    source: str = "",
    sort: str = "newest",
    page: int = 1,
    size: int = 25,
    status: str = "",
):
    """Ornekleri listeler (arama, kaynak/durum filtresi, siralama)."""

    try:
        return qa_memory.list_examples(
            q, source or None, sort, page, size, status or None
        )
    except Exception as exc:  # noqa: BLE001
        logger.error("[QA] liste hatasi: %r", exc)
        raise HTTPException(500, "Could not list examples.")


@app.get("/api/v1/qa/similar")
def qa_similar(q: str, k: int = 10, draft: str = ""):
    """Benzerlik testi: esik uygulanmadan en yakin ornekler.

    draft verilirse QA modunda sorgu soru + ara cevap olur
    (canli sohbetteki gibi).
    """

    if len(q.strip()) < 3:
        raise HTTPException(400, "The question is too short.")

    return qa_memory.similar_for_admin(
        q, k=max(1, min(k, 50)), draft=draft or None
    )


@app.get("/api/v1/qa/{qa_id}")
def qa_get(qa_id: str):

    try:
        return qa_memory.get_example(qa_id)
    except qa_memory.QAError as exc:
        raise _qa_hata(exc)


@app.post("/api/v1/qa")
def qa_add(request: QAExampleRequest):
    """Yeni ornek (admin paneli ya da sohbetteki onay dugmesi).

    Ornekler yalnizca yontem/bicim rehberi oldugu icin (olgular
    her zaman CONTEXT'ten gelir) elle eklenen kayit bilgi
    kaynagi olarak kullanilmaz. Ayni soru varsa 409.
    """

    try:
        qa_id = qa_memory.create_example(request.question, request.answer)
    except qa_memory.QAError as exc:
        raise _qa_hata(exc)

    return {"status": "success", "qa_id": qa_id}


@app.put("/api/v1/qa/{qa_id}")
def qa_update(qa_id: str, request: QAExampleRequest):
    """Soru/cevabi duzenler. Soru degisirse qa_id de degisir."""

    try:
        return qa_memory.update_example(
            qa_id, request.question, request.answer
        )
    except qa_memory.QAError as exc:
        raise _qa_hata(exc)


@app.delete("/api/v1/qa/{qa_id}")
def qa_delete(qa_id: str):

    deleted = qa_memory.delete_examples([qa_id])

    if not deleted:
        raise HTTPException(404, "Example not found.")

    return {"status": "success", "deleted": deleted}


@app.post("/api/v1/qa/approve")
def qa_approve(request: QADeleteRequest):
    """Onay bekleyen (otomatik eklenen) ornekleri onaylar."""

    return {
        "status": "success",
        "approved": qa_memory.approve_examples(request.ids),
    }


@app.post("/api/v1/qa/delete")
def qa_delete_many(request: QADeleteRequest):
    """Secili ornekleri toplu siler."""

    return {
        "status": "success",
        "deleted": qa_memory.delete_examples(request.ids),
    }


# ============================================================
# DELETE DOCUMENT
# ============================================================

@app.delete(
    "/api/v1/documents/{document_id}"
)
def remove_document(
    document_id: str
):

    try:

        result = (
            delete_document(
                document_id
            )
        )


        return {

            "status":
                "success",

            "document_id":
                document_id,

            "deleted":
                result.get(
                    "deleted",
                    0
                )

        }


    except Exception as e:

        print("Delete document error:", repr(e))

        raise HTTPException(
            status_code=500,
            detail="Could not delete the document."
        )


# ============================================================
# FRONTEND (static)
# ============================================================
# ONEMLI: Bu mount dosyanin EN SONUNDA olmali. "/" yolunu
# kapsadigi icin daha once tanimlanmayan her route'u yutar.
#
# frontend/app.js icinde API_BASE = "" (goreli URL) oldugu icin
# frontend'in API ile ayni origin'den servis edilmesi sart.
# Bu mount olmadan index.html'i dosyadan acinca fetch("/api/...")
# file:///api/... adresine gidiyor ve calismiyor.

FRONTEND_DIR = (
    Path(__file__).resolve().parent.parent
    / "frontend"
)


if FRONTEND_DIR.is_dir():

    app.mount(
        "/",
        StaticFiles(
            directory=str(FRONTEND_DIR),
            html=True
        ),
        name="frontend",
    )

    print("Frontend mounted:", FRONTEND_DIR)

else:

    print(
        "UYARI: frontend/ klasoru bulunamadi:",
        FRONTEND_DIR
    )