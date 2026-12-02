"""Lightweight local HTTP JSON API connecting Tauri/React UI to INIYA core."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from core.config import PROJECT_ROOT, load_config, save_config
from core.coworker import (
    analyze_project_folder,
    apply_file_change,
    build_coworker_messages,
    preview_file_diff,
    read_workspace_file,
    run_workspace_verification,
)
from core.mcp_registry import list_mcp_servers
from core.providers import get_provider_statuses, route_chat
from database.db import add_task, get_task_counts, init_db, list_execution_logs, list_tasks, log_execution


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
        }

    if method == "POST" and parsed == "/api/config":
        updated = save_config(payload)
        log_execution("config_updated", details=f"mode={updated.get('execution_mode')}")
        return 200, {"config": updated, "providers": get_provider_statuses(updated)}

    if method == "POST" and parsed == "/api/workspace/analyze":
        target = payload.get("path") or str(PROJECT_ROOT)
        cfg = load_config()
        ignored = cfg.get("coworker", {}).get("ignored_dirs")
        analysis = analyze_project_folder(Path(target), ignored_dirs=ignored)
        log_execution("workspace_analyzed", project_id=analysis["workspace"])
        return 200, analysis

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
        log_execution(
            "workspace_file_applied",
            project_id=str(workspace),
            files_affected=[rel_path],
            success=True,
        )
        return 200, result

    if method == "POST" and parsed == "/api/workspace/verify":
        workspace = payload.get("workspace") or str(PROJECT_ROOT)
        result = run_workspace_verification(workspace)
        log_execution(
            "workspace_verified",
            project_id=str(workspace),
            success=bool(result.get("passed")),
        )
        return 200, result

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

    if method == "POST" and parsed == "/api/coworker/chat":
        goal = str(payload.get("goal", "")).strip()
        workflow = str(payload.get("workflow", "coworker"))
        workspace = payload.get("workspace")
        provider_name = payload.get("provider")
        model = payload.get("model")

        if not goal:
            return 400, {"error": "Prompt/goal is required."}

        analysis = None
        if workspace:
            analysis = analyze_project_folder(workspace)

        messages = payload.get("messages") or build_coworker_messages(
            goal, workflow=workflow, analysis=analysis
        )
        try:
            result = route_chat(messages, provider_name=provider_name, model=model)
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
            status, data = handle_api_request("GET", self.path)
            self._send_json(status, data)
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
        except Exception as exc:
            self._send_json(500, {"error": str(exc)})

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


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
