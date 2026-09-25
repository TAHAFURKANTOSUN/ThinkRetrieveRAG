"""
GLM answer verifier / grounding judge.

Pipeline'daki yeri:

    Mursit -> OpenSearch -> BGE Reranker -> Parent -> T1
                                                       |
                                                       v
                                                  DRAFT ANSWER
                                                       |
                                                       v
                                                  GLM VERIFIER   <-- burasi

GLM cevap URETMEZ. T1'in urettigi taslagi, verilen context'e
karsi dogrular. Duzeltme gerekiyorsa (Option B) revision'i
yine T1 yapar; GLM sadece feedback verir.

Bu modul de exception firlatmaz. GLM ulasilamazsa
verifier_status="unavailable" doner ve cagiran taraf
T1 cevabini oldugu gibi kullanir.
"""

import json
import logging
import os
import time

from dotenv import load_dotenv

from app import glm_client


load_dotenv()


logger = logging.getLogger("rag.verifier")


# ============================================================
# CONFIG
# ============================================================

VERIFIER_ENABLED = os.getenv(
    "VERIFIER_ENABLED",
    "true"
).lower() in ("1", "true", "yes")


# Sonsuz revision dongusu olusmasin
MAX_REVISIONS = int(
    os.getenv("MAX_REVISIONS", "1")
)


# GLM'e gonderilen context'i sinirla
GLM_MAX_CONTEXT_CHARS = int(
    os.getenv("GLM_MAX_CONTEXT_CHARS", "12000")
)

GLM_MAX_ANSWER_CHARS = int(
    os.getenv("GLM_MAX_ANSWER_CHARS", "6000")
)


# T1 revizyon isteginin toplam karakter butcesi.
#
# Kaggle'daki T1 sunucusu MAX_INPUT_TOKENS=4000'den uzun
# istekleri REDDEDIYOR. Revizyon istegi ilk istegin ustune
# taslak cevabi ve dogrulama raporunu da ekledigi icin, context
# doluyken ~13.200 karakter (~4.570 token) tutuyordu: revizyon
# tam gerektigi anda hata veriyor ve main.py duzeltilmemis
# taslagi sessizce donduruyordu.
#
# 10.500 karakter ~3.600 token (Turkce ~2.9 karakter/token);
# ilk istegin dolu context'teki boyutuyla (~10.000) ayni sinif.
# Butce once context'ten kesilir; taslak ve rapor korunur.
REVISION_MAX_PROMPT_CHARS = int(
    os.getenv("REVISION_MAX_PROMPT_CHARS", "10500")
)

# Revizyona konacak onceki cevabin ust siniri
REVISION_MAX_ANSWER_CHARS = int(
    os.getenv("REVISION_MAX_ANSWER_CHARS", "3000")
)


# Bu esigin altindaki PASS'lar da NEED_REVISION sayilir
MIN_PASS_CONFIDENCE = float(
    os.getenv("MIN_PASS_CONFIDENCE", "0.5")
)


VERDICT_PASS = "PASS"
VERDICT_FAIL = "FAIL"
VERDICT_REVISE = "NEED_REVISION"

VALID_VERDICTS = {VERDICT_PASS, VERDICT_FAIL, VERDICT_REVISE}


INSUFFICIENT_ANSWER = (
    "Yüklenen belgelerde bu soruyu cevaplayacak "
    "yeterli bilgi bulunmamaktadır."
)


# ============================================================
# SYSTEM PROMPT
# ============================================================

