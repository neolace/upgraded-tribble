from pathlib import Path

import pytest

from factory.cli import advance, main
from factory.machine import require_advance
from factory.model import BUILD, DELIVER, FactoryError, INTAKE, ISOLATE, VALIDATE
from factory.request import parse_request
from factory.review import review
from factory.isolate import isolate
from factory.specify import approve_spec, open_run, reject_spec, specify
from factory.store import load_state, save_state, write_text
from tests.support import ScriptedGrok, make_context, plant_tree, request_body

ROOT = Path(__file__).resolve().parents[1]


def test_stations_advance_one_step_at_a_time():
    require_advance(INTAKE, ISOLATE)
    require_advance(VALIDATE, "review")
    with pytest.raises(FactoryError, match="Cannot move"):
        require_advance(INTAKE, BUILD)
    with pytest.raises(FactoryError, match="Cannot move"):
        require_advance(BUILD, DELIVER)


def test_isolate_before_approval_fails(tmp_path):
    plant_tree(tmp_path)
    ctx = make_context(tmp_path)
    request = tmp_path / "requests" / "status.md"
    write_text(request, request_body("Status line"))
    state = open_run(ctx, request)
    specify(ctx, state.id)
    with pytest.raises(FactoryError, match="waiting for spec approval"):
        isolate(ctx, state.id)


def test_spec_edit_after_approval_fails_closed(tmp_path):
    plant_tree(tmp_path)
    ctx = make_context(tmp_path)
    request = tmp_path / "requests" / "status.md"
    write_text(request, request_body("Status line"))
    state = open_run(ctx, request)
    specify(ctx, state.id)
    approve_spec(ctx, state.id)
    spec = tmp_path / "runs" / state.id / "spec.md"
    spec.write_text(spec.read_text(encoding="utf-8") + "\nEdited.\n", encoding="utf-8")
    with pytest.raises(FactoryError, match="does not match"):
        isolate(ctx, state.id)
    assert not (tmp_path / ".factory").exists()


def test_review_before_validate_fails(tmp_path):
    plant_tree(tmp_path)
    ctx = make_context(tmp_path)
    request = tmp_path / "requests" / "status.md"
    write_text(request, request_body("Status line"))
    state = open_run(ctx, request)
    state.station = BUILD
    save_state(ctx, state)
    with pytest.raises(FactoryError, match="Cannot move"):
        review(ctx, state.id)


def test_reject_spec_returns_to_intake(tmp_path):
    plant_tree(tmp_path)
    ctx = make_context(tmp_path)
    request = tmp_path / "requests" / "status.md"
    write_text(request, request_body("Status line"))
    state = open_run(ctx, request)
    specify(ctx, state.id)
    approve_spec(ctx, state.id)
    rejected = reject_spec(ctx, state.id)
    assert rejected.station == INTAKE
    assert rejected.spec_hash is None
    assert rejected.spec_approved_hash is None
    directory = tmp_path / "runs" / state.id
    assert (directory / "spec.rejected-1.md").is_file()
    assert not (directory / "spec.md").exists()
    assert not (directory / "spec-approval.json").exists()


def test_incomplete_request_is_rejected(tmp_path):
    plant_tree(tmp_path)
    ctx = make_context(tmp_path)
    request = tmp_path / "requests" / "bad.md"
    write_text(request, "# Title\n\n## Outcome\n\nOnly one section.\n")
    with pytest.raises(FactoryError, match="missing headings"):
        open_run(ctx, request)


def test_run_stops_for_spec_approval(tmp_path):
    plant_tree(tmp_path)
    ctx = make_context(tmp_path)
    request = tmp_path / "requests" / "status.md"
    write_text(request, request_body("Status line"))
    state = open_run(ctx, request)
    message = advance(ctx, state.id)
    assert "approve-spec" in message
    assert load_state(ctx, state.id).station == INTAKE
    assert not (tmp_path / ".factory").exists()


def test_sample_request_and_status_sentence():
    document = parse_request((ROOT / "requests" / "001-status-line.md").read_text(encoding="utf-8"))
    assert document.slug == "status-line"
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "factory status" in readme
    assert "current station" in readme
    assert "artifact digest" in readme
    assert "release pointer" in readme


def test_status_command_on_an_empty_factory(tmp_path, monkeypatch, capsys):
    plant_tree(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert main(["status"]) == 0
    assert capsys.readouterr().out.strip() == "No runs."


def test_spec_without_required_headings_does_not_advance(tmp_path):
    plant_tree(tmp_path)
    ctx = make_context(tmp_path)
    ctx.grok = ScriptedGrok("This reply has no specification headings.\n", lambda cwd: None)
    request = tmp_path / "requests" / "status.md"
    write_text(request, request_body("Status line"))
    state = open_run(ctx, request)
    with pytest.raises(FactoryError, match="missing headings"):
        specify(ctx, state.id)
    saved = load_state(ctx, state.id)
    assert saved.station == INTAKE
    assert saved.spec_hash is None
    assert not (tmp_path / "runs" / state.id / "spec.md").exists()
