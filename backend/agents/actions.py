"""Action-item extraction agent returning strict JSON objects."""

from datetime import date
import json
import re
from typing import Any, Optional

from backend.core.llm import LLMClient

_NULL_STRINGS = {"", "none", "null", "n/a", "na", "unassigned", "unknown", "not stated"}
_VALID_PRIORITIES = {"high": "High", "medium": "Medium", "low": "Low"}


def _clean_optional_str(val: Any) -> Optional[str]:
    if val is None:
        return None
    text = str(val).strip()
    if text.lower() in _NULL_STRINGS:
        return None
    return text


def _normalize_iso_date(val: Any) -> Optional[str]:
    cleaned = _clean_optional_str(val)
    if not cleaned:
        return None
    match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", cleaned)
    if not match:
        return None
    try:
        return date.fromisoformat(match.group(1)).isoformat()
    except ValueError:
        return None


def _normalize_priority(val: Any) -> str:
    cleaned = _clean_optional_str(val)
    if not cleaned:
        return "Medium"
    return _VALID_PRIORITIES.get(cleaned.lower(), "Medium")


def _match_verbatim_quote(quote_val: Any, transcript_chunk: str) -> Optional[str]:
    """Return exact verbatim substring from transcript_chunk, or None if not found."""
    cleaned = _clean_optional_str(quote_val)
    if not cleaned:
        return None
    if cleaned in transcript_chunk:
        return cleaned
    idx = transcript_chunk.lower().find(cleaned.lower())
    if idx != -1:
        return transcript_chunk[idx : idx + len(cleaned)]
    return None


def _parse_json_items(raw_response: str) -> list[dict[str, Any]]:
    text = raw_response.strip()
    if not text:
        return []
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text).strip()

    parsed: Any = None
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        arr_match = re.search(r"\[.*\]", text, re.DOTALL)
        obj_match = re.search(r"\{.*\}", text, re.DOTALL)
        candidate = arr_match.group(0) if arr_match else (obj_match.group(0) if obj_match else "")
        if not candidate:
            raise ValueError(f"Bad JSON from LLM in actions agent: {raw_response.strip()[:200]}")
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Bad JSON from LLM in actions agent: {raw_response.strip()[:200]}") from exc

    if isinstance(parsed, dict):
        if "items" in parsed and isinstance(parsed["items"], list):
            parsed = parsed["items"]
        elif "actions" in parsed and isinstance(parsed["actions"], list):
            parsed = parsed["actions"]
        else:
            parsed = [parsed]
    if not isinstance(parsed, list):
        raise ValueError(f"Expected JSON list of actions from LLM, got {type(parsed).__name__}")
    return [item for item in parsed if isinstance(item, dict)]


def extract_actions(
    transcript_chunk: str,
    llm: LLMClient,
    meeting_date: Optional[str] = None,
) -> list[dict[str, Optional[str]]]:
    """Extract action items as JSON {task, owner, due, place, priority, quote}."""
    if not transcript_chunk.strip():
        return []

    ref_date = meeting_date or date.today().isoformat()
    prompt = (
        "Extract concrete action items from the meeting transcript excerpt below.\n"
        f"Meeting date (ISO): {ref_date}\n\n"
        "Return ONLY valid JSON (either a JSON array `[...]` or `{\"items\": [...]}`; no markdown fences). "
        "Return `[]` if there are no action items.\n"
        "Each JSON object MUST have these exact 6 keys:\n"
        '- "task": concise description of the task (string)\n'
        '- "owner": person responsible, or null if not stated\n'
        '- "due": due date resolved relative to the meeting date in strict ISO YYYY-MM-DD format, '
        "or null if no due date is stated\n"
        '- "place": physical or virtual place/location if explicitly stated, or null if not stated\n'
        '- "priority": "High", "Medium", or "Low"\n'
        '- "quote": exact verbatim text copied from the transcript excerpt\n\n'
        "Rules: Use null for anything not stated. Never guess owner, due, or place.\n\n"
        f"Transcript excerpt:\n{transcript_chunk}"
    )

    response = llm.generate(prompt, json_mode=True)
    actions: list[dict[str, Optional[str]]] = []
    for item in _parse_json_items(response):
        task = _clean_optional_str(item.get("task"))
        quote = _match_verbatim_quote(item.get("quote"), transcript_chunk)
        # Reject any action item whose quote is missing or not copied from the transcript.
        if not task or not quote:
            continue
        actions.append(
            {
                "task": task,
                "owner": _clean_optional_str(item.get("owner")),
                "due": _normalize_iso_date(item.get("due")),
                "place": _clean_optional_str(item.get("place")),
                "priority": _normalize_priority(item.get("priority")),
                "quote": quote,
            }
        )
    return actions
