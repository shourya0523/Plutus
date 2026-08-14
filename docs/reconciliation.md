# Live reconciliation design (Public.com)

LIVE writes are not enabled. This note describes how reconciliation will work when the owner later supplies secrets and a `LiveTradingCapability`.

## Identifiers (already implemented)

- `OrderIntent.intent_id`
- `ApprovedOrder.approved_id`
- `ApprovedOrder.client_order_id` (idempotency key sent to Public)
- `BrokerOrder.broker_order_id` (local)
- `BrokerOrder.remote_order_id` (Public order id)

## Future live loop

1. Desired `TargetPortfolio` from the current strategy run.
2. Local order records (`order_intents`, approved, broker orders, fills).
3. Broker order state via Public status/list endpoints (read-only is still gated until explicitly allowed).
4. Broker holdings/fills.
5. Emit a `ReconciliationReport` (`plutus.providers.brokers.public.dto.reconcile`) with mismatches:
   - desired vs holdings
   - local orders missing at broker
   - broker orders missing locally
6. Never auto-heal by placing orders without risk + capability.

Shadow mode today records would-be `ApprovedOrder`s without calling Public write APIs. `compare_shadow_vs_simulated` diffs client order ids.
