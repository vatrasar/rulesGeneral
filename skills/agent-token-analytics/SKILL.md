---
name: agent-token-analytics
description: >-
  Profiles token usage, cache hit rates, cost, latency, and subagent hierarchy
  rollups from Antigravity session transcripts. Use to audit agent or subagent efficiency.
---

# Agent Token Analytics

Profile token consumption, prompt cache efficiency, estimated USD cost, concurrency speedup, and full coordinator-to-subagent hierarchies using the bundled zero-dependency scripts in [`scripts/`](./scripts/).

## Scripts

- [`scripts/analyze_tokens.py`](./scripts/analyze_tokens.py) — CLI entrypoint and formatters.
- [`scripts/transcript_parser.py`](./scripts/transcript_parser.py) — Recursively parses `transcript.jsonl` trees across `invoke_subagent` and `run_workflow` child agents.
- [`scripts/token_profiler.py`](./scripts/token_profiler.py) — Computes solo/subtree rollups, cache hit rate, USD cost tiers, velocity peaks, and parallel speedup.

## Common Commands

```bash
# Summary of the latest Antigravity session
python3 .agents/skills/agent-token-analytics/scripts/analyze_tokens.py --latest

# Full coordinator -> subagent hierarchy with solo & subtree rollups
python3 .agents/skills/agent-token-analytics/scripts/analyze_tokens.py --latest --tree

# Aggregate metrics by subagent role
python3 .agents/skills/agent-token-analytics/scripts/analyze_tokens.py --conv <UUID> --roles

# Turn-by-turn cache diagnostics
python3 .agents/skills/agent-token-analytics/scripts/analyze_tokens.py --conv <UUID> --timeline --limit-turns 30

# Find past sessions that invoked a specific subagent role/type
python3 .agents/skills/agent-token-analytics/scripts/analyze_tokens.py --search-role researcher

# Export JSON report (default dir: project/data/token_analytics)
python3 .agents/skills/agent-token-analytics/scripts/analyze_tokens.py --latest --save
```

## Diagnostic Heuristics

- **Cache Hit Rate:** `>= 85%` is healthy for iterative sessions. `< 60%` or sudden drops to `0%` indicate cache misses (e.g., TTL gaps > 4–5 min, rapidly changing instructions/args, or large context resets).
- **Billable vs. Processed:** `billable = input + output`, `total = input + cache_read + output`, `cache_hit_rate = cache_read / (input + cache_read) * 100%`.
- **Parallel Efficiency:** `speedup = sum(agent_durations) / wall_clock_duration`. Higher values (`>= 3.0x`) confirm effective subagent parallelization.
- **Subtree Rollups (`--tree`):** Parent nodes display both `solo` (own turns) and `subtree` (self + all descendants) so cost hotspots surface immediately.
- **Pricing Tiers:** Defaults in `token_profiler.py` (`DEFAULT_PRICING`: `flash_lite`, `flash`, `pro`) are estimates; override fallback tier with `--cost-model`.
