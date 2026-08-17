"""
GLM verifier katmani testleri.

Onkosul: sahte GLM servisi ayakta olmali

    python -m uvicorn tests.mock_glm:app --port 9100

Calistir:

    python -m tests.test_verifier

Test edilenler:
    1. PASS         -> T1 cevabi aynen kalir
    2. FAIL         -> belge yetersizligi mesaji doner
    3. HALLUCINATION-> NEED_REVISION -> T1 revision -> PASS
    4. GLM kapali   -> fallback, RAG cokmez
    5. GLM timeout  -> fallback
    6. GLM 500      -> fallback
    7. gecersiz JSON-> fallback
    8. sema normalizasyonu (bozuk/eksik alanlar)
    9. response_format desteklemeyen servis
"""

import os
import sys


BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if BASE not in sys.path:
    sys.path.insert(0, BASE)


MOCK = os.getenv("MOCK_GLM_URL", "http://127.0.0.1:9100/v1")


os.environ.setdefault("GLM_API_URL", MOCK)
os.environ.setdefault("GLM_API_KEY", "test-key")
os.environ.setdefault("GLM_MODEL", "mock-glm")
os.environ.setdefault("GLM_READ_TIMEOUT", "5")
os.environ.setdefault("GLM_RETRIES", "0")
os.environ.setdefault("VERIFIER_ENABLED", "true")


import requests            # noqa: E402

from app import glm_client  # noqa: E402
from app import verifier    # noqa: E402


CONTEXT = """[KAYNAK 1]

Belge: sozlesme.pdf
Sayfa: 12
Bölüm: Madde 5

İçerik:
Sözleşmenin feshi, taraflardan birinin yazılı bildirimi ile mümkündür.
Bildirim karşı tarafa ulaştığı anda hüküm doğurur."""


SOURCES = [
    {
        "document": "sozlesme.pdf",
        "page": 12,
        "section": "Madde 5",
        "chunk_id": "c1",
        "parent_id": "p1",
        "score": 0.81,
        "rerank_score": 0.94,
        "preview": "Sözleşmenin feshi...",
    }
]


passed = 0
failed = 0


def check(name, condition, detail=""):

    global passed, failed

    if condition:
        passed += 1
        print(f"  [OK]   {name}")
    else:
        failed += 1
        print(f"  [FAIL] {name}  {detail}")


def title(text):
    print()
    print("=" * 68)
    print(text)
    print("=" * 68)


def reset_mock():
    try:
        requests.post(MOCK.replace("/v1", "") + "/reset", timeout=5)
    except Exception:
        pass


# ============================================================
# 1. PASS
# ============================================================

title("1. PASS senaryosu")

result = verifier.verify_answer(
    query="Sözleşmenin feshi nasıl yapılır?",
    context=CONTEXT,
    draft_answer="Sözleşmenin feshi yazılı bildirimle yapılır.",
    sources=SOURCES,
)

check("verifier_status ok", result["verifier_status"] == "ok", result)
check("verdict PASS", result["verdict"] == "PASS", result["verdict"])
check("grounded true", result["grounded"] is True)
check("hallucination false", result["hallucination"] is False)
check("confidence 0-1", 0.0 <= result["confidence"] <= 1.0)
check("decide -> accept", verifier.decide(result) == "accept")


# ============================================================
# 2. FAIL - belgede bilgi yok
# ============================================================

title("2. FAIL senaryosu (belgede bilgi yok)")

result = verifier.verify_answer(
    query="FAILCASE Sözleşmenin feshi nasıl düzenlenmiştir?",
    context="[KAYNAK 1] Alakasız bir metin.",
    draft_answer="Sözleşme 30 gün önceden feshedilebilir.",
    sources=SOURCES,
)

check("verdict FAIL", result["verdict"] == "FAIL", result["verdict"])
check("grounded false", result["grounded"] is False)
check("relevant false", result["relevant"] is False)
check("decide -> insufficient", verifier.decide(result) == "insufficient")

message = verifier.insufficient_answer(result)

check(
    "kullaniciya belge yetersizligi mesaji",
    "yeterli bilgi bulunmamaktadır" in message,
    message,
)

check(
    "FAIL'da uydurma cevap YOK",
    "30 gün" not in message,
    message,
)


# ============================================================
# 3. HALLUCINATION -> revision
# ============================================================

title("3. HALLUCINATION -> NEED_REVISION -> revizyon")

reset_mock()