VERIFIER_SYSTEM_PROMPT = """Sen bir RAG Answer Verification ve Grounding Judge modelisin.

Görevin yeni bilgi üretmek değildir.

Görevin:
- kullanıcının sorusunu,
- retrieved document context'i,
- T1 tarafından üretilen draft answer'ı
karşılaştırarak cevabın kaynaklarla desteklenip desteklenmediğini
değerlendirmektir.

Aşağıdaki kurallara kesinlikle uy:

1. Sadece verilen context'i kaynak olarak kabul et.
2. Context'te bulunmayan bilgileri doğru kabul etme.
3. Genel dünya bilgini kullanarak eksik bilgiyi tamamlama.
4. Draft answer context tarafından desteklenmiyorsa grounded=false yap.
5. Draft answer'da context'te bulunmayan önemli iddialar varsa
   hallucination=true yap.
6. Draft answer context ile çelişiyorsa contradiction=true yap.
7. Kullanıcının sorusuyla ilgisiz bir cevap verilmişse relevant=false yap.
8. Context soruyu cevaplamak için yetersizse bunu açıkça belirt.
9. Hukuki konularda context'te olmayan hukuki yorum, madde, tarih,
   yükümlülük veya sonuç uydurma.
10. Bir cevap kısmen destekleniyorsa supported_claims ve
    unsupported_claims alanlarını ayrı ayrı doldur.
11. confidence değerini 0 ile 1 arasında ver.
12. Her zaman geçerli JSON döndür.
13. Markdown kullanma.
14. JSON dışında hiçbir şey döndürme.
15. Context soruyu cevaplamaya yetmiyorsa PASS verme.

Verdict anlamları:

- PASS          : cevap context tarafından tamamen desteklenmektedir.
- NEED_REVISION : cevap kısmen doğru ama düzeltilmeli.
- FAIL          : context soruyu cevaplamak için yetersiz ya da
                  cevap tamamen desteksiz.

Döndüreceğin JSON şeması:

{
  "verdict": "PASS | FAIL | NEED_REVISION",
  "grounded": true,
  "relevant": true,
  "hallucination": false,
  "contradiction": false,
  "confidence": 0.94,
  "unsupported_claims": [],
  "supported_claims": [],
  "reason": "...",
  "corrected_answer": null
}"""


# Ayni sema, makine okunur hali. glm_client bunu servis
# destekliyorsa response_format=json_schema (strict) olarak
# gonderir; o zaman alan eksikligi / yanlis tip imkansizlasir.
# Desteklemeyen serviste json_object'e, o da yoksa duz metne
# duser; normalize_verification() her durumda calisir.
#
# strict modda her alan "required" olmali ve
# additionalProperties=false sart (OpenAI/OpenRouter kurali).
VERIFICATION_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {
            "type": "string",
            "enum": [VERDICT_PASS, VERDICT_FAIL, VERDICT_REVISE],
        },
        "grounded": {"type": "boolean"},
        "relevant": {"type": "boolean"},
        "hallucination": {"type": "boolean"},
        "contradiction": {"type": "boolean"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "unsupported_claims": {
            "type": "array",
            "items": {"type": "string"},
        },
        "supported_claims": {
            "type": "array",
            "items": {"type": "string"},
        },
        "reason": {"type": "string"},
        "corrected_answer": {"type": ["string", "null"]},
    },
    "required": [
        "verdict", "grounded", "relevant", "hallucination",
        "contradiction", "confidence", "unsupported_claims",
        "supported_claims", "reason", "corrected_answer",
    ],
    "additionalProperties": False,
}


# Option B: GLM sadece judge. corrected_answer'i sadece
# FAIL durumunda (belge yetersizligi mesaji) bekliyoruz.
JUDGE_ONLY_NOTE = """
NOT: Sen sadece judge'sın. corrected_answer alanını yalnızca
verdict=FAIL olduğunda, kullanıcıya gösterilecek "belgelerde
yeterli bilgi yok" mesajı için doldur. Diğer durumlarda
corrected_answer null olsun; düzeltmeyi başka bir model yapacak.
Bunun yerine reason ve unsupported_claims alanlarını, düzeltmeyi
yapacak modele yol gösterecek kadar açık yaz.
"""


# ============================================================
# YARDIMCILAR
# ============================================================

def _truncate(text, limit):

    text = text or ""

    if len(text) <= limit:
        return text

    kirpik = text[:limit]

    # Kelime sinirindan kes; ama sinira yakin bosluk yoksa
    # (tablo, bosluksuz OCR) rsplit metni neredeyse sifira
    # indirir - o zaman sert kes. main.py ile ayni kural.
    sinirdan = kirpik.rsplit(" ", 1)[0]

    if len(sinirdan) >= 0.8 * len(kirpik):
        kirpik = sinirdan

    return kirpik + " [...kesildi]"


