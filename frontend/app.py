"""Streamlit Purple & Blue AI dashboard with Auth, Retrieval Preferences, and Live Multilingual Captions."""

from collections import Counter
from datetime import datetime
import html
import os
from pathlib import Path
from typing import Any
from uuid import uuid4
import altair as alt
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from backend.core.llm import LLMClient
from backend.core.store import MeetingStore
from frontend.components.action_table import normalize_priority, render_actions
from frontend.components.effects import (
    inject_motion_effects,
    orb_3d_html,
    render_smooth_loader,
)
from frontend.components.transcript_view import parse_speaker, render_transcript

load_dotenv()

st.set_page_config(
    page_title="Meeting Analyzer — Multilingual AI Control Room",
    layout="wide",
    initial_sidebar_state="expanded",
)

TARGET_LANGUAGES = [
    "English",
    "Hindi",
    "Spanish",
    "French",
    "German",
    "Japanese",
    "Tamil",
    "Mandarin",
]

AUDIO_SOURCE_OPTIONS = {
    "demo": "Simulated Live Multilingual Demo",
    "loopback": "System Loopback (Zoom / Meet / Teams)",
    "mic": "Microphone Only",
    "both": "Parallel System Loopback + Mic",
}

_SVGS = {
    "spark": (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="m12 3-1.9 5.8a2 2 0 0 1-1.3 1.3L3 12l5.8 1.9a2 2 0 0 1 1.3 1.3L12 21l1.9-5.8'
        'a2 2 0 0 1 1.3-1.3L21 12l-5.8-1.9a2 2 0 0 1-1.3-1.3Z"/></svg>'
    ),
    "mic": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"/>'
        '<path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" x2="12" y1="19" y2="22"/></svg>'
    ),
    "check": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<rect width="18" height="18" x="3" y="3" rx="4"/><path d="m9 12 2 2 4-4"/></svg>'
    ),
    "bolt": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/></svg>'
    ),
    "bell": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/>'
        '<path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/></svg>'
    ),
    "chart": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M3 3v18h18"/><path d="m19 9-5 5-4-4-3 3"/></svg>'
    ),
    "lock": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"/>'
        '<path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>'
    ),
    "sliders": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<line x1="4" x2="4" y1="21" y2="14"/><line x1="4" x2="4" y1="10" y2="3"/>'
        '<line x1="12" x2="12" y1="21" y2="12"/><line x1="12" x2="12" y1="8" y2="3"/>'
        '<line x1="20" x2="20" y1="21" y2="16"/><line x1="20" x2="20" y1="12" y2="3"/>'
        '<line x1="2" x2="6" y1="14" y2="14"/><line x1="10" x2="14" y1="8" y2="8"/>'
        '<line x1="18" x2="22" y1="16" y2="16"/></svg>'
    ),
}

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fira+Code:wght@400;500;600&family=Fira+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@600;700&display=swap');

:root {
    --bg-canvas: #080B18;
    --bg-surface: rgba(17, 22, 43, 0.88);
    --bg-surface-2: #182040;
    --border-subtle: rgba(139, 92, 246, 0.22);
    --border-strong: rgba(56, 189, 248, 0.45);
    --text-primary: #F8FAFC;
    --text-secondary: #E2E8F0;
    --text-muted: #94A3B8;
    --ai-violet: #8B5CF6;
    --ai-blue: #3B82F6;
    --ai-cyan: #06B6D4;
    --ai-sky: #38BDF8;
    --ai-pink: #EC4899;
}

.stApp {
    background:
        radial-gradient(980px 480px at 10% -8%, rgba(139, 92, 246, 0.24), transparent 58%),
        radial-gradient(880px 460px at 92% -6%, rgba(59, 130, 246, 0.22), transparent 58%),
        radial-gradient(640px 360px at 55% 18%, rgba(6, 182, 212, 0.12), transparent 62%),
        var(--bg-canvas);
    color: var(--text-primary);
    font-family: 'Fira Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}

.block-container {
    padding-top: 1.35rem;
    padding-bottom: 2.25rem;
    max-width: 1460px;
}

section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0C1024 0%, #080B18 100%);
    border-right: 1px solid var(--border-subtle);
}

button:focus-visible, input:focus-visible, textarea:focus-visible {
    outline: 2px solid var(--ai-sky) !important;
    outline-offset: 2px !important;
}