result = verifier.verify_answer(
    query="HALLUCINATION Sözleşmenin feshi nasıl yapılır?",
    context=CONTEXT,
    draft_answer=(
        "Sözleşmenin feshi yazılı bildirimle yapılır ve "
        "bildirimin 30 gün önceden yapılması gerekir."
    ),
    sources=SOURCES,
)

check("verdict NEED_REVISION", result["verdict"] == "NEED_REVISION", result["verdict"])
check("hallucination true", result["hallucination"] is True)
check("unsupported_claims dolu", len(result["unsupported_claims"]) > 0)
check("decide -> revise", verifier.decide(result) == "revise")

revision_messages = verifier.build_revision_messages(
    query="Sözleşmenin feshi nasıl yapılır?",
    context=CONTEXT,
    draft_answer="... 30 gün ...",
    verification=result,
    system_prompt="sistem promptu",
)

joined = " ".join(m["content"] for m in revision_messages)

check("revision promptunda context var", "Madde 5" in joined)
check("revision promptunda unsupported claim var", "30 gün" in joined)
check("revision promptunda sistem promptu var",
      revision_messages[0]["role"] == "system")

# ikinci dogrulama PASS donmeli (mock sayaci)
second = verifier.verify_answer(
    query="HALLUCINATION Sözleşmenin feshi nasıl yapılır?",
    context=CONTEXT,
    draft_answer="Sözleşmenin feshi yazılı bildirimle yapılır.",
    sources=SOURCES,
)

check("revizyon sonrasi PASS", second["verdict"] == "PASS", second["verdict"])


# ============================================================
# 4. GLM kapali
# ============================================================

title("4. GLM kapali (VERIFIER_ENABLED=false)")

verifier.VERIFIER_ENABLED = False

result = verifier.verify_answer(
    query="soru", context=CONTEXT, draft_answer="cevap", sources=SOURCES
)

check("verifier_status disabled", result["verifier_status"] == "disabled")
check("verdict None", result["verdict"] is None)
check("decide -> accept (RAG cokmez)", verifier.decide(result) == "accept")

verifier.VERIFIER_ENABLED = True


# ============================================================
# 5. Yapilandirilmamis
# ============================================================

title("5. GLM yapilandirilmamis")

saved_url = glm_client.GLM_API_URL
glm_client.GLM_API_URL = ""

result = verifier.verify_answer(
    query="soru", context=CONTEXT, draft_answer="cevap", sources=SOURCES
)

check("verifier_status not_configured",
      result["verifier_status"] == "not_configured")
check("decide -> accept", verifier.decide(result) == "accept")

glm_client.GLM_API_URL = saved_url


# ============================================================
# 6. Timeout
# ============================================================

title("6. GLM timeout")

result = verifier.verify_answer(
    query="SLOW soru",
    context=CONTEXT,
    draft_answer="cevap",
    sources=SOURCES,
)

check("verifier_status unavailable",
      result["verifier_status"] == "unavailable", result)
check("decide -> accept", verifier.decide(result) == "accept")


# ============================================================
# 7. HTTP 500
# ============================================================

title("7. GLM 500")

result = verifier.verify_answer(
    query="BOOM soru",
    context=CONTEXT,
    draft_answer="cevap",
    sources=SOURCES,
)

check("verifier_status unavailable",
      result["verifier_status"] == "unavailable", result)
check("decide -> accept", verifier.decide(result) == "accept")


# ============================================================
# 8. Gecersiz JSON
# ============================================================

title("8. Gecersiz JSON")

result = verifier.verify_answer(
    query="BROKEN soru",
    context=CONTEXT,
    draft_answer="cevap",
    sources=SOURCES,
)

check("verifier_status invalid_json",
      result["verifier_status"] == "invalid_json", result)
check("decide -> accept", verifier.decide(result) == "accept")


# ============================================================
# 9. JSON ayiklama
# ============================================================

title("9. JSON ayiklama (markdown fence, ek metin)")

check(
    "duz JSON",
    glm_client.extract_json('{"verdict":"PASS"}') == {"verdict": "PASS"},
)

check(
    "markdown fence",
    glm_client.extract_json(
        '```json\n{"verdict":"FAIL"}\n```'
    ) == {"verdict": "FAIL"},
)

check(
    "onunde/arkasinda metin",
    glm_client.extract_json(
        'Değerlendirmem: {"verdict":"PASS","reason":"iyi"} umarım yardımcı olur'
    ) == {"verdict": "PASS", "reason": "iyi"},
)

check(
    "string icinde suslu parantez",
    glm_client.extract_json(
        '{"reason":"burada { var","verdict":"PASS"}'
    )["verdict"] == "PASS",
)

