# INIYA

MyCloudAgent is a Windows-first local AI engineering assistant featuring a PyQt5 desktop app (`app.py`), an interactive CLI (`agent.py`), local Ollama inference (`ai/ollama_provider.py`), and SQLite persistence (`database/db.py` and `MyCloudAgent/`).

## Features

- **PyQt5 Desktop App (`app.py`)**: Dashboard, thread-safe Ollama AI Workspace, SQLite Tasks, and Runtime Settings.
- **CLI & Knowledge Tools (`agent.py`, `MyCloudAgent/`)**: Task management, project workspaces, and TXT/PDF/DOCX document import and keyword search.
- **SQLite Persistence (`database/db.py`)**: Tasks and `execution_logs` audit trail.
- **System Spec**: See [MASTER_SYSTEM_PROMPT.md](MASTER_SYSTEM_PROMPT.md) and [ARCHITECTURE.md](ARCHITECTURE.md).
- **Project Management & Docs**: Start at [PROJECT_MANAGEMENT.md](PROJECT_MANAGEMENT.md) (5-part structure under `docs/`).

## Setup

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Usage

- **Unified INIYA Window (Backend + React UI in one app)**: `python iniya_desktop.py` (or run `run_iniya_desktop.bat`)
- **Legacy PyQt5 Desktop App**: `python app.py` (or run `run_mycloudagent.bat`)
- **CLI Agent**: `python agent.py`
- **Tests**: `python -m unittest discover -s tests -v`
