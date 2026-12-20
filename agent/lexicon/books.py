"""Link the lexicon to the articles of two scanned dictionaries.

- ``kwu``: Tropper, Kleines Wörterbuch des Ugaritischen (2008).
- ``halayqa``: Halayqa, A Comparative Lexicon of Ugaritic and Canaanite (2008).

Both are OCR scans, so a headword can be misspelled, and homonyms are numbered
differently in every dictionary. What an article says independently of its
spelling therefore decides: the page of DULAT it cites, the KTU lines that
DULAT cites for the same word, and the gloss. A match that only the spelling
supports is marked ``review``.

The texts are copyrighted. Only keys, headwords and pages go into the lexicon.
"""

from __future__ import annotations

from bisect import bisect_left
from collections import Counter, defaultdict
from dataclasses import dataclass, field
import json
from pathlib import Path
import re
import sqlite3
from statistics import median
from typing import Callable

BOOKS = ("kwu", "halayqa")
PROGRAM = "link-books"
OUTCOMES = ("auto", "review", "undecidable", "no-lexeme")

Citation = tuple[str, str, int]  # tablet, column, line


@dataclass(frozen=True)
class Article:
    """One article of KWU or Halayqa, as far as it helps to find its lexeme."""
    source: str
    key: str
    label: str
    page: int
    spellings: tuple[str, ...]  # the likeliest first
    kind: str | None  # verb or word; None when it could not be read
    category: str | None
    citations: frozenset[Citation]
    cited_pages: tuple[int, ...]  # of DULAT's earlier edition
    glosses: tuple[str, ...]


@dataclass(frozen=True)
class Dulat:
    """What a DULAT article can be recognised by."""
    lemma: str = ""
    pages: tuple[int, int] | None = None
    citations: set[Citation] | frozenset[Citation] = frozenset()
    forms: tuple[str, ...] = ()
    glosses: tuple[str, ...] = ()


@dataclass
class Result:
    unlinked: list[dict] = field(default_factory=list)
    counts: dict[str, dict[str, int]] = field(default_factory=dict)
    review: list[str] = field(default_factory=list)
    merge_candidates: list[tuple[str, str, str]] = field(default_factory=list)


# Reading the texts

_CITATION = re.compile(r"""
    (?P<tablet>(?<![\d.])(?:10|[1-9])\.\d{1,3})(?!\d)
  | (?P<column>\b[IVX]{1,5})(?=\s?:)
  | (?P<line>\d{1,3})(?!\d)
  | (?P<joint>[\s:,;.&?!*+⁺'’\[\]⸢⸣f])
  | (?P<other>.)""", re.X | re.S)


def citations(text: str) -> set[Citation]:
    """The KTU lines a text cites. A column or line alone continues the tablet before it."""
    found, tablet, column = set(), None, ""
    for match in _CITATION.finditer(text):
        kind = match.lastgroup
        if kind == "tablet":
            tablet, column = match["tablet"], ""
        elif kind == "column":
            column = match["column"]
        elif kind == "line" and tablet:
            found.add((tablet, column, int(match["line"])))
        elif kind == "other":
            tablet = None
    return found


def _squash(text: str) -> str:
    return re.sub(r"\W+", "", text.casefold())


def _article_texts(index: dict[str, dict], pages: list[str]) -> dict[str, str]:
    """The text of each article: from its heading line to the next one.

    The printed page numbers run up to a few pages behind or ahead of those of the scan, so each printed page
    is the nearby page of the scan that has most of its headings.
    """
    lines, first = [], []
    for page in pages:
        first.append(len(lines))
        lines += page.split("\n")
    first.append(len(lines))
    squashed = [_squash(line) for line in lines]
    printed = defaultdict(list)
    for key, entry in index.items():
        printed[entry["page"]].append((key, _squash(entry["anchor"])))
    marks = []
    for number, headings in printed.items():
        best = []
        for scan in range(max(0, number - 4), min(len(pages), number + 20)):
            cursor, found = first[scan], []
            for key, heading in headings:
                # A long heading line may be cut elsewhere in the plain text; a short one must be the whole line.
                hit = next((line for line in range(cursor, first[scan + 1]) if heading and (
                    squashed[line] == heading or len(heading) > 12 and squashed[line].startswith(heading[:22]))), None)
                if hit is not None:
                    found.append((hit, key))
                    cursor = hit + 1
            if len(found) > len(best):
                best = found
        marks += best
    marks.sort()
    ends = [line for line, _ in marks[1:]] + [len(lines)]
    return {key: "\n".join(lines[start:end]) for (start, key), end in zip(marks, ends)}


