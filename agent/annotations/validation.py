"""Shared schema, source anchors, and canonical JSON formatting."""

from __future__ import annotations

from datetime import datetime
from functools import lru_cache
import json
from pathlib import Path
import re

from jsonschema import Draft202012Validator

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
    path = Path(__file__).with_name("schema-v2.json")
    schema = strict_json(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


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


def validate_document(document, source: TabletSource | None = None) -> list[dict]:
    if not isinstance(document, dict) or type(document.get("schemaVersion")) is not int:
        return [{"message": "Expected a CUC annotation document with an integer schemaVersion"}]
    if document["schemaVersion"] == 1:
        return [{"message": "Annotation schema version 1 is no longer used. "
                            "Convert the file with: python -m agent.annotations upgrade FILE"}]
    if document["schemaVersion"] != 2:
        return [{"message": f"Unsupported annotation schema version {document['schemaVersion']}"}]
    errors = [
        {"path": "/" + "/".join(map(str, error.absolute_path)), "message": error.message}
        for error in validator().iter_errors(document)
    ]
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
            if annotation["role"] == "primary":
                if start < occupied_until:
                    issue("Primary annotations overlap")
                occupied_until = max(occupied_until, end)

            words = annotation.get("words", [])
            if words:
                tokens = [word["tokenId"] for word in words]
                positions = [source.order[token] for token in tokens]
                if positions != list(range(positions[0], positions[0] + len(tokens))):
                    issue("TF words must be consecutive and in reading order")
                first, last = (source.words[tokens[0]], source.words[tokens[-1]])
                left = source.absolute(first.point(0))
                right = source.absolute(last.point(len(last.text)))
                if not left <= start < end <= right or any(
                    char.isalnum() for char in source.text[left:start] + source.text[end:right]
                ):
                    issue("Selected range does not cover the referenced TF words")
                for word in words:
                    surface = source.words[word["tokenId"]].surface
                    if normalized_surface(surface) != normalized_surface(word["surface"]):
                        issue(f"Surface differs from TF word {word['tokenId']}")
        except (ValueError, KeyError) as exc:
            issue(str(exc))
    return errors
