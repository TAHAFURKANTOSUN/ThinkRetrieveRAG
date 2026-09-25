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
# Canli OpenSearch testinden cikan iki bulguya gore kuruldu:
#
# 1) OpenSearch sinonim kurallarini zincirdeki onceki
#    filtrelerle YENIDEN ANALIZ EDIYOR. Ilk surumde kurallara
#    stemlenmis bicimler yazilmisti ("hukmu", "feshedilmes");
#    tekrar stemlenince eslesmiyorlardi ve filtre hic
#    calismiyordu. Artik kurallar YUZEY BICIMI ve sinonim
#    filtresi stemmer'dan ONCE.
#
# 2) Lucene'in Turkce stemmer'i cok agresif; alakasiz
#    kelimeleri ayni koke indiriyor:
#        kanun -> kan    kan -> kan
#        isim  -> is     is  -> is
#        sure  -> sur    sur -> sur
#    Bunu sinonimle cozmek imkansiz. Kanonik terimler
#    keyword_marker ile isaretlenip stemmer'dan korunuyor.
#
# Tablo tools/gen_synonyms.py icinde; degistirdikten sonra
# index'i yeniden olustur ve tools/check_analyzer.py calistir.

TURKISH_LEGAL_SYNONYMS = [
    "feshi,feshin,feshe,feshde,feshden,fesihler,fesihleri,feshedilme,feshedilmesi,feshedilmesini,feshedilir,feshedilen,feshetmek,feshederek => fesih",
    "hükmü,hükmün,hükme,hükümde,hükümden,hükümler,hükümleri,hükümlerin,hükümlere,hükmen,hükümsüz => hüküm",
    "akdi,akdin,akde,akitte,akitten,akitler,akitleri,akitlerin => akit",
    "nakli,naklin,nakle,nakilde,nakilden,nakiller,nakilleri => nakil",
    "ismi,ismin,isme,isimde,isimden,isimler,isimleri,isimlerin => isim",
    "emri,emrin,emre,emirde,emirden,emirler,emirleri => emir",
    "şahsı,şahsın,şahsa,şahısta,şahıstan,şahıslar,şahısları,şahısların => şahıs",
    "hakkı,hakkın,hakka,hakta,haktan,haklar,hakları,hakların,haklara => hak",
    "kanunu,kanunun,kanuna,kanunda,kanundan,kanunlar,kanunları,kanunların,kanunlara,kanuni => kanun",
    "süresi,sürenin,süreye,sürede,süreden,süreler,süreleri,sürelerin => süre",
    "davası,davanın,davaya,davada,davadan,davalar,davaları,davaların => dava",
    "bildirimi,bildirimin,bildirime,bildirimde,bildirimden,bildirimler,bildirimleri,bildirimlerin => bildirim",
    "sözleşmesi,sözleşmenin,sözleşmeye,sözleşmede,sözleşmeden,sözleşmeler,sözleşmeleri,sözleşmelerin => sözleşme",
    "maddesi,maddenin,maddeye,maddede,maddeden,maddeler,maddeleri,maddelerin => madde",
    "tazminatı,tazminatın,tazminata,tazminatta,tazminattan,tazminatlar,tazminatları => tazminat",
    "cezası,cezanın,cezaya,cezada,cezadan,cezalar,cezaları,cezaların,cezai => ceza",
    "borcu,borcun,borca,borçta,borçtan,borçlar,borçları,borçların,borçlu => borç",
    "zararı,zararın,zarara,zararda,zarardan,zararlar,zararları => zarar",
    "tarafı,tarafın,tarafa,tarafta,taraftan,taraflar,tarafları,tarafların,taraflara => taraf",
    "kararı,kararın,karara,kararda,karardan,kararlar,kararları,kararların => karar",
    "yükümlülüğü,yükümlülüğün,yükümlülüğe,yükümlülükler,yükümlülükleri,yükümlülüklerin => yükümlülük",
    "suçu,suçun,suça,suçta,suçtan,suçlar,suçları,suçların,suçlu => suç",
    "ihbarı,ihbarın,ihbara,ihbarda,ihbardan,ihbarlar,ihbarları => ihbar",
    "iptali,iptalin,iptale,iptalde,iptalden => iptal",
    "temyizi,temyizin,temyize,temyizde => temyiz",
    "mahkemesi,mahkemenin,mahkemeye,mahkemede,mahkemeden,mahkemeler,mahkemeleri => mahkeme",
    "alacağı,alacağın,alacağa,alacaklar,alacakları,alacaklı => alacak",
    "kirası,kiranın,kiraya,kirada,kiradan,kiralar,kiraları,kiracı => kira",
    "vekaleti,vekaletin,vekalete,vekaletname => vekalet",
    "tebligatı,tebligatın,tebligata,tebligatta => tebligat",
    "yönetmeliği,yönetmeliğin,yönetmeliğe,yönetmelikler,yönetmelikleri => yönetmelik",
]


TURKISH_PROTECTED_WORDS = [
    "fesih",
    "hüküm",
    "akit",
    "nakil",
    "isim",
    "emir",
    "şahıs",
    "hak",
    "kanun",
    "süre",
    "dava",
    "bildirim",
    "sözleşme",
    "madde",
    "tazminat",
    "ceza",
    "borç",
    "zarar",
    "taraf",
    "karar",
    "yükümlülük",
    "suç",
    "ihbar",
    "iptal",
    "temyiz",
    "mahkeme",
    "alacak",
    "kira",
    "vekalet",
    "tebligat",
    "yönetmelik",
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

        # Cekimli bicim -> kanonik bicim.
        # Stemmer'dan ONCE, yuzey bicimleriyle.
        "turkish_legal_synonyms": {
            "type": "synonym",
            "lenient": True,
            "synonyms": TURKISH_LEGAL_SYNONYMS
        },

        # Bu kelimeler stemmer tarafindan BUDANMAZ.
        # kanun->kan, isim->is, sure->sur cakismalarini onler.
        "turkish_protected": {
            "type": "keyword_marker",
            "keywords": TURKISH_PROTECTED_WORDS
        },

        "turkish_stemmer": {
            "type": "stemmer",
            "language": "turkish"
        },

    },

    "analyzer": {

        # Index ve arama tarafinda ayni zincir kullanilir
        "turkish_legal": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": [
                "apostrophe",              # Ankara'da -> Ankara
                "turkish_lowercase",       # I/i sorununu dogru cozer
                "turkish_stop",
                "turkish_legal_synonyms",  # cekim -> kanonik
                "turkish_protected",       # kanonigi isaretle
                "turkish_stemmer",         # isaretlileri atlar
                "asciifolding"             # sozlesme == sözleşme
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

            # Yinelenen belge kontrolu (icerik bazli) ve
            # deterministik chunk_id tohumu
            "content_sha256": {
                "type": "keyword"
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
print("Korunan kelime:", len(TURKISH_PROTECTED_WORDS))
print()
print("Analyzer'i test etmek icin:")
print(f"  curl -s localhost:9200/{OPENSEARCH_INDEX}/_analyze \\")
print("    -H 'Content-Type: application/json' \\")
print("    -d '{\"analyzer\":\"turkish_legal\",\"text\":\"sozlesmenin feshi\"}'")
