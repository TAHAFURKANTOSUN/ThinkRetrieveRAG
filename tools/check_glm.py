"""
GLM servisini adim adim test eder.

    python tools/check_glm.py

RAG sunucusuna hic dokunmaz; dogrudan GLM endpoint'ine gider.
Boylece sorunun GLM tarafinda mi yoksa entegrasyonda mi
oldugu net olarak ayrisir.

Adimlar:
    1. .env okumasi
    2. Endpoint erisilebilir mi (baglanti / DNS / TLS)
    3. /models listesi (varsa) - model adi dogru mu
    4. Basit chat cagrisi (JSON mode KAPALI)
    5. JSON mode ACIK cagri
    6. Gercek verifier prompt'u
"""

import json
import os
import sys
import time

import requests

from dotenv import load_dotenv


load_dotenv()

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if BASE not in sys.path:
    sys.path.insert(0, BASE)


URL = os.getenv("GLM_API_URL", "").strip().rstrip("/")
KEY = os.getenv("GLM_API_KEY", "").strip()
MODEL = os.getenv("GLM_MODEL", "").strip()

CONNECT_TIMEOUT = float(os.getenv("GLM_CONNECT_TIMEOUT", "10"))
READ_TIMEOUT = float(os.getenv("GLM_READ_TIMEOUT", "90"))

TIMEOUT = (CONNECT_TIMEOUT, READ_TIMEOUT)


session = requests.Session()

session.headers.update({
    "Content-Type": "application/json",
    "Accept": "application/json",
    "User-Agent": "rag-system-verifier/1.0",
    "ngrok-skip-browser-warning": "true",
})

if KEY:
    session.headers["Authorization"] = f"Bearer {KEY}"


def baslik(text):
    print()
    print("=" * 74)
    print(text)
    print("=" * 74)


def goster(response, limit=600):

    print(f"  HTTP {response.status_code}")

    ctype = response.headers.get("content-type", "-")
    print(f"  content-type: {ctype}")

    body = (response.text or "")[:limit]

    print("  govde:")
    for line in body.splitlines()[:14]:
        print(f"    {line}")

    if len(response.text or "") > limit:
        print("    ...")


# ============================================================
# 1. Konfigurasyon
# ============================================================

baslik("1. Konfigurasyon")

print(f"  GLM_API_URL : {URL or '<BOS>'}")
print(f"  GLM_MODEL   : {MODEL or '<BOS>'}")
print(f"  GLM_API_KEY : {'<' + str(len(KEY)) + ' karakter>' if KEY else '<BOS>'}")
print(f"  timeout     : connect={CONNECT_TIMEOUT}s read={READ_TIMEOUT}s")

if not URL or not MODEL:
    raise SystemExit(
        "\n  GLM_API_URL ve GLM_MODEL dolu olmali. Cikiliyor."
    )

if URL.endswith("/chat/completions"):
    print()
    print("  HATA: URL sonunda /chat/completions olmamali.")
    print(f"        Su olmali: {URL[:-len('/chat/completions')]}")
    raise SystemExit(1)


CHAT_URL = f"{URL}/chat/completions"

print(f"  cagrilacak  : {CHAT_URL}")


# ============================================================
# 2. Baglanti
# ============================================================

baslik("2. Baglanti (DNS / TLS / erisim)")

try:
    started = time.time()
    response = session.get(URL, timeout=(CONNECT_TIMEOUT, 15))
    print(f"  baglanti kuruldu ({time.time() - started:.2f} sn)")
    goster(response, 200)

except requests.exceptions.SSLError as exc:
    raise SystemExit(f"  TLS hatasi: {exc!r}")

except requests.exceptions.ConnectionError as exc:
    raise SystemExit(
        f"  Baglanti kurulamadi: {exc!r}\n\n"
        "  - Adres dogru mu?\n"
        "  - VPN / guvenlik duvari engelliyor olabilir mi?\n"
        "  - Servis ayakta mi?"
    )

except requests.Timeout:
    raise SystemExit(
        f"  {CONNECT_TIMEOUT} sn icinde baglanti kurulamadi."
    )

