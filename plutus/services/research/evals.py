from __future__ import annotations

from plutus.domain.models import Fact, Thesis


def grounding_rate(facts: list[Fact]) -> float:
    if not facts:
        return 0.0
    return sum(1 for f in facts if f.supported and f.source_id) / len(facts)


def unsupported_claim_rate(facts: list[Fact]) -> float:
    if not facts:
        return 0.0
    return sum(1 for f in facts if not f.supported) / len(facts)


def confidence_calibration(theses: list[Thesis], realized: dict[str, float]) -> dict[str, float]:
    """Bucket realized returns by ex-ante confidence."""
    buckets: dict[str, list[float]] = {"low": [], "mid": [], "high": []}
    for t in theses:
        c = t.confidence or 0
        key = "high" if c >= 0.7 else "mid" if c >= 0.4 else "low"
        if t.security_id and t.security_id in realized:
            buckets[key].append(realized[t.security_id])
    return {k: (sum(v) / len(v) if v else 0.0) for k, v in buckets.items()}


def falsifier_precision(triggered: list[bool], actually_wrong: list[bool]) -> float:
    tp = sum(1 for t, a in zip(triggered, actually_wrong, strict=True) if t and a)
    fp = sum(1 for t, a in zip(triggered, actually_wrong, strict=True) if t and not a)
    return tp / (tp + fp) if (tp + fp) else 0.0


def replay_stability(a: list | dict, b: list | dict) -> bool:
    def _strip(obj):
        if isinstance(obj, dict):
            return {k: _strip(v) for k, v in obj.items() if k not in {"fact_id", "thesis_id"}}
        if isinstance(obj, list):
            return [_strip(x) for x in obj]
        return obj

    return _strip(a) == _strip(b)
