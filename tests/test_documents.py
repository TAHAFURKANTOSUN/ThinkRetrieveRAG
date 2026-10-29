"""
Belge hatti testleri: parse -> chunk -> embedding -> OpenSearch -> API.
OpenSearch ve embedding modeli gerekmez (ikisi de sahte).

    python -m tests.test_documents

Kapsam:
    1. parser: TXT kodlamalari (UTF-8, BOM, cp1254), DOCX, PDF, tur kontrolu
    2. opensearch/documents: bulk eylemleri, embedding donusumu,
       get_documents / find_document_by_content / delete_document
    3. DocumentService: tam yukleme, dilimleme, icerik tekrari,
       yarida hata -> geri alma, deterministik chunk_id
    4. API: /documents/upload (400/409/413/500/200, gecici dosya
       temizligi), /documents, DELETE, /stats, /health, onbellek basliklari
"""

import os
import sys
import tempfile


BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if BASE not in sys.path:
    sys.path.insert(0, BASE)


TMP = tempfile.mkdtemp(prefix="rag_doc_test_")

os.environ.setdefault("HF_TOKEN", "test")
os.environ["UPLOAD_DIR"] = os.path.join(TMP, "uploads")
os.environ["QA_ENABLED"] = "false"
os.environ["VERIFIER_ENABLED"] = "false"
os.environ["GLM_API_URL"] = ""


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


def yaz(ad, veri):
    yol = os.path.join(TMP, ad)
    with open(yol, "wb") as f:
        f.write(veri)
    return yol


# ------------------------------------------------------------
# Sahte bagimliliklar
# ------------------------------------------------------------

import numpy as np                              # noqa: E402

import app.embeddings.mursit as mursit          # noqa: E402


class FakeEmbedding:

    def __init__(self):
        self.calls = []

    def encode(self, texts, batch_size=32):
        self.calls.append(len(texts))
        return np.ones((len(texts), 4), dtype="float32")


fake_embedding = FakeEmbedding()
mursit.get_mursit = lambda: fake_embedding


class FakeIndices:

    def __init__(self):
        self.exists_value = True
        self.refreshed = 0

    def exists(self, index):
        return self.exists_value

    def refresh(self, index):
        self.refreshed += 1


class FakeClient:

    def __init__(self):
        self.indices = FakeIndices()
        self.searches = []
        self.search_response = {"hits": {"hits": []}}
        self.deleted_queries = []
        self.counts = {"child": 7, "parent": 3}

    def search(self, index, body):
        self.searches.append(body)
        return self.search_response

    def delete_by_query(self, index, body, refresh=False):
        self.deleted_queries.append((body, refresh))
        return {"deleted": 5}

    def count(self, index, body=None):
        if body is None:
            return {"count": 10}
        return {"count": self.counts[body["query"]["term"]["chunk_type"]]}


fake_client = FakeClient()

import app.opensearch.client as osc             # noqa: E402

osc.get_client = lambda: fake_client

import app.opensearch.documents as osd          # noqa: E402

osd.get_client = lambda: fake_client

bulk_calls = []


def fake_bulk(client, actions, chunk_size, request_timeout, raise_on_error):
    actions = list(actions)
    bulk_calls.append({"actions": actions, "chunk_size": chunk_size,
                       "raise_on_error": raise_on_error})
    return len(actions), []


osd.bulk = fake_bulk

from app.documents import parser                # noqa: E402
from app.documents import service as svc        # noqa: E402


# Chunk uretecek kadar uzun, basliklari olan bir belge
METIN = "\n\n".join(
    f"MADDE {i} - Fesih\n\n" + (
        f"Taraflardan her biri sozlesmeyi yazili bildirimle feshedebilir. "
        f"Bildirim karsi tarafa ulastigi anda hukum dogurur. Madde {i}. "
    ) * 12
    for i in range(1, 7)
)


# ============================================================
title("1. parser")
# ============================================================

turkce = "Şirket işçisi ğüşıöç İĞÜŞÖÇ"

yol = yaz("utf8.txt", turkce.encode("utf-8"))
check("UTF-8 TXT", parser.extract_document(yol) == [{"page": 1, "text": turkce}])

