"""Translate Reviewer fields while keeping typed records and their identities."""

from __future__ import annotations

import re
from uuid import UUID, uuid5

from .comments import comment_form, edited_comments
from .lexemes import chosen_lexemes, default_lexicon, dulat_label, edited_lexemes, filled, recorded_references
from .legacy import FIELDS, analysis
from .readings import (
    combined, every_letter, letters, normalized, packed, problem, separated, source_reading, unpacked)
from .source import TabletSource, place_id
from .validation import annotation_metadata, format_document


def editor_fields(alternative: dict) -> dict:
    """The fields of an analysis in one row. The words of a reading with several stand beside each other in it."""
    alternative = packed(alternative)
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


def annotations_of(document: dict, tokens) -> list[dict]:
    """The annotations of these TF words, in reading order."""
    wanted = {int(token) for token in tokens}
    return [item for item in document["annotations"] if wanted & {word["tokenId"] for word in item["words"]}]


def neighbours(source: TabletSource, tokens: list[int], count: int = 3) -> list[list[int]]:
    """The runs of TF words that contain these ones, shortest first."""
    first, last = source.order[tokens[0]], source.order[tokens[-1]]
    runs = [(left, right) for left in range(max(0, first - count), first + 1)
            for right in range(last, min(len(source.tokens), last + count + 1))]
    return [list(source.tokens[left:right + 1])
            for left, right in sorted(runs, key=lambda run: (run[1] - run[0], first - run[0]))]


def tokens_of_reading(source: TabletSource, tokens: list[int], reading: str) -> list[int]:
    """The TF words that a reading typed at some of them covers: ``inbb`` typed at ``in`` covers ``bb`` too.

    The letters decide. A reading that ends in all the letters of the next word, or begins with all those of
    the word before, covers that word, unless the words it was typed at have these letters themselves.
    """
    typed = every_letter(reading)

    def spelled(run):
        return "".join(every_letter(source.words[token].surface) for token in run)

    own = spelled(tokens)
    if not typed or typed == own:
        return tokens
    runs = neighbours(source, tokens)
    for run in runs:
        if spelled(run) == typed:
            return run
    # An edition may omit the length of an initial lacuna, e.g. [xxxxxxxxxxx]tbʿ + ṯ
    # read as ⸢t⸣bʿṯ. Require every surviving letter and the complete following word.
    gap = re.match(r"\s*\[(x+)\]", source.words[tokens[0]].sign_span)
    if gap and own.startswith(gap[1]) and len(own) > len(gap[1]):
        for run in runs[1:]:
            if run[0] == tokens[0] and spelled(run) == gap[1] + typed:
                return run
    for run in runs[1:]:
        before, after = spelled(run[:run.index(tokens[0])]), spelled(run[run.index(tokens[-1]) + 1:])
        if (len(before + after) > 1 and typed.startswith(before) and typed.endswith(after)
                and len(typed) > len(before + after)
                and not (after and own.endswith(after)) and not (before and own.startswith(before))):
            return run
    return tokens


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


def place_of(source: TabletSource, tokens: list[int], originals: list[dict]) -> dict:
    """One annotation for these TF words with the analyses that the file has for them, together."""
    words = [source.words[token] for token in tokens]
    identifier = place_id(source.tablet, source.corpus["tfVersion"], tokens)
    place = {"id": identifier,
             "target": source.target(words[0].point(0), words[-1].point(len(words[-1].text))),
             "words": [word.reference() for word in words], "alternatives": []}
    if len(originals) == 1 and [word["tokenId"] for word in originals[0]["words"]] == tokens:
        return originals[0]
    known = {word["tokenId"]: item for item in originals for word in item["words"]}
    if not known or any(word["tokenId"] not in tokens for item in originals for word in item["words"]):
        return place
    items: list[dict] = []
    for word in words:
        item = known.get(word.token)
        if item is None:
            items.append({"words": [word.reference()], "alternatives": [{
                "id": identifier, **source.word_metadata(word.token), "analysis": "", "pos": "", "gloss": "",
                "comments": [], "parallels": []}]})
        elif item not in items:
            items.append(item)
    return {**place, "words": [word for item in items for word in item["words"]],
            "alternatives": combined(items, UUID(identifier))}


def words_apart(source: TabletSource, place: dict, originals: list[dict]) -> list[dict] | None:
    """An annotation for each TF word, when no analysis of the place joins or divides them."""
    analyses = separated(place)
    if analyses is None:
        return None
    owners = {format_document(comment): word["tokenId"] for item in originals if len(item["words"]) == 1
              for word in item["words"] for row in item["alternatives"] for comment in row["comments"]}
    before = {item["words"][0]["tokenId"]: item for item in originals if len(item["words"]) == 1}
    remarks = [comment for row in analyses[0] for comment in row["comments"]]
    result = []
    for word, rows in zip(place["words"], analyses):
        token = word["tokenId"]
        own = [comment for comment in remarks if owners.get(format_document(comment)) == token]
        if token == place["words"][0]["tokenId"]:
            rows = [{**row, "comments": [comment for comment in row["comments"]
                                         if owners.get(format_document(comment), token) == token]} for row in rows]
        elif own:
            rows = [{**rows[0], "comments": [comment for index, comment in enumerate(own) if comment not in own[:index]]},
                    *rows[1:]]
        rows = [row for index, row in enumerate(rows) if row not in rows[:index]]
        identifier = place_id(source.tablet, source.corpus["tfVersion"], [token])
        identifier = before[token]["id"] if token in before else identifier
        item = source.words[token]
        result.append({
            "id": identifier, "target": source.target(item.point(0), item.point(len(item.text))), "words": [word],
            "attribution": place["attribution"], "alternatives": [
                {"id": str(uuid5(UUID(identifier), f"apart/{index}/{format_document(row)}")), **row}
                for index, row in enumerate(rows)]})
    return result


