"""Translate Reviewer fields while keeping typed records and their identities."""

from __future__ import annotations

from uuid import UUID, uuid5

from .comments import comment_form, edited_comments
from .lexemes import chosen_lexemes, default_lexicon, dulat_label, edited_lexemes, filled, recorded_references
from .legacy import FIELDS, analysis, legacy_id, legacy_range, range_tokens
from .source import TabletSource, reviewed_surface
from .validation import annotation_metadata, format_document


def editor_fields(alternative: dict) -> dict:
    fields = {key: alternative[key] for key in ("analysis", "pos", "gloss")}
    fields.update(
        comments=[comment_form(comment) for comment in alternative["comments"]],
        parallels="; ".join(alternative["parallels"]),
        links={},
    )
    # GlOS shows only what a reviewer entered. The lexicon's own links to it are not part of the analysis.
    references = recorded_references(alternative.get("lexemes", []))
    fields["lexemes"] = alternative.get("lexemes", [])
    fields["dulat"] = filled(dulat_label(alternative))
    fields["glos"] = references.get("glos", {}).get("label", "")
    fields["links"] = {source: reference for source, reference in references.items() if "key" in reference}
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
        "analysis_metadata": [annotation_metadata(row) for row in item["alternatives"]],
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


def analysis_metadata(metadata, count: int) -> list:
    """One language and writing system per analysis, None where the analysis keeps its own.
    A single mapping applies to every analysis."""
    if metadata is None or isinstance(metadata, dict):
        return [metadata] * count
    if not isinstance(metadata, list) or len(metadata) != count:
        raise ValueError("The analysis list changed. Reopen the edit.")
    return metadata


def updated_alternatives(item: dict, original: dict | None, forms: list[dict], identifiers: list,
                         attribution: dict, offered_comments: list[dict] = (), metadata=None,
                         default: dict | None = None) -> list[dict]:
    """The edited analyses. Comments on any analysis of the item, and offered ones, can be kept on any other.
    Each analysis has its own language and writing system: the one given in `metadata`, else its own,
    else `default`."""
    if len(forms) != len(identifiers):
        raise ValueError("The analysis list changed. Reopen the edit.")
    metadata = analysis_metadata(metadata, len(forms))
    before = {alt["id"]: alt for alt in original["alternatives"]} if original else {}
    known = [*(comment for alt in before.values() for comment in alt["comments"]), *offered_comments]
    allocated = set(before)
    used = set()
    rows = []
    namespace = UUID(item["id"])
    previous_fields = {key: editor_fields(row) for key, row in before.items()}
    for index, (form, identifier, values) in enumerate(zip(forms, identifiers, metadata)):
        comments = edited_comments(form["comments"], known, attribution.get("reviewer"), attribution.get("updated"))
        chosen = "lexemes" in form
        links = {key: link for key, link in form.get("links", {}).items() if key == "richter" or not chosen}
        fields = {key: "" if key == "comment" or chosen and key in ("dulat", "glos") else form[key] for key in FIELDS}
        proposed = analysis(fields, links, comments)
        if identifier is not None and (not isinstance(identifier, str) or identifier not in before or identifier in used):
            raise ValueError("An analysis identifier changed. Reopen the edit.")
        proposed = {**annotation_metadata(before.get(identifier) or default, overrides=values), **proposed}
        if identifier is not None:
            used.add(identifier)
            previous = previous_fields[identifier]
            if form["parallels"] == previous["parallels"]:
                proposed["parallels"] = before[identifier]["parallels"]
            old = before[identifier].get("lexemes", [])
            # An editor looks up the DULAT entry of a label by itself. That is not an edit.
            links = {source: link for source, link in links.items()
                     if source != "dulat" or not default_lexicon().says(old, source, link)}
            lexemes = chosen_lexemes(form["lexemes"], links, attribution.get("reviewer")) if chosen else edited_lexemes(
                old, proposed.pop("lexemes", []),
                {"dulat": fields["dulat"], "glos": fields["glos"], "links": links}
                == {key: previous[key] for key in ("dulat", "glos", "links")},
                all(filled(form[key]) == previous[key] for key in ("pos", "gloss")))
            proposed.pop("lexemes", None)
            if lexemes:
                proposed["lexemes"] = lexemes
        else:
            matches = [key for key, old in previous_fields.items() if old == form]
            if len(matches) == 1:
                proposed = {key: value for key, value in before[matches[0]].items() if key != "id"}
                proposed.update(annotation_metadata(proposed, overrides=values))
            if chosen:
                proposed.pop("lexemes", None)
                if lexemes := chosen_lexemes(form["lexemes"], links, attribution.get("reviewer")):
                    proposed["lexemes"] = lexemes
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
    # A new analysis reads the word in its TF language unless it is given another.
    return {
        **original_fields, "attribution": attribution,
        "alternatives": updated_alternatives(
            original_fields, original, forms, identifiers, attribution, offered_comments,
            metadata, source.word_metadata(token),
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
    candidate["alternatives"] = updated_alternatives(
        candidate, original, forms, identifiers, candidate["attribution"],
        metadata=record.get("analysis_metadata"), default=source.words_metadata(range_tokens(source, record)))
    return candidate
