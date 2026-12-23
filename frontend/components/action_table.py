"""Reusable light-mode priority-badged action cards component."""

import html
import json
from typing import Any
import streamlit as st

_PRIORITY_STYLES = {
    "high": ("#BE123C", "#FFE4E6", "#FECDD3", "HIGH"),
    "medium": ("#5B4BC4", "#F1EEFF", "#DDD6FE", "MEDIUM"),
    "low": ("#0369A1", "#E0F2FE", "#BAE6FD", "LOW"),
}


def normalize_priority(raw: str) -> str:
    val = raw.strip().lower()
    if "high" in val:
        return "high"
    if "low" in val:
        return "low"
    return "medium"


def action_card_html(item: dict[str, Any]) -> str:
    task = str(item.get("task", "")).strip()
    owner_raw = item.get("owner")
    owner = str(owner_raw).strip() if owner_raw else "Unstated"
    due = item.get("due")
    time_str = item.get("time")
    place = item.get("place")
    quote = item.get("quote")
    agent_status = str(item.get("agent_status") or "Pending").strip()
    agent_output_raw = str(item.get("agent_output") or "").strip()
    prio_key = normalize_priority(str(item.get("priority", "Medium")))
    fg, bg, border, label = _PRIORITY_STYLES[prio_key]
    raw_ts = str(item.get("timestamp", "")).replace(" UTC", "")
    short_ts = raw_ts.split(" ")[-1] if " " in raw_ts else raw_ts
    initials = "".join(part[0].upper() for part in owner.split()[:2])[:2] or "?"

    meta_pills = ""
    if due:
        meta_pills += f'<span class="ma-lang-pill">DUE {html.escape(str(due), quote=True)}</span>'
    if time_str:
        meta_pills += f'<span class="ma-lang-pill">TIME {html.escape(str(time_str), quote=True)}</span>'
    if place:
        meta_pills += f'<span class="ma-lang-pill">{html.escape(str(place), quote=True)}</span>'

    status_pill = (
        '<span class="ma-prio-pill" style="color:#047857;background:#ECFDF5;border-color:#A7F3D0;">AI DONE</span>'
        if agent_status.lower() == "completed"
        else '<span class="ma-lang-pill">PENDING</span>'
    )

    quote_html = ""
    if quote:
        quote_html = (
            f'<div class="ma-tr-box" style="margin-top:0.4rem;">'
            f'<span class="ma-tr-label">QUOTE</span>'
            f'<span>&ldquo;{html.escape(str(quote), quote=True)}&rdquo;</span>'
            f'</div>'
        )

    exec_html = ""
    if agent_output_raw:
        try:
            parsed = json.loads(agent_output_raw)
        except json.JSONDecodeError:
            parsed = {"summary": agent_output_raw}
        if isinstance(parsed, dict):
            role = str(parsed.get("agent_role") or "AI Execution Agent").strip()
            summary = str(parsed.get("summary") or "").strip()
            steps = [str(s).strip() for s in (parsed.get("steps") or []) if str(s).strip()]
            deliverable = str(parsed.get("deliverable") or "").strip()
            steps_html = ""
            if steps:
                lis = "".join(f'<li style="margin:0.15rem 0;">{html.escape(s, quote=True)}</li>' for s in steps[:5])
                steps_html = f'<ul style="margin:0.35rem 0 0 1.1rem;padding:0;color:#334155;font-size:0.84rem;">{lis}</ul>'
            deliv_html = ""
            if deliverable:
                deliv_html = (
                    f'<pre style="margin:0.4rem 0 0 0;padding:0.55rem 0.7rem;border-radius:8px;'
                    f'background:#F8FAFC;border:1px solid #E2E8F0;white-space:pre-wrap;font-size:0.8rem;'
                    f'color:#1E293B;">{html.escape(deliverable, quote=True)}</pre>'
                )
            exec_html = (
                f'<div style="margin-top:0.55rem;padding:0.65rem 0.8rem;border-radius:10px;'
                f'background:#F0FDF4;border:1px solid #BBF7D0;">'
                f'<div style="font-size:0.78rem;font-weight:700;color:#047857;">'
                f'PERFORMED BY {html.escape(role.upper(), quote=True)}</div>'
                f'<div style="font-size:0.86rem;color:#1E293B;margin-top:0.2rem;">'
                f'{html.escape(summary, quote=True)}</div>'
                f'{steps_html}{deliv_html}'
                f'</div>'
            )

    return (
        f'<div class="ma-action-card" style="--card-accent:{fg};">'
        f'<div class="ma-action-top">'
        f'<span class="ma-prio-pill" style="color:{fg};background:{bg};border-color:{border};">{label}</span>'
        f'{status_pill}'
        f'<span class="ma-owner-chip">'
        f'<span class="ma-owner-dot">{html.escape(initials, quote=True)}</span>'
        f'{html.escape(owner, quote=True)}'
        f'</span>'
        f'{meta_pills}'
        f'<span class="ma-ts">{html.escape(short_ts, quote=True)}</span>'
        f'</div>'
        f'<div class="ma-action-task">{html.escape(task, quote=True)}</div>'
        f'{quote_html}'
        f'{exec_html}'
        f'</div>'
    )


def render_action_card(item: dict[str, Any]) -> None:
    st.markdown(f'<div class="ma-action-list">{action_card_html(item)}</div>', unsafe_allow_html=True)


def render_actions(actions: list[dict[str, Any]], priority_filter: str = "All") -> None:
    if not actions:
        msg_title = (
            f"No {priority_filter} priority action items"
            if priority_filter != "All"
            else "No pending action items yet"
        )
        msg_sub = (
            "Switch the priority filter to inspect other tasks."
            if priority_filter != "All"
            else "Tasks, owners, due dates, and verbatim quotes appear here once analyzed."
        )
        st.markdown(
            f'<div class="ma-empty">'
            f'<div class="ma-empty-title">{html.escape(msg_title, quote=True)}</div>'
            f'<div class="ma-empty-sub">{html.escape(msg_sub, quote=True)}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
        return

    cards = "".join(action_card_html(item) for item in actions)
    st.markdown(f'<div class="ma-action-list">{cards}</div>', unsafe_allow_html=True)