except Exception as exc:
    print(f"  (kok yol cevap vermedi, normal olabilir: {exc!r})")


# ============================================================
# 3. Model listesi
# ============================================================

baslik("3. Model listesi (/models)")

try:
    response = session.get(f"{URL}/models", timeout=(CONNECT_TIMEOUT, 20))

    if response.status_code == 200:

        try:
            data = response.json()
            models = [
                m.get("id")
                for m in (data.get("data") or [])
                if isinstance(m, dict)
            ]

            if models:
                print(f"  {len(models)} model bulundu:")
                for m in models[:25]:
                    isaret = "  <-- .env'deki" if m == MODEL else ""
                    print(f"    {m}{isaret}")

                if MODEL not in models:
                    print()
                    print(f"  DIKKAT: '{MODEL}' listede YOK.")
                    print("          GLM_MODEL'i yukaridakilerden biri yap.")
            else:
                print("  liste bos ya da beklenmeyen format")
                goster(response, 300)

        except ValueError:
            print("  JSON degil:")
            goster(response, 300)

    else:
        print("  (endpoint yok ya da yetki gerekiyor - sorun olmayabilir)")
        goster(response, 300)

except Exception as exc:
    print(f"  atlandi: {exc!r}")


# ============================================================
# 4. Basit chat (JSON mode KAPALI)
# ============================================================

baslik("4. Basit chat cagrisi (response_format YOK)")

# max_tokens'i bilerek yuksek tutuyoruz: reasoning modellerinde
# dusuk deger content'i bos birakir ve yanlis teshise goturur.
payload = {
    "model": MODEL,
    "messages": [
        {"role": "user", "content": "Sadece 'merhaba' yaz."}
    ],
    "temperature": 0.0,
    "max_tokens": 512,
    "stream": False,
}

print("  gonderilen:")
print("   ", json.dumps(payload, ensure_ascii=False)[:200])
print()

basit_calisti = False

try:
    started = time.time()
    response = session.post(CHAT_URL, json=payload, timeout=TIMEOUT)
    print(f"  sure: {time.time() - started:.2f} sn")
    goster(response)

    if response.status_code == 200:
        try:
            data = response.json()
            choice = data["choices"][0]
            content = choice["message"].get("content") or ""
            finish = choice.get("finish_reason")
            usage = data.get("usage", {})
            detay = usage.get("completion_tokens_details", {})
            reasoning = choice["message"].get("reasoning_content") or ""

            print(f"  finish_reason    : {finish}")
            print(f"  completion_tokens: {usage.get('completion_tokens')}")
            print(f"  reasoning_tokens : {detay.get('reasoning_tokens', '-')}")
            print(f"  ICERIK           : {content!r}")

            if reasoning:
                print()
                print("  !! Bu bir REASONING modeli (reasoning_content dolu).")
                print("     max_tokens dusunme token'larini DA kapsiyor.")

            if content.strip():
                basit_calisti = True
            else:
                print()
                print("  -> content BOS. Butce dusunmeye gitti.")
                print("     GLM_MAX_TOKENS'i arttir ya da")
                print('     GLM_EXTRA_BODY={"thinking": {"type": "disabled"}}')

        except Exception as exc:
            print(f"  cevap ayristirilamadi: {exc!r}")

    elif response.status_code == 401:
        print("  -> GLM_API_KEY yanlis ya da eksik.")

    elif response.status_code == 404:
        print("  -> Yol yanlis. GLM_API_URL sonuna /v1 gerekiyor olabilir.")

    elif response.status_code in (400, 422):
        print("  -> Istek reddedildi. Model adi ya da alan adlari uyusmuyor olabilir.")

except requests.Timeout:
    print(f"  TIMEOUT ({READ_TIMEOUT} sn)")
    print("  -> GLM_READ_TIMEOUT degerini arttir.")

except Exception as exc:
    print(f"  HATA: {exc!r}")


# ============================================================
# 5. JSON mode
# ============================================================

baslik("5. JSON mode (response_format: json_object)")

payload_json = dict(payload)
payload_json["messages"] = [
    {"role": "user", "content": 'Sadece su JSON: {"ok": true}'}
]
payload_json["response_format"] = {"type": "json_object"}
payload_json["max_tokens"] = 1024

