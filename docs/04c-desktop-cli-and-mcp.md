# 4c. Desktop, CLI & MCP Guide

## Tauri v2 Desktop UI (`desktop/`)

- **Left Sidebar**: Project folder picker, workflow selector, `local` / `hybrid` / `online` mode toggle, and RAM telemetry.
- **Center Pane**: Coworker chat stream, provider dropdown (`Ollama`, `llama.cpp`, `Claude API`, `OpenAI-Compatible`), and **Verify** button.
- **Right Pane**:
  - **Folder Analysis**: Stacks, findings, and clickable file tree.
  - **Artifacts**: Code, diffs, inspected files, and verification results.
  - **MCP & Logs**: Configured MCP server status and SQLite `execution_logs`.

## PyQt5 Desktop App (`app.py`)

Provides 4 native tabs (`Dashboard`, `AI Workspace`, `Tasks`, `Settings`) backed by `ai/ollama_provider.py` and `database/db.py`, with Qt signal-based thread safety (`pyqtSignal`).

## CLI Agent (`agent.py`)

Supports task management (`add`, `list`, `done`), global documents (`import`, `documents`, `search`), and project workspaces (`projects`, `create_project`, `import_project_doc`, `list_project_docs`, `search_project`).

## MCP Configuration (`config/mcp_servers.json`)

Pre-configured entries (`filesystem`, `sqlite`, `git`) start with `"enabled": false` and `["read"]` permissions. Enable a server only when its runner (`npx` / `uvx`) is installed and needed.
