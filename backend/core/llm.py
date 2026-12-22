"""Unified LLM client supporting Gemini API, OpenAI-compatible APIs, local Ollama, and mock mode."""

import os
import re
import time
from typing import Optional
import requests

_MOCK_TRANSLATIONS = {
    "el servicio de pagos": "Carlos (Madrid): The payments service latency dropped from 420ms to 145ms with Redis, but we still have a 502 error on the Stripe webhook.",
    "je vais vérifier": "Claire (Paris): Agreed, I will verify the European regression tests and share the final report before Thursday, January 8.",
    "負荷テスト": "Kenji (Tokyo): Load testing is scheduled for January 9 at 10:00 AM EST with 5,000 concurrent connections. We need a staging DB refresh.",
    "लीगल टीम": "Rohan (Bengaluru): Legal confirmed the new privacy banner must go live by January 13, 48 hours before launch.",
}


class LLMClient:
    def __init__(self, provider_override: Optional[str] = None) -> None:
        self.provider = (provider_override or os.getenv("LLM_PROVIDER", "api")).lower()
        self.ollama_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        self.ollama_model = os.getenv("OLLAMA_MODEL", "llama3.2")
        self.api_key = os.getenv("LLM_API_KEY") or os.getenv("GEMINI_API_KEY", "")
        self.api_base_url = os.getenv(
            "LLM_API_BASE_URL",
            "https://generativelanguage.googleapis.com/v1beta/openai",
        )
        self.api_model = os.getenv("LLM_API_MODEL", "gemini-2.5-flash")

    def is_configured(self) -> bool:
        """Return True if the selected provider has required credentials/settings."""
        if self.provider in ("ollama", "mock"):
            return True
        return bool(self.api_key)

    def generate(self, prompt: str) -> str:
        if self.provider == "mock":
            return self._call_mock(prompt)
        if self.provider == "ollama":
            return self._call_ollama(prompt)
        if self.provider == "gemini":
            return self._call_gemini_native(prompt)
        return self._call_api(prompt)

    def translate(
        self, text: str, target_language: str = "English", source_language: str = "auto"
    ) -> str:
        """Translate a transcript segment into target_language."""
        if not text.strip():
            return ""
        if self.provider == "mock":
            return self._mock_translate(text, target_language)
        prompt = (
            f"Translate the following meeting statement from {source_language} into natural {target_language}. "
            "Preserve any speaker prefix like 'Name (City):'. "
            "If it is already in the target language, return it unchanged. "
            "Return ONLY the translated text with no quotes or explanation.\n\n"
            f"{text}"
        )
        return self.generate(prompt).strip()

    def _post_with_retry(
        self,
        url: str,
        *,
        headers: Optional[dict[str, str]] = None,
        json_payload: dict,
        retries: int = 2,
    ) -> requests.Response:
        for attempt in range(retries + 1):
            resp = requests.post(url, headers=headers, json=json_payload, timeout=60)
            if resp.status_code == 429 and attempt < retries:
                time.sleep(2 * (attempt + 1))
                continue
            resp.raise_for_status()
            return resp
        return resp  # pragma: no cover

    def _call_ollama(self, prompt: str) -> str:
        resp = self._post_with_retry(
            f"{self.ollama_url.rstrip('/')}/api/generate",
            json_payload={"model": self.ollama_model, "prompt": prompt, "stream": False},
        )
        return resp.json().get("response", "")

    def _call_api(self, prompt: str) -> str:
        if not self.api_base_url or not self.api_key:
            raise ValueError(
                "LLM_API_BASE_URL and LLM_API_KEY (or GEMINI_API_KEY) must be set for API mode."
            )
        resp = self._post_with_retry(
            f"{self.api_base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json_payload={
                "model": self.api_model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2,
            },
        )
        return resp.json()["choices"][0]["message"]["content"]

    def _call_gemini_native(self, prompt: str) -> str:
        if not self.api_key:
            raise ValueError("LLM_API_KEY (or GEMINI_API_KEY) must be set for Gemini mode.")
        model = self.api_model or "gemini-2.5-flash"
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={self.api_key}"
        )
        resp = self._post_with_retry(
            url,
            json_payload={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.2},
            },
        )
        candidates = resp.json().get("candidates", [])
        if not candidates:
            return ""
        parts = candidates[0].get("content", {}).get("parts", [])
        return "".join(part.get("text", "") for part in parts)

    def _mock_translate(self, text: str, target_language: str) -> str:
        lowered = text.lower()
        for key, translated in _MOCK_TRANSLATIONS.items():
            if key in lowered:
                return translated if target_language.lower() == "english" else f"[{target_language}] {translated}"
        if any(ord(ch) > 127 for ch in text):
            return f"[{target_language} translation] {text}"
        return ""

    def _call_mock(self, prompt: str) -> str:
        """Deterministic offline fallback for smoke tests and key-free demos."""
        excerpt = prompt.split("New excerpt:\n")[-1].split("meeting excerpt")[-1].strip()
        lines = [line.strip() for line in excerpt.splitlines() if line.strip()]
        text = lines[-1] if lines else excerpt

        lower_prompt = prompt.lower()
        if "key facts" in lower_prompt:
            if any(k in text.lower() for k in ("decided", "confirmed", "dropped", "launched", "date", "1,400", "420ms", "30 days", "5,000")):
                return text
            return "NONE"

        if "action items" in lower_prompt:
            speaker_match = re.match(r"^([A-Za-z]+)", text)
            speaker = speaker_match.group(1) if speaker_match else "Team"
            if any(k in text.lower() for k in ("i will ", "we will ", "can you", "please ", "fix ", "patch ", "share ", "coordinate", "verify ")):
                priority = "High" if any(w in text.lower() for w in ("high", "bug", "502", "blocker", "ios")) else "Medium"
                return f"{text[:110]} | {speaker} | {priority}"
            return "NONE"

        if "reminders" in lower_prompt or "deadlines" in lower_prompt:
            if any(k in text.lower() for k in ("january", "tuesday", "wednesday", "thursday", "friday", "monday", "by ", "am ", "pm ", "48 hours")):
                return text
            return "NONE"

        prev_match = re.search(r"Previous summary:\n(.*?)\n\nNew excerpt:", prompt, re.DOTALL)
        prev = prev_match.group(1).strip() if prev_match else ""
        if prev == "None":
            prev = ""
        snippet = text[:150] + ("..." if len(text) > 150 else "")
        return f"{prev} {snippet}".strip()
