"""
Sahte GLM servisi - verifier katmanini GPU'suz test etmek icin.

Calistir:

    python -m uvicorn tests.mock_glm:app --port 9100

Sonra .env:

    GLM_API_URL=http://127.0.0.1:9100/v1
    GLM_API_KEY=test
    GLM_MODEL=mock-glm

Senaryoyu secmek icin sorunun icine anahtar kelime koy:
    "HALLUCINATION" -> NEED_REVISION + hallucination
    "FAIL"          -> FAIL (belge yetersiz)
    "BROKEN"        -> gecersiz JSON
    "SLOW"          -> 120 sn bekler (timeout testi)
    "BOOM"          -> HTTP 500
digerleri          -> PASS
"""

import json
import time

from fastapi import FastAPI
from fastapi.responses import JSONResponse

app = FastAPI(title="Mock GLM")


PASS_RESULT = {
    "verdict": "PASS",
    "grounded": True,
    "relevant": True,
    "hallucination": False,
    "contradiction": False,
    "confidence": 0.95,
    "unsupported_claims": [],
    "supported_claims": [
        "Sözleşmenin feshi yazılı bildirimle yapılır."
    ],
    "reason": "Draft answer context tarafından tamamen desteklenmektedir.",
    "corrected_answer": None,
}


REVISION_RESULT = {
    "verdict": "NEED_REVISION",
    "grounded": False,
    "relevant": True,
    "hallucination": True,
    "contradiction": False,
    "confidence": 0.91,
    "unsupported_claims": [
        "Fesih bildiriminin 30 gün önceden yapılması gerektiği"
    ],
    "supported_claims": [
        "Sözleşmenin feshi yazılı bildirimle yapılır."
    ],
    "reason": (
        "30 günlük süre context'te yer almıyor, model tarafından eklenmiş."
    ),
    "corrected_answer": None,
}


FAIL_RESULT = {
    "verdict": "FAIL",
    "grounded": False,
    "relevant": False,
    "hallucination": True,
    "contradiction": False,
    "confidence": 0.98,
    "unsupported_claims": ["Sözleşmenin feshi hakkında bilgi"],
    "supported_claims": [],
    "reason": (
        "Retrieved documents do not contain sufficient "
        "information to answer the question."
    ),
    "corrected_answer": (
        "Yüklenen belgelerde sözleşmenin feshi hakkında "
        "yeterli bilgi bulunmamaktadır."
    ),
}


# Ayni sorunun ikinci dogrulamasi (revizyon sonrasi) PASS donsun
_seen = {}


@app.post("/v1/chat/completions")
def chat_completions(payload: dict):

    text = json.dumps(payload, ensure_ascii=False)

    if "SLOW" in text:
        time.sleep(120)

    if "BOOM" in text:
        return JSONResponse(
            {"error": {"message": "internal"}}, status_code=500
        )

    if "BROKEN" in text:
        content = "Tabii, işte değerlendirmem: cevap iyi görünüyor."

    elif "FAILCASE" in text:
        content = json.dumps(FAIL_RESULT, ensure_ascii=False)

    elif "HALLUCINATION" in text:

        # ilk cagri NEED_REVISION, revizyon sonrasi PASS
        key = "hallucination"
        _seen[key] = _seen.get(key, 0) + 1

        content = json.dumps(
            PASS_RESULT if _seen[key] > 1 else REVISION_RESULT,
            ensure_ascii=False,
        )

    else:
        content = json.dumps(PASS_RESULT, ensure_ascii=False)

    return {
        "id": "mock-1",
        "object": "chat.completion",
        "model": payload.get("model", "mock-glm"),
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        },
    }


@app.post("/v1-no-json-mode/chat/completions")
def no_json_mode(payload: dict):
    """response_format desteklemeyen servisi taklit eder."""

    if "response_format" in payload:
        return JSONResponse(
            {
                "error": {
                    "message": "response_format is not supported"
                }
            },
            status_code=400,
        )

    return chat_completions(payload)


@app.post("/v1-json-object-only/chat/completions")
def json_object_only(payload: dict):
    """json_object bilen ama json_schema bilmeyen servis (GLM, Groq)."""

    fmt = payload.get("response_format") or {}

    if fmt.get("type") == "json_schema":
        return JSONResponse(
            {"error": {"message": "unsupported response_format type"}},
            status_code=400,
        )

    return chat_completions(payload)


@app.post("/v1-always-400/chat/completions")
def always_400(payload: dict):
    """response_format ile ilgisiz 400 (ornegin context limiti)."""

    return JSONResponse(
        {"error": {"message": "context length exceeded"}},
        status_code=400,
    )


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/reset")
def reset():
    _seen.clear()
    return {"reset": True}
