"""Compatibility projection for tools which still consume word-aligned TSV."""

from __future__ import annotations

import re
from urllib.parse import urlencode

from .legacy import is_web_citation
from .linguistics import HEADER, projected_comment
from .source import TabletSource
from .validation import annotation_metadata


def comment_text(parts: list[dict]) -> str:
    output = []
    for part in parts:
        if part["kind"] == "text":
            output.append(part["text"])
        else:
            label = part["text"].replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")
            locator = part["locator"]
            if part["source"] == "web" and set(locator) == {"url"} and is_web_citation(locator["url"]):
                href = locator["url"]
            else:
                query = urlencode(sorted(locator.items()))
                href = "cuc-source:" + part["source"] + ("?" + query if query else "")
            output.append(f"[{label}]({href})")
    return "".join(output)


def export_tablet(document: dict, source: TabletSource) -> tuple[str, list[dict]]:
    lines = [HEADER + "\tGlOS\tparallels"]
    losses = []
    last_line = None
    defaults = annotation_metadata()
    for annotation in document["annotations"]:
        target = annotation["target"]
        key = (target["start"]["line"], target["start"]["occurrence"])

        def loss(message):
            losses.append({"annotation": annotation["id"], "target": target["start"], "message": message})

        words = annotation.get("words", [])
        if len(words) != 1 or annotation["role"] != "primary" or "editedSurface" in annotation:
            loss("Omitted annotation that has no independent whole-word TSV row")
            continue
        word = source.words[words[0]["tokenId"]]
        if target["start"] != word.point(0) or target["end"] != word.point(len(word.text)):
            loss("Omitted annotation with a partial-word target")
            continue
        if "attribution" in annotation:
            loss("TSV retains the analysis but omits its attribution")
        if annotation_metadata(annotation) != defaults:
            loss("TSV omits the annotation's language and writing system")
        for alt in annotation["alternatives"]:
            if any("key" in alt[name] for name in ("dulat", "glos")):
                loss(f"Alternative {alt['id']} retains dictionary labels but omits entry keys")
            if "richter" in alt:
                loss(f"Alternative {alt['id']} loses its link to the Hurrian glossary")
            comment = projected_comment(alt, comment_text)
            if re.search(r"[\x00-\x1f\x7f\x85\u2028\u2029]", comment):
                loss(f"Omitted alternative {alt['id']} with a multiline or tabbed comment")
                continue
            if key != last_line:
                lines.append("# " + key[0] + "\t" * 9)
                last_line = key
            lines.append("\t".join((
                str(word.token), words[0]["surface"], words[0]["signSpan"], alt["analysis"],
                alt["dulat"]["label"], alt["pos"], alt["gloss"], comment, alt["glos"]["label"],
                "; ".join(alt["parallels"]),
            )))
    return "\n".join(lines) + "\n", losses
