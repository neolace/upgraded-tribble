from __future__ import annotations

from pathlib import Path

from factory.model import Context, FactoryError
from factory.request import parse_signal, render_feedback, slugify
from factory.specify import open_run
from factory.store import write_text


def ingest(ctx: Context, signal_file: Path):
    if not signal_file.is_file():
        raise FactoryError(f"Feedback signal does not exist: {signal_file}")
    title, observation, parent = parse_signal(
        signal_file.read_text(encoding="utf-8")
    )
    slug = slugify(title)
    destination = ctx.root / "requests" / f"{slug}.md"
    number = 2
    while destination.exists():
        destination = ctx.root / "requests" / f"{slug}-{number}.md"
        number += 1
    write_text(destination, render_feedback(title, observation, parent))
    return open_run(ctx, destination, parent=parent)
