
import shutil
import uuid
from pathlib import Path
from datetime import datetime


# Main project directory
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Document storage
INBOX_DIR = PROJECT_ROOT / "storage" / "documents" / "inbox"


# Supported document formats
SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".txt",
}


def import_document(source_path):
    """Copy a document into MyCloudAgent storage."""

    source = Path(source_path).expanduser()

    if not source.exists() or not source.is_file():
        print("Agent: File not found.")
        return None

    if source.suffix.lower() not in SUPPORTED_EXTENSIONS:
        print("Agent: Unsupported file format.")
        return None

    INBOX_DIR.mkdir(parents=True, exist_ok=True)

    # Generate a unique filename to prevent overwriting
    document_id = uuid.uuid4().hex[:12]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    stored_name = f"{timestamp}_{document_id}{source.suffix.lower()}"
    destination = INBOX_DIR / stored_name

    try:
        shutil.copy2(source, destination)

        print("Agent: Document imported successfully.")
        print(f"Document ID: {document_id}")
        print(f"Stored at: {destination}")

        return {
            "document_id": document_id,
            "original_name": source.name,
            "stored_name": stored_name,
            "stored_path": str(destination),
            "imported_at": datetime.now().isoformat(
                timespec="seconds"
            )
        }

    except OSError as error:
        print(f"Agent: Document import failed: {error}")
        return None
