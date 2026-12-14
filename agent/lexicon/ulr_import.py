"""Import the Ugaritic Lexeme Registry (ULR) once, as one JSON file per lexeme.

The registry's TSV files are read as they are: the identity of each lexeme
(lexemes.tsv), its senses (lexeme_senses.tsv), every link to a dictionary
entry (lexeme_sources.tsv), the reviewed decisions behind those links
(lexeme_mapping.tsv), spelling variants and merges.

One change is made on the way. In the registry a lexeme can have senses of
different kinds: bʕl (II) is the noun "lord" and the god Baʕlu. In the corpus
a word of another category is another lexeme, so each further category
becomes a lexeme of its own, with an id derived from the old one. A link to
the whole old lexeme follows every part when a program made it or when it is
the dictionary entry the lexeme was built from; a person's link stays with
the first part and is listed for review.
"""

from __future__ import annotations

import csv
import hashlib
from pathlib import Path
import re

from .model import CATEGORY, ID_LETTERS, UNLINKED, format_lexeme

SOURCES = {
    "DULAT": "dulat",
    "GLOS": "glos",
    "LUPT": "lupt",
    "HUEH": "huehnergard",
    "WIKT": "wiktionary",
    "UA": "ukrainian",
    "CUC_LEX": "cuc-lexicon",
    "RICHTER": "richter",
}
# Links that describe the registry's lexeme as a whole: they belong to every part of a split.
WHOLE_ENTRY = {"DULAT", "CUC_LEX"}
COARSE = {
    "N": "noun",
    "V": "verb",
    "ADJ": "adjective",
    "NUM": "numeral",
    "PRON": "pronoun",
    "PROP": "proper_name",
    "ADV": "functor",
    "PART": "functor",
    "PREP": "functor",
    "CONJ": "functor",
}
UNLINKED_DECISIONS = {"-": "not-a-lexeme", "??": "undecidable"}
GLOSSES = ("en", "ru", "uk", "he", "de")
SENSE_ID = re.compile(r"^(ULR-[0-9]+)-[0-9]+$")


def _rows(directory: Path, name: str) -> list[dict]:
    path = directory / name
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE))


def _derived_id(uli: str, category: str, taken: set[str]) -> str:
    """The id of the part of a split lexeme: the same on every import, and never one already given."""
    salt = 0
    while True:
        digest = hashlib.sha256(f"{uli}:{category}:{salt}".encode()).digest()
        letters = "".join(ID_LETTERS[byte % len(ID_LETTERS)] for byte in digest[:6])
        identifier = f"ULR-{letters}"
        if not letters.isdigit() and identifier not in taken:
            return identifier
        salt += 1


def _name(row: dict) -> str:
    return f"{row['lemma']} ({row['discriminator']})" if row["discriminator"] else row["lemma"]


def _sense(row: dict, identifier: str) -> dict:
    sense = {"id": identifier, "gloss": {code: row[f"gloss_{code}"].strip()
                                         for code in GLOSSES if row.get(f"gloss_{code}", "").strip()}}
    if row["pos"].strip():
        sense["pos"] = row["pos"].strip()
    genders = [value for value in row["gender"].split("|") if value.strip()]
    if genders:
        sense["gender"] = genders
    if row["stem"].strip():
        sense["stem"] = row["stem"].strip()
    return sense


