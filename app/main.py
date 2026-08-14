import os
import shutil
from pydantic import BaseModel

from pathlib import Path

from fastapi import (
    FastAPI,
    UploadFile,
    File,
    HTTPException
)

from fastapi.middleware.cors import CORSMiddleware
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
from app.t1_client_streaming import chat_with_t1, T1Error

from app.documents.service import (
    DocumentService
)

from app.opensearch.documents import (
    get_documents,
    delete_document
)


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
        "status": "ok"
    }

class ChatRequest(BaseModel):

    message: str

    top_k: int = 5

class ChatResponse(BaseModel):

    answer: str

    sources: list

def build_context(parents):

    context_parts = []

    for index, parent in enumerate(
        parents,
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

        text = parent.get(
            "text",
            ""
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

@app.post(
    "/api/v1/chat",
    response_model=ChatResponse
)
def chat(
    request: ChatRequest
):

    query = request.message.strip()


    if not query:

        raise HTTPException(
            status_code=400,
            detail="Mesaj boş olamaz."
        )


    # ========================================================
    # 1. RETRIEVAL
    # ========================================================

    retrieval = retrieve(

        query=query,

        top_k=request.top_k

    )


    children = retrieval[
        "children"
    ]

    parents = retrieval[
        "parents"
    ]


    # ========================================================
    # 2. CONTEXT
    # ========================================================

    context = build_context(
        parents
    )


    # ========================================================
    # 3. NO RETRIEVAL
    # ========================================================

    if not parents:

        return ChatResponse(

            answer=(
                "Yüklenen belgelerde "
                "bu soruyu cevaplayacak "
                "yeterli bilgi bulunamadı."
            ),

            sources=[]

        )


    # ========================================================
    # 4. SYSTEM PROMPT
    # ========================================================

    system_prompt = """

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


    # ========================================================
    # 5. USER PROMPT
    # ========================================================

    user_prompt = f"""

Aşağıdaki belgelerden elde edilen context'i kullanarak
kullanıcının sorusunu cevapla.

================ CONTEXT ================

{context}

================ QUESTION ================

{query}

==========================================

Cevabını Türkçe ver.
"""


    # ========================================================
    # 6. T1
    # ========================================================

    # max_tokens verilmiyor -> .env icindeki T1_MAX_TOKENS gecerli
    try:

        t1_result = chat_with_t1(

            messages=[

                {
                    "role":
                        "system",

                    "content":
                        system_prompt
                },

                {
                    "role":
                        "user",

                    "content":
                        user_prompt
                }

            ],

            temperature=0.2,

        )

    except T1Error as exc:

        raise HTTPException(
            status_code=502,
            detail=str(exc)
        )


    answer = t1_result[
        "content"
    ]


    # ========================================================
    # 7. SOURCES
    # ========================================================

    sources = []


    for child in children:

        source = child[
            "_source"
        ]


        sources.append({

            "document":
                source.get(
                    "document_name"
                ),

            "page":
                source.get(
                    "page"
                ),

            "section":
                source.get(
                    "section"
                ),

            "chunk_id":
                source.get(
                    "chunk_id"
                ),

            "parent_id":
                source.get(
                    "parent_id"
                ),

            "score":
                child.get(
                    "_score"
                )

        })


    return ChatResponse(

        answer=answer,

        sources=sources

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
                "Desteklenmeyen dosya formatı. "
                "PDF, DOCX, TXT veya MD kullanın."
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

        with open(
            file_path,
            "wb"
        ) as buffer:

            shutil.copyfileobj(
                file.file,
                buffer
            )


        file_size = (
            file_path.stat().st_size
        )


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
            detail="Belge listesi alinamadi."
        )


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
            detail="Belge silinemedi."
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