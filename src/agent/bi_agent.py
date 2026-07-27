"""Orchestrates Monday.com data loading and the LangChain pandas BI agent."""

from __future__ import annotations

from typing import Any

import pandas as pd
from langchain_core.agents import AgentAction
from langchain_experimental.agents.agent_toolkits import create_pandas_dataframe_agent
from langchain_experimental.tools.python.tool import PythonAstREPLTool
from pydantic import BaseModel, Field

from src.agent.caveats import CaveatTracker
from src.agent.prompts import QUICK_ACTIONS, SYSTEM_PROMPT
from src.config import Settings
from src.llm_factory import get_llm
from src.monday.client import MondayClient
from src.monday.normalizer import deals_to_df, work_orders_to_df
from src.utils.logger import get_logger

_LOGGER = get_logger(__name__)

_FRIENDLY_ERROR = (
    "I had trouble analyzing that. Could you rephrase, or try a more "
    "specific question?"
)


class AgentResponse(BaseModel):
    """Structured response from a single BI agent query."""

    answer: str
    intermediate_steps: list[str] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)
    error: str | None = None
    provider_used: str = ""


def _format_chat_history(
    messages: list[dict[str, str]] | None,
    *,
    max_turns: int = 6,
) -> str:
    """Format chat messages as User/Assistant pairs for the agent prompt."""
    if not messages:
        return ""
    recent = messages[-max_turns:]
    lines: list[str] = []
    for message in recent:
        role = message.get("role", "user").lower()
        content = message.get("content", "").strip()
        if not content:
            continue
        label = "Assistant" if role == "assistant" else "User"
        lines.append(f"{label}: {content}")
    return "\n".join(lines)


def _format_caveats_str(tracker: CaveatTracker) -> str:
    """Return caveats text for injection into the agent input."""
    return tracker.render() if not tracker.is_empty else (
        "No major data quality issues detected."
    )


def _build_query_input(question: str, history_str: str, caveats_str: str) -> str:
    """Build the full agent input with caveats and conversation context."""
    parts = [
        f"Data quality caveats: {caveats_str}",
        f"Conversation history:\n{history_str or '(none)'}",
        f"Question: {question}",
    ]
    return "\n\n".join(parts)


def _format_intermediate_steps(steps: list[Any]) -> list[str]:
    """Format LangChain intermediate steps for display."""
    formatted: list[str] = []
    for step in steps:
        if not isinstance(step, tuple) or len(step) != 2:
            continue
        action, observation = step
        if not isinstance(action, AgentAction):
            continue
        obs_text = str(observation)
        if len(obs_text) > 200:
            obs_text = obs_text[:200] + "..."
        formatted.append(f"- Called {action.tool}({action.tool_input}) → {obs_text}")
    return formatted


def _patch_dataframe_locals(
    executor: Any,
    df_deals: pd.DataFrame,
    df_work_orders: pd.DataFrame,
) -> None:
    """Rename REPL locals from df1/df2 to df_deals/df_work_orders."""
    for tool in executor.tools:
        if isinstance(tool, PythonAstREPLTool):
            tool.locals = {
                "df_deals": df_deals,
                "df_work_orders": df_work_orders,
            }