def import_registry(directory: Path) -> tuple[dict[str, str], str]:
    """The lexicon's files by name, and a report of what needs a person's decision."""
    directory = Path(directory)
    lexemes = {row["uli"]: row for row in _rows(directory, "lexemes.tsv")}
    merges = {row["duplicate_uli"]: row for row in _rows(directory, "lexeme_merges.tsv")}
    mapping = {}
    unlinked = []
    for row in _rows(directory, "lexeme_mapping.tsv"):
        if row["uli"] in UNLINKED_DECISIONS:
            entry = {"source": SOURCES[row["source_code"]], "key": row["source_key"],
                     "decision": UNLINKED_DECISIONS[row["uli"]], "by": row["decided_by"]}
            if row["note"].strip():
                entry["note"] = row["note"].strip()
            unlinked.append(entry)
        else:
            mapping[row["source_code"], row["source_key"]] = row
    report: list[str] = []
    retired: list[str] = []
    split_report: list[str] = []
    undecided_categories: list[str] = []

    def resolved(uli: str) -> str:
        seen = set()
        while uli in lexemes and lexemes[uli]["status"] == "superseded" and uli not in seen:
            seen.add(uli)
            uli = lexemes[uli]["superseded_by"] or (merges.get(uli) or {}).get("canonical_uli", uli)
        return uli

    senses: dict[str, list[dict]] = {}
    for row in _rows(directory, "lexeme_senses.tsv"):
        senses.setdefault(row["uli"], []).append(row)
    for rows in senses.values():
        rows.sort(key=lambda row: int(row["n"]))

    taken = set(lexemes)
    documents: dict[str, dict] = {}
    parts: dict[str, list[str]] = {}  # registry lexeme -> its lexemes here, the first keeping the id
    sense_ids: dict[str, str] = {}  # registry sense -> sense here
    labels = {}
    for uli, row in lexemes.items():
        if row["status"] == "superseded":
            if resolved(uli) == uli:
                retired.append(f"{uli} {_name(row)}: retired with nothing to merge into; not imported")
                continue
            redirect = {"id": uli, "mergedInto": resolved(uli)}
            note = (merges.get(uli) or {}).get("note", "").strip()
            if note:
                redirect["note"] = note
            documents[uli] = redirect
            continue
        labels[uli] = _name(row)
        base = {"language": "ugaritic", "lemma": row["lemma"]}
        if row["discriminator"]:
            base["homonym"] = row["discriminator"]
        groups: dict[str | None, list[dict]] = {}
        for sense in senses.get(uli, []):
            groups.setdefault(CATEGORY.get(sense["pos"].strip()), []).append(sense)
        preferred = COARSE.get(row["coarse_pos"].split(";")[0])
        if preferred in groups:
            groups = {preferred: groups.pop(preferred), **groups}
        if None in groups and len(groups) > 1:
            first = next(category for category in groups if category is not None)
            groups[first] = sorted(groups.pop(None) + groups[first], key=lambda sense: int(sense["n"]))
        if not groups:
            document = {"id": uli, **base, "senses": [], "sources": []}
            categories = {COARSE.get(code) for code in row["coarse_pos"].split(";") if code}
            if len(categories) == 1 and None not in categories:
                document["pos"] = categories.pop()
            elif ";" in row["coarse_pos"]:
                undecided_categories.append(f"{uli} {_name(row)}: the registry says {row['coarse_pos']} "
                                            "but has no senses to split; decide the category")
            documents[uli] = document
            parts[uli] = [uli]
            continue
        parts[uli] = []
        for index, (category, rows) in enumerate(groups.items()):
            identifier = uli if index == 0 else _derived_id(uli, category or "", taken)
            taken.add(identifier)
            document = {"id": identifier, **base, "senses": [], "sources": []}
            if category:
                document["pos"] = category
            for number, sense in enumerate(rows, start=1):
                new = sense["sense_id"] if index == 0 else f"{identifier}-{number}"
                sense_ids[sense["sense_id"]] = new
                document["senses"].append(_sense(sense, new))
            documents[identifier] = document
            parts[uli].append(identifier)
            if index:
                split_report.append(f"{uli} {_name(row)}: {category} → {identifier}")

    def owner(sense: str) -> str:
        return next(identifier for identifier in parts[SENSE_ID.match(sense).group(1)]
                    if any(item["id"] == sense_ids[sense] for item in documents[identifier]["senses"]))

    for row in _rows(directory, "lexeme_sources.tsv"):
        target, code = row["uli"], row["source_code"]
        name = f"{SOURCES[code]} link {row['source_key']}"
        match = SENSE_ID.match(target)
        uli = match.group(1) if match else target
        if uli not in lexemes:
            report.append(f"{target}: the {name} names a lexeme the registry does not have; left out")
            continue
        link = {"source": SOURCES[code], "key": row["source_key"]}
        if code == "DULAT":
            link["label"] = labels.get(resolved(uli), lexemes[uli]["lemma"])
        if row["review"] == "reviewed":
            link["decided"] = "reviewed"
            decision = mapping.get((code, row["source_key"]))
            if decision:
                link["by"] = decision["decided_by"]
                if decision["note"].strip():
                    link["note"] = decision["note"].strip()
        else:
            link["decided"] = "auto"
            link["confidence"] = float(row["confidence"])
            if row["evidence"].strip():
                link["evidence"] = row["evidence"].strip()
            if row["review"] != "auto":
                report.append(f"{uli}: the {name} was waiting for review")
        if lexemes[uli]["status"] == "superseded":
            final = resolved(uli)
            report.append(f"{uli} is merged into {final}: its {name} moves there")
            if match:
                report.append(f"{target}: the merged lexeme's sense is not kept; the {name} names the whole lexeme")
            targets = parts.get(final, [])[:1]
        elif match:
            if target not in sense_ids:
                report.append(f"{target}: the {name} names a sense the registry does not have; left out")
                continue
            link["sense"] = sense_ids[target]
            targets = [owner(target)]
        elif len(parts[uli]) > 1 and code not in WHOLE_ENTRY and link["decided"] == "reviewed":
            targets = parts[uli][:1]
            report.append(f"{uli}: the reviewed {name} stays with the {documents[uli]['pos']}; check it")
        else:
            targets = parts[uli]
        if not targets:
            report.append(f"{uli}: the {name} names a retired lexeme; left out")
        for identifier in targets:
            links = documents[identifier]["sources"]
            if any((item["source"], item["key"]) == (link["source"], link["key"]) for item in links):
                report.append(f"{identifier}: the {name} is there already; the second one is left out")
                continue
            links.append(dict(link))

    for row in _rows(directory, "lexeme_variants.tsv"):
        first, second = resolved(row["uli_a"]), resolved(row["uli_b"])
        if first == second:
            report.append(f"{row['uli_a']} and {row['uli_b']} are one lexeme after a merge; the variant pair is left out")
            continue
        if first not in documents or second not in documents:
            report.append(f"{row['uli_a']} ~ {row['uli_b']}: not two lexemes here; the variant pair is left out")
            continue
        for one, other in ((first, second), (second, first)):
            variants = documents[one].setdefault("variants", [])
            if other not in variants:
                variants.append(other)
                variants.sort()

    files = {f"{identifier}.json": format_lexeme(document) for identifier, document in sorted(documents.items())}
    files[UNLINKED] = format_lexeme({"entries": unlinked})
    lexeme_count = sum("mergedInto" not in document for document in documents.values())
    without = sum("mergedInto" not in document and "pos" not in document for document in documents.values())
    text = [
        "# Import of the Ugaritic Lexeme Registry",
        "",
        f"{lexeme_count} lexemes, {len(documents) - lexeme_count} redirects of merged lexemes, "
        f"{len(unlinked)} entries that link to no lexeme. {without} lexemes have no category yet.",
        "",
        f"## Lexemes split by category ({len(split_report)})",
        "",
        *[f"- {line}" for line in split_report],
        "",
        f"## Categories to decide ({len(undecided_categories)})",
        "",
        *[f"- {line}" for line in undecided_categories],
        "",
        f"## Retired lexemes left out ({len(retired)})",
        "",
        *[f"- {line}" for line in retired],
        "",
        f"## Links to check ({len(report)})",
        "",
        *[f"- {line}" for line in report],
        "",
    ]
    return files, "\n".join(text)
