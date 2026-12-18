#!/usr/bin/env python3
"""Count lines in source files and verify a maximum line-count limit."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Iterable

DEFAULT_LIMIT = 500

DEFAULT_IGNORE_DIRS = frozenset({
    ".git",
    ".hg",
    ".svn",
    ".agents",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "bin",
    "obj",
    "build",
    "dist",
    "target",
    ".gradle",
    ".idea",
    ".vscode",
    "config",
    "data",
})

DEFAULT_EXTENSIONS = frozenset({
    ".py",
    ".sh",
    ".bash",
    ".zsh",
    ".ps1",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".mjs",
    ".cjs",
    ".cs",
    ".fs",
    ".vb",
    ".xaml",
    ".axaml",
    ".kt",
    ".kts",
    ".java",
    ".rs",
    ".go",
    ".c",
    ".h",
    ".cpp",
    ".hpp",
    ".cc",
    ".swift",
    ".rb",
    ".php",
    ".sql",
    ".html",
    ".css",
    ".scss",
})


def parse_csv_set(values: list[str] | None, *, prefix_dot: bool = False) -> set[str]:
    result: set[str] = set()
    if not values:
        return result
    for raw in values:
        for item in raw.split(","):
            token = item.strip()
            if not token:
                continue
            if prefix_dot and not token.startswith("."):
                token = f".{token}"
            result.add(token.lower() if prefix_dot else token)
    return result


def count_lines(path: Path) -> int | None:
    """Return total line count of a text file, or None if binary/unreadable."""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in data[:8192]:
        return None
    if not data:
        return 0
    return data.count(b"\n") + (0 if data.endswith(b"\n") else 1)


def iter_files(
    root: Path,
    *,
    extensions: set[str] | None,
    ignore_dirs: set[str],
    include_hidden: bool,
) -> Iterable[Path]:
    if root.is_file():
        yield root
        return

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in ignore_dirs and (include_hidden or not d.startswith("."))
        )
        base = Path(dirpath)
        for filename in sorted(filenames):
            if not include_hidden and filename.startswith("."):
                continue
            candidate = base / filename
            if extensions is not None and candidate.suffix.lower() not in extensions:
                continue
            yield candidate


def display_path(path: Path, root: Path) -> str:
    if root.is_file():
        return path.name
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def collect_results(args: argparse.Namespace, root: Path) -> list[tuple[str, int]]:
    extensions: set[str] | None
    if args.all_files:
        extensions = None
    elif args.ext:
        extensions = parse_csv_set(args.ext, prefix_dot=True)
    else:
        extensions = set(DEFAULT_EXTENSIONS)

    ignore_dirs = set(DEFAULT_IGNORE_DIRS) | parse_csv_set(args.ignore)
    results: list[tuple[str, int]] = []

    for path in iter_files(
        root,
        extensions=extensions,
        ignore_dirs=ignore_dirs,
        include_hidden=args.include_hidden,
    ):
        lines = count_lines(path)
        if lines is None:
            continue
        results.append((display_path(path, root), lines))

    if args.sort == "name":
        results.sort(key=lambda item: item[0].lower(), reverse=args.reverse)
    else:
        results.sort(key=lambda item: (-item[1], item[0].lower()))
        if args.reverse:
            results.reverse()
    return results


def build_parser() -> argparse.ArgumentParser:
    epilog = """\
Examples:
  python3 .agents/skills/line-count/scripts/line_count.py project
  python3 .agents/skills/line-count/scripts/line_count.py project --check
  python3 .agents/skills/line-count/scripts/line_count.py project --check --limit 400
  python3 .agents/skills/line-count/scripts/line_count.py project --ext .py,.cs --top 15
  python3 .agents/skills/line-count/scripts/line_count.py project --sort name --json
"""
    parser = argparse.ArgumentParser(
        description="Count lines in source files and verify a maximum line-count limit.",
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="File or directory to scan (default: current directory).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Compact check mode: print OK or only files exceeding --limit (exit 1 on violations).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_LIMIT,
        help=f"Maximum allowed lines per file (default: {DEFAULT_LIMIT}).",
    )
    parser.add_argument(
        "--ext",
        action="append",
        help="Comma-separated file extensions to include (e.g. .py,.ts). Repeatable.",
    )
    parser.add_argument(
        "--all-files",
        action="store_true",
        help="Scan all non-binary files instead of default source-code extensions.",
    )
    parser.add_argument(
        "--ignore",
        action="append",
        help="Comma-separated extra directory names to ignore. Repeatable.",
    )
    parser.add_argument(
        "--include-hidden",
        action="store_true",
        help="Include hidden files and directories not in the ignore list.",
    )
    parser.add_argument(
        "--sort",
        choices=("lines", "name"),
        default="lines",
        help="Sort order for report output (default: lines descending).",
    )
    parser.add_argument(
        "--reverse",
        action="store_true",
        help="Reverse the default sort order.",
    )
    parser.add_argument(
        "--top",
        type=int,
        help="Show only the first N files in report mode.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output results as JSON.",
    )
    return parser


def emit_json(results: list[tuple[str, int]], *, limit: int, check: bool, top: int | None) -> int:
    over_limit = [(p, n) for p, n in results if n > limit]
    shown = results[:top] if (top is not None and not check) else (over_limit if check else results)
    payload = {
        "ok": len(over_limit) == 0,
        "limit": limit,
        "total_files": len(results),
        "total_lines": sum(n for _, n in results),
        "violations": len(over_limit),
        "files": [
            {"path": p, "lines": n, "over_by": max(0, n - limit)}
            for p, n in shown
        ],
    }
    print(json.dumps(payload, indent=2))
    return 1 if (check and over_limit) else 0


def emit_check(results: list[tuple[str, int]], *, limit: int) -> int:
    over_limit = [(p, n) for p, n in results if n > limit]
    if not over_limit:
        print(f"OK: all {len(results)} files are within the {limit}-line limit.")
        return 0

    width = max(len(str(n)) for _, n in over_limit)
    for rel_path, count in over_limit:
        print(f"{count:>{width}}  (+{count - limit})  {rel_path}")
    print(f"FAIL: {len(over_limit)} of {len(results)} files exceed {limit} lines.")
    return 1


def emit_report(results: list[tuple[str, int]], *, limit: int, top: int | None) -> int:
    if not results:
        print("No matching files found.")
        return 0

    shown = results[:top] if top is not None else results
    width = max(len(str(n)) for _, n in shown)
    over_count = sum(1 for _, n in results if n > limit)
    total_lines = sum(n for _, n in results)

    for rel_path, count in shown:
        flag = f"  [OVER +{count - limit}]" if count > limit else ""
        print(f"{count:>{width}}  {rel_path}{flag}")

    if top is not None and len(results) > top:
        print(f"... ({len(results) - top} more files omitted)")

    print(f"\nTotal: {len(results)} files, {total_lines} lines (limit: {limit}, over: {over_count})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.limit < 1:
        print("Error: --limit must be >= 1.\n  Example: line_count.py project --check --limit 500", file=sys.stderr)
        return 2

    root = Path(args.path)
    if not root.exists():
        print(f"Error: path does not exist: {root}\n  Example: line_count.py project --check", file=sys.stderr)
        return 2

    results = collect_results(args, root)

    if args.json:
        return emit_json(results, limit=args.limit, check=args.check, top=args.top)
    if args.check:
        return emit_check(results, limit=args.limit)
    return emit_report(results, limit=args.limit, top=args.top)


if __name__ == "__main__":
    raise SystemExit(main())
