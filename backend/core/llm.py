"""Unified LLM client and PydanticAI model factory supporting local llama-server, Ollama, Gemini, and mock."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import json
import os
import re
import time
from typing import Any, Optional
from urllib.parse import urlparse
import requests

_MOCK_TRANSLATIONS = {
    "el servicio de pagos": "Carlos (Madrid): The payments service latency dropped from 420ms to 145ms with Redis, but we still have a 502 error on the Stripe webhook.",
    "je vais vérifier": "Claire (Paris): Agreed, I will verify the European regression tests and share the final report before Thursday, January 8.",
    "負荷テスト": "Kenji (Tokyo): Load testing is scheduled for January 9 at 10:00 AM EST with 5,000 concurrent connections. We need a staging DB refresh.",
    "लीगल टीम": "Rohan (Bengaluru): Legal confirmed the new privacy banner must go live by January 13, 48 hours before launch.",
}

_MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
    "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7,
    "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
}


def _resolve_mock_due(text: str, ref_date_str: str) -> Optional[str]:
    m = re.search(
        r"\b(january|jan|february|feb|march|mar|april|apr|may|june|jun|july|jul|"
        r"august|aug|september|sept|sep|october|oct|november|nov|december|dec)\s+(\d{1,2})\b",
        text,
        re.IGNORECASE,
    )
    if not m:
        return None
    month = _MONTHS[m.group(1).lower()]
    day = int(m.group(2))
    try:
        ref = date.fromisoformat(ref_date_str)
    except ValueError:
        ref = date.today()
    year = ref.year
    try:
        candidate = date(year, month, day)
    except ValueError:
        return None
    if candidate < ref:
        try:
            candidate = date(year + 1, month, day)
        except ValueError:
            return None
    return candidate.isoformat()


def _is_local_url(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return host in ("localhost", "127.0.0.1", "::1", "0.0.0.0")


def _strip_thinking(text: str) -> str:
    """Remove optional <think>...</think> reasoning blocks from thinking-model outputs."""
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE)
    return cleaned.strip()


class LLMClient:
    def __init__(self, provider_override: Optional[str] = None) -> None:
        self.provider = (provider_override or os.getenv("LLM_PROVIDER", "api")).lower()
        self.ollama_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        self.ollama_model = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
        self.timeout = float(os.getenv("LLM_TIMEOUT_SECONDS", "60"))
        self.api_key = os.getenv("LLM_API_KEY") or os.getenv("GEMINI_API_KEY", "")
        self.api_base_url = os.getenv(
            "LLM_API_BASE_URL",
            "http://localhost:8081/v1",
        )
        self.api_model = os.getenv("LLM_API_MODEL", "qwen2.5-3b")

    def is_configured(self) -> bool:
        """Return True if the selected provider has required credentials/settings."""
        if self.provider in ("ollama", "mock"):
            return True
        if self.provider in ("api", "local") and _is_local_url(self.api_base_url):
            return bool(self.api_base_url)
        return bool(self.api_key)

    def check_connection(self) -> tuple[bool, str]:
        """Verify local or remote LLM server reachability without mutating state."""
        if self.provider == "mock":
            return (True, "Mock LLM active")
        try:
            if self.provider == "ollama":
                resp = requests.get(f"{self.ollama_url.rstrip('/')}/api/tags", timeout=3)
                resp.raise_for_status()
                models = [m.get("name", "") for m in resp.json().get("models", [])]
                if not models:
                    return (False, f"Ollama is running at {self.ollama_url}, but no models are installed (run `ollama pull {self.ollama_model}`).")
                if not any(m == self.ollama_model or m.startswith(f"{self.ollama_model}:") for m in models):
                    return (False, f"Ollama model '{self.ollama_model}' not found. Installed: {', '.join(models)}")
                return (True, f"Ollama ready ({self.ollama_model})")
            if self.provider in ("api", "local"):
                headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
                resp = requests.get(f"{self.api_base_url.rstrip('/')}/models", headers=headers, timeout=3)
                resp.raise_for_status()
                return (True, f"API ready ({self.api_model} @ {self.api_base_url})")
            return (self.is_configured(), "Gemini native configured" if self.is_configured() else "LLM_API_KEY missing")
        except requests.RequestException as exc:
            return (False, f"LLM unreachable ({self.provider}): {exc}")

    def generate(self, prompt: str, *, json_mode: bool = False) -> str:
        if self.provider == "mock":
            return self._call_mock(prompt)
        if self.provider == "ollama":
            return self._call_ollama(prompt, json_mode=json_mode)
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
            try:
                resp = requests.post(url, headers=headers, json=json_payload, timeout=self.timeout)
            except requests.Timeout as exc:
                raise RuntimeError(f"LLM request timed out after {self.timeout:.0f}s ({url})") from exc
            except requests.ConnectionError as exc:
                raise RuntimeError(f"LLM server not reachable at {url}: {exc}") from exc
            if resp.status_code == 429 and attempt < retries:
                time.sleep(2 * (attempt + 1))
                continue
            if not resp.ok:
                detail = ""
                try:
                    detail = resp.json().get("error", "") or resp.text[:300]
                except Exception:
                    detail = resp.text[:300]
                raise RuntimeError(f"HTTP {resp.status_code} from {url}: {detail}".strip())
            return resp
        return resp  # pragma: no cover

    def _call_ollama(self, prompt: str, *, json_mode: bool = False) -> str:
        payload: dict = {"model": self.ollama_model, "prompt": prompt, "stream": False}
        if json_mode:
            payload["format"] = "json"
        resp = self._post_with_retry(
            f"{self.ollama_url.rstrip('/')}/api/generate",
            json_payload=payload,
        )
        return _strip_thinking(resp.json().get("response", ""))

    def _call_api(self, prompt: str) -> str:
        if not self.api_base_url:
            raise ValueError("LLM_API_BASE_URL must be set for API mode.")
        if not _is_local_url(self.api_base_url) and not self.api_key:
            raise ValueError("LLM_API_KEY (or GEMINI_API_KEY) must be set for remote API mode.")
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        payload: dict = {
            "model": self.api_model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
            "max_tokens": int(os.getenv("LLM_MAX_TOKENS", "768")),
        }
        if _is_local_url(self.api_base_url):
            payload["chat_template_kwargs"] = {"enable_thinking": False}
        resp = self._post_with_retry(
            f"{self.api_base_url.rstrip('/')}/chat/completions",
            headers=headers,
            json_payload=payload,
        )
        return _strip_thinking(resp.json()["choices"][0]["message"]["content"])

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
        excerpt = (
            prompt.split("Transcript excerpt:\n")[-1]
            .split("New excerpt:\n")[-1]
            .split("meeting excerpt")[-1]
            .strip()
        )
        lines = [line.strip() for line in excerpt.splitlines() if line.strip()]
        text = lines[-1] if lines else excerpt

        lower_prompt = prompt.lower()
        if "stated dates, times, places" in lower_prompt or "key facts" in lower_prompt:
            if any(k in text.lower() for k in ("decided", "confirmed", "dropped", "launched", "date", "1,400", "420ms", "30 days", "5,000")):
                return text
            return "NONE"

        if "action items" in lower_prompt or "deadlines" in lower_prompt and "quote" in lower_prompt:
            date_match = re.search(r"Meeting date \(ISO\):\s*(\d{4}-\d{2}-\d{2})", prompt)
            ref_date = date_match.group(1) if date_match else date.today().isoformat()
            if not any(k in text.lower() for k in ("i will ", "we will ", "can you", "please ", "fix ", "patch ", "share ", "coordinate", "verify ")):
                return "[]"
            owner: Optional[str] = None
            speaker_match = re.match(r"^([A-Za-z]+)\s*(?:\([^)]+\))?:", text)
            direct_match = re.match(r"^([A-Z][a-z]+),\s*(?:please|can you)", text)
            if direct_match:
                owner = direct_match.group(1)
            elif speaker_match and any(k in text.lower() for k in ("i will ", "i'll ")):
                owner = speaker_match.group(1)
            elif re.search(r"\b([A-Z][a-z]+),\s*(?:please|can you)", text):
                owner = re.search(r"\b([A-Z][a-z]+),\s*(?:please|can you)", text).group(1)

            due = _resolve_mock_due(text, ref_date)
            priority = "High" if any(w in text.lower() for w in ("high", "bug", "502", "blocker", "ios")) else "Medium"
            task_text = re.sub(r"^(?:[A-Za-z]+\s*(?:\([^)]+\))?:\s*)", "", text)
            task_text = re.sub(r"^(?:[A-Z][a-z]+,\s*please\s+)", "", task_text)
            return json.dumps(
                [
                    {
                        "task": task_text.rstrip("."),
                        "owner": owner,
                        "due": due,
                        "place": None,
                        "priority": priority,
                        "quote": text,
                    }
                ]
            )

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


def build_pydantic_model(llm_client: Optional[LLMClient] = None) -> tuple[Any, Any]:
    """Build a PydanticAI OpenAIChatModel + ModelSettings from .env / LLMClient."""
    from openai import AsyncOpenAI
    from pydantic_ai.models.openai import OpenAIChatModel, OpenAIChatModelSettings
    from pydantic_ai.providers.openai import OpenAIProvider

    client = llm_client or LLMClient()
    if client.provider == "ollama":
        base_url = f"{client.ollama_url.rstrip('/')}/v1"
        model_name = client.ollama_model
        api_key = "ollama"
    elif client.provider == "gemini":
        base_url = "https://generativelanguage.googleapis.com/v1beta/openai"
        model_name = client.api_model or "gemini-2.5-flash"
        api_key = client.api_key or ""
        if not api_key:
            raise ValueError("LLM_API_KEY (or GEMINI_API_KEY) must be set for Gemini mode.")
    else:
        base_url = client.api_base_url
        model_name = client.api_model
        if not _is_local_url(base_url) and not client.api_key:
            raise ValueError("LLM_API_KEY (or GEMINI_API_KEY) must be set for remote API mode.")
        api_key = client.api_key or "local"

    openai_async = AsyncOpenAI(
        base_url=base_url.rstrip("/"),
        api_key=api_key,
        timeout=client.timeout,
    )
    provider = OpenAIProvider(openai_client=openai_async)
    extra_body: Optional[dict[str, Any]] = (
        {"chat_template_kwargs": {"enable_thinking": False}}
        if _is_local_url(base_url)
        else None
    )
    settings = OpenAIChatModelSettings(
        temperature=0.2,
        max_tokens=int(os.getenv("LLM_MAX_TOKENS", "768")),
        timeout=client.timeout,
        extra_body=extra_body,
    )

    class _SingleSystemOpenAIChatModel(OpenAIChatModel):
        """Merge consecutive leading system messages into one for strict Jinja templates."""

        async def _map_messages(self, messages, model_request_parameters, *, model_settings=None):
            mapped = await super()._map_messages(
                messages, model_request_parameters, model_settings=model_settings
            )
            sys_parts: list[str] = []
            idx = 0
            for msg in mapped:
                if msg.get("role") == "system":
                    sys_parts.append(str(msg.get("content", "")))
                    idx += 1
                else:
                    break
            if len(sys_parts) <= 1:
                return mapped
            return [
                {"role": "system", "content": "\n\n".join(p for p in sys_parts if p)},
                *mapped[idx:],
            ]

    model = _SingleSystemOpenAIChatModel(model_name, provider=provider, settings=settings)
    return (model, settings)


def run_pydantic_agent(agent: Any, prompt: str) -> Any:
    """Execute a PydanticAI agent synchronously, safely handling active event loops."""
    try:
        asyncio.get_running_loop()
        in_loop = True
    except RuntimeError:
        in_loop = False

    if not in_loop:
        return agent.run_sync(prompt).output

    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(lambda: agent.run_sync(prompt).output).result()
