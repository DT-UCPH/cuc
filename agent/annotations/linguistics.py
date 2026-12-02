"""Apply the CUC morphology linter to typed annotations."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile


HEADER = "id\tsurface form\tsign span\tmorphological parsing\tDULAT\tPOS\tgloss\tcomments"


def projected_comment(alternative: dict, render) -> str:
    published = render(alternative["comment"])
    notes = alternative.get("reviewNotes")
    return published + ("##" + " ".join(map(render, notes)) if notes else "")


def comment_labels(parts: list[dict]) -> str:
    return "".join(part["text"] for part in parts)


def lint_rows(annotations: list[dict]) -> tuple[str, dict]:
    lines = [HEADER]
    locations = {}
    last_reference = None
    for ordinal, annotation in enumerate(annotations, 1):
        target = annotation["target"]["start"]
        reference = (target["line"], target["occurrence"])
        if reference != last_reference:
            lines.append("# " + target["line"])
            last_reference = reference
        words = annotation.get("words", [])
        if "editedSurface" in annotation:
            surface = annotation["editedSurface"]
            sign_span = ""
        else:
            surface = "".join(word["surface"].strip() for word in words)
            # Keep the legacy paired-row reconstruction convention.
            sign_span = "" if annotation.get("reconstruction") else "".join(
                word["signSpan"] for word in words
            )
        for alternative in annotation["alternatives"]:
            # Citation metadata is immaterial to linguistic checks. Retain its
            # printed label where it occurs in the prose.
            comment = projected_comment(alternative, comment_labels)
            fields = [
                str(ordinal), surface, sign_span, alternative["analysis"], alternative["dulat"]["label"],
                alternative["pos"], alternative["gloss"], comment,
            ]
            # The linter's row API uses a single physical line per variant.
            # This projection is ephemeral and does not modify the JSON text.
            lines.append("\t".join(" ".join(field.splitlines()).replace("\t", " ") for field in fields))
            locations[len(lines)] = {
                "annotation": annotation["id"], "target": target, "alternative": alternative["id"],
            }
    return "\n".join(lines) + "\n", locations


def lint_morphology(document: dict) -> list[dict]:
    # The existing standalone linter imports other agent modules by name.
    agent_dir = Path(__file__).resolve().parents[1]
    if str(agent_dir) not in sys.path:
        sys.path.insert(0, str(agent_dir))
    from linter.lint import (
        lint_file, load_generic_override_analyses, load_generic_override_lexemes,
        load_onomastic_override_pos,
    )

    generic_path = agent_dir / "data_sources" / "generic_parsing_overrides.tsv"
    lexemes = load_generic_override_lexemes(generic_path)
    analyses = load_generic_override_analyses(generic_path)
    onomastics = load_onomastic_override_pos(agent_dir / "data_sources" / "onomastic_gloss_overrides.tsv")
    primary = [item for item in document["annotations"] if item["role"] == "primary"]
    secondary = [[item] for item in document["annotations"] if item["role"] == "secondary"]
    output = []
    with tempfile.TemporaryDirectory(prefix="cuc-lint-") as directory:
        path = Path(directory) / f"{document['tablet']}.tsv"
        for group in [primary, *secondary]:
            if not group:
                continue
            content, locations = lint_rows(group)
            path.write_text(content, encoding="utf-8")
            issues = lint_file(
                path, {}, {}, {}, {}, {}, None, None, db_checks=False,
                generic_override_lexemes=lexemes, generic_override_analyses=analyses,
                onomastic_override_pos=onomastics,
            )
            for issue in issues:
                output.append({
                    **locations.get(issue.line_no, {}), "severity": issue.level, "message": issue.message,
                    "field": getattr(issue, "field", None) or "analysis",
                })
    return output
