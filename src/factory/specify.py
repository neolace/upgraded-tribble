from __future__ import annotations

from pathlib import Path

from factory.artifact import template_hash
from factory.evidence import append_evidence, sha256_file
from factory.machine import require_station, spec_path
from factory.model import INTAKE, TOOL_NAME, Context, FactoryError, RunState
from factory.request import (
    SPEC_HEADINGS,
    load_request,
    missing_headings,
    slugify,
)
from factory.store import load_state, relative, run_dir, runs_dir, save_state, write_json, write_text

TOOL_VERSION = "0.1.0"


def mint_id(ctx: Context, slug: str) -> str:
    candidate = slug
    number = 2
    while (runs_dir(ctx) / candidate).exists():
        suffix = f"-{number}"
        candidate = slugify(slug, limit=40 - len(suffix)) + suffix
        number += 1
        if number > 100:
            raise FactoryError(f"Too many runs already use the slug {slug}.")
    return candidate


def open_run(ctx: Context, request_file, parent: str | None = None) -> RunState:
    path = request_file.resolve()
    document = load_request(path)
    if parent is not None:
        if parent != Path(parent).name or parent in {"", ".", ".."}:
            raise FactoryError("Parent run id is not a single path segment.")
        if not (ctx.root / "runs" / parent / "state.json").is_file():
            raise FactoryError(f"Parent run does not exist: {parent}")
    run_id = mint_id(ctx, document.slug)
    now = ctx.clock()
    state = RunState(
        id=run_id,
        station=INTAKE,
        title=document.title,
        request_path=relative(ctx.root, path),
        created_at=now,
        updated_at=now,
        template_version=template_hash(ctx.root),
        parent_run=parent,
    )
    save_state(ctx, state)
    return state


def _prompt(request_text: str) -> str:
    headings = ", ".join(SPEC_HEADINGS)
    return (
        "Read the repository and write a specification for the request below.\n"
        "Use the factory-change golden path under templates/factory-change.\n"
        "Reply with only the specification markdown.\n"
        f"Include these headings exactly: {headings}.\n\n"
        f"{request_text}"
    )


def specify(ctx: Context, run_id: str) -> RunState:
    state = load_state(ctx, run_id)
    require_station(state, INTAKE)
    if state.spec_approved_hash:
        raise FactoryError("Reject the approved spec before writing another one.")
    request_path = ctx.root / state.request_path
    document = load_request(request_path)
    reply = ctx.grok.specify(_prompt(document.text), ctx.root)
    missing = missing_headings(reply, SPEC_HEADINGS)
    if missing:
        names = ", ".join(missing)
        raise FactoryError(f"Spec is missing headings: {names}.")
    directory = run_dir(ctx, run_id)
    path = directory / "spec.md"
    write_text(path, reply)
    state.spec_hash = sha256_file(path)
    state.spec_approved_hash = None
    approval = directory / "spec-approval.json"
    if approval.exists():
        approval.unlink()
    append_evidence(
        directory,
        station=INTAKE,
        at=ctx.clock(),
        outcome="pass",
        tool=TOOL_NAME,
        tool_version=TOOL_VERSION,
        input_hash=sha256_file(request_path),
        output_hash=state.spec_hash,
        detail={"template_version": state.template_version},
    )
    save_state(ctx, state)
    return state


def approve_spec(ctx: Context, run_id: str, note: str = "") -> RunState:
    state = load_state(ctx, run_id)
    require_station(state, INTAKE)
    path = spec_path(ctx, state)
    if not path.is_file():
        raise FactoryError(f"Run {run_id} has no spec.")
    text = path.read_text(encoding="utf-8")
    missing = missing_headings(text, SPEC_HEADINGS)
    if missing:
        names = ", ".join(missing)
        raise FactoryError(f"Spec is missing headings: {names}.")
    digest = sha256_file(path)
    state.spec_hash = digest
    state.spec_approved_hash = digest
    write_json(
        run_dir(ctx, run_id) / "spec-approval.json",
        {"at": ctx.clock(), "note": note, "spec_hash": digest},
    )
    save_state(ctx, state)
    return state


def reject_spec(ctx: Context, run_id: str) -> RunState:
    state = load_state(ctx, run_id)
    require_station(state, INTAKE)
    directory = run_dir(ctx, run_id)
    path = directory / "spec.md"
    if not path.is_file():
        raise FactoryError(f"Run {run_id} has no spec to reject.")
    number = 1
    while (directory / f"spec.rejected-{number}.md").exists():
        number += 1
    path.replace(directory / f"spec.rejected-{number}.md")
    approval = directory / "spec-approval.json"
    if approval.exists():
        approval.unlink()
    state.spec_hash = None
    state.spec_approved_hash = None
    save_state(ctx, state)
    return state
