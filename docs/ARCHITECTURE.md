# Plutus architecture

Status: implementation contract  
Audience: project owner + AI coding agents  
Product: strategy-independent personal investment OS. Autopilot-style politician and 13F strategies are the first plugins.

## Operating modes

BACKTEST, SHADOW, PAPER, LIVE.

LIVE is modeled and **cannot be invoked** in this build. CI must never possess credentials capable of placing orders.

## Non-negotiable invariants

1. Strategies never call a broker. They emit signals, thesis refs, confidence, and a `TargetPortfolio`. Flow: Knowledge → Strategy → TargetPortfolio → PortfolioDiff → OrderIntent[] → Risk → ExecutionGateway (Simulated / Shadow / Public).
2. Research artifacts are durable, versioned, queryable objects (provenance, sources, cutoff, model+prompt version, assumptions, counterarguments, falsifiers, confidence, securities, horizon, revisions). No hidden chain-of-thought.
3. Point-in-time knowledge is mandatory: `effective_at`, `published_at`, `first_seen_at`, `ingested_at`. Historical strategies only see information available by the simulated clock. Never use transaction date as knowledge time. 13F: `period_of_report != knowledge_time`; use filing acceptance/publication.
4. Backtest and production share the same `strategy.evaluate(ctx)`.
5. LLMs propose; deterministic policy controls capital (allowlist, sizing, exposure, turnover, stale data, order validation, mode gates, live permission).
6. Preserve source truth separately from normalization. Ambiguous records stay ambiguous.

## Stack

Python 3.12, FastAPI, Pydantic, Postgres (SQLite ok for local/tests), Parquet+DuckDB, filesystem/S3 object store, Next.js+shadcn+TanStack Query, Postgres-backed jobs, typed Python LLM nodes (not LangGraph-as-SoR).

## Source precedence

Tier 1: House Clerk PTR, Senate eFD, SEC EDGAR.  
Tier 2: Kadoa/DocVault as validation fixtures only.  
Tier 3: optional commercial enrichment — never sole provenance for disclosure-timing theses.

## Providers

- `DisclosureProvider`: House and Senate implementations (separate scrapers, shared normalized schema after extract).
- `InstitutionalDisclosureProvider`: EdgarTools wrap for 13F.
- `MarketDataProvider`: fixture (CI), optional Yahoo/Stooq smoke (`dataset_quality=SMOKE`), Public bars later.
- `BrokerGateway` / `ExecutionGateway`: Simulated, Shadow, Public (writes raise `LiveTradingDisabled`).

## Strategy SDK

```python
class Strategy(Protocol):
    strategy_id: str
    version: str
    def evaluate(self, ctx: StrategyContext) -> StrategyResult: ...
```

Plugins: `dummy`, `congress_purchase_follow`, `congress_consensus`, `congress_research`, `thirteen_f_conviction`, `thematic_llm`.

`congress_research` keeps disclosures as the PIT candidate set. The LLM proposes thesis, entry limit, exit (`event_trigger` or `limit_price`), tax notes, and weights. Deterministic risk still sizes and rejects. LLM must not invent names outside `select_congress_candidates()`. CI replays frozen artifacts; live models go through OpenRouter (`PLUTUS_LLM_LIVE=1` + `OPENROUTER_API_KEY`).

## Safety

`TRADING_MODE != LIVE`, `LIVE_TRADING_ENABLED=false`. Factory never returns Public for BACKTEST/PAPER/SHADOW. Agent tools omit `investment.execute_trade`. See ADR-005.

## Success

A new strategy is a package under `plutus/strategies/` plus config — no changes to provenance, clock, accounting, risk, execution contract, experiment registry, core agent API, or decision log.

Full original contract sections (ingestion fields, thesis schema, evaluation metrics, phases) remain authoritative for future work; this repo implements Waves 0–8 except live Public secrets.
