from __future__ import annotations

from factory.evidence import sha256_file
from factory.model import STATIONS, FactoryError, RunState
from factory.store import run_dir


def require_station(state: RunState, expected: str) -> None:
    if state.station != expected:
        raise FactoryError(
            f"Run {state.id} is at {state.station}, expected {expected}."
        )


def require_advance(current: str, target: str) -> None:
    if current not in STATIONS or target not in STATIONS:
        raise FactoryError(f"Unknown station {current} or {target}.")
    index = STATIONS.index(current)
    if index + 1 >= len(STATIONS) or STATIONS[index + 1] != target:
        raise FactoryError(f"Cannot move from {current} to {target}.")


def spec_path(ctx, state: RunState):
    return run_dir(ctx, state.id) / "spec.md"


def current_spec_hash(ctx, state: RunState) -> str:
    path = spec_path(ctx, state)
    if not path.is_file():
        raise FactoryError(f"Run {state.id} has no spec.")
    return sha256_file(path)


def require_spec_approval(ctx, state: RunState) -> str:
    digest = current_spec_hash(ctx, state)
    if not state.spec_approved_hash:
        raise FactoryError(f"Run {state.id} is waiting for spec approval.")
    if state.spec_approved_hash != digest:
        raise FactoryError("Spec approval does not match the current spec.")
    return digest


def require_review_approval(state: RunState, digest: str) -> None:
    if not state.review_approved_hash:
        raise FactoryError(f"Run {state.id} is waiting for review approval.")
    if state.review_approved_hash != digest:
        raise FactoryError("Evidence changed after review approval.")
