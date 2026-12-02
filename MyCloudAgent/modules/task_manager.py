
from datetime import datetime

from ..memory.memory_manager import load_memory, save_memory


def add_task(title):
    """Add a new task."""

    if not title.strip():
        print("Task cannot be empty.")
        return

    tasks = load_memory()

    tasks.append({
        "title": title.strip(),
        "done": False,
        "created_at": datetime.now().isoformat(
            timespec="seconds"
        )
    })

    save_memory(tasks)
    print("Agent: Task saved successfully.")


def show_tasks():
    """Display all saved tasks."""

    tasks = load_memory()

    if not tasks:
        print("No tasks yet.")
        return

    for number, task in enumerate(tasks, start=1):
        status = "Done" if task["done"] else "Pending"
        print(f'{number}. {task["title"]} [{status}]')


def complete_task(number):
    """Mark a task as completed."""

    tasks = load_memory()

    if 1 <= number <= len(tasks):
        tasks[number - 1]["done"] = True
        save_memory(tasks)
        print("Agent: Task marked as completed.")
    else:
        print("Invalid task number.")
