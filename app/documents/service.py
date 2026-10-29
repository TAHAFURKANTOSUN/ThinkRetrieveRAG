import hashlib
import os
import threading
import uuid

from pathlib import Path

from .parser import extract_document

from app.chunking.aware import (
    aware_chunk_document
)

from app.embeddings.mursit import (
    get_mursit
)

from app.opensearch.documents import (
    bulk_index_documents,
    refresh_index,
    delete_document,
    find_document_by_content,
)


class DuplicateDocumentError(ValueError):
    """Ayni icerikte bir belge zaten index'te."""

    def __init__(self, existing):
        self.existing = existing or {}
        super().__init__(
            f"Ayni icerik zaten yuklu: {self.existing.get('name')}"
        )


def file_sha256(path):

    digest = hashlib.sha256()

    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)

    return digest.hexdigest()


UPLOAD_DIR = os.getenv(
    "UPLOAD_DIR",
    "uploads"
)

# Kac child bir seferde embed + index edilsin
INDEX_SLICE = int(os.getenv("INDEX_SLICE", "500"))

# SentenceTransformer batch buyuklugu (GPU bellegi)
EMBED_BATCH_SIZE = int(os.getenv("EMBED_BATCH_SIZE", "32"))


# Su an indekslenen icerikler: sha256 -> dosya adi.
# chunk_id'ler icerikten turetildigi icin ayni dosyanin iki
# eszamanli yuklemesi ayni _id'lere yaziyor; ikisi de index'te
# kayit gormedigi icin icerik kontrolunu geciyordu. Biri
# patlarsa temizligi digerinin chunk'larini da siliyordu.
_isleniyor = {}
_isleniyor_kilit = threading.Lock()


class DocumentService:

    def __init__(self):

        Path(
            UPLOAD_DIR
        ).mkdir(
            parents=True,
            exist_ok=True
        )

        self.embedding_model = get_mursit()

    def process_document(
        self,
        file_path: str,
        original_name: str,
        file_size: int
    ):

        document_id = (
            str(uuid.uuid4())
        )

        content_sha256 = file_sha256(file_path)

        with _isleniyor_kilit:

            if content_sha256 in _isleniyor:
                raise DuplicateDocumentError(
                    {"name": _isleniyor[content_sha256]}
                )

            _isleniyor[content_sha256] = original_name

        try:
            return self._process(
                document_id,
                file_path,
                original_name,
                file_size,
                content_sha256,
            )
        finally:
            with _isleniyor_kilit:
                _isleniyor.pop(content_sha256, None)

    def _process(
        self,
        document_id,
        file_path,
        original_name,
        file_size,
        content_sha256,
    ):

        # Icerik bazli yinelenen belge kontrolu. Kontrol yapilamazsa
        # yukleme DURUR: kontrol atlanip devam edilirse ayni icerik
        # mevcut belgenin chunk_id'lerinin uzerine yaziliyor, sonraki
        # bir hatada temizlik de o belgenin chunk'larini siliyordu.
        try:
            existing = find_document_by_content(content_sha256)
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(
                "Ayni icerik kontrolu yapilamadi (OpenSearch): "
                f"{exc!r}"
            ) from exc

        if existing:
            raise DuplicateDocumentError(existing)


        # ====================================================
        # 1. TEXT EXTRACTION
        # ====================================================

        print(
            f"[{document_id}] Extracting text..."
        )

        pages = extract_document(
            file_path
        )


        if not pages:

            raise ValueError(
                "Belgeden metin çıkarılamadı."
            )


        # ====================================================
        # 2. AWARE CHUNKING
        # ====================================================

        print(
            f"[{document_id}] Chunking..."
        )

        chunks = aware_chunk_document(

            pages,

            document_id,

            original_name,

            # Ayni dosya -> ayni chunk_id'ler (benchmark kalici)
            id_seed=content_sha256,
        )


        parents = chunks["parents"]

        children = chunks["children"]


        if not children:

            raise ValueError(
                "Belgeden child chunk oluşturulamadı."
            )


        print(
            f"[{document_id}] "
            f"Parents: {len(parents)}, "
            f"Children: {len(children)}"
        )


        file_type = (
            Path(
                original_name
            ).suffix.lower()
        )


        for parent in parents:

            parent["file_type"] = file_type

            parent["file_size"] = file_size

            parent["content_sha256"] = content_sha256

        for child in children:

            child["file_type"] = file_type

            child["file_size"] = file_size

            child["content_sha256"] = content_sha256


        # ====================================================
        # 3-5. INDEXLEME (parent -> embedding -> child)
        # ====================================================
        # Parent'lar child'lardan ONCE yaziliyor. Embedding ya da
        # child bulk'u patlarsa (GPU OOM, OpenSearch timeout)
        # index'te child'siz yetim parent'lar kaliyordu: belge
        # listede "Hazir" gorunuyor ama hicbir sorguda cikmiyordu.
        # Simdi hata durumunda bu document_id'ye ait her sey
        # siliniyor; yukleme ya tam ya hic.

        try:

            bulk_index_documents(parents)


            # Child'lar dilim dilim: embedding + bulk her dilim
            # icin ayri. Eskiden 400 sayfalik PDF'in ~1500 child'i
            # tek encode() + tek bulk'ta gidiyordu; bellek ve
            # request_timeout riski.
            print(
                f"[{document_id}] "
                f"Creating embeddings ({len(children)} child, "
                f"{INDEX_SLICE} luk dilimler)..."
            )

            for start in range(0, len(children), INDEX_SLICE):

                dilim = children[start:start + INDEX_SLICE]

                embeddings = self.embedding_model.encode(
                    [child["text"] for child in dilim],
                    batch_size=EMBED_BATCH_SIZE,
                )

                bulk_index_documents(
                    dilim,
                    list(embeddings)
                )

                print(
                    f"[{document_id}] "
                    f"  {min(start + INDEX_SLICE, len(children))}"
                    f"/{len(children)}"
                )

        except Exception:

            print(
                f"[{document_id}] Indexleme basarisiz, "
                "kismi kayitlar siliniyor..."
            )

            try:
                delete_document(document_id)
            except Exception as cleanup_exc:  # noqa: BLE001
                print(
                    f"[{document_id}] Temizlik de basarisiz: "
                    f"{cleanup_exc!r}"
                )

            raise


        # ====================================================
        # 6. REFRESH
        # ====================================================
        # Bu olmadan yeni yuklenen belge birkac saniye
        # aranamiyor; kullanici hemen soru sorunca
        # "yeterli bilgi bulunamadi" cevabi geliyor.

        refresh_index()


        print(
            f"[{document_id}] "
            "Indexing complete."
        )


        return {

            "document_id":
                document_id,

            "document_name":
                original_name,

            "parents":
                len(parents),

            "children":
                len(children),

            "pages":
                len(pages)
        }