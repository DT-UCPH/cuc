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

from typing import Optional

from held_token_rows import HeldTokenRow, hold_out_token_rows, restore_token_rows

NUMERIC_POS = "numeric"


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
        # An annotation has to say that a number has no lexeme. The linter reads that as "?".
        actual = tuple(value.strip() for value in (analysis, "" if dulat.strip() == "?" else dulat, pos, gloss))
        if actual != expected:
            return (
                "Token written in figures takes no Ugaritic analysis: expected "
                f"analysis '{expected[0]}', empty DULAT, POS '{NUMERIC_POS}' and empty gloss"
            )
        return None
    if (pos or "").strip() == NUMERIC_POS:
        return f"POS '{NUMERIC_POS}' is reserved for tokens written in figures"
    return None


def hold_out_numeric_rows(lines: list[str]) -> tuple[list[str], list[HeldTokenRow]]:
    """Keep tokens written in figures out of linguistic refinement."""
    return hold_out_token_rows(
        lines, lambda token, surface: numeric_row(token, surface) if is_numeric_surface(surface) else None
    )


def restore_numeric_rows(lines: list[str], held: list[HeldTokenRow]) -> list[str]:
    return restore_token_rows(lines, held)
