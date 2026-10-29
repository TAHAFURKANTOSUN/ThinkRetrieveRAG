"""
T1 ve reranker istemci testleri (ag gerekmez).

    python -m tests.test_clients

Ikisi de ngrok tuneli uzerinden Kaggle'a gidiyor; tunel kopmasi,
404 (tunel kapali), 401 (anahtar) ve kesik stream gercek hayatta
sik. Bu takim requests.Session'i sahtesiyle degistirip o
durumlari tek tek uretiyor.

Kapsam:
    1. clean_response: <think> bloklari
    2. _iter_sse: keep-alive, bozuk JSON, [DONE]
    3. chat_with_t1 (stream): birlestirme, hata olayi, bos cevap
    4. chat_with_t1: retry (502/404), retry yok (401), tunel kopmasi
    5. chat_with_t1: kismi cevap koruma (>=200 / <200 karakter)
    6. chat_with_t1 (blocking): beklenmeyen govde
    7. stream_chat_with_t1: delta/done, kesik akis, hic token yok
    8. _explain: ngrok ipuclari
    9. rerank: yapilandirma yok, siralama, gecersiz indeks
   10. rerank: 401/404/timeout/bozuk JSON/bos sonuc -> geri dusum
   11. last_status thread-local
"""

import json
import os
import sys
import threading


BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if BASE not in sys.path:
    sys.path.insert(0, BASE)


import requests                          # noqa: E402

from app import t1_client_streaming as t1   # noqa: E402
from app import reranker_client as rr        # noqa: E402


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
    print("=" * 70)
    print(text)
    print("=" * 70)


def raises(fn, exc_type):
    try:
        fn()
    except exc_type as exc:
        return exc
    except Exception as exc:  # noqa: BLE001
        return AssertionError(f"yanlis tur: {exc!r}")
    return None


# ------------------------------------------------------------
# Sahte HTTP katmani
# ------------------------------------------------------------

