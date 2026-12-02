"""Simplified MCP (Model Context Protocol) server registry, editor, and health check."""

import json
import shutil
from pathlib import Path
from typing import Any

from core.config import MCP_CONFIG_PATH


def load_mcp_servers(path: Path = MCP_CONFIG_PATH) -> dict[str, Any]:
    """Load MCP server definitions from `config/mcp_servers.json`."""
    if not path.exists():
        return {"mcpServers": {}}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "mcpServers" not in data:
        return {"mcpServers": {}}
    return data


def save_mcp_servers(data: dict[str, Any], path: Path = MCP_CONFIG_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def list_mcp_servers(path: Path = MCP_CONFIG_PATH) -> list[dict[str, Any]]:
    """Return normalized MCP server definitions with binary availability status."""
    servers = load_mcp_servers(path).get("mcpServers", {})
    result: list[dict[str, Any]] = []
    for name, cfg in servers.items():
        cmd = str(cfg.get("command", ""))
        result.append({
            "name": name,
            "enabled": bool(cfg.get("enabled", False)),
            "transport": cfg.get("transport", "stdio"),
            "command": cmd,
            "command_available": bool(cmd and shutil.which(cmd)),
            "args": cfg.get("args", []),
            "permissions": cfg.get("permissions", ["read"]),
            "description": cfg.get("description", ""),
        })
    return result


def toggle_mcp_server(name: str, enabled: bool, path: Path = MCP_CONFIG_PATH) -> list[dict[str, Any]]:
    """One-click enable or disable an MCP server."""
    data = load_mcp_servers(path)
    servers = data.setdefault("mcpServers", {})
    if name not in servers:
        raise KeyError(f"Unknown MCP server: {name}")
    servers[name]["enabled"] = bool(enabled)
    save_mcp_servers(data, path)
    return list_mcp_servers(path)


def add_mcp_server(
    name: str,
    command: str,
    args: list[str] | None = None,
    permissions: list[str] | None = None,
    description: str = "",
    enabled: bool = True,
    path: Path = MCP_CONFIG_PATH,
) -> list[dict[str, Any]]:
    """Add or update an MCP server with minimal required fields."""
    key = name.strip()
    cmd = command.strip()
    if not key or not cmd:
        raise ValueError("Server name and command are required.")
    data = load_mcp_servers(path)
    data.setdefault("mcpServers", {})[key] = {
        "enabled": bool(enabled),
        "transport": "stdio",
        "command": cmd,
        "args": args or [],
        "permissions": permissions or ["read"],
        "description": description.strip(),
    }
    save_mcp_servers(data, path)
    return list_mcp_servers(path)


def test_mcp_server(name: str, path: Path = MCP_CONFIG_PATH) -> dict[str, Any]:
    """Quick preflight check verifying server config and executable availability."""
    servers = load_mcp_servers(path).get("mcpServers", {})
    if name not in servers:
        raise KeyError(f"Unknown MCP server: {name}")
    cfg = servers[name]
    cmd = str(cfg.get("command", ""))
    found_path = shutil.which(cmd) if cmd else None
    return {
        "name": name,
        "enabled": bool(cfg.get("enabled", False)),
        "command": cmd,
        "executable_found": bool(found_path),
        "executable_path": found_path,
        "ready": bool(found_path),
    }
