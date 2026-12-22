"""Unified LLM client supporting local Ollama or an external HTTP API."""

import os
import requests


class LLMClient:
    def __init__(self) -> None:
        self.provider = os.getenv("LLM_PROVIDER", "ollama").lower()
        self.ollama_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        self.ollama_model = os.getenv("OLLAMA_MODEL", "llama3.2")
        self.api_key = os.getenv("LLM_API_KEY", "")
        self.api_base_url = os.getenv("LLM_API_BASE_URL", "")
        self.api_model = os.getenv("LLM_API_MODEL", "")

    def generate(self, prompt: str) -> str:
        if self.provider == "ollama":
            return self._call_ollama(prompt)
        return self._call_api(prompt)

    def _call_ollama(self, prompt: str) -> str:
        resp = requests.post(
            f"{self.ollama_url}/api/generate",
            json={"model": self.ollama_model, "prompt": prompt, "stream": False},
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json().get("response", "")

    def _call_api(self, prompt: str) -> str:
        if not self.api_base_url or not self.api_key:
            raise ValueError("LLM_API_BASE_URL and LLM_API_KEY must be set for API mode.")
        resp = requests.post(
            f"{self.api_base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": self.api_model,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]
