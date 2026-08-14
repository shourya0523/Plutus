from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from plutus.domain.exceptions import LiveTradingDisabled
from plutus.domain.models import ApprovedOrder, BrokerOrder, OrderIntent
from plutus.services.execution.gateways import PreflightResult, ReplaceRequest


@runtime_checkable
class BrokerGateway(Protocol):
    def get_account(self) -> dict[str, Any]: ...

    def get_positions(self) -> list[dict[str, Any]]: ...


class FakePublicClient:
    """Test double. Never places orders."""

    def __init__(self) -> None:
        self.submit_calls = 0

    def place_order(self, *_args: Any, **_kwargs: Any) -> dict[str, Any]:
        self.submit_calls += 1
        raise LiveTradingDisabled("fake public client refuses writes")


class PublicBrokerGateway:
    def __init__(self, client: Any | None = None) -> None:
        self.client = client

    def get_account(self) -> dict[str, Any]:
        if self.client is None:
            return {"id": "fake", "status": "mocked"}
        return {"id": "sdk", "status": "unwired"}

    def get_positions(self) -> list[dict[str, Any]]:
        return []


class PublicExecutionGateway:
    """Public.com adapter. Writes raise until LiveTradingCapability exists."""

    def __init__(self, client: Any | None = None) -> None:
        self.client = client or FakePublicClient()
        self.broker = PublicBrokerGateway(self.client)

    def preflight(self, intents: list[OrderIntent]) -> list[PreflightResult]:
        return [PreflightResult(i.intent_id, True, "public-preflight-mocked") for i in intents]

    def submit(self, approved: list[ApprovedOrder]) -> list[BrokerOrder]:
        raise LiveTradingDisabled("PublicExecutionGateway.submit is disabled without live capability")

    def cancel(self, order_id: str) -> BrokerOrder:
        raise LiveTradingDisabled("PublicExecutionGateway.cancel is disabled without live capability")

    def replace(self, order_id: str, request: ReplaceRequest) -> BrokerOrder:
        raise LiveTradingDisabled("PublicExecutionGateway.replace is disabled without live capability")

    def status(self, order_id: str) -> BrokerOrder:
        raise LiveTradingDisabled("PublicExecutionGateway.status write-adjacent path disabled")
