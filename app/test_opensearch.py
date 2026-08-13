from opensearchpy import OpenSearch


client = OpenSearch(
    hosts=[
        {
            "host": "localhost",
            "port": 9200
        }
    ],

    use_ssl=False,

    verify_certs=False,

    ssl_show_warn=False
)


info = client.info()

print("Connected to OpenSearch")
print(info)