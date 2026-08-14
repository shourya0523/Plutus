from plutus.agent_contracts.mcp import mcp_tool_list


def test_mcp_lists_platform_tools_only() -> None:
    names = mcp_tool_list()
    assert "investment.propose_trade" in names
    assert "investment.execute_trade" not in names
