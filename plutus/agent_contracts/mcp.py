from __future__ import annotations

from plutus.agent_contracts.tools import TOOL_NAMES, assert_no_execute_trade


def mcp_tool_list() -> list[str]:
    """Optional MCP stdio server. Tools go through InvestmentTools, never Public MCP."""
    assert_no_execute_trade()
    return list(TOOL_NAMES)
