"""Pydantic models for Monday.com board metadata and items."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ColumnValue(BaseModel):
    """A single column value on a Monday.com board item."""

    id: str = Field(description='Column id, e.g. "status_1".')
    text: str | None = Field(default=None, description="Human-readable value.")
    value: str | None = Field(
        default=None, description="JSON-encoded raw value from Monday."
    )


class BoardItem(BaseModel):
    """A Monday.com board item with its column values."""

    id: str = Field(description="Monday item id as a string.")
    name: str = Field(description="Item name.")
    column_values: list[ColumnValue] = Field(
        default_factory=list,
        description="Column values attached to the item.",
    )
    created_at: str | None = Field(
        default=None, description="ISO timestamp when the item was created."
    )
    updated_at: str | None = Field(
        default=None, description="ISO timestamp when the item was last updated."
    )


class BoardMeta(BaseModel):
    """Metadata for a Monday.com board."""

    id: int = Field(description="Monday board id.")
    name: str = Field(description="Board display name.")
    columns: list[dict[str, str]] = Field(
        default_factory=list,
        description='Column definitions: {"id", "title", "type"}.',
    )


class MondayAPIError(RuntimeError):
    """Raised when the Monday API returns a non-2xx response or GraphQL errors."""

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        errors: list[dict] | None = None,
    ) -> None:
        """Initialize a Monday API error.

        Args:
            message: Human-readable error description, often including the body.
            status_code: HTTP status code when the failure was transport-level.
            errors: GraphQL ``errors`` array from the response payload.
        """
        super().__init__(message)
        self.status_code = status_code
        self.errors = errors or []
