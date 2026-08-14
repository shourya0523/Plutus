from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from plutus.domain.models import ApprovedOrder, BrokerOrder, OrderIntent


class PublicPreflightDTO(BaseModel):
    """Public-specific DTO — stays below the adapter boundary."""

    instrument: str
    side: str
    quantity: float
    client_order_id: str


class PublicOrderDTO(BaseModel):
    id: str | None = None
    client_order_id: str
    status: str = "mocked"
    filled_quantity: float = 0.0
    extra: dict[str, Any] = Field(default_factory=dict)


def intent_to_public_preflight(intent: OrderIntent, client_order_id: str) -> PublicPreflightDTO:
    return PublicPreflightDTO(
        instrument=intent.security_id,
        side=intent.side.value,
        quantity=intent.quantity,
        client_order_id=client_order_id,
    )


def public_order_to_broker(dto: PublicOrderDTO, approved: ApprovedOrder) -> BrokerOrder:
    return BrokerOrder(
        approved_id=approved.approved_id,
        intent_id=approved.intent_id,
        client_order_id=approved.client_order_id,
        remote_order_id=dto.id,
        status=dto.status,
        security_id=approved.security_id,
        side=approved.side,
        quantity=approved.quantity,
        filled_quantity=dto.filled_quantity,
    )


class ReconciliationReport(BaseModel):
    desired_symbols: list[str]
    local_order_ids: list[str]
    broker_order_ids: list[str]
    broker_holding_symbols: list[str]
    mismatches: list[str] = Field(default_factory=list)


def reconcile(
    *,
    desired: list[str],
    local_orders: list[str],
    broker_orders: list[str],
    holdings: list[str],
) -> ReconciliationReport:
    mismatches = []
    if set(desired) != set(holdings):
        mismatches.append("desired_vs_holdings")
    if set(local_orders) - set(broker_orders):
        mismatches.append("local_orders_missing_at_broker")
    return ReconciliationReport(
        desired_symbols=desired,
        local_order_ids=local_orders,
        broker_order_ids=broker_orders,
        broker_holding_symbols=holdings,
        mismatches=mismatches,
    )


def compare_shadow_vs_simulated(
    shadow_client_ids: list[str],
    simulated_client_ids: list[str],
) -> dict[str, Any]:
    return {
        "shadow_only": sorted(set(shadow_client_ids) - set(simulated_client_ids)),
        "sim_only": sorted(set(simulated_client_ids) - set(shadow_client_ids)),
        "matched": sorted(set(shadow_client_ids) & set(simulated_client_ids)),
    }
