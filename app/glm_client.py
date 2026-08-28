"""
GLM client - OpenAI uyumlu chat completions istemcisi.

Bu modul SADECE HTTP cagrisindan sorumlu. Prompt kurgusu ve
dogrulama mantigi verifier.py icinde.

Tasarim kurali:
    Bu moduldeki hicbir fonksiyon exception FIRLATMAZ.
    GLM cokerse RAG sistemi calismaya devam etmeli.
    Her cagri (ok, payload, error) uclusu doner.

Desteklenen servisler (hepsi OpenAI uyumlu /chat/completions):
    - Z.AI / BigModel   https://api.z.ai/api/paas/v4
    - BigModel (CN)     https://open.bigmodel.cn/api/paas/v4
    - vLLM / SGLang     kendi sunucun
    - Kaggle + ngrok    T1 ile ayni desen
"""

import json
import logging
import os
import re
import time

import requests

from dotenv import load_dotenv


load_dotenv()


logger = logging.getLogger("rag.glm")


# ============================================================
# CONFIG
# ============================================================

GLM_API_URL = os.getenv("GLM_API_URL", "").strip().rstrip("/")

GLM_API_KEY = os.getenv("GLM_API_KEY", "").strip()

GLM_MODEL = os.getenv("GLM_MODEL", "").strip()


# Katmani tamamen kapatmak icin
GLM_ENABLED = os.getenv(
    "GLM_ENABLED",
    "true"
).lower() in ("1", "true", "yes")


# (connect, read) saniye
GLM_TIMEOUT = (
    float(os.getenv("GLM_CONNECT_TIMEOUT", "10")),
    float(os.getenv("GLM_READ_TIMEOUT", "90")),
)


GLM_RETRIES = int(
    os.getenv("GLM_RETRIES", "1")
)


GLM_TEMPERATURE = float(
    os.getenv("GLM_TEMPERATURE", "0.0")
)


# DIKKAT - reasoning modelleri (GLM-4.5/4.6/5.x, o1 tarzi):
# max_tokens REASONING TOKEN'LARINI DA kapsar. Dusunme butceyi
# bitirirse content bos gelir ve finish_reason="length" olur.
# Judge prompt'u uzun oldugu icin comert olmak gerekiyor.
GLM_MAX_TOKENS = int(
    os.getenv("GLM_MAX_TOKENS", "4096")
)


# Gateway'e ozel ek alanlar. Ornegin GLM'de dusunmeyi kapatmak:
#   GLM_EXTRA_BODY={"thinking": {"type": "disabled"}}
# ya da bazi gateway'lerde:
#   GLM_EXTRA_BODY={"enable_thinking": false}
# Bu, judge icin hem cok daha hizli hem cok daha ucuz.
def _parse_extra_body():

    raw = os.getenv("GLM_EXTRA_BODY", "").strip()

    if not raw:
        return {}

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        logger.warning("[GLM] GLM_EXTRA_BODY gecersiz JSON: %s", exc)
        return {}

    if not isinstance(parsed, dict):
        logger.warning("[GLM] GLM_EXTRA_BODY bir nesne olmali")
        return {}

    return parsed


GLM_EXTRA_BODY = _parse_extra_body()


# Kesilme olursa max_tokens bir kez bu carpanla buyutulup
# tekrar denenir. Reasoning uzunlugu deterministik olmadigi
# icin (ayni prompt'ta olculen fark: 349 -> 587 token) sabit
# bir butce her zaman risklidir.
GLM_TOKEN_ESCALATION = float(
    os.getenv("GLM_TOKEN_ESCALATION", "2.5")
)

GLM_MAX_TOKENS_CEILING = int(
    os.getenv("GLM_MAX_TOKENS_CEILING", "16384")
)


