"""On-disk contract for normalized model rounds and tool calls."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

from artifact_io import load_json, read_jsonl


SCHEMA_VERSION = "trajectory-events/1"
PACKED_NAME = "trajectory-events.jsonl"
MANIFEST_NAME = "manifest.json"


def packed_layout(directory: Path) -> bool:
    packed = (directory / PACKED_NAME).is_file()
    if packed and (directory / MANIFEST_NAME).is_file():
        raise ValueError(f"mixed normalized event layouts under {directory}")
    return packed


def load_normalized(source: Path) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    def validate(manifest: Any) -> dict[str, Any]:
        if not isinstance(manifest, dict) or manifest.get("schema_version") != SCHEMA_VERSION:
            raise ValueError(f"expected {SCHEMA_VERSION} normalized events under {source}")
        return manifest

    if not packed_layout(source):
        manifest = validate(load_json(source / MANIFEST_NAME))
        return manifest, list(read_jsonl(source / "rounds.jsonl")), list(read_jsonl(source / "tool-calls.jsonl"))

    manifest = None
    rounds, calls = [], []
    for record in read_jsonl(source / PACKED_NAME):
        kind = record.pop("record_type", None)
        if kind == "manifest":
            if manifest is not None:
                raise ValueError(f"duplicate normalized manifest under {source}")
            manifest = validate(record.get("data"))
        elif kind == "round":
            rounds.append(record)
        elif kind == "tool_call":
            calls.append(record)
    return validate(manifest), rounds, calls


def pack_events(
    manifest: dict[str, Any],
    trials: Iterable[dict[str, Any]],
    rounds: Iterable[dict[str, Any]],
    calls: Iterable[dict[str, Any]],
) -> Iterator[dict[str, Any]]:
    yield {"record_type": "manifest", "data": manifest}
    for kind, rows in (("trial", trials), ("round", rounds), ("tool_call", calls)):
        for row in rows:
            yield {**row, "record_type": kind}
