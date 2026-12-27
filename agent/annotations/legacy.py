"""Import the reviewed TSV formats and the Reviewer's embedded records."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import re
from uuid import UUID, uuid5

from ..reviewed_schema import reviewed_record_error
from .upgrade import LANGUAGE_SENTENCE
from .comments import make_comments
from .lexemes import default_lexicon, dulat_label, filled, recorded_references
from .places import with_places
from .source import TabletSource, normalized_surface, place_id, reviewed_surface
from .validation import annotation_metadata, strict_json


RANGE_PREFIX = "# CUC-RANGE\t"
LINK_SUFFIX = re.compile(r"(?:^| )## CUC-LINKS (?=\{)")
MERGE = re.compile(r"^MERGE WITH THE (NEXT?|PREVIOUS)\b", re.IGNORECASE)
FIELDS = ("analysis", "dulat", "pos", "gloss", "comment", "glos", "parallels")


def read_links(text: str) -> tuple[str, dict]:
    markers = list(LINK_SUFFIX.finditer(text))
    if not markers:
        return text, {}
    marker = markers[-1]
    payload = strict_json(text[marker.end():])
    if not isinstance(payload, dict) or set(payload) != {"v", "refs"} or payload["v"] != 1:
        raise ValueError("Unknown dictionary link format")
    return text[:marker.start()], payload["refs"]


def analysis(fields: dict, links: dict, comments: list[dict] | None = None) -> dict:
    """One alternative. The comment column is read unless ``comments`` are given."""
    if (
        set(fields) != set(FIELDS)
        or any(not isinstance(value, str) for value in fields.values())
        or not isinstance(links, dict)
        or links.keys() - {"dulat", "glos", "richter"}
    ):
        raise ValueError("Invalid analysis fields or dictionary references")
    record: dict = {key: filled(fields[key]) for key in ("analysis", "pos", "gloss")}
    for source, link in links.items():
        if (
            not isinstance(link, dict)
            or set(link) != {"label", "key", "locator"}
            or any(not isinstance(value, str) or not value for value in link.values())
            or link["label"] != fields.get(source, link["label"])
        ):
            raise ValueError(f"{source} link does not match its label")
    # Richter's Hurrian glossary has no TSV column, only an explicit link.
    references = dict(links)
    if fields["glos"].strip():
        references.setdefault("glos", {"label": fields["glos"]})
    if fields["dulat"].strip() or references:
        record["lexemes"] = default_lexicon().resolve(fields["dulat"], fields["pos"], fields["gloss"], references)
    # A TSV of TF 0.4.0 from before December 2026 may hold the parser's sentence about the word's language.
    text = re.sub(r"\s*" + LANGUAGE_SENTENCE.pattern, "", fields["comment"]).strip()
    record["comments"] = make_comments(text) if comments is None else comments
    # The editor shows the list as one field, its items joined by "; ".
    record["parallels"] = [part.strip() for part in fields["parallels"].split(";") if part.strip()]
    return record


@dataclass(frozen=True)
class LegacyRow:
    line: int
    word: dict
    fields: dict
    links: dict

    @property
    def direction(self) -> str:
        match = MERGE.match(self.fields["comment"])
        if match is None:
            return ""
        return "previous" if match[1].lower() == "previous" else "next"

    def payload(self, without_merge_marker=False) -> dict:
        fields = dict(self.fields)
        if without_merge_marker and self.direction:
            comment = MERGE.sub("", fields["comment"], count=1)
            fields["comment"] = re.sub(r"^[ ]*[:.;]?[ ]*", "", comment, count=1)
        return analysis(fields, self.links)


def join_alternatives(first: list[dict], second: list[dict]) -> list[dict]:
    """Pair copied analyses and keep distinct whole-word variants on the range."""
    remaining = list(second)

    def entries(row):
        items = row.get("lexemes", [])
        return row["analysis"], dulat_label(row), recorded_references(items)

    def wording(row):
        return entries(row), row["pos"], row["gloss"], row["parallels"]

    pairs = {}
    for content in (wording, entries):
        for index, preferred in enumerate(first):
            if index in pairs:
                continue
            matches = [row for row in remaining if content(row) == content(preferred)]
            if len(matches) == 1:
                pairs[index] = (matches[0], content is wording)
                remaining.remove(matches[0])
            elif matches or content is entries:
                raise ValueError("Paired MERGE rows disagree on the analysis or its references")
    if remaining:
        raise ValueError("Paired MERGE rows have unmatched alternatives")

    joined = []
    for index, preferred in enumerate(first):
        matched, exact = pairs[index]
        comments = preferred["comments"] + [item for item in matched["comments"] if item not in preferred["comments"]]
        for row in (preferred,) if exact else (preferred, matched):
            variant = {**row, "comments": comments}
            if variant not in joined:
                joined.append(variant)
    return joined


def alternatives(annotation_id: UUID, records: list[dict]) -> list[dict]:
    return [
        {"id": str(uuid5(annotation_id, f"alternative/{index}")), **record}
        for index, record in enumerate(records, 1)
    ]


def legacy_id(source: TabletSource, token_ids: list[int]) -> UUID:
    return UUID(place_id(source.tablet, source.corpus["tfVersion"], token_ids))


def token_record(rows: list[LegacyRow]) -> LegacyRow:
    row = rows[0]
    if any(other.word != row.word for other in rows[1:]):
        raise ValueError(f"Alternatives for TF word {row.word['tokenId']} disagree on the sign span")
    return row


METADATA = ("language", "writingSystem")


def with_metadata(item: dict, metadata: dict) -> dict:
    """The annotation with `metadata` on each analysis that does not have its own language and writing system."""
    return {**item, "alternatives": [
        {**row, **annotation_metadata(metadata, overrides={key: row[key] for key in METADATA if key in row})}
        for row in item["alternatives"]]}


def range_tokens(source: TabletSource, record: dict) -> list[int]:
    first, last = source.words[int(record["start"]["token"])], source.words[int(record["end"]["token"])]
    return list(source.tokens[source.order[first.token]:source.order[last.token] + 1])


def legacy_range(source: TabletSource, record: dict) -> dict:
    required = {"id", "tf_version", "start", "end", "reference", "text", "analyses", "reviewer", "updated"}
    if not required <= record.keys() <= required | {"replaces", "edited_surface"}:
        raise ValueError("Unrecognized embedded range fields")
    if record["tf_version"] != source.corpus["tfVersion"]:
        raise ValueError("Range belongs to another TF version")
    annotation_id = UUID(record["id"])
    start, end = record["start"], record["end"]
    first, last = source.words[int(start["token"])], source.words[int(end["token"])]
    target = source.target(first.point(start["offset"]), last.point(end["offset"]))
    if target["exact"] != record["text"] or first.line != record["reference"]:
        raise ValueError("Range does not match the TF transcription")
    rows = [analysis({k: v for k, v in item.items() if k != "links"}, item.get("links", {}))
            for item in record["analyses"]]
    attribution = {"reviewer": record["reviewer"], "updated": record["updated"]}
    value = {
        "id": str(annotation_id), "role": "secondary", "target": target,
        "alternatives": alternatives(annotation_id, rows), "attribution": attribution,
    }
    replaces = list(map(int, record.get("replaces", [])))
    if replaces:
        expected = list(source.tokens[source.order[first.token]:source.order[last.token] + 1])
        edges = first.text[:start["offset"]] + last.text[end["offset"]:]
        if len(expected) < 2 or replaces != expected or any(char.isalnum() for char in edges):
            raise ValueError("Range replacement does not cover the declared words")
        value.update(role="primary", words=[source.words[token].reference() for token in replaces])
    elif "edited_surface" in record:
        value["editedSurface"] = reviewed_surface(record["edited_surface"])
    elif start["offset"] == 0 and end["offset"] == len(last.text):
        tokens = source.tokens[source.order[first.token]:source.order[last.token] + 1]
        value["words"] = [source.words[token].reference() for token in tokens]
    else:
        # Legacy ranges carried offsets but no separate edited reading.
        quote = target["exact"]
        if not all(char.isalpha() or char.isspace() for char in quote):
            raise ValueError("Partial range with editorial marks needs an explicit edited reading")
        value["editedSurface"] = reviewed_surface("".join(quote.split()))
    return with_metadata(value, source.words_metadata(range_tokens(source, record)))


def import_tablet(text: str, source: TabletSource) -> tuple[dict, list[dict]]:
    document = {
        "schemaVersion": 4, "tablet": source.tablet, "corpus": source.corpus, "annotations": [],
    }
    records: dict[int, list[LegacyRow]] = defaultdict(list)
    problems = []
    original = text.split("\n")
    line_ref = ""

    def error(number: int, message: str):
        problems.append({"line": number, "message": message, "input": original[number - 1]})

    for line, raw in enumerate(original, 1):
        try:
            if not raw.strip() or raw.lower().startswith("id\t"):
                continue
            if raw.startswith(RANGE_PREFIX):
                data = strict_json(raw[len(RANGE_PREFIX):])
                document["annotations"].append(legacy_range(source, data))
                continue
            if raw.startswith(("# KTU ", "# RIH ")):
                line_ref = raw[2:].split("\t", 1)[0]
                continue
            parts = raw.split("\t")
            problem = reviewed_record_error(parts)
            if problem:
                raise ValueError(problem)
            token, surface, span = parts[:3]
            word = source.words.get(int(token))
            if (
                word is None
                or word.line != line_ref
                or normalized_surface(word.surface) != normalized_surface(surface)
            ):
                raise ValueError(f"TF word {token} does not match {line_ref} and its surface")
            fields = dict(zip(FIELDS, parts[3:] + (["", ""] if len(parts) == 8 else [])))
            fields["comment"], links = read_links(fields["comment"])
            row = LegacyRow(line, {"tokenId": word.token, "surface": surface, "signSpan": span}, fields, links)
            row.payload()  # Surface bad metadata against its input line.
            records[word.token].append(row)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            error(line, str(exc))

    consumed = set()
    for token, rows in records.items():
        next_rows = [row for row in rows if row.direction == "next"]
        if not next_rows:
            continue
        adjacent = source.tokens[source.order[token] + 1:source.order[token] + 2]
        later = records.get(adjacent[0], []) if adjacent else []
        previous = [row for row in later if row.direction == "previous"]
        try:
            if not previous:
                raise ValueError("MERGE WITH THE NEXT has no paired row at the next TF word")
            left, right = source.words[token], source.words[adjacent[0]]
            first = [row.payload(without_merge_marker=True) for row in next_rows]
            second = [row.payload(without_merge_marker=True) for row in previous]
            joined = join_alternatives(first, second)
            annotation_id = legacy_id(source, [left.token, right.token])
            document["annotations"].append({
                "id": str(annotation_id),
                "role": "primary" if len(rows) == len(next_rows) and len(later) == len(previous) else "secondary",
                "target": source.target(left.point(0), right.point(len(right.text))),
                "words": [token_record(rows).word, token_record(later).word],
                "reconstruction": "legacy-combined-surface",
                "alternatives": alternatives(annotation_id, joined),
            })
            consumed.update(row.line for row in next_rows + previous)
        except ValueError as exc:
            error(next_rows[0].line, str(exc))

    failed_lines = {problem["line"] for problem in problems}
    for token, rows in records.items():
        for row in rows:
            if row.direction and row.line not in consumed and row.line not in failed_lines:
                error(row.line, "Unresolved MERGE row")
        remaining = [row for row in rows if not row.direction]
        if not remaining:
            continue
        try:
            record = token_record(remaining)
            word = source.words[token]
            annotation_id = legacy_id(source, [token])
            document["annotations"].append({
                "id": str(annotation_id), "role": "primary",
                "target": source.target(word.point(0), word.point(len(word.text))),
                "words": [record.word],
                "alternatives": alternatives(annotation_id, [row.payload() for row in remaining]),
            })
        except ValueError as exc:
            error(remaining[0].line, str(exc))
    # Each analysis of a word reads it in the language TF gives the word; ranges already carry theirs.
    document["annotations"] = [
        with_metadata(item, source.words_metadata([word["tokenId"] for word in item["words"]])
                      if "words" in item else annotation_metadata())
        for item in sorted(document["annotations"], key=source.sort_key)
    ]
    problems.sort(key=lambda entry: entry["line"])
    # The rows above are read as they were written: words, and ranges beside them.
    return with_places(document, source), problems
