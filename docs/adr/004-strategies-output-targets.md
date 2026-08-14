# Strategies output target portfolios

## Status

Accepted

## Decision

Strategies do not create broker requests. They emit signals, thesis refs, and a `TargetPortfolio`. Downstream code diffs, sizes, and routes intents through risk then an `ExecutionGateway`.

## Reason

Keeps research portable across backtest, paper, shadow, live execution, and different brokers.