def format_sources(sources):
    """Kaynak listesini GLM'in okuyabilecegi kisa bir metne cevirir."""

    if not sources:
        return "(kaynak yok)"

    lines = []

    for index, source in enumerate(sources, start=1):

        score = source.get("rerank_score")

        if score is None:
            score = source.get("score")

        lines.append(
            f"[{index}] belge={source.get('document') or '-'} "
            f"sayfa={source.get('page') if source.get('page') is not None else '-'} "
            f"bolum={source.get('section') or '-'} "
            f"chunk_id={source.get('chunk_id') or '-'} "
            f"skor={round(score, 4) if isinstance(score, (int, float)) else '-'}"
        )

    return "\n".join(lines)


def build_verification_messages(query, context, draft_answer, sources):
    """GLM'e gonderilecek mesajlari kurar."""

    user_content = f"""QUERY:
{query}

CONTEXT:
{_truncate(context, GLM_MAX_CONTEXT_CHARS)}

DRAFT ANSWER:
{_truncate(draft_answer, GLM_MAX_ANSWER_CHARS)}

SOURCES:
{format_sources(sources)}

Yukarıdaki draft answer'ı yalnızca CONTEXT'e dayanarak değerlendir
ve şemaya uygun JSON döndür."""

    return [
        {
            "role": "system",
            "content": VERIFIER_SYSTEM_PROMPT + JUDGE_ONLY_NOTE,
        },
        {
            "role": "user",
            "content": user_content,
        },
    ]


# ============================================================
# SEMA NORMALIZASYONU
# ============================================================

def _as_bool(value, default=False):

    if isinstance(value, bool):
        return value

    if isinstance(value, str):

        lowered = value.strip().lower()

        if lowered in ("true", "yes", "1", "evet"):
            return True

        if lowered in ("false", "no", "0", "hayir", "hayır"):
            return False

    if isinstance(value, (int, float)):
        return bool(value)

    return default


def _as_float(value, default=None):
    """0-1 arasina kirpilmis float, cozulemezse default.

    default=None: alan hic verilmemis ya da cop demek.
    Bu durumda confidence esigi UYGULANMAZ - modelin
    opsiyonel bir alani atlamasi cevabi cezalandirmamali.
    """

    if value is None:
        return default

    try:
        number = float(value)
    except (TypeError, ValueError):
        return default

    if number != number:            # NaN
        return default

    return min(max(number, 0.0), 1.0)


def _as_list(value):

    if isinstance(value, list):
        return [
            str(item).strip()
            for item in value
            if str(item).strip()
        ]

    if isinstance(value, str) and value.strip():
        return [value.strip()]

    return []


def normalize_verification(raw, status="ok"):
    """GLM ciktisini garanti semaya oturtur.

    Model eksik/yanlis tipte alan dondurse bile buradan
    her zaman ayni sekilde bir sozluk cikar.
    """

    raw = raw if isinstance(raw, dict) else {}

    verdict = str(raw.get("verdict", "")).strip().upper()

    if verdict not in VALID_VERDICTS:

        # Model verdict yerine bayraklari dogru doldurduysa
        # bayraklardan cikarim yap
        grounded = _as_bool(raw.get("grounded"), False)
        relevant = _as_bool(raw.get("relevant"), False)

        if grounded and relevant:
            verdict = VERDICT_PASS
        elif relevant:
            verdict = VERDICT_REVISE
        else:
            verdict = VERDICT_FAIL

        if raw:
            logger.warning(
                "[GLM] gecersiz verdict '%s', bayraklardan '%s' cikarildi",
                raw.get("verdict"),
                verdict,
            )

    corrected = raw.get("corrected_answer")

    if isinstance(corrected, str) and not corrected.strip():
        corrected = None

    result = {
        "verdict": verdict,
        "grounded": _as_bool(raw.get("grounded"), verdict == VERDICT_PASS),
        "relevant": _as_bool(raw.get("relevant"), verdict != VERDICT_FAIL),
        "hallucination": _as_bool(raw.get("hallucination"), False),
        "contradiction": _as_bool(raw.get("contradiction"), False),
        "confidence": _as_float(raw.get("confidence")),
        "unsupported_claims": _as_list(raw.get("unsupported_claims")),
        "supported_claims": _as_list(raw.get("supported_claims")),
        "reason": str(raw.get("reason") or "").strip(),
        "corrected_answer": (
            corrected if isinstance(corrected, str) else None
        ),
        "verifier_status": status,
    }

    # Dusuk guvenli PASS'i revizyona cevir.
    # confidence None ise (model alani atlamis) esik uygulanmaz.
    if (
        result["verdict"] == VERDICT_PASS
        and result["confidence"] is not None
        and result["confidence"] < MIN_PASS_CONFIDENCE
    ):

        logger.info(
            "[GLM] PASS ama confidence=%.2f < %.2f, "
            "NEED_REVISION'a cevrildi",
            result["confidence"],
            MIN_PASS_CONFIDENCE,
        )

        result["verdict"] = VERDICT_REVISE

    # Tutarlilik: PASS iken hallucination olamaz
    if result["verdict"] == VERDICT_PASS and (
        result["hallucination"] or result["contradiction"]
    ):

        logger.info(
            "[GLM] PASS ama hallucination/contradiction true, "
            "NEED_REVISION'a cevrildi"
        )

        result["verdict"] = VERDICT_REVISE

    return result


