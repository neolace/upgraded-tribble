# upgraded-tribble

This repository is a software factory for itself. Every change, from a person or a coding agent, walks the same six stations. The controller runs the gates. The agent edits files in an isolated worktree and cannot write the evidence log, open a pull request, or move the release pointer.

`factory status` prints the current station, the last evidence outcome, the artifact digest, and whether the release pointer names this run.

## Stations

| Station | Command | What it leaves |
| --- | --- | --- |
| Intake | `new`, then `specify` | A spec. The line stops for `approve-spec`. |
| Isolate | `isolate` | A worktree on `factory/<id>` from `master`. |
| Build | `build` | Agent edits in that worktree, still uncommitted. |
| Validate | `validate` | Pytest, the policy gate, a zip digest, and a bill of materials. |
| Review | `review` | One commit, a pushed branch, and a draft pull request. The line stops for `approve-review`. |
| Deliver | `deliver` | `releases/current.json` points at the digested artifact. |

`run <id>` walks the automatic stations and stops at the two approvals. It does not deliver. `rollback` points the release at the previous artifact. Merging the pull request happens on GitHub. The factory has no command for that.

Observe is the way back into intake. `feedback <signal.md>` writes a new request from the signal and opens a run. The signal needs a title and an `## Observation` section. An optional `## Parent` section names the run that produced the signal.

## Golden path

`templates/factory-change/` is the only path. A request needs a title plus `## Outcome` and `## Out of scope`. A spec needs `## Problem`, `## Change`, `## Files`, `## Acceptance`, and `## Out of scope`. The template version is hashed into the intake evidence.

The sample request is `requests/001-status-line.md`. The bootstrap does not run it.

## Evidence

Each run appends `runs/<id>/evidence.jsonl`. A line records the station, time, input hash, outcome, tool, tool version, and output hash. `signature` and `environment` are present for a later public-key signature and a later deployment environment. Validate fills them with null. `evidence <id>` prints the log.

A failed pytest or policy check leaves the run at build and records `outcome` `fail`. That attempt does not write a passing artifact line.

## Release pointer

Deliver copies the zip to `releases/<version>/<run id>/` and writes `releases/current.json`. The zip name is `factory-<version>+<short sha>.zip`. Deliver recomputes the sha256 and refuses the copy when it differs from the validate record. `rollback` restores the previous pointer stored on the current release.

## Commands

From the repository root:

```powershell
$env:PYTHONPATH = "src"
python -m factory new requests/001-status-line.md
python -m factory run <id>
python -m factory approve-spec <id>
python -m factory run <id>
python -m factory approve-review <id>
python -m factory deliver <id>
python -m factory status
```

`specify` calls `grok` with read-only tools and writes `runs/<id>/spec.md` from the reply. `build` calls `grok` with its working directory set to the worktree. Prompts that still appear are yours to approve. `review` needs the GitHub CLI on `PATH` and a logged-in `gh auth status`. Install it with `winget install --id GitHub.cli -e` when it is missing.

Git must already know `user.name` and `user.email`. The controller makes the single commit after validate passes, using the request title as the subject.

## Tests

```powershell
python -m pip install pytest
python -m pytest
```

The suite uses fake coding-agent and pull-request commands. It does not push this repository.
