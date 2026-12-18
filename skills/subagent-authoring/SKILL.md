---
name: subagent-authoring
description: >-
  Provides standards, template, and rule-baking pattern for authoring
  Antigravity subagents in `.agents/agents/`. Use when creating or updating subagents.
---

# Subagent Authoring Guide

## 1. Critical Warning: Customization Inheritance

> [!CAUTION]
> **DO NOT USE `inheritCustomizations: false`!**
> Setting `inheritCustomizations: false` cuts off the subagent from the environment configuration: it prevents the agent from seeing available subagent definitions (`available subagents`), blocking supervisors and orchestrators from discovering or invoking child workers. Keep default inheritance active so multi-agent orchestration works properly.

---

## 2. Standard Subagent Template

Create subagents in `.agents/agents/<name>.md`:

```markdown
---
name: worker-name
description: What the subagent does and when to invoke it.
subagent: true
mainAgent: false
model: flash
tools: [read_file, run_command]
---

# Worker Name

[ROLE: REQUIRE <role-specific scope & outputs> !FORBID <role-specific negative boundaries>]

## Workflow
1. Ingest task input.
2. Execute tool operations (keep CLI commands, flags, thresholds, and output templates verbatim).
3. Return structured results to supervisor via `send_message`.
```

### Frontmatter Tips
- **`description`**: Keep concise and specific so the coordinator knows *when* to delegate to this subagent.
- **`model`**: Choose the lightest tier that can perform the task reliably (e.g., `flash_lite`, `flash`, `pro`).
- **`tools`**: Grant only the minimum set of tools the role actually needs.

---

## 3. Sharing Rules Across Subagents (Baking / Compilation Pattern)

> [!NOTE]
> **Subagent Rules vs. Main Agent Rules:**
> - **Main Agent:** Follows standard global rules in `.agents/rules/*.md` (`trigger: always_on`).
> - **Subagents:** Specialized operational rules should live physically inside their markdown body to guarantee hard system-prompt enforcement and avoid polluting the main agent's context.

To keep subagent-specific rules single-sourced (DRY) without loading them into the main agent or unrelated subagents:
1. Store subagent rule modules in `.agents/rules/<rule>.md` with `trigger: manual` (or in a dedicated `subagent-rules/` folder) so the main agent never loads them unconditionally.
2. Store base agent definitions in `agent-templates/<name>.md`.
3. Compile them into `.agents/agents/<name>.md` (stripping YAML frontmatter from each rule file):

```python
from pathlib import Path
import re

TARGETS = {
    "data-worker": ["validation-invariants.md", "output-format.md"],
    "code-reviewer": ["validation-invariants.md"],
}

for agent, rule_files in TARGETS.items():
    head = Path(f"agent-templates/{agent}.md").read_text(encoding="utf-8").rstrip()
    rules = [
        re.sub(
            r"\A---\s*\n.*?\n---\s*\n",
            "",
            Path(f".agents/rules/{rf}").read_text(encoding="utf-8"),
            count=1,
            flags=re.S,
        ).strip()
        for rf in rule_files
    ]
    Path(f".agents/agents/{agent}.md").write_text(
        head + "\n\n" + "\n\n".join(rules) + "\n",
        encoding="utf-8",
    )
```

Running this (e.g., via a script or pre-commit hook) bakes shared invariants directly into selected subagents' system prompts without manual duplication or unwanted cross-agent context leakage.
