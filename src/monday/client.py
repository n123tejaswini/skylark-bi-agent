"""Monday.com GraphQL API client for board metadata and item pagination."""

from __future__ import annotations

import json
from typing import Any

import requests

from src.monday.schema import BoardItem, BoardMeta, MondayAPIError
from src.utils.logger import get_logger
from src.utils.retry import retry_on_rate_limit

_LOGGER = get_logger(__name__)

_ITEMS_PAGE_LIMIT = 500

_BOARD_META_QUERY = """
query ($board_ids: [ID!]) {
  boards(ids: $board_ids) {
    id
    name
    columns {
      id
      title
      type
    }
  }
}
"""

_INITIAL_ITEMS_QUERY = """
query ($board_ids: [ID!], $limit: Int!) {
  boards(ids: $board_ids) {
    items_page(limit: $limit) {
      cursor
      items {
        id
        name
        created_at
        updated_at
        column_values {
          id
          text
          value
        }
      }
    }
  }
}
"""

_BOARDS_LIST_QUERY = """
query ($limit: Int!) {
  boards(limit: $limit) {
    id
    name
  }
}
"""

_NEXT_ITEMS_QUERY = """
query ($cursor: String!, $limit: Int!) {
  next_items_page(cursor: $cursor, limit: $limit) {
    cursor
    items {
      id
      name
      created_at
      updated_at
      column_values {
        id
        text
        value
      }
    }
  }
}
"""


