from opensearchpy.helpers import bulk

from .client import (
    get_client,
    OPENSEARCH_INDEX
)


def _build_body(document, embedding=None):

    body = dict(document)

    if embedding is not None:

        body["embedding"] = (
            embedding.tolist()
            if hasattr(
                embedding,
                "tolist"
            )
            else embedding
        )

    return body


def index_document(
    document,
    embedding=None
):
    """Tek dokuman index'ler.

    Cok sayida chunk icin bulk_index_documents() kullan;
    chunk basina bir HTTP round-trip cok pahali.
    """

    client = get_client()

    client.index(

        index=OPENSEARCH_INDEX,

        id=document["chunk_id"],

        body=_build_body(document, embedding)
    )


def bulk_index_documents(
    documents,
    embeddings=None,
    chunk_size: int = 200
):
    """Dokumanlari tek seferde index'ler.

    documents  : dict listesi (her birinde chunk_id olmali)
    embeddings : ayni uzunlukta vektor listesi ya da None
    """

    if not documents:
        return 0

    if embeddings is None:
        embeddings = [None] * len(documents)

    if len(embeddings) != len(documents):

        raise ValueError(
            "The number of documents and embeddings differs:"
            f"{len(documents)} != {len(embeddings)}"
        )

    actions = [
        {
            "_index": OPENSEARCH_INDEX,
            "_id": document["chunk_id"],
            "_source": _build_body(document, embedding),
        }
        for document, embedding in zip(documents, embeddings)
    ]

    success, errors = bulk(

        get_client(),

        actions,

        chunk_size=chunk_size,

        request_timeout=180,

        raise_on_error=True,
    )

    if errors:
        print("Bulk index hatalari:", errors[:5])

    return success


def refresh_index():
    """Yeni index'lenen dokumanlari aninda aranabilir yapar.

    Bu cagri olmadan OpenSearch varsayilan 1 sn refresh
    araligini bekliyor; kullanici belgeyi yukleyip hemen
    soru sorunca "yeterli bilgi bulunamadi" aliyor.
    """

    get_client().indices.refresh(
        index=OPENSEARCH_INDEX
    )


def delete_document(
    document_id
):

    client = get_client()


    query = {

        "query": {

            "term": {

                "document_id":
                    document_id

            }
        }
    }


    response = client.delete_by_query(

        index=OPENSEARCH_INDEX,

        body=query,

        refresh=True
    )

    return response


def get_documents():

    client = get_client()


    body = {

        "size": 0,

        "aggs": {

            "documents": {

                "terms": {

                    "field":
                        "document_id",

                    "size": 1000

                },

                "aggs": {

                    "document_info": {

                        "top_hits": {

                            "size": 1,

                            # file_type / file_size asagida okunuyor;
                            # eskiden istenmedigi icin arayuzde her
                            # belge "-" / "0 B" gorunuyordu.
                            "_source": [
                                "document_id",
                                "document_name",
                                "file_type",
                                "file_size"
                            ]

                        }

                    }

                }

            }

        }
    }


    response = client.search(

        index=OPENSEARCH_INDEX,

        body=body
    )


    documents = []


    for bucket in response[
        "aggregations"
    ][
        "documents"
    ][
        "buckets"
    ]:

        hits = bucket[
            "document_info"
        ][
            "hits"
        ][
            "hits"
        ]


        if not hits:
            continue


        source = hits[0]["_source"]


        documents.append(
            {
                "id":
                    source["document_id"],

                "name":
                    source.get(
                        "document_name",
                        "Unknown"
                    ),

                "type":
                    source.get(
                        "file_type",
                        "-"
                    ),

                "size":
                    source.get(
                        "file_size",
                        0
                    )
            }
        )


    return documents


def find_document_by_content(content_sha256):
    """Ayni icerige sahip belge zaten index'te mi.

    Doner: {"id": ..., "name": ...} ya da None.

    Yinelenen belge kontrolu eskiden sadece dosya ADINA
    bakiyordu: ayni icerik farkli adla iki kez indekslenebiliyordu.
    chunk_id'ler artik icerikten turetildigi icin (aware.py
    make_id_factory) ayni icerigin ikinci kez yazilmasi ilk
    belgenin chunk'larinin UZERINE yazmak demek; bu kontrol onu
    da engelliyor.
    """

    response = get_client().search(
        index=OPENSEARCH_INDEX,
        body={
            "size": 1,
            "_source": ["document_id", "document_name"],
            "query": {
                "term": {"content_sha256": content_sha256}
            },
        },
    )

    hits = response["hits"]["hits"]

    if not hits:
        return None

    source = hits[0]["_source"]

    return {
        "id": source.get("document_id"),
        "name": source.get("document_name"),
    }
