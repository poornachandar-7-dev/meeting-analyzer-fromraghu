"""Agent 4: Decision extraction agent (PydanticAI + strict verbatim quote validation)."""

from datetime import date
import re
from typing import Optional

from pydantic import BaseModel, Field
from pydantic_ai import Agent, PromptedOutput

from backend.core.llm import LLMClient, build_pydantic_model, run_pydantic_agent

_NULL_STRINGS = {"", "none", "null", "n/a", "na", "unassigned", "unknown", "not stated"}
_DECISION_CUE_RE = re.compile(
    r"\b(?:decided|agreed|confirmed|approved|finalized|resolved|keep\s+the\s+legacy|target\s+.*date)\b",
    re.IGNORECASE,
)


class DecisionItem(BaseModel):
    decision: str = Field(description="Concise statement of the decision agreed in the meeting.")
    owner: Optional[str] = Field(default=None, description="Decision maker or group, or null if not stated.")
    rationale: Optional[str] = Field(default=None, description="Stated reason/context, or null if not stated.")
    quote: str = Field(description="Exact verbatim text copied from the transcript excerpt.")


class DecisionExtractionResult(BaseModel):
    items: list[DecisionItem] = Field(default_factory=list)


def _clean_optional(val: Optional[str]) -> Optional[str]:
    if val is None:
        return None
    text = str(val).strip()
    if text.lower() in _NULL_STRINGS:
        return None
    return text


def _match_verbatim_quote(quote_val: Optional[str], transcript_chunk: str) -> Optional[str]:
    cleaned = _clean_optional(quote_val)
    if not cleaned:
        return None
    if cleaned in transcript_chunk:
        return cleaned
    idx = transcript_chunk.lower().find(cleaned.lower())
    if idx != -1:
        return transcript_chunk[idx : idx + len(cleaned)]
    return None


def _mock_decisions(transcript_chunk: str) -> list[DecisionItem]:
    found: list[DecisionItem] = []
    for raw in transcript_chunk.splitlines():
        line = raw.strip()
        if not line or not _DECISION_CUE_RE.search(line):
            continue
        speaker_m = re.match(r"^([A-Za-z]+)\s*(?:\([^)]+\))?:", line)
        owner = speaker_m.group(1) if speaker_m else None
        body = re.sub(r"^(?:[A-Za-z]+\s*(?:\([^)]+\))?:\s*)", "", line)
        found.append(
            DecisionItem(
                decision=body.rstrip("."),
                owner=owner,
                rationale=None,
                quote=line,
            )
        )
    return found


def extract_decisions(
    transcript_chunk: str,
    llm: LLMClient,
    meeting_date: Optional[str] = None,
) -> list[dict[str, Optional[str]]]:
    """Extract verified meeting decisions via PydanticAI."""
    if not transcript_chunk.strip():
        return []

    if llm.provider == "mock":
        raw_items = _mock_decisions(transcript_chunk)
    else:
        ref_date = meeting_date or date.today().isoformat()
        model, settings = build_pydantic_model(llm)
        agent = Agent(
            model,
            output_type=PromptedOutput(DecisionExtractionResult),
            model_settings=settings,
            instructions=(
                "Extract explicit decisions or agreements made in the meeting transcript excerpt. "
                f"Meeting date (ISO): {ref_date}. "
                "Use null for owner or rationale if not stated; never guess. "
                "'quote' MUST be copied verbatim from the transcript excerpt. "
                "Return items=[] if no clear decision was stated."
            ),
        )
        result: DecisionExtractionResult = run_pydantic_agent(
            agent,
            f"Transcript excerpt:\n{transcript_chunk}",
        )
        raw_items = result.items

    decisions: list[dict[str, Optional[str]]] = []
    for item in raw_items:
        decision = _clean_optional(item.decision)
        quote = _match_verbatim_quote(item.quote, transcript_chunk)
        if not decision or not quote:
            continue
        decisions.append(
            {
                "decision": decision,
                "owner": _clean_optional(item.owner),
                "rationale": _clean_optional(item.rationale),
                "quote": quote,
            }
        )
    return decisions