# Servis response_format destekliyorsa acik birak.
# Desteklemiyorsa (400 doner) otomatik olarak kapatilip
# tekrar denenir; ayrica metinden JSON cikarma fallback'i var.
GLM_JSON_MODE = os.getenv(
    "GLM_JSON_MODE",
    "true"
).lower() in ("1", "true", "yes")


# Gecici hatalar
RETRY_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}


_session = requests.Session()

_session.headers.update({
    "Content-Type": "application/json",
    "Accept": "application/json",
    "User-Agent": "rag-system-verifier/1.0",
    # GLM'i Kaggle + ngrok uzerinde calistirirsan gerekli
    "ngrok-skip-browser-warning": "true",
})


# response_format desteklenmiyorsa runtime'da kapatilir
_json_mode_supported = GLM_JSON_MODE


# ============================================================
# DURUM
# ============================================================

def is_configured() -> bool:
    """URL ve model tanimli mi."""

    return bool(GLM_API_URL and GLM_MODEL)


def is_enabled() -> bool:
    """Katman aktif ve kullanilabilir durumda mi."""

    return GLM_ENABLED and is_configured()


def config_summary() -> dict:
    """Teshis icin. API key'i ASLA donmez."""

    return {
        "enabled": GLM_ENABLED,
        "configured": is_configured(),
        "url": GLM_API_URL or None,
        "model": GLM_MODEL or None,
        "has_key": bool(GLM_API_KEY),
        "json_mode": _json_mode_supported,
        "timeout": list(GLM_TIMEOUT),
        "retries": GLM_RETRIES,
    }


# ============================================================
# JSON AYIKLAMA
# ============================================================

_FENCE = re.compile(
    r"```(?:json)?\s*(.*?)\s*```",
    re.DOTALL | re.IGNORECASE
)


def extract_json(text: str):
    """Model ciktisindan JSON nesnesini cikarir.

    Sirasiyla dener:
      1. Dogrudan json.loads
      2. ```json ... ``` blogu
      3. Ilk '{' ile dengeli kapanan '}' arasi

    Basarisiz olursa None doner (exception firlatmaz).
    """

    if not text:
        return None

    candidate = text.strip()

    # 1) dogrudan
    try:
        parsed = json.loads(candidate)
        if isinstance(parsed, dict):
            return parsed
    except (json.JSONDecodeError, TypeError):
        pass

    # 2) markdown fence
    match = _FENCE.search(candidate)

    if match:
        try:
            parsed = json.loads(match.group(1))
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

    # 3) dengeli parantez taramasi
    start = candidate.find("{")

    if start == -1:
        return None

    depth = 0
    in_string = False
    escaped = False

    for index in range(start, len(candidate)):

        char = candidate[index]

        if in_string:

            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False

            continue

        if char == '"':
            in_string = True

        elif char == "{":
            depth += 1

        elif char == "}":

            depth -= 1

            if depth == 0:

                try:
                    parsed = json.loads(candidate[start:index + 1])
                    if isinstance(parsed, dict):
                        return parsed
                except json.JSONDecodeError:
                    return None

                return None

    return None


# ============================================================
# CAGRI
# ============================================================

def _headers():

    headers = {}

    if GLM_API_KEY:
        headers["Authorization"] = f"Bearer {GLM_API_KEY}"

    return headers


def _build_payload(messages, json_mode, max_tokens, temperature):

    payload = {
        "model": GLM_MODEL,
        "messages": messages,
        "temperature": (
            GLM_TEMPERATURE
            if temperature is None
            else temperature
        ),
        "max_tokens": max_tokens or GLM_MAX_TOKENS,
        "stream": False,
    }

    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    # Gateway'e ozel alanlar (dusunmeyi kapatma vb.)
    payload.update(GLM_EXTRA_BODY)

    return payload


