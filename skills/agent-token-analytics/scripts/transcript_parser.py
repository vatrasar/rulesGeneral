"""Transcript parser for Antigravity agent sessions and subagent hierarchies."""

from __future__ import annotations

import glob
import json
import os
import re
from datetime import datetime
from typing import Any

DEFAULT_BRAIN_DIR = os.path.expanduser("~/.gemini/antigravity/brain")

_UUID_PATTERNS = (
    re.compile(r'["\']conversationId["\']\s*:\s*["\']([a-f0-9\-]{36})["\']', re.IGNORECASE),
    re.compile(r'conversationId["\':\s=]+([a-f0-9\-]{36})', re.IGNORECASE),
    re.compile(r'["\']subagentId["\']\s*:\s*["\']([a-f0-9\-]{36})["\']', re.IGNORECASE),
    re.compile(r'["\']recipient["\']\s*:\s*["\']([a-f0-9\-]{36})["\']', re.IGNORECASE),
    re.compile(r"\b([a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12})\b", re.IGNORECASE),
)

_WORKFLOW_AGENT_RE = re.compile(
    r"^\s*-\s*\[agent:([^\]]+)\]\s+(.+?):\s+(?:done|failed|error|running|cancelled)[^\(\n]*"
    r"\(([a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12})\)",
    re.IGNORECASE | re.MULTILINE,
)

_WORKFLOW_LOG_URI_RE = re.compile(
    r'file://([^\s"\'<>]+(?:/tasks/task-\d+\.log|/steps/\d+/output\.txt))'
)


def resolve_conversation_path(
    conv_id_or_path: str,
    brain_dir: str = DEFAULT_BRAIN_DIR,
) -> str | None:
    """Resolve a conversation UUID or file/directory path to transcript.jsonl."""
    if not conv_id_or_path:
        return None
    if os.path.isfile(conv_id_or_path):
        return conv_id_or_path
    if os.path.isdir(conv_id_or_path):
        for rel in (os.path.join(".system_generated", "logs", "transcript.jsonl"), "transcript.jsonl"):
            candidate = os.path.join(conv_id_or_path, rel)
            if os.path.isfile(candidate):
                return candidate
    clean_id = conv_id_or_path.strip().strip("'\"")
    candidate = os.path.join(brain_dir, clean_id, ".system_generated", "logs", "transcript.jsonl")
    return candidate if os.path.isfile(candidate) else None


def get_latest_conversation(brain_dir: str = DEFAULT_BRAIN_DIR) -> str | None:
    """Return the UUID of the most recently modified conversation transcript."""
    pattern = os.path.join(brain_dir, "*", ".system_generated", "logs", "transcript.jsonl")
    files = glob.glob(pattern)
    if not files:
        return None
    latest = max(files, key=os.path.getmtime)
    parts = latest.split(os.sep)
    try:
        return parts[parts.index(".system_generated") - 1]
    except (ValueError, IndexError):
        return None


def _parse_args(raw_args: Any) -> dict[str, Any]:
    if isinstance(raw_args, dict):
        return raw_args
    if isinstance(raw_args, str):
        try:
            parsed = json.loads(raw_args)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            return {}
    return {}


def parse_raw_transcript(transcript_path: str) -> list[dict[str, Any]]:
    """Load JSONL steps from a transcript file, skipping malformed lines."""
    steps: list[dict[str, Any]] = []
    if not os.path.isfile(transcript_path):
        return steps
    with open(transcript_path, "r", encoding="utf-8", errors="ignore") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                steps.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return steps