def has_verdict_signal(raw):
    """GLM ciktisinda karar verilebilecek bir alan var mi.

    Gecerli bir verdict ya da grounded/relevant bayraklarindan
    en az biri olmali; aksi halde cikarim yapmak tahmindir.
    """

    if not isinstance(raw, dict):
        return False

    verdict = str(raw.get("verdict", "")).strip().upper()

    if verdict in VALID_VERDICTS:
        return True

    return any(
        raw.get(key) is not None
        for key in ("grounded", "relevant")
    )


def unavailable_result(reason="unavailable", error=None):
    """GLM yokken donen kontrollu sonuc.

    error: alttaki teknik sebep (http_401, timeout, invalid_json...).
    Eskiden sadece loga yaziliyordu ve arayuzde "yanit vermedi"
    disinda hicbir ipucu kalmiyordu.
    """

    return {
        "error": error,
        "verdict": None,
        "grounded": None,
        "relevant": None,
        "hallucination": None,
        "contradiction": None,
        "confidence": None,
        "unsupported_claims": [],
        "supported_claims": [],
        "reason": "",
        "corrected_answer": None,
        "verifier_status": reason,
    }


# ============================================================
# DOGRULAMA
# ============================================================

def verify_answer(query, context, draft_answer, sources):
    """T1 taslagini GLM ile dogrular.

    Her durumda sozluk doner, asla exception firlatmaz.
    verifier_status: ok | disabled | unavailable | invalid_json |
                     not_configured | empty_answer
    """

    if not VERIFIER_ENABLED:
        logger.info("[GLM] verifier kapali (VERIFIER_ENABLED=false)")
        return unavailable_result("disabled")

    if not glm_client.is_enabled():
        logger.warning("[GLM] verifier unavailable (yapilandirilmamis)")
        return unavailable_result("not_configured")

    if not (draft_answer or "").strip():
        return unavailable_result("empty_answer")

    logger.info("[GLM] verification started")

    started = time.time()

    ok, parsed, error = glm_client.chat_json(
        build_verification_messages(
            query, context, draft_answer, sources
        ),
        schema=VERIFICATION_JSON_SCHEMA,
    )

    elapsed = round(time.time() - started, 2)

    if not ok:

        # Kesilme ayri bir durum: servis calisiyor ama
        # butce dusunmeye gidiyor. Cozumu farkli.
        if error == "truncated":
            status = "truncated"
        elif error == "invalid_json":
            status = "invalid_json"
        elif str(error or "").startswith("rate_limited"):
            # Servis ayakta ama kota/yogunluk. "Ulasilamadi" demek
            # yaniltiyordu; cozumu farkli (bekle ya da model degistir).
            status = "rate_limited"
        else:
            status = "unavailable"

        logger.error(
            "[GLM] verifier %s (%s, %.2f sn)", status, error, elapsed
        )

        result = unavailable_result(status, error=error)
        result["latency_seconds"] = elapsed

        return result

    # Gecerli JSON ama karar icermiyor ({} ya da {"ok": true}).
    # normalize_verification bunu grounded=relevant=False sayip
    # FAIL cikariyordu ve dogru olabilecek T1 cevabi "belgelerde
    # bilgi yok" mesajiyla SILINIYORDU - log bile dusmeden.
    # Karar sinyali yoksa dogrulama yapilmamis say.
    if not has_verdict_signal(parsed):

        logger.error(
            "[GLM] cevapta verdict/grounded/relevant yok, "
            "dogrulama yok sayildi: %s",
            str(parsed)[:200],
        )

        result = unavailable_result("invalid_json", error="no_verdict")
        result["latency_seconds"] = elapsed

        return result

    result = normalize_verification(parsed, status="ok")
    result["latency_seconds"] = elapsed

    confidence = result["confidence"]

    logger.info(
        "[GLM] verdict=%s confidence=%s grounded=%s "
        "hallucination=%s (%.2f sn)",
        result["verdict"],
        f"{confidence:.2f}" if confidence is not None else "-",
        result["grounded"],
        result["hallucination"],
        elapsed,
    )

    return result


