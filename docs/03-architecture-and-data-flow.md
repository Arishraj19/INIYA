# 3. Architecture & Data Flow

## High-Level System Diagram

```mermaid
flowchart TD
    UI_Tauri["Tauri v2 + React UI (desktop/)"] -->|"HTTP JSON :8765"| Backend["ThreadingHTTPServer (backend/server.py)"]
    UI_PyQt["PyQt5 App (app.py)"] -->|"Direct Python calls"| Ollama["OllamaProvider (ai/ollama_provider.py)"]
    UI_PyQt --> DB["SQLite (database/db.py)"]
    CLI["CLI Agent (agent.py / MyCloudAgent/)"] --> DocDB["SQLite Docs (storage/database/agent.db)"]
    CLI --> MemJSON["Legacy Tasks (memory.json)"]

    Backend --> Config["Config & Env Keys (core/config.py)"]
    Backend --> Coworker["Folder Analyzer / Diff / Verify (core/coworker.py)"]
    Backend --> Router["AI Provider Router (core/providers.py)"]
    Backend --> MCP["MCP Registry (core/mcp_registry.py)"]
    Backend --> DB

    Router -->|"Local Mode"| Ollama
    Router -->|"Local GGUF"| LlamaCpp["llama.cpp Server"]
    Router -->|"Online / Hybrid Mode"| Cloud["Anthropic Claude / OpenAI API"]
```

## Folder Structure

```text
.
├── app.py                     # PyQt5 desktop application (thread-safe via pyqtSignal)
├── agent.py                   # CLI launcher -> MyCloudAgent.agent.run_agent
├── pyproject.toml             # Project metadata & dependencies
├── requirements.txt           # Pinned Python dependencies
├── MASTER_SYSTEM_PROMPT.md    # Operating rules & architecture specification
├── PROJECT_MANAGEMENT.md      # Project management hub
├── ARCHITECTURE.md            # Tauri v2 + Coworker architectural blueprint
├── config/
│   ├── iniya.config.json      # Modes, RAM budget, provider endpoints, hooks
│   └── mcp_servers.json       # Declarative MCP server definitions
├── core/
│   ├── config.py              # Config load/save & env-only API key resolution
│   ├── coworker.py            # Folder scan, read, diff, backup-apply, verify
│   ├── mcp_registry.py        # MCP server config loader
│   └── providers.py           # Ollama / llama.cpp / Claude / OpenAI routing
├── backend/
│   └── server.py              # Local HTTP JSON API dispatcher & server
├── ai/
│   └── ollama_provider.py     # Ollama REST client (/api/tags, /api/chat)
├── database/
│   └── db.py                  # SQLite tasks & execution_logs (storage/mycloudagent.db)
├── MyCloudAgent/              # CLI, JSON memory, document & project tools
├── desktop/                   # Tauri v2 (src-tauri/) + React/Tailwind (src/)
├── docs/                      # Focused 5-part project documentation
├── tests/                     # Unit tests (test_core.py, test_coworker_backend.py)
└── storage/                   # Runtime DBs, documents, projects, backups (gitignored)
```

## Request & Data Flow

1. **User Action (Tauri UI / PyQt5 / CLI)**: User selects a project folder, workflow (`coworker`, `analyze`, `restructure`, `idea_to_app`), or chat prompt.
2. **Backend Dispatch (`backend/server.py`)**: `handle_api_request()` validates inputs and calls the appropriate `core/` module.
3. **Workspace Safety (`core/coworker.py`)**: `_resolve_safe_path()` blocks directory traversal (`..` outside workspace); `apply_file_change()` copies existing targets to `storage/backups/` before writing.
4. **AI Routing (`core/providers.py`)**: `route_chat()` checks `execution_mode` (`local` blocks cloud providers), routes to Ollama / `llama.cpp` / Claude / OpenAI, and returns `{provider, model, reply}`.
5. **Audit Trail (`database/db.py`)**: Tasks and operations (`ai_chat`, `workspace_analyzed`, `workspace_file_applied`, `workspace_verified`, `coworker_*`) are persisted to `storage/mycloudagent.db`.
