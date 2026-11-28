from __future__ import annotations

import hashlib
import json
from pathlib import Path

from factory.model import FactoryError


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def evidence_path(run_dir: Path) -> Path:
    return run_dir / "evidence.jsonl"


def append_evidence(
    run_dir: Path,
    *,
    station: str,
    at: str,
    outcome: str,
    tool: str,
    tool_version: str,
    input_hash: str,
    output_hash: str,
    detail: dict[str, object] | None = None,
) -> dict[str, object]:
    record: dict[str, object] = {
        "at": at,
        "environment": None,
        "input_hash": input_hash,
        "outcome": outcome,
        "output_hash": output_hash,
        "signature": None,
        "station": station,
        "tool": tool,
        "tool_version": tool_version,
    }
    if detail is not None:
        record["detail"] = detail
    path = evidence_path(run_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n"
    with path.open("ab") as handle:
        handle.write(line.encode("utf-8"))
    return record


def read_evidence(run_dir: Path) -> list[dict[str, object]]:
    path = evidence_path(run_dir)
    if not path.exists():
        return []
    rows: list[dict[str, object]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def evidence_hash(run_dir: Path) -> str:
    path = evidence_path(run_dir)
    if not path.exists():
        raise FactoryError("Evidence log is missing.")
    return sha256_file(path)


def last_outcome(run_dir: Path) -> str:
    rows = read_evidence(run_dir)
    if not rows:
        return "-"
    outcome = rows[-1].get("outcome")
    return str(outcome) if outcome is not None else "-"
