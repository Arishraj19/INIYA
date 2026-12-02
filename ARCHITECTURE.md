# INIYA / MyCloudAgent — Claude Desktop + Coworker Architecture

## 1. Overview

INIYA evolves MyCloudAgent into a **Claude Desktop + Claude Code style AI Engineering Coworker** tuned for a **Windows 11 / 8 GB RAM** laptop:

- **Desktop Shell (`desktop/`)**: **Tauri v2** (Rust + Windows Edge WebView2, ~60 MB idle RAM) + **React + TypeScript + Tailwind CSS**.
- **Coworker Engine (`core/`, `backend/`)**: Lightweight Python JSON/HTTP service (`http://127.0.0.1:8765`) handling:
  - Project folder scanning, stack detection, health/hygiene checks, and restructuring plans (`core/coworker.py`).
  - Unified AI routing across **Ollama**, **llama.cpp** (OpenAI-compatible), and **Cloud APIs** (**Anthropic Claude** / OpenAI) (`core/providers.py`).
  - **MCP (Model Context Protocol)** server registry & permissioned tool execution (`core/mcp_registry.py`).
  - **SQLite Audit & Tasks** (`database/db.py`).
- **Legacy / Fallback Desktop UI**: `app.py` (PyQt5) and `agent.py` (CLI) remain functional and untouched.

---

## 2. Claude Desktop & Claude Code Feature Mapping

| Feature | Implementation in INIYA |
|---|---|
| **3-Pane Claude Desktop Layout** | Left Sidebar (Projects, Mode, Status) · Center Coworker Chat · Right Artifacts & Workspace Panel |
| **Coworker Folder Analysis** | `POST /api/workspace/analyze` inspects files, detects stacks, flags secrets/backups/missing configs |
| **Restructure & Code Maintenance** | `EXPLORE → PLAN → ACT → VERIFY` workflow with diff preview before file writes |
| **Idea → Real-Time App Build** | Structured project blueprint + scaffold generation + live file tree & verification output |
| **Local + API Model Switching** | Mode pill (`Local` / `Hybrid` / `Online`) switching Ollama, `llama.cpp`, and Claude API |
| **Artifacts Pane** | Right-hand drawer rendering generated code, diffs, folder analysis reports, and live logs |
| **MCP Integrations** | Configured in `config/mcp_servers.json` with per-server `enabled` and `permissions` (`read`/`write`/`exec`) |

---

## 3. Configuration Files

- `config/iniya.config.json`: Execution mode, RAM budget, Ollama / llama.cpp / Claude API endpoints, coworker safety rules, and verification hooks.
- `config/mcp_servers.json`: Declarative MCP server definitions (stdio commands, args, env var names, allowed roots).

> **Security**: Never place raw API keys in `config/iniya.config.json` or `config/mcp_servers.json`. Reference environment variable names (e.g., `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`) only.

---

## 4. Prerequisites to Build & Run the Tauri v2 Desktop App (Windows 11)

1. **Install Node.js LTS** (includes `npm`):
   ```powershell
   winget install OpenJS.NodeJS.LTS
   ```
2. **Install Rust Toolchain (`rustup` + MSVC Build Tools)**:
   ```powershell
   winget install Rustlang.Rustup
   ```
   *(Ensure Visual Studio C++ Build Tools and Edge WebView2 are installed—WebView2 is built into Windows 11.)*
3. **Start the Python Coworker Backend**:
   ```powershell
   python -m backend.server
   ```
4. **Install Frontend Packages & Launch Tauri Dev Window**:
   ```powershell
   cd desktop
   npm install
   npm run tauri dev
   ```
