"""
T1 client - Cloudflare tunnel uzerinden streaming.

Neden streaming:
Cloudflare quick tunnel (trycloudflare.com) origin'den ilk response
byte'ini 100 saniye icinde bekler. Gelmezse HTTP 524 doner.
T4 x2 uzerinde 8B model + max_tokens=1024 bu sureyi rahatlikla asiyor.
Streaming'de ilk byte aninda gittigi icin 524 olusmuyor.
"""

import json
import os
import re
import time

import requests

from dotenv import load_dotenv


load_dotenv()


T1_API_URL = os.getenv("T1_API_URL", "").rstrip("/")
T1_API_KEY = os.getenv("T1_API_KEY", "")

T1_MODEL = os.getenv(
    "T1_MODEL",
    "Trendyol/Trendyol-LLM-8B-T1"
)

T1_STREAM = os.getenv(
    "T1_STREAM",
    "true"
).lower() in ("1", "true", "yes")

T1_THINKING = os.getenv(
    "T1_THINKING",
    "false"
).lower() in ("1", "true", "yes")

T1_MAX_TOKENS = int(
    os.getenv("T1_MAX_TOKENS", "768")
)

# (connect timeout, read timeout)
# read timeout streaming'de "iki chunk arasi" limit olarak calisir
T1_TIMEOUT = (
    float(os.getenv("T1_CONNECT_TIMEOUT", "30")),
    float(os.getenv("T1_READ_TIMEOUT", "300")),
)

T1_RETRIES = int(
    os.getenv("T1_RETRIES", "2")
)


# Tunnel/edge kaynakli gecici hatalar
RETRY_STATUS = {502, 503, 504, 520, 521, 522, 523, 524, 526, 530}


_session = requests.Session()

_session.headers.update({
    "Content-Type": "application/json",
    "Accept": "text/event-stream, application/json",
    "User-Agent": "rag-system/1.0",
})


class T1Error(RuntimeError):
    pass


def clean_response(text: str) -> str:

    text = re.sub(
        r"<think>.*?</think>",
        "",
        text,
        flags=re.DOTALL
    )

    # kapanmamis think blogu (max_tokens biterse olusur)
    text = re.sub(
        r"<think>.*\Z",
        "",
        text,
        flags=re.DOTALL
    )

    return text.strip()


def _headers():

    headers = {}

    if T1_API_KEY:
        headers["Authorization"] = f"Bearer {T1_API_KEY}"

    return headers


def _build_payload(messages, temperature, max_tokens, stream):

    return {
        "model": T1_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens or T1_MAX_TOKENS,
        "thinking": T1_THINKING,
        "stream": stream,
    }


def _explain(response) -> str:
    """Cloudflare HTML hata sayfalarini okunabilir mesaja cevirir."""

    body = (response.text or "")[:400].replace("\n", " ")

    hints = {
        524: (
            "Cloudflare origin timeout. Model 100 saniye icinde ilk "
            "byte'i gonderemedi. T1_STREAM=true olmali ve Kaggle "
            "tarafindaki API streaming destekliyor olmali."
        ),
        502: "Tunnel ayakta ama Kaggle'daki uvicorn cevap vermiyor.",
        530: "Tunnel dusmus. Kaggle'da cloudflared hucresini tekrar calistir.",
        1033: "Tunnel kaydi bulunamadi. Yeni tunnel ac ve T1_API_URL'i guncelle.",
        401: (
            "API key uyusmuyor. Kaggle'daki T1_API_KEY ile .env'deki "
            "T1_API_KEY ayni olmali."
        ),
        404: "Endpoint yok. T1_API_URL sonunda /v1/... olmamali.",
    }

    hint = hints.get(response.status_code, "")

    return f"HTTP {response.status_code}. {hint} Govde: {body}"


def _iter_sse(response):

    response.encoding = "utf-8"

    for raw in response.iter_lines(decode_unicode=True):

        if not raw:
            continue

        if raw.startswith(":"):
            # keep-alive yorumu
            continue

        if not raw.startswith("data:"):
            continue

        data = raw[5:].strip()

        if data == "[DONE]":
            return

        try:
            yield json.loads(data)
        except json.JSONDecodeError:
            continue


def _stream_once(url, payload, timeout):

    with _session.post(
        url,
        headers=_headers(),
        json=payload,
        stream=True,
        timeout=timeout,
    ) as response:

        if response.status_code != 200:
            raise T1Error(_explain(response))

        chunks = []
        finish_reason = None
        first_token_at = None
        started = time.time()

        for event in _iter_sse(response):

            if "error" in event:
                raise T1Error(
                    f"T1 inference hatasi: {event['error']}"
                )

            choices = event.get("choices") or []

            if not choices:
                continue

            delta = choices[0].get("delta") or {}

            piece = delta.get("content") or ""

            if piece:
                if first_token_at is None:
                    first_token_at = time.time() - started
                chunks.append(piece)

            if choices[0].get("finish_reason"):
                finish_reason = choices[0]["finish_reason"]

        content = "".join(chunks)

        if not content.strip():
            raise T1Error("T1 bos cevap dondu.")

        return {
            "content": content,
            "finish_reason": finish_reason,
            "first_token_seconds": (
                round(first_token_at, 2)
                if first_token_at is not None
                else None
            ),
            "total_seconds": round(time.time() - started, 2),
        }


def _blocking_once(url, payload, timeout):

    response = _session.post(
        url,
        headers=_headers(),
        json=payload,
        timeout=timeout,
    )

    if response.status_code != 200:
        raise T1Error(_explain(response))

    data = response.json()

    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise T1Error(f"T1 beklenmeyen response: {data}") from exc

    return {
        "content": content,
        "finish_reason": data["choices"][0].get("finish_reason"),
        "raw": data,
    }


def chat_with_t1(
    messages,
    temperature=0.2,
    max_tokens=None,
    stream=None,
):

    if not T1_API_URL:
        raise T1Error(".env icinde T1_API_URL tanimli degil.")

    url = f"{T1_API_URL}/v1/chat/completions"

    use_stream = T1_STREAM if stream is None else stream

    payload = _build_payload(
        messages,
        temperature,
        max_tokens,
        use_stream,
    )

    last_error = None

    for attempt in range(T1_RETRIES + 1):

        try:

            if use_stream:
                result = _stream_once(url, payload, T1_TIMEOUT)
            else:
                result = _blocking_once(url, payload, T1_TIMEOUT)

            result["content"] = clean_response(result["content"])

            if not result["content"]:
                raise T1Error(
                    "T1 sadece <think> blogu uretti. "
                    "max_tokens'i arttir veya T1_THINKING=false yap."
                )

            result.setdefault("raw", {})

            return result

        except (
            requests.exceptions.ConnectionError,
            requests.exceptions.ChunkedEncodingError,
            requests.exceptions.ReadTimeout,
        ) as exc:

            last_error = T1Error(
                f"Tunnel baglantisi koptu: {exc!r}"
            )

        except T1Error as exc:

            last_error = exc

            retryable = any(
                f"HTTP {code}" in str(exc)
                for code in RETRY_STATUS
            )

            if not retryable:
                raise

        if attempt < T1_RETRIES:
            time.sleep(2 * (attempt + 1))

    raise last_error
