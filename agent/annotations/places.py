"""Convert annotations of schema versions 1 to 3 to places.

Those versions had the words as TF divides them, and beside them ranges: a primary range joined words, and a
secondary one held another reading of some letters. A TF word that is several words had all of them in the
fields of one analysis (``k(I) rs[/``). Now everything that a place can be read as is in one annotation.
"""

from __future__ import annotations

from uuid import UUID, uuid5

from .readings import (
    FIELDS, SEPARATOR, combined, every_letter, letters, normalized, packed, source_reading, unpacked)
from .source import TabletSource, place_id

OPENING = "[<({⸢⌈"


def reconstructed(analysis: str) -> str:
    from .linguistics import linter
    return linter().reconstruct_surface_from_analysis(analysis)


def divided(reading: str, words: list[str]) -> str:
    """The reading with a space after the letters of each word: ``dkym`` and ``d``, ``k``, ``ym`` give ``d k ym``."""
    if letters(reading) != "".join(words) or not all(words):
        return normalized(" ".join(filter(None, words)))
    ends = [sum(map(len, words[:index])) for index in range(1, len(words))]
    result, read, due, erased = "", 0, False, ""
    for position, char in enumerate(reading):
        if due and (char.isalnum() or char in OPENING):
            result, due = result + " ", False
        if reading.startswith("[[", position) or char == "{":
            erased = "]]" if char == "[" else "}"
        result += char
        if erased and result.endswith(erased):
            erased = ""
        elif char.isalnum() and not erased:
            read += 1
            due = read in ends
    return normalized(result)


def read_as(alternative: dict, reading: str) -> dict:
    """An analysis of an earlier version with the reading it belongs to."""
    count = len(alternative["analysis"].split())
    if count < 2:
        return {**alternative, "reading": normalized(reading)}
    words = [reconstructed(word) for word in alternative["analysis"].split()]
    row = {**alternative, "reading": divided(reading, words)}
    for key in ("pos", "gloss"):
        value = row[key]
        for separator in (SEPARATOR, "; "):
            if len(value.split(separator)) == count:
                row[key] = SEPARATOR.join(value.split(separator))
                break
        else:
            # Nothing says which word the text is about.
            row[key] = SEPARATOR.join([value.replace(SEPARATOR, "; "), *["?"] * (count - 1)]) if value else ""
    if (missing := count - len(row.get("lexemes", []))) and "lexemes" in row:
        row["lexemes"] = (row["lexemes"] + [{"unresolved": "not-found"}] * missing)[:count]
    return unpacked(row)


def as_place(item: dict) -> dict:
    """A primary annotation as a place."""
    words = item["words"]
    own = source_reading(words)
    text = item.get("editedSurface") or own.replace(" ", "")
    rows = []
    for row in item["alternatives"]:
        row = read_as(row, text)
        if len(words) == 1 and row["reading"] == own:
            del row["reading"]
        rows.append(row)
    return {**{key: value for key, value in item.items() if key not in ("role", "editedSurface", "reconstruction")},
            "alternatives": rows}