yol = yaz("bom.md", b"\xef\xbb\xbf" + turkce.encode("utf-8"))
check("UTF-8 BOM'lu MD (BOM atilir)",
      parser.extract_document(yol)[0]["text"] == turkce)

yol = yaz("cp1254.txt", turkce.encode("cp1254"))
check("cp1254 TXT harf kaybetmez",
      parser.extract_document(yol)[0]["text"] == turkce,
      parser.extract_document(yol))

check("decode_text latin-1 son care (cp1254'te tanimsiz bayt)",
      parser.decode_text(b"\x81") == "\x81")

yol = yaz("BUYUK.TXT", b"abc")
check("uzanti buyuk/kucuk harf duyarsiz",
      parser.extract_document(yol)[0]["text"] == "abc")

e = raises(lambda: parser.extract_document(yaz("x.exe", b"MZ")), ValueError)
check("desteklenmeyen uzanti -> ValueError",
      isinstance(e, ValueError) and ".exe" in str(e), e)

from docx import Document                       # noqa: E402

d = Document()
d.add_paragraph("Birinci paragraf.")
d.add_paragraph("   ")
d.add_paragraph("İkinci paragraf.")
docx_yol = os.path.join(TMP, "belge.docx")
d.save(docx_yol)
sayfalar = parser.extract_document(docx_yol)
check("DOCX tek sayfa, bos paragraf atlanir",
      sayfalar == [{"page": 1, "text": "Birinci paragraf.\nİkinci paragraf."}],
      sayfalar)

import fitz                                     # noqa: E402

pdf = fitz.open()
pdf.new_page().insert_text((72, 72), "Birinci sayfa metni")
pdf.new_page()                                   # bos sayfa
pdf.new_page().insert_text((72, 72), "Ucuncu sayfa metni")
pdf_yol = os.path.join(TMP, "belge.pdf")
pdf.save(pdf_yol)
pdf.close()
sayfalar = parser.extract_document(pdf_yol)
check("PDF: bos sayfa atlanir, sayfa numarasi korunur",
      [s["page"] for s in sayfalar] == [1, 3], sayfalar)
check("PDF metni okunur",
      sayfalar[0]["text"] == "Birinci sayfa metni"
      and sayfalar[1]["text"] == "Ucuncu sayfa metni", sayfalar)


# ============================================================
title("2. opensearch/documents")
# ============================================================

check("bos liste -> 0, bulk cagrilmaz",
      osd.bulk_index_documents([]) == 0 and bulk_calls == [])

docs = [{"chunk_id": "a", "text": "x"}, {"chunk_id": "b", "text": "y"}]
n = osd.bulk_index_documents(docs, [np.array([0.5, 1.0]), [1, 2]])
akt = bulk_calls[-1]["actions"]
check("bulk basari sayisi", n == 2)
check("_id = chunk_id", [a["_id"] for a in akt] == ["a", "b"])
check("_index = OPENSEARCH_INDEX",
      all(a["_index"] == osc.OPENSEARCH_INDEX for a in akt))
check("ndarray embedding listeye cevrilir",
      akt[0]["_source"]["embedding"] == [0.5, 1.0]
      and isinstance(akt[0]["_source"]["embedding"], list))
check("liste embedding aynen", akt[1]["_source"]["embedding"] == [1, 2])
check("girdi sozlugu degistirilmez", "embedding" not in docs[0])
check("raise_on_error acik", bulk_calls[-1]["raise_on_error"] is True)

osd.bulk_index_documents(docs)
check("embedding yoksa alan eklenmez",
      all("embedding" not in a["_source"] for a in bulk_calls[-1]["actions"]))

e = raises(lambda: osd.bulk_index_documents(docs, [None]), ValueError)
check("uzunluk uyusmazligi -> ValueError", isinstance(e, ValueError), e)

fake_client.search_response = {"aggregations": {"documents": {"buckets": [
    {"document_info": {"hits": {"hits": [{"_source": {
        "document_id": "d1", "document_name": "Kanun.pdf",
        "file_type": ".pdf", "file_size": 1234}}]}}},
    {"document_info": {"hits": {"hits": []}}},
    {"document_info": {"hits": {"hits": [{"_source": {"document_id": "d2"}}]}}},
]}}}
liste = osd.get_documents()
check("get_documents: bos bucket atlanir", len(liste) == 2, liste)
check("get_documents: alanlar",
      liste[0] == {"id": "d1", "name": "Kanun.pdf", "type": ".pdf", "size": 1234})
