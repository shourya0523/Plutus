from __future__ import annotations

from datetime import UTC, datetime

from plutus.agent_contracts.server import InvestmentTools
from plutus.agent_contracts.tools import TOOL_NAMES
from plutus.domain.models import Thesis


def test_all_tools_present_except_execute() -> None:
    thesis = Thesis(
        thesis_id="th_1",
        security_id="VRT",
        created_at=datetime.now(UTC),
        knowledge_cutoff=datetime.now(UTC),
        claim="x",
        confidence=0.7,
    )
    tools = InvestmentTools(
        theses=[thesis],
        securities={"VRT": {"security_id": "VRT", "name": "Vertiv"}},
        portfolio={"nav": 1},
        experiments=[{"experiment_id": "exp_1", "sharpe": 0.1}],
        strategy_versions=[{"strategy_id": "dummy", "version": "1"}],
        evidence=[{"claim": "capex", "source_id": "src_10k"}],
        backtests={"exp_1": {"sharpe": 0.1}},
    )
    assert tools.search_evidence("capex")
    assert tools.get_security("VRT")["name"] == "Vertiv"
    assert tools.get_thesis("th_1")["claim"] == "x"
    assert tools.get_thesis_history("VRT")
    assert tools.explain_position("VRT")["theses"]
    assert tools.list_strategy_versions()
    assert tools.get_backtest("exp_1")["sharpe"] == 0.1
    assert tools.compare_experiments(["exp_1"])["experiments"]
    assert tools.get_portfolio()["nav"] == 1
    assert tools.get_risk()["policy_version"]
    proposed = tools.propose_trade("VRT", "BUY", 5000)
    assert proposed["executed"] is False
    assert "investment.execute_trade" not in TOOL_NAMES
    intent_id = proposed["intent"]["intent_id"]
    assert tools.get_order_intent(intent_id)["security_id"] == "VRT"
