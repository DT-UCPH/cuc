"""Coordinate space derived from the published TF tablet export."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import hashlib
from hashlib import sha256
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

WORD_LANGUAGES_FILENAME = "word_languages.json"


@dataclass(frozen=True)
class Word:
    token: int
    line: str
    occurrence: int
    offset: int
    text: str
    surface: str
    sign_span: str

    def point(self, offset: int) -> dict:
        if type(offset) is not int or not 0 <= offset <= len(self.text):
            raise ValueError(f"Invalid offset in TF word {self.token}")
        return {"line": self.line, "occurrence": self.occurrence, "offset": self.offset + offset}

    def reference(self) -> dict:
        return {"tokenId": self.token, "surface": reviewed_surface(self.surface), "signSpan": self.sign_span}


def place_id(tablet: str, version: str, tokens) -> str:
    """The identifier of an annotation of these TF words. It is the same whoever makes the annotation first."""
    prefix = "https://github.com/DT-UCPH/cuc/legacy-review"
    return str(uuid5(NAMESPACE_URL, f"{prefix}/{version}/{tablet}/{'/'.join(map(str, tokens))}"))


def reviewed_surface(surface: str) -> str:
    """Spell ayin ˤ, as reviewed surfaces do; TF and the sign span print ʿ."""
    return surface.translate(str.maketrans("ʿʕ", "ˤˤ"))


def normalized_surface(surface: str) -> str:
    return surface.translate(str.maketrans("ˤʿ", "ʕʕ")).strip()


class TabletSource:
    """Immutable text and lookup tables for one exported tablet.

    Offsets count code points within a printed line, with an occurrence index
    for repeated line labels. A span crossing lines includes an LF.
    """

    def __init__(
        self, tablet: str, version: str, tsv: str, readings: dict | None = None, boundaries=(),
        languages: dict | None = None,
    ):
        self.tablet = tablet
        # File names have _ for the slash of an excavation number: RIH 83_20C has the lines of RIH 83/20C.
        name = tablet.replace("_", "/")
        # Word languages from TF, keyed by token. Words TF labels Ugaritic are
        # omitted; None means the export predates word languages. They are
        # kept out of the corpus fingerprint so existing files stay valid.
        self.languages = None if languages is None else {int(token): value for token, value in languages.items()}
        self.words: dict[int, Word] = {}
        self.lines: dict[tuple[str, int], tuple[int, int]] = {}
        occurrences: Counter[str] = Counter()
        line_texts: list[str] = []
        fingerprint = []
        line = ""
        text = ""
        absolute_offset = 0

        def finish_line():
            if not line:
                return 0
            self.lines[line, occurrences[line]] = (absolute_offset, len(text))
            line_texts.append(text)
            return len(text) + 1

        for raw in tsv.split("\n"):
            if not raw.strip():
                continue
            if raw.startswith("#"):
                absolute_offset += finish_line()
                line = raw.split("\t", 1)[0].partition(" ")[2]
                if line != name and not line.startswith(name + " "):
                    raise ValueError(f"Unexpected source line {line!r} for {tablet}")
                occurrences[line] += 1
                fingerprint.append(line)
                text = ""
                continue
            fields = raw.split("\t")
            if len(fields) != 4 or not fields[0].isdigit() or not line:
                raise ValueError(f"Invalid TF export row for {tablet}")
            token, surface, _, signs = fields
            runs = readings.get(token) if readings is not None else None
            if readings is not None and runs is None:
                raise ValueError(f"Missing reading for TF word {token}")
            # Match the Reviewer range editor, including its separator rule.
            word_text = "".join(run[0] for run in runs) if runs else signs.strip() or surface or "∅"
            if text and not text[-1].isspace():
                text += " "
            word_id = int(token)
            if word_id in self.words:
                raise ValueError(f"Repeated TF word ID {token} in {tablet}")
            self.words[word_id] = Word(
                word_id, line, occurrences[line], len(text), word_text, surface, signs,
            )
            fingerprint.append([word_id, surface, signs, runs])
            text += word_text

        finish_line()
        if not self.words:
            raise ValueError(f"No TF words in {tablet}")
        self.text = "\n".join(line_texts)
        self.order = {token: index for index, token in enumerate(self.words)}
        self.tokens = tuple(self.words)
        serialized = json.dumps([fingerprint, boundaries], ensure_ascii=False, sort_keys=True)
        self.corpus = {
            "tfVersion": version,
            "transcription": "cuc-reviewer-reading-v1" if readings is not None else "cuc-sign-span-v1",
            "sha256": hashlib.sha256(serialized.encode("utf-8")).hexdigest(),
        }

    def word_metadata(self, token: int) -> dict:
        """The language and writing system TF gives one word."""
        from .validation import annotation_metadata

        if self.languages is None:
            return annotation_metadata()
        return annotation_metadata(overrides={"language": self.languages.get(int(token), "ugaritic")})

    def words_metadata(self, tokens) -> dict:
        """Shared TF classification of several words; unassigned where they differ."""
        values = [self.word_metadata(token) for token in tokens]
        return {key: values[0][key] if all(item[key] == values[0][key] for item in values) else "unassigned"
                for key in values[0]}

    def absolute(self, point: dict) -> int:
        key = (point["line"], point["occurrence"])
        if key not in self.lines:
            raise ValueError(f"Source line not found: {key[0]} (occurrence {key[1]})")
        start, length = self.lines[key]
        if not 0 <= point["offset"] <= length:
            raise ValueError(f"Offset outside source line {key[0]}")
        return start + point["offset"]

    def target(self, start: dict, end: dict) -> dict:
        left, right = self.absolute(start), self.absolute(end)
        if left >= right:
            raise ValueError("Select a nonempty source range in reading order")
        return {
            "start": start,
            "end": end,
            "exact": self.text[left:right],
            "prefix": self.text[max(0, left - 24):left],
            "suffix": self.text[right:right + 24],
        }

    def sort_key(self, annotation: dict) -> tuple:
        target = annotation["target"]
        return self.absolute(target["start"]), self.absolute(target["end"]), annotation["id"]


def read_object(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return data


def word_languages(directory: Path) -> dict | None:
    """The words that TF does not label Ugaritic, by tablet: the Reviewer's export or the toolkit's own."""
    reviewer = directory / "languages.json"
    if reviewer.is_file():
        return read_object(reviewer)["tablets"]
    toolkit = directory / WORD_LANGUAGES_FILENAME
    if not toolkit.is_file():
        return None
    names = {name: name.lower() for name in ("Ugaritic", "Hurrian", "Akkadian", "Sumerian", "Hittite", "Egyptian")}
    names[None] = "unassigned"
    manifest = read_object(toolkit)
    # The manifest describes the files it was written with. A file exported again without it
    # would get the languages of other words, so a stale manifest is refused.
    for path in sorted(directory.glob("*.tsv")):
        entry = manifest.get(path.name)
        if entry is None or entry.get("sha256") != sha256(path.read_bytes()).hexdigest():
            raise ValueError(f"{toolkit.name} does not describe {path.name} as it is now. Export the TF source again.")
    result = {}
    for filename, entry in manifest.items():
        unknown = set(entry["skipped"].values()) - names.keys()
        if unknown:
            raise ValueError(f"Unknown TF language {sorted(map(str, unknown))[0]!r} in {toolkit}")
        result[filename.removesuffix(".tsv")] = {
            token: names[value] for token, value in entry["skipped"].items() if names[value] != "ugaritic"}
    return result


class SourceExport:
    """Read the existing raw TF export or the Reviewer's rich export."""

    def __init__(self, directory: Path, version: str):
        self.directory = directory
        self.version = version
        manifest = directory.parent / "navigation.json"
        if manifest.is_file() and read_object(manifest)["version"] != version:
            raise ValueError("Navigation export was generated from another TF version")
        readings_path = directory / "readings.json"
        self.readings = read_object(readings_path) if readings_path.is_file() else None
        boundaries_path = directory / "boundaries.json"
        self.boundaries = read_object(boundaries_path) if boundaries_path.is_file() else {}
        self.languages = word_languages(directory)

    def tablet(self, tablet: str) -> TabletSource:
        tsv = (self.directory / f"{tablet}.tsv").read_text(encoding="utf-8")
        languages = None if self.languages is None else self.languages.get(tablet, {})
        return TabletSource(tablet, self.version, tsv, self.readings, self.boundaries.get(tablet, []), languages)
