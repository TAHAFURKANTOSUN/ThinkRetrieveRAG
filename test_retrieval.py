from app.retrieval import retrieve


query = "Sözleşmenin feshi hakkında ne anlatılıyor?"


result = retrieve(
    query=query,
    top_k=5
)


print()
print("=" * 70)
print("CHILD RESULTS")
print("=" * 70)


for i, hit in enumerate(
    result["children"],
    start=1
):

    source = hit["_source"]

    print()
    print(f"--- CHILD {i} ---")

    print(
        "Score:",
        hit.get("_score")
    )

    print(
        "Document:",
        source.get("document_name")
    )

    print(
        "Page:",
        source.get("page")
    )

    print(
        "Section:",
        source.get("section")
    )

    print(
        "Chunk ID:",
        source.get("chunk_id")
    )

    print(
        "Parent ID:",
        source.get("parent_id")
    )

    print(
        "Text:"
    )

    print(
        source.get("text", "")[:700]
    )


print()
print("=" * 70)
print("PARENT RESULTS")
print("=" * 70)


for i, parent in enumerate(
    result["parents"],
    start=1
):

    print()
    print(f"--- PARENT {i} ---")

    print(
        "Document:",
        parent.get("document_name")
    )

    print(
        "Page:",
        parent.get("page")
    )

    print(
        "Section:",
        parent.get("section")
    )

    print(
        "Chunk ID:",
        parent.get("chunk_id")
    )

    print(
        "Text:"
    )

    print(
        parent.get("text", "")[:1200]
    )