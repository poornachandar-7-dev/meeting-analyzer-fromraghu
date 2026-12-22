"""Key facts extraction agent."""

from backend.core.llm import LLMClient


def extract_facts(transcript_chunk: str, llm: LLMClient) -> list[str]:
    """Extract stated facts, figures, and decisions from a transcript chunk."""
    prompt = (
        "Extract concise key facts or decisions from the following meeting excerpt. "
        "Return one fact per line, or an empty response if none:\n\n"
        f"{transcript_chunk}"
    )
    response = llm.generate(prompt)
    return [line.strip("-• ") for line in response.splitlines() if line.strip()]
