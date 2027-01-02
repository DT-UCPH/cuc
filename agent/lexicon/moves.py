"""Correct which lexeme the articles of a dictionary belong to, from a list that a person or a preliminary pass wrote.

Each item of the list gives its reason in ``note`` and does one of these:

- ``move``, a list of ``[source, key]``, and ``to``: the articles are about this lexeme, or this sense of it.
  ``uncertain`` leaves the links for a person to look at.
- ``move`` and ``lexeme``: the articles are about a word the lexicon does not have yet. It is written as in ``additions``.
- ``merge`` and ``into``: the first lexeme repeats the second one. It becomes a redirect and gives up its links.
"""

from __future__ import annotations

from .additions import new_document
from .model import new_lexeme_id

KEPT = ("source", "key", "label", "page")


def apply_moves(documents: dict[str, dict], moves: list[dict], by: str) -> list[str]:
    """Correct the lexicon in place and return the ids of the new lexemes.

    What is already as the list says is left alone, so a list can be applied again after it has grown.
    """
    made = []
    for item in moves:
        if "merge" in item:
            _merge(documents, item["merge"], item["into"], item["note"])
        else:
            made += _move(documents, item, by)
    return made


def _move(documents, item, by):
    found = [(document, link) for source, key in item["move"] for document, link in _holders(documents, source, key)]
    if "lexeme" in item:
        wanted = item["lexeme"]
        holders = {document["id"] for document, _ in found}
        if len(holders) == 1:
            holder = documents[holders.pop()]
            if holder["lemma"] == wanted["lemma"] and holder["senses"][0].get("gloss") == wanted.get("gloss"):
                return []
        identifier = new_lexeme_id(documents)
        target = documents[identifier] = new_document(identifier, wanted, [], by)
        sense, made = None, [identifier]
    else:
        target, sense, made = *_target(documents, item["to"]), []
    for source, key in item["move"]:
        links = [link for document, link in found if (link["source"], link["key"]) == (source, key)]
        here = [link for link in target["sources"] if (link["source"], link["key"]) == (source, key)]
        if here and len(links) == 1 and here[0].get("sense") == sense:
            continue
        moved = {field: links[0][field] for field in KEPT if field in links[0]}
        moved |= {"decided": "review" if item.get("uncertain") else "reviewed", "by": by, "note": item["note"]}
        if sense:
            moved["sense"] = sense
        for document, link in found:
            if (link["source"], link["key"]) == (source, key):
                document["sources"].remove(link)
        target["sources"].append(moved)
    return made


def _holders(documents, source, key):
    held = [(document, link) for document in documents.values() for link in document.get("sources", [])
            if (link["source"], link["key"]) == (source, key)]
    if not held:
        raise ValueError(f"No lexeme is linked to {source} {key}")
    return held


def _target(documents, name):
    identifier = name if name in documents else name.rpartition("-")[0]
    document = documents.get(identifier, {})
    if "sources" not in document:
        raise ValueError(f"{name} is not a lexeme")
    if name != identifier and name not in [sense["id"] for sense in document["senses"]]:
        raise ValueError(f"{identifier} has no sense {name}")
    return document, name if name != identifier else None


def _merge(documents, identifier, into, note):
    target, _ = _target(documents, into)
    document = documents.get(identifier)
    if document is None:
        raise ValueError(f"{identifier} is not a lexeme")
    if document.get("mergedInto") == into:
        return
    if "mergedInto" in document or identifier == into:
        raise ValueError(f"{identifier} cannot be merged into {into}")
    known = {(link["source"], link["key"]) for link in target["sources"]}
    for link in document["sources"]:
        if (link["source"], link["key"]) not in known:
            target["sources"].append({field: value for field, value in link.items() if field != "sense"})
    categories = target.get("categories", []) + document.get("categories", [])
    if categories:
        target["categories"] = [item for index, item in enumerate(categories) if not any(
            all(item[field] == other[field] for field in ("source", "number", "entry")) for other in categories[:index])]
    for other in documents.values():
        if other.get("mergedInto") == identifier:
            other["mergedInto"] = into
        if identifier in other.get("variants", []):
            _set_variants(other, {*other["variants"], into} - {identifier, other["id"]})
    _set_variants(target, {*target.get("variants", []), *document.get("variants", [])} - {identifier, into})
    documents[identifier] = {"id": identifier, "mergedInto": into, "note": note}


def _set_variants(document, variants):
    if variants:
        document["variants"] = sorted(variants)
    else:
        document.pop("variants", None)
