from __future__ import annotations

import tomllib
import zipfile
from pathlib import Path

from factory.evidence import sha256_bytes, sha256_file
from factory.model import FactoryError

FIXED_ZIP_DATE = (2026, 1, 1, 0, 0, 0)


def project_version(root: Path) -> str:
    path = root / "pyproject.toml"
    if not path.is_file():
        raise FactoryError("pyproject.toml is missing.")
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    try:
        version = data["project"]["version"]
    except KeyError as exc:
        raise FactoryError("pyproject.toml has no project version.") from exc
    if not isinstance(version, str) or not version:
        raise FactoryError("pyproject.toml version is empty.")
    return version


def template_dir(root: Path) -> Path:
    return root / "templates" / "factory-change"


def template_hash(root: Path) -> str:
    folder = template_dir(root)
    if not folder.is_dir():
        raise FactoryError("The factory-change golden path is missing.")
    files = sorted(folder.glob("*.md"))
    if not files:
        raise FactoryError("The factory-change golden path has no template files.")
    payload = bytearray()
    for path in files:
        payload.extend(path.name.encode("utf-8"))
        payload.extend(b"\0")
        payload.extend(path.read_bytes())
        payload.extend(b"\0")
    return sha256_bytes(bytes(payload))


def bill_of_materials(root: Path, python_version: str) -> dict[str, object]:
    version = project_version(root)
    return {
        "components": [
            {"name": "factory", "type": "application", "version": version},
        ],
        "name": "factory",
        "python": python_version,
        "template_hash": template_hash(root),
        "version": version,
    }


def _write_tree(archive: zipfile.ZipFile, root: Path, folder: str) -> None:
    base = root / folder
    if not base.is_dir():
        raise FactoryError(f"Artifact input is missing: {folder}")
    for path in sorted(base.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        info = zipfile.ZipInfo(path.relative_to(root).as_posix())
        info.date_time = FIXED_ZIP_DATE
        info.compress_type = zipfile.ZIP_DEFLATED
        archive.writestr(info, path.read_bytes())


def build_zip(root: Path, dest: Path) -> str:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "w") as archive:
        _write_tree(archive, root, "src")
        _write_tree(archive, root, "templates")
        project = root / "pyproject.toml"
        if not project.is_file():
            raise FactoryError("pyproject.toml is missing.")
        info = zipfile.ZipInfo("pyproject.toml")
        info.date_time = FIXED_ZIP_DATE
        info.compress_type = zipfile.ZIP_DEFLATED
        archive.writestr(info, project.read_bytes())
    return sha256_file(dest)
