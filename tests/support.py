from __future__ import annotations

import subprocess
from pathlib import Path

from factory.gitcmd import SubprocessRunner
from factory.model import Completed, Context

SPEC = """# Example

## Problem

The line has no recorded change.

## Change

Record one marker in the factory package.

## Files

src/factory/marker.py

## Acceptance

The marker file exists in the worktree.

## Out of scope

A second product.
"""

PYPROJECT = """[project]
name = "factory"
version = "0.1.0"
requires-python = ">=3.11"

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["src"]
"""

GITIGNORE = """__pycache__/
.pytest_cache/
.factory/
runs/*
releases/*
"""


def request_body(title: str) -> str:
    return (
        f"# {title}\n\n"
        "## Outcome\n\n"
        "Ship the change through the factory line.\n\n"
        "## Out of scope\n\n"
        "A second product.\n"
    )


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


class ScriptedGrok:
    def __init__(self, spec: str, mutate) -> None:
        self.spec = spec
        self.mutate = mutate

    def specify(self, prompt: str, cwd: Path) -> str:
        return self.spec

    def build(self, prompt: str, cwd: Path) -> str:
        self.mutate(cwd)
        return "ok"


def add_marker(worktree: Path) -> None:
    target = worktree / "src" / "factory" / "marker.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text('MARKER = "shipped"\n', encoding="utf-8", newline="\n")


class RecordingRunner:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []
        self.inner = SubprocessRunner()

    def run(
        self,
        args: list[str],
        *,
        cwd: Path | None = None,
        env: dict[str, str] | None = None,
    ) -> Completed:
        self.calls.append(list(args))
        if args and args[0] == "gh":
            return Completed(
                0,
                "https://github.com/neolace/upgraded-tribble/pull/1\n",
                "",
            )
        if args and args[0] == "git" and "push" in args:
            return Completed(0, "", "")
        return self.inner.run(args, cwd=cwd, env=env)


def clock() -> str:
    return "2026-01-01T00:00:00+00:00"


def make_context(root: Path, mutate=add_marker) -> Context:
    return Context(
        root=root,
        runner=RecordingRunner(),
        grok=ScriptedGrok(SPEC, mutate),
        clock=clock,
    )


def plant_tree(root: Path) -> None:
    write(root / "pyproject.toml", PYPROJECT)
    write(
        root / "templates" / "factory-change" / "REQUEST.md",
        "# Title\n\n## Outcome\n\nA change.\n\n## Out of scope\n\nA second product.\n",
    )
    write(root / "templates" / "factory-change" / "SPEC.md", SPEC)
    write(
        root / "templates" / "factory-change" / "ARCHITECTURE.md",
        "# Factory change\n\nCode stays in this repository.\n",
    )
    write(root / "src" / "factory" / "__init__.py", "")
    write(root / "tests" / "test_ok.py", "def test_ok():\n    assert True\n")
    write(root / "docs" / "specs" / ".gitkeep", ".\n")
    write(root / ".gitignore", GITIGNORE)


def git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", *args],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def init_repo(root: Path, mutate=add_marker) -> Context:
    git(root, "init", "-b", "master")
    git(root, "config", "user.email", "factory@example.com")
    git(root, "config", "user.name", "Factory")
    git(root, "config", "commit.gpgsign", "false")
    git(root, "config", "tag.gpgSign", "false")
    git(root, "config", "core.autocrlf", "false")
    hooks = root / ".empty-hooks"
    hooks.mkdir()
    git(root, "config", "core.hooksPath", str(hooks.resolve()))
    plant_tree(root)
    git(root, "add", "-A")
    git(root, "commit", "-m", "init")
    return make_context(root, mutate)
