"""Apply the CUC morphology linter to typed annotations."""

from __future__ import annotations

from pathlib import Path
import sys

from .lexemes import dulat_label


HEADER = "id\tsurface form\tsign span\tmorphological parsing\tDULAT\tPOS\tgloss\tcomments"


def projected_comment(alternative: dict) -> str:
    """The comments as the linter reads them: the published ones, then the internal ones after ``##``."""
    def text(internal):
        return " ".join("".join(part["text"] for part in comment["content"])
                        for comment in alternative["comments"] if comment.get("internal", False) is internal)

    notes = text(True)
    return text(False) + ("##" + notes if notes else "")


def annotation_fields(annotation: dict, alternative: dict) -> list[str]:
    """Surface, sign span and analysis of one alternative, in the order of HEADER after the ID."""
    words = annotation.get("words", [])
    if "editedSurface" in annotation:
        surface = annotation["editedSurface"]
        sign_span = ""
    else:
        surface = "".join(word["surface"].strip() for word in words)
        # Keep the legacy paired-row reconstruction convention.
        sign_span = "" if annotation.get("reconstruction") else "".join(word["signSpan"] for word in words)
    # The linter's rows have "?" where the JSON has an empty field and the reason beside it.
    analysis = alternative["analysis"]
    if not analysis.strip() and any("unresolved" in item for item in alternative.get("lexemes", [])):
        analysis = "?"
    # Citation metadata is immaterial to linguistic checks. Retain its
    # printed label where it occurs in the prose.
    return [surface, sign_span, analysis, dulat_label(alternative),
            alternative["pos"], alternative["gloss"], projected_comment(alternative)]


def row_text(fields: list[str]) -> str:
    """One physical line per alternative. This view does not modify the JSON text."""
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
        for alternative in annotation["alternatives"]:
            lines.append(row_text([str(ordinal), *annotation_fields(annotation, alternative)]))
            locations[len(lines)] = {
                "annotation": annotation["id"], "target": target, "alternative": alternative["id"],
            }
    return lines, locations


def lint_morphology(document: dict) -> list[dict]:
    # The existing standalone linter imports other agent modules by name.
    agent_dir = Path(__file__).resolve().parents[1]
    if str(agent_dir) not in sys.path:
        sys.path.insert(0, str(agent_dir))
    from linter.lint import (
        lint_file, load_generic_override_analyses, load_generic_override_lexemes,
        load_onomastic_override_pos,
    )
    from tablet_json import is_checked

    generic_path = agent_dir / "data_sources" / "generic_parsing_overrides.tsv"
    lexemes = load_generic_override_lexemes(generic_path)
    analyses = load_generic_override_analyses(generic_path)
    onomastics = load_onomastic_override_pos(agent_dir / "data_sources" / "onomastic_gloss_overrides.tsv")
    # The Ugaritic rules apply to the analyses that read a word as Ugaritic.
    checked = [{**item, "alternatives": rows} for item in document["annotations"] if (rows := [
        row for row in item["alternatives"]
        if is_checked(row.get("language", "ugaritic"), annotation_fields(item, row)[0])])]
    primary = [item for item in checked if item["role"] == "primary"]
    secondary = [[item] for item in checked if item["role"] == "secondary"]
    output = []
    for group in [primary, *secondary]:
        if not group:
            continue
        lines, locations = lint_rows(group)
        issues = lint_file(
            Path(f"{document['tablet']}.json"), {}, {}, {}, {}, {}, None, None, db_checks=False, lines=lines,
            generic_override_lexemes=lexemes, generic_override_analyses=analyses,
            onomastic_override_pos=onomastics,
        )
        for issue in issues:
            output.append({
                **locations.get(issue.line_no, {}), "severity": issue.level, "message": issue.message,
                "field": getattr(issue, "field", None) or "analysis",
            })
    return output
