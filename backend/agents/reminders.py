"""Deadlines, follow-up reminders, and RFC 5545 .ics calendar export agent."""

from datetime import date, datetime, timedelta, timezone
import hashlib
from pathlib import Path
import re
from typing import Any, Optional

from backend.core.llm import LLMClient

_EMPTY_MARKERS = {"none", "n/a", "no reminders", "none."}


def _clean_line(line: str) -> str:
    return re.sub(r"^\s*(?:[-•*]|\d+[.)])\s*", "", line).strip()


def _ics_escape(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
        .replace(",", "\\,")
        .replace(";", "\\;")
    )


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


def build_ics_calendar(
    actions: list[dict[str, Any]],
    calendar_name: str = "Meeting Analyzer Tasks",
) -> tuple[str, int]:
    """Build an RFC 5545 .ics calendar string for actions that have an ISO due date."""
    now_stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Meeting Analyzer//Student MVP//EN",
        "CALSCALE:GREGORIAN",
        f"X-WR-CALNAME:{_ics_escape(calendar_name)}",
    ]

    event_count = 0
    for item in actions:
        due_raw = item.get("due")
        if not due_raw:
            continue
        try:
            due_date = date.fromisoformat(str(due_raw).strip())
        except ValueError:
            continue

        task = str(item.get("task") or "Meeting Task").strip()
        owner = str(item.get("owner") or "").strip()
        priority = str(item.get("priority") or "Medium").strip()
        due_time = str(item.get("time") or "").strip()
        place = str(item.get("place") or "").strip()
        quote = str(item.get("quote") or "").strip()

        uid_seed = f"{task}|{owner}|{due_date.isoformat()}".encode("utf-8")
        uid = hashlib.sha256(uid_seed).hexdigest()[:16] + "@meeting-analyzer"
        summary = f"[{priority}] {task}" + (f" ({owner})" if owner else "")

        desc_parts = [f"Priority: {priority}"]
        if owner:
            desc_parts.append(f"Owner: {owner}")
        if due_time:
            desc_parts.append(f"Time: {due_time}")
        if quote:
            desc_parts.append(f'Quote: "{quote}"')

        dt_start = due_date.strftime("%Y%m%d")
        dt_end = (due_date + timedelta(days=1)).strftime("%Y%m%d")

        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{uid}",
                f"DTSTAMP:{now_stamp}",
                f"DTSTART;VALUE=DATE:{dt_start}",
                f"DTEND;VALUE=DATE:{dt_end}",
                f"SUMMARY:{_ics_escape(summary)}",
                f"DESCRIPTION:{_ics_escape(' | '.join(desc_parts))}",
            ]
        )
        if place:
            lines.append(f"LOCATION:{_ics_escape(place)}")
        lines.append("END:VEVENT")
        event_count += 1

    lines.append("END:VCALENDAR")
    return ("\r\n".join(lines) + "\r\n", event_count)


def export_tasks_ics(
    actions: list[dict[str, Any]],
    output_path: str | Path = "storage/exports/meeting_tasks.ics",
) -> tuple[Optional[Path], int]:
    """Write tasks with due dates to an .ics file. Returns (path, count)."""
    ics_text, count = build_ics_calendar(actions)
    if count == 0:
        return (None, 0)
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(ics_text, encoding="utf-8", newline="")
    return (target, count)