def edit_place(source: TabletSource, tokens: list[int], originals: list[dict], forms: list[dict], identifiers: list,
               attribution: dict, *, offered_comments=(), metadata=None) -> list[dict]:
    """The annotations that take the place of ``originals`` (``annotations_of``) when a reviewer saves ``forms``
    for these TF words. A form has the ``reading`` of its analysis; without it the TF words are read as they are."""
    original = place_of(source, tokens, originals)
    own = source_reading(original["words"])
    readings = [normalized(form.get("reading") or own) for form in forms]
    if len(tokens) > 1:
        whole = every_letter(own)
        for reading in readings:
            if letters(reading) != whole and every_letter(reading) in (
                    every_letter(source.words[token].surface) for token in tokens):
                raise ValueError(f"“{reading}” leaves out a word. To read {own} as separate words, "
                                 "write them with a space between them.")
    rows = updated_alternatives(
        original, {**original, "alternatives": [packed(row) for row in original["alternatives"]]},
        [{key: value for key, value in form.items() if key != "reading"} for form in forms], identifiers,
        attribution, offered_comments, metadata, source.words_metadata(tokens))
    rows = [{**{key: value for key, value in row.items() if key != "reading"},
             **({} if len(tokens) == 1 and reading == own else {"reading": reading})}
            for row, reading in zip(rows, readings)]
    place = {**original, "attribution": attribution, "alternatives": [unpacked(row) for row in rows]}
    for row in place["alternatives"]:
        if message := problem(place, row):
            raise ValueError(message + ".")
    return words_apart(source, place, originals) or [place]


def tokens_of_readings(source: TabletSource, document: dict, tokens: list[int], readings: list[str]) -> list[int]:
    """The TF words of the place, once the readings typed at some of its words are saved."""
    covered = {token for reading in readings for token in tokens_of_reading(source, tokens, reading)} | set(tokens)
    for item in annotations_of(document, covered):
        words = [word["tokenId"] for word in item["words"]]
        if outside := [source.words[token].surface for token in words if token not in covered]:
            raise ValueError(f"{' '.join(source.words[token].surface for token in words)} is read together. "
                             f"Write {' '.join(outside)} in this reading too, or divide the words there first.")
    return sorted(covered, key=source.order.__getitem__)


def save_place(source: TabletSource, document: dict, tokens: list[int], forms: list[dict], identifiers: list,
               attribution: dict, *, offered_comments=(), metadata=None) -> tuple[list[dict], list[dict]]:
    """The annotations that a save replaces and those that replace them.

    A reading can reach over a neighbouring word. The analyses that do not reach so far then stay beside it,
    with every analysis of that word. When no analysis stays, the comments on the neighbour go to the first one
    that covers it."""
    own = annotations_of(document, tokens)
    values = analysis_metadata(metadata, len(forms))
    readings = [form.get("reading") or "" for form in forms]
    place = tokens_of_readings(source, document, tokens, readings)
    if place == tokens:
        return own, edit_place(source, tokens, own, forms, identifiers, attribution,
                               offered_comments=offered_comments, metadata=values)
    originals = annotations_of(document, place)
    others = [item for item in originals if item not in own]
    wide = [len(tokens_of_reading(source, tokens, reading)) > len(tokens) for reading in readings]

    def chosen(items, reach):
        return [item for item, reaches in zip(items, wide) if reaches is reach]

    kept = chosen(forms, False)
    near = edit_place(source, tokens, own, kept, chosen(identifiers, False), attribution,
                      offered_comments=offered_comments, metadata=chosen(values, False)) if kept else []
    base = sorted([*near, *others], key=source.sort_key) if kept else originals
    before = place_of(source, place, base)
    new_forms = [dict(form) for form in chosen(forms, True)]
    if not kept:
        known = [comment_form(comment) for item in others for row in item["alternatives"] for comment in row["comments"]]
        new_forms[0]["comments"] = [*new_forms[0]["comments"], *(
            comment for index, comment in enumerate(known)
            if comment not in new_forms[0]["comments"] and comment not in known[:index])]
    rows = before["alternatives"] if kept else []
    beside = [{**editor_fields(row), "reading": row["reading"]} for row in rows]
    available = {row["id"] for row in before["alternatives"]} - {row["id"] for row in rows}
    new_identifiers = [identifier if identifier in available else None for identifier in chosen(identifiers, True)]
    first = wide[0]
    order = (lambda new, old: [*new, *old]) if first else (lambda new, old: [*old, *new])
    offered = [*offered_comments, *(comment for item in originals for row in item["alternatives"] for comment in row["comments"])]
    return originals, edit_place(
        source, place, [before], order(new_forms, beside), order(new_identifiers, [row["id"] for row in rows]),
        attribution, offered_comments=offered, metadata=order(chosen(values, True), [None] * len(rows)))
