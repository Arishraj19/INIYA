"""Lightweight local HTTP JSON API connecting INIYA Desktop UI to core modules."""

import json
import mimetypes
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from ai.ollama_provider import OllamaProvider
from core.config import PROJECT_ROOT, load_config, save_config, save_local_secret
from core.coworker import (
    analyze_project_folder,
    apply_file_change,
    extract_proposed_edits,
    launch_workspace_app,
    preview_file_diff,
    read_workspace_file,
    run_workspace_verification,
)
from core.mcp_registry import add_mcp_server, list_mcp_servers, test_mcp_server, toggle_mcp_server
from core.memory_graph import index_memory_to_graph, link_memory_relation, query_memory_graph
from core.office_tools import get_office_ocr_capabilities
from core.providers import get_provider_statuses, route_chat
from core.skills import load_skills, match_skills_for_prompt, save_custom_skill
from core.token_optimizer import optimize_coworker_context
from database.db import (
    add_memory,
    add_task,
    delete_memory,
    delete_memory_node,
    get_memory_graph,
    get_task_counts,
    init_db,
    list_execution_logs,
    list_memories,
    list_tasks,
    log_execution,
)

FRONTEND_DIST_DIR = PROJECT_ROOT / "desktop" / "dist"


def resolve_static_asset(request_path: str, dist_dir: Path = FRONTEND_DIST_DIR) -> tuple[Path, str] | None:
    """Resolve a static frontend asset inside `dist_dir` with SPA fallback."""
    if not dist_dir.is_dir():
        return None
    clean = urlparse(request_path).path.lstrip("/") or "index.html"
    dist_root = dist_dir.resolve()
    candidate = (dist_root / clean).resolve()
    try:
        candidate.relative_to(dist_root)
    except ValueError:
        return None
    if not candidate.is_file():
        candidate = (dist_root / "index.html").resolve()
        if not candidate.is_file():
            return None
    mime, _ = mimetypes.guess_type(str(candidate))
    return candidate, (mime or "application/octet-stream")


def _system_metrics() -> dict[str, Any]:
    try:
        import psutil  # type: ignore

        vm = psutil.virtual_memory()
        return {
            "cpu_percent": psutil.cpu_percent(interval=None),
            "ram_total_gb": round(vm.total / (1024**3), 2),
            "ram_used_gb": round(vm.used / (1024**3), 2),
            "ram_percent": vm.percent,
        }
    except Exception:
        return {}


def _browse_folder_native(initial_dir: str) -> str:
    """Open a native folder picker dialog in an isolated subprocess to stay thread-safe."""
    script = (
        "import tkinter as tk; from tkinter import filedialog; "
        "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True); "
        f"p = filedialog.askdirectory(initialdir={json.dumps(initial_dir)}); "
        "print(p or '')"
    )
    proc = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        timeout=120,
    )
    return proc.stdout.strip()


