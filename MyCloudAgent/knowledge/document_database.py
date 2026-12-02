
import sqlite3
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATABASE_DIR = PROJECT_ROOT / "storage" / "database"
DATABASE_FILE = DATABASE_DIR / "agent.db"


def get_connection():
    """Connect to the local SQLite database."""

    DATABASE_DIR.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE_FILE)
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def initialize_database():
    """Create the document and document-chunk tables."""

    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                document_id TEXT PRIMARY KEY,
                original_name TEXT NOT NULL,
                stored_name TEXT NOT NULL,
                stored_path TEXT NOT NULL,
                imported_at TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS document_chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id TEXT NOT NULL,
                chunk_number INTEGER NOT NULL,
                content TEXT NOT NULL,

                FOREIGN KEY (document_id)
                REFERENCES documents(document_id)
                ON DELETE CASCADE
            )
        """)

    print("Agent: Document database initialized.")


def save_document(document, extracted_text):
    """Save document information and extracted text."""

    chunk_size = 1000
    overlap = 150

    document_id = document["document_id"]

    with get_connection() as connection:

        connection.execute("""
            INSERT INTO documents (
                document_id,
                original_name,
                stored_name,
                stored_path,
                imported_at
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            document_id,
            document["original_name"],
            document["stored_name"],
            document["stored_path"],
            document["imported_at"]
        ))

        start = 0
        chunk_number = 1

        while start < len(extracted_text):

            chunk = extracted_text[start:start + chunk_size]

            if not chunk.strip():
                start += chunk_size - overlap
                continue

            connection.execute("""
                INSERT INTO document_chunks (
                    document_id,
                    chunk_number,
                    content
                )
                VALUES (?, ?, ?)
            """, (document_id, chunk_number, chunk))

            chunk_number += 1
            start += chunk_size - overlap

    print("Agent: Document information saved to database.")


def search_documents(keyword, limit=10):
    """Search extracted document content."""

    if not keyword.strip():
        return []

    with get_connection() as connection:

        results = connection.execute("""
            SELECT
                documents.document_id,
                documents.original_name,
                document_chunks.chunk_number,
                document_chunks.content
            FROM document_chunks
            JOIN documents
                ON documents.document_id =
                   document_chunks.document_id
            WHERE document_chunks.content LIKE ?
            LIMIT ?
        """, (f"%{keyword}%", limit)).fetchall()

    return results


def list_documents():
    """List all imported documents."""

    with get_connection() as connection:

        results = connection.execute("""
            SELECT document_id, original_name, imported_at
            FROM documents
            ORDER BY imported_at DESC
        """).fetchall()

    return results

