"""
rag-system kurulum kontrolu.

Kullanim:

    python check_setup.py            # hizli kontroller (model yuklemez)
    python check_setup.py --embed    # embedding modelini de yukleyip boyut kontrol eder
    python check_setup.py --chat     # ucdan uca tek soru sorar (yavas)

Her adim sirayla kontrol edilir. Bir adim kirmizi donerse
altindaki "YAPILACAK" satirini uygula ve tekrar calistir.
"""

import os
import sys
import time

from dotenv import load_dotenv


load_dotenv()


OK = "  [OK]  "
FAIL = "  [HATA]"
WARN = "  [UYARI]"

failures = []


def step(number, title):
    print()
    print("=" * 70)
    print(f"{number}. {title}")
    print("=" * 70)


def fail(message, todo):
    print(FAIL, message)
    print("   YAPILACAK:", todo)
    failures.append((message, todo))


# ============================================================
# 1. .env
# ============================================================

step(1, ".env konfigurasyonu")

REQUIRED = [
    "HF_TOKEN",
    "OPENSEARCH_HOST",
    "OPENSEARCH_PORT",
    "OPENSEARCH_INDEX",
    "T1_API_URL",
    "T1_API_KEY",
    "RERANKER_URL",
    "MURSIT_MODEL",
    "MURSIT_DIMENSION",
]

missing = [key for key in REQUIRED if not os.getenv(key)]

if missing:
    fail(
        f".env icinde eksik anahtar: {', '.join(missing)}",
        ".env.example ile karsilastirip eksikleri ekle.",
    )
else:
    print(OK, "Zorunlu anahtarlarin hepsi var.")


T1_API_URL = os.getenv("T1_API_URL", "").rstrip("/")
T1_API_KEY = os.getenv("T1_API_KEY", "")
RERANKER_URL = os.getenv("RERANKER_URL", "").rstrip("/")
OPENSEARCH_INDEX = os.getenv("OPENSEARCH_INDEX", "rag_documents")

DIMENSION = int(os.getenv("MURSIT_DIMENSION", "1024"))


if "trycloudflare.com" in T1_API_URL:
    fail(
        "T1_API_URL hala Cloudflare adresi.",
        "Kaggle notebook'undaki '15. rag-system/.env ciktisi' "
        "hucresinin verdigi ngrok URL'ini yaz.",
    )

if T1_API_URL.endswith("/v1") or "/chat/completions" in T1_API_URL:
    fail(
        "T1_API_URL sonunda /v1/... olmamali.",
        "Sadece kok adresi yaz: https://<domain>.ngrok-free.dev",
    )

if RERANKER_URL and not RERANKER_URL.endswith("/rerank"):
    fail(
        "RERANKER_URL /rerank ile bitmiyor.",
        f"Sunu yaz: {T1_API_URL}/rerank",
    )

if os.getenv("RERANKER_API_KEY") and os.getenv("RERANKER_API_KEY") != T1_API_KEY:
    print(WARN, "RERANKER_API_KEY, T1_API_KEY'den farkli. Kaggle tarafi ikisini de ayni bekliyor.")

print("       T1_API_URL   :", T1_API_URL or "(bos)")
print("       RERANKER_URL :", RERANKER_URL or "(bos)")


# ============================================================
# 2. OpenSearch
# ============================================================

step(2, "OpenSearch baglantisi ve index")

index_ready = False

