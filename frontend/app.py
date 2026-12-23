"""MeetMind AI — Streamlit UI for Meeting Analyzer."""

from collections import Counter
from datetime import datetime
import html
import json
import os
from pathlib import Path
from typing import Any
from uuid import uuid4
import altair as alt
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from backend.agents.actions import extract_actions
from backend.agents.decisions import extract_decisions
from backend.agents.executor import execute_action_item
from backend.agents.facts import extract_facts
from backend.agents.summary import generate_structured_summary
from backend.agents.transcribe import (
    parse_simulated_chunk,
    transcribe_audio_file,
    translate_segment,
)
from backend.core.llm import LLMClient
from backend.core.store import MeetingStore
from backend.main import _process_segment, _record_error
from frontend.components.action_table import normalize_priority, render_action_card, render_actions
from frontend.components.effects import inject_motion_effects, render_smooth_loader
from frontend.components.transcript_view import parse_speaker, render_transcript

load_dotenv()

st.set_page_config(
    page_title="MeetMind AI — Meeting Intelligence Platform",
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

LANG_SHORT = {
    "EN": "English",
    "HI": "Hindi",
    "ES": "Spanish",
    "FR": "French",
    "DE": "German",
    "JA": "Japanese",
    "TA": "Tamil",
    "ZH": "Mandarin",
}
SHORT_BY_LANG = {v: k for k, v in LANG_SHORT.items()}

AUDIO_SOURCE_OPTIONS = {
    "demo": "Simulated Live Multilingual Demo",
    "loopback": "System Loopback (Zoom / Meet / Teams)",
    "mic": "Microphone Only",
    "both": "Parallel System Loopback + Mic",
}

MEETING_TYPES = [
    "Team Sync",
    "Classroom Lecture",
    "Client Discovery Call",
    "Engineering Architecture Review",
]

_SVGS = {
    "sparkle": (
        '<svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">'
        '<path d="M12 2L14.4 9.6L22 12L14.4 14.4L12 22L9.6 14.4L2 12L9.6 9.6L12 2Z"/></svg>'
    ),
    "amber_spark": (
        '<svg width="24" height="24" viewBox="0 0 24 24" fill="#F59E0B" aria-hidden="true">'
        '<path d="M12 2L14.2 9.8L22 12L14.2 14.2L12 22L9.8 14.2L2 12L9.8 9.8L12 2Z"/></svg>'
    ),
    "upload": (
        '<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="#6D5BD0" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M12 19V5"/><path d="m5 12 7-7 7 7"/></svg>'
    ),
}

inject_motion_effects()

db_path = os.getenv("DB_PATH", "storage/data/meetings.db")
demo_path = Path(os.getenv("DEMO_TRANSCRIPT_PATH", "backend/sample_multilingual.txt"))
store = MeetingStore(db_path)
llm_status = LLMClient()


def _double_bezel_open() -> None:
    st.markdown('<div class="mm-bezel"><div class="mm-card-core">', unsafe_allow_html=True)


def _double_bezel_close() -> None:
    st.markdown("</div></div>", unsafe_allow_html=True)


def _render_auth_gate() -> None:
    _, center, _ = st.columns([1, 2, 1])
    with center:
        render_smooth_loader()
        st.markdown(
            f'<div class="mm-bezel"><div class="mm-card-core">'
            f'<div style="display:flex;align-items:center;gap:0.6rem;color:#6D5BD0;font-weight:700;font-size:0.9rem;">'
            f'{_SVGS["sparkle"]} <span>MeetMind AI</span>'
            f'</div>'
            f'<h1 class="mm-page-h1" style="margin-top:0.35rem;">Meeting Intelligence Platform</h1>'
            f'<p class="mm-page-sub" style="margin-bottom:0;">Sign in or create an account to analyze live or recorded meetings.</p>'
            f'</div></div>',
            unsafe_allow_html=True,
        )

        tab_login, tab_signup = st.tabs(["Sign In", "Create Account"])
        with tab_login:
            with st.form("login_form"):
                username = st.text_input("Username", placeholder="e.g. alex")
                password = st.text_input("Password", type="password", placeholder="Enter password")
                if st.form_submit_button("Sign In", width="stretch", type="primary"):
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
                if st.form_submit_button("Create Account", width="stretch", type="primary"):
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
            f'<div class="mm-bezel"><div class="mm-card-core">'
            f'<div style="color:#6D5BD0;font-weight:700;font-size:0.86rem;">WORKSPACE SETUP · {html.escape(user["username"], quote=True)}</div>'
            f'<h1 class="mm-page-h1" style="font-size:1.65rem;margin-top:0.25rem;">Retrieval Preferences</h1>'
            f'<p class="mm-page-sub" style="margin-bottom:0;">Only enabled pipeline agents and caption streams run in the backend.</p>'
            f'</div></div>',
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
                    "Live Embedded Transcript",
                    value=bool(current.get("enable_transcript", True)),
                )
                enable_translation = st.checkbox(
                    "Real-Time Translation / Comprehension Assist",
                    value=bool(current.get("enable_translation", True)),
                )
                cur_lang = current.get("target_language", "English")
                lang_idx = TARGET_LANGUAGES.index(cur_lang) if cur_lang in TARGET_LANGUAGES else 0
                target_language = st.selectbox("Target Language", TARGET_LANGUAGES, index=lang_idx)

            with c2:
                enable_summary = st.checkbox("Rolling Summary", value=bool(current.get("enable_summary", True)))
                enable_facts = st.checkbox("Main Points / Key Facts", value=bool(current.get("enable_facts", True)))
                enable_decisions = st.checkbox("Decisions", value=bool(current.get("enable_decisions", True)))
                enable_actions = st.checkbox("Action Items", value=bool(current.get("enable_actions", True)))
                enable_reminders = st.checkbox("Reminders / Deadlines", value=bool(current.get("enable_reminders", True)))

            if st.form_submit_button("Save Preferences & Open Dashboard", width="stretch", type="primary"):
                store.save_preferences(
                    user["id"],
                    {
                        "audio_source": audio_source,
                        "enable_transcript": enable_transcript,
                        "enable_translation": enable_translation,
                        "target_language": target_language,
                        "enable_summary": enable_summary,
                        "enable_facts": enable_facts,
                        "enable_decisions": enable_decisions,
                        "enable_actions": enable_actions,
                        "enable_reminders": enable_reminders,
                    },
                )
                st.session_state["editing_prefs"] = False
                st.rerun()