_UGARITIC = re.compile(r"\bUg\s+([^\s“”:;]+)")
_GRAMMAR = [
    ("verb", "verb", r"\b[vV]\."),
    ("word", "proper_name", r"\b[DPTGM]N\b"),
    ("word", "adjective", r"\badj\."),
    ("word", "noun", r"\bn\."),
    ("word", "numeral", r"\bnum\."),
    ("word", "pronoun", r"\bpr(?:on|n)\."),
    ("word", "functor", r"\b(?:adv|prep|conj|func(?:tor)?|interj|part)\."),
]


_KWU_NAME = re.compile(r"\b(?:GN|ON|PN|MN|EN|Gottesname|Ortsname|Personenname|Monatsname)\b")


def _kwu(entry: dict, text: str) -> dict:
    body = text.split("|", 1)[0]
    return {
        "spellings": (entry["headword"], *entry["aliases"]),
        "kind": "verb" if "√" in entry["headword"] else "word",
        "category": "verb" if "√" in entry["headword"] else "proper_name" if _KWU_NAME.search(body) else None,
        "cited_pages": (),
        "glosses": tuple(" ".join(gloss.split()) for gloss in re.findall(r"›([^‹]{2,130})‹", body)),
    }


def _halayqa(entry: dict, text: str) -> dict:
    heading = " ".join(text.split("“", 1)[0].split()) or entry["anchor"]
    word = _UGARITIC.search(heading)
    # The Ugaritic form can differ from the comparative heading; a syllabic spelling (ad-ma-ni) does not help.
    form = [word[1]] if word and "-" not in word[1] else []
    kind, category = next(((kind, category) for kind, category, mark in _GRAMMAR if re.search(mark, heading)),
                          (None, None))
    cited = [int(page) for page in re.findall(r"\bDU[LI\[(][^A-Za-z0-9]{0,3}(\d{1,4})", text)]
    ugaritic = re.split(r"\bDU[LI\[(]", text)[0]
    return {
        "spellings": tuple(dict.fromkeys((*form, *entry["aliases"], entry["headword"]))),
        "kind": kind,
        "category": category,
        "cited_pages": tuple(dict.fromkeys(page for page in cited if 0 < page < 1100)),
        "glosses": tuple(" ".join(gloss.split()) for gloss in re.findall(r"“([^”]{2,130})”", ugaritic)[:4]),
    }


def read_articles(source: str, index: Path, text: Path) -> list[Article]:
    """The articles of a dictionary.

    ``index`` gives the headword, page and heading line by entry key.
    ``text`` is the text of the same scan: ``pdftotext -enc UTF-8 scan.pdf``.
    """
    entries = json.loads(Path(index).read_text(encoding="utf-8"))
    texts = _article_texts(entries, Path(text).read_text(encoding="utf-8").split("\f"))
    reader = {"kwu": _kwu, "halayqa": _halayqa}[source]
    return [Article(source=source, key=key, label=entry["headword"], page=entry["page"],
                    citations=frozenset(citations(texts.get(key, ""))),
                    **reader(entry, texts.get(key, entry["anchor"])))
            for key, entry in entries.items()]


