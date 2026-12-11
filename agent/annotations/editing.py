"""Translate Reviewer fields while keeping typed records and their identities."""

from __future__ import annotations

from uuid import UUID, uuid5

from .comments import comment_form, edited_comments
from .legacy import FIELDS, analysis, legacy_id, legacy_range
from .source import TabletSource, reviewed_surface
from .validation import annotation_metadata, format_document


def editor_fields(alternative: dict) -> dict:
    fields = {key: alternative[key] for key in ("analysis", "pos", "gloss")}
    fields.update(
        comments=[comment_form(comment) for comment in alternative["comments"]],
        parallels="; ".join(alternative["parallels"]),
        links={},
    )
    for key in ("dulat", "glos"):
        reference = alternative[key]
        fields[key] = reference["label"]
        if "key" in reference:
            fields["links"][key] = reference
    if "richter" in alternative:
        fields["links"]["richter"] = alternative["richter"]
    return fields


def ordinary_word(source: TabletSource, item: dict) -> int | None:
    words = item.get("words", [])
    if len(words) != 1 or item["role"] != "primary" or "editedSurface" in item:
        return None
    word = source.words[words[0]["tokenId"]]
    target = item["target"]
    if target["start"] == word.point(0) and target["end"] == word.point(len(word.text)):
        return word.token
    return None


def editor_range(source: TabletSource, item: dict) -> dict:
    target = item["target"]
    first, last, _ = source.sort_key(item)
    matches = [
        (word, left, left + len(word.text)) for word in source.words.values()
        if (left := source.absolute(word.point(0))) < last and first < left + len(word.text)
    ]
    covered = [str(word.token) for word, _, _ in matches]
    attribution = item.get("attribution", {})
    value = {
        "id": item["id"], "tf_version": source.corpus["tfVersion"],
        "reference": target["start"]["line"], "text": target["exact"],
        "analyses": [editor_fields(row) for row in item["alternatives"]],
        "alternative_ids": [row["id"] for row in item["alternatives"]],
        "annotation_metadata": annotation_metadata(item),
        "reviewer": attribution.get("reviewer", ""), "updated": attribution.get("updated"),
    }
    if not matches:
        point = {"token": "", "offset": 0}
        return {**value, "start": point, "end": point, "uneditable": True}
    head, left, _ = matches[0]
    tail, right, _ = matches[-1]
    start = {"token": str(head.token), "offset": first - left}
    end = {"token": str(tail.token), "offset": last - right}
    value.update(start=start, end=end)
    if "editedSurface" in item:
        value["edited_surface"] = item["editedSurface"]
    if start["offset"] < 0 or end["offset"] > len(tail.text):
        value["uneditable"] = True
    if item["role"] == "primary":
        value["covers"] = covered
        if len(item.get("words", [])) > 1:
            value["replaces"] = [str(word["tokenId"]) for word in item["words"]]
    return value


def updated_alternatives(item: dict, original: dict | None, forms: list[dict], identifiers: list,
                         attribution: dict, offered_comments: list[dict] = ()) -> list[dict]:
    """The edited analyses. Comments on any analysis of the item, and offered ones, can be kept on any other."""
    if len(forms) != len(identifiers):
        raise ValueError("The analysis list changed. Reopen the edit.")
    before = {alt["id"]: alt for alt in original["alternatives"]} if original else {}
    known = [*(comment for alt in before.values() for comment in alt["comments"]), *offered_comments]
    allocated = set(before)
    used = set()
    rows = []
    namespace = UUID(item["id"])
    previous_fields = {key: editor_fields(row) for key, row in before.items()}
    for index, (form, identifier) in enumerate(zip(forms, identifiers)):
        comments = edited_comments(form["comments"], known, attribution.get("reviewer"), attribution.get("updated"))
        fields = {key: "" if key == "comment" else form[key] for key in FIELDS}
        proposed = analysis(fields, form.get("links", {}), comments)
        if identifier is not None:
            if not isinstance(identifier, str) or identifier not in before or identifier in used:
                raise ValueError("An analysis identifier changed. Reopen the edit.")
            used.add(identifier)
            if form["parallels"] == previous_fields[identifier]["parallels"]:
                proposed["parallels"] = before[identifier]["parallels"]
        else:
            matches = [key for key, old in previous_fields.items() if old == form]
            if len(matches) == 1:
                proposed = {key: value for key, value in before[matches[0]].items() if key != "id"}
            name = f"edit/{index}/{format_document(proposed)}"
            identifier = str(uuid5(namespace, name))
            while identifier in allocated:
                identifier = str(uuid5(namespace, identifier))
            allocated.add(identifier)
        rows.append({"id": identifier, **proposed})
    return rows


def edit_word(source, token, original, forms, identifiers, attribution, *, offered_comments=(),
              metadata=None) -> dict:
    word = source.words[token]
    if original is None:
        original_fields = {
            "id": str(legacy_id(source, [token])),
            "role": "primary",
            "target": source.target(word.point(0), word.point(len(word.text))),
            "words": [word.reference()],
        }
    else:
        original_fields = original
    # A word annotated for the first time starts from its TF language.
    resolved = annotation_metadata(original or source.word_metadata(token), overrides=metadata)
    return {
        **original_fields, **resolved, "attribution": attribution,
        "alternatives": updated_alternatives(
            original_fields, original, forms, identifiers, attribution, offered_comments,
        ),
    }


def edit_range(source, record, original) -> dict:
    forms = record["analyses"]
    identifiers = record["alternative_ids"]
    input = {key: record[key] for key in
             ("id", "tf_version", "start", "end", "reference", "text", "reviewer", "updated")}
    if record.get("replaces"):
        input["replaces"] = record["replaces"]
    elif "edited_surface" in record:
        input["edited_surface"] = record["edited_surface"]
    if original is not None and bool(record.get("replaces")) == bool(editor_range(source, original).get("replaces")):
        # The inline range editor edits analyses on the stored selection.
        candidate = {**original, "attribution": {"reviewer": record["reviewer"], "updated": record["updated"]}}
        if "edited_surface" in input:
            candidate["editedSurface"] = reviewed_surface(input["edited_surface"])
    else:
        candidate = legacy_range(source, {**input, "analyses": []})
    candidate.update(annotation_metadata(original or candidate, overrides=record.get("annotation_metadata")))
    candidate["alternatives"] = updated_alternatives(candidate, original, forms, identifiers, candidate["attribution"])
    return candidate