json_mode_calisti = False

try:
    response = session.post(CHAT_URL, json=payload_json, timeout=TIMEOUT)
    goster(response, 400)

    if response.status_code == 200:
        # HTTP 200 tek basina yetmez: reasoning modelinde
        # content bos gelebiliyor. Gercekten JSON geldi mi bak.
        from app import glm_client as _gc0      # noqa: E402

        icerik = (
            response.json()["choices"][0]["message"].get("content") or ""
        )

        if _gc0.extract_json(icerik) is not None:
            json_mode_calisti = True
            print("  -> JSON mode DESTEKLENIYOR (gecerli JSON dondu)")
        else:
            print("  -> HTTP 200 ama JSON ayiklanamadi")
            print(f"     content: {icerik[:120]!r}")
            print("     Model reddetmiyor ama JSON da uretmiyor;")
            print("     max_tokens yetersiz olabilir.")
    else:
        print("  -> JSON mode DESTEKLENMIYOR")
        print("     .env icine: GLM_JSON_MODE=false")

except Exception as exc:
    print(f"  HATA: {exc!r}")


# ============================================================
# 6. Gercek verifier prompt'u
# ============================================================

baslik("6. Gercek verifier prompt'u")

if not basit_calisti:
    print("  4. adim basarisiz oldugu icin atlandi.")

else:

    from app import verifier   # noqa: E402

    messages = verifier.build_verification_messages(
        query="Sözleşmenin feshi nasıl yapılır?",
        context=(
            "[KAYNAK 1]\n\nBelge: sozlesme.pdf\nSayfa: 12\n"
            "Bölüm: Madde 5\n\nİçerik:\nSözleşmenin feshi, "
            "taraflardan birinin yazılı bildirimi ile mümkündür."
        ),
        draft_answer="Sözleşmenin feshi yazılı bildirimle yapılır.",
        sources=[{
            "document": "sozlesme.pdf", "page": 12,
            "section": "Madde 5", "chunk_id": "c1",
            "rerank_score": 0.94,
        }],
    )

    payload_v = {
        "model": MODEL,
        "messages": messages,
        "temperature": 0.0,
        "max_tokens": int(os.getenv("GLM_MAX_TOKENS", "1024")),
        "stream": False,
    }

    if json_mode_calisti:
        payload_v["response_format"] = {"type": "json_object"}

    prompt_uzunluk = sum(len(m["content"]) for m in messages)
    print(f"  prompt uzunlugu: {prompt_uzunluk} karakter")

    try:
        started = time.time()
        response = session.post(CHAT_URL, json=payload_v, timeout=TIMEOUT)
        print(f"  sure: {time.time() - started:.2f} sn")

        if response.status_code != 200:
            goster(response)

        else:
            content = response.json()["choices"][0]["message"]["content"]

            print("  HAM CEVAP:")
            for line in (content or "").splitlines()[:20]:
                print(f"    {line}")

            from app import glm_client   # noqa: E402

            parsed = glm_client.extract_json(content)

            print()
            if parsed is None:
                print("  -> JSON AYIKLANAMADI  (verifier_status=invalid_json)")
                print("     Model duz metin donduruyor. Cozumler:")
                print("       - GLM_JSON_MODE=true dene")
                print("       - daha guclu bir model sec")
                print("       - GLM_MAX_TOKENS'i arttir (cevap kesilmis olabilir)")
            else:
                print(f"  -> JSON ayiklandi: {sorted(parsed)}")

                norm = verifier.normalize_verification(parsed)
                print(f"     verdict    : {norm['verdict']}")
                print(f"     grounded   : {norm['grounded']}")
                print(f"     confidence : {norm['confidence']}")
                print()
                print("  GLM KATMANI CALISIYOR.")

    except requests.Timeout:
        print(f"  TIMEOUT ({READ_TIMEOUT} sn)")
        print("  -> Verifier prompt'u uzun. GLM_READ_TIMEOUT arttir ya da")
        print("     GLM_MAX_CONTEXT_CHARS dusur.")

    except Exception as exc:
        print(f"  HATA: {exc!r}")



