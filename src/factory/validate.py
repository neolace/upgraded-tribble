from __future__ import annotations

import json
import os
import sys

from factory.artifact import bill_of_materials, build_zip, project_version
from factory.evidence import append_evidence, sha256_text
from factory.gitcmd import Git
from factory.machine import require_advance
from factory.model import BUILD, TOOL_NAME, VALIDATE, Context, FactoryError
from factory.policy import check_change
from factory.specify import TOOL_VERSION
from factory.store import load_state, relative, run_dir, save_state, write_json


def _fail(ctx: Context, state, tool: str, detail: dict[str, object]) -> None:
    append_evidence(
        run_dir(ctx, state.id),
        station=VALIDATE,
        at=ctx.clock(),
        outcome="fail",
        tool=tool,
        tool_version=TOOL_VERSION,
        input_hash=state.diff_hash or "",
        output_hash="",
        detail=detail,
    )
    save_state(ctx, state)


def validate(ctx: Context, run_id: str):
    state = load_state(ctx, run_id)
    require_advance(state.station, VALIDATE)
    if state.station != BUILD:
        raise FactoryError(f"Run {run_id} is not ready to validate.")
    if not state.worktree:
        raise FactoryError(f"Run {run_id} has no worktree.")
    worktree = ctx.root / state.worktree
    git = Git(ctx.runner)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(worktree / "src")
    env.pop("PYTEST_ADDOPTS", None)
    pytest = ctx.runner.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "--rootdir",
            str(worktree),
            "--confcutdir",
            str(worktree),
            "-q",
            "tests",
        ],
        cwd=worktree,
        env=env,
    )
    if pytest.returncode != 0:
        tail = (pytest.stdout + pytest.stderr)[-2000:]
        _fail(
            ctx,
            state,
            "pytest",
            {"returncode": pytest.returncode, "tail": tail},
        )
        raise FactoryError("Validate failed at pytest. The run stays at build.")
    status = git.text(
        ["git", "-C", str(worktree), "status", "--porcelain=v1", "--ignored"],
    )
    diff = git.text(["git", "-C", str(worktree), "diff", "HEAD"])
    violations = check_change(status, diff, worktree / "src" / "factory")
    if violations:
        _fail(ctx, state, "policy", {"violations": violations})
        raise FactoryError("Validate failed at the policy gate. The run stays at build.")
    version = project_version(worktree)
    short = git.text(["git", "rev-parse", "--short", "HEAD"], cwd=worktree)
    directory = run_dir(ctx, run_id)
    artifact = directory / f"factory-{version}+{short}.zip"
    digest = build_zip(worktree, artifact)
    bom = bill_of_materials(worktree, sys.version.split()[0])
    bom_path = directory / "bom.json"
    write_json(bom_path, bom)
    bom_hash = sha256_text(json.dumps(bom, sort_keys=True, separators=(",", ":")))
    state.station = VALIDATE
    state.artifact_path = relative(ctx.root, artifact)
    state.artifact_digest = digest
    state.bom_hash = bom_hash
    state.version = version
    append_evidence(
        directory,
        station=VALIDATE,
        at=ctx.clock(),
        outcome="pass",
        tool=TOOL_NAME,
        tool_version=TOOL_VERSION,
        input_hash=state.diff_hash or "",
        output_hash=digest,
        detail={"bom_hash": bom_hash, "pytest": 0, "policy": 0},
    )
    save_state(ctx, state)
    return state
