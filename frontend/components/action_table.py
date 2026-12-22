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
            else "Tasks, owners, due dates, and quotes will populate here."
        )
        st.markdown(
            f'<div class="ma-empty">'
            f'<div class="ma-empty-title">{html.escape(msg_title, quote=True)}</div>'
            f'<div class="ma-empty-sub">{html.escape(msg_sub, quote=True)}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
        return

    cards: list[str] = ['<div class="ma-action-list">']
    for item in actions:
        task = str(item.get("task", "")).strip()
        owner_raw = item.get("owner")
        owner = str(owner_raw).strip() if owner_raw else "Unstated"
        due = item.get("due")
        place = item.get("place")
        quote = item.get("quote")
        prio_key = normalize_priority(str(item.get("priority", "Medium")))
        fg, bg, border, label = _PRIORITY_STYLES[prio_key]
        raw_ts = str(item.get("timestamp", "")).replace(" UTC", "")
        short_ts = raw_ts.split(" ")[-1] if " " in raw_ts else raw_ts
        initials = "".join(part[0].upper() for part in owner.split()[:2])[:2] or "?"

        meta_pills = ""
        if due:
            meta_pills += f'<span class="ma-lang-pill">DUE {html.escape(str(due), quote=True)}</span>'
        if place:
            meta_pills += f'<span class="ma-lang-pill">{html.escape(str(place), quote=True)}</span>'

        quote_html = ""
        if quote:
            quote_html = (
                f'<div class="ma-tr-box" style="margin-top:0.4rem;">'
                f'<span class="ma-tr-label">QUOTE</span>'
                f'<span>&ldquo;{html.escape(str(quote), quote=True)}&rdquo;</span>'
                f'</div>'
            )

        cards.append(
            f'<div class="ma-action-card ma-reveal-card" style="--card-accent:{fg};">'
            f'<div class="ma-action-top">'
            f'<span class="ma-prio-pill" style="color:{fg};background:{bg};border-color:{border};">{label}</span>'
            f'<span class="ma-owner-chip">'
            f'<span class="ma-owner-dot">{html.escape(initials, quote=True)}</span>'
            f'{html.escape(owner, quote=True)}'
            f'</span>'
            f'{meta_pills}'
            f'<span class="ma-ts">{html.escape(short_ts, quote=True)}</span>'
            f'</div>'
            f'<div class="ma-action-task">{html.escape(task, quote=True)}</div>'
            f'{quote_html}'
            f'</div>'
        )
    cards.append("</div>")
    st.markdown("".join(cards), unsafe_allow_html=True)