# ============================================================
# 7. GERCEK BOYUTTA context (as?l kritik test)
# ============================================================

baslik("7. Gercek boyutta context (uygulamadaki gibi)")

if not basit_calisti:
    print("  4. adim basarisiz oldugu icin atlandi.")

else:

    from app import verifier as _v   # noqa: E402

    max_ctx = int(os.getenv("MAX_CONTEXT_CHARS", "9000"))

    # Uygulamadaki en kotu durumu taklit et
    uzun_context = "\n\n".join(
        f"[KAYNAK {i}]\n\nBelge: hukuk_notlari.pdf\nSayfa: {i}\n"
        f"Bölüm: Madde {i}\n\nİçerik:\n" + ("Bu bir hukuk metni parçasıdır. " * 60)
        for i in range(1, 5)
    )[:max_ctx]

    uzun_taslak = (
        "Özel hukuk, iki tarafın iradelerinin serbest bırakıldığı alandır. "
        "Bu hukuk dalı, devletin egemenlik yetkisine dayanmayan kamu hukuku "
        "kurallarından farklı olarak gerçek ve tüzel kişilerin menfaatlerini "
        "korumaya odaklanır. " * 6
    )

    messages = _v.build_verification_messages(
        query="özel hukuk nedir",
        context=uzun_context,
        draft_answer=uzun_taslak,
        sources=[
            {"document": "hukuk_notlari.pdf", "page": i,
             "section": f"Madde {i}", "chunk_id": f"c{i}",
             "rerank_score": 0.9 - i * 0.1}
            for i in range(1, 6)
        ],
    )

    uzunluk = sum(len(m["content"]) for m in messages)
    print(f"  prompt uzunlugu: {uzunluk} karakter  (6. adim: 2583)")

    payload_u = {
        "model": MODEL,
        "messages": messages,
        "temperature": 0.0,
        "max_tokens": int(os.getenv("GLM_MAX_TOKENS", "4096")),
        "stream": False,
    }

    extra = os.getenv("GLM_EXTRA_BODY", "").strip()
    if extra:
        try:
            payload_u.update(json.loads(extra))
            print(f"  GLM_EXTRA_BODY uygulandi: {extra}")
        except ValueError:
            print(f"  GLM_EXTRA_BODY gecersiz JSON, atlandi")

    if json_mode_calisti:
        payload_u["response_format"] = {"type": "json_object"}

    print(f"  max_tokens: {payload_u['max_tokens']}")

    try:
        started = time.time()
        response = session.post(CHAT_URL, json=payload_u, timeout=TIMEOUT)
        sure = time.time() - started
        print(f"  sure: {sure:.2f} sn")

        if response.status_code != 200:
            goster(response)

        else:
            data = response.json()
            choice = data["choices"][0]
            msg = choice.get("message", {})
            finish = choice.get("finish_reason")
            usage = data.get("usage", {})
            detay = usage.get("completion_tokens_details", {})

            print(f"  finish_reason     : {finish}")
            print(f"  prompt_tokens     : {usage.get('prompt_tokens')}")
            print(f"  completion_tokens : {usage.get('completion_tokens')}")
            print(f"  reasoning_tokens  : {detay.get('reasoning_tokens', '-')}")
            print(f"  content uzunlugu  : {len(msg.get('content') or '')}")

            from app import glm_client as _g   # noqa: E402

            content = msg.get("content") or ""

            if finish == "length" and not content.strip():
                print()
                print("  -> KESILDI. Tum butce dusunmeye gitti.")
                print(f"     GLM_MAX_TOKENS={payload_u['max_tokens']} yetmiyor.")
                print("     Cozum A: GLM_MAX_TOKENS=8192")
                print('     Cozum B: GLM_EXTRA_BODY={"thinking": {"type": "disabled"}}')
                print("     Cozum C: MAX_CONTEXT_CHARS / MAX_PARENTS dusur")

            elif _g.extract_json(content) is None:
                print()
                print("  -> JSON ayiklanamadi. Ham cevap:")
                for line in content.splitlines()[:12]:
                    print(f"     {line}")

            else:
                norm = _v.normalize_verification(_g.extract_json(content))
                print()
                print(f"  -> verdict={norm['verdict']} "
                      f"confidence={norm['confidence']}")
                print()
                print("  GERCEK BOYUTTA DA CALISIYOR.")

                onerilen = (usage.get("completion_tokens") or 0)
                if onerilen:
                    print(f"     Kullanilan: {onerilen} token. "
                          f"GLM_MAX_TOKENS >= {int(onerilen * 1.6)} tut.")

    except requests.Timeout:
        print(f"  TIMEOUT ({READ_TIMEOUT} sn)")
        print("  -> GLM_READ_TIMEOUT arttir ya da MAX_CONTEXT_CHARS dusur.")

    except Exception as exc:
        print(f"  HATA: {exc!r}")



