from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from plutus.agent_contracts.tools import TOOL_NAMES, assert_no_execute_trade
from plutus.config.settings import load_settings
from plutus.domain.enums import OrderSide
from plutus.domain.models import OrderIntent, PortfolioSnapshot
from plutus.domain.persistence import (
    DecisionLogRow,
    ExperimentRow,
    OrderIntentRow,
    PortfolioSnapshotRow,
    StrategyRunRow,
    make_session_factory,
)
from plutus.providers.market_data.protocol import StubMarketDataView
from plutus.services.execution.factory import execution_gateway_for
from plutus.services.knowledge.view import InMemoryKnowledgeView
from plutus.services.portfolio.accounting import empty_portfolio
from plutus.services.strategy_runner.runner import StrategyRunner
from plutus.strategies.dummy.strategy import DummyEqualWeightStrategy

assert_no_execute_trade()
settings = load_settings()
runtime = settings.runtime()
SessionLocal, engine = make_session_factory(runtime.database_url)

app = FastAPI(title="Plutus", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory last portfolio for the dummy path when DB is empty.
_LAST_PORTFOLIO: PortfolioSnapshot | None = None


class StrategyRunRequest(BaseModel):
    strategy_id: str = "dummy"
    symbol: str = "TEST"
    cash: float = 100_000.0
    price: float = 100.0


class ProposeIntentRequest(BaseModel):
    security_id: str
    side: OrderSide
    notional: float
    quantity: float = 0.0
    reason: str | None = None


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "trading_mode": runtime.mode.value,
        "live_trading_enabled": False,
        "broker_write": runtime.capabilities.broker_write,
        "tools": TOOL_NAMES,
    }


@app.post("/v1/strategy-runs")
def create_strategy_run(req: StrategyRunRequest) -> dict[str, Any]:
    if req.strategy_id != "dummy":
        # other strategies registered later; still propose-only
        pass
    as_of = datetime.now(UTC)
    prices = {req.symbol: req.price}
    gw = execution_gateway_for(runtime, prices=prices)
    runner = StrategyRunner(
        DummyEqualWeightStrategy(req.symbol),
        gateway=gw,  # type: ignore[arg-type]
        prices=prices,
    )
    portfolio = empty_portfolio(as_of, req.cash)
    run, new_portfolio, logs = runner.run(
        as_of=as_of,
        knowledge=InMemoryKnowledgeView(),
        market=StubMarketDataView(prices, as_of=as_of),
        portfolio=portfolio,
    )
    global _LAST_PORTFOLIO
    _LAST_PORTFOLIO = new_portfolio
    session = SessionLocal()
    try:
        session.add(StrategyRunRow(run_id=run.run_id, strategy_id=run.strategy_id,
                                  strategy_version=run.strategy_version, as_of=as_of.isoformat(),
                                  payload=run.model_dump(mode="json")))
        session.add(PortfolioSnapshotRow(snapshot_id=new_portfolio.snapshot_id,
                                         as_of=as_of.isoformat(), nav=new_portfolio.nav,
                                         payload=new_portfolio.model_dump(mode="json")))
        for log in logs:
            session.add(DecisionLogRow(entry_id=log.entry_id, payload=log.model_dump(mode="json")))
        session.commit()
    finally:
        session.close()
    return {"run": run.model_dump(mode="json"), "portfolio": new_portfolio.model_dump(mode="json")}


@app.get("/v1/strategy-runs/{run_id}")
def get_strategy_run(run_id: str) -> dict[str, Any]:
    session = SessionLocal()
    try:
        row = session.get(StrategyRunRow, run_id)
        if not row:
            raise HTTPException(404, "not found")
        return row.payload
    finally:
        session.close()


@app.get("/v1/portfolio")
def get_portfolio() -> dict[str, Any]:
    if _LAST_PORTFOLIO:
        return _LAST_PORTFOLIO.model_dump(mode="json")
    session = SessionLocal()
    try:
        row = session.query(PortfolioSnapshotRow).order_by(PortfolioSnapshotRow.as_of.desc()).first()
        if not row:
            return empty_portfolio(datetime.now(UTC), 0.0).model_dump(mode="json")
        return row.payload
    finally:
        session.close()


