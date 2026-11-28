from __future__ import annotations

import json
import tempfile
from pathlib import Path

from factory.model import FactoryError, Runner


def deny_rules() -> list[str]:
    git_merge = "git " + "merge"
    pr_merge = "gh " + "pr " + "merge"
    return [
        "Bash(git push*)",
        f"Bash({git_merge}*)",
        f"Bash({pr_merge}*)",
    ]


def _prompt_file(prompt: str) -> Path:
    handle = tempfile.NamedTemporaryFile(
        prefix="factory-prompt-",
        suffix=".md",
        delete=False,
        mode="w",
        encoding="utf-8",
        newline="\n",
    )
    with handle:
        handle.write(prompt)
    return Path(handle.name)


def _response_text(stdout: str) -> str:
    stripped = stdout.strip()
    if not stripped:
        raise FactoryError("The coding agent returned an empty response.")
    try:
        data = json.loads(stripped)
    except json.JSONDecodeError:
        return stripped
    if isinstance(data, dict) and isinstance(data.get("text"), str):
        return data["text"]
    raise FactoryError("The coding agent response had no text field.")


class GrokCLI:
    def __init__(self, runner: Runner) -> None:
        self.runner = runner

    def specify(self, prompt: str, cwd: Path) -> str:
        return self._run(
            prompt,
            cwd,
            [
                "--tools",
                "read_file,grep,list_dir",
            ],
        )

    def build(self, prompt: str, cwd: Path) -> str:
        extra: list[str] = []
        for rule in ("Edit", "Write", "Bash(python -m pytest*)"):
            extra.extend(["--allow", rule])
        for rule in deny_rules():
            extra.extend(["--deny", rule])
        return self._run(prompt, cwd, extra)

    def _run(self, prompt: str, cwd: Path, extra: list[str]) -> str:
        path = _prompt_file(prompt)
        args = [
            "grok",
            "--prompt-file",
            str(path),
            "--cwd",
            str(cwd),
            "--output-format",
            "json",
            *extra,
        ]
        try:
            result = self.runner.run(args, cwd=cwd)
        finally:
            path.unlink(missing_ok=True)
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()
            raise FactoryError(f"The coding agent failed.\n{detail}")
        return _response_text(result.stdout)
