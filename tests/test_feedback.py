from factory.feedback import ingest
from factory.model import INTAKE
from factory.request import parse_request
from factory.specify import open_run
from factory.store import write_text
from tests.support import make_context, plant_tree, request_body


def test_feedback_opens_an_intake_request_linked_to_the_parent(tmp_path):
    plant_tree(tmp_path)
    ctx = make_context(tmp_path)
    parent_request = tmp_path / "requests" / "status.md"
    write_text(parent_request, request_body("Status line"))
    parent = open_run(ctx, parent_request)
    signal = tmp_path / "signals" / "tight.md"
    write_text(
        signal,
        "# Tighten status\n\n"
        "## Observation\n\n"
        "The status line omitted the release pointer.\n\n"
        f"## Parent\n\n{parent.id}\n",
    )
    child = ingest(ctx, signal)
    assert child.station == INTAKE
    assert child.parent_run == parent.id
    document = parse_request((tmp_path / "requests" / "tighten-status.md").read_text(encoding="utf-8"))
    assert document.title == "Tighten status"
    assert "release pointer" in document.text or "status line" in document.text
    opened = open_run(ctx, tmp_path / "requests" / "tighten-status.md")
    assert opened.id != child.id
