"""Link analyses to lexemes of the corpus's own lexicon (``lexicon/``, ``docs/lexicon.md``).

An analysis has one item in ``lexemes`` for each lexeme it names: ``{"id": "ULR-00033"}``, with a
``sense`` when the meaning is known to be one of several. An item without a lexeme says why in
``unresolved``. ``references`` keeps what a reviewer named in a dictionary and the lexicon does not say.

Editors and the linter still work with DULAT labels. ``resolve`` reads a label and ``dulat_label``
writes it back.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from functools import lru_cache
import json
import os
from pathlib import Path
import re

SEPARATOR = " | "
# Words of the POS column, in the order of the column. The first group that applies decides.
CATEGORIES = (
    (re.compile(r"^\s*vb\b"), {"verb"}),
    (re.compile(r"\b(?:DN|PN|GN|TN|RN|MN)\b"), {"proper_name"}),
    (re.compile(r"\bgent\."), {"gentilic"}),
    (re.compile(r"\binterr\."), {"functor", "pronoun"}),
    (re.compile(r"^\s*(?:det|rel)\."), {"functor", "pronoun"}),
    (re.compile(r"\bpn\.|\bdem\b"), {"pronoun"}),
    # The tables write "num." for "third" too, which is an adjective in the lexicon.
    (re.compile(r"^\s*(?:n\. )?num\."), {"numeral", "adjective"}),
    (re.compile(r"^\s*adj\."), {"adjective"}),
    (re.compile(r"^\s*(?:n|subst)\."), {"noun"}),
    (re.compile(r"\b(?:prep|conj|compl|adv|narr|deict|exist|interj|neg|voc|emph|aff|encl)\b|functor|particle", re.I),
     {"functor"}),
)
STEM = re.compile(r"^\s*vb (\S+)")


def filled(value: str) -> str:
    """The value of a field. Older files and the parser's rows have "?" where nothing is known; that is no value."""
    return "" if set(value.strip()) <= {"?", "？"} else value


def categories(pos: str) -> set[str]:
    """The lexicon's categories that a part of speech of an analysis can stand for. Empty if it says nothing."""
    head, _, rest = pos.strip().partition(" ")
    return set().union(*(next((found for pattern, found in CATEGORIES if pattern.search(f"{name} {rest}")), set())
                         for name in head.split("/")))


def phrases(gloss: str) -> set[str]:
    """The separate meanings of a gloss: "1) to fall (down); to go down" gives "fall" and "go down"."""
    parts = (re.sub(r"\([^()]*\)|[?…]", " ", part) for part in re.split(r"[;,/]|\b[0-9a-z]\)", gloss.lower()))
    return {text for part in parts if (text := re.sub(r"^(?:to|the|an?) ", "", " ".join(part.split())))}


def divided(pos: str, gloss: str, count: int) -> list[tuple[str, str]]:
    """The part of speech and the gloss of each lexeme of an analysis. A column that is not divided
    like the lexemes speaks of the whole, so it says nothing about one of them."""
    if count == 1:
        return [(pos, gloss)]
    columns = [value.split(SEPARATOR) for value in (pos, gloss)]
    return list(zip(*(parts if len(parts) == count else [""] * count for parts in columns)))


def dulat_headword(lexeme: dict) -> str:
    return lexeme["lemma"] + (f" ({lexeme['homonym']})" if "homonym" in lexeme else "")


