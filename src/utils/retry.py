"""Retry helpers for HTTP rate-limit handling."""

from __future__ import annotations

import random
from collections.abc import Callable
from typing import Any, TypeVar

import requests
from tenacity import RetryCallState, retry, retry_if_exception, stop_after_attempt

from src.utils.logger import get_logger

F = TypeVar("F", bound=Callable[..., Any])

_LOGGER = get_logger(__name__)


def _is_rate_limit_error(exc: BaseException) -> bool:
    """Return True when *exc* is an HTTP 429 rate-limit error.

    Args:
        exc: The exception raised by the wrapped callable.

    Returns:
        ``True`` only for ``requests.HTTPError`` with status code 429.
    """
    if not isinstance(exc, requests.HTTPError):
        return False
    response = exc.response
    return response is not None and response.status_code == 429


def retry_on_rate_limit(
    max_retries: int = 3,
    base_delay: float = 1.0,
) -> Callable[[F], F]:
    """Build a decorator that retries a callable on HTTP 429 responses.

    Args:
        max_retries: Maximum number of retry attempts after the initial call.
        base_delay: Base delay in seconds for exponential backoff when the
            ``Retry-After`` header is missing or not parseable.

    Returns:
        A decorator that retries only on HTTP 429 errors. Other
        :class:`requests.HTTPError` instances and non-HTTP exceptions are
        re-raised immediately.
    """

    def _wait_seconds(retry_state: RetryCallState) -> float:
        exc = retry_state.outcome.exception() if retry_state.outcome else None
        if isinstance(exc, requests.HTTPError) and exc.response is not None:
            retry_after = exc.response.headers.get("Retry-After")
            if retry_after is not None:
                try:
                    return float(retry_after)
                except (TypeError, ValueError):
                    pass

        attempt = retry_state.attempt_number - 1
        jitter = random.uniform(0, 0.5)
        return base_delay * (2**attempt) + jitter

    def _log_retry(retry_state: RetryCallState) -> None:
        exc = retry_state.outcome.exception() if retry_state.outcome else None
        status_code = None
        if isinstance(exc, requests.HTTPError) and exc.response is not None:
            status_code = exc.response.status_code

        _LOGGER.warning(
            "Retrying after rate limit",
            extra={
                "attempt": retry_state.attempt_number,
                "max_retries": max_retries,
                "status_code": status_code,
                "sleep_seconds": retry_state.next_action.sleep,
            },
        )

    return retry(
        retry=retry_if_exception(_is_rate_limit_error),
        stop=stop_after_attempt(max_retries + 1),
        wait=_wait_seconds,
        before_sleep=_log_retry,
        reraise=True,
    )