def chat(
    messages,
    max_tokens=None,
    temperature=None,
    json_mode=None,
):
    """GLM'e tek bir chat completion cagrisi yapar.

    Doner: (ok: bool, content: str | None, error: str | None)

    ASLA exception firlatmaz.
    """

    global _json_mode_supported

    if not GLM_ENABLED:
        return False, None, "disabled"

    if not is_configured():
        logger.warning(
            "[GLM] yapilandirilmamis "
            "(GLM_API_URL / GLM_MODEL eksik)"
        )
        return False, None, "not_configured"

    use_json = (
        _json_mode_supported
        if json_mode is None
        else json_mode
    )

    url = f"{GLM_API_URL}/chat/completions"

    last_error = None

    # ONEMLI: json-mode geri dusumu retry kotasini TUKETMEMELI.
    # Eski hali `continue` ile dongu adimini harciyordu ve
    # GLM_RETRIES=0 iken geri dusum sonrasi hic istek atilmiyordu.
    attempt = 0
    json_downgraded = False
    token_escalated = False

    budget = max_tokens or GLM_MAX_TOKENS

    while attempt <= GLM_RETRIES:

        payload = _build_payload(
            messages,
            use_json,
            budget,
            temperature,
        )

        started = time.time()

        retryable = True

        try:

            response = _session.post(
                url,
                headers=_headers(),
                json=payload,
                timeout=GLM_TIMEOUT,
            )

        except requests.Timeout:

            last_error = "timeout"

            logger.warning(
                "[GLM] timeout (deneme %s/%s)",
                attempt + 1,
                GLM_RETRIES + 1,
            )

        except requests.RequestException as exc:

            last_error = f"network_error: {exc!r}"

            logger.warning("[GLM] network error: %r", exc)

        else:

            elapsed = time.time() - started

            # --------------------------------------------
            # Servis response_format bilmiyorsa kapat ve
            # AYNI denemeyi tekrarla (attempt artmaz)
            # --------------------------------------------

            # Gateway'ler response_format'i farkli sekillerde
            # reddediyor: kimi 400, kimi 422, kimi mesajda hic
            # "response_format" gecirmiyor. Bu yuzden JSON mode
            # acikken gelen HER 400/422'de bir kez geri dusuyoruz.
            if (
                response.status_code in (400, 422)
                and use_json
                and not json_downgraded
            ):

                logger.warning(
                    "[GLM] response_format desteklenmiyor, "
                    "JSON mode kapatiliyor"
                )

                _json_mode_supported = False
                use_json = False
                json_downgraded = True

                continue

            if response.status_code == 200:

                content, sebep = _extract_content(response)

                if content is None:

                    last_error = sebep

                    if sebep == "truncated":

                        # Ayni butceyle tekrar denemek anlamsiz.
                        # Butceyi buyutup BIR KEZ dene.
                        yeni = min(
                            int(budget * GLM_TOKEN_ESCALATION),
                            GLM_MAX_TOKENS_CEILING,
                        )

                        if not token_escalated and yeni > budget:

                            logger.warning(
                                "[GLM] cevap kesildi, max_tokens "
                                "%s -> %s yapilip tekrar deneniyor",
                                budget,
                                yeni,
                            )

                            budget = yeni
                            token_escalated = True

                            continue      # retry kotasini harcamaz

                        retryable = False

                    else:
                        logger.warning(
                            "[GLM] invalid response: %s", sebep
                        )

                else:

                    logger.info(
                        "[GLM] cevap alindi (%.2f sn, %s karakter)",
                        elapsed,
                        len(content),
                    )

                    return True, content, None

            else:

                last_error = (
                    f"http_{response.status_code}: "
                    f"{(response.text or '')[:200]}"
                )

                logger.warning(
                    "[GLM] HTTP %s: %s",
                    response.status_code,
                    (response.text or "")[:200],
                )

                retryable = response.status_code in RETRY_STATUS

        if not retryable:
            break

        attempt += 1

        if attempt <= GLM_RETRIES:
            time.sleep(1.5 * attempt)

    logger.error("[GLM] verifier unavailable (%s)", last_error)

    return False, None, last_error


