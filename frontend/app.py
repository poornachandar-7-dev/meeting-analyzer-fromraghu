"""Streamlit entry point for Meeting Analyzer."""

import os
from pathlib import Path
import streamlit as st
from dotenv import load_dotenv

from backend.core.store import MeetingStore
from frontend.components.transcript_view import render_transcript
from frontend.components.action_table import render_actions

load_dotenv()

st.set_page_config(page_title="Meeting Analyzer", layout="wide")
st.title("Meeting Analyzer")

db_path = os.getenv("DB_PATH", "storage/data/meetings.db")
store = MeetingStore(db_path)


@st.fragment(run_every=3)
def live_dashboard() -> None:
    col1, col2 = st.columns([3, 2])

    with col1:
        st.subheader("Live Transcript")
        transcripts = store.get_transcripts(limit=100)
        render_transcript(transcripts)

    with col2:
        st.subheader("Action Items")
        actions = store.get_actions()
        render_actions(actions)

        st.subheader("Rolling Summary")
        summary = store.get_latest_summary()
        st.write(summary or "_Waiting for meeting content..._")


live_dashboard()

with st.sidebar:
    st.header("Exports")
    export_dir = Path(os.getenv("EXPORT_DIR", "storage/exports"))
    if st.button("Export Markdown Report"):
        export_dir.mkdir(parents=True, exist_ok=True)
        out_file = export_dir / "meeting_report.md"
        out_file.write_text(store.build_markdown_report(), encoding="utf-8")
        st.success(f"Saved to {out_file}")