def _render_sidebar(user: dict[str, Any]) -> str:
    nav_items = [
        ("Dashboard", "△  Dashboard"),
        ("New Analysis", "+  New Analysis"),
        ("Action Items", "☑  Action Items"),
    ]
    valid_pages = {k for k, _ in nav_items}
    if st.session_state.get("nav_page") not in valid_pages:
        st.session_state["nav_page"] = "Dashboard"
    active = st.session_state["nav_page"]

    with st.sidebar:
        st.markdown(
            f'<div style="display:flex;align-items:center;gap:0.55rem;padding:0.25rem 0.25rem 1.35rem 0.25rem;'
            f'color:#A5B4FC;font-size:1.35rem;font-weight:800;letter-spacing:-0.02em;">'
            f'{_SVGS["sparkle"]} <span>MeetMind AI</span>'
            f'</div>'
            f'<div style="font-size:0.7rem;letter-spacing:0.1em;color:#64748B;font-weight:700;'
            f'padding:0 0.25rem 0.55rem 0.25rem;">WORKSPACE</div>',
            unsafe_allow_html=True,
        )

        for key, label in nav_items:
            btn_type = "primary" if active == key else "secondary"
            if st.button(label, key=f"nav_{key}", width="stretch", type=btn_type):
                st.session_state["nav_page"] = key
                st.rerun()

        st.markdown("<div style='height:1.8rem;'></div>", unsafe_allow_html=True)
        st.caption(f"Signed in as {user['username']}")
        if st.button("Retrieval Preferences", key="sb_prefs", width="stretch"):
            st.session_state["editing_prefs"] = True
            st.rerun()

    return st.session_state["nav_page"]


def _render_topbar(user: dict[str, Any], prefs: dict[str, Any]) -> None:
    col_title, col_lang, col_logout = st.columns([8, 1.4, 1.1], vertical_alignment="center")
    with col_title:
        st.markdown(
            '<div class="mm-topbar-title">Meeting Intelligence Platform</div>',
            unsafe_allow_html=True,
        )
    with col_lang:
        cur_lang = str(prefs.get("target_language", "English"))
        cur_short = SHORT_BY_LANG.get(cur_lang, "EN")
        short_keys = list(LANG_SHORT.keys())
        sel_short = st.selectbox(
            "Language",
            options=short_keys,
            index=short_keys.index(cur_short) if cur_short in short_keys else 0,
            key="topbar_lang_select",
            label_visibility="collapsed",
        )
        new_lang = LANG_SHORT[sel_short]
        if new_lang != cur_lang:
            updated = dict(prefs)
            updated["target_language"] = new_lang
            store.save_preferences(user["id"], updated)
            st.rerun()
    with col_logout:
        if st.button("Logout", key="topbar_logout", width="stretch"):
            store.set_active_user(None)
            st.session_state.pop("user", None)
            st.session_state["editing_prefs"] = False
            st.rerun()
    st.markdown('<div style="border-bottom:1px solid rgba(30,27,75,0.08);margin:-0.35rem 0 1.25rem 0;"></div>', unsafe_allow_html=True)


@st.cache_data(ttl=15, show_spinner=False)
def _cached_llm_health(provider: str, base_url: str, model: str) -> tuple[bool, str]:
    return LLMClient().check_connection()


def _check_llm_banner() -> None:
    if not llm_status.is_configured():
        st.warning(
            f"LLM provider `{llm_status.provider}` is not configured. Transcripts still stream, "
            "or run with `--mock` for offline mock mode."
        )
        return
    ok, msg = _cached_llm_health(
        llm_status.provider, llm_status.api_base_url, llm_status.api_model
    )
    if not ok:
        st.warning(msg)
    else:
        # Auto-clear stale startup errors once the LLM server is reachable again.
        for err in store.get_llm_errors(limit=5):
            if err["agent"] == "llm-startup":
                store.clear_llm_errors()
                break


