"""Read, check and format the lexicon: one JSON file per lexeme in lexicon/."""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
import re
import secrets

from jsonschema import Draft202012Validator

UNLINKED = "unlinked-entries.json"
LEXEME_FILE = re.compile(r"^ULR-[0-9a-z]+\.json$")
ID_LETTERS = "0123456789abcdefghjkmnpqrstvwxyz"

# How a Ugaritic lemma is written; docs/lexicon.md gives the rule. A root has its consonants between slashes and hyphens,
# with a consonant that can be missing in brackets and two that vary set apart by / or :.
_CONSONANT = "[bgdhwzḥḫṭẓyklmnsṣʕġpqrśštṯʔḏḍ]"
_RADICAL = rf"{_CONSONANT}(?:[/:]{_CONSONANT})*(?:\(/{_CONSONANT}\))?"
ROOT = re.compile(rf"\*?/{_RADICAL}(?:-{_RADICAL}|\(-{_RADICAL}\))+/")
VOWEL = re.compile("[aeiouāēīōūâêîôû]")

# A word of another category is another lexeme; the parts of speech of its senses stay within one category.
CATEGORY = {
    "noun": "noun",
    "adjective": "adjective",
    "numeral": "numeral",
    "root": "verb",
    "verb": "verb",
    "pronoun": "pronoun",
    "personal_name": "proper_name",
    "divine_name": "proper_name",
    "toponym": "proper_name",
    "ethnonym": "proper_name",
    "month_name": "proper_name",
    "name_element": "proper_name",
    "gentilic": "gentilic",
    "adverb": "functor",
    "preposition": "functor",
    "conjunction": "functor",
    "particle": "functor",
    "interjection": "functor",
    "functor": "functor",
    "morpheme": "morpheme",
}


def format_lexeme(document: dict) -> str:
    return json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n"


@lru_cache(maxsize=None)
def _validator(name: str):
    schema = json.loads((Path(__file__).with_name(name)).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)


def new_lexeme_id(taken) -> str:
    """A random id for a lexeme made in the corpus. Reviewers working apart cannot give out the same one."""
    while True:
        letters = "".join(secrets.choice(ID_LETTERS) for _ in range(6))
        identifier = f"ULR-{letters}"
        if not letters.isdigit() and identifier not in taken:
            return identifier


def _no_constant(name):
    raise ValueError(f"{name} is not a JSON number")


def load_json(text: str):
    """Strict JSON: NaN and Infinity are refused, as format_lexeme cannot write them."""
    return json.loads(text, parse_constant=_no_constant)


@lru_cache(maxsize=None)
def semantic_categories(source: str) -> dict[int, str]:
    """The categories of a semantic glossary: their titles by number."""
    schemes = json.loads(Path(__file__).with_name("semantic-categories.json").read_text(encoding="utf-8"))
    return {item["number"]: item["title"] for item in schemes[source]["categories"]}


