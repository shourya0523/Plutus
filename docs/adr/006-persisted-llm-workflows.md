# Typed, persisted LLM workflows

## Status

Accepted

## Decision

LLM agents produce durable structured artifacts in our schema rather than transient chat-only reasoning. CI replays frozen artifacts. Do not store hidden chain-of-thought.

## Reason

Allows audit, replay, evaluation, and agent interoperability.