def _render_llm_alerts(key_prefix: str = "main") -> None:
    recent_errors = store.get_llm_errors(limit=3)
    if recent_errors:
        err_lines = "\n".join(
            f"- **[{e['timestamp']}] {e['agent']}**: {e['message']}"
            for e in recent_errors
        )
        st.error(f"Recent LLM errors:\n{err_lines}")
        if st.button("Dismiss LLM Errors", key=f"dismiss_errs_{key_prefix}"):
            store.clear_llm_errors()
            st.rerun()


def _render_speaker_and_priority_charts(
    transcripts: list[dict[str, Any]],
    actions: list[dict[str, Any]],
) -> None:
    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.markdown("**Speaker Activity**")
        if transcripts:
            speakers = Counter(parse_speaker(t["text"])[0] for t in transcripts)
            df_sp = pd.DataFrame([{"Speaker": k, "Turns": v} for k, v in speakers.most_common()])
            chart_height = max(150, len(df_sp) * 32 + 28)
            max_turns = max(int(df_sp["Turns"].max()), 1)
            palette = ["#6D5BD0", "#4F7DF3", "#0EA5E9", "#EC4899", "#10B981", "#8B5CF6", "#3B82F6", "#6366F1"]
            base_sp = alt.Chart(df_sp).encode(
                x=alt.X(
                    "Turns:Q",
                    title=None,
                    scale=alt.Scale(domain=[0, max_turns + max(1, max_turns * 0.25)]),
                    axis=alt.Axis(tickMinStep=1, labelColor="#64748B", gridColor="rgba(109,91,208,0.10)"),
                ),
                y=alt.Y(
                    "Speaker:N",
                    sort="-x",
                    title=None,
                    axis=alt.Axis(labelColor="#1E293B", labelLimit=220, labelOverlap=False),
                ),
                tooltip=["Speaker", "Turns"],
            )
            bars_sp = base_sp.mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6, size=22).encode(
                color=alt.Color("Speaker:N", legend=None, scale=alt.Scale(range=palette)),
            )
            labels_sp = base_sp.mark_text(
                align="left", baseline="middle", dx=6, fontSize=12, fontWeight="bold", color="#1E1B4B"
            ).encode(text="Turns:Q")
            chart_sp = (
                (bars_sp + labels_sp)
                .properties(height=chart_height, background="transparent")
                .configure_view(strokeWidth=0)
            )
            st.altair_chart(chart_sp, width="stretch")
        else:
            st.info("Speaker activity appears once captions arrive.")

    with c2:
        st.markdown("**Action Priority Mix**")
        if actions:
            counts_p = Counter(normalize_priority(a.get("priority", "Medium")).capitalize() for a in actions)
            df_pr = pd.DataFrame([{"Priority": p, "Count": counts_p.get(p, 0)} for p in ("High", "Medium", "Low")])
            chart_pr = (
                alt.Chart(df_pr)
                .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, size=44)
                .encode(
                    x=alt.X("Priority:N", sort=["High", "Medium", "Low"], title=None, axis=alt.Axis(labelColor="#1E293B", labelAngle=0)),
                    y=alt.Y("Count:Q", title=None, axis=alt.Axis(tickMinStep=1, labelColor="#64748B", gridColor="rgba(109,91,208,0.10)")),
                    color=alt.Color(
                        "Priority:N",
                        legend=None,
                        scale=alt.Scale(domain=["High", "Medium", "Low"], range=["#E11D48", "#6D5BD0", "#0284C7"]),
                    ),
                    tooltip=["Priority", "Count"],
                )
                .properties(height=160, background="transparent")
                .configure_view(strokeWidth=0)
            )
            st.altair_chart(chart_pr, width="stretch")
        else:
            st.info("Priority breakdown appears once action items are extracted.")


def _transcript_context_text(limit: int = 40) -> str:
    rows = store.get_transcripts(limit=limit)
    return "\n".join(
        (row.get("translated_text") or row.get("text") or "").strip()
        for row in rows
        if (row.get("text") or "").strip()
    )


def _run_agent_on_action(item: dict[str, Any]) -> bool:
    action_id = item.get("id")
    if action_id is None:
        return False
    ctx = _transcript_context_text()
    try:
        result = execute_action_item(item, transcript_context=ctx, llm=llm_status)
        store.save_action_execution(int(action_id), "Completed", json.dumps(result.model_dump()))
        return True
    except Exception as exc:
        _record_error(store, "executor", str(exc))
        st.error(f"AI agent execution failed: {exc}")
        return False


def _run_agents_on_pending(actions_list: list[dict[str, Any]]) -> int:
    completed = 0
    for item in actions_list:
        if str(item.get("agent_status") or "Pending").lower() != "completed":
            if _run_agent_on_action(item):
                completed += 1
    return completed


