from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Callable, Protocol

BASE_BRANCH = "master"
TOOL_NAME = "factory"

INTAKE = "intake"
ISOLATE = "isolate"
BUILD = "build"
VALIDATE = "validate"
REVIEW = "review"
DELIVER = "deliver"

STATIONS = (INTAKE, ISOLATE, BUILD, VALIDATE, REVIEW, DELIVER)


class FactoryError(Exception):
    pass


@dataclass(frozen=True)
class Completed:
    returncode: int
    stdout: str
    stderr: str


class Runner(Protocol):
    def run(
        self,
        args: list[str],
        *,
        cwd: Path | None = None,
        env: dict[str, str] | None = None,
    ) -> Completed: ...


class Grok(Protocol):
    def specify(self, prompt: str, cwd: Path) -> str: ...

    def build(self, prompt: str, cwd: Path) -> str: ...


@dataclass
class Context:
    root: Path
    runner: Runner
    grok: Grok
    clock: Callable[[], str]


@dataclass
class RunState:
    id: str
    station: str
    title: str
    request_path: str
    created_at: str
    updated_at: str
    template_version: str
    parent_run: str | None = None
    spec_hash: str | None = None
    spec_approved_hash: str | None = None
    base_commit: str | None = None
    worktree: str | None = None
    branch: str | None = None
    diff_hash: str | None = None
    artifact_path: str | None = None
    artifact_digest: str | None = None
    bom_hash: str | None = None
    version: str | None = None
    pr_url: str | None = None
    review_approved_hash: str | None = None

    def to_json(self) -> dict[str, object]:
        return asdict(self)

    @classmethod
    def from_json(cls, data: dict[str, object]) -> RunState:
        names = {item.name for item in fields(cls)}
        return cls(**{key: value for key, value in data.items() if key in names})
