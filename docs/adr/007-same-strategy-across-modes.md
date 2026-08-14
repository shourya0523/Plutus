# Same strategy implementation across modes

## Status

Accepted

## Decision

Environment adapters change (`Clock`, `KnowledgeView`, `MarketDataView`, `ExecutionGateway`). Strategy implementation does not. `strategy.evaluate(ctx)` is the only evaluation entrypoint.

## Reason

Prevents backtest/live semantic drift.