@app.get("/v1/experiments")
def list_experiments() -> dict[str, Any]:
    session = SessionLocal()
    try:
        rows = session.query(ExperimentRow).all()
        return {"experiments": [r.payload for r in rows]}
    finally:
        session.close()


@app.post("/v1/order-intents")
def propose_intent(req: ProposeIntentRequest) -> dict[str, Any]:
    """Propose only — never execute."""
    intent = OrderIntent(
        security_id=req.security_id,
        side=req.side,
        quantity=req.quantity,
        notional=req.notional,
        reason=req.reason,
    )
    session = SessionLocal()
    try:
        session.add(OrderIntentRow(intent_id=intent.intent_id, payload=intent.model_dump(mode="json")))
        session.commit()
    finally:
        session.close()
    return {"intent": intent.model_dump(mode="json"), "status": "proposed", "executed": False}


@app.get("/v1/decision-log")
def decision_log() -> dict[str, Any]:
    session = SessionLocal()
    try:
        rows = session.query(DecisionLogRow).all()
        return {"entries": [r.payload for r in rows]}
    finally:
        session.close()


@app.get("/v1/strategies")
def list_strategies() -> dict[str, Any]:
    return {
        "strategies": [
            {"strategy_id": "dummy", "version": "1", "mandate": "Full allocation to TEST for pipeline checks"},
            {"strategy_id": "congress_purchase_follow", "version": "3", "mandate": "Follow congressional purchases"},
            {"strategy_id": "congress_consensus", "version": "1", "mandate": "Multi-filer purchase consensus"},
            {"strategy_id": "thirteen_f_conviction", "version": "1", "mandate": "13F conviction/change signals"},
            {"strategy_id": "thematic_llm", "version": "1", "mandate": "Theme value-chain theses from frozen research"},
            {
                "strategy_id": "congress_research",
                "version": "1",
                "mandate": "Congressional PIT candidates + LLM thesis/entry/exit/tax overlay",
            },
        ]
    }


@app.get("/v1/theses")
def list_theses() -> dict[str, Any]:
    from plutus.domain.persistence import ThesisRow

    session = SessionLocal()
    try:
        rows = session.query(ThesisRow).all()
        return {"theses": [r.payload for r in rows]}
    finally:
        session.close()


@app.get("/v1/theses/{thesis_id}")
def get_thesis(thesis_id: str) -> dict[str, Any]:
    from plutus.domain.persistence import ThesisRow

    session = SessionLocal()
    try:
        row = session.get(ThesisRow, thesis_id)
        if not row:
            raise HTTPException(404, "not found")
        return row.payload
    finally:
        session.close()


@app.get("/v1/securities/{security_id}")
def get_security(security_id: str) -> dict[str, Any]:
    return {"security_id": security_id, "identifiers": [{"type": "ticker", "value": security_id}]}


@app.get("/v1/risk")
def get_risk() -> dict[str, Any]:
    return {"policy_version": "risk-v1", "max_single_name_weight": 0.10, "broker_write": False}


@app.get("/v1/series/nav")
def nav_series() -> dict[str, Any]:
    session = SessionLocal()
    try:
        rows = session.query(PortfolioSnapshotRow).all()
        points = [{"t": r.as_of, "v": r.nav} for r in rows]
        return {"points": points}
    finally:
        session.close()


@app.post("/v1/tools/{name}")
def dispatch_tool(name: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    from plutus.agent_contracts.server import InvestmentTools

    if not name.startswith("investment."):
        name = f"investment.{name}"
    tools = InvestmentTools(portfolio=(_LAST_PORTFOLIO.model_dump(mode="json") if _LAST_PORTFOLIO else {}))
    try:
        result = tools.dispatch(name, **(payload or {}))
    except KeyError as exc:
        raise HTTPException(404, f"unknown tool {exc}") from exc
    return {"tool": name, "result": result}


def run() -> None:
    import uvicorn

    uvicorn.run("plutus.api.app:app", host="0.0.0.0", port=8000, reload=False)
