from .client import (
    get_client,
    OPENSEARCH_INDEX
)


def index_document(
    document,
    embedding=None
):

    client = get_client()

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

    client.index(

        index=OPENSEARCH_INDEX,

        id=document["chunk_id"],

        body=body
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

                            "_source": [
                                "document_id",
                                "document_name"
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