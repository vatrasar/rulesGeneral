"""Token usage, cost estimation, duration, velocity, and subtree aggregation."""

from __future__ import annotations

from datetime import datetime
from typing import Any

# Default pricing tiers in USD per 1M tokens (configurable via CLI or edits).
DEFAULT_PRICING: dict[str, dict[str, float]] = {
    "flash_lite": {"input_per_m": 0.0375, "cache_per_m": 0.01, "output_per_m": 0.15},
    "flash": {"input_per_m": 0.075, "cache_per_m": 0.01875, "output_per_m": 0.30},
    "pro": {"input_per_m": 1.25, "cache_per_m": 0.3125, "output_per_m": 5.00},
    "default": {"input_per_m": 0.075, "cache_per_m": 0.01875, "output_per_m": 0.30},
}


def parse_iso_datetime(dt_str: str | None) -> datetime | None:
    if not dt_str:
        return None
    try:
        return datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
    except ValueError:
        return None


def calculate_cost(
    input_tokens: int,
    cache_tokens: int,
    output_tokens: int,
    model_name: str | None = None,
) -> float:
    """Estimate USD cost for token counts using model-tier pricing."""
    pricing = DEFAULT_PRICING["default"]
    if model_name:
        m_lower = model_name.lower()
        if "lite" in m_lower:
            pricing = DEFAULT_PRICING["flash_lite"]
        elif "pro" in m_lower:
            pricing = DEFAULT_PRICING["pro"]
        elif "flash" in m_lower:
            pricing = DEFAULT_PRICING["flash"]

    return (
        (input_tokens / 1_000_000.0) * pricing["input_per_m"]
        + (cache_tokens / 1_000_000.0) * pricing["cache_per_m"]
        + (output_tokens / 1_000_000.0) * pricing["output_per_m"]
    )


def calculate_duration_seconds(start_str: str | None, end_str: str | None) -> float:
    start_dt = parse_iso_datetime(start_str)
    end_dt = parse_iso_datetime(end_str)
    if start_dt and end_dt:
        return max(0.0, (end_dt - start_dt).total_seconds())
    return 0.0