def _extract_content(response):
    """Doner: (content, hata_sebebi)

    hata_sebebi None ise content kullanilabilir.

    Reasoning modellerinde content bos gelip tum butce
    reasoning_content'e gidebiliyor. Eskiden bu durumda
    reasoning metni content sanilip JSON ayiklanmaya
    calisiliyordu ve "invalid_json" gibi gorunuyordu.
    Artik ayri bir hata olarak raporlaniyor.
    """

    try:
        data = response.json()
    except ValueError:
        return None, "not_json"

    choices = data.get("choices") or []

    if not choices:
        return None, "empty_choices"

    choice = choices[0]

    message = choice.get("message") or {}

    finish_reason = choice.get("finish_reason")

    content = message.get("content")

    finish_reason_length = (finish_reason == "length")

    # KESILME: content BOS olabilir (tum butce dusunmeye gitti) ya da
    # DOLU ama YARIM olabilir (JSON ortasinda kesilmis). Ikisinde de
    # asagidaki "finish_reason == length" blogu "truncated" dondurup
    # cagiran tarafin max_tokens'i buyutup tekrar denemesini saglar.
    # content zaten TAM JSON ise (sinirda tam bitmisse) kabul et.
    #
    # ESKI HATA: content dolu-ama-yarim iken finish_reason'a bakilmadan
    # donduruluyordu; sonra extract_json patlayip "invalid_json" oluyor
    # ve token escalation HIC calismiyordu.
    if isinstance(content, str) and content.strip():
        if (not finish_reason_length) or (extract_json(content) is not None):
            return content, None

    # --------------------------------------------------------
    # content bos
    # --------------------------------------------------------

    reasoning = message.get("reasoning_content") or ""

    usage = data.get("usage") or {}

    detail = usage.get("completion_tokens_details") or {}

    reasoning_tokens = detail.get("reasoning_tokens")

    if finish_reason == "length":

        logger.error(
            "[GLM] cevap kesildi (finish_reason=length). "
            "max_tokens=%s tamami dusunmeye gitti"
            "%s. GLM_MAX_TOKENS'i arttir ya da "
            "GLM_EXTRA_BODY ile dusunmeyi kapat.",
            GLM_MAX_TOKENS,
            f" (reasoning_tokens={reasoning_tokens})"
            if reasoning_tokens else "",
        )

        return None, "truncated"

    # Son care: dusunce metninde JSON varsa onu kullan
    if reasoning.strip() and extract_json(reasoning) is not None:

        logger.warning(
            "[GLM] content bos, JSON reasoning_content'ten alindi"
        )

        return reasoning, None

    return None, "empty_content"


def chat_json(
    messages,
    max_tokens=None,
    temperature=None,
):
    """chat() + JSON parse.

    Doner: (ok: bool, obj: dict | None, error: str | None)
    """

    ok, content, error = chat(
        messages,
        max_tokens=max_tokens,
        temperature=temperature,
    )

    if not ok:
        return False, None, error

    parsed = extract_json(content)

    if parsed is None:

        logger.error(
            "[GLM] invalid response: JSON ayiklanamadi. "
            "Ilk 300 karakter: %s",
            (content or "")[:300],
        )

        return False, None, "invalid_json"

    return True, parsed, None


# ============================================================
# SAGLIK
# ============================================================

def health() -> dict:
    """GLM servisine kucuk bir istek atip durumu raporlar."""

    summary = config_summary()

    if not GLM_ENABLED:
        summary["status"] = "disabled"
        return summary

    if not is_configured():
        summary["status"] = "not_configured"
        return summary

    started = time.time()

    ok, content, error = chat(
        [
            {
                "role": "user",
                "content": 'Sadece su JSON\'u dondur: {"ok": true}',
            }
        ],
        max_tokens=32,
    )

    summary["status"] = "ok" if ok else "unavailable"
    summary["error"] = error
    summary["latency_seconds"] = round(time.time() - started, 2)

    return summary