class MondayClient:
    """Client for fetching Monday.com board metadata and paginated items."""

    BASE_URL = "https://api.monday.com/v2"

    def __init__(
        self,
        api_key: str,
        *,
        max_items_per_board: int = 2000,
        request_timeout: float = 30.0,
    ) -> None:
        """Initialize a Monday.com API client.

        Args:
            api_key: Monday.com personal API token.
            max_items_per_board: Maximum items to fetch per board before stopping
                pagination.
            request_timeout: HTTP request timeout in seconds.
        """
        self._max_items_per_board = max_items_per_board
        self._request_timeout = request_timeout
        self._session = requests.Session()
        self._session.headers.update(
            {
                "Authorization": api_key,
                "Content-Type": "application/json",
                "API-Version": "2024-01",
            }
        )

    def get_board_meta(self, board_id: int) -> BoardMeta:
        """Fetch board name and column definitions.

        Args:
            board_id: Monday.com board id.

        Returns:
            Parsed :class:`BoardMeta` for the requested board.

        Raises:
            MondayAPIError: On transport failure, non-2xx response, or GraphQL
                errors.
        """
        payload = self._graphql(
            _BOARD_META_QUERY,
            variables={"board_ids": [str(board_id)]},
        )
        boards = payload.get("data", {}).get("boards") or []
        if not boards:
            raise MondayAPIError(
                f"Board {board_id} not found or inaccessible.",
                errors=[{"message": "empty boards response"}],
            )

        board = boards[0]
        columns = [
            {
                "id": column["id"],
                "title": column["title"],
                "type": column["type"],
            }
            for column in board.get("columns") or []
        ]
        return BoardMeta(
            id=int(board["id"]),
            name=board["name"],
            columns=columns,
        )

    def list_boards(self, *, limit: int = 10) -> list[BoardMeta]:
        """List boards visible to the authenticated API token.

        Args:
            limit: Maximum number of boards to return.

        Returns:
            Board metadata for each accessible board.
        """
        payload = self._graphql(
            _BOARDS_LIST_QUERY,
            variables={"limit": limit},
        )
        boards = payload.get("data", {}).get("boards") or []
        return [
            BoardMeta(id=int(board["id"]), name=board["name"], columns=[])
            for board in boards
        ]

    @retry_on_rate_limit(max_retries=3, base_delay=1.5)
    def fetch_board(self, board_id: int) -> list[BoardItem]:
        """Fetch paginated items from a Monday.com board.

        Args:
            board_id: Monday.com board id.

        Returns:
            Parsed board items, capped at ``max_items_per_board``.

        Raises:
            MondayAPIError: On transport failure, non-2xx response, or GraphQL
                errors.
        """
        items: list[BoardItem] = []
        cursor: str | None = None

        initial_payload = self._graphql(
            _INITIAL_ITEMS_QUERY,
            variables={
                "board_ids": [str(board_id)],
                "limit": _ITEMS_PAGE_LIMIT,
            },
        )
        boards = initial_payload.get("data", {}).get("boards") or []
        if not boards:
            return []

        page = boards[0].get("items_page") or {}
        items.extend(self._parse_items(page.get("items") or []))
        cursor = page.get("cursor")
        self._log_fetch_progress(board_id, len(items))

        while cursor and len(items) < self._max_items_per_board:
            next_payload = self._graphql(
                _NEXT_ITEMS_QUERY,
                variables={"cursor": cursor, "limit": _ITEMS_PAGE_LIMIT},
            )
            page = next_payload.get("data", {}).get("next_items_page") or {}
            batch = self._parse_items(page.get("items") or [])
            remaining = self._max_items_per_board - len(items)
            items.extend(batch[:remaining])
            self._log_fetch_progress(board_id, len(items))
            if len(items) >= self._max_items_per_board:
                break
            cursor = page.get("cursor")

        return items[: self._max_items_per_board]

    def fetch_deals(self, board_id: int) -> list[BoardItem]:
        """Fetch deal board items.

        Args:
            board_id: Monday.com deals board id.

        Returns:
            Parsed deal items from the board.
        """
        return self.fetch_board(board_id)

    def fetch_work_orders(self, board_id: int) -> list[BoardItem]:
        """Fetch work-order board items.

        Args:
            board_id: Monday.com work-order board id.

        Returns:
            Parsed work-order items from the board.
        """
        return self.fetch_board(board_id)

    def _graphql(
        self,
        query: str,
        *,
        variables: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Execute a GraphQL request against the Monday.com API.

        Args:
            query: GraphQL query string.
            variables: Optional query variables.

        Returns:
            Parsed JSON response body.

        Raises:
            requests.HTTPError: On HTTP 429 so :func:`retry_on_rate_limit` can
                retry the caller.
            MondayAPIError: On other transport failures, non-2xx responses,
                JSON decode failures, or GraphQL ``errors``.
        """
        body: dict[str, Any] = {"query": query}
        if variables is not None:
            body["variables"] = variables

        _LOGGER.info(
            "Monday API request",
            extra={
                "url": self.BASE_URL,
                "variables": variables or {},
            },
        )

        try:
            response = self._session.post(
                self.BASE_URL,
                json=body,
                timeout=self._request_timeout,
            )
        except requests.RequestException as exc:
            raise MondayAPIError(f"Monday API request failed: {exc}") from exc

        _LOGGER.info(
            "Monday API response",
            extra={
                "status_code": response.status_code,
                "url": self.BASE_URL,
            },
        )

        if response.status_code == 429:
            response.raise_for_status()

        if not response.ok:
            raise MondayAPIError(
                f"Monday API returned HTTP {response.status_code}: {response.text}",
                status_code=response.status_code,
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise MondayAPIError(
                f"Monday API returned invalid JSON: {response.text}"
            ) from exc

        errors = payload.get("errors")
        if errors:
            raise MondayAPIError(
                f"Monday API GraphQL errors: {json.dumps(payload)}",
                status_code=response.status_code,
                errors=errors,
            )

        return payload

    @staticmethod
    def _parse_items(raw_items: list[dict[str, Any]]) -> list[BoardItem]:
        """Convert raw GraphQL item dicts into :class:`BoardItem` models.

        Args:
            raw_items: Item objects from a GraphQL page response.

        Returns:
            Validated board items.
        """
        return [BoardItem.model_validate(item) for item in raw_items]

    @staticmethod
    def _log_fetch_progress(board_id: int, item_count: int) -> None:
        """Log pagination progress every 500 items.

        Args:
            board_id: Board being fetched.
            item_count: Total items fetched so far.
        """
        if item_count > 0 and item_count % _ITEMS_PAGE_LIMIT == 0:
            _LOGGER.info(
                "Monday board fetch progress",
                extra={"board_id": board_id, "item_count": item_count},
            )
