"""Convert annotation documents of earlier schema versions.

In version 1 a comment was one text with credited parts. In versions 1 and 2 an analysis named
entries of DULAT, GlOS and Richter; since version 3 it names lexemes of the corpus lexicon. A "?" in
a field then said that nothing is known. Now the field is empty, and ``lexemes`` says why. Version 4 has
one annotation for each place, with every reading of it (``places.py``).
"""

from __future__ import annotations

from itertools import groupby
import re

from .lexemes import default_lexicon, filled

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


def upgrade_lexemes(alternative: dict) -> dict:
    """The lexemes for the dictionary entries of an older analysis, and the present ones for merged lexemes."""
    old = {key: alternative[key] for key in ("dulat", "glos", "richter") if key in alternative}
    if not old and "lexemes" not in alternative:
        return alternative
    result = {key: value for key, value in alternative.items() if key not in ("dulat", "glos", "richter", "lexemes")}
    meaning = alternative["pos"], alternative["gloss"]
    if "lexemes" in alternative:
        lexemes = default_lexicon().refreshed(alternative["lexemes"], *meaning)
    else:
        label = old.get("dulat", {}).get("label", "")
        references = {key: value for key, value in old.items() if key != "dulat" or "key" in value}
        lexemes = default_lexicon().resolve(label, *meaning, references)
    return result | ({"lexemes": lexemes} if lexemes else {})


def upgrade_comments(alternative: dict) -> dict:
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
    # Only version 4 divides an analysis into parts, and there is nothing to convert in it.
    alternatives = [row if "parts" in row else {**row, **{key: filled(row[key]) for key in ("analysis", "pos", "gloss")}}
                    for row in (upgrade_lexemes(upgrade_comments(row)) for row in item["alternatives"])]
    # A Git merge can leave old alternatives in a current file, so each one is looked at.
    return {**{key: value for key, value in item.items() if key not in METADATA},
            "alternatives": [{**row, **annotation_metadata({**shared, **row})} for row in alternatives]}


def upgrade_document(document: dict, source=None) -> dict:
    """The document in the current schema version. The result still has to be validated. ``source`` is the TF
    text of the tablet, needed only for a range over words without an analysis."""
    from .places import with_places
    if not isinstance(document, dict) or document.get("schemaVersion") not in (1, 2, 3, 4):
        return document
    try:
        return with_places({**document, "schemaVersion": 4, "annotations": [
            upgrade_item(item) for item in document["annotations"]]}, source)
    except (AttributeError, KeyError, TypeError) as exc:
        raise ValueError(f"Not a valid annotation document of schema version {document['schemaVersion']}") from exc