def _question_marks(value, path=()):
    if isinstance(value, str):
        if value.strip() and set(value.strip()) <= {"?", "？"}:
            yield "/".join(map(str, path))
    elif isinstance(value, dict):
        for key in sorted(value):
            yield from _question_marks(value[key], (*path, key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _question_marks(item, (*path, index))


def schema_issues(name, document):
    """What a schema of this folder refuses in a document, as messages that name the place."""
    return [f"{error.message} ({'/'.join(map(str, error.absolute_path)) or 'document'})"
            for error in sorted(_validator(name).iter_errors(document), key=lambda error: list(error.absolute_path))]


def lemma_issue(document):
    """What is wrong with the way a Ugaritic lemma is written, or None."""
    lemma = document["lemma"]
    if document["language"] != "ugaritic" or "lemma" in document.get("uncertain", []):
        return None
    if document.get("pos") == "verb":
        if not ROOT.fullmatch(lemma):
            return (f"The lemma of a verb is its root, written like /q-r-ʔ/, not {lemma}; "
                    "where the root is unknown, mark the lemma uncertain")
    elif lemma.startswith(("/", "*/")):
        return f"Only a verb is written as a root between slashes, not {lemma}"
    elif VOWEL.search(lemma):
        return f"A lemma is written in the signs of the tablets, without vowels and with ả, ỉ, ủ for alef, not {lemma}"
    return None


def _lexeme_issues(document, lexemes, named_by):
    issues = []
    identifier = document["id"]
    if "mergedInto" in document:
        target = lexemes.get(document["mergedInto"])
        if target is None:
            issues.append(f"{document['mergedInto']} does not exist")
        elif "mergedInto" in target:
            final = target
            seen = {identifier}
            while "mergedInto" in final and final["id"] not in seen and final["mergedInto"] in lexemes:
                seen.add(final["id"])
                final = lexemes[final["mergedInto"]]
            if final["id"] in seen:
                issues.append(f"The redirects from {identifier} go round in a circle")
            else:
                issues.append(f"{target['id']} is itself merged; point to {final['id']}")
        return issues
    issues += filter(None, [lemma_issue(document)])
    if not [sense for sense in document["senses"] if not sense.get("retired")]:
        issues.append("A lexeme has at least one sense; a word the sources gloss once has one")
    for field in document.get("uncertain", []):
        if field not in document:
            issues.append(f"The lexeme is marked uncertain in {field}, which it does not give")
    senses = set()
    for sense in document["senses"]:
        for field in sense.get("uncertain", []):
            if field not in sense:
                issues.append(f"Sense {sense['id']} is marked uncertain in {field}, which it does not give")
        if not sense["id"].startswith(identifier + "-"):
            issues.append(f"Sense {sense['id']} does not belong to {identifier}")
        if sense["id"] in senses:
            issues.append(f"Sense {sense['id']} is given twice")
        senses.add(sense["id"])
        category = CATEGORY.get(sense.get("pos"))
        if category and document.get("pos") and category != document["pos"]:
            issues.append(f"Sense {sense['id']} is a {sense['pos']}, which is not a {document['pos']}: "
                          "it belongs to another lexeme")
    links = set()
    for link in document["sources"]:
        name = f"The {link['source']} link {link['key']}"
        if (link["source"], link["key"]) in links:
            issues.append(f"{name} is given twice")
        links.add((link["source"], link["key"]))
        if "sense" in link and link["sense"] not in senses:
            issues.append(f"{name} names sense {link['sense']}, which this lexeme does not have")
    given = set()
    for item in document.get("categories", []):
        name = f"Category {item['number']} of {item['source']}"
        if item["number"] not in semantic_categories(item["source"]):
            issues.append(f"{name} does not exist")
        if (item["source"], item["entry"]) not in links:
            issues.append(f"{name} names the entry {item['entry']}, to which this lexeme has no link")
        if (item["source"], item["number"], item["entry"]) in given:
            issues.append(f"{name} is given twice for the entry {item['entry']}")
        given.add((item["source"], item["number"], item["entry"]))
    for variant in document.get("variants", []):
        if variant == identifier:
            issues.append("A lexeme is not a variant of itself")
        elif variant not in lexemes:
            issues.append(f"Variant {variant} does not exist")
        elif "mergedInto" in lexemes[variant]:
            issues.append(f"Variant {variant} is merged into another lexeme; name the lexeme it leads to")
    for other in named_by.get(identifier, []):
        if other != identifier and other not in document.get("variants", []):
            issues.append(f"{other} names this lexeme as a variant; name it back")
    return issues


def read_lexicon(directory: Path) -> dict[str, dict]:
    """Every lexeme and redirect, by id. A file that does not parse is left out, and of two files with one id
    the one named after it wins; check_lexicon reports both."""
    lexemes = {}
    for path in sorted(Path(directory).glob("ULR-*.json")):
        try:
            document = load_json(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if isinstance(document, dict) and isinstance(document.get("id"), str):
            identifier = document["id"]
            if identifier not in lexemes or path.name == f"{identifier}.json":
                lexemes[identifier] = document
    return lexemes


def check_lexicon(directory: Path) -> list[dict]:
    """Every problem with the lexicon in a directory, as {"file", "message"}, in file order."""
    directory = Path(directory)
    if not directory.is_dir():
        return [{"file": directory.name, "message": "There is no such directory"}]
    lexemes = read_lexicon(directory)
    named_by = {}
    for document in lexemes.values():
        for variant in document.get("variants", []) if isinstance(document.get("variants"), list) else []:
            named_by.setdefault(variant, []).append(document["id"])
    issues = []

    def report(path, message):
        issues.append({"file": path.name, "message": message})

    for path in sorted(directory.glob("*.json")):
        if path.name != UNLINKED and not LEXEME_FILE.match(path.name):
            report(path, "Not a lexeme file: name it after the lexeme id, e.g. ULR-00042.json")
            continue
        try:
            text = path.read_text(encoding="utf-8")
            document = load_json(text)
        except ValueError as error:
            report(path, f"Not JSON: {error}")
            continue
        schema = "unlinked-v1.json" if path.name == UNLINKED else "schema-v1.json"
        problems = schema_issues(schema, document)
        if path.name != UNLINKED and not problems:
            if path.name != f"{document['id']}.json":
                problems.append(f"The file name must be the lexeme id: {document['id']}.json")
                if (directory / f"{document['id']}.json").is_file():
                    problems.append(f"{document['id']} is also given in {document['id']}.json")
            problems += _lexeme_issues(document, lexemes, named_by)
        if text != format_lexeme(document):
            problems.insert(0, "Not in canonical form; run python -m agent.lexicon format")
        problems += [f"A question mark is not a value: leave the field out, or record a check ({where})"
                     for where in _question_marks(document)]
        for message in problems:
            report(path, message)
    return issues
