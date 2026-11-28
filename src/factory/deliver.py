from __future__ import annotations

import shutil

from factory.evidence import append_evidence, evidence_hash, read_evidence, sha256_file
from factory.machine import require_advance, require_review_approval
from factory.model import DELIVER, TOOL_NAME, Context, FactoryError
from factory.specify import TOOL_VERSION
from factory.store import load_state, read_json, relative, run_dir, save_state, write_json


def _current_path(ctx: Context):
    return ctx.root / "releases" / "current.json"


def read_current(ctx: Context) -> dict[str, object] | None:
    return read_json(_current_path(ctx))


def deliver(ctx: Context, run_id: str):
    state = load_state(ctx, run_id)
    require_advance(state.station, DELIVER)
    if not state.artifact_path or not state.artifact_digest or not state.version:
        raise FactoryError(f"Run {run_id} has no verified artifact.")
    directory = run_dir(ctx, run_id)
    require_review_approval(state, evidence_hash(directory))
    artifact = ctx.root / state.artifact_path
    digest = sha256_file(artifact)
    if digest != state.artifact_digest:
        raise FactoryError("Artifact digest does not match the validate record.")
    passed = [
        row
        for row in read_evidence(directory)
        if row.get("station") == "validate" and row.get("outcome") == "pass"
    ]
    if not passed or passed[-1].get("output_hash") != digest:
        raise FactoryError("Artifact digest does not match the validate record.")
    destination_dir = ctx.root / "releases" / state.version / state.id
    destination_dir.mkdir(parents=True, exist_ok=True)
    destination = destination_dir / artifact.name
    shutil.copy2(artifact, destination)
    bom = directory / "bom.json"
    if bom.is_file():
        shutil.copy2(bom, destination_dir / "bom.json")
    previous = read_current(ctx)
    pointer = {
        "artifact": relative(ctx.root, destination),
        "digest": digest,
        "previous": previous,
        "run_id": state.id,
        "version": state.version,
    }
    write_json(_current_path(ctx), pointer)
    state.station = DELIVER
    append_evidence(
        directory,
        station=DELIVER,
        at=ctx.clock(),
        outcome="pass",
        tool=TOOL_NAME,
        tool_version=TOOL_VERSION,
        input_hash=digest,
        output_hash=digest,
        detail={"pointer": "releases/current.json"},
    )
    save_state(ctx, state)
    return state


def rollback(ctx: Context):
    current = read_current(ctx)
    if current is None:
        raise FactoryError("No release pointer to roll back.")
    previous = current.get("previous")
    if not isinstance(previous, dict):
        raise FactoryError("No previous release to restore.")
    run_id = current.get("run_id")
    if not isinstance(run_id, str):
        raise FactoryError("Release pointer has no run id.")
    directory = run_dir(ctx, run_id)
    restored = previous.get("run_id")
    append_evidence(
        directory,
        station=DELIVER,
        at=ctx.clock(),
        outcome="pass",
        tool="rollback",
        tool_version=TOOL_VERSION,
        input_hash=str(current.get("digest") or ""),
        output_hash=str(previous.get("digest") or ""),
        detail={"restored_run": restored},
    )
    write_json(_current_path(ctx), previous)
    return previous