class Places:
    """The annotations of one document, made into places that do not overlap."""

    def __init__(self, document: dict, source: TabletSource | None):
        self.document = document
        self.source = source
        items = document["annotations"]
        self.lines: dict = {}
        for item in items:
            for end in ("start", "end"):
                point = item["target"][end]
                self.lines.setdefault((point["line"], point["occurrence"]), len(self.lines))
        self.places = [item if "role" not in item else as_place(item)
                       for item in items if item.get("role") != "secondary"]
        self.others = [item for item in items if item.get("role") == "secondary"]

    def key(self, point: dict) -> tuple[int, int]:
        return self.lines[point["line"], point["occurrence"]], point["offset"]

    def span(self, item: dict) -> tuple:
        return self.key(item["target"]["start"]), self.key(item["target"]["end"])

    def covered(self, item: dict) -> list[dict]:
        """The places that a range touches. Words without an analysis get an empty one."""
        start, end = self.span(item)

        def touched():
            return [place for place in self.places if self.span(place)[0] < end and start < self.span(place)[1]]

        found = touched()
        known = {word["tokenId"] for place in found for word in place["words"]}
        if self.source is not None:
            first, last = self.source.absolute(item["target"]["start"]), self.source.absolute(item["target"]["end"])
            tokens = [word.token for word in self.source.words.values()
                      if (left := self.source.absolute(word.point(0))) < last and first < left + len(word.text)]
        else:
            tokens = [word["tokenId"] for word in item.get("words", [])]
        missing = [token for token in tokens if token not in known]
        if not found and missing and self.source is None:
            # The range is all that is known of its words.
            place = {**as_place({**item, "alternatives": []}), "alternatives": []}
            self.places.append(place)
            return [place]
        if missing and self.source is None or not found and not missing:
            raise ValueError(f"{item['target']['start']['line']}: open this tablet in CUC Reviewer to convert "
                             f"the range “{item['target']['exact'].strip()}”")
        for token in missing:
            word = self.source.words[token]
            self.lines.setdefault((word.line, word.occurrence), len(self.lines))
            self.places.append({
                "id": place_id(self.source.tablet, self.source.corpus["tfVersion"], [token]),
                "target": self.source.target(word.point(0), word.point(len(word.text))),
                "words": [word.reference()], "alternatives": []})
        return sorted(touched(), key=self.span)

    def joined_target(self, places: list[dict]) -> dict:
        first, last = places[0]["target"], places[-1]["target"]
        text = first["exact"]
        for before, after in zip(places, places[1:]):
            end, start = before["target"]["end"], after["target"]["start"]
            same_line = self.key(end)[0] == self.key(start)[0]
            text += (" " * (start["offset"] - end["offset"]) if same_line else "\n") + after["target"]["exact"]
        return {"start": first["start"], "end": last["end"], "exact": text,
                "prefix": first["prefix"], "suffix": last["suffix"]}

    def tokens(self, item: dict, places: list[dict]) -> list[int]:
        """The words of a range. An edited surface stands for all the words of the places it touches."""
        return [word["tokenId"] for place in ([item] if "words" in item else places) for word in place["words"]]

    def reading(self, item: dict, places: list[dict]) -> dict:
        """A range as one item to combine: its analyses, with the letters of its words that it leaves out."""
        if "words" in item:
            text = item.get("editedSurface") or source_reading(item["words"]).replace(" ", "")
            return {"id": item["id"], "words": item["words"],
                    "alternatives": [read_as(row, text) for row in item["alternatives"]]}
        first, last = places[0]["target"], places[-1]["target"]
        exact = self.joined_target(places)["exact"]
        head = tail = ""
        if item["target"]["start"]["line"] == first["start"]["line"]:
            head = exact[:item["target"]["start"]["offset"] - first["start"]["offset"]]
        if item["target"]["end"]["line"] == last["end"]["line"]:
            tail = exact[len(exact) - (last["end"]["offset"] - item["target"]["end"]["offset"]):] if (
                last["end"]["offset"] > item["target"]["end"]["offset"]) else ""
        rows = []
        for row in item["alternatives"]:
            row = packed(read_as(row, item["editedSurface"]))
            before, after = every_letter(head), every_letter(tail)
            if before or after:
                count = len(row["reading"].split())
                row["reading"] = " ".join(filter(None, (before, row["reading"], after)))
                row["analysis"] = " ".join(["?"] * bool(before) + [row["analysis"] or " ".join("?" * count)] + ["?"] * bool(after))
                for key in ("pos", "gloss"):
                    row[key] = SEPARATOR.join(["?"] * bool(before) + [row[key] or SEPARATOR.join("?" * count)] + ["?"] * bool(after))
                if "lexemes" in row:
                    unknown = [{"unresolved": "not-found"}]
                    row["lexemes"] = unknown * bool(before) + row["lexemes"] + unknown * bool(after)
            rows.append(unpacked(row))
        return {"id": item["id"], "words": [word for place in places for word in place["words"]], "alternatives": rows}

    def merge(self) -> list[dict]:
        groups: list[tuple[list[dict], list[tuple[dict, list[dict]]]]] = []
        for item in sorted(self.others, key=self.span):
            covered = self.covered(item)
            for group in [group for group in groups if any(place in group[0] for place in covered)]:
                groups.remove(group)
                covered_all = [*group[0], *(place for place in covered if place not in group[0])]
                groups.append((sorted(covered_all, key=self.span), [*group[1], (item, covered)]))
                break
            else:
                groups.append((covered, [(item, covered)]))
        for places, ranges in groups:
            self.places = [place for place in self.places if place not in places]
            self.places.append(self.merged(places, ranges))
        return sorted(self.places, key=self.span)

    def merged(self, places: list[dict], ranges: list[tuple[dict, list[dict]]]) -> dict:
        tokens = [word["tokenId"] for place in places for word in place["words"]]
        identifier = places[0]["id"] if len(places) == 1 else place_id(
            self.document["tablet"], self.document["corpus"]["tfVersion"], tokens)
        # Ranges beside each other belong to one reading of the place, overlapping ones to different readings.
        layers: list[list[tuple[dict, list[dict]]]] = []
        for item, covered in ranges:
            for layer in layers:
                if not {*self.tokens(item, covered)} & {token for entry in layer for token in self.tokens(*entry)}:
                    layer.append((item, covered))
                    break
            else:
                layers.append([(item, covered)])
        blank = {"id": identifier, "language": "ugaritic", "writingSystem": "alphabetic",
                 **dict.fromkeys(FIELDS, ""), "comments": [], "parallels": []}

        def plain(place):
            """The analyses of a place without its remarks, which its own reading has."""
            return {**place, "alternatives": [{**row, "comments": [], "parallels": []}
                                              for row in place["alternatives"] or [blank]]}

        rows = []
        if any(place["alternatives"] for place in places):
            rows += places[0]["alternatives"] if len(places) == 1 else combined(
                [place if place["alternatives"] else plain(place) for place in places], UUID(identifier))
        for layer in layers:
            taken = {token: entry for entry in layer for token in self.tokens(*entry)}
            items, done = [], []
            for place in places:
                own = [word["tokenId"] for word in place["words"]]
                if not any(token in taken for token in own):
                    items.append(plain(place))
                    continue
                for word in place["words"]:
                    entry = taken.get(word["tokenId"])
                    if entry is None:
                        items.append({"words": [word], "alternatives": [blank]})
                    elif entry[0] not in done:
                        items.append(self.reading(*entry))
                        done.append(entry[0])
            rows += items[0]["alternatives"] if len(items) == 1 else combined(items, UUID(identifier))
        used: set = set()
        for index, row in enumerate(rows):
            if row["id"] in used:
                rows[index] = {**row, "id": str(uuid5(UUID(identifier), f"reading/{index}/{row['id']}"))}
            used.add(rows[index]["id"])
        words = [word for place in places for word in place["words"]]
        if len(words) == 1:
            own = source_reading(words)
            rows = [{key: value for key, value in row.items() if key != "reading" or value != own} for row in rows]
        credits = [item["attribution"] for item in (*places, *(item for item, _ in ranges)) if "attribution" in item]
        attribution = max(credits, key=lambda credit: credit.get("updated", ""), default=None)
        return {"id": identifier, "target": self.joined_target(places), "words": words, "alternatives": rows,
                **({"attribution": attribution} if attribution else {})}


def with_places(document: dict, source: TabletSource | None = None) -> dict:
    return {**document, "annotations": Places(document, source).merge()}
