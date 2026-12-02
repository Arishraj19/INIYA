
from ..tools.document_reader import extract_text
from ..knowledge.document_database import get_connection


def list_project_documents(project_name):
    project_name = project_name.strip().replace(" ", "_")

    if not project_name:
        print("Agent: Project name is required.")
        return

    with get_connection() as connection:
        results = connection.execute("""
            SELECT file_name, file_path, imported_at
            FROM project_documents
            WHERE project_name = ?
            ORDER BY id DESC
        """, (project_name,)).fetchall()

    if not results:
        print(f"Agent: No documents found in {project_name}.")
        return

    print(f"\n=== Documents in {project_name} ===")

    for number, (file_name, file_path, imported_at) in enumerate(
        results, start=1
    ):
        print(f"\n{number}. {file_name}")
        print(f"   Imported: {imported_at}")
        print(f"   Path: {file_path}")


def search_project(project_name, keyword):
    project_name = project_name.strip().replace(" ", "_")

    if not project_name or not keyword.strip():
        print("Agent: Project name and keyword are required.")
        return

    with get_connection() as connection:
        results = connection.execute("""
            SELECT file_name, file_path
            FROM project_documents
            WHERE project_name = ?
        """, (project_name,)).fetchall()

    if not results:
        print(f"Agent: No documents found in {project_name}.")
        return

    found = False

    print(f"\n=== Search Results: {project_name} ===")

    for file_name, file_path in results:
        try:
            content = extract_text(file_path)

            matching_lines = [
                line.strip()
                for line in content.splitlines()
                if keyword.casefold() in line.casefold()
            ]

            if matching_lines:
                found = True
                print(f"\nDocument: {file_name}")

                for line in matching_lines:
                    print(f"- {line}")

        except Exception as error:
            print(f"Could not read {file_name}: {error}")

    if not found:
        print("Agent: No matching information found.")
