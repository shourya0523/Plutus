from __future__ import annotations

from uuid import uuid4

PREFIXES = {
    "thesis": "th",
    "signal": "sig",
    "strategy": "str",
    "strategy_version": "sv",
    "strategy_run": "sr",
    "target_portfolio": "tp",
    "portfolio_snapshot": "ps",
    "position": "pos",
    "order_intent": "oi",
    "risk_decision": "rd",
    "approved_order": "ao",
    "broker_order": "bo",
    "fill": "fill",
    "experiment": "exp",
    "decision_log": "dl",
    "source": "src",
    "raw_document": "raw",
    "observation": "obs",
    "security": "sec",
    "person": "per",
    "organization": "org",
    "fact": "fact",
    "job": "job",
    "evaluation": "ev",
    "client_order": "cid",
}


def new_id(kind: str) -> str:
    prefix = PREFIXES[kind]
    return f"{prefix}_{uuid4().hex[:16]}"
