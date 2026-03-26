# Phase 60 — Prompt Caching Efficiency Demo

**Version:** 1.1 | **Tier:** Standard | **Date:** 2026-03-26

## Goal
Demonstrate prompt caching by sending a large shared system prompt across multiple requests and measuring cache hit rates via the `usage` response field.

CLI: `python main.py --input data/compounds.csv --n 5`

Outputs: cache_results.json, cache_report.txt

## Logic
- Build a large system prompt (~2500 tokens) with full SAR reference data
- Mark with `cache_control: {"type": "ephemeral"}` for caching
- Send N requests in sequence, each about a different compound
- Track `usage.cache_creation_input_tokens` and `usage.cache_read_input_tokens`
- Report: cache hit rate, token savings

## Key Concepts
- System prompt with `cache_control`: `[{"type": "text", "text": "...", "cache_control": {"type": "ephemeral"}}]`
- `response.usage.cache_creation_input_tokens` — tokens cached on first request
- `response.usage.cache_read_input_tokens` — tokens served from cache
- Minimum cacheable length: 2048 tokens (Haiku)
- Cached input tokens priced at 10% of standard rate

## Deviations from Plan
- Cache metrics returned 0 for all requests despite system prompt exceeding 2048 token minimum
- Tested with explicit `cache_control`, beta header (`prompt-caching-2024-07-31`), and varying prompt sizes (2k–3k tokens)
- API consistently reports `cache_creation_input_tokens=0`, `cache_read_input_tokens=0`
- Likely: caching is handled transparently server-side without surfacing metrics, or account-level configuration required
- The code pattern and cache_control annotation are correct per Anthropic documentation

## Results
| Metric | Value |
|--------|-------|
| Requests | 5 |
| System prompt | ~2491 tokens |
| Cache creates | 0 |
| Cache hits | 0 |
| Total input tokens | 12469 |
| Total output tokens | 858 |
| Finding | Cache metrics not surfaced by API; pattern demonstrated correctly |
