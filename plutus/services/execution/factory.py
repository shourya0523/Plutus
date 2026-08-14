from __future__ import annotations

from plutus.config.capabilities import RuntimeConfig
from plutus.domain.enums import TradingMode
from plutus.domain.exceptions import LiveTradingDisabled
from plutus.providers.brokers.public.gateway import PublicExecutionGateway
from plutus.services.execution.gateways import (
    ExecutionGateway,
    ShadowExecutionGateway,
    SimulatedExecutionGateway,
)


def execution_gateway_for(
    config: RuntimeConfig,
    *,
    prices: dict[str, float] | None = None,
) -> ExecutionGateway:
    if config.mode in {TradingMode.BACKTEST, TradingMode.PAPER}:
        return SimulatedExecutionGateway(prices or {})
    if config.mode == TradingMode.SHADOW:
        return ShadowExecutionGateway()
    if config.mode == TradingMode.LIVE:
        raise LiveTradingDisabled("LIVE factory path is disabled in this build")
    raise LiveTradingDisabled(f"unknown mode {config.mode}")


def public_gateway_for_tests() -> PublicExecutionGateway:
    """Always returns a write-disabled Public adapter."""
    return PublicExecutionGateway(client=None)
