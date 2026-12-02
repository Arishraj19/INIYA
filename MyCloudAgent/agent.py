"""Interactive CLI loop for MyCloudAgent."""

from datetime import datetime

from MyCloudAgent.knowledge.knowledge_search import (
    display_documents,
    search_and_display,
)
from MyCloudAgent.knowledge.project_search import (
    list_project_documents,
    search_project,
)
from MyCloudAgent.memory.memory_manager import load_memory, save_memory
from MyCloudAgent.tools.document_pipeline import import_and_process_document
from MyCloudAgent.tools.project_document_manager import import_project_document
from MyCloudAgent.tools.project_manager import create_project, list_projects


def _strip_quotes(value: str) -> str:
    """Remove matching surrounding single or double quotes from a path."""
    cleaned = value.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ("'", '"'):
        return cleaned[1:-1]
    return cleaned


def show_tasks(tasks: list[dict]) -> None:
    if not tasks:
        print("No tasks yet.")
        return

    for number, task in enumerate(tasks, start=1):
        status = "Done" if task.get("done") else "Pending"
        print(f'{number}. {task["title"]} [{status}]')


def show_help() -> None:
    print("""
=== MyCloudAgent Commands ===

TASK MANAGEMENT
add                 Create a task
list                View saved tasks
done                Complete a task

DOCUMENT MANAGEMENT
import <file_path>  Import PDF, DOCX or TXT
documents           List stored documents
search <keyword>    Search all documents

PROJECT MANAGEMENT
projects            List all projects
create_project      Create a new project
search_project      Search inside a project
import_project_doc  Import document into a project
list_project_docs   List project documents

GENERAL
help                Show commands
exit                Close the agent
""")


def run_agent() -> None:
    tasks = load_memory()

    print("\n=== MyCloudAgent ===")
    print("Your personal AI agent")
    show_help()

    while True:
        user_input = input("\nMyCloudAgent> ").strip()

        if not user_input:
            continue

        parts = user_input.split(maxsplit=1)
        command = parts[0].lower()
        argument = parts[1].strip() if len(parts) > 1 else ""

        if command == "add":
            title = input("Enter your task: ").strip()
            if title:
                tasks.append({
                    "title": title,
                    "done": False,
                    "created_at": datetime.now().isoformat(timespec="seconds"),
                })
                save_memory(tasks)
                print("Agent: Task saved successfully.")

        elif command == "list":
            show_tasks(tasks)

        elif command == "done":
            show_tasks(tasks)
            try:
                number = int(input("Completed task number: "))
                if 1 <= number <= len(tasks):
                    tasks[number - 1]["done"] = True
                    save_memory(tasks)
                    print("Agent: Task marked as completed.")
                else:
                    print("Invalid task number.")
            except ValueError:
                print("Enter a valid number.")

        elif command == "import":
            if not argument:
                print('Usage: import "D:\\path\\to\\document.pdf"')
                continue
            import_and_process_document(_strip_quotes(argument))

        elif command == "documents":
            display_documents()

        elif command == "search":
            if argument:
                search_and_display(argument)
            else:
                print("Usage: search ambulance")

        elif command == "projects":
            list_projects()

        elif command == "create_project":
            project_name = input("Enter project name: ").strip()
            create_project(project_name)

        elif command == "search_project":
            search_parts = argument.split(maxsplit=1)
            if len(search_parts) == 2:
                project_name, keyword = search_parts
                search_project(project_name, keyword)
            else:
                print("Usage: search_project LifeLink ambulance")

        elif command == "import_project_doc":
            project_name = input("Enter project name: ").strip()
            file_path = _strip_quotes(input("Enter document path: "))
            import_project_document(project_name, file_path)

        elif command == "list_project_docs":
            project_name = input("Enter project name: ").strip()
            list_project_documents(project_name)

        elif command == "help":
            show_help()

        elif command == "exit":
            save_memory(tasks)
            print("Agent: Your progress is saved. Goodbye!")
            break

        else:
            print("Unknown command. Type 'help'.")


if __name__ == "__main__":
    run_agent()
