"""Deadlines and follow-up reminders agent."""

from backend.core.llm import LLMClient


def extract_reminders(transcript_chunk: str, llm: LLMClient) -> list[str]:
    """Extract upcoming dates, deadlines, or follow-up reminders."""
    prompt = (
        "Extract any deadlines, scheduled dates, or follow-up reminders from the "
        "following excerpt. Return one reminder per line, or empty if none:\n\n"
        f"{transcript_chunk}"
    )
    response = llm.generate(prompt)
    return [line.strip("-• ") for line in response.splitlines() if line.strip()]
