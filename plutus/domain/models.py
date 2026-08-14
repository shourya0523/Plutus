from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from plutus.domain.enums import (
    AccountType,
    DatasetQuality,
    ExitKind,
    ExperimentStatus,
    JobStatus,
    KnowledgeTimeQuality,
    OrderSide,
    OwnerType,
    ParseStatus,
    ResolutionMethod,
    RiskDecisionKind,
    SourceKind,
    TransactionType,
)
from plutus.domain.ids import new_id


class FrozenModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ObservationTimestamps(FrozenModel):
    effective_at: datetime | None = None
    published_at: datetime | None = None
    first_seen_at: datetime | None = None
    ingested_at: datetime | None = None
    knowledge_time_quality: KnowledgeTimeQuality | None = None

    def knowledge_time(self) -> datetime | None:
        return self.first_seen_at or self.published_at or self.effective_at


class Signal(FrozenModel):
    signal_id: str = Field(default_factory=lambda: new_id("signal"))
    name: str
    security_id: str | None = None
    weight: float | None = None
    confidence: float | None = None
    thesis_ids: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ExitPlan(FrozenModel):
    kind: ExitKind
    event_trigger: str | None = None
    limit_price: float | None = None
    rationale: str | None = None


class PersonalInvestmentContext(FrozenModel):
    """Owner constraints the LLM may read; risk still enforces them."""

    account_type: AccountType = AccountType.TAXABLE
    tax_lot_method: str = "FIFO"
    mandate: str = "personal long-term taxable account"
    max_short_term_gain_usd: float | None = None
    recently_sold: list[dict[str, Any]] = Field(default_factory=list)
    sector_caps: dict[str, float] = Field(default_factory=dict)
    notes: str | None = None


class TargetPosition(FrozenModel):
    security_id: str
    weight: float
    thesis_ids: list[str] = Field(default_factory=list)
    sector: str | None = None
    entry_limit_price: float | None = None
    exit_plan: ExitPlan | None = None
    tax_notes: str | None = None


class TargetPortfolio(FrozenModel):
    target_portfolio_id: str = Field(default_factory=lambda: new_id("target_portfolio"))
    as_of: datetime
    cash_weight: float = 0.0
    positions: list[TargetPosition] = Field(default_factory=list)
    strategy_id: str | None = None
    strategy_version: str | None = None


class Position(FrozenModel):
    position_id: str = Field(default_factory=lambda: new_id("position"))
    security_id: str
    quantity: float
    market_value: float
    weight: float
    cost_basis: float = 0.0


class PortfolioSnapshot(FrozenModel):
    snapshot_id: str = Field(default_factory=lambda: new_id("portfolio_snapshot"))
    as_of: datetime
    nav: float
    cash: float
    positions: list[Position] = Field(default_factory=list)
    gross_exposure: float = 0.0
    net_exposure: float = 0.0


class OrderIntent(FrozenModel):
    intent_id: str = Field(default_factory=lambda: new_id("order_intent"))
    security_id: str
    side: OrderSide
    quantity: float
    notional: float
    strategy_id: str | None = None
    strategy_version: str | None = None
    thesis_ids: list[str] = Field(default_factory=list)
    reason: str | None = None
    entry_limit_price: float | None = None
    event_trigger: str | None = None
    exit_limit_price: float | None = None
    tax_notes: str | None = None
    last_price: float | None = None
    sector: str | None = None


class RiskDecision(FrozenModel):
    risk_decision_id: str = Field(default_factory=lambda: new_id("risk_decision"))
    intent_id: str
    policy_version: str
    decision: RiskDecisionKind
    original_notional: float
    approved_notional: float
    rules_triggered: list[str] = Field(default_factory=list)


class ApprovedOrder(FrozenModel):
    approved_id: str = Field(default_factory=lambda: new_id("approved_order"))
    intent_id: str
    security_id: str
    side: OrderSide
    quantity: float
    notional: float
    client_order_id: str = Field(default_factory=lambda: new_id("client_order"))


class BrokerOrder(FrozenModel):
    broker_order_id: str = Field(default_factory=lambda: new_id("broker_order"))
    approved_id: str
    intent_id: str
    client_order_id: str
    remote_order_id: str | None = None
    status: str
    security_id: str
    side: OrderSide
    quantity: float
    filled_quantity: float = 0.0


class Fill(FrozenModel):
    fill_id: str = Field(default_factory=lambda: new_id("fill"))
    broker_order_id: str
    intent_id: str
    security_id: str
    side: OrderSide
    quantity: float
    price: float
    fee: float = 0.0
    filled_at: datetime


class StrategyDefinition(FrozenModel):
    strategy_id: str
    name: str
    mandate: str = ""


class StrategyVersion(FrozenModel):
    strategy_id: str
    version: str
    config: dict[str, Any] = Field(default_factory=dict)


