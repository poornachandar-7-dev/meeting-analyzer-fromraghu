"""Reusable transcript display component."""

from typing import Any
import streamlit as st


def render_transcript(entries: list[dict[str, Any]]) -> None:
    if not entries:
        st.info("No transcript segments yet. Start the backend live loop.")
        return

    for item in entries:
        st.markdown(f"**[{item['timestamp']}]** {item['text']}")
