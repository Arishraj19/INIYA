# INIYA — Complete A-to-Z Feature Guide

## A — AI Providers & API Keys
INIYA supports both **offline local** and **online cloud** models:
- **Local**: `Ollama` (`http://localhost:11434`), `llama.cpp` (`http://127.0.0.1:8080/v1`)
- **Online**: `Google Gemini`, `OpenRouter`, `NVIDIA NIM`, `Anthropic Claude`, `OpenAI-compatible`

Configure API keys either via Windows environment variables (`GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `NVIDIA_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`) or inside **Settings → API Keys** (stored locally in gitignored `storage/secrets.json`).

## B — Browse & Windows File Explorer Integration
In the left sidebar under **Project Folder**:
- **Browse icon (`FolderOpen`)**: Opens a native Windows folder picker dialog and automatically runs folder analysis.
- **Explorer icon (`ExternalLink`)**: Opens the selected folder directly in Windows File Explorer (`explorer.exe`).
- **Analyze icon (`FolderSearch`)**: Scans file stacks, entrypoints, and codebase hygiene issues.

## C — Claude Skills & Built-in `/docx`, `/excel`, `/pptx`, `/ocr`
Markdown skills live in `skills/*.md` (or Claude-style `skills/<name>/SKILL.md`).
- Click any skill pill (`/docx`, `/excel`, `/pptx`, `/ocr`) in the composer—or type it in your prompt—to auto-attach its instructions.
- Open **Claude Skills** in the sidebar to check installed Office/OCR Python packages (`python-docx`, `openpyxl`, `python-pptx`, `pytesseract`) or create custom `.md` skills.

## D — Execution Modes (`local` / `hybrid` / `online`)
- **local**: Strictly offline (Ollama / llama.cpp). Online APIs are blocked for privacy.
- **hybrid** *(default)*: Allows switching freely between local models and cloud APIs per prompt.
- **online**: Defaults to cloud reasoning (Gemini / Claude / OpenRouter / NVIDIA).

## M — Memory Graph & Token Optimization
Open **Memory Graph** in the sidebar:
- **Graph Map**: Stores compact `Entity ─[relation]→ Target` triples in SQLite (`memory_nodes`, `memory_edges`).
- **Notes**: Saving any memory note automatically indexes key entities into the graph.
- **Token Optimizer (`core/token_optimizer.py`)**: Sends only query-relevant graph triples, compacted workspace metadata, matched skills, and a trimmed conversation window to **any** AI model, displaying exact token savings (`tok (saved N)`) on replies.

## O — Ollama `smollm:135m` Model Download
Open **Settings → Ollama Local Model Download** and click **`smollm:135m`** (or enter any Ollama tag) to download a tiny ~90 MB model suited for 8 GB RAM laptops. Ensure `ollama serve` is running.

## P — Pin Chats, Chat History & Collapsible Panels
- Use **New chat** to start fresh threads; click the **Pin** icon on any thread to keep it under **Pinned**; delete threads with the trash icon.
- Use the top-left and top-right collapse/expand buttons to minimize into Claude Desktop's focused centered canvas.

## S — Simplified MCP Connections
Open the right inspector (**MCP & Logs** tab):
- Toggle any MCP server (`filesystem`, `sqlite`, `git`) **Enabled / Disabled** in one click.
- Click **Test** to verify the runner (`npx`, `uvx`, `python`) exists on `PATH`.
- Use **Quick Add MCP Server** to register a new stdio MCP tool into `config/mcp_servers.json`.

## T — Themes (`Dark`, `Light`, `Modern`, `Classic`)
Click the **Theme** button in the top bar (or open **Settings**) to switch between warm **Dark**, warm ivory **Light**, midnight indigo **Modern**, and crisp studio **Classic**.

## V — Verification & Git Safety
Click **Verify** in the top bar to run `compileall` and `unittest` on the active workspace. Secrets (`key.txt`, `storage/secrets.json`) and runtime databases (`storage/`) are excluded by `.gitignore`.