def search_conversations_by_role(
    role_query: str,
    brain_dir: str = DEFAULT_BRAIN_DIR,
    limit: int = 15,
) -> list[dict[str, Any]]:
    """Find conversations that invoked a subagent matching role_query."""
    pattern = os.path.join(brain_dir, "*", ".system_generated", "logs", "transcript.jsonl")
    files = sorted(glob.glob(pattern), key=os.path.getmtime, reverse=True)
    results: list[dict[str, Any]] = []
    q_lower = role_query.lower()

    for fpath in files:
        parts = fpath.split(os.sep)
        try:
            conv_id = parts[parts.index(".system_generated") - 1]
        except (ValueError, IndexError):
            continue

        matched_roles: set[str] = set()
        matched_types: set[str] = set()
        total_tokens = 0
        step_count = 0

        try:
            with open(fpath, "r", encoding="utf-8", errors="ignore") as handle:
                for line in handle:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        step = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    step_count += 1
                    total_tokens += (step.get("input_tokens", 0) or 0) + (step.get("output_tokens", 0) or 0)
                    for tc in step.get("tool_calls", []):
                        if tc.get("name") != "invoke_subagent":
                            continue
                        args = _parse_args(tc.get("args"))
                        role = str(args.get("Role", "")).strip("\"'")
                        type_name = str(args.get("TypeName", "")).strip("\"'")
                        if q_lower in role.lower() or q_lower in type_name.lower():
                            if role:
                                matched_roles.add(role)
                            if type_name:
                                matched_types.add(type_name)
        except OSError:
            continue

        if matched_roles or matched_types:
            results.append({
                "conversation_id": conv_id,
                "roles": sorted(matched_roles),
                "types": sorted(matched_types),
                "steps": step_count,
                "billable_tokens": total_tokens,
                "modified_at": datetime.fromtimestamp(os.path.getmtime(fpath)).isoformat(timespec="seconds"),
            })
            if len(results) >= limit:
                break

    return results


