from __future__ import annotations

from factory.evidence import append_evidence, evidence_hash, sha256_text
from factory.gitcmd import Git
from factory.machine import require_advance
from factory.model import BASE_BRANCH, REVIEW, Context, FactoryError
from factory.specify import TOOL_VERSION
from factory.store import load_state, run_dir, save_state, write_json, write_text


def review(ctx: Context, run_id: str):
    state = load_state(ctx, run_id)
    require_advance(state.station, REVIEW)
    if not state.worktree or not state.branch:
        raise FactoryError(f"Run {run_id} has no branch to review.")
    if not state.artifact_digest:
        raise FactoryError(f"Run {run_id} has no verified artifact.")
    worktree = ctx.root / state.worktree
    directory = run_dir(ctx, run_id)
    spec = (directory / "spec.md").read_text(encoding="utf-8")
    write_text(worktree / "docs" / "specs" / f"{state.id}.md", spec)
    git = Git(ctx.runner)
    git.run(["git", "-C", str(worktree), "add", "-A"])
    git.run(["git", "-C", str(worktree), "commit", "-m", state.title])
    git.run(
        ["git", "-C", str(worktree), "push", "-u", "origin", state.branch],
    )
    evidence = (directory / "evidence.jsonl").read_text(encoding="utf-8")
    body = (
        f"# {state.title}\n\n"
        f"{spec}\n"
        f"## Evidence\n\n```\n{evidence}```\n\n"
        f"Artifact digest: {state.artifact_digest}\n"
        f"Bill of materials: {state.bom_hash}\n"
    )
    body_path = directory / "pr-body.md"
    write_text(body_path, body)
    created = git.run(
        [
            "gh",
            "pr",
            "create",
            "--draft",
            "--base",
            BASE_BRANCH,
            "--head",
            state.branch,
            "--title",
            state.title,
            "--body-file",
            str(body_path),
        ],
        cwd=ctx.root,
    )
    url = created.stdout.strip().splitlines()[-1].strip()
    if not url:
        raise FactoryError("The pull request command returned no URL.")
    state.station = REVIEW
    state.pr_url = url
    append_evidence(
        directory,
        station=REVIEW,
        at=ctx.clock(),
        outcome="pass",
        tool="gh",
        tool_version=TOOL_VERSION,
        input_hash=state.artifact_digest,
        output_hash=sha256_text(url),
        detail={"pr_url": url},
    )
    save_state(ctx, state)
    return state


def approve_review(ctx: Context, run_id: str, note: str = ""):
    state = load_state(ctx, run_id)
    if state.station != REVIEW or not state.pr_url:
        raise FactoryError(f"Run {run_id} has no draft pull request to approve.")
    directory = run_dir(ctx, run_id)
    digest = evidence_hash(directory)
    state.review_approved_hash = digest
    write_json(
        directory / "review-approval.json",
        {"at": ctx.clock(), "evidence_hash": digest, "note": note},
    )
    save_state(ctx, state)
    return state
