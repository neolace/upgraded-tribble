from __future__ import annotations

import sys

from factory.evidence import append_evidence
from factory.gitcmd import Git
from factory.machine import require_advance, require_spec_approval
from factory.model import BASE_BRANCH, ISOLATE, TOOL_NAME, Context, FactoryError
from factory.specify import TOOL_VERSION
from factory.store import load_state, relative, run_dir, save_state


def isolate(ctx: Context, run_id: str):
    state = load_state(ctx, run_id)
    require_advance(state.station, ISOLATE)
    spec_hash = require_spec_approval(ctx, state)
    branch = f"factory/{state.id}"
    existing = ctx.runner.run(
        ["git", "rev-parse", "--verify", "--quiet", branch],
        cwd=ctx.root,
    )
    if existing.returncode == 0:
        raise FactoryError(f"Branch {branch} already exists.")
    worktree = ctx.root / ".factory" / "worktrees" / state.id
    if worktree.exists():
        raise FactoryError(f"Worktree already exists: {worktree}")
    git = Git(ctx.runner)
    git.run(
        ["git", "worktree", "add", "-b", branch, str(worktree), BASE_BRANCH],
        cwd=ctx.root,
    )
    base = git.text(["git", "rev-parse", "HEAD"], cwd=worktree)
    state.station = ISOLATE
    state.base_commit = base
    state.worktree = relative(ctx.root, worktree)
    state.branch = branch
    append_evidence(
        run_dir(ctx, run_id),
        station=ISOLATE,
        at=ctx.clock(),
        outcome="pass",
        tool=TOOL_NAME,
        tool_version=TOOL_VERSION,
        input_hash=spec_hash,
        output_hash=base,
        detail={
            "python": sys.version.split()[0],
            "worktree": state.worktree,
        },
    )
    save_state(ctx, state)
    return state