class Lexicon:
    def __init__(self, documents: Iterable[dict]):
        self.documents = {document["id"]: document for document in documents}
        self.by_label: dict[str, list[str]] = defaultdict(list)
        self.by_key: dict[tuple[str, str], list[str]] = defaultdict(list)
        self.by_lemma: dict[tuple[str, str], list[str]] = defaultdict(list)
        self.without_dulat: dict[str, list[str]] = defaultdict(list)
        for identifier, document in sorted(self.documents.items()):
            if "mergedInto" in document:
                continue
            self.by_lemma[document.get("language", "ugaritic"), document["lemma"]].append(identifier)
            links = document.get("sources", [])
            for label in sorted({link["label"] for link in links if link["source"] == "dulat" and "label" in link}):
                self.by_label[label].append(identifier)
            for source, key in sorted({(link["source"], link["key"]) for link in links}):
                self.by_key[source, key].append(identifier)
            if not any(link["source"] == "dulat" for link in links):
                self.without_dulat[dulat_headword(document)].append(identifier)

    @classmethod
    def load(cls, directory: Path) -> Lexicon:
        paths = sorted(directory.glob("ULR-*.json"))
        if not paths:
            raise ValueError(f"There is no CUC lexicon in {directory}")
        return cls(json.loads(path.read_text(encoding="utf-8")) for path in paths)

    def current(self, identifier: str) -> str:
        """The lexeme itself, or the one it was merged into."""
        return self.documents.get(identifier, {}).get("mergedInto", identifier)

    def named(self, label: str, references: dict) -> list[str]:
        """Every lexeme that the dictionary entry, or else the DULAT label, can mean."""
        for source in ("dulat", "glos", "richter"):
            reference = references.get(source, {})
            if "key" in reference:
                found = self.by_key.get((source, reference["key"]), [])
                # The numbers of another edition of the dictionary must not lead to another word.
                if source == "dulat":
                    found = [item for item in found if item in self.by_label.get(reference["label"], [])]
                if found:
                    return found
        return self.by_label.get(label) or self.without_dulat.get(label, [])

    def choose(self, label: str, pos: str, gloss: str, references: dict) -> list[str]:
        """The lexemes that are left when the part of speech, and then the gloss, have been compared."""
        found = self.named(label, references)
        expected = categories(pos)
        fitting = [item for item in found if self.documents[item].get("pos") in expected]
        # Older unkeyed labels can use another dictionary's homonym numbering.
        # Only override a POS mismatch when the whole gloss identifies one sibling.
        keyed = any("key" in item for item in references.values())
        if not fitting and not keyed and len(found) == 1 and label in self.by_label:
            entry = self.documents[found[0]]
            meaning = phrases(gloss)
            if meaning and entry.get("pos") and re.search(r" [(][IVX]+[)]$", label):
                siblings = self.by_lemma[entry.get("language", "ugaritic"), entry["lemma"]]
                matches = [item for item in siblings if self.documents[item].get("pos") in expected
                           and any(meaning <= phrases(sense.get("gloss", {}).get("en", ""))
                                   for sense in self.documents[item]["senses"] if not sense.get("retired"))]
                if len(matches) == 1:
                    return matches
        if not found or label in self.by_label or keyed:
            found = fitting or found
        else:
            # Only the spelling leads here, so a lexeme of another category is another word.
            found = fitting
        if len(found) > 1:
            meant = [item for item in found if any(
                phrases(gloss) & phrases(sense.get("gloss", {}).get("en", ""))
                for sense in self.documents[item]["senses"])]
            if len(meant) == 1:
                return meant
        return found

    def sense(self, identifier: str, pos: str, gloss: str) -> str | None:
        """The one sense of several that shares a meaning with the gloss. A verb's stem must not differ."""
        senses = [item for item in self.documents[identifier]["senses"] if not item.get("retired")]
        stem = STEM.match(pos)
        meant = [item["id"] for item in senses
                 if phrases(gloss) & phrases(item.get("gloss", {}).get("en", ""))
                 and not (stem and "stem" in item and item["stem"] != stem[1].strip("?.,"))]
        return meant[0] if len(senses) > 1 and len(meant) == 1 else None

    def resolve(self, label: str, pos: str = "", gloss: str = "", references: dict | None = None) -> list[dict]:
        """The ``lexemes`` of an analysis. ``label`` is its DULAT label; ``a | b`` names two lexemes."""
        references = {key: value for key, value in (references or {}).items() if value.get("label", "").strip()}
        label = label.strip()
        if not label and not references:
            return []
        labels = label.split(SEPARATOR)
        if len(labels) == 1:
            return [self.item(label, pos, gloss, references)]
        shared = {key: value for key, value in references.items() if key != "dulat"}
        return [self.item(part.strip(), *meaning, {} if index else shared)
                for index, (part, meaning) in enumerate(zip(labels, divided(pos, gloss, len(labels))))]

    def item(self, label: str, pos: str, gloss: str, references: dict) -> dict:
        if label and not filled(label):
            return {"unresolved": "unidentified", **({"references": references} if references else {})}
        found = self.choose(label, pos, gloss, references)
        kept = {key: dict(value) for key, value in references.items()}
        if len(found) != 1:
            if label:
                kept.setdefault("dulat", {"label": label})
            return {"unresolved": "ambiguous" if found else "not-found", **({"references": kept} if kept else {})}
        item = {"id": found[0]}
        if self.says([item], "dulat", kept.get("dulat", {})):
            del kept["dulat"]
        if sense := self.sense(found[0], pos, gloss):
            item["sense"] = sense
        if label and self.label(item, "dulat") != label:
            kept.setdefault("dulat", {"label": label})
        return item | ({"references": kept} if kept else {})

    def says(self, items: list[dict], source: str, reference: dict) -> bool:
        """Whether the lexicon itself links one of the lexemes to this entry of a dictionary."""
        return "key" in reference and any(
            (link["source"], link["key"], link.get("label")) == (source, reference["key"], reference["label"])
            for item in items
            for link in self.documents.get(self.current(item.get("id", "")), {}).get("sources", []))

    def label(self, item: dict, source: str) -> str:
        """The entry of a dictionary as a table prints it: the recorded reference, or the lexicon's link."""
        recorded = item.get("references", {}).get(source)
        if recorded:
            return recorded["label"]
        if item.get("unresolved") == "unidentified":
            return "?" if source == "dulat" else ""
        links = [link for link in self.documents.get(self.current(item.get("id", "")), {}).get("sources", [])
                 if link["source"] == source and link.get("sense") in (None, item.get("sense"))]
        if source == "glos":
            # The key is the volume, the root and the number of the word in the article: "1:|b-ʕ-l| (2)#3".
            names = [re.sub(r"^\d:|#\d+$", "", link["key"]) for link in links]
        else:
            names = [link.get("label", link["key"]) for link in links]
        return next(iter(dict.fromkeys(names)), "")

    def column(self, items: list[dict], source: str) -> str:
        """The cell of a table's DULAT or GlOS column for the ``lexemes`` of an analysis."""
        labels = [self.label(item, source) for item in items]
        return SEPARATOR.join(labels) if any(labels) else ""

    def refreshed(self, items: list[dict], pos: str, gloss: str) -> list[dict]:
        """The items with merged lexemes replaced, and unresolved labels looked up again."""
        result = []
        for item, meaning in zip(items, divided(pos, gloss, len(items))):
            references = item.get("references", {})
            if item.get("unresolved") in ("not-found", "ambiguous"):
                chosen = {key: value for key, value in references.items() if key != "dulat" or "key" in value}
                item = self.item(references.get("dulat", {}).get("label", ""), *meaning, chosen)
            elif "id" in item and (target := self.current(item["id"])) != item["id"]:
                sense = self.sense(target, *meaning)
                item = {"id": target, **({"sense": sense} if sense else {}),
                        **({"references": references} if references else {})}
            result.append(item)
        return result

    def problem(self, item: dict) -> str | None:
        """Why an item cannot stand: it names something the lexicon does not have."""
        if "id" not in item:
            return None
        document = self.documents.get(item["id"])
        if document is None:
            return f"The lexicon has no lexeme {item['id']}"
        senses = self.documents.get(self.current(item["id"]), {}).get("senses", [])
        if "sense" in item and "mergedInto" not in document and item["sense"] not in [sense["id"] for sense in senses]:
            return f"Lexeme {item['id']} has no sense {item['sense']}"
        return None

    def outdated(self, item: dict) -> str | None:
        """A link that still leads somewhere but has to be renewed."""
        document = self.documents.get(item.get("id", ""), {})
        if "mergedInto" in document:
            return f"Lexeme {item['id']} was merged into {document['mergedInto']}. Run: python -m agent.annotations upgrade"
        if any(sense["id"] == item.get("sense") and sense.get("retired") for sense in document.get("senses", [])):
            return f"Sense {item['sense']} is no longer used. Choose another sense"
        return None


