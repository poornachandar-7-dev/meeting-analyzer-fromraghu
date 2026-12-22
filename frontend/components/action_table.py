"""Reusable colorful priority-badged action cards component."""

import html
from typing import Any
import streamlit as st

_PRIORITY_STYLES = {
    "high": ("#FB7185", "rgba(244, 63, 94, 0.16)", "rgba(244, 63, 94, 0.45)", "HIGH"),
    "medium": ("#A78BFA", "rgba(139, 92, 246, 0.18)", "rgba(139, 92, 246, 0.45)", "MEDIUM"),
    "low": ("#22D3EE", "rgba(6, 182, 212, 0.16)", "rgba(6, 182, 212, 0.42)", "LOW"),
}


def normalize_priority(raw: str) -> str:
    val = raw.strip().lower()
    if "high" in val:
        return "high"
    if "low" in val:
        return "low"
    return "medium"


def render_actions(actions: list[dict[str, Any]], priority_filter: str = "All") -> None:
    if not actions:
        msg_title = (
            f"No {priority_filter} priority action items"
            if priority_filter != "All"
            else "No action items detected yet"
        )
        msg_sub = (
            "Switch the priority filter above to inspect other tasks."
            if priority_filter != "All"
            else "Tasks, owners, and priorities will populate here as the pipeline analyzes chunks."
        )
        st.markdown(
            f"""
            <div class="ma-empty">
                <div class="ma-empty-title">{html.escape(msg_title)}</div>
                <div class="ma-empty-sub">{html.escape(msg_sub)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    cards: list[str] = ['<div class="ma-action-list">']
    for item in actions:
        task = str(item.get("task", "")).strip()
        owner = str(item.get("owner", "Unassigned")).strip() or "Unassigned"
        prio_key = normalize_priority(str(item.get("priority", "Medium")))
        fg, bg, border, label = _PRIORITY_STYLES[prio_key]
        raw_ts = str(item.get("timestamp", "")).replace(" UTC", "")
        short_ts = raw_ts.split(" ")[-1] if " " in raw_ts else raw_ts
        initials = "".join(part[0].upper() for part in owner.split()[:2])[:2] or "U"

        cards.append(
            f"""
            <div class="ma-action-card ma-reveal-card" style="--card-accent:{fg};">
                <div class="ma-action-top">
                    <span class="ma-prio-pill" style="color:{fg};background:{bg};border-color:{border};">
                        {label}
                    </span>
                    <span class="ma-owner-chip">
                        <span class="ma-owner-dot">{html.escape(initials)}</span>
                        {html.escape(owner)}
                    </span>
                    <span class="ma-ts">{html.escape(short_ts)}</span>
                </div>
                <div class="ma-action-task">{html.escape(task)}</div>
            </div>
            """
        )
    cards.append("</div>")
    st.markdown("".join(cards), unsafe_allow_html=True)
