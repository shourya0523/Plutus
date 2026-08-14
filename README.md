# Plutus

Personal trading research platform: research, point-in-time knowledge, versioned strategies, backtests, evaluation, portfolio/risk, and a gated execution layer.

**LIVE trading is structurally disabled.** Public.com secrets are not used. `PublicExecutionGateway.submit` raises `LiveTradingDisabled`. Agent tools do not include `investment.execute_trade`.

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/adr](docs/adr).

## Setup

```bash
uv sync --dev
cp .env.example .env
uv run pytest tests/unit tests/integration tests/golden tests/point_in_time -q -m "not network and not ocr"
uv run uvicorn plutus.api.app:app --reload --port 8000
```

Web:

```bash
cd apps/web && pnpm install && pnpm dev
```

Optional Postgres: `docker compose up -d` then set `DATABASE_URL` in `.env`.

## Modes

| Mode | Gateway | Broker writes |
|------|---------|---------------|
| BACKTEST / PAPER | SimulatedExecutionGateway | no |
| SHADOW | ShadowExecutionGateway | no |
| LIVE | not constructible | no (this build) |

## Tests

CI runs ruff, mypy, pytest (no `network`/`ocr`), and the Next.js lint/test/build. Do not add Public live-trading secrets to CI.
