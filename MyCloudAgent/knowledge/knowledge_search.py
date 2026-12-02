
from .document_database import search_documents, list_documents


def display_documents():
    documents = list_documents()

    if not documents:
        print("Agent: No documents found.")
        return

    print("\n=== Stored Documents ===")

    for number, document in enumerate(documents, start=1):
        document_id, original_name, imported_at = document

        print(f"\n{number}. {original_name}")
        print(f"   ID: {document_id}")
        print(f"   Imported: {imported_at}")


def search_and_display(keyword):
    results = search_documents(keyword)

    if not results:
        print("Agent: No matching information found.")
        return

    print(f"\n=== Search Results: {keyword} ===")

    for result in results:
        document_id, filename, chunk_number, content = result

        print(f"\nDocument: {filename}")
        print(f"Chunk: {chunk_number}")
        print(f"Content:\n{content}")
