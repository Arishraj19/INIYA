"""Configuration loader and saver for INIYA / MyCloudAgent."""

import json
import os
from copy import deepcopy
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config" / "iniya.config.json"
MCP_CONFIG_PATH = PROJECT_ROOT / "config" / "mcp_servers.json"
SECRETS_PATH = PROJECT_ROOT / "storage" / "secrets.json"

VALID_MODES = {"local", "hybrid", "online"}

DEFAULT_CONFIG: dict[str, Any] = {
    "app_name": "INIYA",
    "version": "2.2.0",
    "execution_mode": "hybrid",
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
            "default_model": "smollm:135m",
            "recommended_models": [
                "smollm:135m",
                "llama3.2:1b",
                "gemma2:2b",
                "qwen2.5:3b",
                "phi3:mini",
                "llama3.2:3b",
            ],
        },
        "llama_cpp": {
            "enabled": False,
            "base_url": "http://127.0.0.1:8080/v1",
            "default_model": "local-gguf",
            "models": ["local-gguf"],
        },
        "gemini": {
            "enabled": True,
            "base_url": "https://generativelanguage.googleapis.com/v1beta",
            "model": "gemini-2.5-flash",
            "models": ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.5-pro"],
            "api_key_env": "GEMINI_API_KEY",
        },
        "openrouter": {
            "enabled": True,
            "base_url": "https://openrouter.ai/api/v1",
            "model": "google/gemini-2.0-flash-exp:free",
            "models": [
                "google/gemini-2.0-flash-exp:free",
                "deepseek/deepseek-chat-v3-0324:free",
                "meta-llama/llama-3.3-70b-instruct:free",
                "anthropic/claude-3.5-sonnet",
            ],
            "api_key_env": "OPENROUTER_API_KEY",
        },
        "nvidia": {
            "enabled": True,
            "base_url": "https://integrate.api.nvidia.com/v1",
            "model": "meta/llama-3.1-8b-instruct",
            "models": [
                "meta/llama-3.1-8b-instruct",
                "nvidia/llama-3.1-nemotron-70b-instruct",
                "qwen/qwen2.5-coder-32b-instruct",
            ],
            "api_key_env": "NVIDIA_API_KEY",
        },
        "anthropic": {
            "enabled": True,
            "base_url": "https://api.anthropic.com/v1",
            "model": "claude-sonnet-4-20250514",
            "models": ["claude-sonnet-4-20250514", "claude-3-5-haiku-20241022"],
            "api_key_env": "ANTHROPIC_API_KEY",
        },
        "openai_compatible": {
            "enabled": True,
            "base_url": "https://api.openai.com/v1",
            "model": "gpt-4o-mini",
            "models": ["gpt-4o-mini", "gpt-4o"],
            "api_key_env": "OPENAI_API_KEY",
        },
    },
    "coworker": {
        "default_workspace": ".",
        "require_diff_approval": True,
        "auto_escalate_after_local_failures": 2,
        "token_budget": 1800,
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


def _load_local_secrets(secrets_path: Path = SECRETS_PATH) -> dict[str, str]:
    if not secrets_path.is_file():
        return {}
    try:
        data = json.loads(secrets_path.read_text(encoding="utf-8"))
        return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_local_secret(env_name: str, api_key: str, secrets_path: Path = SECRETS_PATH) -> None:
    """Persist an API key strictly inside gitignored `storage/secrets.json`."""
    name = env_name.strip()
    if not name:
        raise ValueError("Environment key name is required.")
    secrets = _load_local_secrets(secrets_path)
    if api_key.strip():
        secrets[name] = api_key.strip()
    else:
        secrets.pop(name, None)
    secrets_path.parent.mkdir(parents=True, exist_ok=True)
    secrets_path.write_text(json.dumps(secrets, indent=2) + "\n", encoding="utf-8")


def resolve_api_key(provider_cfg: dict[str, Any], secrets_path: Path = SECRETS_PATH) -> str:
    """Resolve an API key from environment variables or gitignored `storage/secrets.json`."""
    env_name = provider_cfg.get("api_key_env", "")
    if not env_name:
        return ""
    env_val = os.environ.get(env_name, "").strip()
    if env_val:
        return env_val
    return _load_local_secrets(secrets_path).get(env_name, "").strip()
