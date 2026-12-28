"""Import the Ugaritic Lexeme Registry (ULR) once, as one JSON file per lexeme.

The registry's TSV files are read as they are: the identity of each lexeme
(lexemes.tsv), its senses (lexeme_senses.tsv), every link to a dictionary
entry (lexeme_sources.tsv), the reviewed decisions behind those links
(lexeme_mapping.tsv), spelling variants and merges.

Changes on the way:

- A word of another category is another lexeme. In the registry a lexeme can
  have senses of different kinds: bʕl (II) is the noun "lord" and the god
  Baʕlu. Each further category becomes a lexeme of its own, with an id
  derived from the old one. So does each category of a lexeme the registry
  gives two categories and no senses (ADJ;N), and each category DULAT names
  for a lexeme the registry gives none ("subst., adj."). A link to the whole
  old lexeme follows every part when a program made it, or when it is the
  dictionary entry the lexeme was built from. A person's link stays with the
  first part and is marked for review.
- Every lexeme has a sense. Where the registry gives none, the lexeme gets
  one, with the part of speech the evidence gives, in this order: the
  registry; a lemma that is a verbal root; DULAT; the article DULAT refers
  to, or a spelling variant; the
  forms EUPT gives the LUPT entry; a preliminary decision.
- Every imported sense is decided "auto": its glosses are preliminary until a
  linguist approves them.
"""

from __future__ import annotations

from collections import Counter
import csv
import hashlib
from pathlib import Path
import re

from .evidence import dulat_parts, dulat_reference, eupt_reading
from .model import CATEGORY, ID_LETTERS, UNLINKED, format_lexeme

SOURCES = {
    "DULAT": "dulat",
    "GLOS": "glos",
    "LUPT": "lupt",
    "HUEH": "huehnergard",
    "RICHTER": "richter",
}
# Glossaries that may suggest an annotation but are not authorities: the lexicon does not link to them. CUC_LEX is
# the list of labels the parser tags with; it is made from DULAT and adds nothing to it.
HINTS = {"WIKT", "UA", "CUC_LEX"}
# Links that describe the registry's lexeme as a whole: they belong to every part of a split.
WHOLE_ENTRY = {"dulat"}
# The registry's coarse parts of speech, as (category, part of speech of the sense).
COARSE = {
    "N": ("noun", "noun"),
    "V": ("verb", "verb"),
    "ADJ": ("adjective", "adjective"),
    "NUM": ("numeral", "numeral"),
    "PRON": ("pronoun", "pronoun"),
    "PROP": ("proper_name", None),
    "ADV": ("functor", "adverb"),
    "PART": ("functor", "particle"),
    "PREP": ("functor", "preposition"),
    "CONJ": ("functor", "conjunction"),
}
UNLINKED_DECISIONS = {"-": "not-a-lexeme", "??": "undecidable"}
GLOSSES = ("en", "ru", "uk", "he", "de")
SENSE_ID = re.compile(r"^(ULR-[0-9]+)-[0-9]+$")
ROOT = re.compile(r"^\*?/.+/$")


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
    sense = {"id": identifier, "decided": "auto"}
    gloss = {code: row[f"gloss_{code}"].strip() for code in GLOSSES if row.get(f"gloss_{code}", "").strip()}
    if gloss:
        sense["gloss"] = gloss
    if row["pos"].strip():
        sense["pos"] = row["pos"].strip()
    genders = [value for value in row["gender"].split("|") if value.strip()]
    if genders:
        sense["gender"] = genders
    if row["stem"].strip():
        sense["stem"] = row["stem"].strip()
    return sense


def _part(category: str, pos: str | None, evidence: str, genders=(), uncertain=False) -> dict:
    """One category of a lexeme without senses, and the sense it gets."""
    sense = {"decided": "auto", "evidence": evidence}
    if pos:
        sense["pos"] = pos
    if genders:
        sense["gender"] = list(genders)
    part = {"pos": category, "sense": sense}
    if uncertain:
        part["uncertain"] = ["pos"]
    return part


