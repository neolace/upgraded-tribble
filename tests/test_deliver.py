from factory.deliver import deliver, read_current, rollback
from factory.evidence import append_evidence, evidence_hash, sha256_file
from factory.model import REVIEW, FactoryError, RunState
from factory.store import save_state
from tests.support import clock, make_context, plant_tree

import pytest


def _ready(ctx, run_id: str, payload: bytes, approved: bool = True) -> None:
    directory = ctx.root / "runs" / run_id
    directory.mkdir(parents=True)
    artifact = directory / "factory-0.1.0+abc.zip"
    artifact.write_bytes(payload)
    digest = sha256_file(artifact)
    append_evidence(
        directory,
        station="validate",
        at=clock(),
        outcome="pass",
        tool="factory",
        tool_version="0.1.0",
        input_hash="diff",
        output_hash=digest,
    )
    now = clock()
    state = RunState(
        id=run_id,
        station=REVIEW,
        title=run_id,
        request_path=f"requests/{run_id}.md",
        created_at=now,
        updated_at=now,
        template_version="template",
        artifact_path=f"runs/{run_id}/factory-0.1.0+abc.zip",
        artifact_digest=digest,
        version="0.1.0",
        pr_url="https://example.test/pull/1",
        review_approved_hash=evidence_hash(directory) if approved else None,
    )
    save_state(ctx, state)


def test_deliver_before_review_approval_fails(tmp_path):
    plant_tree(tmp_path)
    ctx = make_context(tmp_path)
    _ready(ctx, "one", b"zip-one", approved=False)
    with pytest.raises(FactoryError, match="waiting for review approval"):
        deliver(ctx, "one")
    assert read_current(ctx) is None


def test_tampered_zip_fails_and_rollback_restores_previous(tmp_path):
    plant_tree(tmp_path)
    ctx = make_context(tmp_path)
    _ready(ctx, "one", b"zip-one")
    deliver(ctx, "one")
    _ready(ctx, "two", b"zip-two")
    artifact = tmp_path / "runs" / "two" / "factory-0.1.0+abc.zip"
    artifact.write_bytes(b"tampered")
    with pytest.raises(FactoryError, match="digest"):
        deliver(ctx, "two")
    assert read_current(ctx)["run_id"] == "one"
    artifact.write_bytes(b"zip-two")
    deliver(ctx, "two")
    assert read_current(ctx)["run_id"] == "two"
    rollback(ctx)
    restored = read_current(ctx)
    assert restored["run_id"] == "one"
    assert restored["previous"] is None
    assert (tmp_path / "releases" / "0.1.0" / "one" / "factory-0.1.0+abc.zip").is_file()
    assert (tmp_path / "releases" / "0.1.0" / "two" / "factory-0.1.0+abc.zip").is_file()
