"""Declarative MCP (Model Context Protocol) server registry."""

import json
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


def list_mcp_servers(path: Path = MCP_CONFIG_PATH) -> list[dict[str, Any]]:
    """Return a normalized list of configured MCP servers."""
    servers = load_mcp_servers(path).get("mcpServers", {})
    result: list[dict[str, Any]] = []
    for name, cfg in servers.items():
        result.append({
            "name": name,
            "enabled": bool(cfg.get("enabled", False)),
            "transport": cfg.get("transport", "stdio"),
            "command": cfg.get("command", ""),
            "args": cfg.get("args", []),
            "permissions": cfg.get("permissions", ["read"]),
            "description": cfg.get("description", ""),
        })
    return result
