"""Unified AI provider router supporting Ollama, llama.cpp, Claude API, and OpenAI-compatible APIs."""

from typing import Any, Optional

import requests

from ai.ollama_provider import OllamaProvider
from core.config import load_config, resolve_api_key


def get_provider_statuses(config: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """Report status for local and cloud providers without exposing secrets."""
    cfg = config or load_config()
    providers = cfg.get("providers", {})

    ollama_cfg = providers.get("ollama", {})
    ollama = OllamaProvider(
        base_url=ollama_cfg.get("base_url", "http://localhost:11434"),
        model=ollama_cfg.get("default_model"),
    )
    ollama_status = ollama.check_status(timeout=1.5)

    llama_cfg = providers.get("llama_cpp", {})
    llama_online = False
    if llama_cfg.get("enabled"):
        try:
            resp = requests.get(f"{llama_cfg['base_url'].rstrip('/')}/models", timeout=1.5)
            llama_online = resp.ok
        except Exception:
            llama_online = False

    anthropic_cfg = providers.get("anthropic", {})
    openai_cfg = providers.get("openai_compatible", {})

    return {
        "execution_mode": cfg.get("execution_mode", "local"),
        "ollama": {
            "enabled": bool(ollama_cfg.get("enabled", True)),
            "running": ollama_status.running,
            "selected_model": ollama.model,
            "installed_models": ollama_status.installed_models,
            "error": ollama_status.error,
        },
        "llama_cpp": {
            "enabled": bool(llama_cfg.get("enabled", False)),
            "running": llama_online,
            "base_url": llama_cfg.get("base_url"),
            "default_model": llama_cfg.get("default_model"),
        },
        "anthropic": {
            "enabled": bool(anthropic_cfg.get("enabled", False)),
            "configured": bool(resolve_api_key(anthropic_cfg)),
            "model": anthropic_cfg.get("model"),
        },
        "openai_compatible": {
            "enabled": bool(openai_cfg.get("enabled", False)),
            "configured": bool(resolve_api_key(openai_cfg)),
            "model": openai_cfg.get("model"),
        },
    }


def _call_anthropic(
    messages: list[dict[str, str]],
    provider_cfg: dict[str, Any],
    timeout: int = 120,
) -> str:
    api_key = resolve_api_key(provider_cfg)
    if not api_key:
        env_name = provider_cfg.get("api_key_env", "ANTHROPIC_API_KEY")
        raise RuntimeError(f"Anthropic API key missing. Set environment variable {env_name}.")

    system_parts = [m["content"] for m in messages if m.get("role") == "system"]
    chat_messages = [
        {"role": m["role"], "content": m["content"]}
        for m in messages
        if m.get("role") in ("user", "assistant")
    ]

    payload: dict[str, Any] = {
        "model": provider_cfg.get("model", "claude-sonnet-4-20250514"),
        "max_tokens": 2048,
        "messages": chat_messages,
    }
    if system_parts:
        payload["system"] = "\n\n".join(system_parts)

    resp = requests.post(
        f"{provider_cfg.get('base_url', 'https://api.anthropic.com/v1').rstrip('/')}/messages",
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        json=payload,
        timeout=timeout,
    )
    resp.raise_for_status()
    data = resp.json()
    text_blocks = [b.get("text", "") for b in data.get("content", []) if b.get("type") == "text"]
    return "\n".join(text_blocks).strip()


def _call_openai_compatible(
    messages: list[dict[str, str]],
    base_url: str,
    model: str,
    api_key: str = "",
    timeout: int = 120,
) -> str:
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    resp = requests.post(
        f"{base_url.rstrip('/')}/chat/completions",
        headers=headers,
        json={"model": model, "messages": messages},
        timeout=timeout,
    )
    resp.raise_for_status()
    choices = resp.json().get("choices", [])
    if not choices:
        raise RuntimeError("Provider returned empty choices.")
    return choices[0]["message"]["content"].strip()


def route_chat(
    messages: list[dict[str, str]],
    *,
    provider_name: Optional[str] = None,
    model: Optional[str] = None,
    config: Optional[dict[str, Any]] = None,
) -> dict[str, str]:
    """Route a chat/coworker request strictly respecting configured mode and provider."""
    cfg = config or load_config()
    mode = cfg.get("execution_mode", "local")
    providers = cfg.get("providers", {})

    chosen = provider_name
    if not chosen:
        chosen = "anthropic" if mode == "online" else "ollama"

    if mode == "local" and chosen in ("anthropic", "openai_compatible"):
        raise RuntimeError("Online API providers are blocked while execution_mode is 'local'.")

    if chosen == "ollama":
        ollama_cfg = providers.get("ollama", {})
        ollama = OllamaProvider(
            base_url=ollama_cfg.get("base_url", "http://localhost:11434"),
            model=model or ollama_cfg.get("default_model"),
        )
        status = ollama.check_status()
        if not status.running:
            raise RuntimeError(status.error or "Ollama is offline.")
        reply = ollama.chat(messages)
        return {"provider": "ollama", "model": ollama.model or "", "reply": reply}

    if chosen == "llama_cpp":
        llama_cfg = providers.get("llama_cpp", {})
        if not llama_cfg.get("enabled"):
            raise RuntimeError("llama.cpp provider is disabled in config/iniya.config.json.")
        target_model = model or llama_cfg.get("default_model", "local-gguf")
        reply = _call_openai_compatible(
            messages,
            base_url=llama_cfg.get("base_url", "http://127.0.0.1:8080/v1"),
            model=target_model,
        )
        return {"provider": "llama_cpp", "model": target_model, "reply": reply}

    if chosen == "anthropic":
        anthropic_cfg = providers.get("anthropic", {})
        if not anthropic_cfg.get("enabled"):
            raise RuntimeError("Anthropic Claude provider is disabled in config/iniya.config.json.")
        target_model = model or anthropic_cfg.get("model", "claude-sonnet-4-20250514")
        reply = _call_anthropic(messages, {**anthropic_cfg, "model": target_model})
        return {"provider": "anthropic", "model": target_model, "reply": reply}

    if chosen == "openai_compatible":
        oai_cfg = providers.get("openai_compatible", {})
        if not oai_cfg.get("enabled"):
            raise RuntimeError("OpenAI-compatible provider is disabled in config/iniya.config.json.")
        api_key = resolve_api_key(oai_cfg)
        if not api_key:
            raise RuntimeError(f"API key missing in env var {oai_cfg.get('api_key_env', 'OPENAI_API_KEY')}.")
        target_model = model or oai_cfg.get("model", "gpt-4o-mini")
        reply = _call_openai_compatible(
            messages,
            base_url=oai_cfg.get("base_url", "https://api.openai.com/v1"),
            model=target_model,
            api_key=api_key,
        )
        return {"provider": "openai_compatible", "model": target_model, "reply": reply}

    raise ValueError(f"Unsupported provider: {chosen}")
