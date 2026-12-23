"""Agent 2: Rolling and structured meeting summary agent (PydanticAI)."""

from pydantic import BaseModel, Field
from pydantic_ai import Agent, PromptedOutput

from backend.core.llm import LLMClient, build_pydantic_model, run_pydantic_agent


class MeetingSummary(BaseModel):
    overview: str = Field(description="Concise factual rolling summary (2-4 sentences).")
    key_points: list[str] = Field(
        default_factory=list,
        description="Important discussion points, metrics, or status updates.",
    )
    topics: list[str] = Field(
        default_factory=list,
        description="Short topic tags discussed so far.",
    )


def _mock_summary(previous_summary: str, new_chunk: str) -> MeetingSummary:
    lines = [ln.strip() for ln in new_chunk.splitlines() if ln.strip()]
    joined = " ".join(lines)
    snippet = joined[:220] + ("..." if len(joined) > 220 else "")
    overview = f"{previous_summary.strip()} {snippet}".strip() if previous_summary else snippet
    return MeetingSummary(
        overview=overview[:420],
        key_points=[ln[:140] for ln in lines[:4]],
        topics=["Meeting Sync"],
    )


def generate_structured_summary(
    previous_summary: str,
    new_chunk: str,
    llm: LLMClient,
) -> MeetingSummary:
    """Update the rolling structured MeetingSummary using PydanticAI."""
    if not new_chunk.strip():
        return MeetingSummary(overview=previous_summary or "", key_points=[], topics=[])

    if llm.provider == "mock":
        return _mock_summary(previous_summary, new_chunk)

    model, settings = build_pydantic_model(llm)
    agent = Agent(
        model,
        output_type=PromptedOutput(MeetingSummary),
        model_settings=settings,
        instructions=(
            "You update a rolling meeting summary strictly from the provided transcript. "
            "Never invent facts, owners, or dates. Keep `overview` concise and factual (2-4 sentences), "
            "`key_points` as crisp bullet strings, and `topics` as short 1-3 word tags."
        ),
    )
    prompt = (
        f"Previous summary:\n{previous_summary or 'None'}\n\n"
        f"New transcript excerpt:\n{new_chunk}"
    )
    return run_pydantic_agent(agent, prompt)


def update_summary(previous_summary: str, new_chunk: str, llm: LLMClient) -> str:
    """Return formatted summary text for SQLite storage and UI display."""
    result = generate_structured_summary(previous_summary, new_chunk, llm)
    return result.overview.strip()
