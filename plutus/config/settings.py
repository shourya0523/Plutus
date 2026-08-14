from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict

from plutus.config.capabilities import Capabilities, RuntimeConfig
from plutus.domain.enums import TradingMode
from plutus.domain.exceptions import LiveTradingDisabled


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    trading_mode: TradingMode = TradingMode.BACKTEST
    live_trading_enabled: bool = False
    database_url: str = "sqlite:///:memory:"
    object_store_root: str = "./data/local/objects"
    sec_user_agent: str = "PlutusPersonalResearch/0.1 (contact: owner@example.com)"

    def runtime(self) -> RuntimeConfig:
        if self.live_trading_enabled:
            raise LiveTradingDisabled("refusing to load LIVE_TRADING_ENABLED from settings in this build")
        caps = Capabilities()
        if self.trading_mode == TradingMode.LIVE:
            raise LiveTradingDisabled("settings cannot construct LIVE mode")
        if self.trading_mode == TradingMode.SHADOW:
            caps = Capabilities(
                generate_order_intents=True,
                simulate_orders=False,
                broker_write=False,
            )
        return RuntimeConfig(
            mode=self.trading_mode,
            live_trading_enabled=False,
            capabilities=caps,
            database_url=self.database_url,
            object_store_root=self.object_store_root,
            sec_user_agent=self.sec_user_agent,
        )


def load_settings() -> Settings:
    return Settings()
