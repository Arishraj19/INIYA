
from .document_manager import import_document
from .document_reader import extract_text
from ..knowledge.document_database import initialize_database, save_document


def import_and_process_document(source_path):
    try:
        # Step 1: Copy the original document
        document = import_document(source_path)

        if document is None:
            return

        # Step 2: Extract readable text
        extracted_text = extract_text(document["stored_path"])

        if not extracted_text.strip():
            print("Agent: No readable text found.")
            return

        # Step 3: Save document information and text
        initialize_database()
        save_document(document, extracted_text)

        print("Agent: Document processing completed successfully!")

    except Exception as error:
        print(f"Agent: Document processing failed: {error}")
