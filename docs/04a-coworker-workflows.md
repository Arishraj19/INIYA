# 4a. Coworker Workflows

INIYA structures engineering work around **EXPLORE → PLAN → ACT → VERIFY**.

## 1. Analyze & Maintain a Project Folder

1. Enter or select a workspace path in the Tauri left sidebar (or call `POST /api/workspace/analyze`).
2. `analyze_project_folder()` scans up to 2,000 non-ignored files and reports:
   - **Detected Stacks**: `Python`, `Node / TypeScript`, `Rust / Tauri`, `SQLite`.
   - **Entrypoints**: e.g. `app.py`, `agent.py`, `main.py`, `backend/server.py`, `desktop/package.json`.
   - **Hygiene Findings**: Missing `.gitignore`, local secret files (`key.txt` / `.env`), stale `*_backup.py` files in source folders, or missing `tests/`.
   - **Interactive Tree**: Click any file in the right pane to inspect its contents via `/api/workspace/file`.

## 2. Restructure Codebase & Idea → Real-Time App Build

1. Select **Restructure Codebase** or **Idea → Real-Time App** in the sidebar.
2. Submit your prompt; `build_coworker_messages()` injects the live workspace analysis context into the selected provider (`Ollama`, `llama.cpp`, `Claude API`, or `OpenAI`).
3. Review generated plans/code in the **Artifacts** pane.
4. Preview diffs (`/api/workspace/diff`), apply edits with automatic `storage/backups/` snapshots (`/api/workspace/apply`), and run **Verify** (`/api/workspace/verify`).
