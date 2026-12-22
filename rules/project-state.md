---
trigger: always_on
---

# Current Project State & Architecture Map

**Last Updated:** YYYY-MM-DD  
**Purpose:** Concise navigation map of the current repository layout, architecture, and key components/entrypoints so the agent can orient quickly without scanning the whole repo.

---

## Mandatory Maintenance Rules

1. **Update After Your Changes:** Whenever you add, remove, rename, or reorganize files/modules, change architecture, alter core data flows, or introduce/modify entrypoints, CLI commands, or scripts, you **must** update `.agents/rules/project-state.md` and refresh **Last Updated** (`YYYY-MM-DD`) once at the end of the task before finishing.
   - **Exception (`project/lab/`):** Changes, ad-hoc tests, benchmarks, and throwaway prototypes inside `project/lab/` are explicitly exempt and must **not** be logged here.
2. **Fix Drift at the End of the Task:** If during normal work you observe that `.agents/rules/project-state.md` is outdated or contradicts the actual repository (even if caused by previous sessions, manual edits, or other agents), note the discrepancies and update the stale sections in a single batched update at the end of the task—do **not** edit it repeatedly mid-task. Refresh **Last Updated** when doing so.
3. **Keep It Accurate & Concise:** Treat `.agents/rules/project-state.md` as a fast map, not a changelog. Verify paths against the real filesystem before relying on them, remove deleted items promptly, and keep descriptions brief to preserve the `always_on` token budget.

---

## 1. Directory Layout

```text
<workspace-root>/
├── .agents/
│   ├── rules/          # Persistent agent rules
│   └── skills/         # On-demand agent skills
└── project/            # Primary codebase, scripts, and tests
    ├── lab/            # Gitignored scratchpad for experiments & prototypes (exempt from state)
    └── ...             # [Populate as project structure is created]
```

## 2. Core Architecture & Data Flow

- **[Component / Pattern]:** [Brief 1–2 line summary of how the system is structured and how data flows through it.]

## 3. Key Modules & Entrypoints

- **[`path/to/entrypoint`](file:///path/to/entrypoint):** [One-line purpose / key commands or flags.]

## 4. Boundaries & Runtime State

- **[Boundary / Invariant]:** [e.g., where runtime data, configs, databases, or tests live vs. source code.]
