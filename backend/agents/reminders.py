"""Deadlines and follow-up reminders agent."""

import re
from backend.core.llm import LLMClient

_EMPTY_MARKERS = {"none", "n/a", "no reminders", "none."}


def _clean_line(line: str) -> str:
    return re.sub(r"^\s*(?:[-•*]|\d+[.)])\s*", "", line).strip()


def extract_reminders(transcript_chunk: str, llm: LLMClient) -> list[str]:
    """Extract upcoming dates, deadlines, or follow-up reminders."""
    prompt = (
        "Extract any deadlines, scheduled dates, or follow-up reminders from the "
        "following excerpt. Return one concise reminder per line without markdown. "
        "If there are none, return exactly NONE.\n\n"
        f"{transcript_chunk}"
    )
    response = llm.generate(prompt)
    reminders: list[str] = []
    for raw in response.splitlines():
        cleaned = _clean_line(raw)
        if not cleaned or cleaned.lower() in _EMPTY_MARKERS:
            continue
        reminders.append(cleaned)
    return reminders
