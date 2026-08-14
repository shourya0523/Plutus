from __future__ import annotations

import pytest
from plutus.domain.enums import OrderSide
from plutus.domain.exceptions import LiveTradingDisabled
from plutus.domain.models import ApprovedOrder, OrderIntent
from plutus.providers.brokers.public.dto import (
    PublicOrderDTO,
    compare_shadow_vs_simulated,
    intent_to_public_preflight,
    public_order_to_broker,
    reconcile,
)
from plutus.providers.brokers.public.gateway import PublicExecutionGateway
from plutus.services.execution.gateways import ShadowExecutionGateway, SimulatedExecutionGateway


def test_dto_mapping_and_ids_distinct() -> None:
    intent = OrderIntent(security_id="NVDA", side=OrderSide.BUY, quantity=10, notional=1000)
    approved = ApprovedOrder(
        intent_id=intent.intent_id,
        security_id="NVDA",
        side=OrderSide.BUY,
        quantity=10,
        notional=1000,
    )
    dto = intent_to_public_preflight(intent, approved.client_order_id)
    mapped = public_order_to_broker(PublicOrderDTO(id="pub_1", client_order_id=approved.client_order_id), approved)
    assert intent.intent_id != approved.approved_id
    assert approved.approved_id != approved.client_order_id
    assert mapped.remote_order_id == "pub_1"
    assert dto.instrument == "NVDA"


def test_shadow_vs_sim_and_public_submit_still_raises() -> None:
    approved = [
        ApprovedOrder(intent_id="oi_1", security_id="TEST", side=OrderSide.BUY, quantity=1, notional=100)
    ]
    shadow = ShadowExecutionGateway()
    sim = SimulatedExecutionGateway({"TEST": 100})
    s_orders = shadow.submit(approved)
    sim_orders = sim.submit(approved)
    cmp = compare_shadow_vs_simulated(
        [o.client_order_id for o in s_orders],
        [o.client_order_id for o in sim_orders],
    )
    assert cmp["matched"]
    with pytest.raises(LiveTradingDisabled):
        PublicExecutionGateway().submit(approved)
    report = reconcile(desired=["TEST"], local_orders=["cid_1"], broker_orders=[], holdings=["TEST"])
    assert "local_orders_missing_at_broker" in report.mismatches
