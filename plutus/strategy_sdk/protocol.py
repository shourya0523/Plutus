from __future__ import annotations

from datetime import datetime
from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, Field

from plutus.domain.models import (
    PortfolioSnapshot,
    Signal,
    TargetPortfolio,
)


class StrategyConfig(BaseModel):
    extra: dict[str, Any] = Field(default_factory=dict)


class StrategyContext(BaseModel):
    as_of: datetime
    knowledge: Any
    market: Any
    portfolio: PortfolioSnapshot
    config: dict[str, Any] = Field(default_factory=dict)


class StrategyResult(BaseModel):
    signals: list[Signal] = Field(default_factory=list)
    thesis_refs: list[str] = Field(default_factory=list)
    target_portfolio: TargetPortfolio
    diagnostics: dict[str, Any] = Field(default_factory=dict)


@runtime_checkable
class Strategy(Protocol):
    strategy_id: str
    version: str

    def evaluate(self, ctx: StrategyContext) -> StrategyResult: ...