def format_duration(seconds: float) -> str:
    if seconds <= 0:
        return "0s"
    minutes = int(seconds // 60)
    secs = int(seconds % 60)
    if minutes > 0:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


def compute_node_metrics(
    node: dict[str, Any],
    cost_model: str | None = None,
) -> dict[str, Any]:
    """Compute solo metrics for a single agent node (excluding descendants)."""
    inp = node.get("input_tokens", 0)
    cache = node.get("cache_read_tokens", 0)
    out = node.get("output_tokens", 0)
    billable = inp + out
    total = inp + cache + out
    denom = inp + cache
    cache_hit_rate = (cache / denom * 100.0) if denom > 0 else 0.0
    model = node.get("model") or cost_model or "flash"
    cost = calculate_cost(inp, cache, out, model)
    duration = calculate_duration_seconds(node.get("start_time"), node.get("end_time"))

    return {
        "input_tokens": inp,
        "cache_read_tokens": cache,
        "output_tokens": out,
        "billable_tokens": billable,
        "total_tokens": total,
        "cache_hit_rate": round(cache_hit_rate, 2),
        "cost_usd": round(cost, 4),
        "duration_seconds": round(duration, 1),
        "duration_formatted": format_duration(duration),
        "steps_count": node.get("steps_count", 0),
        "tool_counts": dict(node.get("tool_counts", {})),
    }


def compute_velocity_profile(
    tree: dict[str, Any],
    surge_threshold: int = 2_000_000,
) -> dict[str, Any]:
    """Compute minute-by-minute token velocity and concurrency peaks."""
    all_steps: list[tuple[str, dict[str, Any]]] = []

    def _collect(node: dict[str, Any]) -> None:
        cid = str(node.get("conversation_id", "root"))[:8]
        for step in node.get("steps", []):
            all_steps.append((cid, step))
        for child in node.get("children", []):
            _collect(child)

    _collect(tree)
    buckets: dict[str, dict[str, Any]] = {}
    for cid, step in all_steps:
        created = step.get("created_at")
        if not created or len(created) < 16:
            continue
        min_key = created[:16].replace("T", " ")
        bucket = buckets.setdefault(
            min_key,
            {
                "minute": min_key,
                "agents": set(),
                "input_tokens": 0,
                "cache_read_tokens": 0,
                "output_tokens": 0,
                "total_processed": 0,
                "billable_tokens": 0,
            },
        )
        inp = step.get("input_tokens", 0) or 0
        cache = step.get("cache_read_tokens", 0) or 0
        out = step.get("output_tokens", 0) or 0
        bucket["agents"].add(cid)
        bucket["input_tokens"] += inp
        bucket["cache_read_tokens"] += cache
        bucket["output_tokens"] += out
        bucket["total_processed"] += inp + cache + out
        bucket["billable_tokens"] += inp + out

    if not buckets:
        return {
            "peak_minute": None,
            "peak_tokens_per_min": 0,
            "peak_active_agents": 0,
            "avg_tokens_per_min": 0,
            "surge_detected": False,
            "surge_factor": 1.0,
            "minute_buckets": [],
        }

    timeline = [
        {
            "minute": m,
            "active_agents": len(b["agents"]),
            "input_tokens": b["input_tokens"],
            "cache_read_tokens": b["cache_read_tokens"],
            "output_tokens": b["output_tokens"],
            "total_processed": b["total_processed"],
            "billable_tokens": b["billable_tokens"],
        }
        for m, b in sorted(buckets.items())
    ]

    peak = max(timeline, key=lambda x: x["total_processed"])
    avg_rate = sum(x["total_processed"] for x in timeline) / len(timeline)
    early = [x["total_processed"] for x in timeline[:3] if x["total_processed"] > 0]
    baseline = max(10_000, (sum(early) / len(early)) if early else avg_rate)
    surge_factor = peak["total_processed"] / baseline
    is_surge = peak["total_processed"] >= surge_threshold or (
        surge_factor >= 4.0 and peak["total_processed"] >= 500_000
    )

    return {
        "peak_minute": peak["minute"],
        "peak_tokens_per_min": peak["total_processed"],
        "peak_active_agents": peak["active_agents"],
        "avg_tokens_per_min": int(avg_rate),
        "surge_detected": is_surge,
        "surge_factor": round(surge_factor, 1),
        "minute_buckets": timeline,
    }


def aggregate_tree_profile(
    tree: dict[str, Any],
    cost_model: str | None = None,
) -> dict[str, Any]:
    """Recursively compute solo and subtree rollup metrics across an agent tree."""
    local = compute_node_metrics(tree, cost_model)
    tree["local_metrics"] = local

    tree_in = local["input_tokens"]
    tree_cache = local["cache_read_tokens"]
    tree_out = local["output_tokens"]
    tree_cost = local["cost_usd"]
    tree_active = local["duration_seconds"]
    subagent_count = 0
    all_commands = list(tree.get("commands", []))
    all_tool_counts = dict(local["tool_counts"])
    roles: dict[str, dict[str, Any]] = {}

    for child in tree.get("children", []):
        child_agg = aggregate_tree_profile(child, cost_model)
        subagent_count += 1 + child_agg["total_subagents"]
        tree_in += child_agg["tree_input_tokens"]
        tree_cache += child_agg["tree_cache_read_tokens"]
        tree_out += child_agg["tree_output_tokens"]
        tree_cost += child_agg["tree_cost_usd"]
        tree_active += child_agg["tree_active_duration_seconds"]
        all_commands.extend(child_agg["all_commands"])

        for tool, count in child_agg["all_tool_counts"].items():
            all_tool_counts[tool] = all_tool_counts.get(tool, 0) + count

        role = child.get("role") or child.get("type_name") or "unspecified"
        entry = roles.setdefault(
            role,
            {
                "count": 0,
                "input_tokens": 0,
                "cache_read_tokens": 0,
                "output_tokens": 0,
                "total_tokens": 0,
                "cost_usd": 0.0,
                "duration_seconds": 0.0,
            },
        )
        entry["count"] += 1
        entry["input_tokens"] += child_agg["tree_input_tokens"]
        entry["cache_read_tokens"] += child_agg["tree_cache_read_tokens"]
        entry["output_tokens"] += child_agg["tree_output_tokens"]
        entry["total_tokens"] += child_agg["tree_total_tokens"]
        entry["cost_usd"] = round(entry["cost_usd"] + child_agg["tree_cost_usd"], 4)
        entry["duration_seconds"] = round(entry["duration_seconds"] + child_agg["tree_active_duration_seconds"], 1)

    denom = tree_in + tree_cache
    cache_rate = (tree_cache / denom * 100.0) if denom > 0 else 0.0
    wall_clock = calculate_duration_seconds(tree.get("start_time"), tree.get("end_time"))
    speedup = round(tree_active / wall_clock, 2) if wall_clock > 0 else 1.0

    cmd_freq: dict[str, int] = {}
    for cmd in all_commands:
        first_line = cmd.strip().split("\n")[0]
        if len(first_line) > 80:
            first_line = first_line[:77] + "..."
        cmd_freq[first_line] = cmd_freq.get(first_line, 0) + 1
    top_commands = sorted(cmd_freq.items(), key=lambda item: item[1], reverse=True)[:10]

    aggregated = {
        "tree_input_tokens": tree_in,
        "tree_cache_read_tokens": tree_cache,
        "tree_output_tokens": tree_out,
        "tree_billable_tokens": tree_in + tree_out,
        "tree_total_tokens": tree_in + tree_cache + tree_out,
        "tree_cache_hit_rate": round(cache_rate, 2),
        "tree_cost_usd": round(tree_cost, 4),
        "tree_wall_clock_seconds": round(wall_clock, 1),
        "tree_wall_clock_formatted": format_duration(wall_clock),
        "tree_active_duration_seconds": round(tree_active, 1),
        "tree_active_duration_formatted": format_duration(tree_active),
        "concurrency_speedup": speedup,
        "total_subagents": subagent_count,
        "all_tool_counts": all_tool_counts,
        "all_commands": all_commands,
        "top_commands": top_commands,
        "subagents_by_role": roles,
        "velocity": compute_velocity_profile(tree),
    }
    tree["aggregate_metrics"] = aggregated
    return aggregated
