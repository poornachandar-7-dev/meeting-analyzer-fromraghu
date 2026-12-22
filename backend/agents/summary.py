"""Rolling and final meeting summary agent."""

from backend.core.llm import LLMClient


def update_summary(previous_summary: str, new_chunk: str, llm: LLMClient) -> str:
    """Update the rolling summary with a newly transcribed segment."""
    prompt = (
        "Update the rolling meeting summary using the new transcript excerpt. "
        "Keep it concise, factual, and under 5 sentences.\n\n"
        f"Previous summary:\n{previous_summary or 'None'}\n\n"
        f"New excerpt:\n{new_chunk}"
    )
    return llm.generate(prompt).strip()
