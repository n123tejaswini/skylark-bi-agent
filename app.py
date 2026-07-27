"""Streamlit entrypoint for the Skylark Drones BI Agent."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.agent.bi_agent import BIAgent
from src.config import Settings
from src.ui.chat import render_chat
from src.ui.quick_actions import render_quick_actions
from src.ui.sidebar import render_sidebar
from src.ui.theme import inject_css

st.set_page_config(
    page_title="Skylark BI Agent",
    page_icon="🚁",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _settings_cache_key(settings: Settings) -> str:
    """Return a stable hash key for Streamlit cache lookups."""
    return settings.model_dump_json()


@st.cache_resource(
    show_spinner="Loading live data from Monday.com...",
    hash_funcs={Settings: _settings_cache_key},
)
def _get_agent(settings: Settings) -> BIAgent:
    """Cache the BI agent so it is not re-initialized on every rerun."""
    return BIAgent(settings)


inject_css()

st.markdown("# 🚁 Skylark Drones BI Agent")
st.caption("Ask anything about your pipeline, work orders, and operations.")

try:
    settings: Settings | None = render_sidebar()
    if settings is None:
        st.info("👈 Fill in your API keys in the sidebar to get started.")
        st.stop()

    try:
        agent = _get_agent(settings)
    except Exception as exc:
        st.error(f"Failed to initialize the agent: {exc!r}")
        st.stop()

    col_chat, col_stats = st.columns([3, 1])

    with col_stats:
        st.markdown("### 📊 Live Snapshot")
        if agent.has_data():
            open_deals = (
                f"{int(agent.df_deals['is_open'].sum()):,}"
                if "is_open" in agent.df_deals.columns
                else "—"
            )
            st.metric("Active Deals", open_deals)
            weighted_cr = (
                agent.df_deals.get("weighted_value", pd.Series([0])).sum() or 0
            ) / 1e7
            st.metric("Pipeline (₹ Cr)", f"{weighted_cr:.2f}")
            st.metric("Work Orders", f"{len(agent.df_work_orders):,}")
            stuck = agent.df_work_orders.get("is_stuck", pd.Series([False])).sum() or 0
            st.metric("Stuck WOs", f"{int(stuck):,}")
        else:
            st.warning("No data loaded yet.")

    with col_chat:
        render_chat(agent)

    st.markdown("---")
    pending = render_quick_actions()
    if pending:
        st.session_state.pending_prompt = pending
        st.rerun()

    st.markdown(
        "<div style='text-align:center;opacity:0.5;padding:2em;'>"
        "Built for Skylark Drones · v0.1 · Data: live monday.com via GraphQL"
        "</div>",
        unsafe_allow_html=True,
    )
except Exception as exc:
    st.error(f"Unhandled error: {exc!r}")
    st.stop()
