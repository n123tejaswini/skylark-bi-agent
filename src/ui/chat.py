"""Streamlit chat interface for the Skylark BI agent."""

from __future__ import annotations

import streamlit as st

from src.agent.bi_agent import BIAgent
from src.utils.logger import get_logger

_LOGGER = get_logger(__name__)


def render_chat(agent: BIAgent) -> None:
    """Render the chat interface and handle user prompts.

    Args:
        agent: Configured :class:`BIAgent` instance for querying data.
    """
    if "messages" not in st.session_state:
        st.session_state.messages = []

    header_col, action_col = st.columns([6, 1])
    with action_col:
        if st.button("🔄 New conversation"):
            st.session_state.messages = []
            st.session_state.pop("pending_prompt", None)
            st.rerun()

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    chat_input = st.chat_input("Ask a business question...")
    prompt = st.session_state.pop("pending_prompt", None) or chat_input

    if not prompt:
        return

    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        try:
            with st.spinner("Analyzing cross-board data..."):
                response = agent.query(
                    prompt,
                    chat_history=st.session_state.messages[:-1],
                )
            st.markdown(response.answer)

            if response.caveats:
                caveat_lines = "\n".join(f"- {item}" for item in response.caveats)
                st.info(f"⚠️ Data quality:\n{caveat_lines}")

            if response.intermediate_steps:
                with st.expander("🧠 Show my reasoning"):
                    for index, step in enumerate(response.intermediate_steps, start=1):
                        st.markdown(f"{index}. {step}")

            if response.error:
                st.warning(response.error)

            assistant_text = response.answer
        except Exception as exc:
            _LOGGER.exception("Chat UI failed during agent query")
            st.error(f"Something went wrong: {exc}")
            assistant_text = (
                "I had trouble analyzing that. Could you rephrase, or try a more "
                "specific question?"
            )

    st.session_state.messages.append(
        {"role": "assistant", "content": assistant_text}
    )
