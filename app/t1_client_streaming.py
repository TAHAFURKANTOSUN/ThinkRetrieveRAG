"""
T1 client - ngrok tunnel uzerinden streaming.

Neden streaming:
ngrok'ta Cloudflare'deki 100 saniyelik origin timeout (524) yok.
Streaming yine de gerekli:

1. Ilk token saniyeler icinde geliyor -> kullanilabilir UX.
2. Uzun uretimlerde istemci read-timeout'u tetiklenmiyor;
   read timeout "iki chunk arasi" limite donusuyor.
3. Istemci koparsa sunucu tarafi uretimi toparlayabiliyor.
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


# Tunnel/edge kaynakli gecici hatalar.
# ngrok'ta 404 = "tunnel kapali" (ERR_NGROK_3200) demek, bu yuzden
# retry edilebilir listede: Kaggle hucresi yeniden calisiyor olabilir.
RETRY_STATUS = {404, 429, 500, 502, 503, 504}


_session = requests.Session()

_session.headers.update({
    "Content-Type": "application/json",
    "Accept": "text/event-stream, application/json",
    # Standart disi User-Agent + skip header: ngrok free plandaki
    # tarayici uyari sayfasini (interstitial) atlar.
    "User-Agent": "rag-system/1.0",
    "ngrok-skip-browser-warning": "true",
})


class T1Error(RuntimeError):
    pass


class T1StreamInterrupted(T1Error):
    """Stream yarida koptu ama elde kismi cevap var."""

    def __init__(self, message, partial=""):
        super().__init__(message)
        self.partial = partial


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
    """ngrok edge hatalarini okunabilir mesaja cevirir."""

    body = (response.text or "")[:400].replace("\n", " ")

    hints = {
        401: (
            "API key uyusmuyor. Kaggle notebook'undaki T1_API_KEY ile "
            ".env icindeki T1_API_KEY birebir ayni olmali."
        ),
        402: (
            "The ngrok quota has been reached (free plan: 1 GB of traffic and "
            "20,000 HTTP requests per month)."
        ),
        404: (
            "The ngrok tunnel is offline (ERR_NGROK_3200) or the path is incorrect. "
            "Rerun the tunnel cell in Kaggle and "
            "update T1_API_URL to the base URL. "
            "A static domain keeps this URL stable."
        ),
        429: (
            "The ngrok rate limit was reached. Try again shortly."
        ),
        502: (
            "The tunnel is online, but Uvicorn in Kaggle is unresponsive. "
            "Check whether the notebook server cell is running."
        ),
        503: (
            "The server is busy or the GPU ran out of memory. "
            "Reduce max_tokens."
        ),
        504: (
            "Upstream timeout. The Kaggle session may have ended."
        ),
    }

    hint = hints.get(response.status_code, "")

    # ngrok kendi hata kodunu govdeye yaziyor
    if "ERR_NGROK_" in body:
        hint = f"{hint} (ngrok error code in the response body)".strip()

    return f"HTTP {response.status_code}. {hint} Response body: {body}"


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

        try:

            for event in _iter_sse(response):

                if "error" in event:
                    raise T1Error(
                        f"T1 inference error: {event['error']}"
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

        except (
            requests.exceptions.ChunkedEncodingError,
            requests.exceptions.ConnectionError,
            requests.exceptions.ReadTimeout,
        ) as exc:

            # Baglanti yarida koptu. Elde token varsa onu geri ver;
            # bastan uretmek kullaniciyi iki kat bekletiyor.
            raise T1StreamInterrupted(
                f"Stream yarida koptu: {exc!r}",
                partial="".join(chunks),
            ) from exc

        content = "".join(chunks)

        if not content.strip():
            raise T1Error("T1 returned an empty answer.")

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
        raise T1Error(f"Unexpected T1 response: {data}") from exc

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
        raise T1Error("Set T1_API_URL in .env.")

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
                    "T1 returned only a <think> block. "
                    "Increase max_tokens or set T1_THINKING=false."
                )

            result.setdefault("raw", {})

            return result

        except T1StreamInterrupted as exc:

            partial = clean_response(exc.partial)

            # Anlamli bir cevap uretilmisse bastan uretme
            if len(partial) >= 200:

                print(
                    "UYARI: stream yarida koptu, "
                    f"{len(partial)} karakterlik kismi cevap dondu."
                )

                return {
                    "content": partial,
                    "finish_reason": "length",
                    "first_token_seconds": None,
                    "total_seconds": None,
                    "raw": {},
                    "truncated": True,
                }

            last_error = T1Error(str(exc))

        except (
            requests.exceptions.ConnectionError,
            requests.exceptions.ChunkedEncodingError,
            requests.exceptions.ReadTimeout,
        ) as exc:

            last_error = T1Error(
                f"The tunnel connection was interrupted:{exc!r}"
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


# ============================================================
# TOKEN TOKEN AKIS (arayuz icin)
# ============================================================

def stream_chat_with_t1(
    messages,
    temperature=0.2,
    max_tokens=None,
):
    """chat_with_t1'in generator hali.

    chat_with_t1() tum cevabi biriktirip tek parca donuyor;
    bu fonksiyon token'lari geldikce yield ediyor. Arayuzde
    cevabin kelime kelime akmasi icin kullaniliyor.

    Uretilen degerler:
        ("delta", "metin parcasi")
        ("done",  {"finish_reason": ..., "first_token_seconds": ...})

    <think> bloklari akis sirasinda ayiklanamaz (bloklarin
    kapandigini ancak sonunda anlariz), bu yuzden T1_THINKING
    acikken blok icerigi de akar. Varsayilan zaten kapali.
    """

    if not T1_API_URL:
        raise T1Error("Set T1_API_URL in .env.")

    url = f"{T1_API_URL}/v1/chat/completions"

    payload = _build_payload(
        messages,
        temperature,
        max_tokens,
        True,          # stream
    )

    started = time.time()
    first_token_at = None
    finish_reason = None
    produced = False

    with _session.post(
        url,
        headers=_headers(),
        json=payload,
        stream=True,
        timeout=T1_TIMEOUT,
    ) as response:

        if response.status_code != 200:
            raise T1Error(_explain(response))

        interrupted = None

        try:

            for event in _iter_sse(response):

                if "error" in event:
                    raise T1Error(
                        f"T1 inference error: {event['error']}"
                    )

                choices = event.get("choices") or []

                if not choices:
                    continue

                piece = (choices[0].get("delta") or {}).get("content") or ""

                if piece:

                    if first_token_at is None:
                        first_token_at = time.time() - started

                    produced = True

                    yield "delta", piece

                if choices[0].get("finish_reason"):
                    finish_reason = choices[0]["finish_reason"]

        except (
            requests.exceptions.ChunkedEncodingError,
            requests.exceptions.ConnectionError,
            requests.exceptions.ReadTimeout,
        ) as exc:

            # Tunnel yarida koptu. chat_with_t1() bu durumda kismi
            # cevabi donduruyordu; burada ise exception olarak
            # yukari cikip main.py'de "error" olayina donusuyor ve
            # arayuz kullanicinin OKUDUGU metni siliyordu.
            #
            # Token uretilmisse hata degil, kesik "done" dondur.
            # Hic token yoksa eski davranis (yeniden deneme yok,
            # cagiran taraf hatayi gorsun).
            if not produced:
                raise T1Error(
                    f"The tunnel connection was interrupted:{exc!r}"
                ) from exc

            interrupted = repr(exc)[:200]

            print(
                "UYARI: stream yarida koptu, kismi cevap "
                f"korunuyor: {interrupted}"
            )

    if not produced:
        raise T1Error("T1 returned an empty answer.")

    meta = {
        "finish_reason": finish_reason or (
            "interrupted" if interrupted else None
        ),
        "first_token_seconds": (
            round(first_token_at, 2)
            if first_token_at is not None
            else None
        ),
        "total_seconds": round(time.time() - started, 2),
    }

    if interrupted:
        meta["truncated"] = True
        meta["interrupted"] = interrupted

    yield "done", meta
