
import json
from pathlib import Path


# Find the main project folder: D:\MyCloudAgent
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Existing memory file
MEMORY_FILE = PROJECT_ROOT / "memory.json"


def load_memory():
    """Load saved tasks from JSON."""

    if not MEMORY_FILE.exists():
        return []

    try:
        data = json.loads(
            MEMORY_FILE.read_text(encoding="utf-8")
        )

        if not isinstance(data, list):
            print("Memory data must be a list.")
            return []

        return data

    except (json.JSONDecodeError, OSError) as error:
        print(f"Memory could not be read: {error}")
        return []


def save_memory(tasks):
    """Save tasks into JSON."""

    MEMORY_FILE.write_text(
        json.dumps(tasks, indent=4),
        encoding="utf-8"
    )
