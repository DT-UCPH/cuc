"""Preserve the position of tokens kept out of linguistic analysis."""

from collections.abc import Callable
from dataclasses import dataclass
import re
from typing import Optional

_SEPARATOR_RE = re.compile(r"^\s*#\s*(?:-+\s*)?(.*?)\s*$")
_LEADING_DIGITS_RE = re.compile(r"^\d+")


@dataclass(frozen=True)
class HeldTokenRow:
    """A token row removed from an automatic TSV, with its source section."""

    section: tuple[str, int]
    token_id: int
    raw: str


def _section_ref(raw: str) -> str:
    match = _SEPARATOR_RE.match(raw.split("\t", 1)[0])
    return match.group(1) if match else raw


def _token_id(raw: str) -> Optional[int]:
    match = _LEADING_DIGITS_RE.match(raw.split("\t", 1)[0].strip())
    return int(match.group(0)) if match else None


def _sections(lines: list[str]) -> list[tuple[str, int] | None]:
    """The (separator ref, occurrence) each line belongs to; None before any separator."""
    occurrences: dict[str, int] = {}
    current: tuple[str, int] | None = None
    keys: list[tuple[str, int] | None] = []
    for raw in lines:
        if raw.lstrip().startswith("#"):
            ref = _section_ref(raw)
            occurrences[ref] = occurrences.get(ref, 0) + 1
            current = (ref, occurrences[ref])
        keys.append(current)
    return keys


def hold_out_token_rows(
    lines: list[str], canonical_row: Callable[[str, str], str | None]
) -> tuple[list[str], list[HeldTokenRow]]:
    """Hold selected tokens once, preserving their section and token order."""
    kept = []
    held = []
    seen = set()
    for raw, section in zip(lines, _sections(lines)):
        fields = raw.split("\t", 2)
        token_id = _token_id(raw)
        line_id = fields[0].strip()
        if token_id is None or len(fields) < 2:
            kept.append(raw)
            continue
        replacement = canonical_row(line_id, fields[1])
        if replacement is None:
            kept.append(raw)
        elif line_id not in seen:
            seen.add(line_id)
            held.append(HeldTokenRow(section or ("", 0), token_id, replacement))
    return kept, held


def restore_token_rows(lines: list[str], held: list[HeldTokenRow]) -> list[str]:
    """Put held rows back in token order inside the section they came from.

    A row goes after the last data row of its section with a smaller token ID,
    or straight after the section's separator. If the section has disappeared,
    the row goes before the first later token anywhere in the file, so a token
    is never lost.
    """
    out = list(lines)
    for row in sorted(held, key=lambda item: item.token_id):
        sections = _sections(out)
        section_lines = [
            index for index, key in enumerate(sections) if (key or ("", 0)) == row.section
        ]
        if section_lines:
            position = section_lines[0] + (
                1 if out[section_lines[0]].lstrip().startswith("#") else 0
            )
            for index in section_lines:
                token = _token_id(out[index])
                if token is not None and token < row.token_id:
                    position = index + 1
        else:
            position = len(out)
            for index, raw in enumerate(out):
                token = _token_id(raw)
                if token is not None and token > row.token_id:
                    position = index
                    break
        out.insert(position, row.raw)
    return out
