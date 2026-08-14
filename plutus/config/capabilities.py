from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from plutus.domain.enums import TradingMode
from plutus.domain.exceptions import LiveTradingDisabled

LIVE_CONFIRMATION = "I_UNDERSTAND_THIS_PLACES_REAL_ORDERS"


class Capabilities(BaseModel):
    model_config = ConfigDict(extra="forbid")

    read_broker: bool = False
    read_market_live: bool = False
    generate_order_intents: bool = True
    simulate_orders: bool = True
    broker_preflight: bool = False
    broker_write: bool = False


class LiveTradingCapability:
    """Separate capability object. Tests must never construct this."""

    def __init__(self, *, confirmation: str, allow_broker_write: bool) -> None:
        if confirmation != LIVE_CONFIRMATION:
            raise LiveTradingDisabled("invalid live-trading confirmation")
        if not allow_broker_write:
            raise LiveTradingDisabled("live capability must explicitly allow broker_write")
        self.allows_broker_write = True


class RuntimeConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", arbitrary_types_allowed=True)

    mode: TradingMode = TradingMode.BACKTEST
    live_trading_enabled: bool = False
    capabilities: Capabilities = Field(default_factory=Capabilities)
    live_capability: LiveTradingCapability | None = None
    database_url: str = "sqlite:///:memory:"
    object_store_root: str = "./data/local/objects"
    sec_user_agent: str = "PlutusPersonalResearch/0.1"

    @model_validator(mode="after")
    def _enforce_live_gates(self) -> RuntimeConfig:
        if self.capabilities.broker_write and self.mode != TradingMode.LIVE:
            raise LiveTradingDisabled("broker_write is only valid in LIVE mode")
        if self.mode == TradingMode.LIVE:
            if not self.live_trading_enabled:
                raise LiveTradingDisabled("LIVE_TRADING_ENABLED is false")
            if self.live_capability is None or not self.live_capability.allows_broker_write:
                raise LiveTradingDisabled("LIVE requires LiveTradingCapability")
            if not self.capabilities.broker_write:
                raise LiveTradingDisabled("LIVE requires capabilities.broker_write")
        return self

    @classmethod
    def testing(cls) -> RuntimeConfig:
        return cls(
            mode=TradingMode.BACKTEST,
            live_trading_enabled=False,
            capabilities=Capabilities(broker_write=False, simulate_orders=True),
        )