try:
    from app.opensearch.client import get_client

    client = get_client()

    info = client.info()

    print(OK, "Baglandi:", info["version"]["distribution"], info["version"]["number"])

    if not client.indices.exists(index=OPENSEARCH_INDEX):

        fail(
            f"'{OPENSEARCH_INDEX}' index'i yok.",
            "python -m app.create_index",
        )

    else:

        mapping = client.indices.get_mapping(index=OPENSEARCH_INDEX)

        props = (
            mapping[OPENSEARCH_INDEX]["mappings"]
            .get("properties", {})
        )

        embedding = props.get("embedding", {})

        actual_dim = embedding.get("dimension")
        method = embedding.get("method", {})
        space = method.get("space_type")

        print("       dimension  :", actual_dim)
        print("       space_type :", space or "(yok -> varsayilan l2)")

        if actual_dim != DIMENSION:
            fail(
                f"Index dimension {actual_dim}, .env MURSIT_DIMENSION {DIMENSION}.",
                "python -m app.create_index --force  (sonra belgeleri tekrar yukle)",
            )

        elif space != "cosinesimil":
            fail(
                "Index eski mapping ile olusturulmus (space_type cosinesimil degil).",
                "python -m app.create_index --force  (sonra belgeleri tekrar yukle)",
            )

        else:
            index_ready = True

            count = client.count(index=OPENSEARCH_INDEX)["count"]

            print(OK, f"Mapping guncel. Index'te {count} chunk var.")

            if count == 0:
                print(WARN, "Index bos. Once belge yuklemelisin.")

except Exception as exc:

    fail(
        f"OpenSearch'e baglanilamadi: {exc!r}",
        "docker compose up -d   (sonra ~30 sn bekle)",
    )


# ============================================================
# 3. Kaggle T1 tunnel
# ============================================================

step(3, "Kaggle T1 tunnel (/health)")

import requests

session = requests.Session()
session.headers.update({
    "User-Agent": "rag-system/1.0",
    "ngrok-skip-browser-warning": "true",
    "Content-Type": "application/json",
})

t1_ready = False

if not T1_API_URL:
    fail("T1_API_URL bos.", ".env icine ngrok URL'ini yaz.")

else:
    try:
        response = session.get(f"{T1_API_URL}/health", timeout=30)

        if response.status_code == 200:
            data = response.json()
            print(OK, "Tunnel ayakta:", data)

            if data.get("busy"):
                print(WARN, "Su an bir generation calisiyor (busy=true).")

            t1_ready = True

        elif response.status_code == 404:
            fail(
                "404 - ngrok tuneli kapali (ERR_NGROK_3200).",
                "Kaggle notebook'unda tunnel hucresini tekrar calistir.",
            )

        else:
            fail(
                f"HTTP {response.status_code}: {response.text[:200]}",
                "Kaggle notebook'undaki server hucresini kontrol et.",
            )

    except Exception as exc:
        fail(
            f"Tunnel'a ulasilamadi: {exc!r}",
            "Kaggle session'i hala acik mi kontrol et.",
        )


# ============================================================
# 4. API key
# ============================================================

step(4, "T1 API key dogrulamasi")

if t1_ready:

    try:
        response = session.post(
            f"{T1_API_URL}/v1/chat/completions",
            headers={"Authorization": f"Bearer {T1_API_KEY}"},
            json={
                "messages": [{"role": "user", "content": "test"}],
                "max_tokens": 1,
                "stream": False,
            },
            timeout=180,
        )

        if response.status_code == 401:
            fail(
                "401 - API key uyusmuyor.",
                "Kaggle'daki T1_API_KEY ile .env'deki T1_API_KEY ayni olmali.",
            )

        elif response.status_code == 200:
            print(OK, "Key dogru, model cevap veriyor.")

        else:
            fail(
                f"HTTP {response.status_code}: {response.text[:200]}",
                "Notebook loglarina bak.",
            )

    except Exception as exc:
        fail(f"Istek basarisiz: {exc!r}", "Notebook'ta server hucresi calisiyor mu?")

else:
    print("       (3. adim gecilemedi, atlaniyor)")


# ============================================================
# 5. Reranker
# ============================================================

step(5, "Reranker (/rerank)")

