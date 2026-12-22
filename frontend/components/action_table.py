"""Reusable action-items table component."""

from typing import Any
import streamlit as st


def render_actions(actions: list[dict[str, Any]]) -> None:
    if not actions:
        st.info("No action items extracted yet.")
        return

    st.dataframe(actions, use_container_width=True, hide_index=True)