check("bozuk girdi None", glm_client.extract_json("merhaba") is None)
check("bos girdi None", glm_client.extract_json("") is None)


# ============================================================
# 10. Sema normalizasyonu
# ============================================================

title("10. Sema normalizasyonu")

norm = verifier.normalize_verification({
    "verdict": "pass",
    "grounded": "true",
    "relevant": 1,
    "hallucination": "false",
    "confidence": "0.87",
    "unsupported_claims": "tek iddia",
    "supported_claims": None,
    "reason": 123,
})

check("verdict buyuk harfe cevrildi", norm["verdict"] == "PASS")
check("string bool -> bool", norm["grounded"] is True)
check("int bool -> bool", norm["relevant"] is True)
check("string float -> float", abs(norm["confidence"] - 0.87) < 1e-6)
check("string liste -> liste", norm["unsupported_claims"] == ["tek iddia"])
check("None liste -> bos liste", norm["supported_claims"] == [])
check("reason string", isinstance(norm["reason"], str))
check("contradiction varsayilan", norm["contradiction"] is False)
check("corrected_answer None", norm["corrected_answer"] is None)

# confidence sinirlari
check(
    "confidence > 1 kirpilir",
    verifier.normalize_verification({"verdict": "PASS", "confidence": 5})["confidence"] == 1.0,
)
check(
    "confidence < 0 kirpilir",
    verifier.normalize_verification({"verdict": "PASS", "confidence": -3})["confidence"] == 0.0,
)
# Cop confidence "0 guven" degil "bilinmiyor" demek; None donuyor
# ve boylece MIN_PASS_CONFIDENCE esigi haksiz yere tetiklenmiyor.
cop = verifier.normalize_verification(
    {"verdict": "PASS", "grounded": True, "relevant": True, "confidence": "abc"}
)
check("confidence cop -> None", cop["confidence"] is None, cop["confidence"])
check("cop confidence PASS'i dusurmez", cop["verdict"] == "PASS", cop["verdict"])

eksik = verifier.normalize_verification(
    {"verdict": "PASS", "grounded": True, "relevant": True}
)
check("confidence hic yok -> None", eksik["confidence"] is None)
check("eksik confidence PASS'i dusurmez", eksik["verdict"] == "PASS")

# gecersiz verdict -> bayraklardan cikarim
inferred = verifier.normalize_verification({
    "verdict": "belki",
    "grounded": True,
    "relevant": True,
})
check("gecersiz verdict -> PASS cikarimi", inferred["verdict"] == "PASS")

inferred2 = verifier.normalize_verification({
    "verdict": "???",
    "grounded": False,
    "relevant": False,
})
check("gecersiz verdict -> FAIL cikarimi", inferred2["verdict"] == "FAIL")

# tutarlilik: PASS + hallucination -> NEED_REVISION
inconsistent = verifier.normalize_verification({
    "verdict": "PASS",
    "grounded": True,
    "relevant": True,
    "hallucination": True,
    "confidence": 0.9,
})
check(
    "PASS + hallucination -> NEED_REVISION",
    inconsistent["verdict"] == "NEED_REVISION",
)

# dusuk confidence PASS -> NEED_REVISION
low = verifier.normalize_verification({
    "verdict": "PASS",
    "grounded": True,
    "relevant": True,
    "confidence": 0.2,
})
check(
    "dusuk confidence PASS -> NEED_REVISION",
    low["verdict"] == "NEED_REVISION",
)


# ============================================================
# 11. response_format desteklemeyen servis
# ============================================================

title("11. response_format desteklemeyen servis")

saved_url = glm_client.GLM_API_URL
glm_client.GLM_API_URL = MOCK.replace("/v1", "/v1-no-json-mode")
glm_client._json_mode_supported = True

ok, obj, error = glm_client.chat_json(
    [{"role": "user", "content": "test"}]
)

check("otomatik geri dusup basardi", ok is True, error)
check("json_mode kapatildi", glm_client._json_mode_supported is False)

glm_client.GLM_API_URL = saved_url
glm_client._json_mode_supported = True


# ============================================================
# 12. Bos taslak
# ============================================================

title("12. Bos draft answer")

result = verifier.verify_answer(
    query="soru", context=CONTEXT, draft_answer="   ", sources=SOURCES
)

check("verifier_status empty_answer",
      result["verifier_status"] == "empty_answer")


# ============================================================
# SONUC
# ============================================================

print()
print("=" * 68)
print(f"GECEN: {passed}   KALAN: {failed}")
print("=" * 68)

sys.exit(1 if failed else 0)
