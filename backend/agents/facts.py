"""Key facts extraction agent."""

import re
from backend.core.llm import LLMClient

_EMPTY_MARKERS = {"none", "n/a", "no facts", "no key facts", "none."}


def _clean_line(line: str) -> str:
    return re.sub(r"^\s*(?:[-•*]|\d+[.)])\s*", "", line).strip()


def extract_facts(transcript_chunk: str, llm: LLMClient) -> list[str]:
    """Extract stated facts, figures, and decisions from a transcript chunk."""
    prompt = (
        "Extract concise key facts, metrics, or decisions from the following meeting excerpt. "
        "Return one fact per line without numbering or markdown. "
        "If there are none, return exactly NONE.\n\n"
        f"{transcript_chunk}"
    )
    response = llm.generate(prompt)
    facts: list[str] = []
    for raw in response.splitlines():
        cleaned = _clean_line(raw)
        if not cleaned or cleaned.lower() in _EMPTY_MARKERS:
            continue
        facts.append(cleaned)
    return facts
