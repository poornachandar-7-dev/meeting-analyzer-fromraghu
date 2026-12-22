"""Action-item extraction agent."""

from backend.core.llm import LLMClient


def extract_actions(transcript_chunk: str, llm: LLMClient) -> list[dict[str, str]]:
    """Identify tasks, owners, and deadlines from a transcript chunk."""
    prompt = (
        "Extract action items from the following meeting excerpt as one item per line "
        "in the format `Task | Owner | Priority`:\n\n"
        f"{transcript_chunk}"
    )
    response = llm.generate(prompt)
    actions: list[dict[str, str]] = []
    for line in response.splitlines():
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split("|")]
        actions.append(
            {
                "task": parts[0],
                "owner": parts[1] if len(parts) > 1 else "Unassigned",
                "priority": parts[2] if len(parts) > 2 else "Medium",
            }
        )
    return actions
