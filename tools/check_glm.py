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

payload = {
    "model": MODEL,
    "messages": [
        {"role": "user", "content": "Sadece 'merhaba' yaz."}
    ],
    "temperature": 0.0,
    "max_tokens": 32,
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
            content = response.json()["choices"][0]["message"]["content"]
            print(f"  ICERIK: {content!r}")
            basit_calisti = True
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

json_mode_calisti = False

try:
    response = session.post(CHAT_URL, json=payload_json, timeout=TIMEOUT)
    goster(response, 400)

    if response.status_code == 200:
        json_mode_calisti = True
        print("  -> JSON mode DESTEKLENIYOR")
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


print()
print("=" * 74)
print("Bu ciktinin tamamini paylasabilirsin - API key yer almiyor.")
print("=" * 74)
