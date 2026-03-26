# Phase 60 — Prompt Caching Efficiency Demo

**Version:** 1.0 | **Tier:** Standard | **Date:** 2026-03-26

## Goal
Demonstrate prompt caching by sending a large shared system prompt across multiple requests and measuring cache hit rates via the `usage` response field.

CLI: `python main.py --input data/compounds.csv --n 5`

Outputs: cache_results.json, cache_report.txt

## Logic
- Build a large system prompt (~2000 tokens) with full SAR reference data and classification instructions
- Mark the system prompt with `cache_control: {"type": "ephemeral"}` for caching
- Send N requests in sequence, each asking about a different compound
- Track `usage.cache_creation_input_tokens` and `usage.cache_read_input_tokens` per request
- First request creates the cache; subsequent requests should hit it
- Report: cache hit rate, token savings, cost comparison (cached vs uncached)

## Key Concepts
- System prompt with `cache_control`: `[{"type": "text", "text": "...", "cache_control": {"type": "ephemeral"}}]`
- `response.usage.cache_creation_input_tokens` — tokens cached on first request
- `response.usage.cache_read_input_tokens` — tokens served from cache on later requests
- Cache lifetime: 5 minutes (ephemeral); auto-extends on hit
- Cached input tokens priced at 10% of standard input token rate

## Verification Checklist
- [ ] First request shows cache_creation_input_tokens > 0
- [ ] Subsequent requests show cache_read_input_tokens > 0
- [ ] Cost savings calculated and reported

## Risks
- System prompt must be >= 1024 tokens (minimum cacheable length for Haiku)
- Cache may expire between requests if too slow
