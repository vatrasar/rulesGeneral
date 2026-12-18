---
name: decision-research-log
description: >-
  Writes a structured decision, motivation, and failed-experiments log to
  `decisions/` (sibling to `.agents/`) when explicitly requested by the user.
---

# Decision & Research Log (`decisions/`)

## When to Activate
- **ONLY** when the user explicitly asks to save motivations, design rationale, architectural decisions, or failed experiments to a Markdown log for future conversations or model handoffs.
- **NEVER** create a log automatically at the end of normal tasks.

## Output Location & Naming
- **Directory:** `<workspace-root>/decisions/` — always at the **same level as `.agents/`** (sibling directory to `.agents/`). Create it if it does not exist.
  - **Never** place it inside `project/`.
  - **Never** hardcode machine-specific or home-directory absolute paths. Always resolve it relative to the active workspace root.
- **Filename:** `YYYY-MM-DD_<short-kebab-topic>.md` (e.g., `2026-12-18_caching-layer-design.md`).
- **Language:** Match the user's conversation language (e.g., Polish when prompted in Polish).

## Required Sections
1. **Context & Motivations:** What problem was being solved, user constraints, and core hypotheses.
2. **Adopted Decisions & Rationale:** Each key architectural/design decision, where it lives (relative paths or workspace links), and *why* it was chosen.
3. **Failed / Rejected Approaches (Anti-Patterns):** Every attempt that failed or was discarded, including *exact observed reasons* (errors, latency, quality/accuracy drops, trade-offs) so future agents do not repeat the same dead ends.
4. **Open Questions / Next Steps:** Unresolved thresholds, pending follow-ups, or handoff notes for the next session.
