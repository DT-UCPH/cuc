"""Add the words of a dictionary of another language, from a list that a person or a preliminary pass wrote.

Each item of the list is about one word:

- ``source`` and ``articles``: the dictionary and its articles on the word, each with ``key``, ``label`` and ``page``.
- ``lexeme``: the new lexeme, with ``language``, ``lemma`` and, where known, ``homonym``, ``pos``, ``gloss`` and the
  ``uncertain`` fields. Its ``variants`` are lemmas of the same list.
- ``links``: lexemes that the lexicon has already and that the articles are about too.
- ``note``: why a person has to look at the links, or why there is no lexeme. ``decision`` says the latter in one word,
  as in ``unlinked-v1.json``.
"""

from __future__ import annotations

from collections import defaultdict

from .model import CATEGORY, new_lexeme_id


def add_words(documents: dict[str, dict], unlinked: dict, words: list[dict], by: str) -> list[str]:
    """Add the words to the lexicon, in place, and return the ids of the new lexemes.

    A word whose article the lexicon knows is left alone, so a list can be added again after it has grown.
    """
    entries = unlinked.setdefault("entries", [])
    known = {(link["source"], link["key"]) for document in documents.values() for link in document.get("sources", [])}
    known |= {(entry["source"], entry["key"]) for entry in entries}
    made, spelled = [], defaultdict(list)
    for word in words:
        if any((word["source"], article["key"]) in known for article in word["articles"]):
            continue
        abouts = [{"source": word["source"], **article, "by": by} for article in word["articles"]]
        targets = list(word.get("links", []))
        missing = [identifier for identifier in targets if "sources" not in documents.get(identifier, {})]
        if missing:
            raise ValueError(f"{abouts[0]['label']}: {', '.join(missing)} is not a lexeme")
        decided = "review" if word.get("note") else "auto"
        for identifier in targets:
            documents[identifier]["sources"] += [
                {**about, "decided": decided, **({"note": word["note"]} if word.get("note") else {})} for about in abouts]
        if "lexeme" in word:
            identifier = new_lexeme_id(documents)
            documents[identifier] = new_document(identifier, word["lexeme"], abouts, by)
            made.append(identifier)
            spelled[word["lexeme"]["language"], word["lexeme"]["lemma"]].append(identifier)
        elif not targets:
            entries += [{**about, "decision": word["decision"], "note": word["note"]} for about in abouts]
    for word in words:
        for variant in word.get("lexeme", {}).get("variants", []):
            language = word["lexeme"]["language"]
            for one in spelled[language, word["lexeme"]["lemma"]]:
                for other in spelled[language, variant]:
                    for identifier, name in ((one, other), (other, one)):
                        documents[identifier]["variants"] = sorted({*documents[identifier].get("variants", []), name})
    return made


def new_document(identifier, lexeme, abouts, by):
    sense = {"id": f"{identifier}-1", "decided": "auto", "by": by}
    sense |= {field: lexeme[field] for field in ("pos", "gloss", "uncertain") if lexeme.get(field)}
    document = {"id": identifier, "senses": [sense], "sources": [{**about, "decided": "auto"} for about in abouts]}
    document |= {field: lexeme[field] for field in ("language", "lemma", "homonym") if lexeme.get(field)}
    if lexeme.get("pos"):
        document["pos"] = CATEGORY[lexeme["pos"]]
        if "pos" in lexeme.get("uncertain", []):
            document["uncertain"] = ["pos"]
    return document
