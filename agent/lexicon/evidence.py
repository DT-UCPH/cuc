"""What DULAT and EUPT say about the part of speech of a word, for lexemes the registry leaves without one.

DULAT gives a part of speech for each article, or points to another article
("see ảpq"). EUPT analyses each word of the poetic texts and names its LUPT
lemma, so the forms EUPT gives a LUPT entry tell its part of speech.

The readers take the local copies the UgaritLab library keeps: DULAT's article
cache (SQLite), LUPT's glossary (TEI) and EUPT's philology pages (HTML). Only
the part of speech and the reference are used; no article text is kept.
"""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import re
import sqlite3
import xml.etree.ElementTree as ET

from .model import CATEGORY

# DULAT's abbreviations, as parts of speech of a sense.
DULAT_POS = {
    "n.": "noun", "noun": "noun", "subst.": "noun",
    "adj.": "adjective",
    "vb": "verb", "verb": "verb",
    "num.": "numeral", "numeral": "numeral",
    "pn": "personal_name", "pnn": "personal_name",
    "dn": "divine_name",
    "tn": "toponym", "tnn": "toponym",
    "gn": "gentilic",
    "mn": "month_name",
    "element": "name_element",
    "adv.": "adverb", "adv": "adverb",
    "prep.": "preposition", "preposition": "preposition",
    "conj.": "conjunction",
    "interj.": "interjection",
    "part.": "particle",
    "pers. pn.": "pronoun", "indef. pn.": "pronoun", "interr. pn.": "pronoun", "pron.": "pronoun", "dem.": "pronoun",
    "suff. pn.": "morpheme", "suff. pn. morph.": "morpheme", "suffixed pn. morph.": "morpheme", "morph.": "morpheme",
}
_GENDER = re.compile(r"^(?P<pos>.+?)\s+(?P<gender>[mf])\.$")
_REFERENCE = re.compile(
    r"\b(?P<kind>see|cf\.|allog\.\s+of)\s*"
    r"(?:(?P<root>/[^\s<>,;]+/)|(?:/\s*)?<(?P<tag>[bi])>\s*(?P<lemma>[^<]+?)\s*</(?P=tag)>)"
    r"(?:\s*\((?P<homonym>[IVX]+)\))?",
    re.IGNORECASE)
_HOMONYM = re.compile(r"^(?P<lemma>.+?)\s+\((?P<homonym>[IVX]+)\)$")


def dulat_parts(pos: str) -> list[tuple[str, str, list[str]]]:
    """DULAT's part of speech as (category, part of speech, genders), one per category it names."""
    parts: dict[str, tuple[str, list[str]]] = {}
    for item in re.split(r"\s*[,/]\s*", pos.strip()):
        item = item.strip()
        gender = None
        match = _GENDER.match(item)
        if match and item.lower() not in DULAT_POS:
            item, gender = match.group("pos"), match.group("gender")
        fine = DULAT_POS.get(item.lower()) or ("functor" if "functor" in item.lower() else None)
        if fine is None:
            continue
        category = CATEGORY[fine]
        _, genders = parts.setdefault(category, (fine, []))
        if gender and gender not in genders:
            genders.append(gender)
    return [(category, fine, sorted(genders)) for category, (fine, genders) in parts.items()]


def dulat_reference(text: str) -> tuple[str, str, str] | None:
    """The article an article points to, as (see or cf., lemma, homonym). An allograph counts as see."""
    match = _REFERENCE.search(text or "")
    if not match:
        return None
    lemma, homonym = (match.group("root") or match.group("lemma")).strip(), match.group("homonym") or ""
    inner = _HOMONYM.match(lemma)
    if inner:
        lemma, homonym = inner.group("lemma"), inner.group("homonym")
    return ("cf." if match.group("kind").lower() == "cf." else "see", lemma, homonym)


