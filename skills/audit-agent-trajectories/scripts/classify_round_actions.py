#!/usr/bin/env python3
"""Classify normalized model rounds into mutually exclusive action categories."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence


sys.dont_write_bytecode = True
from artifact_io import write_json, write_jsonl
from trajectory_events import SCHEMA_VERSION as INPUT_SCHEMA_VERSION, load_normalized


SCRIPT_VERSION = "1.0.1"
SCHEMA_VERSION = "round-actions/1"
METHODOLOGY_VERSION = "2.10.1"
RULE_VERSION = "round-action-classification/1.0"


def classify(tags: set[str], has_calls: bool) -> str:
    if "verification" in tags:
        return "verification"
    if "editing" in tags:
        return "editing"
    if "exploration" in tags:
        return "exploration"
    return "other"


def classify_rows(
    rounds: Sequence[dict[str, Any]],
    calls: Sequence[dict[str, Any]],
) -> list[dict[str, Any]]:
    calls_by_round: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for call in calls:
        calls_by_round[str(call.get("round_key"))].append(call)
    output = []
    for request in rounds:
        key = str(request.get("round_key"))
        round_calls = calls_by_round.get(key, [])
        tags = {
            str(tag)
            for call in round_calls
            for tag in (call.get("operation_tags") or [])
        }
        action = classify(tags, bool(round_calls))
        output.append({
            **request,
            "methodology_version": METHODOLOGY_VERSION,
            "action_schema_version": SCHEMA_VERSION,
            "action_rule_version": RULE_VERSION,
            "action": action,
            "operation_tags": sorted(tags),
        })
    return output


def action_views(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    by_job: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_job[str(row.get("job"))].append(row)
    views: dict[str, Any] = {
        "methodology_version": METHODOLOGY_VERSION,
        "schema_version": SCHEMA_VERSION,
        "rule_version": RULE_VERSION,
        "classification_priority": [
            "verification", "editing", "exploration", "other",
        ],
        "definition": "matches BitFun diagnostics precedence: verification > editing > exploration > other",
        "jobs": {},
    }
    for job, job_rows in sorted(by_job.items()):
        total = len(job_rows)
        detailed = Counter(str(row.get("action")) for row in job_rows)
        views["jobs"][job] = {
            "rounds": total,
            "actions": dict(sorted(detailed.items())),
        }
    return views


def run(args: argparse.Namespace) -> dict[str, Any]:
    source = args.normalized.resolve()
    output = args.output.resolve()
    include_rounds = bool(getattr(args, "include_rounds", False))
    _, rounds, calls = load_normalized(source)
    rows = classify_rows(rounds, calls)
    views = action_views(rows)

    output.mkdir(parents=True, exist_ok=True)
    result_manifest = {
        "methodology_version": METHODOLOGY_VERSION,
        "schema_version": SCHEMA_VERSION,
        "script_version": SCRIPT_VERSION,
        "rule_version": RULE_VERSION,
        "input_schema_version": INPUT_SCHEMA_VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "input": str(source),
        "output": str(output),
        "round_count": len(rows),
        "include_rounds": include_rounds,
        "scope": "deterministic action classification; categories describe observable tool composition, not intent, quality, or root cause",
    }
    write_json(output / "round-actions.json", {"manifest": result_manifest, "summary": views})
    if include_rounds:
        write_jsonl(output / "classified-rounds.jsonl", rows)
    return {
        "methodology_version": METHODOLOGY_VERSION,
        "schema_version": SCHEMA_VERSION,
        "output": str(output),
        "rounds": len(rows),
        "jobs": len(views["jobs"]),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("normalized", type=Path, metavar="NORMALIZED_OUTPUT")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--include-rounds", action="store_true")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        result = run(args)
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
