# 4b. Backend API Reference (`backend/server.py`)

Base URL: `http://127.0.0.1:8765` (configured in `config/iniya.config.json`).

| Method | Endpoint | Purpose | Request Body |
|---|---|---|---|
| `GET` | `/api/health` | Health check + CPU/RAM metrics | — |
| `GET` | `/api/config` | Read config, provider statuses, MCP servers | — |
| `POST` | `/api/config` | Update `execution_mode` or provider config | `{"execution_mode": "local" \| "hybrid" \| "online"}` |
| `GET` | `/api/tasks` | List SQLite tasks & counts | — |
| `POST` | `/api/tasks` | Create a new SQLite task | `{"title": "..."}` |
| `GET` | `/api/logs` | List recent `execution_logs` entries | — |
| `POST` | `/api/workspace/analyze` | Scan folder stacks, findings, and tree | `{"path": "."}` |
| `POST` | `/api/workspace/file` | Safely read a file inside workspace | `{"workspace": ".", "path": "app.py"}` |
| `POST` | `/api/workspace/diff` | Generate unified diff for proposed content | `{"workspace": ".", "path": "...", "content": "..."}` |
| `POST` | `/api/workspace/apply` | Backup original and write file inside workspace | `{"workspace": ".", "path": "...", "content": "..."}` |
| `POST` | `/api/workspace/verify` | Run `compileall` and `unittest` checks | `{"workspace": "."}` |
| `POST` | `/api/coworker/chat` | Route coworker prompt to configured provider | `{"goal": "...", "workflow": "coworker", "workspace": ".", "provider": "ollama"}` |