if t1_ready and RERANKER_URL:

    try:
        response = session.post(
            RERANKER_URL,
            headers={
                "Authorization": f"Bearer {os.getenv('RERANKER_API_KEY', T1_API_KEY)}"
            },
            json={
                "query": "test sorusu",
                "documents": ["alakasiz metin", "test sorusu ile ilgili metin"],
                "top_k": 1,
            },
            timeout=120,
        )

        if response.status_code == 200:
            result = response.json()
            print(OK, "Reranker calisiyor. En iyi sonuc:", result["results"][0]["text"][:50])

        elif response.status_code == 401:
            fail(
                "401 - reranker key uyusmuyor.",
                "RERANKER_API_KEY = T1_API_KEY olmali.",
            )

        elif response.status_code == 502:
            fail(
                "502 - Kaggle'daki reranker (:8001) ayakta degil.",
                "Notebook'ta '7. Reranker'i baslat' hucresini tekrar calistir.",
            )

        else:
            fail(
                f"HTTP {response.status_code}: {response.text[:200]}",
                "Notebook'taki reranker.log ciktisina bak.",
            )

    except Exception as exc:
        fail(f"Reranker istegi basarisiz: {exc!r}", "Tunnel ve reranker hucresini kontrol et.")

else:
    print("       (onceki adim gecilemedi, atlaniyor)")


# ============================================================
# 6. Embedding modeli (opsiyonel)
# ============================================================

if "--embed" in sys.argv or "--chat" in sys.argv:

    step(6, "Embedding modeli (Mursit)")

    try:
        from app.embeddings.mursit import get_mursit

        started = time.time()
        model = get_mursit()

        actual = model.dimension()

        print(OK, f"Model yuklendi ({time.time() - started:.0f} sn), boyut: {actual}")

        if actual != DIMENSION:
            fail(
                f"Model boyutu {actual}, index mapping {DIMENSION}.",
                f"MURSIT_DIMENSION={actual} yap ve "
                "python -m app.create_index --force calistir.",
            )

    except Exception as exc:
        fail(f"Embedding modeli yuklenemedi: {exc!r}", "HF_TOKEN ve GPU durumunu kontrol et.")

else:
    step(6, "Embedding modeli")
    print("       Atlandi. Kontrol etmek icin: python check_setup.py --embed")


# ============================================================
# 7. Uctan uca (opsiyonel)
# ============================================================

if "--chat" in sys.argv:

    step(7, "Uctan uca chat testi")

    if not index_ready:
        print("       Index hazir degil, atlaniyor.")

    else:
        try:
            from app.retrieval import retrieve
            from app.t1_client_streaming import chat_with_t1

            question = "Belgelerde ne anlatiliyor?"

            started = time.time()
            result = retrieve(query=question, top_k=5)

            print(
                f"       Retrieval: {len(result['children'])} child, "
                f"{len(result['parents'])} parent ({time.time() - started:.1f} sn)"
            )

            if not result["parents"]:
                print(WARN, "Hic parent bulunamadi. Index'te belge var mi?")

            else:
                started = time.time()

                answer = chat_with_t1(
                    messages=[
                        {"role": "system", "content": "Turkce cevap ver."},
                        {"role": "user", "content": question},
                    ],
                    temperature=0.2,
                )

                print(OK, f"T1 cevapladi ({time.time() - started:.1f} sn)")
                print()
                print(answer["content"][:400])

        except Exception as exc:
            fail(f"Uctan uca test basarisiz: {exc!r}", "Yukaridaki adimlari kontrol et.")

else:
    step(7, "Uctan uca chat testi")
    print("       Atlandi. Calistirmak icin: python check_setup.py --chat")


# ============================================================
# OZET
# ============================================================

print()
print("=" * 70)

if failures:
    print(f"{len(failures)} SORUN VAR - sirayla coz:")
    print("=" * 70)

    for index, (message, todo) in enumerate(failures, start=1):
        print(f"{index}. {message}")
        print(f"   -> {todo}")

    sys.exit(1)

else:
    print("HER SEY HAZIR.")
    print("=" * 70)
    print()
    print("Sunucuyu baslat:")
    print("  uvicorn app.main:app --reload --port 8080")
    print()
    print("Sonra tarayicida ac:")
    print("  http://127.0.0.1:8080")
