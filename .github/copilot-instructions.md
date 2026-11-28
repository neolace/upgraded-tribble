# Copilot instructions

A self-building "software factory" (Python ≥3.11, stdlib only at runtime). Every change walks six stations: intake → isolate → build → validate → review → deliver. See `README.md` for the station table and command walkthrough.

## Commands

No build step, linter, or formatter is configured.

```powershell
$env:PYTHONPATH = "src"        # needed to run the CLI without installing
python -m factory status       # CLI entry (also `factory` after `pip install -e .`)
python -m pip install pytest
python -m pytest               # full suite
python -m pytest tests/test_policy.py::test_name   # single test
```

Tests use fake coding-agent and PR runners (`tests/support.py`); they never push or call `grok`/`gh`.

## Architecture

- `cli.py` dispatches commands; one module per station (`specify`, `isolate`, `implement`, `validate`, `review`, `deliver`, `feedback`).
- `machine.py` + `model.py`: `STATIONS` order and `RunState`. Stations may only advance one step (`require_advance`). Spec and review approvals store a hash and are invalid if the spec/evidence changes afterward.
- `evidence.py`: append-only `runs/<id>/evidence.jsonl` (station, time, input hash, outcome, tool, tool version, output hash, null `signature`/`environment`). Only the controller writes it.
- `policy.py`: gate over the worktree diff/status — rejects absolute paths, `..`, paths under `runs/` or `.factory/`, and forbidden phrases in `src/**/*.py`.
- `grok.py`: wraps the external `grok` coding agent (read-only tools for specify; Edit/Write/pytest only for build, with deny rules for push/merge). `gitcmd.py` provides the subprocess `Runner`, injected via `Context(root, runner, grok, clock)` (built in `cli.py`) so tests can fake it.
- `artifact.py`/`deliver.py`: zip `factory-<version>+<short sha>.zip`, sha256 recomputed at deliver; `releases/current.json` is the release pointer (`rollback` restores the previous one).
- `templates/factory-change/` is the only golden path; its version is hashed into intake evidence. Requests need `## Outcome` and `## Out of scope`; specs need `## Problem`, `## Change`, `## Files`, `## Acceptance`, `## Out of scope`.

## Conventions

- Agent rules (`AGENTS.md`): changes stay inside this repo; don't write the evidence log, open PRs, move the release pointer, or mint spec/review approvals; don't push; leave the worktree **uncommitted** (the controller makes the single commit after validate).
- Code goes in `src/factory/`, tests in `tests/`; no runtime dependencies beyond the stdlib; modules use `from __future__ import annotations`.
- Never write the forbidden phrases literally in `src/` (`gh pr merge`, `git merge`, `shell=True`); `policy.py`/`grok.py` build them from split string pieces so the scan doesn't flag themselves. Follow that pattern if you must reference them.
- Use argument lists with the injected `Runner`, not shell strings; raise `FactoryError` for user-facing failures.
- `runs/*`, `releases/*`, and `.factory/` are git-ignored generated output (only `.gitkeep` is tracked).