# ============================================================
# 8. Dusunme kapatilabiliyor mu
# ============================================================
# Judge isi icin reasoning gereksiz: model zaten yapisal bir
# karar veriyor. Kapatilabiliyorsa hem gecikme hem maliyet
# ciddi olcude duser ve "kesildi" riski tamamen biter.

baslik("8. Dusunme kapatilabiliyor mu (GLM_EXTRA_BODY adaylari)")

if not basit_calisti:
    print("  4. adim basarisiz oldugu icin atlandi.")

else:

    ADAYLAR = [
        ("{}", {}),
        ('{"thinking": {"type": "disabled"}}',
         {"thinking": {"type": "disabled"}}),
        ('{"enable_thinking": false}',
         {"enable_thinking": False}),
        ('{"chat_template_kwargs": {"enable_thinking": false}}',
         {"chat_template_kwargs": {"enable_thinking": False}}),
        ('{"reasoning_effort": "none"}',
         {"reasoning_effort": "none"}),
        ('{"reasoning": {"enabled": false}}',
         {"reasoning": {"enabled": False}}),
    ]

    print(f"  {'AYAR':52} {'HTTP':>5} {'RSN':>6} {'SURE':>6}")
    print("  " + "-" * 72)

    calisanlar = []

    for etiket, ek in ADAYLAR:

        deneme = {
            "model": MODEL,
            "messages": [
                {"role": "user", "content": 'Sadece su JSON: {"ok": true}'}
            ],
            "temperature": 0.0,
            "max_tokens": 512,
            "stream": False,
        }
        deneme.update(ek)

        try:
            started = time.time()
            r = session.post(CHAT_URL, json=deneme, timeout=(CONNECT_TIMEOUT, 60))
            sure = time.time() - started

            if r.status_code != 200:
                print(f"  {etiket:52} {r.status_code:>5} {'-':>6} {sure:>5.1f}s")
                continue

            d = r.json()
            ch = d["choices"][0]
            msg = ch.get("message", {})
            usage = d.get("usage", {})
            detay = usage.get("completion_tokens_details", {})

            rsn = detay.get("reasoning_tokens")

            if rsn is None:
                rsn = len(msg.get("reasoning_content") or "") and "?" or 0

            icerik = msg.get("content") or ""

            print(f"  {etiket:52} {200:>5} {str(rsn):>6} {sure:>5.1f}s")

            if ek and isinstance(rsn, int) and rsn == 0 and icerik.strip():
                calisanlar.append((etiket, sure))

        except Exception as exc:
            print(f"  {etiket:52} {'HATA':>5} {'-':>6}   {exc!r}"[:100])

    print()

    if calisanlar:
        en_iyi = min(calisanlar, key=lambda x: x[1])
        print("  DUSUNME KAPATILABILIYOR. .env icine ekle:")
        print()
        print(f"    GLM_EXTRA_BODY={en_iyi[0]}")
        print()
        print("  Bu ayarla judge cagrilari hem hizlanir hem")
        print("  'kesildi' hatasi imkansiz hale gelir.")
    else:
        print("  Hicbir aday reasoning'i sifirlamadi.")
        print("  GLM_EXTRA_BODY bos kalsin; GLM_MAX_TOKENS=4096 yeterli.")


print()
print("=" * 74)
print("Bu ciktinin tamamini paylasabilirsin - API key yer almiyor.")
print("=" * 74)
