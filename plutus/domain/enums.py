from __future__ import annotations

from enum import StrEnum


class TradingMode(StrEnum):
    BACKTEST = "BACKTEST"
    SHADOW = "SHADOW"
    PAPER = "PAPER"
    LIVE = "LIVE"


class KnowledgeTimeQuality(StrEnum):
    EXACT_FIRST_SEEN = "EXACT_FIRST_SEEN"
    SOURCE_TIMESTAMP = "SOURCE_TIMESTAMP"
    FILING_DATE_PROXY = "FILING_DATE_PROXY"
    DATE_ONLY_PROXY = "DATE_ONLY_PROXY"


class ParseStatus(StrEnum):
    PARSED = "parsed"
    PARTIAL = "partial"
    NEEDS_OCR = "needs_ocr"
    FAILED = "failed"


class OwnerType(StrEnum):
    SELF = "SELF"
    SPOUSE = "SPOUSE"
    DEPENDENT_CHILD = "DEPENDENT_CHILD"
    JOINT = "JOINT"
    UNKNOWN = "UNKNOWN"


class TransactionType(StrEnum):
    PURCHASE = "PURCHASE"
    SALE = "SALE"
    EXCHANGE = "EXCHANGE"
    OTHER = "OTHER"


class SourceKind(StrEnum):
    HOUSE_CLERK = "HOUSE_CLERK"
    SENATE_EFD = "SENATE_EFD"
    OGE = "OGE"
    SEC_EDGAR = "SEC_EDGAR"
    MARKET = "MARKET"
    RESEARCH = "RESEARCH"


class RiskDecisionKind(StrEnum):
    APPROVED = "APPROVED"
    RESIZED = "RESIZED"
    REJECTED = "REJECTED"


class OrderSide(StrEnum):
    BUY = "BUY"
    SELL = "SELL"


class DatasetQuality(StrEnum):
    FIXTURE = "FIXTURE"
    SMOKE = "SMOKE"
    RESEARCH_GRADE = "RESEARCH_GRADE"


class ExperimentStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    REJECTED = "rejected"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class ResolutionMethod(StrEnum):
    EXACT_ALIAS = "exact_alias"
    ISSUER_MATCH = "issuer_match"
    LLM_ASSISTED = "llm_assisted"
    MANUAL = "manual"
    UNRESOLVED = "unresolved"


class ThirteenFSignalKind(StrEnum):
    NEW_POSITION = "new_position"
    EXITED_POSITION = "exited_position"
    QOQ_INCREASE = "qoq_increase"
    QOQ_DECREASE = "qoq_decrease"
    TOP_N_CONVICTION = "top_n_conviction"
    CONCENTRATION_CHANGE = "concentration_change"
    CONSENSUS = "consensus"
    SECTOR_NEUTRAL = "sector_neutral"
    PERSISTENCE = "persistence"


class ExitKind(StrEnum):
    EVENT_TRIGGER = "EVENT_TRIGGER"
    LIMIT_PRICE = "LIMIT_PRICE"


class AccountType(StrEnum):
    TAXABLE = "TAXABLE"
    IRA = "IRA"
    UNKNOWN = "UNKNOWN"