def _extract_workflow_conversations(steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    has_workflow = any(
        tc.get("name") == "run_workflow"
        for s in steps
        for tc in s.get("tool_calls", [])
    )
    invocations: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    read_files: set[str] = set()

    for i, step in enumerate(steps):
        content = str(step.get("content", ""))
        if not has_workflow and "[agent:" not in content:
            continue

        texts: list[str] = []
        if "[agent:" in content:
            texts.append(content)

        if has_workflow:
            for path in _WORKFLOW_LOG_URI_RE.findall(content):
                if path in read_files or not os.path.isfile(path):
                    continue
                read_files.add(path)
                try:
                    with open(path, "r", encoding="utf-8", errors="ignore") as handle:
                        texts.append(handle.read())
                except OSError:
                    continue

        step_idx = step.get("step_index", i)
        created_at = step.get("created_at")
        for blob in texts:
            for type_name, role, cid in _WORKFLOW_AGENT_RE.findall(blob):
                cid_low = cid.lower()
                if cid_low in seen_ids:
                    continue
                seen_ids.add(cid_low)
                invocations.append({
                    "step_index": step_idx,
                    "role": role.strip(),
                    "type_name": type_name.strip(),
                    "model": "",
                    "conversation_id": cid,
                    "created_at": created_at,
                })

    return invocations


def extract_subagent_conversations(steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Extract invoke_subagent and run_workflow child conversations from transcript steps."""
    invocations: list[dict[str, Any]] = []

    for i, step in enumerate(steps):
        sub_calls = [tc for tc in step.get("tool_calls", []) if tc.get("name") == "invoke_subagent"]
        if not sub_calls:
            continue

        matched_ids: list[str] = []
        for nxt in steps[i + 1:min(i + 30, len(steps))]:
            if nxt.get("type") == "PLANNER_RESPONSE" and nxt.get("source") == "MODEL" and nxt.get("tool_calls"):
                break
            content = str(nxt.get("content", ""))
            for pat in _UUID_PATTERNS:
                match = pat.search(content)
                if match:
                    matched_ids.append(match.group(1))
                    break
            if len(matched_ids) >= len(sub_calls):
                break

        for k, tc in enumerate(sub_calls):
            args = _parse_args(tc.get("args"))
            invocations.append({
                "step_index": step.get("step_index", i),
                "role": str(args.get("Role", "")).strip("\"'"),
                "type_name": str(args.get("TypeName", "")).strip("\"'"),
                "model": str(args.get("Model", "")).strip("\"'"),
                "conversation_id": matched_ids[k] if k < len(matched_ids) else None,
                "created_at": step.get("created_at"),
            })

    seen_ids = {inv["conversation_id"].lower() for inv in invocations if inv.get("conversation_id")}
    for wf in _extract_workflow_conversations(steps):
        cid = (wf.get("conversation_id") or "").lower()
        if cid and cid not in seen_ids:
            seen_ids.add(cid)
            invocations.append(wf)

    return invocations


def parse_agent_tree(
    conv_id: str,
    brain_dir: str = DEFAULT_BRAIN_DIR,
    visited_ids: set[str] | None = None,
    depth: int = 0,
) -> dict[str, Any]:
    """Recursively parse an agent conversation and all child subagents into a tree."""
    if visited_ids is None:
        visited_ids = set()

    node: dict[str, Any] = {
        "conversation_id": conv_id,
        "depth": depth,
        "role": "coordinator" if depth == 0 else "",
        "type_name": "",
        "model": "",
        "steps_count": 0,
        "input_tokens": 0,
        "cache_read_tokens": 0,
        "output_tokens": 0,
        "start_time": None,
        "end_time": None,
        "tool_counts": {},
        "commands": [],
        "steps": [],
        "children": [],
        "error": None,
    }

    if conv_id in visited_ids:
        node["error"] = "Circular reference detected"
        return node
    visited_ids.add(conv_id)

    transcript_path = resolve_conversation_path(conv_id, brain_dir)
    if not transcript_path:
        node["error"] = f"Transcript not found for {conv_id}"
        return node

    steps = parse_raw_transcript(transcript_path)
    node["steps_count"] = len(steps)
    if not steps:
        return node

    node["start_time"] = steps[0].get("created_at")
    node["end_time"] = steps[-1].get("created_at")

    total_in = 0
    total_cache = 0
    total_out = 0
    tool_counts: dict[str, int] = {}
    commands: list[str] = []

    for step in steps:
        inp = step.get("input_tokens", 0) or 0
        cache = step.get("cache_read_tokens", 0) or 0
        out = step.get("output_tokens", 0) or 0
        total_in += inp
        total_cache += cache
        total_out += out

        tool_names: list[str] = []
        for tc in step.get("tool_calls", []):
            name = tc.get("name", "unknown")
            tool_counts[name] = tool_counts.get(name, 0) + 1
            tool_names.append(name)
            if name == "run_command":
                cmd = _parse_args(tc.get("args")).get("CommandLine")
                if cmd:
                    commands.append(str(cmd))

        if inp > 0 or out > 0 or cache > 0 or tool_names:
            node["steps"].append({
                "step_index": step.get("step_index"),
                "type": step.get("type"),
                "created_at": step.get("created_at"),
                "input_tokens": inp,
                "cache_read_tokens": cache,
                "output_tokens": out,
                "tools": tool_names,
            })

    node["input_tokens"] = total_in
    node["cache_read_tokens"] = total_cache
    node["output_tokens"] = total_out
    node["tool_counts"] = tool_counts
    node["commands"] = commands

    for inv in extract_subagent_conversations(steps):
        child_id = inv.get("conversation_id")
        if not child_id:
            continue
        child_tree = parse_agent_tree(
            conv_id=child_id,
            brain_dir=brain_dir,
            visited_ids=visited_ids,
            depth=depth + 1,
        )
        child_tree["role"] = inv.get("role") or child_tree["role"]
        child_tree["type_name"] = inv.get("type_name") or ""
        child_tree["model"] = inv.get("model") or ""
        child_tree["invoked_at_step"] = inv.get("step_index")
        node["children"].append(child_tree)

    return node
