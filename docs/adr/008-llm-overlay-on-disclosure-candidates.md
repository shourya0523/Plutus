# LLM overlay on congressional PIT candidates

## Status

Accepted

## Decision

Congressional (and 13F) disclosures remain the point-in-time candidate set. An LLM overlay may propose thesis, news/fundamental linkage, entry limit, exit (`event_trigger` or `limit_price`), tax notes, and weights. It must not invent names outside `select_congress_candidates()`. Deterministic `RiskPolicy` still sizes and rejects (name cap, sector cap, wash-sale window, entry chase, missing thesis/exit). CI replays frozen artifacts. Live models require `PLUTUS_LLM_LIVE=1` plus `OPENROUTER_API_KEY`. Direct OpenAI/Anthropic keys are not used.

## Reason

Personal allocation needs news, fundamentals, price, tax, and balance reasoning even when the spark is a disclosure. The disclosure filter stays the knowledge-time gate; the model proposes; policy controls capital.
