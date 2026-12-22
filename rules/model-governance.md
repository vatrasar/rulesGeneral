---
trigger: always_on
---

# Model Governance Rules

## 1. Model Tiers (System 1 vs. System 2)

- **System 1 (Non-Generative Decision Engine):**
  - Fast, low-cost decision models (e.g., OpenRouter Decisions API models such as `perplexity/pplx-decider-*` or `typesafe/jev-router`) supporting only structured decision primitives (`noul`, `choice`, `score` with criteria).
  - Use for deterministic classification, routing, gating, and triage. Never expect free-form text, extraction prose, or multi-step reasoning from System 1.
  - **`choice` Pitfall (Strictly Single-Winner / Mutually Exclusive Only):** `choice` always forces a single output value. **Never** use `choice` when 0, 1, or multiple candidates may validly match (e.g., matching duplicates across top-K candidates where 2+ duplicates exist, or routing facts that legitimately fit multiple chapters). For any multi-match or threshold-gated task, retrieve top-K candidates (e.g., via vectors) and evaluate **each candidate independently** with a separate `noul` or `score` check against a probability/score threshold.
- **System 2 (Generative / Reasoning LLM & Agents):**
  - Full generative or reasoning models (and delegated subagents) used for complex analysis, synthesis, code generation, and ambiguous edge cases that require judgment.
  - Reserve System 2 for reasoning-heavy work rather than using it where a configured System 1 decision step already handles triage/routing.

## 2. Absolute Ban on Silent Model Substitution & Ad-Hoc Fallbacks

- **Zero Fallback Tolerance:** Never silently replace, substitute, downgrade, or hardcode fallbacks for a configured or requested model (e.g., swapping a System 1 decision model for a generative LLM or an `auto` router).
- **Immediate Escalation:** If a configured or requested model is unavailable, unresponsive, or returns an API error (e.g., 400, 404, 5xx):
  1. **Stop execution immediately** and report the exact model name and API error to the user.
  2. **Ask the user** how to proceed and which model to use instead of inventing a workaround.
