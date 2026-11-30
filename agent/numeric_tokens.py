"""Tokens written in figures: kept in the tablet, kept out of the Ugaritic analysis.

From CUC 0.3.0 the Text-Fabric corpus keeps a number written with numeral
signs (``16``, ``½``) as its own word: each figure is a ``sign`` slot of
``type=number`` and the word has ``type=numeric`` and an empty ``g_cons``.
Such a token is not a Ugaritic word. It has no DULAT lexeme, no morphology
and no language, so it never enters the linguistic pipeline. Every automatic
and reviewed row for it has the one fixed shape built by :func:`numeric_row`:

    surface   analysis   DULAT   POS       gloss   comment
    16        16                 numeric

The surface and the analysis are the figures exactly as the sign layer has
them. ``numeric`` mirrors the corpus's own word type; it is deliberately not
DULAT's ``num.``, which names Ugaritic numeral *words* such as ``ṯlṯ``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

NUMERIC_POS = "numeric"

_SEPARATOR_RE = re.compile(r"^\s*#\s*(?:-+\s*)?(.*?)\s*$")
_LEADING_DIGITS_RE = re.compile(r"^\d+")


def is_numeric_surface(surface: str) -> bool:
    """True for a surface made only of figures (decimal digits, fractions)."""
    value = (surface or "").strip()
    return bool(value) and all(character.isnumeric() for character in value)


def numeric_fields(surface: str) -> tuple[str, str, str, str, str]:
    """Columns 3-7 (analysis, DULAT, POS, gloss, comment) of a numeric token row."""
    return (surface.strip(), "", NUMERIC_POS, "", "")


def numeric_row(line_id: str, surface: str) -> str:
    """The automatic 7-column row for a token written in figures."""
    value = surface.strip()
    return "\t".join([line_id, value, *numeric_fields(value)])


def numeric_row_error(
    surface: str, analysis: str, dulat: str, pos: str, gloss: str
) -> Optional[str]:
    """Why a row breaks the numeric-token convention, or None when it does not apply or holds.

    The convention applies in both directions: a surface in figures must carry
    exactly the numeric analysis, and the ``numeric`` POS belongs only to such
    a surface.
    """
    if is_numeric_surface(surface):
        expected = numeric_fields(surface)[:4]
        actual = tuple(value.strip() for value in (analysis, dulat, pos, gloss))
        if actual != expected:
            return (
                "Token written in figures takes no Ugaritic analysis: expected "
                f"analysis '{expected[0]}', empty DULAT, POS '{NUMERIC_POS}' and empty gloss"
            )
        return None
    if (pos or "").strip() == NUMERIC_POS:
        return f"POS '{NUMERIC_POS}' is reserved for tokens written in figures"
    return None


@dataclass(frozen=True)
class HeldNumericRow:
    """A numeric row removed from an automatic TSV, with where it belongs."""

    section: tuple[str, int]
    token_id: int
    raw: str


def _section_ref(raw: str) -> str:
    match = _SEPARATOR_RE.match(raw.split("\t", 1)[0])
    return match.group(1) if match else raw


def _token_id(raw: str) -> Optional[int]:
    match = _LEADING_DIGITS_RE.match(raw.split("\t", 1)[0].strip())
    return int(match.group(0)) if match else None


def _is_numeric_data_row(raw: str) -> bool:
    parts = raw.split("\t")
    return len(parts) >= 2 and _token_id(raw) is not None and is_numeric_surface(parts[1])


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


def hold_out_numeric_rows(lines: list[str]) -> tuple[list[str], list[HeldNumericRow]]:
    """Remove numeric token rows, remembering their section and token ID.

    Each held token comes back as the one canonical :func:`numeric_row`, so a
    rerun over older output (a ``?`` row, or variant rows) converges on the
    convention instead of preserving it.

    Separator spellings differ between pipeline stages (``#----- KTU 1.1 1`` and
    ``# KTU 1.1 1``), so sections are keyed by the reference after the dashes
    and its occurrence count, never by the raw separator text.
    """
    kept: list[str] = []
    held: list[HeldNumericRow] = []
    seen: set[str] = set()
    for raw, section in zip(lines, _sections(lines)):
        if not _is_numeric_data_row(raw):
            kept.append(raw)
            continue
        parts = raw.split("\t")
        line_id = parts[0].strip()
        if line_id in seen:
            continue
        seen.add(line_id)
        held.append(
            HeldNumericRow(section or ("", 0), _token_id(raw) or 0, numeric_row(line_id, parts[1]))
        )
    return kept, held


def restore_numeric_rows(lines: list[str], held: list[HeldNumericRow]) -> list[str]:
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