/* Aurora Masthead */
.ma-masthead {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    padding: 1.05rem 1.35rem;
    margin-bottom: 1rem;
    background: linear-gradient(125deg, rgba(139, 92, 246, 0.18) 0%, rgba(59, 130, 246, 0.14) 52%, rgba(6, 182, 212, 0.12) 100%);
    border: 1px solid rgba(139, 92, 246, 0.35);
    border-radius: 14px;
    box-shadow: 0 12px 36px rgba(8, 11, 24, 0.45);
}
.ma-brand { display: flex; flex-direction: column; gap: 0.25rem; }
.ma-kicker {
    display: inline-flex; align-items: center; gap: 0.5rem;
    font-family: 'Fira Code', monospace; font-size: 0.72rem; font-weight: 500;
    letter-spacing: 0.08em; text-transform: uppercase; color: #A5F3FC;
}
.ma-dot {
    width: 8px; height: 8px; border-radius: 999px; background: var(--ai-cyan);
    box-shadow: 0 0 0 0 rgba(6, 182, 212, 0.7);
    animation: ma-pulse 2.1s infinite;
}
@keyframes ma-pulse {
    0% { box-shadow: 0 0 0 0 rgba(6, 182, 212, 0.65); }
    70% { box-shadow: 0 0 0 8px rgba(6, 182, 212, 0); }
    100% { box-shadow: 0 0 0 0 rgba(6, 182, 212, 0); }
}
@media (prefers-reduced-motion: reduce) {
    .ma-dot { animation: none; }
    * { transition: none !important; }
}
.ma-title {
    margin: 0; font-family: 'Space Grotesk', 'Fira Sans', sans-serif;
    font-size: 1.7rem; font-weight: 700; letter-spacing: -0.02em;
    background: linear-gradient(90deg, #F8FAFC 0%, #C4B5FD 48%, #67E8F9 100%);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent; line-height: 1.15;
}
.ma-telemetry { display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; }
.ma-pill {
    font-family: 'Fira Code', monospace; font-size: 0.73rem;
    padding: 0.36rem 0.7rem; border-radius: 999px;
    background: rgba(17, 22, 43, 0.85); border: 1px solid rgba(96, 165, 250, 0.32);
    color: var(--text-secondary);
}
.ma-pill strong { color: #C4B5FD; font-weight: 600; }

/* Hero Panel for Auth / Preferences */
.ma-hero-panel {
    background: linear-gradient(135deg, rgba(139, 92, 246, 0.16), rgba(59, 130, 246, 0.12));
    border: 1px solid rgba(139, 92, 246, 0.36);
    border-radius: 14px;
    padding: 1.25rem 1.4rem;
    margin-bottom: 1rem;
}
.ma-hero-sub { color: var(--text-secondary); font-size: 0.92rem; margin-top: 0.35rem; }

/* KPI Strip */
.ma-kpi-grid {
    display: grid; grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 0.8rem; margin-bottom: 1rem;
}
@media (max-width: 960px) { .ma-kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 520px) { .ma-kpi-grid { grid-template-columns: 1fr; } }
.ma-kpi {
    position: relative; overflow: hidden;
    background: var(--kpi-bg, var(--bg-surface));
    border: 1px solid var(--kpi-border, var(--border-subtle));
    border-radius: 12px; padding: 0.85rem 1rem;
}
.ma-kpi::before {
    content: ""; position: absolute; top: 0; left: 0; right: 0; height: 3px;
    background: var(--kpi-grad);
}
.ma-kpi-label {
    font-size: 0.73rem; font-weight: 600; text-transform: uppercase;
    letter-spacing: 0.06em; color: var(--text-secondary); opacity: 0.85; margin-bottom: 0.25rem;
}
.ma-kpi-val {
    font-family: 'Fira Code', monospace; font-variant-numeric: tabular-nums;
    font-size: 1.65rem; font-weight: 600; color: var(--text-primary); line-height: 1.1;
}

/* Section Headers */
.ma-section-head {
    display: flex; align-items: center; justify-content: space-between;
    margin: 0.3rem 0 0.65rem 0; padding-bottom: 0.4rem;
    border-bottom: 1px solid var(--border-subtle);
}
.ma-section-left { display: inline-flex; align-items: center; gap: 0.5rem; }
.ma-section-icon {
    display: inline-flex; align-items: center; justify-content: center;
    width: 28px; height: 28px; border-radius: 8px;
    color: var(--icon-fg, #A78BFA);
    background: var(--icon-bg, rgba(139, 92, 246, 0.18));
    border: 1px solid var(--icon-border, rgba(139, 92, 246, 0.35));
}
.ma-section-title {
    font-family: 'Space Grotesk', 'Fira Sans', sans-serif;
    font-size: 1.03rem; font-weight: 600; color: var(--text-primary);
}
.ma-section-badge {
    font-family: 'Fira Code', monospace; font-size: 0.71rem;
    padding: 0.18rem 0.52rem; border-radius: 999px;
    background: rgba(59, 130, 246, 0.15); border: 1px solid rgba(59, 130, 246, 0.3);
    color: #BFDBFE;
}

.ma-summary-card {
    background: linear-gradient(135deg, rgba(139, 92, 246, 0.22) 0%, rgba(59, 130, 246, 0.18) 55%, rgba(6, 182, 212, 0.14) 100%);
    border: 1px solid rgba(139, 92, 246, 0.45);
    border-left: 4px solid #38BDF8;
    border-radius: 12px; padding: 1rem 1.15rem; margin-bottom: 1rem;
    color: var(--text-primary); font-size: 0.94rem; line-height: 1.62;
}

/* Transcript & Translation Feed */
.ma-transcript-feed { display: flex; flex-direction: column; gap: 0.55rem; }
.ma-utterance {
    background: var(--bg-surface); border: 1px solid rgba(139, 92, 246, 0.18);
    border-left: 3px solid var(--utt-accent, #3B82F6);
    border-radius: 10px; padding: 0.72rem 0.9rem;
    cursor: pointer; transition: border-color 0.18s ease, background-color 0.18s ease;
}
.ma-utterance:hover { border-color: var(--utt-accent, #38BDF8); background: rgba(24, 32, 64, 0.92); }
.ma-utterance-meta {
    display: flex; align-items: center; justify-content: space-between;
    gap: 0.5rem; margin-bottom: 0.35rem;
}
.ma-meta-left { display: inline-flex; align-items: center; gap: 0.45rem; flex-wrap: wrap; }
.ma-speaker {
    display: inline-flex; align-items: center; gap: 0.4rem;
    font-size: 0.76rem; font-weight: 600;
    padding: 0.16rem 0.55rem 0.16rem 0.22rem; border-radius: 999px; border: 1px solid transparent;
}
.ma-avatar {
    display: inline-flex; align-items: center; justify-content: center;
    width: 19px; height: 19px; border-radius: 999px; font-size: 0.65rem; font-weight: 700;
}
.ma-speaker-anon {
    color: var(--text-secondary); background: var(--bg-surface-2);
    border-color: var(--border-subtle); padding-left: 0.55rem;
}
.ma-lang-pill {
    font-family: 'Fira Code', monospace; font-size: 0.66rem; font-weight: 600;
    padding: 0.12rem 0.42rem; border-radius: 6px;
    background: rgba(139, 92, 246, 0.2); border: 1px solid rgba(139, 92, 246, 0.4);
    color: #DDD6FE;
}
.ma-ts { font-family: 'Fira Code', monospace; font-size: 0.72rem; color: var(--text-muted); }
.ma-utterance-body { font-size: 0.92rem; line-height: 1.55; color: var(--text-secondary); }
.ma-tr-box {
    margin-top: 0.45rem; padding: 0.45rem 0.65rem; border-radius: 8px;
    background: rgba(6, 182, 212, 0.10); border: 1px solid rgba(56, 189, 248, 0.26);
    font-size: 0.87rem; line-height: 1.48; color: #E0F2FE;
    display: flex; align-items: baseline; gap: 0.45rem; flex-wrap: wrap;
}
.ma-tr-label {
    font-family: 'Fira Code', monospace; font-size: 0.65rem; font-weight: 600;
    text-transform: uppercase; padding: 0.08rem 0.38rem; border-radius: 5px;
    background: rgba(56, 189, 248, 0.22); color: #7DD3FC;
}
.ma-mark { background: rgba(236, 72, 153, 0.35); color: #F8FAFC; padding: 0.05rem 0.22rem; border-radius: 4px; }

/* Action Cards */
.ma-action-list { display: flex; flex-direction: column; gap: 0.55rem; margin-bottom: 0.9rem; }
.ma-action-card {
    background: var(--bg-surface); border: 1px solid rgba(96, 165, 250, 0.22);
    border-left: 3px solid var(--card-accent, #8B5CF6);
    border-radius: 10px; padding: 0.72rem 0.9rem;
    cursor: pointer; transition: border-color 0.18s ease, background-color 0.18s ease;
}
.ma-action-card:hover { border-color: var(--card-accent, #A78BFA); background: rgba(24, 32, 64, 0.92); }
.ma-action-top { display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap; margin-bottom: 0.35rem; }
.ma-prio-pill {
    font-family: 'Fira Code', monospace; font-size: 0.68rem; font-weight: 600;
    letter-spacing: 0.05em; padding: 0.14rem 0.5rem; border-radius: 999px; border: 1px solid transparent;
}
.ma-owner-chip {
    display: inline-flex; align-items: center; gap: 0.35rem; font-size: 0.76rem; font-weight: 500;
    color: #DBEAFE; background: rgba(59, 130, 246, 0.16); border: 1px solid rgba(59, 130, 246, 0.32);
    padding: 0.12rem 0.5rem 0.12rem 0.2rem; border-radius: 999px;
}
.ma-owner-dot {
    display: inline-flex; align-items: center; justify-content: center;
    width: 18px; height: 18px; border-radius: 999px;
    background: linear-gradient(135deg, #8B5CF6, #3B82F6); color: #F8FAFC; font-size: 0.62rem; font-weight: 700;
}
.ma-action-top .ma-ts { margin-left: auto; }
.ma-action-task { font-size: 0.91rem; line-height: 1.48; color: var(--text-primary); }

/* Fact & Reminder Items */
.ma-list { display: flex; flex-direction: column; gap: 0.48rem; margin-bottom: 0.9rem; }
.ma-list-item {
    background: var(--bg-surface); border: 1px solid var(--border-subtle);
    border-radius: 9px; padding: 0.62rem 0.85rem; font-size: 0.89rem; line-height: 1.48; color: var(--text-secondary);
}
.ma-list-item--fact {
    border-left: 3px solid var(--ai-cyan);
    background: linear-gradient(90deg, rgba(6, 182, 212, 0.10), rgba(17, 22, 43, 0.9));
}
.ma-list-item--reminder {
    border-left: 3px solid var(--ai-pink);
    background: linear-gradient(90deg, rgba(236, 72, 153, 0.11), rgba(17, 22, 43, 0.9));
    color: var(--text-primary);
}

.ma-empty {
    background: var(--bg-surface); border: 1px dashed rgba(139, 92, 246, 0.42);
    border-radius: 10px; padding: 1rem; text-align: left;
}
.ma-empty-title { font-weight: 600; font-size: 0.9rem; color: var(--text-primary); margin-bottom: 0.2rem; }
.ma-empty-sub { font-size: 0.82rem; color: var(--text-muted); }
</style>
"""

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
inject_motion_effects()

db_path = os.getenv("DB_PATH", "storage/data/meetings.db")
demo_path = Path(os.getenv("DEMO_TRANSCRIPT_PATH", "backend/sample_multilingual.txt"))
store = MeetingStore(db_path)
llm_status = LLMClient()
active_model = (
    llm_status.api_model
    if llm_status.provider in ("api", "gemini")
    else (llm_status.ollama_model if llm_status.provider == "ollama" else "deterministic-mock")
)


def _section_header(title: str, badge: str, icon_key: str, fg: str, bg: str, border: str) -> None:
    svg = _SVGS[icon_key]
    st.markdown(
        f'<div class="ma-section-head">'
        f'<span class="ma-section-left">'
        f'<span class="ma-section-icon" style="--icon-fg:{fg};--icon-bg:{bg};--icon-border:{border};">{svg}</span>'
        f'<span class="ma-section-title">{html.escape(title)}</span>'
        f'</span>'
        f'<span class="ma-section-badge">{html.escape(badge)}</span>'
        f'</div>',
        unsafe_allow_html=True,
    )


def _render_auth_gate() -> None:
    _, center, _ = st.columns([1, 2, 1])
    with center:
        render_smooth_loader()
        st.markdown(
            f'<div class="ma-3d-stage">'
            f'<div class="ma-hero-panel ma-3d-intro ma-tilt-card">'
            f'<div style="display:flex;align-items:center;gap:1rem;">'
            f'{orb_3d_html()}'
            f'<div>'
            f'<div class="ma-kicker">{_SVGS["lock"]} Secure Access · scrypt Auth</div>'
            f'<h1 class="ma-title" style="margin-top:0.25rem;">Meeting Analyzer</h1>'
            f'</div>'
            f'</div>'
            f'<div class="ma-hero-sub">'
            f'Parallel multilingual capture, live comprehension translation, and selective AI insights.'
            f'</div>'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        tab_login, tab_signup = st.tabs(["Sign In", "Create Account"])

        with tab_login:
            with st.form("login_form"):
                username = st.text_input("Username", placeholder="e.g. alex")
                password = st.text_input("Password", type="password", placeholder="Enter password")
                submit_login = st.form_submit_button("Sign In", width="stretch", type="primary")
                if submit_login:
                    user = store.authenticate_user(username, password)
                    if user:
                        st.session_state["user"] = user
                        store.set_active_user(user["id"])
                        st.rerun()
                    else:
                        st.error("Invalid username or password.")

        with tab_signup:
            with st.form("signup_form"):
                new_user = st.text_input("Choose Username", placeholder="min 3 characters")
                new_pass = st.text_input("Password", type="password", placeholder="min 6 characters")
                confirm_pass = st.text_input("Confirm Password", type="password")
                submit_signup = st.form_submit_button("Create Account", width="stretch", type="primary")
                if submit_signup:
                    if new_pass != confirm_pass:
                        st.error("Passwords do not match.")
                    else:
                        ok, msg, uid = store.create_user(new_user, new_pass)
                        if ok and uid is not None:
                            st.session_state["user"] = {"id": uid, "username": new_user.strip().lower()}
                            store.set_active_user(uid)
                            st.rerun()
                        else:
                            st.error(msg)


def _render_preferences_screen(user: dict[str, Any]) -> None:
    current = store.get_preferences(user["id"])
    _, center, _ = st.columns([1, 3, 1])
    with center:
        render_smooth_loader()
        st.markdown(
            f'<div class="ma-3d-stage">'
            f'<div class="ma-hero-panel ma-3d-intro ma-tilt-card">'
            f'<div style="display:flex;align-items:center;gap:1rem;">'
            f'{orb_3d_html()}'
            f'<div>'
            f'<div class="ma-kicker">{_SVGS["sliders"]} Retrieval Preferences · {html.escape(user["username"], quote=True)}</div>'
            f'<h2 class="ma-title" style="font-size:1.45rem;margin-top:0.2rem;">Choose What to Retrieve</h2>'
            f'</div>'
            f'</div>'
            f'<div class="ma-hero-sub">'
            f'Only enabled pipeline agents and caption streams will run in the backend loop.'
            f'</div>'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        with st.form("prefs_form"):
            source_keys = list(AUDIO_SOURCE_OPTIONS.keys())
            cur_src = current.get("audio_source", "demo")
            src_idx = source_keys.index(cur_src) if cur_src in source_keys else 0
            audio_source = st.selectbox(
                "Audio / Input Source",
                options=source_keys,
                index=src_idx,
                format_func=lambda k: AUDIO_SOURCE_OPTIONS[k],
            )

            c1, c2 = st.columns(2)
            with c1:
                enable_transcript = st.checkbox(
                    "Live Embedded Transcript (real-time captions)",
                    value=bool(current.get("enable_transcript", True)),
                )
                enable_translation = st.checkbox(
                    "Real-Time Translation / Comprehension Assist",
                    value=bool(current.get("enable_translation", True)),
                )
                cur_lang = current.get("target_language", "English")
                lang_idx = TARGET_LANGUAGES.index(cur_lang) if cur_lang in TARGET_LANGUAGES else 0
                target_language = st.selectbox("Target Comprehension Language", TARGET_LANGUAGES, index=lang_idx)

            with c2:
                enable_summary = st.checkbox(
                    "Rolling Summary",
                    value=bool(current.get("enable_summary", True)),
                )
                enable_facts = st.checkbox(
                    "Main Points / Key Facts",
                    value=bool(current.get("enable_facts", True)),
                )
                enable_actions = st.checkbox(
                    "Action Items",
                    value=bool(current.get("enable_actions", True)),
                )
                enable_reminders = st.checkbox(
                    "Reminders / Deadlines",
                    value=bool(current.get("enable_reminders", True)),
                )

            save_btn = st.form_submit_button("Save Preferences & Open Dashboard", width="stretch", type="primary")
            if save_btn:
                store.save_preferences(
                    user["id"],
                    {
                        "audio_source": audio_source,
                        "enable_transcript": enable_transcript,
                        "enable_translation": enable_translation,
                        "target_language": target_language,
                        "enable_summary": enable_summary,
                        "enable_facts": enable_facts,
                        "enable_actions": enable_actions,
                        "enable_reminders": enable_reminders,
                    },
                )
                st.session_state["editing_prefs"] = False
                st.rerun()


def _render_live_charts(
    transcripts: list[dict[str, Any]],
    actions: list[dict[str, Any]],
    prefs: dict[str, Any],
) -> None:
    show_tr = bool(prefs.get("enable_transcript", True))
    show_ac = bool(prefs.get("enable_actions", True))
    if not show_tr and not show_ac:
        return

    c1, c2 = st.columns(2, gap="medium")
    if show_tr:
        with c1:
            _section_header(
                "Speaker Activity",
                f"{len(transcripts)} turns",
                "chart",
                "#38BDF8",
                "rgba(56, 189, 248, 0.16)",
                "rgba(56, 189, 248, 0.35)",
            )
            if transcripts:
                speakers = Counter(parse_speaker(t["text"])[0] for t in transcripts)
                df_sp = pd.DataFrame([{"Speaker": k, "Turns": v} for k, v in speakers.most_common()])
                chart_height = max(150, len(df_sp) * 32 + 28)
                max_turns = max(int(df_sp["Turns"].max()), 1)
                palette = ["#8B5CF6", "#3B82F6", "#06B6D4", "#EC4899", "#34D399", "#A78BFA", "#38BDF8", "#F472B6"]
                base_sp = alt.Chart(df_sp).encode(
                    x=alt.X(
                        "Turns:Q",
                        title=None,
                        scale=alt.Scale(domain=[0, max_turns + max(1, max_turns * 0.25)]),
                        axis=alt.Axis(tickMinStep=1, labelColor="#94A3B8", gridColor="rgba(139,92,246,0.14)"),
                    ),
                    y=alt.Y(
                        "Speaker:N",
                        sort="-x",
                        title=None,
                        axis=alt.Axis(labelColor="#E2E8F0", labelLimit=220, labelOverlap=False),
                    ),
                    tooltip=["Speaker", "Turns"],
                )
                bars_sp = base_sp.mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6, size=22).encode(
                    color=alt.Color("Speaker:N", legend=None, scale=alt.Scale(range=palette)),
                )
                labels_sp = base_sp.mark_text(
                    align="left", baseline="middle", dx=6, fontSize=12, fontWeight="bold", color="#F8FAFC"
                ).encode(text="Turns:Q")
                chart_sp = (
                    (bars_sp + labels_sp)
                    .properties(height=chart_height, background="transparent")
                    .configure_view(strokeWidth=0)
                )
                st.altair_chart(chart_sp, width="stretch")
            else:
                st.markdown(
                    '<div class="ma-empty"><div class="ma-empty-sub">Speaker distribution renders once captions arrive.</div></div>',
                    unsafe_allow_html=True,
                )

    if show_ac:
        with (c2 if show_tr else c1):
            _section_header(
                "Action Priority Mix",
                f"{len(actions)} tasks",
                "check",
                "#A78BFA",
                "rgba(167, 139, 250, 0.18)",
                "rgba(167, 139, 250, 0.38)",
            )
            if actions:
                counts_p = Counter(normalize_priority(a.get("priority", "Medium")).capitalize() for a in actions)
                df_pr = pd.DataFrame([{"Priority": p, "Count": counts_p.get(p, 0)} for p in ("High", "Medium", "Low")])
                chart_pr = (
                    alt.Chart(df_pr)
                    .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, size=44)
                    .encode(
                        x=alt.X("Priority:N", sort=["High", "Medium", "Low"], title=None, axis=alt.Axis(labelColor="#E2E8F0", labelAngle=0)),
                        y=alt.Y("Count:Q", title=None, axis=alt.Axis(tickMinStep=1, labelColor="#94A3B8", gridColor="rgba(139,92,246,0.14)")),
                        color=alt.Color(
                            "Priority:N",
                            legend=None,
                            scale=alt.Scale(domain=["High", "Medium", "Low"], range=["#F43F5E", "#8B5CF6", "#06B6D4"]),
                        ),
                        tooltip=["Priority", "Count"],
                    )
                    .properties(height=150, background="transparent")
                    .configure_view(strokeWidth=0)
                )
                st.altair_chart(chart_pr, width="stretch")
            else:
                st.markdown(
                    '<div class="ma-empty"><div class="ma-empty-sub">Priority breakdown updates as actions are extracted.</div></div>',
                    unsafe_allow_html=True,
                )


def _render_dashboard(user: dict[str, Any]) -> None:
    prefs = store.get_preferences(user["id"])
    source = str(prefs.get("audio_source", "demo"))
    target_lang = str(prefs.get("target_language", "English"))

    render_smooth_loader()
    st.markdown(
        f'<div class="ma-3d-stage">'
        f'<div class="ma-masthead ma-3d-intro ma-tilt-card">'
        f'<div style="display:flex;align-items:center;gap:1rem;">'
        f'{orb_3d_html()}'
        f'<div class="ma-brand">'
        f'<div class="ma-kicker"><span class="ma-dot"></span> Parallel Multilingual AI Pipeline</div>'
        f'<h1 class="ma-title">Meeting Analyzer</h1>'
        f'</div>'
        f'</div>'
        f'<div class="ma-telemetry">'
        f'<span class="ma-pill">USER <strong>{html.escape(user["username"], quote=True)}</strong></span>'
        f'<span class="ma-pill">SOURCE <strong>{html.escape(source.upper(), quote=True)}</strong></span>'
        f'<span class="ma-pill">TARGET <strong>{html.escape(target_lang, quote=True)}</strong></span>'
        f'<span class="ma-pill">MODEL <strong>{html.escape(active_model, quote=True)}</strong></span>'
        f'<span class="ma-pill">SYNC <strong>2s</strong></span>'
        f'</div>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    if not llm_status.is_configured():
        st.warning(
            f"LLM provider `{llm_status.provider}` is not configured. Transcripts still stream, "
            "or launch with `run_app.ps1 -Mock` for offline mock mode."
        )
    else:
        llm_ok, llm_msg = llm_status.check_connection()
        if not llm_ok:
            st.warning(llm_msg)

    # Persistent filter bar outside the 2-second fragment
    f_col1, f_col2 = st.columns([3, 2], gap="medium")
    with f_col1:
        st.text_input(
            "Search live transcript",
            key="transcript_search",
            placeholder="Filter captions or translations by speaker, language, or keyword...",
            label_visibility="collapsed",
        )
    with f_col2:
        st.segmented_control(
            "Action priority filter",
            options=["All", "High", "Medium", "Low"],
            default="All",
            key="action_priority_filter",
            label_visibility="collapsed",
            width="stretch",
        )

    @st.fragment(run_every=2)
    def live_dashboard() -> None:
        live_prefs = store.get_preferences(user["id"])
        counts = store.get_counts()
        recent_errors = store.get_llm_errors(limit=3)
        if recent_errors:
            err_lines = "\n".join(
                f"- **[{e['timestamp']}] {e['agent']}**: {e['message']}"
                for e in recent_errors
            )
            st.error(f"Recent LLM errors:\n{err_lines}")

        def _val(key: str, pref_key: str) -> str:
            return str(counts[key]) if live_prefs.get(pref_key, True) else "OFF"

        st.markdown(
            f'<div class="ma-kpi-grid">'
            f'<div class="ma-kpi" style="--kpi-grad:linear-gradient(90deg,#3B82F6,#06B6D4);--kpi-bg:rgba(59,130,246,0.11);--kpi-border:rgba(59,130,246,0.34);">'
            f'<div class="ma-kpi-label">Live Captions</div>'
            f'<div class="ma-kpi-val">{_val("transcripts", "enable_transcript")}</div>'
            f'</div>'
            f'<div class="ma-kpi" style="--kpi-grad:linear-gradient(90deg,#06B6D4,#10B981);--kpi-bg:rgba(6,182,212,0.11);--kpi-border:rgba(6,182,212,0.34);">'
            f'<div class="ma-kpi-label">Key Facts</div>'
            f'<div class="ma-kpi-val">{_val("facts", "enable_facts")}</div>'
            f'</div>'
            f'<div class="ma-kpi" style="--kpi-grad:linear-gradient(90deg,#8B5CF6,#3B82F6);--kpi-bg:rgba(139,92,246,0.13);--kpi-border:rgba(139,92,246,0.38);">'
            f'<div class="ma-kpi-label">Action Items</div>'
            f'<div class="ma-kpi-val">{_val("actions", "enable_actions")}</div>'
            f'</div>'
            f'<div class="ma-kpi" style="--kpi-grad:linear-gradient(90deg,#EC4899,#F59E0B);--kpi-bg:rgba(236,72,153,0.11);--kpi-border:rgba(236,72,153,0.34);">'
            f'<div class="ma-kpi-label">Reminders</div>'
            f'<div class="ma-kpi-val">{_val("reminders", "enable_reminders")}</div>'
            f'</div>'
            f'<div class="ma-kpi" style="--kpi-grad:linear-gradient(90deg,#6366F1,#A855F7);--kpi-bg:rgba(99,102,241,0.11);--kpi-border:rgba(99,102,241,0.32);">'
            f'<div class="ma-kpi-label">Queued Inputs</div>'
            f'<div class="ma-kpi-val">{counts["pending"]}</div>'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        all_transcripts = store.get_transcripts(limit=100)
        all_actions = store.get_actions()

        active_query = st.session_state.get("transcript_search", "").strip()
        filtered_transcripts = (
            [
                t
                for t in all_transcripts
                if active_query.lower() in t["text"].lower()
                or active_query.lower() in (t.get("translated_text") or "").lower()
            ]
            if active_query
            else all_transcripts
        )

        active_prio = st.session_state.get("action_priority_filter") or "All"
        filtered_actions = (
            all_actions
            if active_prio == "All"
            else [a for a in all_actions if normalize_priority(a.get("priority", "Medium")) == active_prio.lower()]
        )

        # Primary above-the-fold view: Action Items & Live Transcript immediately visible without scrolling
        col1, col2 = st.columns([6, 6], gap="large")

        with col1:
            if live_prefs.get("enable_transcript", True):
                badge_tr = (
                    f"{len(filtered_transcripts)} / {len(all_transcripts)} shown"
                    if active_query
                    else f"{len(all_transcripts)} segments"
                )
                _section_header("Live Embedded Transcript", badge_tr, "mic", "#38BDF8", "rgba(56,189,248,0.16)", "rgba(56,189,248,0.35)")
                with st.container(height=360, border=False):
                    render_transcript(
                        filtered_transcripts,
                        search_query=active_query,
                        show_translation=bool(live_prefs.get("enable_translation", True)),
                        target_language=str(live_prefs.get("target_language", "English")),
                    )

            if live_prefs.get("enable_facts", True):
                facts = store.get_facts(limit=50)
                _section_header("Main Points & Key Facts", f"{len(facts)} captured", "bolt", "#22D3EE", "rgba(6,182,212,0.16)", "rgba(6,182,212,0.35)")
                if not facts:
                    st.markdown(
                        '<div class="ma-empty"><div class="ma-empty-title">No facts extracted yet</div>'
                        '<div class="ma-empty-sub">Decisions, metrics, and confirmed facts will appear here.</div></div>',
                        unsafe_allow_html=True,
                    )
                else:
                    fact_cards = []
                    for item in facts:
                        raw_fact = str(item["fact"])
                        badge = ""
                        body_text = raw_fact
                        for prefix, color in (("Date:", "#38BDF8"), ("Time:", "#A78BFA"), ("Place:", "#34D399")):
                            if raw_fact.startswith(prefix):
                                badge = f'<span class="ma-lang-pill" style="color:{color};border-color:{color}66;margin-right:0.45rem;">{prefix[:-1].upper()}</span>'
                                body_text = raw_fact[len(prefix):].strip()
                                break
                        fact_cards.append(
                            f'<div class="ma-list-item ma-list-item--fact ma-reveal-card">{badge}{html.escape(body_text, quote=True)}</div>'
                        )
                    st.markdown(f'<div class="ma-list">{"".join(fact_cards)}</div>', unsafe_allow_html=True)

        with col2:
            if live_prefs.get("enable_actions", True):
                badge_ac = f"{len(filtered_actions)} {active_prio.lower()}" if active_prio != "All" else f"{len(all_actions)} open"
                _section_header("Action Items", badge_ac, "check", "#A78BFA", "rgba(139,92,246,0.18)", "rgba(139,92,246,0.38)")
                with st.container(height=360, border=False):
                    render_actions(filtered_actions, priority_filter=active_prio)

            if live_prefs.get("enable_summary", True):
                summary = store.get_latest_summary()
                _section_header("Rolling AI Summary", "auto-updated", "spark", "#C4B5FD", "rgba(139,92,246,0.20)", "rgba(139,92,246,0.40)")
                if summary:
                    st.markdown(f'<div class="ma-summary-card ma-reveal-card">{html.escape(summary)}</div>', unsafe_allow_html=True)
                else:
                    st.markdown(
                        '<div class="ma-empty" style="margin-bottom:1rem;"><div class="ma-empty-title">Waiting for meeting content</div>'
                        '<div class="ma-empty-sub">The rolling executive summary updates after each processed segment.</div></div>',
                        unsafe_allow_html=True,
                    )

            if live_prefs.get("enable_reminders", True):
                reminders = store.get_reminders(limit=50)
                _section_header("Reminders & Deadlines", f"{len(reminders)} flagged", "bell", "#F472B6", "rgba(236,72,153,0.16)", "rgba(236,72,153,0.35)")
                if not reminders:
                    st.markdown(
                        '<div class="ma-empty"><div class="ma-empty-title">No deadlines flagged yet</div>'
                        '<div class="ma-empty-sub">Dates, check-ins, and follow-up windows appear here.</div></div>',
                        unsafe_allow_html=True,
                    )
                else:
                    rem_html = "".join(
                        f'<div class="ma-list-item ma-list-item--reminder ma-reveal-card">{html.escape(str(item["reminder"]))}</div>'
                        for item in reminders
                    )
                    st.markdown(f'<div class="ma-list">{rem_html}</div>', unsafe_allow_html=True)

        _render_live_charts(all_transcripts, all_actions, live_prefs)

    live_dashboard()

    with st.sidebar:
        st.subheader("Session & Preferences")
        p_col1, p_col2 = st.columns(2)
        with p_col1:
            if st.button("Preferences", width="stretch"):
                st.session_state["editing_prefs"] = True
                st.rerun()
        with p_col2:
            if st.button("Sign Out", width="stretch"):
                store.set_active_user(None)
                st.session_state.pop("user", None)
                st.session_state["editing_prefs"] = False
                st.rerun()

        st.divider()
        st.subheader("Live Input Queue")
        with st.form("paste_chunk_form", clear_on_submit=True):
            pasted_text = st.text_area(
                "Paste multilingual line(s)",
                placeholder="[es] Carlos: Revisamos el despliegue mañana a las 10.",
                height=90,
            )
            submitted = st.form_submit_button("Queue for Live Analysis", width="stretch", type="primary")
            if submitted and pasted_text.strip():
                lines = [ln.strip() for ln in pasted_text.splitlines() if ln.strip()]
                for ln in lines:
                    store.enqueue_input(ln)
                st.success(f"Queued {len(lines)} chunk(s).")

        uploaded_file = st.file_uploader(
            "Upload transcript (.txt) or audio (.wav, .mp3)",
            type=["txt", "wav", "mp3"],
        )
        if uploaded_file is not None:
            suffix = Path(uploaded_file.name).suffix.lower()
            if suffix in (".wav", ".mp3"):
                if st.button("Transcribe & Analyze Audio", width="stretch"):
                    upload_dir = Path("storage/data/uploads")
                    upload_dir.mkdir(parents=True, exist_ok=True)
                    safe_name = f"{uuid4().hex[:8]}_{Path(uploaded_file.name).name}"
                    dest = upload_dir / safe_name
                    dest.write_bytes(uploaded_file.getvalue())
                    store.enqueue_input(f"__AUDIO_FILE__:{dest}")
                    st.success(f"Queued {uploaded_file.name} for transcription & analysis.")
            else:
                if st.button("Stream Uploaded Transcript", width="stretch"):
                    content = uploaded_file.getvalue().decode("utf-8", errors="ignore")
                    lines = [ln.strip() for ln in content.splitlines() if ln.strip()]
                    for ln in lines:
                        store.enqueue_input(ln)
                    st.success(f"Queued {len(lines)} line(s).")

        col_a, col_b = st.columns(2)
        with col_a:
            if st.button("Replay Sample", width="stretch"):
                st.session_state["confirm_db_action"] = "replay"
        with col_b:
            if st.button("Reset DB", width="stretch"):
                st.session_state["confirm_db_action"] = "reset"

        pending_confirm = st.session_state.get("confirm_db_action")
        if pending_confirm:
            label_msg = (
                "Clear existing data and replay sample transcript?"
                if pending_confirm == "replay"
                else "Erase all transcripts, facts, actions, reminders, and summaries?"
            )
            st.warning(label_msg)
            c_yes, c_no = st.columns(2)
            with c_yes:
                if st.button("Confirm", key="confirm_db_yes", width="stretch", type="primary"):
                    store.clear_meeting_data(include_pending=True)
                    if pending_confirm == "replay":
                        if demo_path.exists():
                            lines = [ln.strip() for ln in demo_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
                            for ln in lines:
                                store.enqueue_input(ln)
                            st.success(f"Queued {len(lines)} chunks.")
                        else:
                            st.error(f"Missing sample file: {demo_path}")
                    else:
                        st.success("Database cleared.")
                    st.session_state.pop("confirm_db_action", None)
                    st.rerun()
            with c_no:
                if st.button("Cancel", key="confirm_db_no", width="stretch"):
                    st.session_state.pop("confirm_db_action", None)
                    st.rerun()

        if store.get_llm_errors(limit=1):
            if st.button("Clear LLM Errors", width="stretch"):
                store.clear_llm_errors()
                st.success("Cleared LLM error log.")

        st.divider()
        st.subheader("Exports")
        export_dir = Path(os.getenv("EXPORT_DIR", "storage/exports"))
        report_md = store.build_markdown_report(prefs=prefs)

        if st.button("Export Markdown Report", width="stretch"):
            export_dir.mkdir(parents=True, exist_ok=True)
            latest_file = export_dir / "meeting_report.md"
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            archive_file = export_dir / f"meeting_report_{stamp}.md"
            latest_file.write_text(report_md, encoding="utf-8")
            archive_file.write_text(report_md, encoding="utf-8")
            st.success(f"Saved {latest_file} and {archive_file.name}")

        st.download_button(
            "Download Report (.md)",
            data=report_md,
            file_name="meeting_report.md",
            mime="text/markdown",
            width="stretch",
        )

        ics_text, ics_count = store.build_ics_calendar()
        if st.button(f"Export Tasks (.ics) [{ics_count}]", width="stretch"):
            if ics_count == 0:
                st.info("No action items with a due date to export yet.")
            else:
                export_dir.mkdir(parents=True, exist_ok=True)
                ics_file = export_dir / "meeting_tasks.ics"
                ics_file.write_text(ics_text, encoding="utf-8", newline="")
                st.success(f"Exported {ics_count} dated task(s) to {ics_file}")

        st.download_button(
            "Download Calendar (.ics)",
            data=ics_text,
            file_name="meeting_tasks.ics",
            mime="text/calendar",
            disabled=(ics_count == 0),
            width="stretch",
        )


current_user = st.session_state.get("user")
if not current_user:
    _render_auth_gate()
elif st.session_state.get("editing_prefs") or not store.has_saved_preferences(current_user["id"]):
    _render_preferences_screen(current_user)
else:
    _render_dashboard(current_user)
