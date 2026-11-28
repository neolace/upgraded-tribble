import subprocess

import pytest

from factory.deliver import read_current, rollback
from factory.evidence import read_evidence
from factory.implement import build
from factory.isolate import isolate
from factory.model import BUILD, FactoryError
from factory.policy import forbidden_phrases
from factory.specify import approve_spec, open_run, specify
from factory.store import load_state, write_text
from factory.validate import validate
from tests.support import init_repo, request_body


def _walk(ctx, title: str) -> str:
    path = ctx.root / "requests" / f"{title}.md"
    write_text(path, request_body(title))
    state = open_run(ctx, path)
    specify(ctx, state.id)
    approve_spec(ctx, state.id)
    isolate(ctx, state.id)
    build(ctx, state.id)
    validate(ctx, state.id)
    from factory.review import approve_review, review
    from factory.deliver import deliver

    review(ctx, state.id)
    approve_review(ctx, state.id)
    deliver(ctx, state.id)
    return state.id


def test_request_becomes_a_draft_pull_request_and_can_roll_back(tmp_path):
    ctx = init_repo(tmp_path)
    first = _walk(ctx, "First change")
    second = _walk(ctx, "Second change")
    assert read_current(ctx)["run_id"] == second
    rollback(ctx)
    assert read_current(ctx)["run_id"] == first

    rows = read_evidence(tmp_path / "runs" / first)
    assert [row["station"] for row in rows] == [
        "intake",
        "isolate",
        "build",
        "validate",
        "review",
        "deliver",
    ]
    assert all(row["outcome"] == "pass" for row in rows)
    state = load_state(ctx, first)
    assert rows[3]["output_hash"] == state.artifact_digest
    worktree = tmp_path / state.worktree
    diff = subprocess.check_output(
        ["git", "-C", str(worktree), "diff", "master"],
        text=True,
        encoding="utf-8",
    )
    assert "evidence.jsonl" not in diff
    listed = subprocess.check_output(
        ["git", "-C", str(worktree), "ls-files"],
        text=True,
        encoding="utf-8",
    )
    assert f"docs/specs/{first}.md" in listed
    assert "evidence.jsonl" not in listed

    second_rows = read_evidence(tmp_path / "runs" / second)
    assert second_rows[-1]["tool"] == "rollback"

    gh_cmds = [args for args in ctx.runner.calls if args[0] == "gh"]
    assert len(gh_cmds) == 2
    for args in gh_cmds:
        assert args[1:3] == ["pr", "create"]
        assert "--draft" in args
        assert args[args.index("--base") + 1] == "master"
        assert args[args.index("--head") + 1].startswith("factory/")
        assert "merge" not in args
    for args in ctx.runner.calls:
        assert "pr merge" not in " ".join(args)
        assert "git merge" not in " ".join(args)


def test_failing_pytest_does_not_pass_the_artifact(tmp_path):
    def break_tests(worktree):
        target = worktree / "tests" / "test_ok.py"
        target.write_text("def test_ok():\n    assert False\n", encoding="utf-8")

    ctx = init_repo(tmp_path, mutate=break_tests)
    path = tmp_path / "requests" / "broken.md"
    write_text(path, request_body("Broken check"))
    state = open_run(ctx, path)
    specify(ctx, state.id)
    approve_spec(ctx, state.id)
    isolate(ctx, state.id)
    build(ctx, state.id)
    with pytest.raises(FactoryError, match="pytest"):
        validate(ctx, state.id)
    saved = load_state(ctx, state.id)
    assert saved.station == BUILD
    assert saved.artifact_digest is None
    rows = read_evidence(tmp_path / "runs" / state.id)
    assert rows[-1]["station"] == "validate"
    assert rows[-1]["outcome"] == "fail"
    assert not any(
        row["station"] == "validate" and row["outcome"] == "pass" for row in rows
    )
    assert list((tmp_path / "runs" / state.id).glob("*.zip")) == []


def test_policy_violation_does_not_pass_the_artifact(tmp_path):
    phrase = forbidden_phrases()[0]

    def plant_phrase(worktree):
        target = worktree / "src" / "factory" / "bad.py"
        target.write_text(phrase + "\n", encoding="utf-8")

    ctx = init_repo(tmp_path, mutate=plant_phrase)
    path = tmp_path / "requests" / "policy.md"
    write_text(path, request_body("Policy break"))
    state = open_run(ctx, path)
    specify(ctx, state.id)
    approve_spec(ctx, state.id)
    isolate(ctx, state.id)
    build(ctx, state.id)
    with pytest.raises(FactoryError, match="policy"):
        validate(ctx, state.id)
    saved = load_state(ctx, state.id)
    assert saved.station == BUILD
    rows = read_evidence(tmp_path / "runs" / state.id)
    assert not any(
        row["station"] == "validate" and row["outcome"] == "pass" for row in rows
    )
    assert list((tmp_path / "runs" / state.id).glob("*.zip")) == []
