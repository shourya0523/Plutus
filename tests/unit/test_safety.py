from __future__ import annotations

import pytest
from plutus.config.capabilities import Capabilities, LiveTradingCapability, RuntimeConfig
from plutus.config.settings import Settings
from plutus.domain.enums import TradingMode
from plutus.domain.exceptions import LiveTradingDisabled
from plutus.providers.brokers.public.gateway import PublicExecutionGateway
from plutus.services.execution.factory import execution_gateway_for
from plutus.services.execution.gateways import ShadowExecutionGateway, SimulatedExecutionGateway


def test_settings_default_not_live() -> None:
    s = Settings(trading_mode=TradingMode.BACKTEST, live_trading_enabled=False)
    rt = s.runtime()
    assert rt.mode == TradingMode.BACKTEST
    assert rt.live_trading_enabled is False
    assert rt.capabilities.broker_write is False


def test_live_trading_enabled_from_settings_refused() -> None:
    s = Settings(trading_mode=TradingMode.BACKTEST, live_trading_enabled=True)
    with pytest.raises(LiveTradingDisabled):
        s.runtime()


def test_cannot_construct_live_runtime() -> None:
    with pytest.raises(LiveTradingDisabled):
        RuntimeConfig(mode=TradingMode.LIVE, live_trading_enabled=False)


def test_cannot_construct_live_without_capability() -> None:
    with pytest.raises(LiveTradingDisabled):
        RuntimeConfig(
            mode=TradingMode.LIVE,
            live_trading_enabled=True,
            capabilities=Capabilities(broker_write=True),
        )


def test_broker_write_outside_live_refused() -> None:
    with pytest.raises(LiveTradingDisabled):
        RuntimeConfig(
            mode=TradingMode.BACKTEST,
            capabilities=Capabilities(broker_write=True),
        )


def test_live_capability_requires_magic_phrase() -> None:
    with pytest.raises(LiveTradingDisabled):
        LiveTradingCapability(confirmation="please", allow_broker_write=True)


def test_factory_backtest_is_simulated() -> None:
    gw = execution_gateway_for(RuntimeConfig.testing(), prices={"TEST": 10})
    assert isinstance(gw, SimulatedExecutionGateway)
    assert not isinstance(gw, PublicExecutionGateway)


def test_factory_shadow_is_shadow() -> None:
    cfg = RuntimeConfig(mode=TradingMode.SHADOW)
    gw = execution_gateway_for(cfg)
    assert isinstance(gw, ShadowExecutionGateway)


def test_factory_paper_is_simulated() -> None:
    cfg = RuntimeConfig(mode=TradingMode.PAPER)
    gw = execution_gateway_for(cfg)
    assert isinstance(gw, SimulatedExecutionGateway)


def test_public_submit_raises() -> None:
    gw = PublicExecutionGateway()
    with pytest.raises(LiveTradingDisabled):
        gw.submit([])


def test_public_cancel_replace_raise() -> None:
    gw = PublicExecutionGateway()
    with pytest.raises(LiveTradingDisabled):
        gw.cancel("x")
    with pytest.raises(LiveTradingDisabled):
        gw.replace("x", None)  # type: ignore[arg-type]