def _eupt_parts(key: str, labels: dict[str, int]) -> list[dict]:
    categories: Counter = Counter()
    kinds: dict[str, Counter] = {}
    genders: dict[str, set] = {}
    for label, count in labels.items():
        reading = eupt_reading(label)
        if reading is None:
            continue
        pos, gender = reading
        category = CATEGORY[pos]
        categories[category] += count
        kinds.setdefault(category, Counter())[pos] += count
        if gender:
            genders.setdefault(category, set()).add(gender)
    if not categories:
        return []
    ranked = sorted(categories.items(), key=lambda item: (-item[1], item[0]))
    category = ranked[0][0]
    pos = sorted(kinds[category].items(), key=lambda item: (-item[1], item[0]))[0][0]
    gender = genders.get(category, set())
    evidence = f"EUPT (LUPT {key}): " + ", ".join(f"{name} {count}" for name, count in ranked)
    return [_part(category, pos, evidence, sorted(gender) if len(gender) == 1 else (), uncertain=len(ranked) > 1)]


def import_registry(directory: Path, dulat: dict | None = None, eupt: dict | None = None,
                    decisions: dict | None = None) -> tuple[dict[str, str], str]:
    """The lexicon's files by name, and a report of what needs a person's decision.

    dulat: DULAT's articles by entry id (evidence.read_dulat). eupt: EUPT's
    morphological labels by LUPT key (evidence.read_eupt). decisions: the
    preliminary decisions for lexemes no source gives a category.
    """
    directory = Path(directory)
    dulat, eupt = dulat or {}, eupt or {}
    lexemes = {row["uli"]: row for row in _rows(directory, "lexemes.tsv")}
    merges = {row["duplicate_uli"]: row for row in _rows(directory, "lexeme_merges.tsv")}
    mapping = {}
    unlinked = []
    hints = 0
    for row in _rows(directory, "lexeme_mapping.tsv"):
        if row["source_code"] in HINTS:
            continue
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
    origins: Counter = Counter()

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
    bare: list[str] = []  # lexemes the registry gives no senses, in registry order
    for uli, row in lexemes.items():
        if row["status"] == "superseded":
            final = resolved(uli)
            if final == uli or final not in lexemes or lexemes[final]["status"] == "superseded":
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
        preferred = COARSE.get(row["coarse_pos"].split(";")[0], (None,))[0]
        if preferred in groups:
            groups = {preferred: groups.pop(preferred), **groups}
        if None in groups and len(groups) > 1:
            first = next(category for category in groups if category is not None)
            groups[first] = sorted(groups.pop(None) + groups[first], key=lambda sense: int(sense["n"]))
        if not groups:
            documents[uli] = {"id": uli, **base, "senses": [], "sources": []}
            parts[uli] = [uli]
            bare.append(uli)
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
                split_report.append(f"{uli} {_name(row)}: {category} → {identifier} (senses)")

    def owner(sense: str) -> str:
        return next(identifier for identifier in parts[SENSE_ID.match(sense).group(1)]
                    if any(item["id"] == sense_ids[sense] for item in documents[identifier]["senses"]))

    def label(identifier: str) -> str:
        return labels.get(identifier) or documents.get(identifier, {}).get("lemma", "")

    def stays_for_review(identifier: str, link: dict):
        link["decided"] = "review"
        report.append(f"{identifier}: the reviewed {link['source']} link {link['key']} stays with the "
                      f"{documents[identifier]['pos']}, marked for review")

    for row in _rows(directory, "lexeme_sources.tsv"):
        target, code = row["uli"], row["source_code"]
        if code in HINTS:
            hints += 1
            continue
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
            targets = parts.get(final, [])
            if len(targets) > 1 and link["source"] not in WHOLE_ENTRY and link["decided"] == "reviewed":
                targets = targets[:1]
                stays_for_review(targets[0], link)
        elif match:
            if target not in sense_ids:
                report.append(f"{target}: the {name} names a sense the registry does not have; left out")
                continue
            link["sense"] = sense_ids[target]
            targets = [owner(target)]
        elif len(parts[uli]) > 1 and link["source"] not in WHOLE_ENTRY and link["decided"] == "reviewed":
            targets = parts[uli][:1]
            stays_for_review(uli, link)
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

    def add_variant(one: str, other: str):
        for first, second in ((one, other), (other, one)):
            variants = documents[first].setdefault("variants", [])
            if second not in variants:
                variants.append(second)
                variants.sort()

    for row in _rows(directory, "lexeme_variants.tsv"):
        first, second = resolved(row["uli_a"]), resolved(row["uli_b"])
        if first == second:
            report.append(f"{row['uli_a']} and {row['uli_b']} are one lexeme after a merge; the variant pair is left out")
            continue
        if first not in documents or second not in documents:
            report.append(f"{row['uli_a']} ~ {row['uli_b']}: not two lexemes here; the variant pair is left out")
            continue
        add_variant(first, second)

    # Lexemes without senses: a category from the evidence, and one sense per category.
    def settle(identifier: str, found: list[dict], origin: str, by: str | None = None):
        document = documents[identifier]
        for index, part in enumerate(found):
            if index == 0:
                target = document
            else:
                new = _derived_id(identifier, part["pos"], taken)
                taken.add(new)
                target = {key: value for key, value in document.items()
                          if key in ("language", "lemma", "homonym")}
                target.update(id=new, senses=[], sources=[dict(link) for link in document["sources"]
                                                          if link["decided"] == "auto" or link["source"] in WHOLE_ENTRY])
                documents[new] = target
                split_report.append(f"{identifier} {label(identifier)}: {part['pos']} → {new} "
                                    f"({part['sense'].get('evidence', origin)})")
            target["pos"] = part["pos"]
            sense = {"id": f"{target['id']}-1", **part["sense"]}
            if by:
                sense["by"] = by
            if part.get("uncertain"):
                target["uncertain"] = list(part["uncertain"])
                if "pos" in sense:
                    sense["uncertain"] = sorted(set(sense.get("uncertain", [])) | {"pos"})
            target["senses"] = [sense]
            origins[origin] += 1
        if len(found) > 1:
            for link in document["sources"]:
                if link["decided"] == "reviewed" and link["source"] not in WHOLE_ENTRY:
                    stays_for_review(identifier, link)
        waiting.remove(identifier)

    waiting = list(bare)
    for identifier in list(waiting):
        codes = [code for code in lexemes[identifier]["coarse_pos"].split(";") if code in COARSE]
        found = {}
        for code in codes:
            category, pos = COARSE[code]
            found.setdefault(category, _part(category, pos, f"ULR: {lexemes[identifier]['coarse_pos']}"))
        if found:
            settle(identifier, list(found.values()), "the registry")
    for identifier in list(waiting):
        if ROOT.match(lexemes[identifier]["lemma"]):
            settle(identifier, [_part("verb", "root", "the lemma is a verbal root")], "root lemma")
    for identifier in list(waiting):
        for link in documents[identifier]["sources"]:
            article = dulat.get(link["key"]) if link["source"] == "dulat" else None
            found = dulat_parts(article["pos"]) if article else []
            if found:
                settle(identifier, [_part(category, pos, f"DULAT: {article['pos']}", genders)
                                    for category, pos, genders in found], "DULAT")
                break

    by_label: dict[tuple[str, str], list[str]] = {}
    for key, article in dulat.items():
        by_label.setdefault((article["lemma"], article["homonym"]), []).append(key)

    def dulat_index() -> dict[str, list[str]]:
        found: dict[str, list[str]] = {}
        for identifier, document in documents.items():
            for link in document.get("sources", []):
                if link["source"] == "dulat":
                    found.setdefault(link["key"], []).append(identifier)
        return found

    def inherited(identifier: str, other: str, evidence: str) -> dict:
        source = documents[other]
        pos = next((sense.get("pos") for sense in source["senses"] if not sense.get("retired")), None)
        return _part(source["pos"], pos if CATEGORY.get(pos) == source["pos"] else None, evidence,
                     uncertain="uncertain" in source)

    def propagate():
        changed = True
        while changed:
            changed = False
            by_dulat = dulat_index()
            for identifier in list(waiting):
                document = documents[identifier]
                for link in document["sources"]:
                    article = dulat.get(link["key"]) if link["source"] == "dulat" else None
                    reference = dulat_reference(article["text"]) if article and not dulat_parts(article["pos"]) else None
                    if not reference:
                        continue
                    kind, lemma, homonym = reference
                    keys = by_label.get((lemma, homonym)) or ([] if homonym else
                                                              [key for (name, _), found in by_label.items()
                                                               if name == lemma for key in found])
                    targets = sorted({other for key in keys for other in by_dulat.get(key, [])
                                      if other != identifier and documents[other].get("pos")})
                    if len({documents[other]["pos"] for other in targets}) != 1:
                        continue
                    label = f"{lemma} ({homonym})" if homonym else lemma
                    settle(identifier, [inherited(identifier, targets[0],
                                                  f"DULAT refers to {label}: {', '.join(targets)}")], "DULAT reference")
                    if kind == "see" and len(targets) == 1:
                        add_variant(identifier, targets[0])
                    changed = True
                    break
                else:
                    for other in document.get("variants", []):
                        if documents[other].get("pos"):
                            settle(identifier, [inherited(identifier, other, f"variant of {other}")], "variant")
                            changed = True
                            break

    propagate()
    for identifier in list(waiting):
        for link in documents[identifier]["sources"]:
            found = _eupt_parts(link["key"], eupt[link["key"]]) if link["source"] == "lupt" and link["key"] in eupt else []
            if found:
                settle(identifier, found, "EUPT")
                break
    propagate()
    preliminary = (decisions or {}).get("lexemes", {})
    by = (decisions or {}).get("by") or "preliminary decision"

    def drop_variant(identifier: str):
        for other in documents[identifier].get("variants", []):
            remaining = [item for item in documents[other].get("variants", []) if item != identifier]
            if remaining:
                documents[other]["variants"] = remaining
            else:
                documents[other].pop("variants", None)

    for identifier, chosen in sorted(preliminary.items()):
        if identifier not in documents or "mergedInto" in documents[identifier]:
            report.append(f"{identifier}: the preliminary decision names no lexeme here; not used")
        elif identifier not in waiting and not isinstance(chosen, dict):
            report.append(f"{identifier}: the preliminary decision is not used; the sources give the category")
        elif isinstance(chosen, list) and not chosen:
            report.append(f"{identifier}: the preliminary decision gives no parts; not used")
        elif isinstance(chosen, dict) and "notALexeme" in chosen:
            for link in documents[identifier]["sources"]:
                unlinked.append({"source": link["source"], "key": link["key"], "decision": "not-a-lexeme",
                                 **({"by": by} if by else {}), "note": chosen["notALexeme"]})
            drop_variant(identifier)
            del documents[identifier]
            if identifier in waiting:
                waiting.remove(identifier)
            report.append(f"{identifier} {label(identifier)}: not a lexeme; "
                          "its links are listed as entries that name no lexeme")
        elif isinstance(chosen, dict):
            target = chosen["mergeInto"]
            while "mergedInto" in documents.get(target, {}):
                target = documents[target]["mergedInto"]
            if target not in documents or target == identifier:
                report.append(f"{identifier}: the preliminary merge names no lexeme to merge into; not used")
                continue
            for link in documents[identifier]["sources"]:
                if any((item["source"], item["key"]) == (link["source"], link["key"])
                       for item in documents[target]["sources"]):
                    continue
                moved = {key: value for key, value in link.items() if key != "sense"}
                moved.update(decided="review", note=chosen["note"], **({"by": by} if by else {}))
                documents[target]["sources"].append(moved)
            drop_variant(identifier)
            documents[identifier] = {"id": identifier, "mergedInto": target, "note": chosen["note"]}
            if identifier in waiting:
                waiting.remove(identifier)
            report.append(f"{identifier} {label(identifier)}: merged into {target} by the preliminary pass; "
                          "its links are marked for review")
        else:
            settle(identifier, [{"pos": part["pos"], "uncertain": part.get("uncertain", []),
                                 "sense": {**part.get("sense", {}), "decided": "auto",
                                           **({"evidence": part["evidence"]} if part.get("evidence") else {})}}
                                for part in chosen], "preliminary decision", by)
    propagate()
    for identifier in sorted(documents):
        document = documents[identifier]
        if "mergedInto" not in document:
            continue
        final, seen = document["mergedInto"], {identifier}
        while "mergedInto" in documents.get(final, {}) and final not in seen:
            seen.add(final)
            final = documents[final]["mergedInto"]
        if final in documents and "mergedInto" not in documents[final]:
            document["mergedInto"] = final
        else:
            del documents[identifier]
            retired.append(f"{identifier}: merged into a lexeme that was removed; not imported")
    for identifier in waiting:
        documents[identifier]["senses"] = [{"id": f"{identifier}-1", "decided": "auto"}]

    senses_by_id = {sense["id"]: (document, sense) for document in documents.values()
                    for sense in document.get("senses", []) if not sense.get("retired")}
    for sense_id, chosen in sorted((decisions or {}).get("senses", {}).items()):
        if sense_id not in senses_by_id:
            report.append(f"{sense_id}: the preliminary gloss names no sense here; not used")
            continue
        document, sense = senses_by_id[sense_id]
        if "gloss" in sense:
            report.append(f"{sense_id}: the sense has a gloss already; the preliminary gloss is not used")
            continue
        pos = chosen.get("pos")
        if pos and "pos" not in sense:
            if CATEGORY.get(pos) != document.get("pos"):
                report.append(f"{sense_id}: the preliminary part of speech {pos} does not belong to "
                              f"a {document.get('pos')}; not used")
            else:
                sense["pos"] = pos
        if chosen.get("gender") and "gender" not in sense:
            sense["gender"] = list(chosen["gender"])
        sense["gloss"] = dict(chosen["gloss"])
        uncertain = set(sense.get("uncertain", [])) | {field for field in chosen.get("uncertain", [])
                                                        if field in sense}
        if uncertain:
            sense["uncertain"] = sorted(uncertain)
        sense["evidence"] = (f"{sense['evidence']}; gloss: {chosen['evidence']}" if sense.get("evidence")
                             else f"gloss: {chosen['evidence']}")
        if by:
            sense["by"] = by

    # A name the registry keeps under a root is written as a word. A verb whose root it does not give has a form there.
    for document in documents.values():
        if "pos" in document and document["pos"] != "verb" and ROOT.match(document["lemma"]):
            document["lemma"] = re.sub(r"[-/*]", "", document["lemma"])
        elif document.get("pos") == "verb" and not ROOT.match(document["lemma"]):
            document["uncertain"] = sorted({*document.get("uncertain", []), "lemma"})
    for document in documents.values():
        for link in document.get("sources", []):
            page = (dulat.get(link["key"]) or {}).get("page") if link["source"] == "dulat" else None
            if page:
                link["page"] = page
    files = {f"{identifier}.json": format_lexeme(document) for identifier, document in sorted(documents.items())}
    files[UNLINKED] = format_lexeme({"entries": unlinked})
    lexeme_count = sum("mergedInto" not in document for document in documents.values())
    sourceless = sorted(identifier for identifier, document in documents.items()
                        if "mergedInto" not in document and not document.get("sources"))
    glossless = sum(1 for document in documents.values() for sense in document.get("senses", []) if "gloss" not in sense)
    text = [
        "# Import of the Ugaritic Lexeme Registry",
        "",
        f"{lexeme_count} lexemes, {len(documents) - lexeme_count} redirects of merged lexemes, "
        f"{len(unlinked)} entries that link to no lexeme. {len(waiting)} lexemes have no category yet; "
        f"{glossless} senses have no gloss yet. {hints} links of Wiktionary, the Ukrainian glossary "
        "and the parser's tagging list left out: they are hints for annotation, not sources.",
        "",
        f"## Lexemes no dictionary names ({len(sourceless)})",
        "",
        *[f"- {identifier} {documents[identifier].get('lemma', '')}" for identifier in sourceless],
        "",
        f"## Where the categories of lexemes without senses come from ({sum(origins.values())})",
        "",
        *[f"- {origin}: {count}" for origin, count in origins.most_common()],
        "",
        f"## Lexemes split by category ({len(split_report)})",
        "",
        *[f"- {line}" for line in split_report],
        "",
        f"## Lexemes without a category ({len(waiting)})",
        "",
        *[f"- {identifier} {label(identifier)}" for identifier in waiting],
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
