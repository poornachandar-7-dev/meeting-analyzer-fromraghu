"""Action-item extraction agent."""

import re
from backend.core.llm import LLMClient

_EMPTY_MARKERS = {"none", "n/a", "no action items", "none."}


def extract_actions(transcript_chunk: str, llm: LLMClient) -> list[dict[str, str]]:
    """Identify tasks, owners, and priorities from a transcript chunk."""
    prompt = (
        "Extract concrete action items from the following meeting excerpt as one item per line "
        "in the exact format `Task | Owner | Priority` (Priority must be High, Medium, or Low). "
        "Do not include headers or markdown. If there are no action items, return exactly NONE.\n\n"
        f"{transcript_chunk}"
    )
    response = llm.generate(prompt)
    actions: list[dict[str, str]] = []
    for raw in response.splitlines():
        line = re.sub(r"^\s*(?:[-•*]|\d+[.)])\s*", "", raw).strip()
        if not line or line.lower() in _EMPTY_MARKERS:
            continue
        if "|" not in line:
            continue
        parts = [p.strip() for p in line.split("|")]
        task = parts[0]
        if not task or task.lower() in _EMPTY_MARKERS or task.lower() == "task":
            continue
        owner = parts[1] if len(parts) > 1 and parts[1] else "Unassigned"
        priority = parts[2] if len(parts) > 2 and parts[2] else "Medium"
        actions.append(
            {
                "task": task,
                "owner": owner,
                "priority": priority,
            }
        )
    return actions
