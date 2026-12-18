#!/usr/bin/env python3
"""Profile token usage, cache efficiency, cost, and latency across agents and subagents."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from token_profiler import aggregate_tree_profile  # noqa: E402
from transcript_parser import (  # noqa: E402
    DEFAULT_BRAIN_DIR,
    get_latest_conversation,
    parse_agent_tree,
    search_conversations_by_role,
)


def fmt_num(n: int) -> str:
    return f"{n:,}"


def strip_heavy_fields(node: dict[str, Any]) -> dict[str, Any]:
    """Return a JSON-safe tree copy without raw command lists."""
    cleaned = {k: v for k, v in node.items() if k != "commands"}
    if "aggregate_metrics" in cleaned:
        cleaned["aggregate_metrics"] = {
            k: v for k, v in cleaned["aggregate_metrics"].items() if k != "all_commands"
        }
    cleaned["children"] = [strip_heavy_fields(ch) for ch in node.get("children", [])]
    return cleaned


def print_summary(tree: dict[str, Any]) -> None:
    agg = tree["aggregate_metrics"]
    local = tree["local_metrics"]
    vel = agg["velocity"]
    cid = tree["conversation_id"]

    print(f"Session: {cid}")
    if tree.get("start_time"):
        print(f"Window:  {tree['start_time']} -> {tree.get('end_time') or '?'}")
    print(f"Agents:  1 coordinator + {agg['total_subagents']} subagents")
    print("")
    print(f"Total processed:  {fmt_num(agg['tree_total_tokens'])} tokens")
    print(f"  Input (raw):    {fmt_num(agg['tree_input_tokens'])}")
    print(f"  Cache read:     {fmt_num(agg['tree_cache_read_tokens'])}  (hit rate: {agg['tree_cache_hit_rate']:.1f}%)")
    print(f"  Output:         {fmt_num(agg['tree_output_tokens'])}")
    print(f"  Billable:       {fmt_num(agg['tree_billable_tokens'])}")
    print(f"Estimated cost:   ${agg['tree_cost_usd']:.4f}  (coordinator solo: ${local['cost_usd']:.4f})")
    print(
        f"Duration:         wall {agg['tree_wall_clock_formatted']} | "
        f"active sum {agg['tree_active_duration_formatted']} | "
        f"speedup {agg['concurrency_speedup']:.2f}x"
    )
    if vel["peak_minute"]:
        surge = f" [SURGE {vel['surge_factor']}x]" if vel["surge_detected"] else ""
        print(
            f"Peak velocity:    {fmt_num(vel['peak_tokens_per_min'])} tok/min "
            f"at {vel['peak_minute']} ({vel['peak_active_agents']} active agents){surge}"
        )

    if agg["all_tool_counts"]:
        top_tools = sorted(agg["all_tool_counts"].items(), key=lambda item: item[1], reverse=True)[:8]
        tools_str = ", ".join(f"{name}={count}" for name, count in top_tools)
        print(f"Top tools:        {tools_str}")


def print_tree(node: dict[str, Any], prefix: str = "", is_last: bool = True) -> None:
    local = node["local_metrics"]
    agg = node["aggregate_metrics"]
    label = node.get("role") or node.get("type_name") or node["conversation_id"][:8]
    model = f" [{node['model']}]" if node.get("model") else ""
    branch = "" if node["depth"] == 0 else ("└── " if is_last else "├── ")
    short_id = node["conversation_id"][:8]
    err = f"  [ERR: {node['error']}]" if node.get("error") else ""

    if node["children"]:
        print(
            f"{prefix}{branch}{label}{model} ({short_id}) | "
            f"solo {fmt_num(local['total_tokens'])} (${local['cost_usd']:.4f}) | "
            f"subtree {fmt_num(agg['tree_total_tokens'])} (${agg['tree_cost_usd']:.4f}, "
            f"+{agg['total_subagents']} sub) | "
            f"cache {agg['tree_cache_hit_rate']:.1f}% | {local['duration_formatted']}{err}"
        )
    else:
        print(
            f"{prefix}{branch}{label}{model} ({short_id}) | "
            f"{fmt_num(local['total_tokens'])} tok (${local['cost_usd']:.4f}) | "
            f"cache {local['cache_hit_rate']:.1f}% | {local['duration_formatted']}{err}"
        )

    child_prefix = "" if node["depth"] == 0 else prefix + ("    " if is_last else "│   ")
    children = node.get("children", [])
    for idx, child in enumerate(children):
        print_tree(child, child_prefix, idx == len(children) - 1)


def print_roles(tree: dict[str, Any]) -> None:
    roles = tree["aggregate_metrics"]["subagents_by_role"]
    if not roles:
        print("No subagents invoked in this session.")
        return

    print("Subagent breakdown by role (subtree rollup):")
    ordered = sorted(roles.items(), key=lambda item: item[1]["total_tokens"], reverse=True)
    for role, data in ordered:
        denom = data["input_tokens"] + data["cache_read_tokens"]
        hit = (data["cache_read_tokens"] / denom * 100.0) if denom > 0 else 0.0
        print(
            f"  {role:<28} count={data['count']:<3} "
            f"total={fmt_num(data['total_tokens']):>12} "
            f"cache={hit:>5.1f}%  cost=${data['cost_usd']:.4f}"
        )


def print_timeline(tree: dict[str, Any], limit_turns: int) -> None:
    steps = tree.get("steps", [])[:limit_turns]
    if not steps:
        print("No token-bearing steps found.")
        return
    print(f"Turn timeline (first {len(steps)} steps of {tree['conversation_id'][:8]}):")
    for step in steps:
        inp = step["input_tokens"]
        cache = step["cache_read_tokens"]
        out = step["output_tokens"]
        denom = inp + cache
        hit = (cache / denom * 100.0) if denom > 0 else 0.0
        tools = ",".join(step["tools"][:4]) or "-"
        ts = (step.get("created_at") or "")[11:19]
        print(
            f"  #{str(step.get('step_index', '?')):>3} {ts}  "
            f"in={inp:>7} cache={cache:>8} out={out:>6} hit={hit:>5.1f}%  tools={tools}"
        )


def save_report(tree: dict[str, Any], out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    start = (tree.get("start_time") or "unknown").replace(":", "-").replace("T", "_")[:16]
    short_id = tree["conversation_id"][:8]
    out_path = out_dir / f"token_analysis_{start}_{short_id}.json"
    out_path.write_text(json.dumps(strip_heavy_fields(tree), indent=2), encoding="utf-8")
    return out_path


def build_parser() -> argparse.ArgumentParser:
    epilog = """\
