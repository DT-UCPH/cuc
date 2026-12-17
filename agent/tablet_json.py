"""The JSON tables of the automatic parser, and a row view of every tablet file.

``auto_parsing/<TF version>/KTU *.json`` holds the parser's output. A word has its language and
writing system beside its alternatives, so a user of the table needs no other file to see which
words are not Ugaritic. Reviewed analyses are in ``annotations/KTU *.json`` (``annotations/README.md``).

The refinement steps, the linter and the audit scripts work on rows: one line per alternative,
fields separated by tabs. ``table_lines`` gives these rows for either kind of file. Each row has
the position of its analysis in the JSON, so a reported line number can be opened in an editor.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
import json
from pathlib import Path
import re

from annotations.lexemes import Lexicon, filled
from annotations.linguistics import HEADER as ANNOTATION_HEADER, annotation_fields, row_text
from numeric_tokens import is_numeric_surface

TABLE_HEADER = "id\tsurface form\tmorphological parsing\tDULAT\tPOS\tgloss\tcomments"
FIELDS = ("analysis", "dulat", "pos", "gloss", "comment")
# The corpus holds only the alphabetic texts, and TF has no feature for the writing system.
WRITING_SYSTEM = "alphabetic"
_ANALYSIS_LINE_RE = re.compile(r'\s*\{?"analysis": ')


def build_table(rows: Iterable[str], tablet: str, version: str, languages: dict[str, str] | None,
                lexicon: Lexicon | None = None) -> dict:
    """The JSON table for a tablet's seven-column rows.

    ``languages`` has the words that TF does not label Ugaritic (``annotations.source.word_languages``).
    None means that the export has no word languages. ``lexicon`` adds the ``lexemes`` of each
    analysis of a Ugaritic word, as in an annotation file. The label they come from is in ``dulat``.
    """
    lines: list[dict] = []
    seen: set[int] = set()
    for raw in rows:
        fields = raw.split("\t")
        if raw.startswith("#"):
            lines.append({"line": fields[0].lstrip("#- ").strip(), "words": []})
            continue
        if not fields[0].isdigit():
            continue
        if len(fields) != 7:
            raise ValueError(f"{tablet}: expected 7 fields for word {fields[0]}, got {len(fields)}")
        token = int(fields[0])
        words = lines[-1]["words"]
        if not words or words[-1]["tokenId"] != token:
            if token in seen:
                raise ValueError(f"{tablet}: the alternatives of word {token} are not together")
            seen.add(token)
            word = {"tokenId": token, "surface": fields[1]}
            if languages is not None:
                word |= {"language": languages.get(fields[0], "ugaritic"), "writingSystem": WRITING_SYSTEM}
            words.append(word | {"alternatives": []})
        alternative: dict = dict(zip(FIELDS, fields[2:]))
        if lexicon is not None and words[-1].get("language", "ugaritic") == "ugaritic":
            alternative |= parser_lexemes(alternative, lexicon)
        # In the tables an empty field says that the parser knows nothing. The comment is text of its own.
        alternative |= {key: filled(alternative[key]) for key in FIELDS if key != "comment"}
        words[-1]["alternatives"].append(alternative)
    return {"schemaVersion": 1, "tablet": tablet, "tfVersion": version, "lines": lines}


def parser_lexemes(alternative: dict, lexicon: Lexicon) -> dict:
    """What the parser says about the lexemes: it cannot call a word unidentified, it only has not found one."""
    items = lexicon.resolve(alternative["dulat"], alternative["pos"], alternative["gloss"])
    lexemes = [{"unresolved": "ambiguous" if item["unresolved"] == "ambiguous" else "not-found"}
               if "unresolved" in item else {key: value for key, value in item.items() if key != "references"}
               for item in items]
    return {"lexemes": lexemes} if lexemes else {}


def format_table(table: dict) -> str:
    """Canonical JSON text with one analysis per line, which keeps a regeneration's diff readable."""
    def dump(value):
        return json.dumps(value, ensure_ascii=False, allow_nan=False)

    def block(opening: str, items: list[str], indent: str) -> str:
        return f"{opening}[\n" + ",\n".join(items) + f"\n{indent}]" if items else f"{opening}[]"

    lines = []
    for line in table["lines"]:
        words = []
        for word in line["words"]:
            head = dump({key: value for key, value in word.items() if key != "alternatives"})
            alternatives = [f"   {dump(item)}" for item in word["alternatives"]]
            words.append("  " + block(f'{head[:-1]}, "alternatives": ', alternatives, "  ") + "}")
        lines.append(" " + block(f'{{"line": {dump(line["line"])}, "words": ', words, " ") + "}")
    head = dump({key: value for key, value in table.items() if key != "lines"})
    return block(f'{head[:-1]}, "lines": ', lines, "") + "}\n"


