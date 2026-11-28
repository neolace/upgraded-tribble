from __future__ import annotations

import json
from pathlib import Path

from factory.model import Context, FactoryError, RunState


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.endswith("\n"):
        normalized += "\n"
    path.write_text(normalized, encoding="utf-8", newline="\n")


def relative(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError as exc:
        raise FactoryError(f"Path is outside the factory repo: {path}") from exc


def runs_dir(ctx: Context) -> Path:
    path = ctx.root / "runs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def run_dir(ctx: Context, run_id: str) -> Path:
    path = runs_dir(ctx) / run_id
    if not path.is_dir():
        raise FactoryError(f"No run named {run_id}.")
    return path


def state_path(run_directory: Path) -> Path:
    return run_directory / "state.json"


def save_state(ctx: Context, state: RunState) -> None:
    state.updated_at = ctx.clock()
    directory = runs_dir(ctx) / state.id
    directory.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(state.to_json(), indent=2, sort_keys=True) + "\n"
    target = state_path(directory)
    temporary = target.with_suffix(".json.tmp")
    temporary.write_text(payload, encoding="utf-8", newline="\n")
    temporary.replace(target)


def load_state(ctx: Context, run_id: str) -> RunState:
    path = state_path(run_dir(ctx, run_id))
    if not path.exists():
        raise FactoryError(f"Run {run_id} has no state record.")
    data = json.loads(path.read_text(encoding="utf-8"))
    return RunState.from_json(data)


def list_states(ctx: Context) -> list[RunState]:
    root = ctx.root / "runs"
    if not root.exists():
        return []
    states: list[RunState] = []
    for directory in sorted(path for path in root.iterdir() if path.is_dir()):
        path = state_path(directory)
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            states.append(RunState.from_json(data))
    return states


def read_json(path: Path) -> dict[str, object] | None:
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise FactoryError(f"Expected an object in {path}.")
    return data


def write_json(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(text, encoding="utf-8", newline="\n")
    temporary.replace(path)
