"""Automatic tables and annotation files are JSON; the tools read them as rows."""

import json
from pathlib import Path

import pytest

from annotations.lexemes import Lexicon
from tablet_json import _document_rows, build_table, format_table, labelled_rows, table_lines, tablet_files, write_table

ROWS = [
    "id\tsurface form\tmorphological parsing\tDULAT\tPOS\tgloss\tcomments",
    "# KTU 1.53 1\t\t\t\t\t\t",
    "10\tbn\tbn(I)/\tbn (I)\tn. m. sg.\tson\t",
    "10\tbn\t!!bn[\t/b-n-y/\tvb G\tto build\tA \"quoted\" note.",
    "11\tild\t?\t?\t?\t?\tDULAT: NOT FOUND",
    "# KTU 1.53 2\t\t\t\t\t\t",
    "12\t16\t16\t\tnumeric\t\t",
]
LANGUAGES = {"11": "hurrian", "12": "unassigned"}


def test_a_table_records_language_and_writing_system_for_each_word():
    table = build_table(ROWS, "KTU 1.53", "0.4.0", LANGUAGES)
    assert {key: table[key] for key in ("schemaVersion", "tablet", "tfVersion")} == {
        "schemaVersion": 1, "tablet": "KTU 1.53", "tfVersion": "0.4.0"}
    first, second = table["lines"]
    assert (first["line"], second["line"]) == ("KTU 1.53 1", "KTU 1.53 2")
    assert first["words"][0] == {
        "tokenId": 10, "surface": "bn", "language": "ugaritic", "writingSystem": "alphabetic",
        "alternatives": [
            {"analysis": "bn(I)/", "dulat": "bn (I)", "pos": "n. m. sg.", "gloss": "son", "comment": ""},
            {"analysis": "!!bn[", "dulat": "/b-n-y/", "pos": "vb G", "gloss": "to build",
             "comment": "A \"quoted\" note."},
        ]}
    assert [word["language"] for line in table["lines"] for word in line["words"]] == [
        "ugaritic", "hurrian", "unassigned"]


def test_the_parser_names_lexemes_of_the_corpus_lexicon():
    lexicon = Lexicon([{"id": "ULR-1", "lemma": "bn", "homonym": "I", "pos": "noun",
                        "senses": [{"id": "ULR-1-1", "gloss": {"en": "son"}}],
                        "sources": [{"source": "dulat", "key": "1", "label": "bn (I)"}]}])
    rows = [*ROWS, "13\tx\t?\t?\t?\t?\t"]
    table = build_table(rows, "KTU 1.53", "0.4.0", LANGUAGES, lexicon)
    found = {word["tokenId"]: [item.get("lexemes") for item in word["alternatives"]]
             for line in table["lines"] for word in line["words"]}
    # The parser does not look up words of other languages, and it cannot say that nobody knows a word.
    assert found == {10: [[{"id": "ULR-1"}], [{"unresolved": "not-found"}]], 11: [None], 12: [None],
                     13: [[{"unresolved": "not-found"}]]}


def test_a_tf_version_without_word_languages_records_none():
    table = build_table(ROWS, "KTU 1.53", "0.2.8", None)
    assert all("language" not in word for line in table["lines"] for word in line["words"])


def test_the_file_keeps_one_analysis_per_line_and_reads_back_unchanged(tmp_path):
    path = tmp_path / "0.4.0" / "KTU 1.53.json"
    write_table(path, build_table(ROWS, "KTU 1.53", "0.4.0", LANGUAGES))
    text = path.read_text(encoding="utf-8")
    assert format_table(json.loads(text)) == text
    lines = table_lines(path)
    assert [line for line in lines if line] == [row.rstrip("\t") if row.startswith("#") else row for row in ROWS]
    # The linter's line numbers are the line numbers of the JSON file.
    printed = text.splitlines()
    assert len(printed) == len(lines)
    for row, line in zip(lines, printed):
        if row.startswith("10\t"):
            assert json.dumps(row.split("\t")[2], ensure_ascii=False) in line


def test_an_interrupted_write_leaves_the_previous_table(tmp_path, monkeypatch):
    path = tmp_path / "KTU 1.53.json"
    table = build_table(ROWS, "KTU 1.53", "0.4.0", LANGUAGES)
    write_table(path, table)
    before = path.read_bytes()

    def full_disk(self, text, **options):
        with self.open("w", encoding="utf-8") as stream:
            stream.write(text[:20])
        raise OSError("No space left on device")
    monkeypatch.setattr(Path, "write_text", full_disk)
    with pytest.raises(OSError):
        write_table(path, {**table, "lines": []})
    assert path.read_bytes() == before
    assert [item.name for item in tmp_path.iterdir()] == [path.name]


def test_a_word_split_by_another_word_is_refused():
    with pytest.raises(ValueError, match="10"):
        build_table([*ROWS, ROWS[2]], "KTU 1.53", "0.4.0", LANGUAGES)