Examples:
  python3 .agents/skills/agent-token-analytics/scripts/analyze_tokens.py --latest
  python3 .agents/skills/agent-token-analytics/scripts/analyze_tokens.py --latest --tree
  python3 .agents/skills/agent-token-analytics/scripts/analyze_tokens.py --conv <UUID> --roles
  python3 .agents/skills/agent-token-analytics/scripts/analyze_tokens.py --conv <UUID> --timeline --limit-turns 25
  python3 .agents/skills/agent-token-analytics/scripts/analyze_tokens.py --search-role researcher
  python3 .agents/skills/agent-token-analytics/scripts/analyze_tokens.py --latest --save
"""
    parser = argparse.ArgumentParser(
        description="Profile token usage, cache hit rate, cost, and latency across Antigravity agent trees.",
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--latest", action="store_true", help="Analyze the most recently modified conversation.")
    target.add_argument("--conv", help="Conversation UUID or path to transcript.jsonl.")
    target.add_argument("--search-role", help="Search past conversations by subagent role or type.")

    parser.add_argument("--brain-dir", default=DEFAULT_BRAIN_DIR, help="Antigravity brain directory.")
    parser.add_argument("--cost-model", choices=("flash_lite", "flash", "pro"), help="Fallback pricing tier.")
    parser.add_argument("--tree", action="store_true", help="Display recursive coordinator/subagent tree.")
    parser.add_argument("--roles", action="store_true", help="Show metrics aggregated by subagent role.")
    parser.add_argument("--timeline", action="store_true", help="Show turn-by-turn token and cache diagnostics.")
    parser.add_argument("--limit-turns", type=int, default=30, help="Max steps for --timeline (default: 30).")
    parser.add_argument("--json", action="store_true", help="Output full metrics payload as JSON.")
    parser.add_argument("--save", action="store_true", help="Save JSON report to --out-dir.")
    parser.add_argument(
        "--out-dir",
        default="project/data/token_analytics",
        help="Output directory for --save (default: project/data/token_analytics).",
    )
    parser.add_argument("--limit", type=int, default=15, help="Max results for --search-role (default: 15).")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.search_role:
        matches = search_conversations_by_role(args.search_role, brain_dir=args.brain_dir, limit=args.limit)
        if args.json:
            print(json.dumps(matches, indent=2))
            return 0
        if not matches:
            print(f"No conversations found matching role/type: {args.search_role}")
            return 0
        for row in matches:
            roles = ", ".join(row["roles"] or row["types"])
            print(
                f"{row['conversation_id']}  {row['modified_at']}  "
                f"steps={row['steps']}  billable={fmt_num(row['billable_tokens'])}  roles=[{roles}]"
            )
        return 0

    conv_id = get_latest_conversation(args.brain_dir) if args.latest else args.conv
    if not conv_id:
        print(
            f"Error: no transcripts found in {args.brain_dir}\n"
            "  Example: analyze_tokens.py --conv /path/to/transcript.jsonl",
            file=sys.stderr,
        )
        return 2

    tree = parse_agent_tree(conv_id, brain_dir=args.brain_dir)
    if tree.get("error"):
        print(f"Error: {tree['error']}", file=sys.stderr)
        return 2

    aggregate_tree_profile(tree, cost_model=args.cost_model)

    if args.save:
        saved = save_report(tree, Path(args.out_dir))
        if not args.json:
            print(f"Saved report: {saved}\n")

    if args.json:
        print(json.dumps(strip_heavy_fields(tree), indent=2))
        return 0

    print_summary(tree)
    if args.tree:
        print("\nAgent hierarchy:")
        print_tree(tree)
    if args.roles:
        print("")
        print_roles(tree)
    if args.timeline:
        print("")
        print_timeline(tree, args.limit_turns)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