class StrategyRun(FrozenModel):
    run_id: str = Field(default_factory=lambda: new_id("strategy_run"))
    strategy_id: str
    strategy_version: str
    as_of: datetime
    target_portfolio: TargetPortfolio
    signals: list[Signal] = Field(default_factory=list)
    thesis_refs: list[str] = Field(default_factory=list)
    diagnostics: dict[str, Any] = Field(default_factory=dict)


class DecisionLogEntry(FrozenModel):
    entry_id: str = Field(default_factory=lambda: new_id("decision_log"))
    as_of: datetime
    strategy_id: str | None = None
    strategy_version: str | None = None
    what_changed: str
    knowledge_cutoff: datetime | None = None
    thesis_ids: list[str] = Field(default_factory=list)
    target_portfolio_id: str | None = None
    risk_decision_ids: list[str] = Field(default_factory=list)
    execution_summary: dict[str, Any] = Field(default_factory=dict)


class Experiment(FrozenModel):
    experiment_id: str = Field(default_factory=lambda: new_id("experiment"))
    hypothesis: str
    strategy_id: str
    strategy_version: str
    dataset_snapshot: str
    dataset_quality: DatasetQuality = DatasetQuality.FIXTURE
    knowledge_policy_version: str = "knowledge-v1"
    parameters: dict[str, Any] = Field(default_factory=dict)
    prompt_versions: dict[str, str] = Field(default_factory=dict)
    model_versions: dict[str, str] = Field(default_factory=dict)
    seed: int = 1234
    metrics: dict[str, Any] = Field(default_factory=dict)
    artifacts: list[str] = Field(default_factory=list)
    status: ExperimentStatus = ExperimentStatus.PENDING
    notes: str | None = None


class Source(FrozenModel):
    source_id: str = Field(default_factory=lambda: new_id("source"))
    kind: SourceKind
    uri: str
    title: str | None = None


class RawDocument(FrozenModel):
    document_id: str = Field(default_factory=lambda: new_id("raw_document"))
    source_id: str
    object_key: str
    sha256: str
    content_type: str
    parser_version: str | None = None
    parse_status: ParseStatus = ParseStatus.PARSED
    timestamps: ObservationTimestamps = Field(default_factory=ObservationTimestamps)


class DisclosureTransaction(FrozenModel):
    observation_id: str = Field(default_factory=lambda: new_id("observation"))
    source_kind: SourceKind
    filing_id: str
    document_id: str
    filer_id: str | None = None
    owner: OwnerType = OwnerType.UNKNOWN
    asset_raw: str
    disclosed_ticker: str | None = None
    asset_type_raw: str | None = None
    transaction_type: TransactionType
    transaction_date: datetime | None = None
    notification_date: datetime | None = None
    amount_min: float | None = None
    amount_max: float | None = None
    amount_range_raw: str | None = None
    capital_gains_gt_200: bool | None = None
    description_raw: str | None = None
    source_row_index: int | None = None
    resolved_security_id: str | None = None
    resolution_confidence: float | None = None
    resolver_version: str | None = None
    timestamps: ObservationTimestamps = Field(default_factory=ObservationTimestamps)
    warnings: list[str] = Field(default_factory=list)


class SecurityResolution(FrozenModel):
    raw_asset_text: str
    resolved_security_id: str | None
    confidence: float
    method: ResolutionMethod
    resolver_version: str
    candidate_ids: list[dict[str, Any]] = Field(default_factory=list)


class Thesis(FrozenModel):
    thesis_id: str = Field(default_factory=lambda: new_id("thesis"))
    strategy_id: str | None = None
    strategy_version: str | None = None
    security_id: str | None = None
    created_at: datetime
    knowledge_cutoff: datetime
    claim: str
    horizon_days: int | None = None
    catalysts: list[str] = Field(default_factory=list)
    drivers: list[str] = Field(default_factory=list)
    counterarguments: list[str] = Field(default_factory=list)
    falsifiers: list[dict[str, Any]] = Field(default_factory=list)
    scenario_return: dict[str, float] = Field(default_factory=dict)
    confidence: float | None = None
    source_ids: list[str] = Field(default_factory=list)
    model_provider: str | None = None
    model_name: str | None = None
    prompt_version: str | None = None
    rationale: str | None = None
    news_summary: str | None = None
    fundamental_link: str | None = None
    sector: str | None = None
    proposed_weight: float | None = None
    entry_limit_price: float | None = None
    entry_reasonable: bool | None = None
    exit_plan: ExitPlan | None = None
    tax_notes: str | None = None


class Fact(FrozenModel):
    fact_id: str = Field(default_factory=lambda: new_id("fact"))
    source_id: str
    claim: str
    knowledge_cutoff: datetime
    citation: str | None = None
    supported: bool = True


class JobRecord(FrozenModel):
    job_id: str = Field(default_factory=lambda: new_id("job"))
    job_type: str
    status: JobStatus = JobStatus.QUEUED
    payload: dict[str, Any] = Field(default_factory=dict)