class FakeResponse:

    def __init__(self, status=200, lines=None, body=None, text="",
                 break_after=None, exc=None):
        self.status_code = status
        self._lines = lines or []
        self._body = body
        self.text = text if text else (
            json.dumps(body) if body is not None else "")
        self.encoding = None
        # break_after satirdan sonra exc firlat (tunel kopmasi)
        self._break_after = break_after
        self._exc = exc or requests.exceptions.ChunkedEncodingError("kopma")

    def iter_lines(self, decode_unicode=False):
        for i, line in enumerate(self._lines):
            if self._break_after is not None and i >= self._break_after:
                raise self._exc
            yield line
        if self._break_after is not None and self._break_after >= len(self._lines):
            raise self._exc

    def json(self):
        if self._body is None:
            raise ValueError("JSON yok")
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.exceptions.HTTPError(f"HTTP {self.status_code}")

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeSession:
    """Siradaki cevabi (ya da exception'i) dondurur, istekleri kaydeder."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def post(self, url, **kwargs):
        self.calls.append({"url": url, **kwargs})
        item = self.script.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item


def sse(*pieces, finish="stop", extra=None):
    lines = [": keep-alive"]
    for p in pieces:
        lines.append("data: " + json.dumps(
            {"choices": [{"delta": {"content": p}}]}))
    lines.append("data: " + json.dumps(
        {"choices": [{"delta": {}, "finish_reason": finish}]}))
    lines.extend(extra or [])
    lines.append("data: [DONE]")
    return lines


# Retry beklemeleri testleri yavaslatmasin
t1.time.sleep = lambda s: None
t1.T1_API_URL = "http://t1.test"
t1.T1_API_KEY = "gizli"
t1.T1_RETRIES = 2


def use(script, module=t1):
    s = FakeSession(script)
    module._session = s
    return s


MSG = [{"role": "user", "content": "Fesih nasil yapilir?"}]


# ============================================================
title("1. clean_response")
# ============================================================

check("think blogu silinir",
      t1.clean_response("<think>dusunce</think>Cevap.") == "Cevap.")
check("cok satirli think",
      t1.clean_response("<think>a\nb\n</think>\n  Cevap  ") == "Cevap")
check("kapanmamis think (max_tokens) silinir",
      t1.clean_response("<think>yarida kaldi...") == "")
check("think yoksa metin aynen (kirpilmis)",
      t1.clean_response("  Sadece cevap. ") == "Sadece cevap.")
check("iki think blogu",
      t1.clean_response("<think>1</think>A<think>2</think>B") == "AB")


# ============================================================
title("2. _iter_sse")
# ============================================================

r = FakeResponse(lines=[
    "", ": ping", "event: x", "data: {bozuk", 'data: {"a": 1}',
    "data: [DONE]", 'data: {"b": 2}',
])
olaylar = list(t1._iter_sse(r))
check("yalniz gecerli data satirlari", olaylar == [{"a": 1}], olaylar)
check("encoding utf-8'e sabitlenir", r.encoding == "utf-8")


# ============================================================
title("3. chat_with_t1 - stream")
# ============================================================

s = use([FakeResponse(lines=sse("Fesih ", "yazili ", "yapilir."))])
res = t1.chat_with_t1(MSG, stream=True)
check("parcalar birlesir", res["content"] == "Fesih yazili yapilir.", res)
check("finish_reason okunur", res["finish_reason"] == "stop")
check("first_token_seconds sayi", isinstance(res["first_token_seconds"], float))
check("raw anahtari var", res.get("raw") == {})
check("URL /v1/chat/completions", s.calls[0]["url"] == "http://t1.test/v1/chat/completions")
check("Authorization basligi", s.calls[0]["headers"].get("Authorization") == "Bearer gizli")
check("payload stream=True", s.calls[0]["json"]["stream"] is True)
check("payload model/thinking",
      s.calls[0]["json"]["model"] == t1.T1_MODEL
      and s.calls[0]["json"]["thinking"] is t1.T1_THINKING)
check("max_tokens varsayilan", s.calls[0]["json"]["max_tokens"] == t1.T1_MAX_TOKENS)

s = use([FakeResponse(lines=sse("x"))])
t1.chat_with_t1(MSG, stream=True, max_tokens=42, temperature=0.7)
check("max_tokens/temperature gecer",
      s.calls[0]["json"]["max_tokens"] == 42
      and s.calls[0]["json"]["temperature"] == 0.7)

use([FakeResponse(lines=sse("<think>uzun dusunce</think>", "Cevap"))])
check("stream cevabinda think temizlenir",
      t1.chat_with_t1(MSG, stream=True)["content"] == "Cevap")

use([FakeResponse(lines=['data: {"error": "CUDA OOM"}'])])
e = raises(lambda: t1.chat_with_t1(MSG, stream=True), t1.T1Error)
check("inference hata olayi -> T1Error (retry yok)",
      isinstance(e, t1.T1Error) and "CUDA OOM" in str(e), e)

use([FakeResponse(lines=sse()), FakeResponse(lines=sse()), FakeResponse(lines=sse())])
e = raises(lambda: t1.chat_with_t1(MSG, stream=True), t1.T1Error)
check("bos cevap -> T1Error", isinstance(e, t1.T1Error) and "bos" in str(e), e)

use([FakeResponse(lines=sse("<think>sadece dusunce</think>"))])
e = raises(lambda: t1.chat_with_t1(MSG, stream=True), t1.T1Error)
check("sadece think -> anlamli hata",
      isinstance(e, t1.T1Error) and "think" in str(e), e)

saved = t1.T1_API_URL
t1.T1_API_URL = ""
e = raises(lambda: t1.chat_with_t1(MSG), t1.T1Error)
check("T1_API_URL yok -> T1Error", isinstance(e, t1.T1Error))
e = raises(lambda: list(t1.stream_chat_with_t1(MSG)), t1.T1Error)
check("T1_API_URL yok (generator) -> T1Error", isinstance(e, t1.T1Error))
t1.T1_API_URL = saved


# ============================================================
title("4. chat_with_t1 - retry")
# ============================================================

s = use([FakeResponse(status=502, text="bad gateway"),
         FakeResponse(lines=sse("Tamam"))])
res = t1.chat_with_t1(MSG, stream=True)
check("502 sonrasi tekrar dener ve basarir",
      res["content"] == "Tamam" and len(s.calls) == 2)

s = use([FakeResponse(status=404, text="ERR_NGROK_3200"),
         FakeResponse(status=404, text="ERR_NGROK_3200"),
         FakeResponse(status=404, text="ERR_NGROK_3200")])
e = raises(lambda: t1.chat_with_t1(MSG, stream=True), t1.T1Error)
check("404 (tunel kapali) T1_RETRIES+1 kez denenir", len(s.calls) == 3, len(s.calls))
check("404 mesajinda ngrok ipucu",
      isinstance(e, t1.T1Error) and "ERR_NGROK_3200" in str(e)
      and "ngrok hata kodu" in str(e), e)

s = use([FakeResponse(status=401, text="unauthorized"),
         FakeResponse(lines=sse("asla"))])
e = raises(lambda: t1.chat_with_t1(MSG, stream=True), t1.T1Error)
check("401 tekrar denenmez", len(s.calls) == 1, len(s.calls))
check("401 mesaji anahtari isaret eder",
      isinstance(e, t1.T1Error) and "T1_API_KEY" in str(e), e)

s = use([requests.exceptions.ConnectionError("dns"),
         FakeResponse(lines=sse("Geldi"))])
res = t1.chat_with_t1(MSG, stream=True)
check("baglanti hatasi sonrasi tekrar", res["content"] == "Geldi" and len(s.calls) == 2)

s = use([requests.exceptions.ReadTimeout("t")] * 3)
e = raises(lambda: t1.chat_with_t1(MSG, stream=True), t1.T1Error)
check("tum denemeler timeout -> T1Error",
      isinstance(e, t1.T1Error) and "Tunnel" in str(e) and len(s.calls) == 3, e)


# ============================================================
title("5. chat_with_t1 - kismi cevap")
# ============================================================

uzun = "Fesih bildirimi yazili yapilmalidir. " * 8          # ~300 karakter
s = use([FakeResponse(lines=sse(uzun, "devami")[:3], break_after=2)])
res = t1.chat_with_t1(MSG, stream=True)
check(">=200 karakter kismi cevap korunur",
      res.get("truncated") is True and res["content"] == uzun.strip(), res)
check("kismi cevapta yeniden deneme yok", len(s.calls) == 1)
check("kismi cevap finish_reason=length", res["finish_reason"] == "length")

s = use([FakeResponse(lines=sse("kisa")[:2], break_after=2),
         FakeResponse(lines=sse("Tam cevap"))])
res = t1.chat_with_t1(MSG, stream=True)
check("<200 karakter kismi cevap atilir, tekrar denenir",
      res["content"] == "Tam cevap" and len(s.calls) == 2, res)

s = use([FakeResponse(lines=sse("kisa")[:2], break_after=2)] * 3)
e = raises(lambda: t1.chat_with_t1(MSG, stream=True), t1.T1Error)
check("hep kisa kesik -> T1Error (Interrupted degil)",
      isinstance(e, t1.T1Error)
      and not isinstance(e, t1.T1StreamInterrupted), repr(e))


# ============================================================
title("6. chat_with_t1 - blocking")
# ============================================================

s = use([FakeResponse(body={"choices": [{
    "message": {"content": "<think>x</think>Blok cevap"},
    "finish_reason": "stop"}]})])
res = t1.chat_with_t1(MSG, stream=False)
check("blocking cevap + think temizligi", res["content"] == "Blok cevap", res)
check("blocking raw govdeyi tasir", "choices" in res["raw"])
check("blocking payload stream=False", s.calls[0]["json"]["stream"] is False)

use([FakeResponse(body={"beklenmeyen": True})])
e = raises(lambda: t1.chat_with_t1(MSG, stream=False), t1.T1Error)
check("beklenmeyen govde -> T1Error",
      isinstance(e, t1.T1Error) and "beklenmeyen" in str(e), e)

use([FakeResponse(body={"choices": []})])
e = raises(lambda: t1.chat_with_t1(MSG, stream=False), t1.T1Error)
check("bos choices -> T1Error", isinstance(e, t1.T1Error), e)


# ============================================================
title("7. stream_chat_with_t1")
# ============================================================

use([FakeResponse(lines=sse("Bir ", "iki"))])
olaylar = list(t1.stream_chat_with_t1(MSG))
deltalar = [v for k, v in olaylar if k == "delta"]
check("delta olaylari sirayla", deltalar == ["Bir ", "iki"], olaylar)
check("son olay done", olaylar[-1][0] == "done")
meta = olaylar[-1][1]
check("done meta finish_reason", meta["finish_reason"] == "stop", meta)
check("tam akista truncated yok", "truncated" not in meta)

use([FakeResponse(lines=sse("Okunan ", "metin", finish=None)[:3], break_after=3)])
olaylar = list(t1.stream_chat_with_t1(MSG))
meta = olaylar[-1][1]
check("kesik akis hata degil, done doner", olaylar[-1][0] == "done", olaylar)
check("kesik akis truncated + interrupted",
      meta.get("truncated") is True and meta.get("interrupted"), meta)
check("kesik akis finish_reason=interrupted",
      meta["finish_reason"] == "interrupted", meta)
check("kesik akista okunan metin korunur",
      "".join(v for k, v in olaylar if k == "delta") == "Okunan metin")

s = use([FakeResponse(lines=[": ping"], break_after=1)] * 3)
e = raises(lambda: list(t1.stream_chat_with_t1(MSG)), t1.T1Error)
check("hic token yokken kopma -> T1Error",
      isinstance(e, t1.T1Error) and "Tunnel" in str(e), e)
check("hic token yokken kopma tekrar denenir", len(s.calls) == 3, len(s.calls))

s = use([FakeResponse(lines=[": ping"], break_after=1),
         FakeResponse(lines=sse("Ikinci ", "deneme"))])
olaylar = list(t1.stream_chat_with_t1(MSG))
check("ilk token oncesi kopma -> yeniden dene, akis tamamlanir",
      "".join(v for k, v in olaylar if k == "delta") == "Ikinci deneme"
      and len(s.calls) == 2, olaylar)

use([FakeResponse(lines=sse())])
e = raises(lambda: list(t1.stream_chat_with_t1(MSG)), t1.T1Error)
check("bos akis -> T1Error", isinstance(e, t1.T1Error) and "bos" in str(e), e)

s = use([FakeResponse(status=503, text="busy")] * 3)
e = raises(lambda: list(t1.stream_chat_with_t1(MSG)), t1.T1Error)
check("503 -> T1Error (OOM ipucu)",
      isinstance(e, t1.T1Error) and "OOM" in str(e), e)
check("503 T1_RETRIES+1 kez denenir", len(s.calls) == 3, len(s.calls))

s = use([FakeResponse(status=404, text="ERR_NGROK_3200"),
         FakeResponse(status=502, text="bad gateway"),
         FakeResponse(lines=sse("Tunel ", "geldi"))])
olaylar = list(t1.stream_chat_with_t1(MSG))
check("akista 404/502 sonrasi yeniden dene",
      "".join(v for k, v in olaylar if k == "delta") == "Tunel geldi"
      and len(s.calls) == 3, olaylar)

s = use([FakeResponse(status=401, text="unauthorized"),
         FakeResponse(lines=sse("asla"))])
e = raises(lambda: list(t1.stream_chat_with_t1(MSG)), t1.T1Error)
check("akista 401 tekrar denenmez",
      isinstance(e, t1.T1Error) and len(s.calls) == 1, (e, len(s.calls)))

s = use([requests.exceptions.ConnectTimeout("connect"),
         FakeResponse(lines=sse("Baglandi"))])
olaylar = list(t1.stream_chat_with_t1(MSG))
check("akista baglanti zaman asimi -> yeniden dene",
      olaylar[0] == ("delta", "Baglandi") and len(s.calls) == 2, olaylar)

use([requests.exceptions.ConnectTimeout("connect")] * 3)
e = raises(lambda: list(t1.stream_chat_with_t1(MSG)), t1.T1Error)
check("akista baglanti hatasi ham requests hatasi degil, T1Error",
      isinstance(e, t1.T1Error) and "Tunnel" in str(e), repr(e))

s = use([FakeResponse(lines=sse("Okunan ", "metin", finish=None)[:3], break_after=3),
         FakeResponse(lines=sse("tekrar"))])
olaylar = list(t1.stream_chat_with_t1(MSG))
check("token geldikten sonra kopma tekrar denenmez",
      len(s.calls) == 1 and olaylar[-1][1].get("truncated") is True, olaylar)

use([FakeResponse(lines=['data: {"error": "boom"}'])])
e = raises(lambda: list(t1.stream_chat_with_t1(MSG)), t1.T1Error)
check("akista hata olayi -> T1Error", isinstance(e, t1.T1Error) and "boom" in str(e), e)


# ============================================================
title("8. _explain")
# ============================================================

for kod, parca in [(401, "T1_API_KEY"), (402, "kota"), (429, "rate"),
                   (502, "uvicorn"), (504, "Upstream")]:
    m = t1._explain(FakeResponse(status=kod, text="x"))
    check(f"HTTP {kod} ipucu", f"HTTP {kod}" in m and parca in m, m)

m = t1._explain(FakeResponse(status=418, text="a\nb" * 500))
check("bilinmeyen kod + govde 400 karaktere kirpilir",
      m.startswith("HTTP 418") and "\n" not in m and len(m) < 500, len(m))


# ============================================================
title("9. rerank - temel")
# ============================================================

HITS = [{"_id": f"c{i}", "_score": 1.0 - i / 10,
         "_source": {"text": f"metin {i}"}} for i in range(4)]

rr.RERANKER_API_KEY = "rk"

rr.RERANKER_URL = ""
out = rr.rerank("soru", HITS, top_k=2)
check("URL yok -> ilk top_k, sira korunur",
      [h["_id"] for h in out] == ["c0", "c1"])
check("URL yok -> ok False / not_configured",
      rr.last_status["ok"] is False
      and rr.last_status["reason"] == "not_configured")

rr.RERANKER_URL = "http://rr.test/rerank"

out = rr.rerank("soru", [], top_k=3)
check("bos hits -> [] ve ok True", out == [] and rr.last_status["ok"] is True)

s = use([FakeResponse(body={"results": [
    {"index": 2, "score": 0.9}, {"index": 0, "score": 0.5}]})], rr)
out = rr.rerank("soru", HITS, top_k=2)
check("rerank sirasi uygulanir", [h["_id"] for h in out] == ["c2", "c0"], out)
check("_rerank_score yazilir", out[0]["_rerank_score"] == 0.9)
check("orijinal hit degistirilmez", "_rerank_score" not in HITS[2])
check("istek govdesi query/documents/top_k",
      s.calls[0]["json"] == {"query": "soru",
                             "documents": [f"metin {i}" for i in range(4)],
                             "top_k": 2}, s.calls[0]["json"])
check("rerank Authorization", s.calls[0]["headers"].get("Authorization") == "Bearer rk")
check("basari -> ok True, elapsed dolu",
      rr.last_status["ok"] is True and rr.last_status["elapsed"] is not None)

use([FakeResponse(body={"results": [
    {"index": 9, "score": 1.0}, {"index": -1, "score": 1.0},
    {"index": "1", "score": 1.0}, {"score": 1.0},
    {"index": 3, "score": 0.2}]})], rr)
out = rr.rerank("soru", HITS, top_k=4)
check("gecersiz indeksler atlanir", [h["_id"] for h in out] == ["c3"], out)

eksik = [{"_id": "x", "_source": {}}]
s = use([FakeResponse(body={"results": [{"index": 0, "score": 0.1}]})], rr)
rr.rerank("soru", eksik)
check("text alani yoksa bos belge gonderilir", s.calls[0]["json"]["documents"] == [""])


# ============================================================
title("10. rerank - geri dusum")
# ============================================================

senaryolar = [
    ("401", FakeResponse(status=401), "401"),
    ("404", FakeResponse(status=404), "404"),
    ("500", FakeResponse(status=500), "HTTP 500"),
    ("timeout", requests.exceptions.ReadTimeout("zaman asimi"), "ReadTimeout"),
    ("bozuk JSON", FakeResponse(status=200, text="<html>"), "ValueError"),
]
for ad, cevap, iz in senaryolar:
    use([cevap], rr)
    out = rr.rerank("soru", HITS, top_k=3)
    check(f"{ad} -> vektor sirasi",
          [h["_id"] for h in out] == ["c0", "c1", "c2"], out)
    check(f"{ad} -> ok False, sebep kaydedilir",
          rr.last_status["ok"] is False and iz in (rr.last_status["reason"] or ""),
          rr.last_status)

use([FakeResponse(body={"results": []})], rr)
out = rr.rerank("soru", HITS, top_k=2)
check("bos sonuc -> vektor sirasi + empty_results",
      [h["_id"] for h in out] == ["c0", "c1"]
      and rr.last_status["reason"] == "empty_results")

use([FakeResponse(body={})], rr)
rr.rerank("soru", HITS, top_k=2)
check("results anahtari yok -> empty_results",
      rr.last_status["reason"] == "empty_results")


# ============================================================
title("11. last_status thread-local")
# ============================================================

rr.last_status.update({"ok": True, "reason": "ana"})
gorulen = {}


def isci():
    gorulen["ok"] = rr.last_status.get("ok")
    rr.last_status["ok"] = False


th = threading.Thread(target=isci)
th.start()
th.join()
check("yeni thread varsayilan durumu gorur", gorulen["ok"] is None, gorulen)
check("baska thread'in yazisi ana thread'i ezmez",
      rr.last_status["ok"] is True and rr.last_status["reason"] == "ana")

rr.reset_status()
check("reset_status varsayilana doner",
      dict(rr.last_status.items()) == {"ok": None, "reason": None, "elapsed": None})
check("sozluk arayuzu (len/keys/iter)",
      len(rr.last_status) == 3 and set(rr.last_status) == {"ok", "reason", "elapsed"})


# ============================================================
print()
print("=" * 70)
print(f"GECEN: {passed}   KALAN: {failed}")
print("=" * 70)

sys.exit(1 if failed else 0)
