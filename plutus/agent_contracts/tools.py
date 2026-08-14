"""MCP/API tool contracts. execute_trade is intentionally absent."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

TOOL_NAMES = [
    "investment.search_evidence",
    "investment.get_security",
    "investment.get_thesis",
    "investment.get_thesis_history",
    "investment.explain_position",
    "investment.list_strategy_versions",
    "investment.run_backtest",
    "investment.get_backtest",
    "investment.compare_experiments",
    "investment.get_portfolio",
    "investment.get_risk",
    "investment.propose_trade",
    "investment.get_order_intent",
]

FORBIDDEN_TOOLS = ["investment.execute_trade", "investment.submit_order", "investment.place_order"]


class ToolSpec(BaseModel):
    name: str
    description: str
    write: bool = False
    broker_write: bool = False
    input_schema: dict[str, Any] = Field(default_factory=dict)


def tool_specs() -> list[ToolSpec]:
    return [
        ToolSpec(name=n, description=n.split(".", 1)[1].replace("_", " "))
        for n in TOOL_NAMES
    ]


def assert_no_execute_trade() -> None:
    names = {t.name for t in tool_specs()}
    for forbidden in FORBIDDEN_TOOLS:
        if forbidden in names:
            raise AssertionError(f"forbidden tool registered: {forbidden}")