def _render_structured_summary(struct_sum: dict[str, Any]) -> None:
    overview = str(struct_sum.get("overview", "") or "").strip()
    key_points = [str(x).strip() for x in struct_sum.get("key_points", []) if str(x).strip()]
    topics = [str(x).strip() for x in struct_sum.get("topics", []) if str(x).strip()]
    if not overview:
        st.info("Waiting for meeting content...")
        return
    topics_html = ""
    if topics:
        pills = "".join(
            f'<span class="ma-lang-pill" style="margin-right:0.35rem;">{html.escape(tp, quote=True)}</span>'
            for tp in topics[:8]
        )
        topics_html = f'<div style="margin-top:0.5rem;">{pills}</div>'
    kp_html = ""
    if key_points:
        items = "".join(
            f'<li style="margin:0.2rem 0;">{html.escape(kp, quote=True)}</li>'
            for kp in key_points[:6]
        )
        kp_html = f'<ul style="margin:0.5rem 0 0 1.1rem;padding:0;color:#334155;font-size:0.88rem;">{items}</ul>'
    st.markdown(
        f'<div class="ma-summary-card">{html.escape(overview, quote=True)}{kp_html}{topics_html}</div>',
        unsafe_allow_html=True,
    )


def _render_decisions(decisions: list[dict[str, Any]]) -> None:
    if not decisions:
        st.info("No decisions recorded yet.")
        return
    cards: list[str] = ['<div class="ma-action-list">']
    for item in decisions:
        dec = str(item.get("decision", "") or "").strip()
        owner = str(item.get("owner") or "").strip() or "Unstated"
        rationale = str(item.get("rationale") or "").strip()
        quote = str(item.get("quote") or "").strip()
        raw_ts = str(item.get("timestamp", "")).replace(" UTC", "")
        short_ts = raw_ts.split(" ")[-1] if " " in raw_ts else raw_ts
        initials = "".join(part[0].upper() for part in owner.split()[:2])[:2] or "?"

        rat_html = (
            f'<div style="font-size:0.84rem;color:#475569;margin-top:0.3rem;">'
            f'{html.escape(rationale, quote=True)}</div>'
            if rationale
            else ""
        )
        quote_html = (
            f'<div class="ma-tr-box" style="margin-top:0.4rem;">'
            f'<span class="ma-tr-label">QUOTE</span>'
            f'<span>&ldquo;{html.escape(quote, quote=True)}&rdquo;</span>'
            f'</div>'
            if quote
            else ""
        )
        cards.append(
            f'<div class="ma-action-card" style="--card-accent:#047857;">'
            f'<div class="ma-action-top">'
            f'<span class="ma-prio-pill" style="color:#047857;background:#ECFDF5;border-color:#A7F3D0;">DECISION</span>'
            f'<span class="ma-owner-chip">'
            f'<span class="ma-owner-dot">{html.escape(initials, quote=True)}</span>'
            f'{html.escape(owner, quote=True)}'
            f'</span>'
            f'<span class="ma-ts">{html.escape(short_ts, quote=True)}</span>'
            f'</div>'
            f'<div class="ma-action-task">{html.escape(dec, quote=True)}</div>'
            f'{rat_html}'
            f'{quote_html}'
            f'</div>'
        )
    cards.append("</div>")
    st.markdown("".join(cards), unsafe_allow_html=True)


def _render_dashboard_page(user: dict[str, Any], prefs: dict[str, Any]) -> None:
    render_smooth_loader()
    st.markdown(
        f'<h1 class="mm-page-h1" style="display:flex;align-items:center;gap:0.5rem;">'
        f'<span>Welcome to MeetMind AI</span> {_SVGS["amber_spark"]}'
        f'</h1>'
        f'<p class="mm-page-sub">Your intelligent meeting conversation analyzer.</p>',
        unsafe_allow_html=True,
    )

    _check_llm_banner()

    @st.fragment(run_every=3)
    def live_overview() -> None:
        _render_llm_alerts("dash")
        counts = store.get_counts()
        actions = store.get_actions()
        decisions = store.get_decisions(limit=50)
        reminders = store.get_reminders(limit=100)

        st.markdown(
            f'<div class="mm-stat-grid">'
            f'<div class="mm-stat-bezel"><div class="mm-stat-core"><div class="mm-stat-label">Captions</div><div class="mm-stat-val">{counts["transcripts"]}</div></div></div>'
            f'<div class="mm-stat-bezel"><div class="mm-stat-core"><div class="mm-stat-label">Action Items</div><div class="mm-stat-val">{len(actions)}</div></div></div>'
            f'<div class="mm-stat-bezel"><div class="mm-stat-core"><div class="mm-stat-label">Decisions</div><div class="mm-stat-val">{len(decisions)}</div></div></div>'
            f'<div class="mm-stat-bezel"><div class="mm-stat-core"><div class="mm-stat-label">Reminders</div><div class="mm-stat-val">{len(reminders)}</div></div></div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        st.markdown(
            '<div class="mm-bezel"><div class="mm-card-core">'
            '<div style="font-size:1.12rem;font-weight:800;color:#1E1B4B;">How MeetMind Works</div>'
            '<div class="mm-steps-row">'
            '<span class="mm-step-pill">01. Upload Recording</span>'
            '<span class="mm-step-pill">02. Transcription</span>'
            '<span class="mm-step-pill">03. AI Analysis</span>'
            '<span class="mm-step-pill">04. Extract Actions</span>'
            '<span class="mm-step-pill">05. Generate Report</span>'
            '</div>'
            '</div></div>',
            unsafe_allow_html=True,
        )

        if st.button("Start New Analysis  →", key="dash_start_new", type="primary"):
            st.session_state["nav_page"] = "New Analysis"
            st.rerun()

        # Keep Action Items and Decisions immediately visible on Dashboard without scrolling down
        if actions or decisions:
            st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)
            col_da, col_dd = st.columns(2, gap="large") if (actions and decisions) else (st.container(), None)
            if actions:
                pending_dash = [a for a in actions if str(a.get("agent_status") or "Pending").lower() != "completed"]
                with col_da:
                    _double_bezel_open()
                    st.markdown('<div style="font-size:1.02rem;font-weight:800;color:#1E1B4B;margin-bottom:0.6rem;">Latest Action Items</div>', unsafe_allow_html=True)
                    render_actions(actions[:3])
                    d1, d2 = st.columns(2)
                    with d1:
                        if pending_dash and st.button(f"⚡ Perform Pending ({len(pending_dash)}) with AI", key="dash_exec_all", width="stretch", type="primary"):
                            with st.spinner("AI agent executing pending action(s)..."):
                                done_cnt = _run_agents_on_pending(actions[:3])
                            if done_cnt:
                                st.success(f"AI agent performed {done_cnt} action(s).")
                                st.rerun()
                    with d2:
                        if st.button("Open Action Items  →", key="dash_open_actions", width="stretch"):
                            st.session_state["nav_page"] = "Action Items"
                            st.rerun()
                    _double_bezel_close()
            if decisions:
                target_col = col_dd if col_dd is not None else col_da
                with target_col:
                    _double_bezel_open()
                    st.markdown('<div style="font-size:1.02rem;font-weight:800;color:#1E1B4B;margin-bottom:0.6rem;">Latest Decisions</div>', unsafe_allow_html=True)
                    _render_decisions(decisions[:3])
                    _double_bezel_close()

    live_overview()


