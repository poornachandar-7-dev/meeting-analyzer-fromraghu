"""Reusable colorful multilingual transcript stream component."""

import html
import re
from typing import Any
import streamlit as st

_SPEAKER_PALETTES = [
    ("#38BDF8", "rgba(56, 189, 248, 0.16)", "rgba(56, 189, 248, 0.42)"),   # Electric Cyan
    ("#A78BFA", "rgba(167, 139, 250, 0.18)", "rgba(167, 139, 250, 0.45)"), # Neon Violet
    ("#60A5FA", "rgba(96, 165, 250, 0.16)", "rgba(96, 165, 250, 0.42)"),   # Cobalt Blue
    ("#F472B6", "rgba(244, 114, 182, 0.16)", "rgba(244, 114, 182, 0.42)"), # Berry Pink
    ("#34D399", "rgba(52, 211, 153, 0.16)", "rgba(52, 211, 153, 0.42)"),   # Mint Emerald
]

_SPEAKER_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 ._-]{0,30}(?:\([^)]{1,24}\))?)\s*:\s*(.+)$")


def parse_speaker(raw_text: str) -> tuple[str, str]:
    """Split 'Speaker (Role): text' into (speaker_name, utterance_body)."""
    match = _SPEAKER_RE.match(raw_text.strip())
    if not match:
        return ("Speaker", raw_text.strip())
    return (match.group(1).strip(), match.group(2).strip())


def speaker_palette(speaker: str) -> tuple[str, str, str]:
    idx = sum(ord(ch) for ch in speaker) % len(_SPEAKER_PALETTES)
    return _SPEAKER_PALETTES[idx]


def _highlight_text(body: str, query: str) -> str:
    escaped_body = html.escape(body, quote=True)
    if not query.strip():
        return escaped_body
    pattern = re.compile(re.escape(html.escape(query.strip(), quote=True)), re.IGNORECASE)
    return pattern.sub(lambda m: f'<mark class="ma-mark">{m.group(0)}</mark>', escaped_body)


def render_transcript(
    entries: list[dict[str, Any]],
    search_query: str = "",
    show_translation: bool = True,
    target_language: str = "English",
) -> None:
    if not entries:
        msg_title = (
            "No matching transcript lines"
            if search_query.strip()
            else "Awaiting live audio or multilingual transcript stream"
        )
        msg_sub = (
            f'No segments match "{search_query.strip()}". Clear the filter to view all lines.'
            if search_query.strip()
            else "Start the backend loop or queue transcript lines from the left control rail."
        )
        st.markdown(
            f'<div class="ma-empty">'
            f'<div class="ma-empty-title">{html.escape(msg_title, quote=True)}</div>'
            f'<div class="ma-empty-sub">{html.escape(msg_sub, quote=True)}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
        return

    blocks: list[str] = ['<div class="ma-transcript-feed">']
    for item in entries:
        raw_ts = str(item.get("timestamp", "")).replace(" UTC", "")
        short_ts = raw_ts.split(" ")[-1] if " " in raw_ts else raw_ts
        raw_text = str(item.get("text", "")).strip()
        lang = str(item.get("language", "unknown") or "unknown").upper()
        translated = str(item.get("translated_text", "") or "").strip()

        match = _SPEAKER_RE.match(raw_text)
        if match:
            speaker = match.group(1).strip()
            body = match.group(2).strip()
            fg, bg, border = speaker_palette(speaker)
            initials = "".join(part[0].upper() for part in speaker.split()[:2])[:2] or "S"
            speaker_html = (
                f'<span class="ma-speaker" style="color:{fg};background:{bg};border-color:{border};">'
                f'<span class="ma-avatar" style="background:{fg};color:#080B18;">{html.escape(initials, quote=True)}</span>'
                f'{html.escape(speaker, quote=True)}</span>'
            )
        else:
            body = raw_text
            fg = "#8B5CF6"
            speaker_html = '<span class="ma-speaker ma-speaker-anon">Audio Segment</span>'

        lang_badge = f'<span class="ma-lang-pill">{html.escape(lang, quote=True)}</span>'
        tr_block = ""
        if show_translation and translated:
            tr_block = (
                f'<div class="ma-tr-box">'
                f'<span class="ma-tr-label">{html.escape(target_language, quote=True)}</span>'
                f'<span>{_highlight_text(translated, search_query)}</span>'
                f'</div>'
            )

        # Single-line concatenation avoids CommonMark 4-space indented code-block parsing.
        blocks.append(
            f'<div class="ma-utterance ma-reveal-card" style="--utt-accent:{fg};">'
            f'<div class="ma-utterance-meta">'
            f'<span class="ma-meta-left">{speaker_html}{lang_badge}</span>'
            f'<span class="ma-ts">{html.escape(short_ts, quote=True)}</span>'
            f'</div>'
            f'<div class="ma-utterance-body">{_highlight_text(body, search_query)}</div>'
            f'{tr_block}'
            f'</div>'
        )
    blocks.append("</div>")
    st.markdown("".join(blocks), unsafe_allow_html=True)
