from __future__ import annotations

from factory.evidence import append_evidence, sha256_text
from factory.gitcmd import Git
from factory.machine import require_advance
from factory.model import BUILD, TOOL_NAME, Context, FactoryError
from factory.policy import check_change
from factory.specify import TOOL_VERSION
from factory.store import load_state, run_dir, save_state


def _prompt(spec: str) -> str:
    return (
        "Implement the specification below in this worktree.\n"
        "Follow templates/factory-change/ARCHITECTURE.md.\n"
        "Change only this repository. Add or update tests for the change.\n"
        "Leave the worktree uncommitted. Leave runs and the evidence log alone.\n"
        "Leave the branch unpushed and unmerged.\n\n"
        f"{spec}"
    )


def build(ctx: Context, run_id: str):
    state = load_state(ctx, run_id)
    require_advance(state.station, BUILD)
    if not state.worktree:
        raise FactoryError(f"Run {run_id} has no worktree.")
    worktree = ctx.root / state.worktree
    spec = (run_dir(ctx, run_id) / "spec.md").read_text(encoding="utf-8")
    ctx.grok.build(_prompt(spec), worktree)
    git = Git(ctx.runner)
    status = git.text(
        ["git", "-C", str(worktree), "status", "--porcelain=v1", "--ignored"],
    )
    diff = git.text(["git", "-C", str(worktree), "diff", "HEAD"])
    violations = check_change(status, diff, worktree / "src" / "factory")
    reserved = [item for item in violations if item.startswith("path is reserved")]
    escaped = [
        item
        for item in violations
        if item.startswith("path escapes") or item.startswith("absolute path")
    ]
    if reserved or escaped:
        append_evidence(
            run_dir(ctx, run_id),
            station=BUILD,
            at=ctx.clock(),
            outcome="fail",
            tool=TOOL_NAME,
            tool_version=TOOL_VERSION,
            input_hash=state.spec_hash or "",
            output_hash=sha256_text(diff),
            detail={"violations": reserved + escaped},
        )
        raise FactoryError("Build touched controller paths or left the repo.")
    digest = sha256_text(status + "\n" + diff)
    state.station = BUILD
    state.diff_hash = digest
    append_evidence(
        run_dir(ctx, run_id),
        station=BUILD,
        at=ctx.clock(),
        outcome="pass",
        tool=TOOL_NAME,
        tool_version=TOOL_VERSION,
        input_hash=state.spec_hash or "",
        output_hash=digest,
        detail={"evidence_files": 0},
    )
    save_state(ctx, state)
    return state
