# INIYA / MyCloudAgent — Project Management Hub

Central project management index following the **5-Part Core Structure** for application engineering, onboarding, and maintenance.

## Core Documentation

| Section | Focus | Document |
|---|---|---|
| **1. Overview & Purpose** | Vision, target users, problem solved, scope | [01-overview-and-purpose.md](docs/01-overview-and-purpose.md) |
| **2. Setup & Installation** | Prerequisites, env vars, Python/Backend/Tauri build steps | [02-setup-and-installation.md](docs/02-setup-and-installation.md) |
| **3. Architecture & Data Flow** | System diagram, folder layout, request/SQLite flow | [03-architecture-and-data-flow.md](docs/03-architecture-and-data-flow.md) |
| **4. Features & Usage Guide** | Focused workflow, API, desktop/CLI, and MCP guides | [04-features-and-usage-guide.md](docs/04-features-and-usage-guide.md) |
| **5. Testing, Deployment & Maintenance** | Test suite, release flow, known issues, ownership | [05-testing-deployment-and-maintenance.md](docs/05-testing-deployment-and-maintenance.md) |

---

## Current Delivery Status

| Track | Component | Status | Owner |
|---|---|---|---|
| **Core Backend** | `core/`, `backend/server.py`, `database/db.py` | Implemented & Tested | Backend / Core |
| **Local AI** | `ai/ollama_provider.py`, `core/providers.py` | Implemented (Ollama verified offline; Cloud API via env) | AI Routing |
| **Desktop (Legacy/Active)** | `app.py` (PyQt5), `agent.py` (CLI) | Working & Tested | Desktop / CLI |
| **Desktop (Next-Gen)** | `desktop/` (Tauri v2 + React + Tailwind) | Scaffolded (needs Node.js + Rust on host to build) | Frontend / Tauri |
| **MCP Integrations** | `config/mcp_servers.json`, `core/mcp_registry.py` | Config & Registry ready (servers disabled by default) | Integrations |
