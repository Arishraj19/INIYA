
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROJECTS_DIR = PROJECT_ROOT / "storage" / "projects"


def create_project(project_name):
    if not project_name.strip():
        print("Agent: Project name cannot be empty.")
        return

    folder_name = project_name.strip().replace(" ", "_")
    project_path = PROJECTS_DIR / folder_name

    if project_path.exists():
        print("Agent: Project already exists.")
        return

    project_path.mkdir(parents=True, exist_ok=True)
    print(f"Agent: Project '{folder_name}' created.")


def list_projects():
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)

    projects = sorted(
        folder.name
        for folder in PROJECTS_DIR.iterdir()
        if folder.is_dir()
    )

    if not projects:
        print("Agent: No projects found.")
        return

    print("\n=== My Projects ===")

    for number, project in enumerate(projects, start=1):
        print(f"{number}. {project}")
