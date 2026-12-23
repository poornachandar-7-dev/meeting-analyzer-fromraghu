"""Action Execution Agent using PydanticAI to perform or draft extracted action items."""

from typing import Any, Optional
from pydantic import BaseModel, Field
from pydantic_ai import Agent, PromptedOutput

from backend.core.llm import LLMClient, build_pydantic_model, run_pydantic_agent


class ActionExecutionResult(BaseModel):
    agent_role: str = Field(
        description="Specialist role executing this task, e.g. 'Engineering Agent' or 'Operations Agent'."
    )
    summary: str = Field(
        description="Concise summary of the completed work or execution plan produced for this action."
    )
    steps: list[str] = Field(
        default_factory=list,
        description="3-5 concrete execution steps completed or ready for immediate handoff.",
    )
    deliverable: str = Field(
        description="Ready-to-use deliverable: drafted message/email, checklist, command snippet, or runbook note."
    )


def _mock_execution(action: dict[str, Any]) -> ActionExecutionResult:
    task = str(action.get("task") or "").strip() or "Follow up on meeting task"
    owner = str(action.get("owner") or "").strip() or "Assignee"
    due = str(action.get("due") or "").strip()
    due_note = f" (Due: {due})" if due else ""
    place = str(action.get("place") or "").strip()
    place_note = f" @ {place}" if place else ""
    return ActionExecutionResult(
        agent_role="Meeting Execution Agent",
        summary=f"Prepared execution plan and handoff deliverable for {owner}: {task}{due_note}.",
        steps=[
            f"Confirmed task scope from transcript quote and assigned priority ({action.get('priority', 'Medium')}).",
            f"Prepared checklist and owner handoff brief for {owner}{place_note}.",
            "Drafted ready-to-send status/execution message for team confirmation.",
        ],
        deliverable=(
            f"Hi {owner},\n\n"
            f"Action required: {task}{due_note}{place_note}.\n"
            f"Please confirm once completed so we can close this item."
        ),
    )


def execute_action_item(
    action: dict[str, Any],
    transcript_context: str = "",
    llm: Optional[LLMClient] = None,
) -> ActionExecutionResult:
    """Run a PydanticAI agent to perform/prepare an extracted action item."""
    client = llm or LLMClient()
    if client.provider == "mock":
        return _mock_execution(action)

    model, settings = build_pydantic_model(client)
    agent = Agent(
        model,
        output_type=PromptedOutput(ActionExecutionResult),
        model_settings=settings,
        instructions=(
            "You are an autonomous AI execution agent inside MeetMind AI. "
            "Given a specific meeting action item and optional meeting transcript context, "
            "actually perform the preparatory work: identify the best specialist agent_role, "
            "summarize what was produced, list 3-5 concrete steps, and write a practical, "
            "ready-to-use deliverable (such as an owner handoff message, technical remediation checklist, "
            "or draft email). Be concise and grounded strictly in the task and context."
        ),
    )
    prompt = (
        f"Action Item:\n"
        f"- Task: {action.get('task') or ''}\n"
        f"- Owner: {action.get('owner') or 'Unstated'}\n"
        f"- Due: {action.get('due') or 'Unstated'}\n"
        f"- Time: {action.get('time') or 'Unstated'}\n"
        f"- Place: {action.get('place') or 'Unstated'}\n"
        f"- Priority: {action.get('priority') or 'Medium'}\n"
        f"- Quote: {action.get('quote') or 'N/A'}\n\n"
        f"Transcript Context:\n{transcript_context[:2000] or 'N/A'}"
    )
    return run_pydantic_agent(agent, prompt)
