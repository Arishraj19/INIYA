
from pathlib import Path

from .document_reader import extract_text
from ..knowledge.document_database import (
    initialize_database,
    get_connection
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROJECTS_DIR = PROJECT_ROOT / "storage" / "projects"


def import_project_document(project_name, source_path):
    project_name = project_name.strip().replace(" ", "_")

    project_path = (PROJECTS_DIR / project_name).resolve()

    if project_path.parent != PROJECTS_DIR.resolve():
        print("Agent: Invalid project name.")
        return

    if not project_path.is_dir():
        print("Agent: Project does not exist.")
        return

    source = Path(source_path).expanduser()

    if not source.is_file():
        print("Agent: Source document not found.")
        return

    if source.suffix.lower() not in {".pdf", ".docx", ".txt"}:
        print("Agent: Unsupported document format.")
        return

    documents_dir = project_path / "documents"
    documents_dir.mkdir(parents=True, exist_ok=True)

    destination = documents_dir / source.name

    if destination.exists():
        print("Agent: A file with this name already exists.")
        print("Rename the source file before importing it.")
        return

    try:
        text = extract_text(source)

        if not text.strip():
            print("Agent: No readable text found.")
            return

        import shutil
        shutil.copy2(source, destination)

        initialize_database()

        with get_connection() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS project_documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_name TEXT NOT NULL,
                    file_name TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    imported_at TEXT NOT NULL
                )
            """)

            connection.execute("""
                INSERT INTO project_documents (
                    project_name,
                    file_name,
                    file_path,
                    imported_at
                )
                VALUES (?, ?, ?, datetime('now'))
            """, (
                project_name,
                source.name,
                str(destination)
            ))

        print("Agent: Project document imported successfully.")
        print(f"Project: {project_name}")
        print(f"Stored at: {destination}")

    except Exception as error:
        print(f"Agent: Import failed: {error}")
