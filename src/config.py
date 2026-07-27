"""Application configuration loaded from environment variables or secrets."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal, Mapping

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_SETTINGS_FIELD_NAMES = frozenset(
    {
        "GROQ_API_KEY",
        "GEMINI_API_KEY",
        "MONDAY_API_KEY",
        "MONDAY_DEALS_BOARD_ID",
        "MONDAY_WO_BOARD_ID",
        "LLM_PROVIDER",
        "LLM_MODEL",
        "LLM_TEMPERATURE",
        "LLM_MAX_TOKENS",
    }
)

_PROJECT_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    """Runtime configuration for API keys, Monday.com boards, and LLM defaults."""

    model_config = SettingsConfigDict(
        env_file=str(_PROJECT_ENV_FILE),
        env_file_encoding="utf-8-sig",
        case_sensitive=True,
        extra="ignore",
    )

    GROQ_API_KEY: str
    GEMINI_API_KEY: str | None = None
    MONDAY_API_KEY: str
    MONDAY_DEALS_BOARD_ID: int
    MONDAY_WO_BOARD_ID: int
    LLM_PROVIDER: Literal["groq", "gemini"] = "groq"
    LLM_MODEL: str = "llama-3.3-70b-versatile"
    LLM_TEMPERATURE: float = 0.0
    LLM_MAX_TOKENS: int = Field(default=4096)

    @classmethod
    def from_streamlit_secrets(cls, st_secrets: Mapping[str, Any]) -> Settings:
        """Build settings from a Streamlit ``st.secrets`` mapping.

        Supports both flat keys and values nested under an ``api`` section.

        Args:
            st_secrets: Mapping returned by ``st.secrets``.

        Returns:
            A validated :class:`Settings` instance.
        """
        values: dict[str, Any] = dict(st_secrets)
        api_section = values.pop("api", None)
        if isinstance(api_section, Mapping):
            for key, value in api_section.items():
                values.setdefault(key, value)

        filtered = {
            key: value for key, value in values.items() if key in _SETTINGS_FIELD_NAMES
        }
        return cls(**filtered)

    @classmethod
    def from_env_file(cls, env_path: Path | None = None) -> Settings:
        """Load settings from a dotenv file, then validate against the environment.

        Args:
            env_path: Path to the env file. Defaults to ``.env`` in the current
                working directory.

        Returns:
            A validated :class:`Settings` instance.
        """
        path = env_path or Path(".env")
        load_dotenv(path, encoding="utf-8-sig")
        return cls()
    @property
    def is_valid(self) -> bool:
        """Return whether all required settings are present and non-empty.

        Returns:
            ``True`` when required API keys and board IDs are populated.
        """
        if not self.MONDAY_API_KEY.strip():
            return False
        if self.MONDAY_DEALS_BOARD_ID <= 0 or self.MONDAY_WO_BOARD_ID <= 0:
            return False

        if self.LLM_PROVIDER == "groq":
            return bool(self.GROQ_API_KEY.strip())

        if self.LLM_PROVIDER == "gemini":
            return bool(self.GEMINI_API_KEY and self.GEMINI_API_KEY.strip())

        return False

    @property
    def summary(self) -> dict[str, bool]:
        """Return a redacted presence map suitable for structured logging.

        Returns:
            Mapping of setting names to booleans indicating whether each value
            is present. Secret values are never included.
        """
        return {
            "GROQ_API_KEY": bool(self.GROQ_API_KEY),
            "GEMINI_API_KEY": bool(self.GEMINI_API_KEY),
            "MONDAY_API_KEY": bool(self.MONDAY_API_KEY),
            "MONDAY_DEALS_BOARD_ID": self.MONDAY_DEALS_BOARD_ID > 0,
            "MONDAY_WO_BOARD_ID": self.MONDAY_WO_BOARD_ID > 0,
            "LLM_PROVIDER": bool(self.LLM_PROVIDER),
            "LLM_MODEL": bool(self.LLM_MODEL),
            "LLM_TEMPERATURE": self.LLM_TEMPERATURE is not None,
            "LLM_MAX_TOKENS": self.LLM_MAX_TOKENS > 0,
        }
