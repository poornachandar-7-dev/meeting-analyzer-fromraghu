"""Agent 3: Deadline & Action-item extraction agent (PydanticAI + strict quote check)."""

from datetime import date
import json
import re
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field
from pydantic_ai import Agent, PromptedOutput

from backend.core.llm import LLMClient, build_pydantic_model, run_pydantic_agent

_NULL_STRINGS = {"", "none", "null", "n/a", "na", "unassigned", "unknown", "not stated"}
_VALID_PRIORITIES = {"high": "High", "medium": "Medium", "low": "Low"}


class DeadlineItem(BaseModel):
    task: str = Field(description="Concise description of the committed task or deadline.")
    owner: Optional[str] = Field(default=None, description="Person responsible, or null if not stated.")
    due: Optional[str] = Field(default=None, description="ISO YYYY-MM-DD due date, or null if not stated.")
    time: Optional[str] = Field(default=None, description="Explicit time if stated, else null.")
    place: Optional[str] = Field(default=None, description="Explicit place/location if stated, else null.")
    priority: Literal["High", "Medium", "Low"] = "Medium"
    quote: str = Field(description="Exact verbatim text copied from the transcript excerpt.")


class DeadlineExtractionResult(BaseModel):
    items: list[DeadlineItem] = Field(default_factory=list)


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


def _validate_items(
    raw_items: list[DeadlineItem],
    transcript_chunk: str,
) -> list[dict[str, Optional[str]]]:
    actions: list[dict[str, Optional[str]]] = []
    for item in raw_items:
        task = _clean_optional_str(item.task)
        quote = _match_verbatim_quote(item.quote, transcript_chunk)
        # Reject any item whose quote is missing or not found in the transcript.
        if not task or not quote:
            continue
        actions.append(
            {
                "task": task,
                "owner": _clean_optional_str(item.owner),
                "due": _normalize_iso_date(item.due),
                "time": _clean_optional_str(item.time),
                "place": _clean_optional_str(item.place),
                "priority": _normalize_priority(item.priority),
                "quote": quote,
            }
        )
    return actions


def extract_actions(
    transcript_chunk: str,
    llm: LLMClient,
    meeting_date: Optional[str] = None,
) -> list[dict[str, Optional[str]]]:
    """Extract structured action/deadline items via PydanticAI."""
    if not transcript_chunk.strip():
        return []

    ref_date = meeting_date or date.today().isoformat()

    if llm.provider == "mock":
        prompt = (
            f"Extract action items. Meeting date (ISO): {ref_date}\n\n"
            f"Transcript excerpt:\n{transcript_chunk}"
        )
        raw = json.loads(llm.generate(prompt, json_mode=True) or "[]")
        mock_items = [DeadlineItem(**entry) for entry in raw if isinstance(entry, dict)]
        return _validate_items(mock_items, transcript_chunk)

    model, settings = build_pydantic_model(llm)
    agent = Agent(
        model,
        output_type=PromptedOutput(DeadlineExtractionResult),
        model_settings=settings,
        instructions=(
            "Extract concrete action items and deadlines from the meeting transcript excerpt. "
            f"Meeting date (ISO): {ref_date}. "
            "Resolve 'due' dates relative to the meeting date into strict ISO YYYY-MM-DD format, "
            "or null if no due date is stated. Use null for owner, due, time, or place if not explicitly stated; "
            "never guess. 'quote' MUST be copied verbatim from the transcript excerpt. "
            "Return items=[] if there are no action items."
        ),
    )
    prompt = f"Meeting date (ISO): {ref_date}\n\nTranscript excerpt:\n{transcript_chunk}"
    result: DeadlineExtractionResult = run_pydantic_agent(agent, prompt)
    return _validate_items(result.items, transcript_chunk)
