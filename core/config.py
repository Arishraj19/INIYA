"""Configuration loader and saver for INIYA / MyCloudAgent."""

import json
import os
from copy import deepcopy
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config" / "iniya.config.json"
MCP_CONFIG_PATH = PROJECT_ROOT / "config" / "mcp_servers.json"

VALID_MODES = {"local", "hybrid", "online"}

DEFAULT_CONFIG: dict[str, Any] = {
    "app_name": "INIYA",
    "version": "2.1.0",
    "execution_mode": "local",
    "hardware_budget": {
        "system_ram_gb": 8,
        "target_idle_ram_mb": 1800,
        "prefer_quantized_models": True,
    },
    "backend": {"host": "127.0.0.1", "port": 8765},
    "providers": {
        "ollama": {
            "enabled": True,
            "base_url": "http://localhost:11434",
            "default_model": "llama3.2:3b",
            "recommended_models": [
                "llama3.2:3b",
                "phi3:mini",
                "qwen2.5:3b",
                "gemma2:2b",
                "llama3.2:1b",
            ],
        },
        "llama_cpp": {
            "enabled": False,
            "base_url": "http://127.0.0.1:8080/v1",
            "default_model": "local-gguf",
        },
        "anthropic": {
            "enabled": False,
            "base_url": "https://api.anthropic.com/v1",
            "model": "claude-sonnet-4-20250514",
            "api_key_env": "ANTHROPIC_API_KEY",
        },
        "openai_compatible": {
            "enabled": False,
            "base_url": "https://api.openai.com/v1",
            "model": "gpt-4o-mini",
            "api_key_env": "OPENAI_API_KEY",
        },
    },
    "coworker": {
        "default_workspace": ".",
        "require_diff_approval": True,
        "auto_escalate_after_local_failures": 2,
        "ignored_dirs": [
            ".git",
            ".venv",
            "node_modules",
            "__pycache__",
            "target",
            "dist",
            "build",
            "storage",
        ],
        "verification_hooks": [
            "python -m py_compile",
            "python -m unittest discover -s tests -v",
        ],
    },
}


def _deep_merge(base: dict, override: dict) -> dict:
    merged = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_config(path: Path = CONFIG_PATH) -> dict[str, Any]:
    """Load `iniya.config.json`, falling back to defaults for missing keys."""
    if not path.exists():
        return deepcopy(DEFAULT_CONFIG)
    raw = json.loads(path.read_text(encoding="utf-8"))
    cfg = _deep_merge(DEFAULT_CONFIG, raw if isinstance(raw, dict) else {})
    if cfg.get("execution_mode") not in VALID_MODES:
        cfg["execution_mode"] = "local"
    return cfg


def save_config(updates: dict[str, Any], path: Path = CONFIG_PATH) -> dict[str, Any]:
    """Merge updates into config and write back cleanly (never storing secrets)."""
    current = load_config(path)
    merged = _deep_merge(current, updates)
    if merged.get("execution_mode") not in VALID_MODES:
        raise ValueError(f"Invalid execution_mode: {merged.get('execution_mode')}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")
    return merged


def resolve_api_key(provider_cfg: dict[str, Any]) -> str:
    """Resolve an API key strictly from environment variables."""
    env_name = provider_cfg.get("api_key_env", "")
    return os.environ.get(env_name, "").strip() if env_name else ""
