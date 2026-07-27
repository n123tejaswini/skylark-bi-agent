"""In-memory tracker for data-quality caveats surfaced to the BI agent."""

from __future__ import annotations


class CaveatTracker:
    """Accumulates data-quality warnings from normalization and runtime.

    Caveats are stored in insertion order and surfaced to the agent prompt
    and Streamlit UI. A module-level singleton (:data:`global_caveats`) is
    exported for convenience so callers do not need explicit dependency
    injection.

    Trade-off: the singleton is mildly anti-pattern (hidden mutable global
    state), but acceptable here because Streamlit reruns share one process
    and the agent layer needs a single accumulation point between fetch,
    normalize, and answer. Call :meth:`clear` at the start of each new
    conversation to avoid stale warnings.
    """

    def __init__(self) -> None:
        """Initialize an empty caveat tracker."""
        self._items: list[tuple[str, str]] = []

    def add(self, message: str, source: str = "normalization") -> None:
        """Add a single caveat message.

        Args:
            message: Human-readable warning text.
            source: Short tag such as ``deals``, ``work_orders``, or
                ``runtime``.
        """
        self._items.append((source, message))

    def add_runtime(self, message: str) -> None:
        """Add a caveat tagged with source ``runtime``.

        Args:
            message: Human-readable warning text.
        """
        self.add(message, source="runtime")

    def extend(self, messages: list[str], source: str = "normalization") -> None:
        """Add multiple caveat messages at once.

        Args:
            messages: Warning strings to append.
            source: Short tag applied to every message.
        """
        for message in messages:
            self.add(message, source=source)

    @property
    def is_empty(self) -> bool:
        """Return whether any caveats have been recorded."""
        return not self._items

    def as_list(self) -> list[str]:
        """Return all caveat messages as a flat list (most-recent last)."""
        return [message for _, message in self._items]

    def render(self) -> str:
        """Return a markdown bullet list, or empty string if no caveats."""
        if self.is_empty:
            return ""
        return "\n".join(f"- {message}" for _, message in self._items)

    def clear(self) -> None:
        """Remove all recorded caveats (call between conversations)."""
        self._items.clear()


global_caveats = CaveatTracker()