def read_dulat_entries(cache: Path) -> dict[str, Dulat]:
    """Pages, citations, forms and glosses of DULAT's articles, by entry id."""
    cited, forms, glosses = defaultdict(set), defaultdict(list), defaultdict(list)
    with sqlite3.connect(f"{Path(cache).resolve().as_uri()}?mode=ro", uri=True) as connection:
        for key, citation in connection.execute("SELECT entry_id, citation FROM attestations"):
            cited[key] |= citations(re.sub(r"\b([IVX]+) (?=\d)", r"\1:", citation or ""))
        for key, form in connection.execute("SELECT entry_id, text FROM forms"):
            forms[key].append(form or "")
        for key, gloss in connection.execute("SELECT entry_id, text FROM translations"):
            glosses[key].append(gloss or "")
        rows = connection.execute("SELECT entry_id, lemma, page_from, page_to, data FROM entries").fetchall()
    entries = {}
    for key, lemma, start, end, data in rows:
        text = re.sub(r"<[^>]+>", "", str(json.loads(data or "{}").get("text") or ""))
        numbers = [int(number) for number in re.findall(r"\d+", f"{start or ''} {end or ''}")]
        entries[str(key)] = Dulat(
            lemma=lemma or "", pages=(min(numbers), max(numbers)) if numbers else None,
            citations=cited[key] | citations(re.sub(r"\b([IVX]+) (?=\d)", r"\1:", text)),
            forms=tuple(filter(None, forms[key])), glosses=tuple(filter(None, glosses[key])))
    return entries


# Comparing words

def _spellings(word: str) -> set[str]:
    """A headword with its alternatives written out: ks/śm(n) is ksm, ksmn, kśm, kśmn. DULAT also writes s:ś."""
    word = word.replace(":", "/")
    word = re.sub(r"[\s₀-₉\d*?!√/-]+$|^[\s√*?/]+", "", word.casefold())
    word = re.sub(r"[₀-₉*?√-]", "", word)
    found = {re.sub(r"\([^)]*\)", "", word), re.sub(r"[()]", "", word)}
    for form in list(found):
        for match in re.finditer(r"([^/\s])/([^/\s])", form):
            before, after = form[:match.start()], form[match.end():]
            found |= {(before + letter + after).replace("/", "") for letter in match.groups()}
    return {form for form in found if form}


_LETTERS = str.maketrans({"ʿ": "ʕ", "ˁ": "ʕ", "’": "ʔ", "‘": "ʕ", "ʾ": "ʔ", "ˀ": "ʔ", "ś": "s", "̀": None, "̱": None})


def _consonants(word: str) -> set[str]:
    """The spellings of a word with every aleph alike."""
    folded = (form.translate(_LETTERS) for form in _spellings(word))
    return {re.sub(r"\W", "", re.sub(r"ʔ?[ảỉủaiu]", "ʔ", form)) for form in folded} - {""}


def _exact(word: str) -> set[str]:
    """The spellings of a word with the vowel of each aleph."""
    vowels = str.maketrans({"ả": "a", "ỉ": "i", "ủ": "u"})
    folded = (form.translate(_LETTERS).translate(vowels) for form in _spellings(word))
    return {re.sub(r"\W", "", re.sub(r"ʔ(?=[aiu])", "", form)) for form in folded} - {""}


def _near(one: str, other: str) -> bool:
    """One letter wrong, missing or added, in a word long enough for that to mean something."""
    if min(len(one), len(other)) < 3 or abs(len(one) - len(other)) > 1:
        return False
    start = next((i for i, (a, b) in enumerate(zip(one, other)) if a != b), min(len(one), len(other)))
    return one[start + (len(one) >= len(other)):] == other[start + (len(other) >= len(one)):]


_STOP = set("the and with for from als der die das des dem den und von mit ein eine einer eines oder auf sein sich "
            "werden etwas jmdn jmdm person personal name place type kind unexplained word ungeklärtes wort".split())


def _words(glosses) -> set[str]:
    return {word for gloss in glosses for word in re.findall(r"[^\W\d_]{3,}", gloss.casefold())} - _STOP


