# 5. Testing, Deployment & Maintenance

## Automated Test Cases (`tests/`)

Run all syntax and unit checks from the workspace root:

```powershell
python -m compileall -q app.py agent.py ai core backend database MyCloudAgent tests
python -m unittest discover -s tests -v
```

### Current Test Coverage (13 Tests)

| Test File | Test Class | What It Verifies |
|---|---|---|
| `tests/test_core.py` | `TestDatabaseAndAudit` | SQLite `tasks` CRUD + `execution_logs` recording in isolated temp DB |
| `tests/test_core.py` | `TestOllamaProvider` | Ensures `OllamaProvider.chat()` raises if no model is selected |
| `tests/test_core.py` | `TestChatWidgetSignals` | Offscreen PyQt5 `ChatWidget._handle_reply` updates UI, history, and logs |
| `tests/test_core.py` | `TestPackageImports` | `MyCloudAgent` CLI/task imports, `_strip_quotes`, `read_txt` UTF-8 BOM |
| `tests/test_coworker_backend.py` | `TestCoreConfigAndMCP` | Config load/save validation, env key resolution, `mcp_servers.json` loading |
| `tests/test_coworker_backend.py` | `TestFolderAnalyzerAndRouting` | Folder scan, missing `.gitignore`/backup detection, `local` mode blocking cloud APIs, file read/diff/apply/backup/verify & traversal blocking |
| `tests/test_coworker_backend.py` | `TestBackendDispatcher` | `/api/health`, `/api/tasks`, `/api/workspace/analyze`, `/api/logs`, `/api/workspace/file`, `/api/workspace/diff`, `/api/workspace/apply`, `/api/workspace/verify` |

## Release & Git Workflow

1. Run `compileall` and `unittest` and confirm all checks pass.
2. Verify `git status --short` never stages `key.txt`, `.env`, `storage/`, or `memory.json`.
3. Commit and push to `origin/main` (`https://github.com/Arishraj19/INIYA.git`).
4. For Tauri desktop releases, run `cd desktop; npm run tauri build` after verifying `npm install` and Rust toolchain.

## Known Issues & Roadmap

- **Three legacy persistence stores**: PyQt5/backend uses `storage/mycloudagent.db`, CLI documents use `storage/database/agent.db`, and CLI tasks use `memory.json`. Planned consolidation into `storage/mycloudagent.db`.
- **Tauri desktop build prerequisites**: `desktop/` requires Node.js LTS and Rust (`rustup`) installed on the host before `npm run tauri dev` or `npm run tauri build`.
- **Optional PDF/DOCX readers**: `pypdf` and `python-docx` must be installed in the active Python environment to import `.pdf` or `.docx` files.
- **MCP process spawning**: `core/mcp_registry.py` currently parses/validates `config/mcp_servers.json`; live stdio MCP client tool-calling is planned next.

## Module Ownership

| Area | Files / Directories | Owner |
|---|---|---|
| **Core Config, Routing & Coworker Engine** | `core/`, `config/` | Core Backend Maintainer |
| **HTTP API & SQLite Persistence** | `backend/server.py`, `database/db.py` | API & Data Maintainer |
| **PyQt5 Desktop & CLI** | `app.py`, `agent.py`, `MyCloudAgent/`, `ai/` | Desktop & CLI Maintainer |
| **Tauri v2 + React UI** | `desktop/` | Frontend / Tauri Maintainer |
| **Project Docs & Specs** | `PROJECT_MANAGEMENT.md`, `docs/`, `ARCHITECTURE.md`, `MASTER_SYSTEM_PROMPT.md` | Project Lead |
