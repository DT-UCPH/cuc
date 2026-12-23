"""Apply the CUC morphology linter to typed annotations."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import sys

from .lexemes import dulat_label
from .pos import problems as pos_problems
from .readings import letters, word_analyses


HEADER = "id\tsurface form\tsign span\tmorphological parsing\tDULAT\tPOS\tgloss\tcomments"


def linter():
    """The standalone linter. It imports other agent modules by name."""
    agent_dir = Path(__file__).resolve().parents[1]
    if str(agent_dir) not in sys.path:
        sys.path.insert(0, str(agent_dir))
    from linter import lint
    return lint


def projected_comment(alternative: dict) -> str:
    """The comments as the linter reads them: the published ones, then the internal ones after ``##``."""
    def text(internal):
        return " ".join("".join(part["text"] for part in comment["content"])
                        for comment in alternative["comments"] if comment.get("internal", False) is internal)

    notes = text(True)
    return text(False) + ("##" + notes if notes else "")


def annotation_fields(annotation: dict, analysis: dict) -> list[str]:
    """Surface, sign span and analysis of one word (``word_analyses``), in the order of HEADER after the ID."""
    if "reading" in analysis:
        surface, sign_span = letters(analysis["reading"]), ""
    else:
        surface = "".join(word["surface"].strip() for word in annotation["words"])
        sign_span = "".join(word["signSpan"] for word in annotation["words"])
    # The linter's rows have "?" where the JSON has an empty field and the reason beside it.
    parsing = analysis["analysis"]
    if not parsing.strip() and any("unresolved" in item for item in analysis.get("lexemes", [])):
        parsing = "?"
    # Citation metadata is immaterial to linguistic checks. Retain its
    # printed label where it occurs in the prose.
    return [surface, sign_span, parsing, dulat_label(analysis),
            analysis["pos"], analysis["gloss"], projected_comment(analysis)]


def word_rows(annotation: dict):
    """Each alternative with the number of a word in it and the word's row, None for a word that
    another alternative divides and analyses in the same way."""
    seen = []
    for alternative in annotation["alternatives"]:
        for part, analysis in enumerate(word_analyses(alternative)):
            fields = annotation_fields(annotation, analysis)
            repeated = "parts" in alternative and fields[:6] in seen
            seen.append(fields[:6])
            yield alternative, part, None if repeated else fields


def row_text(fields: list[str]) -> str:
    """One physical line per analysis of a word. This view does not modify the JSON text."""
    return "\t".join(" ".join(field.splitlines()).replace("\t", " ") for field in fields)


def lint_rows(annotations: list[dict]) -> tuple[list[str], dict]:
    lines = [HEADER]
    locations = {}
    last_reference = None
    for ordinal, annotation in enumerate(annotations, 1):
        target = annotation["target"]["start"]
        reference = (target["line"], target["occurrence"])
        if reference != last_reference:
            lines.append("# " + target["line"])
            last_reference = reference
        for alternative, part, fields in word_rows(annotation):
            if fields is None:
                continue
            lines.append(row_text([str(ordinal), *fields]))
            locations[len(lines)] = {
                "annotation": annotation["id"], "target": target, "alternative": alternative["id"],
                **({"part": part} if "parts" in alternative else {}),
            }
    return lines, locations


@lru_cache(maxsize=64)
def table_issues(tablet: str, lines: tuple[str, ...]) -> tuple:
    """What the linter says about a table. Saving one word compares the tablet before and after it,
    and the tablet before it is the one after the last save."""
    lint = linter()
    data = Path(__file__).resolve().parents[1] / "data_sources"
    issues = lint.lint_file(
        Path(f"{tablet}.json"), {}, {}, {}, {}, {}, None, None, db_checks=False, lines=list(lines),
        generic_override_lexemes=lint.load_generic_override_lexemes(data / "generic_parsing_overrides.tsv"),
        generic_override_analyses=lint.load_generic_override_analyses(data / "generic_parsing_overrides.tsv"),
        onomastic_override_pos=lint.load_onomastic_override_pos(data / "onomastic_gloss_overrides.tsv"),
    )
    return tuple((issue.line_no, issue.level, issue.message, getattr(issue, "field", None) or "analysis")
                 for issue in issues)


def lint_morphology(document: dict) -> list[dict]:
    linter()
    from tablet_json import is_checked

    # The Ugaritic rules apply to the analyses that read a word as Ugaritic.
    checked = [{**item, "alternatives": rows} for item in document["annotations"] if (rows := [
        row for row in item["alternatives"]
        if is_checked(row.get("language", "ugaritic"), annotation_fields(item, word_analyses(row)[0])[0])])]
    lines, locations = lint_rows(checked)
    found = [{**locations.get(line, {}), "severity": level, "message": message, "field": field}
             for line, level, message, field in table_issues(document["tablet"], tuple(lines))]
    return found + pos_issues(checked)


def pos_issues(annotations: list[dict]) -> list[dict]:
    """Where a POS does not follow the list of categories or its own analysis."""
    return [{"annotation": item["id"], "target": item["target"]["start"], "alternative": row["id"],
             **({"part": number} if "parts" in row else {}), "severity": severity, "message": message, "field": "pos"}
            for item in annotations for row in item["alternatives"]
            for number, word in enumerate(word_analyses(row)) for severity, message in pos_problems(word)]
