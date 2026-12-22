"""How an analysis reads the letters of its place on the tablet.

A place is one or more words of the TF text. ``reading`` says what an analysis reads there, as an edition
prints it: ``inbb`` for the two TF words ``in`` and ``bb``, ``[n]šb`` with a restored letter, ``d k ym`` for
one TF word that is three words. Without ``reading`` an analysis reads the TF word as it is.

An analysis of several words has one item in ``parts`` for each of them. Editors and the lexicon work with
one row for an analysis. ``packed`` writes the parts into that row (``d k(I) ym(II)/``) and ``unpacked``
reads them back.
"""

from __future__ import annotations

from itertools import product
import re
from uuid import UUID, uuid5

SEPARATOR = " | "
FIELDS = ("analysis", "pos", "gloss")
PAIRS = {"[": "]", "<": ">", "(": ")", "{": "}", "⸢": "⸣", "⌈": "⌉"}
READING_RE = re.compile(rf"[\w\s?!*{re.escape(''.join([*PAIRS, *PAIRS.values()]))}]+")
EMPTY = re.compile(r"\[[\s.]*\]|\{[\s.]*\}|\([\s.]*\)|<[\s.]*>")
AYIN = str.maketrans("ʿʕ", "ˤˤ")


def normalized(text: str) -> str:
    """The reading with single spaces and the ayin of the reviewed files. A bracket that spans words is
    closed and opened again between them, so each word can be read by itself: ``[k bn]`` is ``[k] [bn]``."""
    words, opened = [], ""
    for word in text.translate(AYIN).split():
        start = opened
        for char in word:
            if char in PAIRS:
                opened += char
            elif opened and char == PAIRS[opened[-1]]:
                opened = opened[:-1]
        words.append(start + word + "".join(PAIRS[char] for char in reversed(opened)))
    return " ".join(words)


def letters(text: str) -> str:
    """The letters that are read. Erased [[ ]] and superfluous { } ones are not."""
    text = re.sub(r"\[\[.*?\]\]|\{[^}]*\}", "", text.translate(AYIN))
    return "".join(char for char in text if char.isalnum())


def every_letter(text: str) -> str:
    return "".join(char for char in text.translate(AYIN) if char.isalnum())


def source_reading(words: list[dict]) -> str:
    """The TF words as a reviewer starts to edit them: with their brackets, without dividers and empty gaps."""
    result = []
    for word in words:
        text = word["signSpan"].translate(AYIN)
        while (shorter := EMPTY.sub("", text)) != text:
            text = shorter
        text = re.sub(r"[\s.]", "", text)
        # A sign span can hold what the word itself does not have.
        result.append(normalized(text if every_letter(text) == every_letter(word["surface"]) else word["surface"]))
    return " ".join(filter(None, result))


def reading_of(annotation: dict, alternative: dict) -> str:
    return alternative.get("reading") or source_reading(annotation["words"])


def problem(annotation: dict, alternative: dict) -> str | None:
    """What is wrong with the reading of an analysis."""
    reading, parts = alternative.get("reading"), alternative.get("parts")
    if reading is None:
        return "An analysis of several TF words needs a reading" if len(annotation["words"]) > 1 else None
    if reading != normalized(reading) or not READING_RE.fullmatch(reading):
        return f"Reading “{reading}”: use letters, brackets and single spaces"
    words = reading.split()
    if not all(letters(word) for word in words):
        return f"Reading “{reading}”: each word needs a letter"
    if len(words) != len(parts or [None]):
        return f"The reading “{reading}” and its analysis do not have the same number of words"
    return None


def word_analyses(alternative: dict) -> list[dict]:
    """The alternative as one flat analysis for each word that it reads."""
    if "parts" not in alternative:
        return [alternative]
    shared = {key: value for key, value in alternative.items() if key not in ("parts", "reading")}
    return [{**shared, **part, "reading": word}
            for word, part in zip(alternative["reading"].split(), alternative["parts"])]


