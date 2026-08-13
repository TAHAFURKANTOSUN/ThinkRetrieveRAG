import os

from dotenv import load_dotenv
from opensearchpy import OpenSearch

load_dotenv()


OPENSEARCH_HOST = os.getenv(
    "OPENSEARCH_HOST",
    "localhost"
)

OPENSEARCH_PORT = int(
    os.getenv(
        "OPENSEARCH_PORT",
        "9200"
    )
)

OPENSEARCH_INDEX = os.getenv(
    "OPENSEARCH_INDEX",
    "rag_documents"
)


client = OpenSearch(
    hosts=[
        {
            "host": OPENSEARCH_HOST,
            "port": OPENSEARCH_PORT
        }
    ],
    use_ssl=False,
    verify_certs=False,
    ssl_show_warn=False
)


def get_client():
    return client