"""Reusable light-mode escaped speaker-badged transcript stream component."""

import html
import re
from typing import Any
import streamlit as st

_SPEAKER_PALETTES = [
    ("#4338CA", "#EEF2FF", "#C7D2FE"),  # Indigo
    ("#0369A1", "#E0F2FE", "#BAE6FD"),  # Cobalt Sky
    ("#6D28D9", "#F3E8FF", "#DDD6FE"),  # Violet
    ("#BE185D", "#FCE7F3", "#FBCFE8"),  # Berry
    ("#047857", "#D1FAE5", "#A7F3D0"),  # Emerald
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
    view_mode: str = "Both",
) -> None:
    if not entries:
        msg_title = (
            "No matching transcript lines"
            if search_query.strip()
            else "Awaiting live audio or transcript stream"
        )
        msg_sub = (
            f'No segments match "{search_query.strip()}". Clear the search filter to view all lines.'
            if search_query.strip()
            else "Upload an audio/transcript file in New Analysis or start the backend live loop."
        )
        st.markdown(
            f'<div class="ma-empty">'
            f'<div class="ma-empty-title">{html.escape(msg_title, quote=True)}</div>'
            f'<div class="ma-empty-sub">{html.escape(msg_sub, quote=True)}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
        return

    mode = view_mode if view_mode in {"Original", "Translated", "Both"} else "Both"
    blocks: list[str] = ['<div class="ma-transcript-feed">']
    for item in entries:
        seg_ts = str(item.get("segment_ts", "") or "").strip()
        raw_ts = str(item.get("timestamp", "")).replace(" UTC", "")
        short_ts = seg_ts or (raw_ts.split(" ")[-1] if " " in raw_ts else raw_ts)
        raw_text = str(item.get("text", "")).strip()
        explicit_speaker = str(item.get("speaker", "") or "").strip()
        lang = str(item.get("language", "unknown") or "unknown").upper()
        translated = str(item.get("translated_text", "") or "").strip()

        match = _SPEAKER_RE.match(raw_text)
        if match:
            speaker = explicit_speaker or match.group(1).strip()
            body = match.group(2).strip()
        elif explicit_speaker:
            speaker = explicit_speaker
            body = raw_text
        else:
            speaker = ""
            body = raw_text

        if speaker:
            fg, bg, border = speaker_palette(speaker)
            initials = "".join(
                re.sub(r"[^A-Za-z0-9]", "", part)[:1].upper()
                for part in speaker.split()[:2]
            )[:2] or "S"
            speaker_html = (
                f'<span class="ma-speaker" style="color:{fg};background:{bg};border-color:{border};">'
                f'<span class="ma-avatar" style="background:{fg};">{html.escape(initials, quote=True)}</span>'
                f'{html.escape(speaker, quote=True)}</span>'
            )
        else:
            fg = "#6D5BD0"
            speaker_html = '<span class="ma-speaker ma-speaker-anon">Audio Segment</span>'

        lang_badge = f'<span class="ma-lang-pill">{html.escape(lang, quote=True)}</span>'

        if mode == "Original":
            body_html = f'<div class="ma-utterance-body">{_highlight_text(body, search_query)}</div>'
            tr_block = ""
        elif mode == "Translated":
            if translated:
                body_html = (
                    f'<div class="ma-utterance-body">{_highlight_text(translated, search_query)}</div>'
                )
            else:
                body_html = (
                    f'<div class="ma-utterance-body">{_highlight_text(body, search_query)}</div>'
                    f'<div class="ma-tr-box"><span class="ma-tr-label">{html.escape(target_language, quote=True)}</span>'
                    f'<span>No separate translation stored (verbatim original shown)</span></div>'
                )
            tr_block = ""
        else:
            body_html = f'<div class="ma-utterance-body">{_highlight_text(body, search_query)}</div>'
            tr_block = ""
            if show_translation and translated:
                tr_block = (
                    f'<div class="ma-tr-box">'
                    f'<span class="ma-tr-label">{html.escape(target_language, quote=True)}</span>'
                    f'<span>{_highlight_text(translated, search_query)}</span>'
                    f'</div>'
                )

        blocks.append(
            f'<div class="ma-utterance" style="--utt-accent:{fg};">'
            f'<div class="ma-utterance-meta">'
            f'<span class="ma-meta-left">{speaker_html}{lang_badge}</span>'
            f'<span class="ma-ts">{html.escape(short_ts, quote=True)}</span>'
            f'</div>'
            f'{body_html}'
            f'{tr_block}'
            f'</div>'
        )
    blocks.append("</div>")
    st.markdown("".join(blocks), unsafe_allow_html=True)
