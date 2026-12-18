---
name: line-count
description: >-
  Counts lines in source files and checks file-length limits with compact or
  detailed sorted output. Use to verify line limits or inspect file sizes.
---

# Line Count Tool

Use the bundled zero-dependency script [`scripts/line_count.py`](./scripts/line_count.py) to check the repository's line-count limit or inspect file sizes across a directory.

## Common Commands

```bash
# Short agent-friendly check (prints "OK" or only files over 500 lines; exit 1 on violations)
python3 .agents/skills/line-count/scripts/line_count.py project --check

# Full sorted report (largest files first) with totals
python3 .agents/skills/line-count/scripts/line_count.py project

# Custom limit, extensions, or top N
python3 .agents/skills/line-count/scripts/line_count.py project --check --limit 400
python3 .agents/skills/line-count/scripts/line_count.py project --ext .py,.cs --top 15
python3 .agents/skills/line-count/scripts/line_count.py project --sort name --json
```

## Notes

- Run `--help` for all flags (`--all-files`, `--ignore`, `--include-hidden`, `--reverse`, `--json`).
- By default, it scans common source-code extensions and skips build, cache, VCS, `.agents`, `config`, and `data` directories.
- If `--check` exits `1`, decompose the reported files before finishing.
