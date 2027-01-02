"""Link the lexicon to the glossary of CARTU and give the lexemes its semantic categories.

CARTU: J. C. de Moor and K. Spronk, A Cuneiform Anthology of Religious Texts from Ugarit (1987). It has an
alphabetical glossary (pp. 124-177), with the lines where each word stands, and a semantic glossary (pp. 178-192)
that arranges the same words in 77 numbered categories. ``semantic-categories.json`` names the categories.

The glossary is read from an index outside this repository, ``cartu-glossary.json``. The book is copyrighted:
only keys, headwords, pages and the numbers of the categories go into the lexicon.

A lexeme is found as in ``books``: by the spelling, by the KTU lines that DULAT or an analysis of the corpus
gives for it, and by the gloss. ``cartu-decisions.json`` settles the entries that this does not.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
import json
from pathlib import Path
import re

from .books import Article, Dulat, _Matcher

SOURCE = "cartu"
PROGRAM = "link-cartu"
CATEGORIES = Path(__file__).with_name("semantic-categories.json")
DECISIONS = Path(__file__).with_name("cartu-decisions.json")
# What the glossary writes with a capital but is no name.
NO_NAME = re.compile(r"I beg|I \(|O!|Ha!|Udumite|Harnamite|Khurrian|Sidonian|Tyrian|Shubanite|Arab|East$")


def analysed_lines(root: Path) -> dict[str, set]:
    """The lines (tablet, column, line) in which an analysis names each lexeme. Of a reviewed tablet only the
    reviewed file counts, not the parser's."""
    found = defaultdict(set)
    seen = set()
    for folder in (root / "annotations", *sorted((root / "auto_parsing").glob("*"))[-1:]):
        for path in sorted(folder.glob("KTU *.json")):
            if path.name in seen:
                continue
            seen.add(path.name)
            for line, alternatives in _words(json.loads(path.read_text(encoding="utf-8"))):
                match = re.fullmatch(r"KTU (\d+\.\d+)(?: ([IVX]+):| )(\d+)", line)
                if not match:
                    continue
                place = match[1], match[2] or "", int(match[3])
                for alternative in alternatives:
                    for part in alternative.get("parts") or [alternative]:
                        for lexeme in part.get("lexemes") or []:
                            if "id" in lexeme:
                                found[lexeme["id"]].add(place)
    return found


def _words(document):
    for item in document.get("annotations", []):
        yield item["target"]["start"]["line"], item.get("alternatives", [])
    for line in document.get("lines", []):
        for word in line["words"]:
            yield line["line"], word.get("alternatives", [])


def is_name(gloss: str) -> bool:
    return gloss[:1].isupper() and not NO_NAME.match(gloss)


def read_glossary(path: Path) -> dict:
    document = json.loads(Path(path).read_text(encoding="utf-8"))
    if document.get("version") != 1 or document.get("source") != SOURCE:
        raise ValueError(f"{path} is not an index of the glossary of CARTU")
    return document


def entry_articles(entry: dict) -> list[Article]:
    """An entry as ``books`` compares it: once, or twice where it gives a name and a common word."""
    names = [sense for sense in entry["senses"] if is_name(sense["gloss"])]
    words = [sense for sense in entry["senses"] if not is_name(sense["gloss"])]
    found = []
    for what, senses in (("name", names), ("word", words)):
        if not senses and (what == "name" or names):
            continue
        stems = [bool(sense.get("stem")) for sense in senses]
        kind = "word" if what == "name" or stems and not any(stems) else "verb" if stems and all(stems) else None
        places = frozenset(tuple(citation["ktu"]) for sense in senses for citation in sense["citations"] if "ktu" in citation)
        found.append(Article(
            source=SOURCE, key=entry["key"], label=entry["headword"], page=entry["page"],
            spellings=(entry["lemma"],), kind=kind, category="proper_name" if what == "name" else None,
            citations=places, cited_pages=(), glosses=tuple(sense["gloss"] for sense in senses if sense["gloss"])))
    return found


class Matcher(_Matcher):
    """The matcher of ``books``, with the lines of the analyses beside those that DULAT cites."""

    def __init__(self, documents, dulat: dict[str, Dulat], lines: dict[str, set]):
        super().__init__(documents, dulat)
        self.lines = {}
        for name, group in self.groups.items():
            self.lines[name] = set(super()._citations(name)).union(*(lines.get(item, ()) for item in group.lexemes))
            for place in self.lines[name]:
                self.by_citation[place].add(name)

    def _citations(self, name):
        return self.lines[name]


@dataclass
class Report:
    counts: dict[str, int] = field(default_factory=lambda: dict.fromkeys(("auto", "review", "decided", "none"), 0))
    lines: list[str] = field(default_factory=list)