_VERB = re.compile(r"^(G|Gt|Gp|D|Dt|Dp|tD|Š|Št|Šp|N|L|Lt|R|C|tL)-")
_CASE = re.compile(r"^(Nom|Gen|Akk|Obl|Vok|Lok|Abs|Term|\*)\.")
_EUPT_GENDER = re.compile(r"\.(?P<gender>[mf])\.")
EUPT_POS = {
    "Adj.": "adjective", "GN": "divine_name", "PN": "personal_name", "ON": "toponym",
    "Präp.": "preposition", "Konj.": "conjunction", "Subj.": "conjunction",
    "Adv.": "adverb", "Interr.Adv.": "adverb", "Dem.Adv.": "adverb",
    "Neg.": "particle", "Interj.": "interjection",
    "Kardinalzahl": "numeral", "Ordinalzahl": "numeral",
}


def eupt_reading(morph: str) -> tuple[str, str | None] | None:
    """EUPT's morphological label as (part of speech, gender)."""
    head = morph.split(" ")[0] if morph else ""
    gender = _EUPT_GENDER.search(morph or "")
    gender = gender.group("gender") if gender else None
    if _VERB.match(head):
        return "verb", None
    if _CASE.match(head):
        return "noun", gender
    if head in EUPT_POS:
        return EUPT_POS[head], gender if EUPT_POS[head] in ("adjective", "divine_name", "personal_name") else None
    if "Pron" in head:
        return "pronoun", None
    if head.endswith("part.") or "part." in head:
        return "particle", None
    return None


def read_dulat(cache: Path) -> dict[str, dict]:
    """DULAT's articles by entry id: lemma, homonym, part of speech, text and printed page."""
    with sqlite3.connect(f"{Path(cache).resolve().as_uri()}?mode=ro", uri=True) as connection:
        rows = connection.execute("SELECT entry_id, data, page_from, page_to FROM entries").fetchall()
    entries = {}
    for key, data, first, last in rows:
        article = json.loads(data or "{}")
        entries[str(key)] = {name: str(article.get(name) or "") for name in ("lemma", "homonym", "pos", "text")}
        first, last = (re.sub(r"^p\.\s*", "", page or "") for page in (first, last))
        entries[str(key)]["page"] = first if last in ("", first) else f"{first}–{last}"
    return entries


_TEI = "{http://www.tei-c.org/ns/1.0}"
_XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
_WORD = re.compile(r'<span class="morph">(?P<morph>.*?)</span>\s*<span class="lem">(?P<lemmas>.*?)</span>', re.S)


def lupt_keys(glossary: Path) -> dict[str, list[str]]:
    """The keys the registry gives each LUPT entry, by the entry's id."""
    keys = {}
    for entry in ET.parse(glossary).getroot().iter(_TEI + "entry"):
        found = {re.sub(r"-\d+$", "", sense.get(_XML_ID)) for sense in entry.iter(_TEI + "sense") if sense.get(_XML_ID)}
        term = entry.find(f"{_TEI}form/{_TEI}term")
        if term is not None:
            found.add("".join(term.itertext()).strip().replace(" ", "-"))
        keys[entry.get(_XML_ID)] = sorted(key for key in found if key)
    return keys


def read_eupt(glossary: Path, philology: Path) -> dict[str, dict[str, int]]:
    """How often EUPT gives each morphological label to the words of each LUPT entry, by the registry's LUPT key."""
    keys = lupt_keys(glossary)
    counts: dict[str, Counter] = {}
    for page in sorted(Path(philology).glob("*_philology.html")):
        for match in _WORD.finditer(page.read_text(encoding="utf-8")):
            morph = re.sub(r"<[^>]+>", "", match.group("morph")).strip()
            for entry in re.findall(r"lemma:(\S+?)(?=\s|<|$)", match.group("lemmas")):
                for key in keys.get(entry, []):
                    counts.setdefault(key, Counter())[morph] += 1
    return {key: dict(sorted(counter.items())) for key, counter in sorted(counts.items())}