def page_map(pairs, nearest: int = 15) -> Callable[[int], int]:
    """From a page of DULAT's earlier edition to one of ours, given articles known in both.

    The offset grows slowly through the book: take the median of the nearest known pages, which a misread number
    does not move.
    """
    known = sorted(pairs)
    cited = [page for page, _ in known]

    def ours(page: int) -> int:
        if not known:
            return page
        place = bisect_left(cited, page)
        around = sorted(known[max(0, place - nearest):place + nearest], key=lambda pair: abs(pair[0] - page))[:nearest]
        return page + round(median(there - here for here, there in around))

    return ours


# Matching

@dataclass
class _Candidate:
    """A DULAT article with its lexemes, or a lexeme that has none."""
    dulat: str | None
    lexemes: list[str]
    score: int = 0
    evidence: list[str] = field(default_factory=list)


class _Matcher:
    def __init__(self, documents: dict[str, dict], dulat: dict[str, Dulat]):
        self.documents, self.dulat = documents, dulat
        self.groups: dict[str, _Candidate] = {}
        self.by_spelling, self.by_headword, self.by_form = defaultdict(set), defaultdict(set), defaultdict(set)
        self.by_citation, self.by_page = defaultdict(set), defaultdict(set)
        self.consonants, self.exact = defaultdict(set), defaultdict(set)
        self.pages = page_map([])
        for identifier, document in sorted(documents.items()):
            if "mergedInto" in document:
                continue
            articles = [link["key"] for link in document["sources"] if link["source"] == "dulat"]
            for key in articles or [None]:
                name = key or identifier
                self.groups.setdefault(name, _Candidate(key, [])).lexemes.append(identifier)
                words = [document["lemma"], *([dulat[key].lemma] if key in dulat else [])]
                for word in words:
                    self.consonants[name] |= _consonants(word)
                    self.exact[name] |= _exact(word)
                for form in self.consonants[name]:
                    self.by_spelling[form].add(name)
                # LUPT has rwẓ where DULAT has /r-ẓ/, and entries of its own for forms such as yqḥ.
                for link in document["sources"]:
                    if link["source"] in ("lupt", "huehnergard"):
                        for form in _consonants(re.sub(r"(-+[IVX]+)?(~\d+)?$", "", link["key"])):
                            self.by_headword[form].add(name)
        for name, group in self.groups.items():
            article = dulat.get(group.dulat)
            if article:
                for form in article.forms:
                    for spelling in _consonants(form):
                        self.by_form[spelling].add(name)
                for citation in article.citations:
                    self.by_citation[citation].add(name)
                for page in range(article.pages[0], article.pages[1] + 1) if article.pages else ():
                    self.by_page[page].add(name)

    def learn_pages(self, articles: list[Article]):
        """Fit the page map on the articles whose spelling and KTU lines leave one candidate."""
        pairs = []
        for article in articles:
            if article.cited_pages:
                found = [name for name in self._spelled(article, self.by_spelling)
                         if len(article.citations & self._citations(name)) > 1]
                if len(found) == 1 and self.dulat[self.groups[found[0]].dulat].pages:
                    pairs.append((article.cited_pages[0], self.dulat[self.groups[found[0]].dulat].pages[0]))
        self.pages = page_map(pairs)

    def _citations(self, name: str):
        return getattr(self.dulat.get(self.groups[name].dulat), "citations", frozenset())

    def _spelled(self, article: Article, index) -> set[str]:
        """The groups spelled like the article. The likeliest spelling that is in the lexicon decides."""
        for spelling in article.spellings:
            found = {name for form in _consonants(spelling) for name in index.get(form, ())}
            if found:
                return found
        return set()

    def _fitting(self, names, article: Article) -> list[str]:
        """Those that are a verb where the article is about a verb, and not one where it is not."""
        return sorted(name for name in names if article.kind is None or any(
            (self.documents[identifier].get("pos") == "verb") == (article.kind == "verb")
            for identifier in self.groups[name].lexemes))

    def _page(self, name: str, article: Article) -> int | None:
        """The cited page that is this DULAT article's; 0 when none is; None when that cannot be told."""
        entry = self.dulat.get(self.groups[name].dulat)
        if not article.cited_pages or not entry or not entry.pages:
            return None
        first, last = entry.pages
        return next((page for page in article.cited_pages if first - 1 <= self.pages(page) <= last + 1), 0)

    def _glossed(self, identifiers, article: Article, *more: str) -> set[str]:
        language = "de" if article.source == "kwu" else "en"
        words = _words(article.glosses)
        return {identifier for identifier in identifiers if words & _words([
            *more, *(sense.get("gloss", {}).get(language, "") for sense in self.documents[identifier]["senses"])])}

    def weigh(self, name: str, article: Article) -> _Candidate:
        group = self.groups[name]
        found = _Candidate(group.dulat, list(group.lexemes))
        page = self._page(name, article)
        if page:
            found.score += 3
            found.evidence.append(f"cites DUL {page}, the page of the DULAT article")
        elif page == 0:
            found.score -= 3
        common = len(article.citations & self._citations(name))
        if common:
            found.score += min(common, 4) + 1
            found.evidence.append(f"{common} KTU line{'s' if common > 1 else ''} in common with DULAT")
        english = self.dulat[group.dulat].glosses if article.source == "halayqa" and group.dulat in self.dulat else ()
        if self._glossed(group.lexemes, article, *english):
            found.score += 2
            found.evidence.append("same gloss")
        if self._spelled_exactly(name, article):
            found.score += 1
        names = [self.documents[identifier].get("pos") == "proper_name" for identifier in group.lexemes]
        if article.kind == "word" and not (any(names) if article.category == "proper_name" else not all(names)):
            found.score -= 2
        return found

    def _spelled_exactly(self, name: str, article: Article) -> bool:
        return bool(_exact(article.spellings[0]) & self.exact[name])

    def _parts(self, candidate: _Candidate, article: Article) -> list[str]:
        """The lexemes of a split DULAT article that the article is about; all of them when it does not tell."""
        def narrowed(identifiers, test):
            return [identifier for identifier in identifiers if test(identifier)] or identifiers

        parts = candidate.lexemes
        if article.kind:
            parts = narrowed(parts, lambda identifier:
                             (self.documents[identifier].get("pos") == "verb") == (article.kind == "verb"))
        if article.category:
            parts = narrowed(parts, lambda identifier: self.documents[identifier].get("pos") == article.category)
        glossed = self._glossed(parts, article)
        return narrowed(parts, lambda identifier: identifier in glossed)

    def decide(self, article: Article) -> tuple[str, _Candidate | list[_Candidate]]:
        """auto or review with the candidate; undecidable with the candidates; no-lexeme."""
        spelled = self._spelled(article, self.by_spelling)
        fitting = self._fitting(spelled, article)
        spelling_only = "same spelling only"
        if not fitting:
            elsewhere = self._spelled(article, self.by_headword) - spelled
            if elsewhere:
                spelled |= elsewhere
                spelling_only = "a headword of LUPT or Huehnergard only"
            fitting = self._fitting(spelled, article)
        certain = bool(fitting)
        ranked = sorted((self.weigh(name, article) for name in fitting or sorted(spelled)),
                        key=lambda found: (-found.score, found.dulat is None, found.lexemes))
        if not any(found.evidence for found in ranked):
            mended = self._mended(article)
            if mended:
                return "review", mended
        if not ranked:
            return "no-lexeme", []
        # DULAT is the base: a lexeme without a DULAT article gives way to one that has it and fits.
        with_dulat = [found for found in ranked if found.dulat]
        if with_dulat and (with_dulat[0].evidence or not ranked[0].evidence):
            ranked = with_dulat
        best, *others = ranked
        others = [found for found in others if found.lexemes != best.lexemes]
        margin = best.score - others[0].score if others else 9
        if margin == 0:
            return "undecidable", [found for found in ranked if found.score == best.score]
        # A page holds some ten articles, so the page alone does not settle which of them is meant.
        page_alone = len(best.evidence) == 1 and best.evidence[0].startswith("cites DUL")
        if certain and best.evidence and not page_alone and best.score >= 2 and margin >= 2:
            return "auto", self._settled(best, article)
        name = best.dulat or best.lexemes[0]
        if certain and not others and best.score == 1 and max(map(len, self.exact[name])) > 3:
            best.evidence = ["the only lexeme spelled so"]
            return "auto", self._settled(best, article)
        best.evidence = best.evidence or [spelling_only]
        return "review", self._settled(best, article)

    def _settled(self, found: _Candidate, article: Article) -> _Candidate:
        found.lexemes = self._parts(found, article)
        return found

    def _mended(self, article: Article) -> _Candidate | None:
        """A word whose spelling differs a little, or is an inflected form, found by its page or KTU lines."""
        forms = {form for spelling in article.spellings for form in _consonants(spelling)}
        names = {name for citation in article.citations for name in self.by_citation.get(citation, ())}
        names |= {name for cited in article.cited_pages for page in range(self.pages(cited) - 1, self.pages(cited) + 2)
                  for name in self.by_page.get(page, ())}
        alike = {name for name in names if any(_near(form, other) for form in forms for other in self.consonants[name])}
        alike |= {name for form in forms for name in self.by_form.get(form, ())}
        ranked = sorted((self.weigh(name, article) for name in self._fitting(alike, article)),
                        key=lambda found: (-found.score, found.lexemes))
        if not ranked or ranked[0].score < 3 or len(ranked) > 1 and ranked[0].score == ranked[1].score:
            return None
        best = ranked[0]
        best.lexemes = self._parts(best, article)
        best.evidence.insert(0, f"spelled {self.dulat[best.dulat].lemma or self.documents[best.lexemes[0]]['lemma']} in DULAT")
        return best

    def duplicates(self, best: _Candidate, article: Article) -> list[str]:
        """Lexemes without a DULAT article that this article shows to be the same word.

        Numbered homonyms of one lemma, variants, and lexemes of different categories are separate on purpose.
        """
        if not best.dulat:
            return []
        word = self.documents[best.lexemes[0]]

        def separate(other: dict) -> bool:
            return (other.get("pos") != word.get("pos") or word["id"] in other.get("variants", [])
                    or other["lemma"] == word["lemma"] and other.get("homonym") != word.get("homonym"))

        names = [name for name in self._fitting(self._spelled(article, self.by_spelling), article)
                 if self.groups[name].dulat is None]
        return sorted(name for name in self._glossed(names, article) if not separate(self.documents[name]))


