from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

from factory.deliver import deliver, read_current, rollback
from factory.evidence import evidence_hash, evidence_path, last_outcome
from factory.feedback import ingest
from factory.gitcmd import SubprocessRunner
from factory.grok import GrokCLI
from factory.implement import build
from factory.isolate import isolate
from factory.machine import require_spec_approval
from factory.model import DELIVER, INTAKE, ISOLATE, BUILD, REVIEW, VALIDATE, Context, FactoryError
from factory.review import approve_review, review
from factory.specify import approve_spec, open_run, reject_spec, specify
from factory.store import list_states, load_state, run_dir
from factory.validate import validate


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def make_context(root: Path | None = None) -> Context:
    repo = (root or Path.cwd()).resolve()
    if not (repo / "pyproject.toml").is_file():
        raise FactoryError("Run factory from the repository root.")
    runner = SubprocessRunner()
    return Context(root=repo, runner=runner, grok=GrokCLI(runner), clock=utc_now)


def advance(ctx: Context, run_id: str) -> str:
    state = load_state(ctx, run_id)
    if state.station == DELIVER:
        return f"{run_id} is already delivered."
    if state.station == INTAKE and not state.spec_hash:
        specify(ctx, run_id)
        return f"{run_id} spec is ready. Approve it with approve-spec."
    if state.station == INTAKE:
        try:
            require_spec_approval(ctx, state)
        except FactoryError as exc:
            text = str(exc)
            if "waiting for spec approval" in text or "does not match" in text:
                return f"{run_id} is waiting for spec approval."
            raise
        isolate(ctx, run_id)
        state = load_state(ctx, run_id)
    if state.station == ISOLATE:
        build(ctx, run_id)
        state = load_state(ctx, run_id)
    if state.station == BUILD:
        validate(ctx, run_id)
        state = load_state(ctx, run_id)
    if state.station == VALIDATE:
        review(ctx, run_id)
        return (
            f"{run_id} draft pull request is open. "
            "Approve the review before deliver."
        )
    if state.station == REVIEW:
        if not state.pr_url:
            raise FactoryError(f"Run {run_id} is at review without a pull request.")
        directory = run_dir(ctx, run_id)
        approved = (
            state.review_approved_hash is not None
            and state.review_approved_hash == evidence_hash(directory)
        )
        if approved:
            return f"{run_id} review is approved. Deliver is a separate command."
        return f"{run_id} is waiting for review approval."
    raise FactoryError(f"Run {run_id} cannot advance from {state.station}.")


def format_status(ctx: Context, run_id: str | None = None) -> str:
    states = list_states(ctx)
    if run_id is not None:
        states = [state for state in states if state.id == run_id]
        if not states:
            raise FactoryError(f"No run named {run_id}.")
    if not states:
        return "No runs."
    current = read_current(ctx) or {}
    current_id = current.get("run_id")
    lines = ["id  station  outcome  digest  release"]
    for state in states:
        outcome = last_outcome(run_dir(ctx, state.id))
        digest = state.artifact_digest or "-"
        released = "yes" if current_id == state.id else "no"
        lines.append(
            f"{state.id}  station={state.station}  outcome={outcome}  "
            f"digest={digest}  release={released}"
        )
    return "\n".join(lines)


def _print(text: str) -> None:
    print(text)


def cmd_new(args: argparse.Namespace) -> None:
    ctx = make_context()
    state = open_run(ctx, Path(args.request))
    _print(state.id)


def cmd_specify(args: argparse.Namespace) -> None:
    ctx = make_context()
    specify(ctx, args.run_id)
    _print(f"{args.run_id} spec is ready. Approve it with approve-spec.")


def cmd_approve_spec(args: argparse.Namespace) -> None:
    ctx = make_context()
    approve_spec(ctx, args.run_id, note=args.note or "")
    _print(f"{args.run_id} spec approved.")