def annotation(analyses, words, language="ugaritic", **extra):
    return {"id": "a", "role": "primary",
            "target": {"start": {"line": "KTU 1.1 II:1", "occurrence": 1, "offset": 0}},
            "words": [{"tokenId": token, "surface": surface, "signSpan": span} for token, surface, span in words],
            "alternatives": [{"id": "x", "language": language, "writingSystem": "alphabetic", "analysis": value, "dulat": {"label": "bn (I)"}, "pos": "n.", "gloss": "son",
                              "comments": [{"content": [{"kind": "text", "text": "One\nnote."}]}], "glos": {"label": ""},
                              "parallels": []} for value in analyses], **extra}


def test_annotations_read_as_rows_with_the_sign_span(tmp_path):
    path = tmp_path / "annotations" / "KTU 1.1.json"
    path.parent.mkdir()
    document = {"schemaVersion": 2, "tablet": "KTU 1.1", "corpus": {"tfVersion": "0.4.0"}, "annotations": [
        annotation(["bn(I)/", "bn(II)/"], [(10, "bn", "[b]n")]),
        annotation(["ybl[m"], [(11, "y", "y "), (12, "blm", "blm")]),
    ]}
    path.write_text(json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    rows = list(labelled_rows(path))
    assert [(row["id"], row["surface form"], row["sign span"], row["morphological parsing"], row["comments"])
            for _, row in rows] == [
        ("10", "bn", "[b]n", "bn(I)/", "One note."),
        ("10", "bn", "[b]n", "bn(II)/", "One note."),
        ("11", "yblm", "y blm", "ybl[m", "One note."),
    ]
    printed = path.read_text(encoding="utf-8").splitlines()
    assert all(row["morphological parsing"] in printed[number - 1] for number, row in rows)


def test_the_linter_gets_no_row_for_a_word_of_another_language(tmp_path):
    table = tmp_path / "0.4.0" / "KTU 1.53.json"
    write_table(table, build_table(ROWS, "KTU 1.53", "0.4.0", LANGUAGES))
    everything, checked = table_lines(table), table_lines(table, ugaritic_only=True)
    # The Hurrian word has no row. Figures have their own fixed row in any language.
    assert [(old, new) for old, new in zip(everything, checked) if old != new] == [(ROWS[4], "")]

    annotations = tmp_path / "KTU 1.1.json"
    other = annotation(["b/"], [(11, "b", "b")], language="hurrian")
    numeral = annotation(["16"], [(12, "16", "16")], language="non-linguistic")
    mixed = annotation(["bn(III)/", "bn(IV)/"], [(13, "bn", "bn")])
    mixed["alternatives"][1]["language"] = "hurrian"
    document = {"annotations": [annotation(["bn(I)/"], [(10, "bn", "bn")]), other, numeral,
                                # An extra annotation on the Hurrian word is judged by its own language.
                                annotation(["bn(II)/"], [(11, "bn", "bn")], role="secondary"),
                                # Each analysis of a word is judged by the language it reads the word in.
                                mixed]}
    annotations.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    everything, checked = table_lines(annotations), table_lines(annotations, ugaritic_only=True)
    assert len(everything) == len(checked)
    assert [line.split("\t")[3] for line in checked if line[:1].isdigit()] == ["bn(I)/", "16", "bn(II)/", "bn(III)/"]


def test_tablet_files_takes_files_and_directories(tmp_path):
    for name in ("KTU 1.1.json", "KTU 1.2.json", "notes.txt"):
        (tmp_path / name).write_text("{}", encoding="utf-8")
    assert [path.name for path in tablet_files([tmp_path])] == ["KTU 1.1.json", "KTU 1.2.json"]
    assert tablet_files([tmp_path / "KTU 1.2.json"]) == [tmp_path / "KTU 1.2.json"]
    with pytest.raises(FileNotFoundError):
        tablet_files([Path(tmp_path / "missing")])


def test_a_table_leaves_a_field_empty_where_the_parser_knows_nothing():
    rows = [*ROWS, "13\tx\t?\t?\t?\t?\t", "14\ty\t?\t?\tn. m.\t?\t"]
    table = build_table(rows, "KTU 1.53", "0.4.0", LANGUAGES, Lexicon([]))
    words = {word["tokenId"]: word["alternatives"] for line in table["lines"] for word in line["words"]}
    assert words[11] == [{"analysis": "", "dulat": "", "pos": "", "gloss": "", "comment": "DULAT: NOT FOUND"}]
    assert words[13] == [{"analysis": "", "dulat": "", "pos": "", "gloss": "", "comment": "",
                          "lexemes": [{"unresolved": "not-found"}]}]
    # A part of speech that a step recognised is kept.
    assert words[14][0]["pos"] == "n. m."
    # The steps and the linter read the rows they always did.
    assert [line for line in (row for row, _ in _document_rows(table)) if line.startswith(("11\t", "13\t", "14\t"))] == [
        ROWS[4], rows[-2], rows[-1]]
