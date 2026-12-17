"""Convert annotation documents of schema version 1, where a comment was one text with credited parts."""

from __future__ import annotations

from itertools import groupby
import re

# The parser of TF 0.4.0 first wrote the language of a word here. It is in the word's own field.
LANGUAGE_SENTENCE = re.compile(r"No Ugaritic analysis \((?:Hurrian|Akkadian|language unassigned)\)\.")


def split_comment(parts: list[dict], internal: bool) -> list[dict]:
    comments = []
    for author, group in groupby(parts, key=lambda part: part.get("reviewer")):
        content = [{key: value for key, value in part.items() if key != "reviewer"} for part in group]
        for index, strip in ((0, str.lstrip), (-1, str.rstrip)):
            if content and content[index]["kind"] == "text":
                content[index]["text"] = strip(content[index]["text"])
                if not content[index]["text"]:
                    del content[index]
        if content and (author or not LANGUAGE_SENTENCE.fullmatch("".join(part["text"] for part in content))):
            comments.append({**({"author": author} if author else {}), **({"internal": True} if internal else {}),
                             "content": content})
    return comments


def upgrade_alternative(alternative: dict) -> dict:
    """A Git merge can leave old alternatives in a current file, so each one is looked at."""
    if "comment" not in alternative or "comments" in alternative:
        return alternative
    result = {key: value for key, value in alternative.items() if key not in ("comment", "reviewNotes")}
    result["comments"] = split_comment(alternative["comment"], False)
    for note in alternative.get("reviewNotes", []):
        result["comments"] += split_comment(note, True)
    return result


METADATA = ("language", "writingSystem")


def upgrade_item(item: dict) -> dict:
    """An annotation whose language and writing system are its analyses'. Early files of schema 2 had
    them on the annotation; schema 1 files had them there or nowhere, which meant Ugaritic, alphabetic."""
    from .validation import annotation_metadata
    shared = {key: item[key] for key in METADATA if key in item}
    alternatives = [upgrade_alternative(row) for row in item["alternatives"]]
    return {**{key: value for key, value in item.items() if key not in METADATA},
            "alternatives": [{**row, **annotation_metadata({**shared, **row})} for row in alternatives]}


def upgrade_document(document: dict) -> dict:
    """The document in the current schema version. The result still has to be validated."""
    if not isinstance(document, dict) or document.get("schemaVersion") not in (1, 2):
        return document
    try:
        return {**document, "schemaVersion": 2, "annotations": [upgrade_item(item) for item in document["annotations"]]}
    except (AttributeError, KeyError, TypeError) as exc:
        raise ValueError(f"Not a valid annotation document of schema version {document['schemaVersion']}") from exc