def cmd_reject_spec(args: argparse.Namespace) -> None:
    ctx = make_context()
    reject_spec(ctx, args.run_id)
    _print(f"{args.run_id} spec rejected. The run is back at intake.")


def cmd_isolate(args: argparse.Namespace) -> None:
    ctx = make_context()
    state = isolate(ctx, args.run_id)
    _print(f"{state.id} worktree {state.worktree} branch {state.branch}")


def cmd_build(args: argparse.Namespace) -> None:
    ctx = make_context()
    build(ctx, args.run_id)
    _print(f"{args.run_id} build recorded.")


def cmd_validate(args: argparse.Namespace) -> None:
    ctx = make_context()
    state = validate(ctx, args.run_id)
    _print(f"{state.id} artifact {state.artifact_digest}")


def cmd_review(args: argparse.Namespace) -> None:
    ctx = make_context()
    state = review(ctx, args.run_id)
    _print(state.pr_url or "")


def cmd_approve_review(args: argparse.Namespace) -> None:
    ctx = make_context()
    approve_review(ctx, args.run_id, note=args.note or "")
    _print(f"{args.run_id} review approved. Deliver is a separate command.")


def cmd_deliver(args: argparse.Namespace) -> None:
    ctx = make_context()
    deliver(ctx, args.run_id)
    _print(f"{args.run_id} is the release pointer.")


def cmd_rollback(_: argparse.Namespace) -> None:
    ctx = make_context()
    restored = rollback(ctx)
    _print(f"Release pointer restored to {restored.get('run_id')}.")


def cmd_run(args: argparse.Namespace) -> None:
    ctx = make_context()
    _print(advance(ctx, args.run_id))


def cmd_status(args: argparse.Namespace) -> None:
    ctx = make_context()
    _print(format_status(ctx, args.run_id))


def cmd_evidence(args: argparse.Namespace) -> None:
    ctx = make_context()
    path = evidence_path(run_dir(ctx, args.run_id))
    if not path.is_file():
        raise FactoryError(f"Run {args.run_id} has no evidence log.")
    _print(path.read_text(encoding="utf-8").rstrip("\n"))


def cmd_feedback(args: argparse.Namespace) -> None:
    ctx = make_context()
    state = ingest(ctx, Path(args.signal))
    _print(state.id)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="factory")
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name: str, func, help_text: str) -> argparse.ArgumentParser:
        command = sub.add_parser(name, help=help_text)
        command.set_defaults(func=func)
        return command

    new = add("new", cmd_new, "Accept a golden-path request")
    new.add_argument("request")

    for name, func, help_text in (
        ("specify", cmd_specify, "Write the spec from the request"),
        ("reject-spec", cmd_reject_spec, "Drop the spec and return to intake"),
        ("isolate", cmd_isolate, "Create the worktree from the approved spec"),
        ("build", cmd_build, "Run the coding agent inside the worktree"),
        ("validate", cmd_validate, "Run tests, policy, and write the artifact"),
        ("review", cmd_review, "Commit the change and open a draft pull request"),
        ("deliver", cmd_deliver, "Point the local release at the verified artifact"),
        ("run", cmd_run, "Advance until a human gate"),
        ("evidence", cmd_evidence, "Print the evidence log"),
    ):
        command = add(name, func, help_text)
        command.add_argument("run_id")

    approve = add("approve-spec", cmd_approve_spec, "Approve the current spec")
    approve.add_argument("run_id")
    approve.add_argument("--note", default="")

    approved = add("approve-review", cmd_approve_review, "Approve the draft pull request evidence")
    approved.add_argument("run_id")
    approved.add_argument("--note", default="")

    add("rollback", cmd_rollback, "Restore the previous release pointer")

    status = add("status", cmd_status, "Show station, outcome, digest, and release")
    status.add_argument("run_id", nargs="?")

    feedback = add("feedback", cmd_feedback, "Turn a signal into a new intake request")
    feedback.add_argument("signal")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        args.func(args)
    except FactoryError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0