def link_articles(documents: dict[str, dict], unlinked: dict, articles: list[Article], dulat: dict[str, Dulat]) -> Result:
    """Link each article to its lexemes, in place. Links this program made before are made anew; what a person
    decided stays, and the article it is about is left alone."""
    sources = {article.source for article in articles}
    result = Result(counts={source: dict.fromkeys(OUTCOMES, 0) for source in BOOKS if source in sources})

    def ours(item: dict) -> bool:
        return item["source"] in sources and item.get("by") == PROGRAM

    entries = unlinked.get("entries", [])
    result.unlinked = [entry for entry in entries if not ours(entry)]
    unlinked_place = next((index for index, entry in enumerate(entries) if ours(entry)), len(result.unlinked))
    unlinked_made = []
    decided = {(entry["source"], entry["key"]) for entry in result.unlinked}
    absent = set()
    # Links made again take the place of the earlier ones, so that a new run reorders nothing.
    places, made = {}, defaultdict(list)
    for identifier, document in documents.items():
        if "mergedInto" in document:
            continue
        places[identifier] = next((index for index, link in enumerate(document["sources"]) if ours(link)), None)
        document["sources"] = [link for link in document["sources"] if not ours(link)]
        decided |= {(link["source"], link["key"]) for link in document["sources"]}
        absent |= {(check["source"], identifier) for check in document.get("checked", [])}

    merges: Counter = Counter()
    for source in result.counts:
        # Both books are dictionaries of Ugaritic: a word of another language that is spelled alike is no candidate.
        matcher = _Matcher({identifier: document for identifier, document in documents.items()
                            if (source, identifier) not in absent and document.get("language") == "ugaritic"}, dulat)
        book = [article for article in articles if article.source == source]
        matcher.learn_pages(book)
        decisions = [(article, *matcher.decide(article)) for article in book if (source, article.key) not in decided]
        # The book treats its homonyms as different words, so only one that also has the gloss is sure of the lexeme.
        same_gloss = {}
        for article, outcome, found in decisions:
            if outcome == "auto" and "same gloss" in found.evidence:
                same_gloss.update(dict.fromkeys(found.lexemes, article.key))
        for article, outcome, found in decisions:
            better = outcome == "auto" and "same gloss" not in found.evidence and next(
                (same_gloss[identifier] for identifier in found.lexemes if identifier in same_gloss), None)
            if better:
                outcome = "review"
                found.evidence.append(f"{source} {better} fits better")
            result.counts[source][outcome] += 1
            about = {"source": source, "key": article.key, "label": article.label, "page": str(article.page)}
            if outcome in ("undecidable", "no-lexeme"):
                entry = {**about, "decision": outcome, "by": PROGRAM}
                if found:
                    names = sorted({identifier for candidate in found for identifier in candidate.lexemes})
                    entry["note"] = f"fits {', '.join(names)} equally well"
                unlinked_made.append(entry)
                continue
            for identifier in found.lexemes:
                made[identifier].append(
                    {**about, "decided": outcome, "by": PROGRAM, "evidence": "; ".join(found.evidence)})
            if outcome == "review":
                result.review.append(f"{source} {article.key} {article.label} → " + ", ".join(
                    f"{identifier} {documents[identifier]['lemma']}" for identifier in found.lexemes)
                    + f": {'; '.join(found.evidence)}")
            for identifier in matcher.duplicates(found, article):
                if not merges[identifier, found.lexemes[0]]:
                    result.merge_candidates.append((identifier, found.lexemes[0], f"{source} {article.key}"))
                merges[identifier, found.lexemes[0]] += 1
    result.unlinked[unlinked_place:unlinked_place] = unlinked_made
    for identifier, links in made.items():
        sources = documents[identifier]["sources"]
        place = len(sources) if places.get(identifier) is None else places[identifier]
        sources[place:place] = links
    return result


def report(result: Result, documents: dict[str, dict]) -> str:
    def name(identifier):
        return f"{identifier} {documents[identifier]['lemma']}"

    return "\n".join([
        "# Links to KWU and Halayqa",
        "",
        "| dictionary | linked | to review | undecidable | no lexeme |",
        "|---|---|---|---|---|",
        *[f"| {source} | " + " | ".join(str(counts[outcome]) for outcome in OUTCOMES) + " |"
          for source, counts in result.counts.items()],
        "",
        f"## Merge candidates ({len(result.merge_candidates)})",
        "",
        "Lexemes without a DULAT article that an article shows to be the same word as one that has it.",
        "",
        *[f"- {name(one)} → {name(other)} ({why})" for one, other, why in sorted(result.merge_candidates)],
        "",
        f"## Links to review ({len(result.review)})",
        "",
        *[f"- {line}" for line in result.review],
        "",
        f"## Articles that link to no lexeme ({sum(entry.get('by') == PROGRAM for entry in result.unlinked)})",
        "",
        *[f"- {entry['source']} {entry['key']} {entry['label']}: {entry.get('note', 'no lexeme found')}"
          for entry in result.unlinked if entry.get("by") == PROGRAM],
        "",
    ])
