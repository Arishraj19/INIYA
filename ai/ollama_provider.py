"""
AI Provider: Ollama integration for MyCloudAgent.

Thin, swappable wrapper around the local Ollama REST API
(http://localhost:11434). Add other providers later (OpenAIProvider, etc.)
behind the same interface: check_status(), test_prompt(), chat().
"""

from dataclasses import dataclass, field
from typing import Optional

import requests

OLLAMA_BASE_URL = "http://localhost:11434"

# Models that run comfortably on ~8GB RAM laptops, best first.
# These are Ollama tags - only models you've actually `ollama pull`ed count.
RECOMMENDED_MODELS = [
    "llama3.2:3b",
    "phi3:mini",
    "qwen2.5:3b",
    "gemma2:2b",
    "llama3.2:1b",
]


@dataclass
class OllamaStatus:
    running: bool
    installed_models: list = field(default_factory=list)
    recommended_model: Optional[str] = None
    error: Optional[str] = None


class OllamaProvider:
    """Local AI provider backed by Ollama."""

    def __init__(self, base_url: str = OLLAMA_BASE_URL, model: Optional[str] = None):
        self.base_url = base_url
        self.model = model

    def check_status(self, timeout: float = 3.0) -> OllamaStatus:
        """Detect whether Ollama is running and which models are installed."""
        try:
            resp = requests.get(f"{self.base_url}/api/tags", timeout=timeout)
            resp.raise_for_status()
            data = resp.json()
            installed = [m["name"] for m in data.get("models", [])]
        except requests.exceptions.ConnectionError:
            return OllamaStatus(
                running=False,
                error="Ollama is not running. Start it with: ollama serve",
            )
        except Exception as exc:  # noqa: BLE001
            return OllamaStatus(running=False, error=str(exc))

        recommended = next(
            (m for m in RECOMMENDED_MODELS if any(m in im for im in installed)),
            installed[0] if installed else None,
        )
        if self.model is None:
            self.model = recommended

        return OllamaStatus(
            running=True, installed_models=installed, recommended_model=recommended
        )

    def test_prompt(self, prompt: str = "Say hello in five words.") -> str:
        """Send one real prompt and return the text. Raises on failure."""
        if not self.model:
            raise RuntimeError("No model selected - call check_status() first.")
        resp = requests.post(
            f"{self.base_url}/api/generate",
            json={"model": self.model, "prompt": prompt, "stream": False},
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json().get("response", "").strip()

    def chat(self, messages: list[dict], stream: bool = False) -> str:
        """
        messages: [{"role": "user"/"assistant"/"system", "content": "..."}]
        Returns the assistant's reply text (non-streaming).
        """
        if not self.model:
            raise RuntimeError("No model selected - call check_status() first.")
        resp = requests.post(
            f"{self.base_url}/api/chat",
            json={"model": self.model, "messages": messages, "stream": stream},
            timeout=120,
        )
        resp.raise_for_status()
        return resp.json()["message"]["content"]

    def pull_model(self, model_name: str, timeout: int = 300) -> dict:
        """Download an Ollama model tag (e.g., 'smollm:135m') via /api/pull."""
        tag = model_name.strip()
        if not tag:
            raise ValueError("Model name is required.")
        resp = requests.post(
            f"{self.base_url}/api/pull",
            json={"name": tag, "stream": False},
            timeout=timeout,
        )
        resp.raise_for_status()
        return resp.json()