class BIAgent:
    """Orchestrates Monday data loading + LLM agent for BI queries."""

    def __init__(self, settings: Settings) -> None:
        """Initialize LLM, fetch both boards, normalize, and build LangChain agent.

        Args:
            settings: Application configuration with API keys and board ids.

        Raises:
            ValueError: If LLM configuration or API keys are invalid.
        """
        self._settings = settings
        self._provider_used = settings.LLM_PROVIDER
        self.llm = get_llm(settings)
        self.monday = MondayClient(api_key=settings.MONDAY_API_KEY)
        self.caveats = CaveatTracker()
        self.df_deals = pd.DataFrame()
        self.df_work_orders = pd.DataFrame()
        self._load_data(settings)
        self._build_agent()

    def _load_data(self, settings: Settings) -> None:
        """Fetch and normalize both boards; surface failures as runtime caveats."""
        try:
            deals_meta = self.monday.get_board_meta(settings.MONDAY_DEALS_BOARD_ID)
            raw_deals = self.monday.fetch_deals(settings.MONDAY_DEALS_BOARD_ID)
            self.df_deals, deal_caveats = deals_to_df(raw_deals, deals_meta)
            self.caveats.extend(deal_caveats, source="deals")
        except Exception as exc:
            self.caveats.add_runtime(f"Failed to load deals board: {exc!r}")
            self.df_deals = pd.DataFrame()

        try:
            wo_meta = self.monday.get_board_meta(settings.MONDAY_WO_BOARD_ID)
            raw_wo = self.monday.fetch_work_orders(settings.MONDAY_WO_BOARD_ID)
            self.df_work_orders, wo_caveats = work_orders_to_df(raw_wo, wo_meta)
            self.caveats.extend(wo_caveats, source="work_orders")
        except Exception as exc:
            self.caveats.add_runtime(f"Failed to load work orders board: {exc!r}")
            self.df_work_orders = pd.DataFrame()

    def _build_agent(self) -> None:
        """Build the LangChain pandas agent with the system prompt.

        Uses ``allow_dangerous_code=True`` so the agent can execute pandas
        code in a REPL. This is acceptable for a trusted founder-only
        Streamlit deployment with live Monday.com data.
        """
        include_df = not (self.df_deals.empty and self.df_work_orders.empty)
        # SYSTEM_PROMPT mentions {caveats} for the LLM; escape so LangChain's
        # prefix .format(num_dfs=...) does not treat it as a template variable.
        prefix = SYSTEM_PROMPT.replace("{caveats}", "{{caveats}}")
        self.agent_executor = create_pandas_dataframe_agent(
            llm=self.llm,
            df=[self.df_deals, self.df_work_orders],
            agent_type="tool-calling",
            allow_dangerous_code=True,
            verbose=False,
            prefix=prefix,
            suffix=None if include_df else "",
            include_df_in_prompt=include_df,
            return_intermediate_steps=True,
            max_iterations=8,
            max_execution_time=45,
            agent_executor_kwargs={"handle_parsing_errors": True},
        )
        _patch_dataframe_locals(
            self.agent_executor, self.df_deals, self.df_work_orders
        )

    def query(
        self,
        question: str,
        chat_history: list[dict[str, str]] | None = None,
    ) -> AgentResponse:
        """Run a single user question through the agent.

        Args:
            question: The user's natural-language question.
            chat_history: Optional list of ``{"role": ..., "content": ...}`` dicts.

        Returns:
            :class:`AgentResponse` with answer, steps, caveats, and provider used.
            Never raises; failures return a friendly message with ``error`` set.
        """
        history_str = _format_chat_history(chat_history)
        caveats_str = _format_caveats_str(self.caveats)
        input_text = _build_query_input(question, history_str, caveats_str)

        _LOGGER.info(
            "BI agent query",
            extra={
                "provider": self._provider_used,
                "question_length": len(question),
                "deals_rows": len(self.df_deals),
                "work_order_rows": len(self.df_work_orders),
            },
        )

        try:
            result = self.agent_executor.invoke({"input": input_text})
            answer = str(result.get("output", ""))
            steps = _format_intermediate_steps(result.get("intermediate_steps", []))
            return AgentResponse(
                answer=answer,
                intermediate_steps=steps,
                caveats=self.caveats.as_list(),
                provider_used=self._provider_used,
            )
        except Exception as exc:
            _LOGGER.exception("BI agent query failed")
            return AgentResponse(
                answer=_FRIENDLY_ERROR,
                intermediate_steps=[],
                caveats=self.caveats.as_list(),
                error=str(exc),
                provider_used=self._provider_used,
            )

    def refresh_data(self) -> None:
        """Re-fetch and re-normalize both boards after a manual refresh."""
        self.caveats.clear()
        self._load_data(self._settings)
        self._build_agent()

    @property
    def quick_actions(self) -> dict[str, str]:
        """Return preset quick-action prompts for the Streamlit UI."""
        return QUICK_ACTIONS

    def has_data(self) -> bool:
        """Return whether both normalized DataFrames contain rows."""
        return not self.df_deals.empty and not self.df_work_orders.empty
