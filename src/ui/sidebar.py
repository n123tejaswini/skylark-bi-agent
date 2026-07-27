"""Streamlit sidebar for API configuration and Monday.com connection."""

from __future__ import annotations

from typing import Any, Literal, cast

import streamlit as st

from src.config import Settings
from src.llm_factory import supported_models
from src.monday.client import MondayClient
from src.monday.schema import MondayAPIError
from src.utils.logger import get_logger

_LOGGER = get_logger(__name__)

_PLACEHOLDER_BOARD_IDS = frozenset({1234567890, 1234567891})


def _secrets_defaults() -> dict[str, Any]:
    """Load defaults from Streamlit secrets, then fall back to local ``.env``."""
    settings: Settings | None = None
    try:
        settings = Settings.from_streamlit_secrets(st.secrets)
    except Exception:
        pass
    if settings is None:
        try:
            settings = Settings()
        except Exception:
            return {}

    defaults = settings.model_dump()
    for key in ("MONDAY_DEALS_BOARD_ID", "MONDAY_WO_BOARD_ID"):
        if defaults.get(key) in _PLACEHOLDER_BOARD_IDS:
            defaults.pop(key, None)
    if str(defaults.get("MONDAY_API_KEY", "")).endswith("your-actual-monday-token-here"):
        defaults.pop("MONDAY_API_KEY", None)
    return defaults


def _hosted_settings() -> Settings | None:
    """Return validated settings from Streamlit Cloud secrets when configured."""
    try:
        settings = Settings.from_streamlit_secrets(st.secrets)
    except Exception:
        return None
    if not settings.is_valid:
        return None
    if settings.MONDAY_DEALS_BOARD_ID in _PLACEHOLDER_BOARD_IDS:
        return None
    if settings.MONDAY_WO_BOARD_ID in _PLACEHOLDER_BOARD_IDS:
        return None
    return settings


def _format_connect_error(
    exc: Exception,
    *,
    board_id: int,
    api_key: str,
) -> str:
    """Turn Monday connection failures into actionable sidebar messages."""
    if isinstance(exc, MondayAPIError) and exc.status_code == 401:
        return (
            "Invalid Monday API key (401 Not Authenticated). "
            "Regenerate your token at monday.com → Profile → Developers."
        )

    if "not found" in str(exc).lower() or "inaccessible" in str(exc).lower():
        try:
            boards = MondayClient(api_key=api_key).list_boards(limit=8)
            if boards:
                lines = "\n".join(f"- {board.name} (ID: {board.id})" for board in boards)
                return (
                    f"Board {board_id} was not found or you do not have access.\n\n"
                    f"Boards visible to this token:\n{lines}\n\n"
                    "Copy the numeric ID from your Monday board URL "
                    "(e.g. …/boards/5030220426) into the sidebar."
                )
        except Exception:
            pass
        return (
            f"Board {board_id} was not found or you do not have access. "
            "Open the board in Monday and copy the numeric ID from the URL."
        )

    return f"Could not connect: {exc}"


def render_sidebar() -> Settings | None:
    """Render the config sidebar and return validated settings on connect.

    Returns:
        A :class:`Settings` instance when the user connects successfully,
        otherwise ``None``.
    """
    defaults = _secrets_defaults()

    with st.sidebar:
        st.header("🚁 Configuration")

        st.subheader("🔑 API Keys")
        monday_key = st.text_input(
            "Monday API key",
            value=str(defaults.get("MONDAY_API_KEY", "")),
            type="password",
        )
        groq_key = st.text_input(
            "Groq API key",
            value=str(defaults.get("GROQ_API_KEY", "")),
            type="password",
        )
        gemini_key = st.text_input(
            "Gemini API key",
            value=str(defaults.get("GEMINI_API_KEY") or ""),
            type="password",
            help="Used as fallback",
        )

        st.subheader("📋 Board IDs")
        deals_board_id = st.number_input(
            "Deals board ID",
            min_value=1,
            value=int(defaults.get("MONDAY_DEALS_BOARD_ID", 0) or 0) or 1,
            step=1,
            help="Numeric ID from the Monday board URL (not the placeholder 1234567890).",
        )
        wo_board_id = st.number_input(
            "Work orders board ID",
            min_value=1,
            value=int(defaults.get("MONDAY_WO_BOARD_ID", 0) or 0) or 1,
            step=1,
            help="Numeric ID from the Monday work-orders board URL.",
        )

        st.subheader("🧠 LLM")
        provider_label = st.radio(
            "Provider",
            options=["Groq", "Gemini"],
            index=0 if defaults.get("LLM_PROVIDER", "groq") == "groq" else 1,
            horizontal=True,
        )
        provider = cast(
            Literal["groq", "gemini"],
            "groq" if provider_label == "Groq" else "gemini",
        )
        models = supported_models(provider)
        default_model = str(defaults.get("LLM_MODEL", models[0]))
        model_index = models.index(default_model) if default_model in models else 0
        model = st.selectbox("Model", options=models, index=model_index)

        if st.button("🔌 Connect", use_container_width=True):
            connected = _connect(
                monday_key=monday_key,
                groq_key=groq_key,
                gemini_key=gemini_key,
                deals_board_id=int(deals_board_id),
                wo_board_id=int(wo_board_id),
                provider=provider,
                model=model,
            )
            if connected is not None:
                st.session_state.settings = connected
            return connected

    stored = st.session_state.get("settings")
    if stored is not None:
        return stored

    hosted = _hosted_settings()
    if hosted is not None:
        st.session_state.settings = hosted
        return hosted

    return None


def _connect(
    *,
    monday_key: str,
    groq_key: str,
    gemini_key: str,
    deals_board_id: int,
    wo_board_id: int,
    provider: Literal["groq", "gemini"],
    model: str,
) -> Settings | None:
    """Validate form values and test the Monday.com connection."""
    if not monday_key.strip():
        st.error("Monday API key is required.")
        return None
    if provider == "groq" and not groq_key.strip():
        st.error("Groq API key is required when using the Groq provider.")
        return None
    if provider == "gemini" and not gemini_key.strip():
        st.error("Gemini API key is required when using the Gemini provider.")
        return None
    if deals_board_id <= 0 or wo_board_id <= 0:
        st.error("Board IDs must be positive integers.")
        return None

    if deals_board_id in _PLACEHOLDER_BOARD_IDS:
        st.error(
            "Deals board ID is still the template placeholder (1234567890). "
            "Use a real board ID from your Monday workspace."
        )
        return None
    if wo_board_id in _PLACEHOLDER_BOARD_IDS:
        st.error(
            "Work orders board ID is still the template placeholder (1234567891). "
            "Use a real board ID from your Monday workspace."
        )
        return None

    settings = Settings(
        GROQ_API_KEY=groq_key.strip() or "unused",
        GEMINI_API_KEY=gemini_key.strip() or None,
        MONDAY_API_KEY=monday_key.strip(),
        MONDAY_DEALS_BOARD_ID=deals_board_id,
        MONDAY_WO_BOARD_ID=wo_board_id,
        LLM_PROVIDER=provider,
        LLM_MODEL=model,
    )

    try:
        client = MondayClient(api_key=settings.MONDAY_API_KEY)
        board_meta = client.get_board_meta(settings.MONDAY_DEALS_BOARD_ID)
        _LOGGER.info(
            "Monday connection verified",
            extra={"board_id": board_meta.id, "board_name": board_meta.name},
        )
        st.success(f"Connected to '{board_meta.name}'")
        return settings
    except Exception as exc:
        st.error(_format_connect_error(exc, board_id=deals_board_id, api_key=monday_key.strip()))
        return None