def write_table(path: Path, table: dict) -> None:
    """Replace the file as a whole, so that an interrupted run cannot leave half a table."""
    path.parent.mkdir(parents=True, exist_ok=True)
    unfinished = path.with_name(f".{path.name}.tmp")
    try:
        unfinished.write_text(format_table(table), encoding="utf-8", newline="\n")
        unfinished.replace(path)
    finally:
        unfinished.unlink(missing_ok=True)


def require_source_words(table: dict, source: str) -> None:
    """Refuse a table whose words are not the words of its TF source, in order and line by line.

    A refinement step that loses a word, or a table kept from an earlier export of the same
    TF version, would otherwise be published with words or languages that are not TF's.
    """
    letters = str.maketrans({"ʿ": "ˤ", "ʕ": "ˤ"})
    expected, line = [], None
    for raw in source.splitlines():
        fields = raw.split("\t")
        if raw.startswith("#"):
            line = fields[0].lstrip("#- ").strip()
        elif fields[0].isdigit():
            expected.append((line, int(fields[0]), fields[1].translate(letters)))
    found = [(item["line"], word["tokenId"], word["surface"].translate(letters))
             for item in table["lines"] for word in item["words"]]
    if found != expected:
        position = next((index for index, pair in enumerate(zip(found, expected)) if pair[0] != pair[1]),
                        min(len(found), len(expected)))
        have = found[position] if position < len(found) else "nothing"
        want = expected[position] if position < len(expected) else "nothing"
        raise ValueError(f"{table['tablet']}: the table's word {position + 1} is {have}, but TF has {want}.")


def row_values(alternative: dict) -> list[str]:
    """The fields as the steps and the linter read them, with "?" for an analysis the parser has not found.
    An empty analysis beside a DULAT label and without a reason stays empty: that is an error."""
    values = [alternative[key] for key in FIELDS]
    if not values[0] and (not values[1] or any("unresolved" in item for item in alternative.get("lexemes", []))):
        values[:4] = [value or "?" for value in values[:4]]
    return values


def is_checked(language: str, surface: str) -> bool:
    """Ugaritic rules hold for words marked Ugaritic. Figures have their own rule in any language."""
    return language == "ugaritic" or is_numeric_surface(surface)


def _document_rows(document: dict) -> Iterator[tuple[str, bool]]:
    """Each row, and whether the linter checks it. A file without languages is Ugaritic."""
    if "annotations" in document:
        for annotation in document["annotations"]:
            yield "# " + annotation["target"]["start"]["line"], True
            words = annotation.get("words") or [{"tokenId": ""}]
            for alternative in annotation["alternatives"]:
                fields = annotation_fields(annotation, alternative)
                yield (row_text([str(words[0]["tokenId"]), *fields]),
                       is_checked(alternative.get("language", "ugaritic"), fields[0]))
    else:
        for line in document["lines"]:
            yield "# " + line["line"], True
            for word in line["words"]:
                for alternative in word["alternatives"]:
                    yield (row_text([str(word["tokenId"]), word["surface"], *row_values(alternative)]),
                           is_checked(word.get("language", "ugaritic"), word["surface"]))


def table_lines(path: Path, ugaritic_only: bool = False) -> list[str]:
    """The rows of a tablet file, each at the line of its analysis in the JSON; other lines are blank.

    With ``ugaritic_only`` the line of a word in another language is blank too.
    A file that is not JSON is taken to hold rows already (the parser's working tables).
    """
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix != ".json":
        return text.splitlines()
    document = json.loads(text)
    printed = text.split("\n")[:-1]
    output = [""] * len(printed)
    output[0] = ANNOTATION_HEADER if "annotations" in document else TABLE_HEADER
    positions = (number for number, line in enumerate(printed) if _ANALYSIS_LINE_RE.match(line))
    reference = None
    for row, checked in _document_rows(document):
        if row.startswith("# "):
            if row != reference:
                reference = pending = row
            continue
        position = next(positions)
        if pending:
            output[position - 1], pending = pending, None
        if checked or not ugaritic_only:
            output[position] = row
    return output


def labelled_rows(path: Path) -> Iterator[tuple[int, dict[str, str]]]:
    """The line number and the named fields of each alternative."""
    lines = table_lines(path)
    names = lines[0].split("\t")
    for number, raw in enumerate(lines, 1):
        fields = raw.split("\t")
        if fields[0].isdigit():
            yield number, dict(zip(names, fields))


def tablet_name(value: str) -> str:
    """``KTU 1.5`` from that name or the name of its table or source file."""
    return value.strip().removesuffix(".json").removesuffix(".tsv")


def tablet_files(values: Iterable[str | Path]) -> list[Path]:
    """The tablet files named by files and directories."""
    paths: set[Path] = set()
    for value in values:
        path = Path(value)
        if path.is_dir():
            paths.update(path.rglob("*.json"))
        elif path.is_file():
            paths.add(path)
        else:
            raise FileNotFoundError(value)
    return sorted(paths)
