from __future__ import annotations

from datetime import UTC, datetime
from typing import Protocol, runtime_checkable

from plutus.domain.exceptions import LiveTradingDisabled
from plutus.domain.models import ApprovedOrder, BrokerOrder, Fill, OrderIntent


class PreflightResult:
    def __init__(self, intent_id: str, ok: bool, message: str = "") -> None:
        self.intent_id = intent_id
        self.ok = ok
        self.message = message


class ReplaceRequest:
    def __init__(self, quantity: float | None = None, notional: float | None = None) -> None:
        self.quantity = quantity
        self.notional = notional


@runtime_checkable
class ExecutionGateway(Protocol):
    def preflight(self, intents: list[OrderIntent]) -> list[PreflightResult]: ...

    def submit(self, approved: list[ApprovedOrder]) -> list[BrokerOrder]: ...

    def cancel(self, order_id: str) -> BrokerOrder: ...

    def replace(self, order_id: str, request: ReplaceRequest) -> BrokerOrder: ...

    def status(self, order_id: str) -> BrokerOrder: ...


class SimulatedExecutionGateway:
    def __init__(
        self,
        prices: dict[str, float],
        *,
        slippage_bps: float = 0.0,
        commission: float = 0.0,
        filled_at: datetime | None = None,
    ) -> None:
        self.prices = prices
        self.slippage_bps = slippage_bps
        self.commission = commission
        self.filled_at = filled_at or datetime.now(UTC)
        self.orders: dict[str, BrokerOrder] = {}
        self.fills: list[Fill] = []

    def preflight(self, intents: list[OrderIntent]) -> list[PreflightResult]:
        return [PreflightResult(i.intent_id, True) for i in intents]

    def submit(self, approved: list[ApprovedOrder]) -> list[BrokerOrder]:
        out: list[BrokerOrder] = []
        for a in approved:
            order = BrokerOrder(
                approved_id=a.approved_id,
                intent_id=a.intent_id,
                client_order_id=a.client_order_id,
                status="filled",
                security_id=a.security_id,
                side=a.side,
                quantity=a.quantity,
                filled_quantity=a.quantity,
            )
            px = self.prices.get(a.security_id, 0.0)
            slip = px * (self.slippage_bps / 10_000.0)
            fill_px = px + slip if a.side.value == "BUY" else px - slip
            self.fills.append(
                Fill(
                    broker_order_id=order.broker_order_id,
                    intent_id=a.intent_id,
                    security_id=a.security_id,
                    side=a.side,
                    quantity=a.quantity,
                    price=fill_px,
                    fee=self.commission,
                    filled_at=self.filled_at,
                )
            )
            self.orders[order.broker_order_id] = order
            out.append(order)
        return out

    def cancel(self, order_id: str) -> BrokerOrder:
        order = self.orders[order_id]
        order.status = "cancelled"
        return order

    def replace(self, order_id: str, request: ReplaceRequest) -> BrokerOrder:
        order = self.orders[order_id]
        if request.quantity is not None:
            order.quantity = request.quantity
        return order

    def status(self, order_id: str) -> BrokerOrder:
        return self.orders[order_id]


class ShadowExecutionGateway:
    """Records would-be orders without broker writes."""

    def __init__(self) -> None:
        self.shadow_orders: list[ApprovedOrder] = []

    def preflight(self, intents: list[OrderIntent]) -> list[PreflightResult]:
        return [PreflightResult(i.intent_id, True, "shadow") for i in intents]

    def submit(self, approved: list[ApprovedOrder]) -> list[BrokerOrder]:
        self.shadow_orders.extend(approved)
        return [
            BrokerOrder(
                approved_id=a.approved_id,
                intent_id=a.intent_id,
                client_order_id=a.client_order_id,
                status="shadow",
                security_id=a.security_id,
                side=a.side,
                quantity=a.quantity,
            )
            for a in approved
        ]

    def cancel(self, order_id: str) -> BrokerOrder:
        raise LiveTradingDisabled("shadow gateway cannot cancel broker orders")

    def replace(self, order_id: str, request: ReplaceRequest) -> BrokerOrder:
        raise LiveTradingDisabled("shadow gateway cannot replace broker orders")

    def status(self, order_id: str) -> BrokerOrder:
        raise KeyError(order_id)