# ============================================================
# KARAR
# ============================================================

def decide(verification):
    """Verification sonucundan aksiyon cikarir.

    Doner: "accept" | "revise" | "insufficient"
    """

    status = (verification or {}).get("verifier_status")

    # GLM yoksa mevcut davranisi koru: T1 cevabini kullan
    if status != "ok":
        return "accept"

    verdict = verification.get("verdict")

    if verdict == VERDICT_PASS:
        return "accept"

    if verdict == VERDICT_FAIL:
        return "insufficient"

    return "revise"


def insufficient_answer(verification):
    """FAIL durumunda kullaniciya gosterilecek metin."""

    corrected = (verification or {}).get("corrected_answer")

    if isinstance(corrected, str) and corrected.strip():
        return corrected.strip()

    return INSUFFICIENT_ANSWER


# ============================================================
# REVISION (Option B - duzeltmeyi T1 yapar)
# ============================================================

def build_revision_messages(
    query,
    context,
    draft_answer,
    verification,
    system_prompt=None,
):
    """T1'e verilecek revizyon mesajlarini kurar.

    Option B: GLM sadece judge. Feedback'i T1'e veriyoruz,
    duzeltilmis cevabi T1 yaziyor.
    """

    unsupported = verification.get("unsupported_claims") or []
    reason = verification.get("reason") or ""

    problems = []

    if verification.get("hallucination"):
        problems.append(
            "- Cevapta belgelerde bulunmayan bilgi var."
        )

    if verification.get("contradiction"):
        problems.append(
            "- Cevap belgelerle çelişiyor."
        )

    if verification.get("relevant") is False:
        problems.append(
            "- Cevap soruyla yeterince ilgili değil."
        )

    if verification.get("grounded") is False:
        problems.append(
            "- Cevap kaynaklarla desteklenmiyor."
        )

    if not problems:
        problems.append("- Cevap kısmen desteksiz.")

    unsupported_block = (
        "\n".join(f"- {claim}" for claim in unsupported)
        if unsupported
        else "(belirtilmedi)"
    )

    template = """Az önce verdiğin cevap bir doğrulama modeli
tarafından incelendi ve düzeltilmesi gerektiği belirlendi.

================ CONTEXT ================

{context}

================ SORU ================

{query}

================ ÖNCEKİ CEVABIN ================

{draft}

================ DOĞRULAMA RAPORU ================

Tespit edilen sorunlar:
{problems}

Belgelerde karşılığı bulunmayan iddialar:
{unsupported_block}

Değerlendirme gerekçesi:
{reason}

================ GÖREV ================

Cevabı yukarıdaki rapora göre yeniden yaz.

Kurallar:
1. Yalnızca CONTEXT'te yer alan bilgileri kullan.
2. Desteklenmeyen iddiaları tamamen çıkar; yerine yeni bilgi uydurma.
3. Context bir noktayı cevaplamaya yetmiyorsa bunu açıkça yaz.
4. Türkçe, doğrudan ve açık yaz.
5. Sadece düzeltilmiş cevabı ver; açıklama, başlık veya not ekleme."""

    # Rapor alanlari da sinirsiz buyumesin
    unsupported_block = _truncate(unsupported_block, 1500)
    reason = _truncate(reason, 800)

    draft = _truncate(draft_answer, REVISION_MAX_ANSWER_CHARS)

    def _render(context_text):
        return template.format(
            context=context_text,
            query=query,
            draft=draft,
            problems=chr(10).join(problems),
            unsupported_block=unsupported_block,
            reason=reason,
        )

    # Context disindaki her seyin boyutu -> context'e kalan butce.
    # _truncate'in ekledigi " [...kesildi]" isareti de butceden.
    sabit = (
        len(_render(""))
        + len(system_prompt or "")
        + len(" [...kesildi]")
    )

    context_butce = max(
        1500,
        min(GLM_MAX_CONTEXT_CHARS, REVISION_MAX_PROMPT_CHARS - sabit),
    )

    revision_prompt = _render(_truncate(context, context_butce))

    messages = []

    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})

    messages.append({"role": "user", "content": revision_prompt})

    return messages


