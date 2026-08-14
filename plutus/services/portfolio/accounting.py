from __future__ import annotations

from datetime import datetime

from plutus.domain.enums import OrderSide
from plutus.domain.models import Fill, OrderIntent, PortfolioSnapshot, Position, TargetPortfolio


def empty_portfolio(as_of: datetime, cash: float) -> PortfolioSnapshot:
    return PortfolioSnapshot(as_of=as_of, nav=cash, cash=cash, positions=[], gross_exposure=0.0, net_exposure=0.0)


def portfolio_diff(current: PortfolioSnapshot, target: TargetPortfolio) -> list[OrderIntent]:
    current_weights = {p.security_id: p.weight for p in current.positions}
    targets = {p.security_id: p for p in target.positions}
    target_weights = {sid: p.weight for sid, p in targets.items()}
    symbols = set(current_weights) | set(target_weights)
    intents: list[OrderIntent] = []
    nav = current.nav
    current_px = {}
    for p in current.positions:
        if p.quantity:
            current_px[p.security_id] = p.market_value / p.quantity
    for symbol in symbols:
        tw = target_weights.get(symbol, 0.0)
        cw = current_weights.get(symbol, 0.0)
        delta_w = tw - cw
        if abs(delta_w) < 1e-9:
            continue
        notional = abs(delta_w) * nav
        px = current_px.get(symbol) or (notional if notional else 1.0)
        qty = notional / px if px else 0.0
        tp = targets.get(symbol)
        event_trigger = None
        exit_limit = None
        if tp and tp.exit_plan:
            event_trigger = tp.exit_plan.event_trigger
            exit_limit = tp.exit_plan.limit_price
        intents.append(
            OrderIntent(
                security_id=symbol,
                side=OrderSide.BUY if delta_w > 0 else OrderSide.SELL,
                quantity=qty,
                notional=notional,
                strategy_id=target.strategy_id,
                strategy_version=target.strategy_version,
                thesis_ids=list(tp.thesis_ids) if tp else [],
                entry_limit_price=tp.entry_limit_price if tp else None,
                event_trigger=event_trigger,
                exit_limit_price=exit_limit,
                tax_notes=tp.tax_notes if tp else None,
                sector=tp.sector if tp else None,
            )
        )
    return intents


def apply_fills(current: PortfolioSnapshot, fills: list[Fill], prices: dict[str, float]) -> PortfolioSnapshot:
    qty = {p.security_id: p.quantity for p in current.positions}
    cost = {p.security_id: p.cost_basis for p in current.positions}
    cash = current.cash
    for fill in fills:
        signed = fill.quantity if fill.side.value == "BUY" else -fill.quantity
        cash -= signed * fill.price + fill.fee
        qty[fill.security_id] = qty.get(fill.security_id, 0.0) + signed
        cost[fill.security_id] = cost.get(fill.security_id, 0.0) + signed * fill.price
    positions: list[Position] = []
    equity = cash
    for symbol, q in qty.items():
        if abs(q) < 1e-12:
            continue
        px = prices.get(symbol, 0.0)
        mv = q * px
        equity += mv
        positions.append(
            Position(
                security_id=symbol,
                quantity=q,
                market_value=mv,
                weight=0.0,
                cost_basis=cost.get(symbol, 0.0),
            )
        )
    nav = equity
    for p in positions:
        p.weight = p.market_value / nav if nav else 0.0
    gross = sum(abs(p.market_value) for p in positions) / nav if nav else 0.0
    net = sum(p.market_value for p in positions) / nav if nav else 0.0
    return PortfolioSnapshot(
        as_of=current.as_of,
        nav=nav,
        cash=cash,
        positions=positions,
        gross_exposure=gross,
        net_exposure=net,
    )
