from __future__ import annotations

import subprocess
from pathlib import Path

from factory.model import Completed, FactoryError, Runner


class SubprocessRunner:
    def run(
        self,
        args: list[str],
        *,
        cwd: Path | None = None,
        env: dict[str, str] | None = None,
    ) -> Completed:
        try:
            proc = subprocess.run(
                args,
                cwd=cwd,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
        except FileNotFoundError as exc:
            raise FactoryError(f"Command not found: {args[0]}") from exc
        return Completed(proc.returncode, proc.stdout, proc.stderr)


class Git:
    def __init__(self, runner: Runner) -> None:
        self.runner = runner

    def run(self, args: list[str], cwd: Path | None = None) -> Completed:
        result = self.runner.run(args, cwd=cwd)
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()
            rendered = " ".join(args)
            raise FactoryError(
                f"Command failed ({result.returncode}): {rendered}\n{detail}"
            )
        return result

    def text(self, args: list[str], cwd: Path | None = None) -> str:
        return self.run(args, cwd=cwd).stdout.strip()
