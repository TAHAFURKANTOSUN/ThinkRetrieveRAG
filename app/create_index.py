"""
OpenSearch index'ini olusturur.

Kullanim:

    python -m app.create_index            # index yoksa olusturur
    python -m app.create_index --force    # VARSA SILIP yeniden olusturur

--force olmadan mevcut index'e dokunmaz. Eski surum kosulsuz
siliyordu; yanlislikla import etmek tum veriyi ucuruyordu.
"""

import os
import sys

from dotenv import load_dotenv


load_dotenv()


from app.opensearch.client import (
    get_client,
    OPENSEARCH_INDEX
)


# ============================================================
# DIMENSION
# ============================================================
# newmindai/Mursit-Large icin 1024.
# Yanlis deger verirsen knn_vector mapping'i bozulur ve
# index'leme sirasinda "dimension mismatch" alirsin.

DIMENSION = int(
    os.getenv("MURSIT_DIMENSION", "1024")
)



# ============================================================
# TURKCE ANALIZ ZINCIRI (BM25 icin)
# ============================================================
# Snowball Turkce stemmer'i unlu dusmesini cozmuyor:
#     sozlesmenin -> sozlesme   (iyi)
#     feshi       -> feshi      (fesih ile eslesmiyor!)
#
# Bu yuzden stemmer'dan SONRA hukuk terimleri icin stem
# seviyesinde sinonim uygulaniyor. Kurallar
# tools/gen_synonyms.py tarafindan uretildi ve kisa/cakisan
# stem'ler (kan->kanun, is->isim, bor->borc gibi) elendi.
#
# Kalan morfolojik varyasyonu zaten vector arama yakaliyor -
# hibrit aramanin var olma sebebi tam olarak bu.

TURKISH_LEGAL_SYNONYMS = [
    "fesih,feshi,fesh,feshe,feshit,feshedilme,feshedilmes,feshedilir,feshetmek,feshedile => fesih",
    "huk,hukmu,hukm,hukme,hukum => hukum",
    "akit,akdi,akdı,akde => akit",
    "nakil,nakli,nakl,nakle => nakil",
    "sahıs,sahsı => sahis",
    "ismi,ism,isme,isim => isim",
    "emir,emri,emr,emre => emir",
    "hakkı,hakk,hakka => hak",
    "sozlesme,sozlesmes => sozlesme",
    "madde,maddes => madde",
    "bildir,bildirim => bildirim",
    "kanu,kanun => kanun",
    "borc,borcu => borc",
    "ceza,cezas => ceza",
    "dav,davas,dava => dava",
    "tazminat,tazmina => tazminat",
]


ANALYSIS_SETTINGS = {

    "filter": {

        "turkish_lowercase": {
            "type": "lowercase",
            "language": "turkish"
        },

        "turkish_stop": {
            "type": "stop",
            "stopwords": "_turkish_"
        },

        "turkish_stemmer": {
            "type": "stemmer",
            "language": "turkish"
        },

        "turkish_legal_synonyms": {
            "type": "synonym",
            "lenient": True,
            "synonyms": TURKISH_LEGAL_SYNONYMS
        },

    },

    "analyzer": {

        # Index ve arama tarafinda ayni zincir kullanilir
        "turkish_legal": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": [
                "apostrophe",           # Ankara'da -> Ankara
                "turkish_lowercase",    # I/i sorununu dogru cozer
                "turkish_stop",
                "turkish_stemmer",
                "asciifolding",         # sozlesme == sözleşme
                "turkish_legal_synonyms"
            ]
        },

    }
}


FORCE = "--force" in sys.argv


client = get_client()


# ============================================================
# EXISTING INDEX
# ============================================================

if client.indices.exists(index=OPENSEARCH_INDEX):

    if not FORCE:

        raise SystemExit(
            f"'{OPENSEARCH_INDEX}' index'i zaten var.\n"
            "Icindeki TUM veriyi silip yeniden olusturmak icin:\n"
            "    python -m app.create_index --force"
        )

    print(
        f"Deleting existing index: {OPENSEARCH_INDEX}"
    )

    client.indices.delete(
        index=OPENSEARCH_INDEX
    )


# ============================================================
# INDEX SETTINGS
# ============================================================

index_body = {

    "settings": {

        "index": {

            "knn": True,

            # HNSW arama genisligi; recall'i artirir
            "knn.algo_param.ef_search": 100

        },

        # Hibrit aramanin BM25 tarafi icin
        "analysis": ANALYSIS_SETTINGS

    },


    "mappings": {

        "properties": {

            # ------------------------------------------------
            # DOCUMENT
            # ------------------------------------------------

            "document_id": {
                "type": "keyword"
            },

            "document_name": {
                "type": "keyword",
                "fields": {
                    "text": {
                        "type": "text",
                        "analyzer": "turkish_legal"
                    }
                }
            },


            # ------------------------------------------------
            # CHUNK RELATION
            # ------------------------------------------------

            "chunk_id": {
                "type": "keyword"
            },

            "parent_id": {
                "type": "keyword"
            },

            "chunk_type": {
                "type": "keyword"
            },


            # ------------------------------------------------
            # CONTENT
            # ------------------------------------------------

            # BM25 bu alanda arama yapiyor
            "text": {
                "type": "text",
                "analyzer": "turkish_legal"
            },


            # ------------------------------------------------
            # METADATA
            # ------------------------------------------------

            "page": {
                "type": "integer"
            },

            # keyword aynen kaliyor (aggregation/filtre bozulmasin),
            # section.text madde numarasi boost'u icin eklendi
            "section": {
                "type": "keyword",
                "fields": {
                    "text": {
                        "type": "text",
                        "analyzer": "turkish_legal"
                    }
                }
            },

            "chunk_index": {
                "type": "integer"
            },

            "file_type": {
                "type": "keyword"
            },

            "file_size": {
                "type": "long"
            },


            # ------------------------------------------------
            # VECTOR
            # ------------------------------------------------
            # mursit.py normalize_embeddings=True kullaniyor,
            # dolayisiyla dogru metrik kosinus. Varsayilan l2
            # normalize vektorlerde ayni sirayi veriyor ama
            # normalizasyonu kapattigin gun sessizce bozulur.

            "embedding": {

                "type": "knn_vector",

                "dimension": DIMENSION,

                "method": {

                    "name": "hnsw",

                    "space_type": "cosinesimil",

                    "engine": "lucene",

                    "parameters": {
                        "ef_construction": 128,
                        "m": 16
                    }

                }

            }

        }
    }
}


# ============================================================
# CREATE
# ============================================================

response = client.indices.create(
    index=OPENSEARCH_INDEX,
    body=index_body
)


print(response)
print()
print("Index created:", OPENSEARCH_INDEX)
print("Embedding dimension:", DIMENSION)
print("Space type:", "cosinesimil")
print("Analyzer:", "turkish_legal")
print("Sinonim kurali:", len(TURKISH_LEGAL_SYNONYMS))
print()
print("Analyzer'i test etmek icin:")
print(f"  curl -s localhost:9200/{OPENSEARCH_INDEX}/_analyze \\")
print("    -H 'Content-Type: application/json' \\")
print("    -d '{\"analyzer\":\"turkish_legal\",\"text\":\"sozlesmenin feshi\"}'")
