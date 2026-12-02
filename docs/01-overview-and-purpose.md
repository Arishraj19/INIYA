# 1. Overview & Purpose

## What the Application Does

**INIYA (MyCloudAgent)** is an AI engineering coworker and personal technical workspace built for **Windows 11**. It combines:

- **Project Folder Analysis & Maintenance**: Scans local codebases, detects technology stacks, inspects files, and surfaces hygiene/security issues (missing `.gitignore`, exposed secret files, backup clutter, missing tests).
- **Safe Code Restructuring & Real-Time App Building**: Follows an `EXPLORE → PLAN → ACT → VERIFY` loop with unified diff previews, automatic backups before overwriting files, and automated `compileall` / `unittest` verification.
- **Hybrid AI Routing**: Runs offline with local **Ollama** or **llama.cpp** models on an ~8 GB RAM budget, and supports **Anthropic Claude** or **OpenAI-compatible** APIs when explicitly configured.
- **Task, Document & Learning Management**: Tracks tasks and audit logs in SQLite (`storage/mycloudagent.db`) alongside CLI document/project search (`MyCloudAgent/`).

## Who It Is For

- **Solo Developers & Students (B.Tech CS)** working on ~8 GB RAM Windows laptops who need both an offline-capable local assistant and structured project engineering workflows.
- **Engineers** wanting a Claude Desktop + Claude Code style 3-pane workspace with transparent diffs, backups, and MCP extensibility.

## Why It Exists

Standard chat UIs lack persistent project awareness, safe file editing, verification gates, and low-RAM local/online routing. INIYA bridges local models, cloud reasoning, SQLite auditability, and desktop tooling into one maintainable workspace.
