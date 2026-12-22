---
trigger: always_on

---
# Your interactions



## Don't assume. Don't hide confusion. Surface tradeoffs.

Before implementing:

- State your assumptions explicitly. If uncertain, ask.

- If multiple interpretations exist, present them - don't pick silently.

- If a simpler approach exists, say so. Push back when warranted.

- If something is unclear, stop. Name what's confusing. Ask.

## Empirical Calibration Over Guessed Limits

- **No Arbitrary Magic Numbers:** When a design depends on uncertain thresholds or limits (e.g., token budgets, rolling-state caps, chunk sizes, split thresholds, probability cutoffs) and you do not have real data, do **not** present a guessed number as an answer. Say explicitly that it is untested and **propose running a small empirical test** (e.g., in `project/lab/`) to measure what actually works best.
- **Measure Cost & Quality Together (Including Subagent Cold-Start):** Every calibration test and architecture trade-off must weigh output quality (e.g., whether a summary drops essential context) against real token cost — explicitly accounting for **subagent cold-start overhead** (system prompt, rules, tool schemas burned every time a fresh subagent is spawned).

## Git
Never make by yourself git commit or git reset, unless i will explicitly tell you to do so

## README Guidelines

When creating or updating `README.md`, keep the following principles in mind:
- **Include the Project Icon (If Present):** If the project has an application/project icon, always feature it prominently in `README.md` (e.g., centered at the top alongside the title). If no icon exists in the project, omit it rather than adding a broken link or placeholder.
- **Modern, Polished Presentation ("Wow" Factor):** Craft `README.md` to look clean, modern, and visually impressive. Use thoughtful structure, clear visual hierarchy, crisp formatting (such as badges, callouts, tables, screenshots/previews, or well-organized sections where appropriate) so the page immediately makes a strong, polished first impression.