def link_glossary(documents: dict[str, dict], unlinked: dict, glossary: dict, dulat: dict[str, Dulat],
                  lines: dict[str, set], decisions: dict) -> Report:
    """Link each entry to its lexemes and give them its categories, in place. What this program wrote before is
    made anew; what a person decided stays."""
    result = Report()
    others = unlinked.setdefault("entries", [])
    # An entry that a person decided about is left alone, with the links and categories it has.
    settled = {(item["source"], item.get("key", item.get("entry"))) for item in others + [
        item for document in documents.values() for item in document.get("sources", []) + document.get("categories", [])]
        if item["source"] == SOURCE and item.get("by") != PROGRAM}
    places = _clear(documents, settled)
    others[:] = [item for item in others if item["source"] != SOURCE or item["by"] != PROGRAM]
    unknown = set(decisions) - {entry["key"] for entry in glossary["entries"]}
    if unknown:
        raise ValueError(f"The decisions name entries that the glossary does not have: {', '.join(sorted(unknown))}")
    matcher = Matcher({identifier: document for identifier, document in documents.items()
                       if document.get("language") == "ugaritic"}, dulat, lines)
    for entry in glossary["entries"]:
        # A cross-reference names no word of its own: its categories are also given to the entry it refers to.
        if "see" in entry or (SOURCE, entry["key"]) in settled:
            continue
        decision = decisions.get(entry["key"], {})
        if "lexemes" in decision:
            targets, missing = _decided(entry, decision, documents), "no-lexeme"
        else:
            targets, missing = _matched(entry, matcher, result, documents)
        if not targets:
            others.append({"source": SOURCE, "key": entry["key"], "label": entry["headword"], "page": str(entry["page"]),
                           "decision": missing, "by": PROGRAM})
        for identifier, (outcome, evidence) in targets.items():
            document = documents[identifier]
            place = places.get(identifier, len(document["sources"]))
            document["sources"].insert(place, {"source": SOURCE, "key": entry["key"], "label": entry["headword"],
                                               "page": str(entry["page"]), "decided": outcome, "by": PROGRAM, "evidence": evidence})
            places[identifier] = place + 1
            # A category of an entry that gives a name and a common word can be meant for one of them.
            what = "name" if document.get("pos") == "proper_name" else "word"
            for category in entry["categories"]:
                if category.get("of", what) == what:
                    _give(document, entry, category, "CARTU gives the word another meaning" if decision.get("otherMeaning") else
                          "the entry may be about another lexeme" if outcome == "review" else
                          "the category may mean another homonym" if category.get("uncertain") else "")
        result.counts["none" if not targets else "decided" if "lexemes" in decision else
                      "review" if any(outcome == "review" for outcome, _ in targets.values()) else "auto"] += 1
    for document in documents.values():
        if "categories" in document:
            document["categories"].sort(key=lambda item: (item["number"], item["entry"]))
    return result


def _clear(documents, settled):
    def ours(item, key):
        return item["source"] == SOURCE and item.get("by") == PROGRAM and (SOURCE, item[key]) not in settled

    places = {}
    for identifier, document in documents.items():
        if "mergedInto" in document:
            continue
        made = [ours(link, "key") for link in document["sources"]]
        # Links made again take the place of the earlier ones, so that a new run reorders nothing.
        if any(made):
            places[identifier] = made.index(True)
        document["sources"] = [link for link, again in zip(document["sources"], made) if not again]
        categories = [item for item in document.pop("categories", []) if not ours(item, "entry")]
        if categories:
            document["categories"] = categories
    return places


def _give(document, entry, category, doubt):
    categories = document.setdefault("categories", [])
    if not any(item["number"] == category["number"] and item["entry"] == entry["key"] for item in categories):
        categories.append({"source": SOURCE, "number": category["number"], "entry": entry["key"],
                           "decided": "review" if doubt else "auto", "by": PROGRAM, **({"note": doubt} if doubt else {})})


def _decided(entry, decision, documents):
    found = {}
    for identifier in decision.get("lexemes", []):
        if "sources" not in documents.get(identifier, {}):
            raise ValueError(f"{entry['key']}: {identifier} is not a lexeme")
        found[identifier] = "review" if decision.get("uncertain") else "auto", decision["note"]
    return found


def _named(documents, identifier):
    document = documents[identifier]
    gloss = next((sense.get("gloss", {}).get("en", "") for sense in document["senses"] if not sense.get("retired")), "")
    return " ".join(filter(None, (identifier, document["lemma"], document.get("homonym", ""), f"“{gloss}”")))


def _matched(entry, matcher, result, documents):
    found, missing = {}, "no-lexeme"
    for article in entry_articles(entry):
        outcome, best = matcher.decide(article)
        candidates = best if isinstance(best, list) else [best]
        names = ", ".join(_named(documents, identifier) for candidate in candidates for identifier in candidate.lexemes)
        if outcome in ("undecidable", "no-lexeme"):
            result.lines.append(f"{entry['key']} {entry['headword']} ({'; '.join(article.glosses)}): {outcome} {names}")
            missing = outcome
            continue
        evidence = "; ".join(best.evidence).replace("in common with DULAT", "in common")
        for identifier in best.lexemes:
            found.setdefault(identifier, (outcome, evidence))
        if outcome == "review":
            result.lines.append(f"{entry['key']} {entry['headword']} ({'; '.join(article.glosses)}): review {names}: {evidence}")
    return found, missing