check("get_documents: eksik alanlara varsayilan",
      liste[1] == {"id": "d2", "name": "Unknown", "type": "-", "size": 0})
kaynak_alanlari = (fake_client.searches[-1]["aggs"]["documents"]["aggs"]
                   ["document_info"]["top_hits"]["_source"])
check("get_documents file_type/file_size ister",
      "file_type" in kaynak_alanlari and "file_size" in kaynak_alanlari)

fake_client.search_response = {"hits": {"hits": []}}
check("find_document_by_content: yok -> None",
      osd.find_document_by_content("abc") is None)
check("find_document_by_content: term sorgusu",
      fake_client.searches[-1]["query"] == {"term": {"content_sha256": "abc"}})
fake_client.search_response = {"hits": {"hits": [{"_source": {
    "document_id": "d9", "document_name": "Eski.pdf"}}]}}
check("find_document_by_content: bulunur",
      osd.find_document_by_content("abc") == {"id": "d9", "name": "Eski.pdf"})

r = osd.delete_document("d1")
body, refresh = fake_client.deleted_queries[-1]
check("delete_document: document_id term + refresh",
      body == {"query": {"term": {"document_id": "d1"}}} and refresh is True
      and r["deleted"] == 5)

once = fake_client.indices.refreshed
osd.refresh_index()
check("refresh_index", fake_client.indices.refreshed == once + 1)


# ============================================================
title("3. DocumentService")
# ============================================================

kayitlar = []
silinen = []
tekrar = {"deger": None}
refresh_sayisi = {"n": 0}


def kaydet(documents, embeddings=None):
    kayitlar.append((list(documents), embeddings))
    return len(documents)


svc.bulk_index_documents = kaydet
svc.delete_document = lambda doc_id: silinen.append(doc_id)
svc.find_document_by_content = lambda sha: tekrar["deger"]
svc.refresh_index = lambda: refresh_sayisi.__setitem__("n", refresh_sayisi["n"] + 1)

servis = svc.DocumentService()
check("UPLOAD_DIR olusturulur", os.path.isdir(svc.UPLOAD_DIR))

txt_yol = yaz("kanun.txt", METIN.encode("utf-8"))
boyut = os.path.getsize(txt_yol)

svc.INDEX_SLICE = 3
fake_embedding.calls.clear()
sonuc = servis.process_document(txt_yol, "Kanun.TXT", boyut)

parent_yazimi = kayitlar[0]
child_yazimlari = kayitlar[1:]
cocuklar = [c for docs_, _ in child_yazimlari for c in docs_]

check("sonuc sayilari tutarli",
      sonuc["parents"] == len(parent_yazimi[0])
      and sonuc["children"] == len(cocuklar) and sonuc["pages"] == 1, sonuc)
