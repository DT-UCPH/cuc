"""What a person still has to decide about the lexemes of the annotations, as a Markdown list."""

from __future__ import annotations

from collections import Counter, defaultdict

from .lexemes import Lexicon, categories, divided
from .readings import word_analyses


def describe(lexicon: Lexicon, identifier: str) -> str:
    document = lexicon.documents[identifier]
    glosses = "; ".join(sense["gloss"]["en"] for sense in document["senses"] if "en" in sense.get("gloss", {}))
    homonym = f" ({document['homonym']})" if "homonym" in document else ""
    return f"{identifier} {document['lemma']}{homonym}, {document.get('pos', 'no category')}: {glosses}"


def lexeme_report(documents: list[dict], lexicon: Lexicon) -> str:
    counts: Counter = Counter()
    unresolved: dict = defaultdict(list)
    differing: dict = defaultdict(list)
    tablets = []
    for document in documents:
        before = counts.copy()
        for annotation in document["annotations"]:
            place = annotation["target"]["start"]["line"]
            for row in (word for item in annotation["alternatives"] for word in word_analyses(item)):
                items = row.get("lexemes", [])
                counts["analyses"] += 1
                counts["not checked"] += not items
                for item, (pos, gloss) in zip(items, divided(row["pos"], row["gloss"], len(items))):
                    reason = item.get("unresolved")
                    counts[reason or "linked"] += 1
                    if reason in ("not-found", "ambiguous"):
                        unresolved[reason, lexicon.label(item, "dulat"), pos, gloss].append(place)
                    elif not reason:
                        lexeme = lexicon.documents[lexicon.current(item["id"])]
                        counts["with a sense"] += "sense" in item
                        counts["several senses, none chosen"] += "sense" not in item and len(lexeme["senses"]) > 1
                        if categories(pos) and lexeme.get("pos") not in categories(pos):
                            differing[item["id"], pos, gloss].append(place)

        tablets.append((document["tablet"], *(counts[name] - before[name] for name in ("not checked", "not-found", "ambiguous"))))

    lines = ["# Lexemes of the analyses", "", "| | number |", "|---|---|"]
    lines += [f"| {name} | {counts[name]:,} |" for name in (
        "analyses", "linked", "with a sense", "several senses, none chosen", "not-found", "ambiguous", "unidentified",
        "not checked")]
    lines += ["", "## What is left on each tablet", "", "| | not checked | not found | ambiguous |", "|---|---|---|---|"]
    lines += [f"| {name} | " + " | ".join(map(str, left)) + " |" for name, *left in tablets if any(left)]
    lines += ["", "## Labels that lead to no lexeme, or to several", ""]
    for (reason, label, pos, gloss), places in sorted(unresolved.items()):
        lines.append(f"- `{label}`, {pos}, “{gloss}” ({reason}): {', '.join(dict.fromkeys(places))}")
        lines += [f"  - {describe(lexicon, item)}" for item in lexicon.named(label, {})]
    lines += ["", "## The part of speech is not the lexeme's", ""]
    for (identifier, pos, gloss), places in sorted(differing.items()):
        lines.append(f"- {pos}, “{gloss}” → {describe(lexicon, identifier)}: {', '.join(dict.fromkeys(places))}")
    return "\n".join(lines) + "\n"
