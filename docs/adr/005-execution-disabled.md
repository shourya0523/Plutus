# Execution implemented but disabled

## Status

Accepted

## Decision

Define/implement the Public execution adapter early. All testing uses simulator/shadow gateways. Live credentials and writes remain structurally disabled (`LIVE_TRADING_ENABLED=false`, no `LiveTradingCapability`, `PublicExecutionGateway.submit` raises `LiveTradingDisabled`).

## Reason

Avoid architectural rework without risking accidental capital deployment.