check("en az bir child uretildi", sonuc["children"] >= 2, sonuc)
check("parent'lar embedding'siz ve ILK yazilir", parent_yazimi[1] is None)
check("child'lar INDEX_SLICE'lik dilimlerle",
      all(len(d) <= 3 for d, _ in child_yazimlari)
      and len(child_yazimlari) == -(-len(cocuklar) // 3),
      [len(d) for d, _ in child_yazimlari])
check("her dilim icin ayri encode",
      fake_embedding.calls == [len(d) for d, _ in child_yazimlari])
check("embedding sayisi = child sayisi her dilimde",
      all(len(e) == len(d) for d, e in child_yazimlari))
check("metadata: file_type kucuk harf, file_size, sha256",
      all(c["file_type"] == ".txt" and c["file_size"] == boyut
          and c["content_sha256"] == svc.file_sha256(txt_yol)
          for c in cocuklar + parent_yazimi[0]))
check("document_name ve document_id dogru",
      all(c["document_name"] == "Kanun.TXT"
          and c["document_id"] == sonuc["document_id"] for c in cocuklar))
check("refresh cagrilir", refresh_sayisi["n"] == 1)
check("basarida silme yok", silinen == [])

ilk_idler = sorted(c["chunk_id"] for c in cocuklar)
kayitlar.clear()
sonuc2 = servis.process_document(txt_yol, "Kanun.TXT", boyut)
ikinci_idler = sorted(c["chunk_id"] for d, _ in kayitlar[1:] for c in d)
check("ayni icerik -> ayni chunk_id'ler (deterministik)",
      ilk_idler == ikinci_idler)
check("her yuklemede yeni document_id",
      sonuc["document_id"] != sonuc2["document_id"])

tekrar["deger"] = {"id": "d0", "name": "Onceki.txt"}
kayitlar.clear()
e = raises(lambda: servis.process_document(txt_yol, "Yeni.txt", boyut),
           svc.DuplicateDocumentError)
check("ayni icerik -> DuplicateDocumentError",
      isinstance(e, svc.DuplicateDocumentError)
      and e.existing["name"] == "Onceki.txt", e)
check("tekrar durumunda hicbir sey yazilmaz", kayitlar == [])
tekrar["deger"] = None


def kontrol_patlar(sha):
    raise ConnectionError("opensearch kapali")


svc.find_document_by_content = kontrol_patlar
kayitlar.clear()
silinen.clear()
e = raises(lambda: servis.process_document(txt_yol, "Kanun.txt", boyut),
           RuntimeError)
check("icerik kontrolu yapilamazsa yukleme durur",
      isinstance(e, RuntimeError) and "kontrolu" in str(e), e)
check("kontrol yapilamazsa hicbir sey yazilmaz/silinmez",
      kayitlar == [] and silinen == [])
check("hata sonrasi rezervasyon birakilir", svc._isleniyor == {})
svc.find_document_by_content = lambda sha: None

# Eszamanli ayni icerik: ikincisi, birincisi indekslenirken gelir
import threading                                # noqa: E402

giris = threading.Event()
devam = threading.Event()
ikinci = {}


def yavas_kaydet(documents, embeddings=None):
    giris.set()
    devam.wait(5)
    return len(documents)


svc.bulk_index_documents = yavas_kaydet
th = threading.Thread(
    target=lambda: servis.process_document(txt_yol, "Ilk.txt", boyut))
th.start()
giris.wait(5)
ikinci["hata"] = raises(
    lambda: servis.process_document(txt_yol, "Ikinci.txt", boyut),
    svc.DuplicateDocumentError)
devam.set()
th.join(5)
svc.bulk_index_documents = kaydet
check("eszamanli ayni icerik -> DuplicateDocumentError (ilk yuklemenin adi)",
      isinstance(ikinci["hata"], svc.DuplicateDocumentError)
      and ikinci["hata"].existing.get("name") == "Ilk.txt", ikinci["hata"])
check("ilk yukleme bitince rezervasyon kalkar", svc._isleniyor == {})
kayitlar.clear()
servis.process_document(txt_yol, "Kanun.txt", boyut)
check("rezervasyon sonrasi ayni icerik yeniden yuklenebilir", len(kayitlar) >= 2)


class OOMEmbedding:
    def __init__(self):
        self.n = 0

    def encode(self, texts, batch_size=32):
        self.n += 1
        if self.n == 2:
            raise RuntimeError("CUDA out of memory")
        return np.ones((len(texts), 4), dtype="float32")


servis.embedding_model = OOMEmbedding()
silinen.clear()
refresh_sayisi["n"] = 0
e = raises(lambda: servis.process_document(txt_yol, "Kanun.txt", boyut),
           RuntimeError)
check("embedding hatasi yukari firlatilir",
      isinstance(e, RuntimeError) and "out of memory" in str(e), e)
check("hata -> bu document_id'nin kayitlari silinir", len(silinen) == 1)
check("hatada refresh yok", refresh_sayisi["n"] == 0)


def temizlik_de_patlar(doc_id):
    raise ConnectionError("silme de basarisiz")


svc.delete_document = temizlik_de_patlar
servis.embedding_model = OOMEmbedding()
e = raises(lambda: servis.process_document(txt_yol, "Kanun.txt", boyut),
           RuntimeError)
check("temizlik patlasa da ASIL hata yukari cikar",
      isinstance(e, RuntimeError) and "out of memory" in str(e), e)
svc.delete_document = lambda doc_id: silinen.append(doc_id)
servis.embedding_model = fake_embedding

bos_yol = yaz("bos.pdf", b"")
pdf = fitz.open()
pdf.new_page()
pdf.save(bos_yol)
pdf.close()
e = raises(lambda: servis.process_document(bos_yol, "bos.pdf", 10), ValueError)
check("metinsiz PDF -> ValueError",
      isinstance(e, ValueError) and "metin" in str(e), e)

buyuk = os.path.join(TMP, "buyuk.bin")
with open(buyuk, "wb") as f:
    f.write(b"a" * (3 * 1024 * 1024 + 7))
import hashlib                                  # noqa: E402
check("file_sha256 parca parca okur, hashlib ile ayni",
      svc.file_sha256(buyuk)
      == hashlib.sha256(b"a" * (3 * 1024 * 1024 + 7)).hexdigest())


# ============================================================
title("4. API")
# ============================================================

import app.main as M                            # noqa: E402
from fastapi.testclient import TestClient       # noqa: E402

api = TestClient(M.app)

islenen = []
mevcut_belgeler = []


class FakeService:

    def __init__(self):
        self.hata = None

    def process_document(self, file_path, original_name, file_size):
        islenen.append({"path": file_path, "name": original_name,
                        "size": file_size, "exists": os.path.exists(file_path),
                        "data": open(file_path, "rb").read()})
        if self.hata:
            raise self.hata
        return {"document_id": "d1", "document_name": original_name,
                "parents": 1, "children": 2, "pages": 1}


fake_service = FakeService()
M.document_service = fake_service
M.get_documents = lambda: list(mevcut_belgeler)


def yuklenen_kalan():
    return os.listdir(M.UPLOAD_DIR)


def yukle(ad, veri=b"Fesih yazili bildirimle yapilir."):
    return api.post("/api/v1/documents/upload",
                    files={"file": (ad, veri, "application/octet-stream")})


r = yukle("kanun.txt")
check("upload 200", r.status_code == 200, r.text)
check("upload govdesi", r.json().get("status") == "success"
      and r.json().get("children") == 2, r.json())
check("servise gecici dosya + orijinal ad + boyut",
      islenen[-1]["exists"] and islenen[-1]["name"] == "kanun.txt"
      and islenen[-1]["size"] == len(b"Fesih yazili bildirimle yapilir.")
      and islenen[-1]["data"] == b"Fesih yazili bildirimle yapilir.")
check("gecici ad kullanici adindan bagimsiz",
      os.path.basename(islenen[-1]["path"]).startswith("upload_")
      and islenen[-1]["path"].endswith(".txt"))
check("basarida gecici dosya silinir", yuklenen_kalan() == [])

r = yukle("../../etc/kotu.txt")
check("yol iceren dosya adi UPLOAD_DIR disina yazmaz",
      r.status_code == 200
      and os.path.dirname(islenen[-1]["path"]) == str(M.UPLOAD_DIR), r.text)

n = len(islenen)
r = yukle("virus.exe")
check("desteklenmeyen tur -> 400", r.status_code == 400, r.text)
r = yukle("uzantisiz")
check("uzantisiz -> 400", r.status_code == 400, r.text)
check("reddedilen dosya servise gitmez", len(islenen) == n)

mevcut_belgeler.append({"id": "d0", "name": "kanun.txt"})
r = yukle("kanun.txt")
check("ayni ad -> 409", r.status_code == 409 and "zaten" in r.json()["detail"], r.text)
check("409'da servis cagrilmaz", len(islenen) == n)
mevcut_belgeler.clear()


def liste_patlar():
    raise ConnectionError("opensearch kapali")


M.get_documents = liste_patlar
r = yukle("kanun.txt")
check("ad kontrolu patlarsa yukleme devam eder", r.status_code == 200, r.text)
M.get_documents = lambda: list(mevcut_belgeler)

eski_sinir = M.MAX_UPLOAD_BYTES
M.MAX_UPLOAD_BYTES = 10
n = len(islenen)
r = yukle("buyuk.txt", b"x" * 11)
check("sinir asimi -> 413", r.status_code == 413, r.text)
check("413'te servis cagrilmaz", len(islenen) == n)
check("413'te gecici dosya silinir", yuklenen_kalan() == [])
r = yukle("tam.txt", b"x" * 10)
check("tam sinirda kabul", r.status_code == 200, r.text)
M.MAX_UPLOAD_BYTES = eski_sinir

fake_service.hata = svc.DuplicateDocumentError({"id": "d0", "name": "Ilk.pdf"})
r = yukle("kopya.txt")
check("icerik tekrari -> 409 + onceki ad",
      r.status_code == 409 and "Ilk.pdf" in r.json()["detail"], r.text)
check("409'da gecici dosya silinir", yuklenen_kalan() == [])

fake_service.hata = RuntimeError("uzun hata " * 100)
r = yukle("hata.txt")
check("islem hatasi -> 500", r.status_code == 500, r.text)
check("500 detayi 300 karaktere kirpilir", len(r.json()["detail"]) == 300)
check("500'de gecici dosya silinir", yuklenen_kalan() == [])
fake_service.hata = None

mevcut_belgeler.append({"id": "d1", "name": "a.pdf", "type": ".pdf", "size": 3})
r = api.get("/api/v1/documents")
check("GET /documents", r.status_code == 200
      and r.json() == {"documents": mevcut_belgeler}, r.text)
M.get_documents = liste_patlar
r = api.get("/api/v1/documents")
check("GET /documents hata -> 500 (ic hata sizmaz)",
      r.status_code == 500 and "opensearch" not in r.text, r.text)
M.get_documents = lambda: list(mevcut_belgeler)

M.delete_document = lambda doc_id: {"deleted": 12}
r = api.delete("/api/v1/documents/d1")
check("DELETE belge", r.status_code == 200
      and r.json() == {"status": "success", "document_id": "d1", "deleted": 12},
      r.text)


def silme_patlar(doc_id):
    raise ConnectionError("x")


M.delete_document = silme_patlar
r = api.delete("/api/v1/documents/d1")
check("DELETE hata -> 500", r.status_code == 500, r.text)

r = api.get("/api/v1/stats")
check("stats sayaclari",
      r.json() == {"index_exists": True, "documents": 1,
                   "children": 7, "parents": 3}, r.text)
fake_client.indices.exists_value = False
r = api.get("/api/v1/stats")
check("stats: index yok",
      r.json()["index_exists"] is False and r.json()["documents"] == 0, r.text)
fake_client.indices.exists_value = True


def exists_patlar(index):
    raise ConnectionError("x")


fake_client.indices.exists = exists_patlar
r = api.get("/api/v1/stats")
check("stats: OpenSearch kapali -> 200 + error",
      r.status_code == 200 and "error" in r.json(), r.text)

r = api.get("/health")
check("health", r.status_code == 200 and r.json()["status"] == "ok"
      and r.json()["verifier"] == "off", r.text)

r = api.post("/api/v1/chat", json={"message": "x", "top_k": 0})
check("chat top_k < 1 -> 422", r.status_code == 422, r.status_code)
check("upload uzantilari parser ile ayni liste",
      M.SUPPORTED_EXTENSIONS is parser.SUPPORTED_EXTENSIONS)
r = api.post("/api/v1/chat", json={"message": "x", "top_k": 21})
check("chat top_k > 20 -> 422", r.status_code == 422, r.status_code)
r = api.post("/api/v1/chat", json={"message": "x" * 4001})
check("chat mesaj > 4000 -> 422", r.status_code == 422, r.status_code)

r = api.get("/")
check("frontend / servis edilir", r.status_code == 200
      and "<html" in r.text.lower(), r.status_code)
check("/ no-store", "no-store" in r.headers.get("cache-control", ""))
r = api.get("/app.js")
check("app.js no-store", r.status_code == 200
      and "no-store" in r.headers.get("cache-control", ""))
r = api.get("/health")
check("API yanitinda no-store yok", "no-store" not in r.headers.get("cache-control", ""))


# ============================================================
import shutil                                   # noqa: E402

shutil.rmtree(TMP, ignore_errors=True)

print()
print("=" * 70)
print(f"GECEN: {passed}   KALAN: {failed}")
print("=" * 70)

sys.exit(1 if failed else 0)
