"""Translate Reviewer fields while keeping typed records and their identities."""

from __future__ import annotations

from urllib.parse import urlencode
from uuid import UUID, uuid5

from .legacy import (
    FIELDS, analysis, comment_parts, is_web_citation, legacy_id, legacy_range, read_links, without_language_comment,
)
from .linguistics import projected_comment
from .source import TabletSource, reviewed_surface
from .validation import annotation_metadata, format_document


def comment_text(parts: list[dict]) -> str:
    """The comment as text for the edit field, with citations as Markdown links."""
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


def cleaned(alternative: dict) -> dict:
    return {**alternative, "comment": without_language_comment(alternative["comment"])}


def editor_fields(alternative: dict) -> dict:
    alternative = cleaned(alternative)
    fields = {key: alternative[key] for key in ("analysis", "pos", "gloss")}
    fields.update(
        comment=projected_comment(alternative, comment_text),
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


def editor_word_fields(values: list[str]) -> dict:
    comment, links = read_links(values[7])
    _, _, _, analysis_value, dulat, pos, gloss, _, glos, parallels = values
    return dict(analysis=analysis_value, dulat=dulat, pos=pos, gloss=gloss, comment=comment,
                glos=glos, parallels=parallels, links=links)


def edited_comment(parts, previous, reviewer, inherited=()):
    """Credit the reviewer with new text, except a comment taken over from the parser."""
    known = sorted({comment.strip() for comment in inherited} - {""}, key=len, reverse=True)

    def credited(new):
        text = comment_text(new)
        start = len(text) - len(text.lstrip())
        for comment in known:
            end = start + len(comment)
            if text.startswith(comment, start) and not text[end:end + 1].strip():
                if not text[end:].strip():
                    return new
                return comment_parts(text[:end]) + [{**part, "reviewer": reviewer} for part in comment_parts(text[end:])]
        return [{**part, "reviewer": reviewer} for part in new]

    if not reviewer:
        return parts
    text = comment_text(parts)
    baseline = comment_text(previous)
    if text == baseline:
        return previous
    # The stored comment can end in a space, which a "##" note leaves behind.
    baseline = baseline.rstrip()
    added = text[len(baseline):]
    if baseline and text.startswith(baseline) and not added[:1].strip():
        *kept, last = previous
        if last["kind"] == "text":
            last = {**last, "text": last["text"].rstrip()}
            kept += [last] if last["text"] else []
        else:
            kept.append(last)
        return kept + (credited(comment_parts(added)) if added.strip() else comment_parts(added))
    return credited(parts)


def updated_alternatives(item: dict, original: dict | None, forms: list[dict], identifiers: list,
                         reviewer: str | None, inherited_comments: tuple[str, ...] = ()) -> list[dict]:
    if len(forms) != len(identifiers):
        raise ValueError("The analysis list changed. Reopen the edit.")
    before = {alt["id"]: cleaned(alt) for alt in original["alternatives"]} if original else {}
    allocated = set(before)
    used = set()
    rows = []
    namespace = UUID(item["id"])
    previous_fields = {key: editor_fields(row) for key, row in before.items()}
    for index, (form, identifier) in enumerate(zip(forms, identifiers)):
        proposed = analysis({key: form[key] for key in FIELDS}, form.get("links", {}))
        if identifier is not None:
            if not isinstance(identifier, str) or identifier not in before or identifier in used:
                raise ValueError("An analysis identifier changed. Reopen the edit.")
            used.add(identifier)
            previous = before[identifier]
            old = previous_fields[identifier]
            if form["parallels"] == old["parallels"]:
                proposed["parallels"] = previous["parallels"]
            if form["comment"].partition("##")[0] == old["comment"].partition("##")[0]:
                proposed["comment"] = previous["comment"]
            else:
                proposed["comment"] = edited_comment(proposed["comment"], previous["comment"], reviewer, inherited_comments)
            if form["comment"].partition("##")[1:] == old["comment"].partition("##")[1:]:
                if "reviewNotes" in previous:
                    proposed["reviewNotes"] = previous["reviewNotes"]
        else:
            matches = [key for key, old in previous_fields.items() if old == form]
            if len(matches) == 1:
                proposed = {key: value for key, value in before[matches[0]].items() if key != "id"}
            else:
                proposed["comment"] = edited_comment(proposed["comment"], [], reviewer, inherited_comments)
            name = f"edit/{index}/{format_document(proposed)}"
            identifier = str(uuid5(namespace, name))
            while identifier in allocated:
                identifier = str(uuid5(namespace, identifier))
            allocated.add(identifier)
        rows.append({"id": identifier, **proposed})
    return rows


def edit_word(source, token, original, forms, identifiers, attribution, *, inherited_comments=(),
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
            original_fields, original, forms, identifiers, attribution.get("reviewer"), inherited_comments,
        ),
    }


def edit_range(source, record, original) -> dict:
    forms = record["analyses"]
    identifiers = record["alternative_ids"]
    input = {key: record[key] for key in
             ("id", "tf_version", "start", "end", "reference", "text", "reviewer", "updated", "analyses")}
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
        candidate = legacy_range(source, input)
    candidate.update(annotation_metadata(original or candidate, overrides=record.get("annotation_metadata")))
    candidate["alternatives"] = updated_alternatives(candidate, original, forms, identifiers, record["reviewer"])
    return candidate
