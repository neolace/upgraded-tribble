from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from factory.model import FactoryError

REQUEST_HEADINGS = ("Outcome", "Out of scope")
SPEC_HEADINGS = ("Problem", "Change", "Files", "Acceptance", "Out of scope")


@dataclass(frozen=True)
class RequestDoc:
    title: str
    slug: str
    text: str


def slugify(title: str, limit: int = 40) -> str:
    chars = [char.lower() if char.isalnum() else "-" for char in title.strip()]
    slug = "".join(chars).strip("-")
    while "--" in slug:
        slug = slug.replace("--", "-")
    slug = slug[:limit].strip("-")
    if not slug:
        raise FactoryError("The title is empty.")
    return slug


def section(text: str, heading: str) -> str | None:
    body: list[str] = []
    collecting = False
    for line in text.splitlines():
        if line.startswith("## "):
            if collecting:
                break
            collecting = line[3:].strip() == heading
            continue
        if collecting:
            body.append(line)
    if not collecting:
        return None
    value = "\n".join(body).strip()
    return value or None


def missing_headings(text: str, required: tuple[str, ...]) -> list[str]:
    found: set[str] = set()
    for line in text.splitlines():
        if line.startswith("## "):
            found.add(line[3:].strip())
    return [heading for heading in required if heading not in found]


def title_of(text: str) -> str:
    for line in text.splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
            if title:
                return title
    raise FactoryError("A title heading is required.")


def parse_request(text: str) -> RequestDoc:
    missing = missing_headings(text, REQUEST_HEADINGS)
    if missing:
        names = ", ".join(missing)
        raise FactoryError(f"Request is missing headings: {names}.")
    title = title_of(text)
    return RequestDoc(title=title, slug=slugify(title), text=text)


def load_request(path: Path) -> RequestDoc:
    if not path.is_file():
        raise FactoryError(f"Request file does not exist: {path}")
    return parse_request(path.read_text(encoding="utf-8"))


def render_feedback(title: str, observation: str, parent: str | None) -> str:
    scope = "This intake item is the feedback signal"
    if parent:
        scope += f" from run {parent}"
    scope += ". It does not add a second product."
    return f"# {title}\n\n## Outcome\n\n{observation}\n\n## Out of scope\n\n{scope}\n"


def parse_signal(text: str) -> tuple[str, str, str | None]:
    title = title_of(text)
    observation = section(text, "Observation")
    if not observation:
        raise FactoryError("Feedback signal needs an Observation section.")
    parent = section(text, "Parent")
    return title, observation, parent
