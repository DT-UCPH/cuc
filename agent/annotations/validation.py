"""Shared schema, source anchors, and canonical JSON formatting."""

from __future__ import annotations

from datetime import datetime
from functools import lru_cache
import json
from pathlib import Path
import re

from jsonschema import Draft202012Validator

from .lexemes import default_lexicon
from .readings import problem as reading_problem, word_analyses
from .source import TabletSource, normalized_surface


def strict_json(text: str):
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate JSON key {key!r}")
            result[key] = value
        return result

    def invalid_constant(value):
        raise ValueError(f"Invalid JSON number {value}")

    return json.loads(text, object_pairs_hook=unique_object, parse_constant=invalid_constant)


def format_document(document: dict) -> str:
    return json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n"


@lru_cache(maxsize=1)
def validator():
    path = Path(__file__).with_name("schema-v4.json")
    schema = strict_json(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


@lru_cache(maxsize=1)
def annotation_validator():
    """The rules for one annotation of a document."""
    schema = validator().schema
    return Draft202012Validator({"$schema": schema["$schema"], "$ref": "#/$defs/annotation", "$defs": schema["$defs"]})


@lru_cache(maxsize=50_000)
def annotation_schema_errors(text: str) -> tuple:
    """Where and how an annotation, given as JSON, breaks the schema. An edit leaves nearly all of them as they were."""
    return tuple((tuple(error.absolute_path), error.message)
                 for error in annotation_validator().iter_errors(json.loads(text)))


def schema_errors(document: dict) -> list[dict]:
    """The same errors as the schema gives for the whole document, without checking an annotation twice."""
    annotations = document.get("annotations")
    if not isinstance(annotations, list):
        found = [(tuple(error.absolute_path), error.message) for error in validator().iter_errors(document)]
    else:
        found = [(tuple(error.absolute_path), error.message)
                 for error in validator().iter_errors({**document, "annotations": []})]
        for index, annotation in enumerate(annotations):
            text = json.dumps(annotation, ensure_ascii=False, sort_keys=True)
            found += [(("annotations", index, *path), message) for path, message in annotation_schema_errors(text)]
    return [{"path": "/" + "/".join(map(str, path)), "message": message} for path, message in found]


def annotation_metadata(alternative=None, *, overrides=None):
    """The language and writing system of an analysis, or of a word in TF, with `overrides` applied."""
    fields = {"language": "language", "writingSystem": "writing system"}
    if overrides is not None and (not isinstance(overrides, dict) or overrides.keys() - fields.keys()):
        raise ValueError("Invalid language or writing system fields.")
    properties = validator().schema["$defs"]["alternative"]["properties"]
    values = {}
    for key, label in fields.items():
        field = properties[key]
        value = (overrides or {}).get(key, (alternative or {}).get(key, field["default"]))
        if value not in field["enum"]:
            raise ValueError(f"Choose a supported {label}.")
        values[key] = value
    return values


def has_offset(timestamp: str | None) -> bool:
    if timestamp is None:
        return True
    try:
        return datetime.fromisoformat(re.sub("Z$", "+00:00", timestamp)).utcoffset() is not None
    except ValueError:
        return False


def outdated_lexemes(document: dict) -> list[dict]:
    """Warnings about links to lexemes that were merged, and to senses no longer in use."""
    return [{"annotation": annotation["id"], "alternative": row["id"], "target": annotation["target"]["start"],
             "severity": "warning", "field": "lexemes", "message": message}
            for annotation in document["annotations"] for row in annotation["alternatives"]
            for part in word_analyses(row) for item in part.get("lexemes", [])
            if "id" in item and (message := default_lexicon().outdated(item))]


def validate_document(document, source: TabletSource | None = None) -> list[dict]:
    if not isinstance(document, dict) or type(document.get("schemaVersion")) is not int:
        return [{"message": "Expected a CUC annotation document with an integer schemaVersion"}]
    if document["schemaVersion"] in (1, 2, 3):
        return [{"message": f"Annotation schema version {document['schemaVersion']} is no longer used. "
                            "Convert the file with: python -m agent.annotations upgrade FILE"}]
    if document["schemaVersion"] != 4:
        return [{"message": f"Unsupported annotation schema version {document['schemaVersion']}"}]
    errors = schema_errors(document)
    if errors:
        return errors

    if source is not None and (document["tablet"] != source.tablet or document["corpus"] != source.corpus):
        return [{"message": "Annotation document and TF transcription snapshot differ"}]

    seen = set()
    last_key = None
    occupied_until = -1
    for annotation in document["annotations"]:
        target = annotation["target"]

        def issue(message):
            errors.append({"annotation": annotation["id"], "target": target["start"], "message": message})

        for identifier in [annotation["id"], *(alt["id"] for alt in annotation["alternatives"])]:
            if identifier in seen:
                issue(f"Duplicate identifier {identifier}")
            seen.add(identifier)

        if not has_offset(annotation.get("attribution", {}).get("updated")):
            issue("Attribution timestamp must include a UTC offset")
        if not all(has_offset(comment.get("created")) for row in annotation["alternatives"] for comment in row["comments"]):
            issue("Comment timestamp must include a UTC offset")

        for row in annotation["alternatives"]:
            if problem := reading_problem(annotation, row):
                issue(problem)
            for item in (item for part in word_analyses(row) for item in part.get("lexemes", [])):
                if "id" in item and (problem := default_lexicon().problem(item)):
                    issue(problem)

        if source is None:
            continue
        try:
            expected = source.target(target["start"], target["end"])
            if target != expected:
                issue("Selected text or surrounding context differs from the TF transcription")
            start, end, _ = key = source.sort_key(annotation)
            if last_key is not None and key < last_key:
                issue("Annotations must follow the tablet's reading order")
            last_key = key
            if start < occupied_until:
                issue("Annotations overlap")
            occupied_until = max(occupied_until, end)

            tokens = [word["tokenId"] for word in annotation["words"]]
            positions = [source.order[token] for token in tokens]
            if positions != list(range(positions[0], positions[0] + len(tokens))):
                issue("TF words must be consecutive and in reading order")
            first, last = source.words[tokens[0]], source.words[tokens[-1]]
            left, right = source.absolute(first.point(0)), source.absolute(last.point(len(last.text)))
            if not left <= start < end <= right or any(
                char.isalnum() for char in source.text[left:start] + source.text[end:right]
            ):
                issue("The selection does not cover the referenced TF words")
            for word in annotation["words"]:
                if normalized_surface(source.words[word["tokenId"]].surface) != normalized_surface(word["surface"]):
                    issue(f"Surface differs from TF word {word['tokenId']}")
        except (ValueError, KeyError) as exc:
            issue(str(exc))
    return errors
