from pathlib import Path

from factory.policy import check_change, forbidden_phrases, path_violations, scan_sources

ROOT = Path(__file__).resolve().parents[1]


def test_reserved_and_escaping_paths_fail():
    assert path_violations(["src/factory/cli.py"]) == []
    assert any("escapes" in item for item in path_violations(["../etc/passwd"]))
    assert any("reserved" in item for item in path_violations(["runs/evidence.jsonl"]))
    assert any("reserved" in item for item in path_violations([".factory/worktrees/demo"]))
    assert any("absolute" in item for item in path_violations(["C:/secret.txt"]))


def test_source_phrase_fails_and_factory_sources_pass(tmp_path):
    src = tmp_path / "src" / "factory"
    src.mkdir(parents=True)
    (src / "bad.py").write_text(forbidden_phrases()[0] + "\n", encoding="utf-8")
    assert scan_sources(src)
    assert scan_sources(ROOT / "src" / "factory") == []


def test_check_change_combines_diff_and_sources(tmp_path):
    src = tmp_path / "factory"
    src.mkdir()
    (src / "ok.py").write_text("MARKER = 1\n", encoding="utf-8")
    status = "?? runs/secret.txt\n"
    diff = "diff --git a/src/factory/ok.py b/src/factory/ok.py\n"
    found = check_change(status, diff, src)
    assert any("reserved" in item for item in found)
