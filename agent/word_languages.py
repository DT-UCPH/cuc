"""Word-language metadata for exported Text-Fabric sources."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path

from project_paths import get_project_paths


WORD_LANGUAGES_FILENAME = "word_languages.json"


def load_word_languages(directory: Path, version: str | None = None) -> dict | None:
    path = directory / WORD_LANGUAGES_FILENAME
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    paths = get_project_paths()
    versions = (paths.generated_source_version(directory), directory.name, version)
    if any((paths.tf_root_dir / item / "tablet_language.tf").is_file() for item in versions if item):
        raise ValueError(f"Export {directory} again with its word-language metadata.")
    return None


def skipped_word_languages(path: Path, manifest: dict | None) -> dict[str, str | None]:
    if manifest is None:
        return {}
    entry = manifest.get(path.name)
    if entry is None or entry["sha256"] != sha256(path.read_bytes()).hexdigest():
        raise ValueError(f"Word-language metadata does not match {path}. Export it again.")
    return entry["skipped"]


def unparsed_word_row(token: str, surface: str, language: str | None) -> str:
    reason = language or "language unassigned"
    return "\t".join((token, surface, "?", "?", "?", "?", f"No Ugaritic analysis ({reason})."))