# ============================================================
# ALTIN CEVABA GORE DOGRULUK (benchmark)
# ============================================================
# ThinkRetrieve makalesi yontemleri altin cevaba gore DOGRULUK ile
# karsilastiriyor. Hukuk cevaplari serbest metin oldugu icin tam
# eslesme yerine GLM hakem olarak kullaniliyor. Grounding judge'dan
# (verify_answer) ayri: o "context'e dayaniyor mu"ya bakar, bu
# "dogru cevap mi"ya.

GRADE_SYSTEM_PROMPT = """Sen bir sınav değerlendiricisisin. Bir soruya verilen
CEVAP'ı, uzmanın yazdığı ALTIN CEVAP ile karşılaştır.

Kurallar:
1. CEVAP, altın cevabın ana bilgisini (kural, şart, sonuç, sayı,
   süre, kurum vb.) doğru veriyorsa DOĞRUDUR; ifade farkı önemsizdir.
2. Ana bilgi eksik, yanlış ya da altın cevapla çelişkiliyse YANLIŞTIR.
3. CEVAP ek bilgi içeriyorsa, bu bilgi altın cevapla çelişmedikçe
   doğruluğu etkilemez.
4. "Belgelerde bilgi yok" gibi kaçamak cevaplar YANLIŞTIR.
5. Kendi bilgini kullanma; yalnızca altın cevaba göre karar ver.

SADECE şu JSON'u döndür:
{"dogru": true, "puan": 0.0, "gerekce": "..."}
puan: 0-1 arası, altın cevabın ne kadarının karşılandığı."""

GRADE_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "dogru": {"type": "boolean"},
        "puan": {"type": "number", "minimum": 0, "maximum": 1},
        "gerekce": {"type": "string"},
    },
    "required": ["dogru", "puan", "gerekce"],
    "additionalProperties": False,
}


def grade_against_gold(question, gold_answer, answer):
    """Doner: {"dogru": bool|None, "puan": float|None,
               "gerekce": str, "durum": "ok"|hata}

    GLM yoksa / cevap bossa dogru=None (olcumden dislanir).
    """

    if not (gold_answer or "").strip():
        return {"dogru": None, "puan": None, "gerekce": "", "durum": "altin_yok"}

    if not (answer or "").strip():
        return {"dogru": False, "puan": 0.0, "gerekce": "bos cevap",
                "durum": "ok"}

    if not glm_client.is_enabled():
        return {"dogru": None, "puan": None, "gerekce": "",
                "durum": "not_configured"}

    ok, parsed, error = glm_client.chat_json(
        [
            {"role": "system", "content": GRADE_SYSTEM_PROMPT},
            {"role": "user", "content": (
                f"SORU:\n{question}\n\n"
                f"ALTIN CEVAP:\n{_truncate(gold_answer, 2000)}\n\n"
                f"CEVAP:\n{_truncate(answer, GLM_MAX_ANSWER_CHARS)}"
            )},
        ],
        schema=GRADE_JSON_SCHEMA,
        temperature=0.0,
    )

    if not ok or not isinstance(parsed, dict) or "dogru" not in parsed:
        return {"dogru": None, "puan": None, "gerekce": "",
                "durum": error or "invalid_json"}

    return {
        "dogru": _as_bool(parsed.get("dogru"), False),
        "puan": _as_float(parsed.get("puan")),
        "gerekce": str(parsed.get("gerekce") or "")[:300],
        "durum": "ok",
    }


# ============================================================
# TESHIS
# ============================================================

def status() -> dict:
    """/api/v1/verifier/health icin."""

    info = glm_client.config_summary()

    info.update({
        "verifier_enabled": VERIFIER_ENABLED,
        "max_revisions": MAX_REVISIONS,
        "min_pass_confidence": MIN_PASS_CONFIDENCE,
    })

    return info
