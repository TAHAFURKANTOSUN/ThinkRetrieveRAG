import os
import shutil
from pydantic import BaseModel

from app.retrieval import retrieve

from app.t1_client import chat_with_t1
from pathlib import Path

from fastapi import (
    FastAPI,
    UploadFile,
    File,
    HTTPException
)

from dotenv import load_dotenv

from app.documents.service import (
    DocumentService
)

from app.opensearch.documents import (
    get_documents,
    delete_document
)


load_dotenv()


app = FastAPI(
    title="RAG Document API",
    version="1.0.0"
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

        max_tokens=1024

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
async def upload_document(
    file: UploadFile = File(...)
):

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

            detail=str(e)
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

        raise HTTPException(
            status_code=500,
            detail=str(e)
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

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )