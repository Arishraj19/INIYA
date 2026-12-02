"""Unified AI provider router supporting Ollama, llama.cpp, Gemini, OpenRouter, NVIDIA, Claude, and OpenAI."""

import re
from typing import Any, Optional

import requests

from ai.ollama_provider import OllamaProvider
from core.config import load_config, resolve_api_key

ONLINE_PROVIDERS = {"gemini", "openrouter", "nvidia", "anthropic", "openai_compatible"}


def _sanitize_error_text(text: str) -> str:
    """Strip any URL query API keys before surfacing errors to UI or logs."""
    return re.sub(r"([?&](?:key|api_key)=)[^&\s]+", r"\1[REDACTED]", text)


def _raise_clean_http_error(provider_label: str, resp: requests.Response) -> None:
    if resp.ok:
        return
    detail = ""
    try:
        data = resp.json()
        if isinstance(data, dict):
            err = data.get("error")
            if isinstance(err, dict):
                detail = str(err.get("message") or err.get("status") or "")
            elif isinstance(err, str):
                detail = err
            elif "message" in data:
                detail = str(data["message"])
    except Exception:
        detail = (resp.text or "")[:300]
    detail = _sanitize_error_text(detail.strip()) or resp.reason or "Request failed"
    raise RuntimeError(f"{provider_label} HTTP {resp.status_code}: {detail}")


