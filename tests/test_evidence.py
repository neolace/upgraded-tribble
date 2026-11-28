from factory.evidence import append_evidence, evidence_hash, read_evidence


def test_evidence_log_is_append_only(tmp_path):
    first = append_evidence(
        tmp_path,
        station="intake",
        at="2026-01-01T00:00:00+00:00",
        outcome="pass",
        tool="factory",
        tool_version="0.1.0",
        input_hash="a",
        output_hash="b",
    )
    before = evidence_hash(tmp_path)
    append_evidence(
        tmp_path,
        station="isolate",
        at="2026-01-01T00:00:01+00:00",
        outcome="pass",
        tool="factory",
        tool_version="0.1.0",
        input_hash="b",
        output_hash="c",
    )
    rows = read_evidence(tmp_path)
    assert [row["station"] for row in rows] == ["intake", "isolate"]
    assert rows[0] == first
    assert evidence_hash(tmp_path) != before
    assert rows[0]["signature"] is None
    assert "environment" in rows[0]
