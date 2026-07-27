"""Factory for LangChain chat models backed by Groq or Google Gemini."""

from __future__ import annotations

from typing import Literal

from langchain_core.language_models.chat_models import BaseChatModel

from src.config import Settings

__all__ = ["get_llm", "get_fallback_llm", "supported_models"]

GROQ_TOOL_CALLING_MODELS: frozenset[str] = frozenset(
    {
        "llama-3.3-70b-versatile",
        "llama-3.1-8b-instant",
        "qwen/qwen3-32b",
        "openai/gpt-oss-120b",
        "meta-llama/llama-4-scout-17b-16e-instruct",
    }
)

GEMINI_TOOL_CALLING_MODELS: frozenset[str] = frozenset(
    {
        "gemini-2.5-flash",
        "gemini-2.5-pro",
        "gemini-2.0-flash",
        "gemini-3-flash-preview",
    }
)

_PROVIDER_MODELS: dict[str, frozenset[str]] = {
    "groq": GROQ_TOOL_CALLING_MODELS,
    "gemini": GEMINI_TOOL_CALLING_MODELS,
}

_DEFAULT_MODELS: dict[str, str] = {
    "groq": "llama-3.3-70b-versatile",
    "gemini": "gemini-2.5-flash",
}


def supported_models(provider: Literal["groq", "gemini"]) -> list[str]:
    """Return tool-calling model names for the given provider.

    Args:
        provider: LLM backend identifier.

    Returns:
        Sorted list of supported model names.

    Raises:
        ValueError: If *provider* is not ``groq`` or ``gemini``.
    """
    if provider not in _PROVIDER_MODELS:
        raise ValueError(
            f"Unsupported LLM provider {provider!r}. Expected 'groq' or 'gemini'."
        )
    return sorted(_PROVIDER_MODELS[provider])


def get_llm(settings: Settings) -> BaseChatModel:
    """Return a chat model for the configured provider.

    Args:
        settings: Application settings with provider, model, and API keys.

    Returns:
        A LangChain :class:`BaseChatModel` for the configured provider.

    Raises:
        ValueError: If the provider is unknown, the model is unsupported, or
            the required API key is missing.
    """
    return _build_llm(
        provider=settings.LLM_PROVIDER,
        model=settings.LLM_MODEL,
        settings=settings,
    )


def get_fallback_llm(settings: Settings) -> BaseChatModel:
    """Return a chat model for the alternate provider (failover).

    Args:
        settings: Application settings; primary provider comes from
            ``settings.LLM_PROVIDER``.

    Returns:
        A LangChain :class:`BaseChatModel` for the non-primary provider.

    Raises:
        ValueError: If the fallback API key is missing or the fallback model
            is unsupported.
    """
    if settings.LLM_PROVIDER == "groq":
        fallback_provider: Literal["groq", "gemini"] = "gemini"
        if not settings.GEMINI_API_KEY or not settings.GEMINI_API_KEY.strip():
            raise ValueError(
                "GEMINI_API_KEY is required for Gemini fallback but is missing or empty."
            )
    elif settings.LLM_PROVIDER == "gemini":
        fallback_provider = "groq"
    else:
        raise ValueError(
            f"Unsupported LLM provider {settings.LLM_PROVIDER!r}. "
            "Expected 'groq' or 'gemini'."
        )

    model = settings.LLM_MODEL
    if model not in _PROVIDER_MODELS[fallback_provider]:
        model = _DEFAULT_MODELS[fallback_provider]

    return _build_llm(provider=fallback_provider, model=model, settings=settings)


def _validate_model(model: str, provider: Literal["groq", "gemini"]) -> None:
    """Raise when *model* is not in the provider allowlist."""
    valid = _PROVIDER_MODELS[provider]
    if model not in valid:
        raise ValueError(
            f"Unsupported {provider} model {model!r}. "
            f"Valid models: {', '.join(sorted(valid))}"
        )


def _build_llm(
    *,
    provider: Literal["groq", "gemini"],
    model: str,
    settings: Settings,
) -> BaseChatModel:
    """Instantiate a provider-specific chat model with shared settings."""
    _validate_model(model, provider)
    common_kwargs = {
        "temperature": settings.LLM_TEMPERATURE,
        "max_retries": 2,
        "timeout": 60,
    }

    if provider == "groq":
        if not settings.GROQ_API_KEY.strip():
            raise ValueError(
                "GROQ_API_KEY is required for Groq provider but is missing or empty."
            )
        from langchain_groq import ChatGroq

        return ChatGroq(
            model=model,
            api_key=settings.GROQ_API_KEY,
            max_tokens=settings.LLM_MAX_TOKENS,
            **common_kwargs,
        )

    if provider == "gemini":
        if not settings.GEMINI_API_KEY or not settings.GEMINI_API_KEY.strip():
            raise ValueError(
                "GEMINI_API_KEY is required for Gemini provider but is missing or empty."
            )
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=model,
            google_api_key=settings.GEMINI_API_KEY,
            max_output_tokens=settings.LLM_MAX_TOKENS,
            **common_kwargs,
        )

    raise ValueError(
        f"Unsupported LLM provider {provider!r}. Expected 'groq' or 'gemini'."
    )