def _fetch_gemini_models(provider_cfg: dict[str, Any]) -> list[str]:
    """Fetch live Gemini `generateContent` models when an API key is configured."""
    api_key = resolve_api_key(provider_cfg)
    fallback = list(provider_cfg.get("models", ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.5-pro"]))
    if not api_key:
        return fallback
    base_url = provider_cfg.get("base_url", "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
    try:
        resp = requests.get(
            f"{base_url}/models",
            headers={"x-goog-api-key": api_key},
            timeout=2.5,
        )
        if not resp.ok:
            return fallback
        live: list[str] = []
        for item in resp.json().get("models", []):
            methods = item.get("supportedGenerationMethods", [])
            name = str(item.get("name", ""))
            if "generateContent" in methods and name.startswith("models/"):
                model_id = name.split("/", 1)[1]
                if "embedding" not in model_id and "aqa" not in model_id:
                    live.append(model_id)
        return list(dict.fromkeys(fallback + live)) if live else fallback
    except Exception:
        return fallback


def get_provider_statuses(config: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """Report status and available models for local and cloud providers without exposing secrets."""
    cfg = config or load_config()
    providers = cfg.get("providers", {})

    ollama_cfg = providers.get("ollama", {})
    ollama = OllamaProvider(
        base_url=ollama_cfg.get("base_url", "http://localhost:11434"),
        model=ollama_cfg.get("default_model"),
    )
    ollama_status = ollama.check_status(timeout=1.5)
    ollama_models = list(
        dict.fromkeys(
            (ollama_status.installed_models or [])
            + list(ollama_cfg.get("recommended_models", []))
        )
    )

    llama_cfg = providers.get("llama_cpp", {})
    llama_online = False
    if llama_cfg.get("enabled"):
        try:
            resp = requests.get(f"{llama_cfg['base_url'].rstrip('/')}/models", timeout=1.5)
            llama_online = resp.ok
        except Exception:
            llama_online = False

    def _cloud_info(name: str, default_model: str, custom_models: Optional[list[str]] = None) -> dict[str, Any]:
        p_cfg = providers.get(name, {})
        models = custom_models if custom_models is not None else list(
            p_cfg.get("models", [p_cfg.get("model", default_model)])
        )
        return {
            "enabled": bool(p_cfg.get("enabled", False)),
            "configured": bool(resolve_api_key(p_cfg)),
            "default_model": p_cfg.get("model", default_model),
            "models": models,
            "api_key_env": p_cfg.get("api_key_env", ""),
        }

    gemini_cfg = providers.get("gemini", {})
    gemini_models = _fetch_gemini_models(gemini_cfg)

    return {
        "execution_mode": cfg.get("execution_mode", "hybrid"),
        "ollama": {
            "enabled": bool(ollama_cfg.get("enabled", True)),
            "running": ollama_status.running,
            "default_model": ollama.model or ollama_cfg.get("default_model", "smollm:135m"),
            "installed_models": ollama_status.installed_models,
            "models": ollama_models,
            "error": ollama_status.error,
        },
        "llama_cpp": {
            "enabled": bool(llama_cfg.get("enabled", False)),
            "running": llama_online,
            "base_url": llama_cfg.get("base_url"),
            "default_model": llama_cfg.get("default_model", "local-gguf"),
            "models": list(llama_cfg.get("models", ["local-gguf"])),
        },
        "gemini": _cloud_info("gemini", "gemini-2.5-flash", custom_models=gemini_models),
        "openrouter": _cloud_info("openrouter", "google/gemini-2.0-flash-exp:free"),
        "nvidia": _cloud_info("nvidia", "meta/llama-3.1-8b-instruct"),
        "anthropic": _cloud_info("anthropic", "claude-sonnet-4-20250514"),
        "openai_compatible": _cloud_info("openai_compatible", "gpt-4o-mini"),
    }


def _call_anthropic(
    messages: list[dict[str, str]],
    provider_cfg: dict[str, Any],
    timeout: int = 120,
) -> str:
    api_key = resolve_api_key(provider_cfg)
    if not api_key:
        env_name = provider_cfg.get("api_key_env", "ANTHROPIC_API_KEY")
        raise RuntimeError(f"Anthropic API key missing. Set {env_name} or save it in Settings.")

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
    _raise_clean_http_error("Anthropic", resp)
    data = resp.json()
    text_blocks = [b.get("text", "") for b in data.get("content", []) if b.get("type") == "text"]
    return "\n".join(text_blocks).strip()


def _call_gemini(
    messages: list[dict[str, str]],
    provider_cfg: dict[str, Any],
    timeout: int = 120,
) -> str:
    api_key = resolve_api_key(provider_cfg)
    if not api_key:
        env_name = provider_cfg.get("api_key_env", "GEMINI_API_KEY")
        raise RuntimeError(f"Gemini API key missing. Set {env_name} or save it in Settings.")

    model = provider_cfg.get("model", "gemini-2.5-flash").removeprefix("models/")
    base_url = provider_cfg.get(
        "base_url", "https://generativelanguage.googleapis.com/v1beta"
    ).rstrip("/")

    system_parts = [m["content"] for m in messages if m.get("role") == "system"]
    contents = [
        {
            "role": "model" if m.get("role") == "assistant" else "user",
            "parts": [{"text": m["content"]}],
        }
        for m in messages
        if m.get("role") in ("user", "assistant")
    ]

    payload: dict[str, Any] = {"contents": contents}
    if system_parts:
        payload["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}

    resp = requests.post(
        f"{base_url}/models/{model}:generateContent",
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        json=payload,
        timeout=timeout,
    )
    _raise_clean_http_error("Gemini", resp)
    candidates = resp.json().get("candidates", [])
    if not candidates:
        raise RuntimeError("Gemini returned no candidates.")
    parts = candidates[0].get("content", {}).get("parts", [])
    return "\n".join(p.get("text", "") for p in parts).strip()


def _call_openai_compatible(
    messages: list[dict[str, str]],
    base_url: str,
    model: str,
    api_key: str = "",
    extra_headers: Optional[dict[str, str]] = None,
    provider_label: str = "Provider",
    timeout: int = 120,
) -> str:
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    if extra_headers:
        headers.update(extra_headers)

    resp = requests.post(
        f"{base_url.rstrip('/')}/chat/completions",
        headers=headers,
        json={"model": model, "messages": messages},
        timeout=timeout,
    )
    _raise_clean_http_error(provider_label, resp)
    choices = resp.json().get("choices", [])
    if not choices:
        raise RuntimeError(f"{provider_label} returned empty choices.")
    return choices[0]["message"]["content"].strip()


def route_chat(
    messages: list[dict[str, str]],
    *,
    provider_name: Optional[str] = None,
    model: Optional[str] = None,
    config: Optional[dict[str, Any]] = None,
) -> dict[str, str]:
    """Route a chat/coworker request across local and online providers."""
    cfg = config or load_config()
    mode = cfg.get("execution_mode", "hybrid")
    providers = cfg.get("providers", {})

    chosen = provider_name or ("gemini" if mode == "online" else "ollama")

    if mode == "local" and chosen in ONLINE_PROVIDERS:
        raise RuntimeError("Online API providers are blocked while execution_mode is 'local'.")

    if chosen == "ollama":
        ollama_cfg = providers.get("ollama", {})
        target_model = model or ollama_cfg.get("default_model")
        ollama = OllamaProvider(
            base_url=ollama_cfg.get("base_url", "http://localhost:11434"),
            model=target_model,
        )
        status = ollama.check_status()
        if not status.running:
            raise RuntimeError(status.error or "Ollama is offline.")
        if target_model and status.installed_models and not any(
            target_model in im for im in status.installed_models
        ):
            raise RuntimeError(
                f"Ollama model '{target_model}' is not installed. Pull it first from Settings."
            )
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
            provider_label="llama.cpp",
        )
        return {"provider": "llama_cpp", "model": target_model, "reply": reply}

    if chosen == "gemini":
        gem_cfg = providers.get("gemini", {})
        if not gem_cfg.get("enabled"):
            raise RuntimeError("Gemini provider is disabled in config/iniya.config.json.")
        target_model = model or gem_cfg.get("model", "gemini-2.5-flash")
        reply = _call_gemini(messages, {**gem_cfg, "model": target_model})
        return {"provider": "gemini", "model": target_model, "reply": reply}

    if chosen == "anthropic":
        anthropic_cfg = providers.get("anthropic", {})
        if not anthropic_cfg.get("enabled"):
            raise RuntimeError("Anthropic Claude provider is disabled in config/iniya.config.json.")
        target_model = model or anthropic_cfg.get("model", "claude-sonnet-4-20250514")
        reply = _call_anthropic(messages, {**anthropic_cfg, "model": target_model})
        return {"provider": "anthropic", "model": target_model, "reply": reply}

    if chosen in ("openrouter", "nvidia", "openai_compatible"):
        p_cfg = providers.get(chosen, {})
        if not p_cfg.get("enabled"):
            raise RuntimeError(f"{chosen} provider is disabled in config/iniya.config.json.")
        api_key = resolve_api_key(p_cfg)
        if not api_key:
            raise RuntimeError(
                f"API key missing for {chosen}. Set {p_cfg.get('api_key_env', '')} or save it in Settings."
            )
        target_model = model or p_cfg.get("model", "")
        extra_headers = (
            {"HTTP-Referer": "https://github.com/Arishraj19/INIYA", "X-Title": "INIYA Coworker"}
            if chosen == "openrouter"
            else None
        )
        reply = _call_openai_compatible(
            messages,
            base_url=p_cfg.get("base_url", ""),
            model=target_model,
            api_key=api_key,
            extra_headers=extra_headers,
            provider_label=chosen,
        )
        return {"provider": chosen, "model": target_model, "reply": reply}

    raise ValueError(f"Unsupported provider: {chosen}")
