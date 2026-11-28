from __future__ import annotations

from pathlib import Path


def forbidden_phrases() -> tuple[str, ...]:
    # Pieces stay split so this source does not contain the phrases it rejects.
    return (
        "gh " + "pr " + "merge",
        "git " + "merge",
        "shell=" + "True",
    )


def status_paths(status: str) -> list[str]:
    paths: list[str] = []
    for line in status.splitlines():
        if len(line) < 4:
            continue
        path = line[3:].strip()
        if " -> " in path:
            path = path.split(" -> ", 1)[1].strip()
        if len(path) >= 2 and path[0] == '"' and path[-1] == '"':
            path = path[1:-1]
        paths.append(path)
    return paths


def diff_paths(diff: str) -> list[str]:
    paths: list[str] = []
    for line in diff.splitlines():
        if not line.startswith("diff --git "):
            continue
        parts = line.split()
        if len(parts) < 4:
            continue
        path = parts[-1]
        if path.startswith("b/"):
            path = path[2:]
        paths.append(path)
    return paths


def path_violations(paths: list[str]) -> list[str]:
    found: list[str] = []
    for path in paths:
        norm = path.replace("\\", "/")
        if norm.startswith("/") or (len(norm) > 1 and norm[1] == ":"):
            found.append(f"absolute path: {path}")
            continue
        parts = [part for part in norm.split("/") if part not in ("", ".")]
        if ".." in parts:
            found.append(f"path escapes the repo: {path}")
            continue
        if parts and parts[0] in {"runs", ".factory"}:
            found.append(f"path is reserved for the controller: {path}")
    return found


def scan_sources(src: Path) -> list[str]:
    if not src.is_dir():
        return [f"{src.as_posix()} is missing"]
    found: list[str] = []
    phrases = forbidden_phrases()
    for path in sorted(src.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        for phrase in phrases:
            if phrase in text:
                found.append(f"{path.as_posix()} contains a forbidden phrase ({phrase})")
    return found


def check_change(status: str, diff: str, src: Path) -> list[str]:
    paths = status_paths(status) + diff_paths(diff)
    return path_violations(paths) + scan_sources(src)
