# 2. Setup & Installation

## Prerequisites

| Component | Purpose | Required For |
|---|---|---|
| **Python 3.10+** | Core coworker backend, PyQt5 GUI, CLI, tests | All modes |
| **Ollama** (`localhost:11434`) | Local LLM inference (`llama3.2:3b`, `phi3:mini`, `qwen2.5:3b`, etc.) | Local AI mode |
| **Node.js LTS** (`npm`) | React + Vite + Tailwind frontend build | Tauri desktop UI (`desktop/`) |
| **Rust (`rustup` + MSVC Build Tools)** | Tauri v2 native Windows shell | Tauri desktop UI (`desktop/`) |
| **Microsoft Edge WebView2** | Desktop webview runtime (built into Windows 11) | Tauri desktop UI (`desktop/`) |

## Environment Variables

Configure optional cloud providers via environment variables (never store raw keys in `config/*.json` or git):

| Variable | Provider | Config Reference |
|---|---|---|
| `ANTHROPIC_API_KEY` | Anthropic Claude API | `config/iniya.config.json` → `providers.anthropic.api_key_env` |
| `OPENAI_API_KEY` | OpenAI / compatible API | `config/iniya.config.json` → `providers.openai_compatible.api_key_env` |

## Step-by-Step Setup & Run

### 1. Python Environment (Required)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Run the Single Unified INIYA Desktop Window (Recommended — No Rust/MSVC Required)

Build the React frontend once (already built into `desktop/dist/` if you ran `npm.cmd run build`):

```powershell
cd desktop
npm.cmd run build
cd ..
python iniya_desktop.py
# or
.\run_iniya_desktop.bat
```

This starts the Python backend (`backend/server.py`) in-process and opens the Claude Desktop-style UI in its own native Windows window (`PyQtWebEngine`).

### 3. Legacy PyQt5 App or CLI

```powershell
# PyQt5 Desktop App
python app.py
# or
.\run_mycloudagent.bat

# Interactive CLI
python agent.py
```

### 4. Standalone HTTP Backend / Tauri v2 Dev Mode (Optional)

```powershell
python -m backend.server
# or
.\run_iniya_backend.bat
```

Listens on `http://127.0.0.1:8765` (configured in `config/iniya.config.json`).

### 4. Build & Launch the Tauri v2 Desktop Shell (`desktop/`)

If Node.js and Rust are not yet installed on Windows 11:

```powershell
winget install OpenJS.NodeJS.LTS
winget install Rustlang.Rustup
```

Then install frontend dependencies and launch Tauri:

```powershell
cd desktop
npm install
npm run tauri dev
```

For a production release bundle:

```powershell
cd desktop
npm run tauri build
```