def packed(alternative: dict) -> dict:
    """The alternative as one row."""
    if "parts" not in alternative:
        return alternative
    parts = alternative["parts"]
    result = {key: value for key, value in alternative.items() if key != "parts"}
    result["analysis"] = (" ".join(part["analysis"] or "?" for part in parts)
                          if any(part["analysis"] for part in parts) else "")
    for key in ("pos", "gloss"):
        values = [part[key] for part in parts]
        result[key] = SEPARATOR.join(value or "?" for value in values) if any(values) else ""
    if any("lexemes" in part for part in parts):
        result["lexemes"] = [item for part in parts for item in part.get("lexemes", [{"unresolved": "not-found"}])]
    return result


def unpacked(alternative: dict) -> dict:
    """The row as an alternative, with parts when its reading has several words."""
    words = alternative.get("reading", "").split()
    if len(words) < 2:
        return alternative
    count, reading = len(words), alternative["reading"]
    columns = {"analysis": alternative["analysis"].split()}
    columns.update({key: [value.strip() for value in alternative[key].split("|")] for key in ("pos", "gloss")})
    for key, values in columns.items():
        if not alternative[key].strip():
            columns[key] = [""] * count
        elif len(values) != count:
            name = {"analysis": "the analysis", "pos": "the POS", "gloss": "the gloss"}[key]
            how = "a space" if key == "analysis" else "|"
            raise ValueError(f"“{reading}” is {count} words. Give {name} of each word, divided by {how}.")
    lexemes = alternative.get("lexemes", [])
    if lexemes and len(lexemes) != count:
        raise ValueError(f"“{reading}” is {count} words. Choose a lexeme for each of them.")
    result = {key: value for key, value in alternative.items() if key not in (*FIELDS, "lexemes")}
    result["parts"] = [
        {**{key: "" if values[index] == "?" else values[index] for key, values in columns.items()},
         **({"lexemes": [lexemes[index]]} if lexemes else {})}
        for index in range(count)]
    return result


def analyses_of_word(annotation: dict, index: int) -> list[dict]:
    """The analyses that concern one TF word of the place: its own part where the words of a reading
    are the TF words, else the whole analysis."""
    words = annotation["words"]
    own = letters(source_reading(words[index:index + 1]))
    result = []
    for alternative in annotation["alternatives"]:
        parts = word_analyses(alternative)
        same = len(words) > 1 and len(parts) == len(words) and letters(parts[index]["reading"]) == own
        result.append(parts[index] if same else packed(alternative))
    return result


def combined(items: list[dict], identifier: UUID) -> list[dict]:
    """Every choice of one analysis for each of these neighbouring places, as analyses of all of them together."""
    result = []
    several = [index for index, item in enumerate(items) if len(item["alternatives"]) > 1]
    for choice in product(*(item["alternatives"] for item in items)):
        parts, comments, parallels = [], [], []
        for row in choice:
            parts += [{key: word[key] for key in (*FIELDS, "lexemes") if key in word} for word in word_analyses(row)]
            comments += [comment for comment in row["comments"] if comment not in comments]
            parallels += [text for text in row["parallels"] if text not in parallels]
        # An analysis keeps its identity while the other places have only one.
        name = (choice[several[0] if several else 0]["id"] if len(several) < 2 else
                str(uuid5(identifier, "/".join(row["id"] for row in choice))))
        shared = {key: choice[0][key] if all(row[key] == choice[0][key] for row in choice) else "unassigned"
                  for key in ("language", "writingSystem")}
        row = {"id": name, **shared, "comments": comments, "parallels": parallels,
               "reading": " ".join(reading_of(item, row) for item, row in zip(items, choice))}
        result.append({**row, "parts": parts} if len(parts) > 1 else {**row, **parts[0]})
    return result


def separated(annotation: dict) -> list[list[dict]] | None:
    """The analyses of each TF word, when every analysis of the place reads its words as TF divides them."""
    words = annotation["words"]
    own = [source_reading([word]) for word in words]
    rows = annotation["alternatives"]
    if len(words) < 2 or any(row["reading"].split() != own for row in rows):
        return None
    result: list[list[dict]] = [[] for _ in words]
    for row in rows:
        for index, part in enumerate(word_analyses(row)):
            part = {key: value for key, value in part.items() if key not in ("reading", "id")}
            # The remarks are about the place, so its first word keeps them.
            if index:
                part.update(comments=[], parallels=[])
            if part not in result[index]:
                result[index].append(part)
    return result
