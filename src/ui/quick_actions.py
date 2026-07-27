"""Quick-action preset buttons for common founder questions."""

from __future__ import annotations

import streamlit as st

from src.agent.prompts import QUICK_ACTIONS


def render_quick_actions() -> str | None:
    """Render quick-action buttons in a row.

    Returns:
        The selected query string when a button is clicked, otherwise ``None``.
    """
    cols = st.columns(3)
    for column, label in zip(cols, QUICK_ACTIONS, strict=True):
        if column.button(label, use_container_width=True):
            prompt = QUICK_ACTIONS[label]
            st.session_state.pending_prompt = prompt
            return prompt
    return None