@lru_cache(maxsize=4)
def lexicon_at(directory: Path) -> Lexicon:
    return Lexicon.load(directory)


LEXICON = Path(__file__).resolve().parents[2] / "lexicon"


def default_lexicon() -> Lexicon:
    """The lexicon beside this toolkit, or the one ``CUC_LEXICON`` names. Every link of a tablet asks for it."""
    named = os.environ.get("CUC_LEXICON")
    return lexicon_at(Path(named) if named else LEXICON)


def dulat_label(alternative: dict) -> str:
    items = alternative.get("lexemes", [])
    return default_lexicon().column(items, "dulat") if items else ""


def recorded_references(items: list[dict]) -> dict:
    """The dictionary references that were entered by hand, by dictionary."""
    found: dict = {}
    for item in items:
        for source, reference in item.get("references", {}).items():
            found.setdefault(source, reference)
    return found


def chosen_lexemes(items, links: dict, reviewer: str | None) -> list[dict]:
    """The lexemes a reviewer chose in an editor. The link to the Hurrian glossary is edited beside them."""
    if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
        raise ValueError("Invalid lexemes. Reopen the analysis.")
    result = []
    for index, item in enumerate(items or [{"unresolved": "not-found"}] * ("richter" in links)):
        references = {key: value for key, value in item.get("references", {}).items() if key != "richter"}
        if not index and "richter" in links:
            references["richter"] = links["richter"]
        item = {key: value for key, value in item.items() if key != "references"}
        if item == {"unresolved": "unidentified"} and reviewer:
            item["by"] = reviewer
        result.append(item | ({"references": references} if references else {}))
    return result


def edited_lexemes(before: list[dict], resolved: list[dict], same_entry: bool, same_meaning: bool) -> list[dict]:
    """The lexemes of an edited analysis: a link that was there stays while the edit does not contradict it.

    ``same_entry``: the dictionary fields are as they were. ``same_meaning``: so are POS and gloss.
    """
    if not same_entry:
        return resolved
    if same_meaning or len(before) != len(resolved):
        return before
    return [old if "id" in old and "id" not in new else new for old, new in zip(before, resolved)]