def _render_new_analysis_page(user: dict[str, Any], prefs: dict[str, Any]) -> None:
    render_smooth_loader()
    st.markdown(
        '<h1 class="mm-page-h1">Analyze Your Meeting</h1>'
        '<p class="mm-page-sub">Upload audio or an existing transcript, or paste live lines.</p>',
        unsafe_allow_html=True,
    )

    _double_bezel_open()
    st.markdown('<div style="font-size:1.12rem;font-weight:800;color:#1E1B4B;margin-bottom:0.65rem;">Meeting Details</div>', unsafe_allow_html=True)

    title_val = st.text_input(
        "Meeting Title",
        value=st.session_state.get("meeting_title", "Product Team Meeting"),
        placeholder="e.g., Product Team Meeting",
        label_visibility="collapsed",
    )
    type_val = st.selectbox(
        "Meeting Type",
        options=MEETING_TYPES,
        index=MEETING_TYPES.index(st.session_state.get("meeting_type", MEETING_TYPES[0]))
        if st.session_state.get("meeting_type") in MEETING_TYPES
        else 0,
        label_visibility="collapsed",
    )

    st.markdown(
        '<div style="font-size:0.96rem;font-weight:800;color:#1E1B4B;margin:0.85rem 0 0.4rem 0;">Upload Meeting File</div>',
        unsafe_allow_html=True,
    )
    uploaded_file = st.file_uploader(
        "Choose audio (.wav, .mp3) or transcript (.txt)",
        type=["txt", "wav", "mp3"],
        key="new_analysis_uploader",
    )
    pasted_text = st.text_area(
        "Or paste transcript line(s) directly",
        placeholder="Carlos, please fix the Stripe 502 retry backoff by January 8.",
        height=84,
        key="new_analysis_paste",
    )

    if st.button("✦  Analyze Meeting", key="analyze_btn", type="primary"):
        st.session_state["meeting_title"] = title_val.strip() or "Product Team Meeting"
        st.session_state["meeting_type"] = type_val
        segments_to_process: list[dict[str, str]] = []
        want_tr = bool(prefs.get("enable_translation", True))
        tgt_lang = str(prefs.get("target_language", "English"))

        if uploaded_file is None and not pasted_text.strip():
            st.info("Upload a .txt / .wav / .mp3 file or paste lines to analyze.")
        else:
            live_preview_box = st.empty()
            with st.status("Running Whisper transcription & AI analysis...", expanded=True) as status:
                try:
                    if uploaded_file is not None:
                        suffix = Path(uploaded_file.name).suffix.lower()
                        if suffix in (".wav", ".mp3"):
                            status.write(f"Decoding & transcribing `{uploaded_file.name}` with faster-whisper...")
                            upload_dir = Path("storage/data/uploads")
                            upload_dir.mkdir(parents=True, exist_ok=True)
                            safe_name = f"{uuid4().hex[:8]}_{Path(uploaded_file.name).name}"
                            dest = upload_dir / safe_name
                            dest.write_bytes(uploaded_file.getvalue())
                            try:
                                segments_to_process.extend(
                                    transcribe_audio_file(
                                        dest,
                                        translate=want_tr,
                                        target_language=tgt_lang,
                                        llm=llm_status,
                                        on_error=lambda ag, msg: _record_error(store, ag, msg),
                                    )
                                )
                            finally:
                                if dest.exists():
                                    try:
                                        dest.unlink()
                                    except OSError:
                                        pass
                        else:
                            status.write(f"Parsing `{uploaded_file.name}`...")
                            content = uploaded_file.getvalue().decode("utf-8", errors="ignore")
                            for raw_ln in content.splitlines():
                                if raw_ln.strip():
                                    lang, clean_ln = parse_simulated_chunk(raw_ln.strip())
                                    tr_ln = (
                                        translate_segment(clean_ln, lang, tgt_lang, llm_status, on_error=lambda ag, m: _record_error(store, ag, m))
                                        if want_tr
                                        else ""
                                    )
                                    segments_to_process.append({"text": clean_ln, "language": lang, "translated_text": tr_ln})

                    if pasted_text.strip():
                        status.write("Preparing pasted lines...")
                        for raw_ln in pasted_text.splitlines():
                            if raw_ln.strip():
                                lang, clean_ln = parse_simulated_chunk(raw_ln.strip())
                                tr_ln = (
                                    translate_segment(clean_ln, lang, tgt_lang, llm_status, on_error=lambda ag, m: _record_error(store, ag, m))
                                    if want_tr
                                    else ""
                                )
                                segments_to_process.append({"text": clean_ln, "language": lang, "translated_text": tr_ln})

                    if not segments_to_process:
                        status.update(label="No speech or text detected.", state="complete", expanded=False)
                        st.warning("No speech or text was detected in the input.")
                    else:
                        # Persist and display transcribed captions immediately on the website before AI extraction finishes.
                        st.session_state["last_audio_segments"] = [
                            {
                                "timestamp": seg.get("timestamp") or datetime.now().strftime("%H:%M:%S"),
                                "segment_ts": seg.get("timestamp", ""),
                                "speaker": seg.get("speaker", ""),
                                "text": seg["text"],
                                "language": seg.get("language", "unknown"),
                                "translated_text": seg.get("translated_text", ""),
                            }
                            for seg in segments_to_process
                        ]
                        if prefs.get("enable_transcript", True):
                            for seg in segments_to_process:
                                store.add_transcript(
                                    seg["text"],
                                    language=seg.get("language", "unknown"),
                                    translated_text=seg.get("translated_text", ""),
                                    segment_ts=seg.get("timestamp", ""),
                                    speaker=seg.get("speaker") or None,
                                )

                        with live_preview_box.container():
                            st.markdown("**Transcribed Output (Live)**")
                            render_transcript(
                                st.session_state["last_audio_segments"],
                                show_translation=want_tr,
                                target_language=tgt_lang,
                            )

                        status.write(f"Transcribed {len(segments_to_process)} segment(s). Extracting facts, actions, summary & reminders...")
                        combined_text = "\n".join(
                            (seg.get("translated_text") or seg["text"]).strip()
                            for seg in segments_to_process
                            if seg.get("text", "").strip()
                        )
                        if combined_text:
                            _process_segment(
                                combined_text,
                                "multi",
                                "",
                                {**prefs, "enable_transcript": False},
                                store,
                                llm_status,
                            )
                        live_preview_box.empty()
                        status.update(
                            label=f"Analysis complete ({len(segments_to_process)} segment(s) transcribed & analyzed).",
                            state="complete",
                            expanded=False,
                        )
                        st.session_state["last_analysis_done"] = True
                except Exception as exc:
                    _record_error(store, "analyze", str(exc))
                    status.update(label="Analysis finished with errors.", state="error", expanded=True)
                    st.error(f"Analysis failed: {exc}")

    _double_bezel_close()

    # Render live Whisper transcript and extracted insights directly on this page so output shows in the website!
    latest_tr = store.get_transcripts(limit=50) or st.session_state.get("last_audio_segments", [])
    latest_ac = store.get_actions()
    latest_dec = store.get_decisions(limit=30)
    latest_sum = store.get_latest_structured_summary()
    latest_facts = store.get_facts(limit=30)
    latest_rems = store.get_reminders(limit=30)
    if latest_tr or latest_ac or latest_dec or latest_sum.get("overview"):
        st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)
        _render_llm_alerts("new_analysis")

        # On-demand AI Agent controls for the current transcript
        ctx_text = _transcript_context_text(limit=80)
        if ctx_text:
            st.markdown("**Run Individual AI Agents**")
            ag1, ag2, ag3, ag4 = st.columns(4)
            with ag1:
                if st.button("✦ Summary Agent", key="na_run_summary", width="stretch"):
                    try:
                        with st.spinner("Running Summary Agent..."):
                            s_res = generate_structured_summary(store.get_latest_summary(), ctx_text, llm_status)
                            if s_res.overview:
                                store.save_summary(s_res.overview, key_points=s_res.key_points, topics=s_res.topics)
                        st.rerun()
                    except Exception as exc:
                        _record_error(store, "summary", str(exc))
                        st.error(f"Summary agent failed: {exc}")
            with ag2:
                if st.button("✦ Actions Agent", key="na_run_actions", width="stretch"):
                    try:
                        with st.spinner("Running Actions & Deadlines Agent..."):
                            for act in extract_actions(ctx_text, llm_status, meeting_date=os.getenv("MEETING_DATE") or None):
                                store.add_action(act)
                        st.rerun()
                    except Exception as exc:
                        _record_error(store, "actions", str(exc))
                        st.error(f"Actions agent failed: {exc}")
            with ag3:
                if st.button("✦ Decisions Agent", key="na_run_decisions", width="stretch"):
                    try:
                        with st.spinner("Running Decisions Agent..."):
                            for dec in extract_decisions(ctx_text, llm_status, meeting_date=os.getenv("MEETING_DATE") or None):
                                store.add_decision(dec)
                        st.rerun()
                    except Exception as exc:
                        _record_error(store, "decisions", str(exc))
                        st.error(f"Decisions agent failed: {exc}")
            with ag4:
                if st.button("✦ Facts & Dates Agent", key="na_run_facts", width="stretch"):
                    try:
                        with st.spinner("Running Facts Picker..."):
                            for fct in extract_facts(ctx_text, llm_status, meeting_date=os.getenv("MEETING_DATE") or None):
                                store.add_fact(fct)
                        st.rerun()
                    except Exception as exc:
                        _record_error(store, "facts", str(exc))
                        st.error(f"Facts agent failed: {exc}")

        out_l, out_r = st.columns([6, 5], gap="large")
        with out_l:
            st.markdown("**Whisper Transcript Output**")
            na_tr_mode = (
                st.segmented_control(
                    "Transcript view",
                    options=["Original", "Translated", "Both"],
                    default="Both",
                    key="na_transcript_view_mode",
                    label_visibility="collapsed",
                )
                or "Both"
            )
            with st.container(height=300, border=False):
                render_transcript(
                    latest_tr,
                    show_translation=bool(prefs.get("enable_translation", True)),
                    target_language=str(prefs.get("target_language", "English")),
                    view_mode=na_tr_mode,
                )
            if latest_facts:
                st.markdown("**Dates, Times, Places & Facts**")
                fact_cards = []
                for item in latest_facts[:10]:
                    raw_fact = str(item["fact"])
                    badge = ""
                    body_text = raw_fact
                    for prefix, color in (("Date:", "#0369A1"), ("Time:", "#5B4BC4"), ("Place:", "#047857")):
                        if raw_fact.startswith(prefix):
                            badge = f'<span class="ma-lang-pill" style="color:{color};margin-right:0.4rem;">{prefix[:-1].upper()}</span>'
                            body_text = raw_fact[len(prefix):].strip()
                            break
                    fact_cards.append(f'<div class="ma-list-item ma-list-item--fact">{badge}{html.escape(body_text, quote=True)}</div>')
                st.markdown(f'<div class="ma-list">{"".join(fact_cards)}</div>', unsafe_allow_html=True)
        with out_r:
            st.markdown("**Extracted Action Items**")
            render_actions(latest_ac)
            pending_na = [a for a in latest_ac if str(a.get("agent_status") or "Pending").lower() != "completed"]
            if pending_na:
                if st.button(f"⚡ Perform {len(pending_na)} Action(s) with AI Agent", key="na_exec_all", width="stretch", type="primary"):
                    with st.spinner("AI execution agent running on pending actions..."):
                        done_cnt = _run_agents_on_pending(latest_ac)
                    if done_cnt:
                        st.success(f"AI agent completed {done_cnt} action(s).")
                        st.rerun()
            if prefs.get("enable_decisions", True) and latest_dec:
                st.markdown("**Decisions**")
                _render_decisions(latest_dec[:8])
            if latest_sum.get("overview"):
                st.markdown("**Rolling AI Summary**")
                _render_structured_summary(latest_sum)
            if latest_rems:
                st.markdown("**Reminders**")
                rem_html = "".join(
                    f'<div class="ma-list-item ma-list-item--reminder">{html.escape(str(item["reminder"]), quote=True)}</div>'
                    for item in latest_rems[:8]
                )
                st.markdown(f'<div class="ma-list">{rem_html}</div>', unsafe_allow_html=True)

        _render_speaker_and_priority_charts(latest_tr, latest_ac)

        export_dir = Path(os.getenv("EXPORT_DIR", "storage/exports"))
        report_md = store.build_markdown_report(prefs=prefs)
        ics_text, ics_count = store.build_ics_calendar()

        e1, e2, e3, e4 = st.columns(4)
        with e1:
            if st.button("Export Markdown Report", key="na_export_md", width="stretch", type="primary"):
                export_dir.mkdir(parents=True, exist_ok=True)
                latest_file = export_dir / "meeting_report.md"
                stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                archive_file = export_dir / f"meeting_report_{stamp}.md"
                latest_file.write_text(report_md, encoding="utf-8")
                archive_file.write_text(report_md, encoding="utf-8")
                st.success(f"Saved {latest_file}")
        with e2:
            st.download_button(
                "Download Report (.md)",
                data=report_md,
                file_name="meeting_report.md",
                mime="text/markdown",
                key="na_dl_md",
                width="stretch",
            )
        with e3:
            if st.button(f"Export Tasks (.ics) [{ics_count}]", key="na_export_ics", width="stretch"):
                if ics_count == 0:
                    st.info("No action items with a due date yet.")
                else:
                    export_dir.mkdir(parents=True, exist_ok=True)
                    ics_file = export_dir / "meeting_tasks.ics"
                    ics_file.write_text(ics_text, encoding="utf-8", newline="")
                    st.success(f"Exported {ics_count} task(s) to {ics_file}")
        with e4:
            st.download_button(
                "Download Calendar (.ics)",
                data=ics_text,
                file_name="meeting_tasks.ics",
                mime="text/calendar",
                disabled=(ics_count == 0),
                key="na_dl_ics",
                width="stretch",
            )

    with st.expander("Demo Sample & Database Controls"):
        c1, c2 = st.columns(2)
        with c1:
            if st.button("Replay Sample Transcript", key="na_replay", width="stretch"):
                st.session_state["confirm_db_action"] = "replay"
        with c2:
            if st.button("Reset DB", key="na_reset", width="stretch"):
                st.session_state["confirm_db_action"] = "reset"

        pending_confirm = st.session_state.get("confirm_db_action")
        if pending_confirm:
            msg = (
                "Clear existing data and replay sample transcript?"
                if pending_confirm == "replay"
                else "Erase all transcripts, facts, actions, reminders, and summaries?"
            )
            st.warning(msg)
            cy, cn = st.columns(2)
            with cy:
                if st.button("Confirm", key="na_confirm_yes", width="stretch", type="primary"):
                    store.clear_meeting_data(include_pending=True)
                    if pending_confirm == "replay" and demo_path.exists():
                        for ln in demo_path.read_text(encoding="utf-8").splitlines():
                            if ln.strip():
                                store.enqueue_input(ln.strip())
                        st.success("Queued sample meeting transcript.")
                    else:
                        st.success("Database cleared.")
                    st.session_state.pop("confirm_db_action", None)
                    st.rerun()
            with cn:
                if st.button("Cancel", key="na_confirm_no", width="stretch"):
                    st.session_state.pop("confirm_db_action", None)
                    st.rerun()