def handle_api_request(method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
    """Pure request dispatcher so endpoints can be unit-tested without binding a socket."""
    parsed = urlparse(path).path
    payload = body or {}

    if method == "GET" and parsed == "/api/health":
        return 200, {"status": "ok", "app": "INIYA", "metrics": _system_metrics()}

    if method == "GET" and parsed == "/api/config":
        cfg = load_config()
        return 200, {
            "config": cfg,
            "providers": get_provider_statuses(cfg),
            "mcp_servers": list_mcp_servers(),
            "skills": load_skills(),
            "office": get_office_ocr_capabilities(),
        }

    if method == "POST" and parsed == "/api/config":
        updated = save_config(payload)
        log_execution("config_updated", details=f"mode={updated.get('execution_mode')}")
        return 200, {"config": updated, "providers": get_provider_statuses(updated)}

    if method == "POST" and parsed == "/api/config/secret":
        env_name = str(payload.get("env_name", "")).strip()
        api_key = str(payload.get("api_key", ""))
        if not env_name:
            return 400, {"error": "env_name is required."}
        save_local_secret(env_name, api_key)
        log_execution("secret_updated", details=f"env={env_name}")
        return 200, {"saved": True, "providers": get_provider_statuses()}

    if method == "POST" and parsed == "/api/ollama/pull":
        model_name = str(payload.get("model", "smollm:135m")).strip()
        cfg = load_config()
        base_url = cfg["providers"]["ollama"].get("base_url", "http://localhost:11434")
        ollama = OllamaProvider(base_url=base_url)
        try:
            res = ollama.pull_model(model_name)
            log_execution("ollama_pull", provider="ollama", model=model_name, success=True)
            return 200, {"pulled": model_name, "result": res, "providers": get_provider_statuses(cfg)}
        except Exception as exc:
            log_execution("ollama_pull", provider="ollama", model=model_name, success=False, details=str(exc)[:200])
            return 502, {"error": str(exc)}

    if method == "POST" and parsed == "/api/workspace/analyze":
        target = payload.get("path") or str(PROJECT_ROOT)
        cfg = load_config()
        ignored = cfg.get("coworker", {}).get("ignored_dirs")
        analysis = analyze_project_folder(Path(target), ignored_dirs=ignored)
        log_execution("workspace_analyzed", project_id=analysis["workspace"])
        return 200, analysis

    if method == "POST" and parsed == "/api/workspace/browse":
        initial = str(Path(payload.get("initial_dir") or PROJECT_ROOT).expanduser().resolve())
        selected = _browse_folder_native(initial)
        return 200, {"path": selected}

    if method == "POST" and parsed == "/api/workspace/open_explorer":
        target = Path(payload.get("path") or PROJECT_ROOT).expanduser().resolve()
        if not target.exists():
            return 404, {"error": f"Path does not exist: {target}"}
        if sys.platform == "win32":
            subprocess.Popen(["explorer", str(target)])
        return 200, {"opened": str(target)}

    if method == "POST" and parsed == "/api/workspace/file":
        workspace = payload.get("workspace") or str(PROJECT_ROOT)
        rel_path = str(payload.get("path", "")).strip()
        if not rel_path:
            return 400, {"error": "File path is required."}
        return 200, read_workspace_file(workspace, rel_path)

    if method == "POST" and parsed == "/api/workspace/diff":
        workspace = payload.get("workspace") or str(PROJECT_ROOT)
        rel_path = str(payload.get("path", "")).strip()
        new_content = str(payload.get("content", ""))
        if not rel_path:
            return 400, {"error": "File path is required."}
        return 200, preview_file_diff(workspace, rel_path, new_content)

    if method == "POST" and parsed == "/api/workspace/apply":
        workspace = payload.get("workspace") or str(PROJECT_ROOT)
        rel_path = str(payload.get("path", "")).strip()
        new_content = str(payload.get("content", ""))
        if not rel_path:
            return 400, {"error": "File path is required."}
        result = apply_file_change(workspace, rel_path, new_content)
        log_execution("workspace_file_applied", project_id=str(workspace), files_affected=[rel_path], success=True)
        return 200, result

    if method == "POST" and parsed == "/api/workspace/verify":
        workspace = payload.get("workspace") or str(PROJECT_ROOT)
        result = run_workspace_verification(workspace)
        log_execution("workspace_verified", project_id=str(workspace), success=bool(result.get("passed")))
        return 200, result

    if method == "POST" and parsed == "/api/workspace/launch":
        workspace = payload.get("workspace") or str(PROJECT_ROOT)
        entry = payload.get("entry")
        launched = launch_workspace_app(workspace, entry=str(entry) if entry else None)
        log_execution("workspace_app_launched", project_id=str(workspace), details=launched["launched"], success=True)
        return 200, launched

    if method == "GET" and parsed == "/api/tasks":
        return 200, {"tasks": list_tasks(50), "counts": get_task_counts()}

    if method == "POST" and parsed == "/api/tasks":
        title = str(payload.get("title", "")).strip()
        if not title:
            return 400, {"error": "Task title is required."}
        task_id = add_task(title)
        log_execution("task_added", task_id=task_id, details=title)
        return 201, {"id": task_id, "tasks": list_tasks(50), "counts": get_task_counts()}

    if method == "GET" and parsed == "/api/logs":
        return 200, {"logs": list_execution_logs(50)}

    if method == "GET" and parsed == "/api/memory":
        return 200, {"memories": list_memories(50), "graph": get_memory_graph()}

    if method == "POST" and parsed == "/api/memory":
        content = str(payload.get("content", "")).strip()
        category = str(payload.get("category", "general")).strip() or "general"
        if not content:
            return 400, {"error": "Memory content is required."}
        mem_id = add_memory(content, category=category)
        index_memory_to_graph(content, category=category)
        log_execution("memory_added", details=content[:120])
        return 201, {"id": mem_id, "memories": list_memories(50), "graph": get_memory_graph()}

    if method == "POST" and parsed == "/api/memory/delete":
        mem_id = payload.get("id")
        if mem_id is None:
            return 400, {"error": "Memory id is required."}
        delete_memory(int(mem_id))
        log_execution("memory_deleted", details=f"id={mem_id}")
        return 200, {"memories": list_memories(50), "graph": get_memory_graph()}

    if method == "GET" and parsed == "/api/memory/graph":
        return 200, get_memory_graph()

    if method == "POST" and parsed == "/api/memory/graph":
        src = str(payload.get("source", "")).strip()
        rel = str(payload.get("relation", "relates_to")).strip()
        tgt = str(payload.get("target", "")).strip()
        if not src or not tgt:
            return 400, {"error": "Source and target labels are required."}
        created = link_memory_relation(src, rel, tgt, summary=str(payload.get("summary", "")))
        return 201, {"created": created, "graph": get_memory_graph()}

    if method == "POST" and parsed == "/api/memory/graph/delete":
        node_id = payload.get("node_id")
        if node_id is None:
            return 400, {"error": "node_id is required."}
        delete_memory_node(int(node_id))
        return 200, {"graph": get_memory_graph()}

    if method == "GET" and parsed == "/api/skills":
        return 200, {"skills": load_skills(), "office": get_office_ocr_capabilities()}

    if method == "POST" and parsed == "/api/skills":
        name = str(payload.get("name", "")).strip()
        desc = str(payload.get("description", "")).strip()
        body_text = str(payload.get("instructions", "")).strip()
        cmd = payload.get("command")
        if not name or not body_text:
            return 400, {"error": "Skill name and instructions are required."}
        created = save_custom_skill(name, desc, body_text, command=str(cmd) if cmd else None)
        return 201, {"created": created, "skills": load_skills()}

    if method == "GET" and parsed == "/api/mcp":
        return 200, {"mcp_servers": list_mcp_servers()}

    if method == "POST" and parsed == "/api/mcp/toggle":
        name = str(payload.get("name", "")).strip()
        enabled = bool(payload.get("enabled", False))
        return 200, {"mcp_servers": toggle_mcp_server(name, enabled)}

    if method == "POST" and parsed == "/api/mcp/add":
        name = str(payload.get("name", "")).strip()
        command = str(payload.get("command", "")).strip()
        args = payload.get("args") or []
        if isinstance(args, str):
            args = [a for a in args.split() if a]
        perms = payload.get("permissions") or ["read"]
        desc = str(payload.get("description", ""))
        servers = add_mcp_server(name, command, args=args, permissions=perms, description=desc)
        return 201, {"mcp_servers": servers}

    if method == "POST" and parsed == "/api/mcp/test":
        name = str(payload.get("name", "")).strip()
        return 200, test_mcp_server(name)

    if method == "POST" and parsed == "/api/coworker/chat":
        goal = str(payload.get("goal", "")).strip()
        workflow = str(payload.get("workflow", "coworker"))
        workspace = payload.get("workspace")
        provider_name = payload.get("provider")
        model = payload.get("model")
        explicit_skills = payload.get("skills") or []
        history = payload.get("history") or []
        permission_mode = str(payload.get("permission_mode", "manual")).lower()

        if not goal:
            return 400, {"error": "Prompt/goal is required."}

        cfg = load_config()
        analysis = analyze_project_folder(workspace) if workspace else None
        matched_skills = match_skills_for_prompt(goal, explicit_names=explicit_skills)
        graph_ctx = query_memory_graph(goal)
        raw_memories = list_memories(30)

        optimized = optimize_coworker_context(
            goal,
            workflow=workflow,
            analysis=analysis,
            raw_memories=raw_memories,
            graph_context=graph_ctx,
            matched_skills=matched_skills,
            history=history,
            token_budget=int(cfg.get("coworker", {}).get("token_budget", 1800)),
        )
        messages = payload.get("messages") or optimized["messages"]

        try:
            result = route_chat(messages, provider_name=provider_name, model=model, config=cfg)
            proposed_edits = extract_proposed_edits(result["reply"])
            applied_edits: list[dict[str, Any]] = []
            verification: dict[str, Any] | None = None

            if permission_mode == "auto" and proposed_edits and workspace:
                for edit in proposed_edits:
                    try:
                        applied = apply_file_change(workspace, edit["path"], edit["content"])
                        applied_edits.append(applied)
                    except Exception as edit_exc:
                        applied_edits.append({"path": edit["path"], "written": False, "error": str(edit_exc)})
                if any(item.get("written") for item in applied_edits):
                    verification = run_workspace_verification(workspace)

            result["attached_skills"] = [s["command"] for s in matched_skills]
            result["proposed_edits"] = proposed_edits
            result["applied_edits"] = applied_edits
            result["verification"] = verification
            result["permission_mode"] = permission_mode
            result["token_stats"] = {
                **optimized["token_stats"],
                "graph_triples_used": len(graph_ctx["triples"]),
                "graph_tokens_saved": graph_ctx["tokens_saved"],
            }
            log_execution(
                f"coworker_{workflow}",
                provider=result["provider"],
                model=result["model"],
                project_id=str(workspace) if workspace else None,
                success=True,
            )
            return 200, result
        except Exception as exc:
            log_execution(
                f"coworker_{workflow}",
                provider=provider_name,
                model=model,
                project_id=str(workspace) if workspace else None,
                success=False,
                details=str(exc)[:200],
            )
            return 502, {"error": str(exc)}

    return 404, {"error": f"Route not found: {method} {parsed}"}


class IniyaRequestHandler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, data: dict[str, Any]) -> None:
        encoded = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(encoded)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self._send_json(204, {})

    def do_GET(self) -> None:  # noqa: N802
        try:
            parsed_path = urlparse(self.path).path
            if parsed_path.startswith("/api/"):
                status, data = handle_api_request("GET", self.path)
                self._send_json(status, data)
                return

            asset = resolve_static_asset(self.path)
            if asset is None:
                self._send_json(
                    404,
                    {"error": "Frontend bundle not found. Run 'npm run build' in desktop/."},
                )
                return

            file_path, mime = asset
            content = file_path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        except Exception as exc:
            self._send_json(500, {"error": str(exc)})

    def do_POST(self) -> None:  # noqa: N802
        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            body = json.loads(raw.decode("utf-8")) if raw else {}
            status, data = handle_api_request("POST", self.path, body)
            self._send_json(status, data)
        except FileNotFoundError as exc:
            self._send_json(404, {"error": str(exc)})
        except PermissionError as exc:
            self._send_json(403, {"error": str(exc)})
        except KeyError as exc:
            self._send_json(404, {"error": str(exc)})
        except Exception as exc:
            self._send_json(500, {"error": str(exc)})

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


def start_background_server(host: str | None = None, port: int | None = None) -> tuple[ThreadingHTTPServer, str]:
    """Start the INIYA HTTP server on a daemon thread and return `(server, base_url)`."""
    init_db()
    cfg = load_config()
    bind_host = host or cfg["backend"].get("host", "127.0.0.1")
    bind_port = int(cfg["backend"].get("port", 8765) if port is None else port)
    server = ThreadingHTTPServer((bind_host, bind_port), IniyaRequestHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    actual_host, actual_port = server.server_address[:2]
    return server, f"http://{actual_host}:{actual_port}"


def serve() -> None:
    init_db()
    cfg = load_config()
    host = cfg["backend"].get("host", "127.0.0.1")
    port = int(cfg["backend"].get("port", 8765))
    server = ThreadingHTTPServer((host, port), IniyaRequestHandler)
    print(f"INIYA backend listening on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    serve()