def _render_actions_page(user: dict[str, Any]) -> None:
    render_smooth_loader()
    st.markdown('<h1 class="mm-page-h1">Action Items</h1>', unsafe_allow_html=True)

    prio_filter = st.segmented_control(
        "Filter by priority",
        options=["All", "High", "Medium", "Low"],
        default="All",
        key="action_priority_filter",
        label_visibility="collapsed",
    )
    active_prio = prio_filter or "All"

    _check_llm_banner()

    @st.fragment(run_every=3)
    def live_actions_card() -> None:
        _render_llm_alerts("actions")
        all_actions = store.get_actions()
        filtered = (
            all_actions
            if active_prio == "All"
            else [a for a in all_actions if normalize_priority(a.get("priority", "Medium")) == active_prio.lower()]
        )
        pending_filtered = [a for a in filtered if str(a.get("agent_status") or "Pending").lower() != "completed"]

        _double_bezel_open()
        head_l, head_r = st.columns([3, 2], vertical_alignment="center")
        with head_l:
            st.markdown(
                f'<div style="font-size:1.08rem;font-weight:800;color:#1E1B4B;">Pending &amp; AI-Executed Tasks '
                f'<span style="font-size:0.84rem;font-weight:600;color:#64748B;">({len(pending_filtered)} pending / {len(filtered)} total)</span></div>',
                unsafe_allow_html=True,
            )
        with head_r:
            if pending_filtered and st.button(
                f"✦ Perform All Pending ({len(pending_filtered)}) with AI",
                key="act_exec_all",
                width="stretch",
                type="primary",
            ):
                with st.spinner("AI agents performing pending actions..."):
                    done_cnt = _run_agents_on_pending(filtered)
                if done_cnt:
                    st.success(f"AI agents performed {done_cnt} action(s).")
                    st.rerun()

        if not filtered:
            render_actions(filtered, priority_filter=active_prio)
        else:
            for idx, item in enumerate(filtered):
                card_col, btn_col = st.columns([5, 1.4], vertical_alignment="top")
                with card_col:
                    render_action_card(item)
                with btn_col:
                    is_done = str(item.get("agent_status") or "Pending").lower() == "completed"
                    btn_label = "↻ Re-run AI Agent" if is_done else "⚡ Perform with AI"
                    btn_type = "secondary" if is_done else "primary"
                    item_key = item.get("id", idx)
                    if st.button(btn_label, key=f"act_exec_{item_key}", width="stretch", type=btn_type):
                        with st.spinner("AI agent executing action..."):
                            ok = _run_agent_on_action(item)
                        if ok:
                            st.rerun()
        _double_bezel_close()

        decisions = store.get_decisions(limit=50)
        if decisions:
            st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)
            _double_bezel_open()
            st.markdown('<div style="font-size:1.08rem;font-weight:800;color:#1E1B4B;margin-bottom:0.7rem;">Decisions Logged</div>', unsafe_allow_html=True)
            _render_decisions(decisions)
            _double_bezel_close()

    live_actions_card()


current_user = st.session_state.get("user")
if not current_user:
    _render_auth_gate()
elif st.session_state.get("editing_prefs") or not store.has_saved_preferences(current_user["id"]):
    _render_preferences_screen(current_user)
else:
    user_prefs = store.get_preferences(current_user["id"])
    active_page = _render_sidebar(current_user)
    _render_topbar(current_user, user_prefs)

    if active_page == "New Analysis":
        _render_new_analysis_page(current_user, user_prefs)
    elif active_page == "Action Items":
        _render_actions_page(current_user)
    else:
        _render_dashboard_page(current_user, user_prefs)
