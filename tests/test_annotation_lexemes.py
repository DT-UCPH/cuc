"""An analysis names lexemes of the corpus lexicon, and DULAT labels are derived from them."""

import json

import pytest

from agent.annotations import lexemes as module
from agent.annotations.__main__ import main
from agent.annotations.editing import edit_place, editor_fields
from agent.annotations.legacy import import_tablet
from agent.annotations.lexeme_report import lexeme_report
from agent.annotations.lexemes import Lexicon, categories, phrases
from agent.annotations.linguistics import annotation_fields, lint_morphology
from agent.annotations.source import TabletSource
from agent.annotations.upgrade import upgrade_document
from agent.annotations.validation import format_document, outdated_lexemes, validate_document
from test_annotations import RAW, READINGS, TABLET, row

SOURCE = TabletSource(TABLET, "0.4.0", RAW, READINGS)
ALEX = {"reviewer": "Alex", "updated": "2026-12-16T10:00:00+00:00"}


def lexeme(number, lemma, pos, *glosses, homonym=None, label=None, key=None, glos=None, **sense):
    identifier = f"ULR-{number}"
    sources = [{"source": "dulat", "key": key or number, "label": label}] if label else []
    if glos:
        sources.append({"source": "glos", "key": glos})
    return {
        "id": identifier, "lemma": lemma, "pos": pos, **({"homonym": homonym} if homonym else {}), "sources": sources,
        "senses": [{"id": f"{identifier}-{index}", "gloss": {"en": gloss}, **sense}
                   for index, gloss in enumerate(glosses, 1)],
    }


LEXICON = Lexicon([
    lexeme("1", "bʕl", "noun", "lord, owner", homonym="II", label="bʕl (II)", glos="1:|b-ʕ-l| (2)#3"),
    lexeme("2", "bʕl", "proper_name", "Baal", label="bʕl (II)", key="1"),
    lexeme("3", "w", "functor", "and", label="w"),
    lexeme("4", "l", "functor", "not", homonym="II", label="l (II)"),
    lexeme("5", "yd", "noun", "hand", "portion, share", label="yd (I)"),
    lexeme("6", "ssw", "noun", "horse"),
    lexeme("7", "ṯn", "adjective", "second", label="ṯn (II)"),
    lexeme("8", "ṯn", "noun", "garment", label="ṯn (II)"),
    {"id": "ULR-9", "mergedInto": "ULR-5"},
    # The lexicon has words of unknown meaning without a category.
    {"id": "ULR-11", "lemma": "mly", "homonym": "I", "sources": [{"source": "dulat", "key": "11", "label": "mly (I)"}],
     "senses": [{"id": "ULR-11-1"}]},
    {"id": "ULR-10", "lemma": "/q-l/", "pos": "verb", "sources": [{"source": "dulat", "key": "10", "label": "/q-l/"}],
     "senses": [{"id": "ULR-10-1", "stem": "G", "gloss": {"en": "to fall"}},
                {"id": "ULR-10-2", "stem": "Š", "gloss": {"en": "to make fall, throw down"}},
                {"id": "ULR-10-3", "stem": "Š", "retired": True, "gloss": {"en": "to throw down"}}]},
])


@pytest.fixture(autouse=True)
def small_lexicon(monkeypatch):
    monkeypatch.setattr(module, "lexicon_at", lambda directory: LEXICON)


@pytest.mark.parametrize("label, pos, gloss, expected", [
    ("w", "conj.", "and", [{"id": "ULR-3"}]),
    ("bʕl (II)", "DN m. sg. abs. nom.", "Baʿlu", [{"id": "ULR-2"}]),
    ("bʕl (II)", "n. m. sg. cstr. nom.", "master", [{"id": "ULR-1"}]),
    ("ṯn (II)", "num. m. sg. abs. acc.", "two", [{"id": "ULR-7"}]),
    # A preposition is neither of the two, and the gloss decides.
    ("ṯn (II)", "prep.", "second", [{"id": "ULR-7"}]),
    ("ṯn (II)", "prep.", "two", [{"unresolved": "ambiguous", "references": {"dulat": {"label": "ṯn (II)"}}}]),
    ("w | l (II)", "conj. | neg. functor", "and | not", [{"id": "ULR-3"}, {"id": "ULR-4"}]),
    ("w | bʕl (II)", "conj. | DN m. sg.", "and; Baal", [{"id": "ULR-3"}, {"id": "ULR-2"}]),
    ("yd (I)", "n. f. sg.", "1) the hand", [{"id": "ULR-5", "sense": "ULR-5-1"}]),
    ("yd (I)", "n. f. sg.", "arm", [{"id": "ULR-5"}]),
    ("/q-l/", "vb Š prefc.", "to throw down", [{"id": "ULR-10", "sense": "ULR-10-2"}]),
    ("/q-l/", "vb G prefc.", "to throw down", [{"id": "ULR-10"}]),
    # The lexicon has the word, but DULAT does not: the label a reviewer wrote is kept.
    ("ssw", "n. m. pl.", "horse", [{"id": "ULR-6", "references": {"dulat": {"label": "ssw"}}}]),
    ("ssw", "vb G", "to run", [{"unresolved": "not-found", "references": {"dulat": {"label": "ssw"}}}]),
    ("/m-w-t/", "vb G", "to die", [{"unresolved": "not-found", "references": {"dulat": {"label": "/m-w-t/"}}}]),
    ("mly (I)", "n. m.", "unidentified", [{"id": "ULR-11"}]),
    ("?", "?", "?", [{"unresolved": "unidentified"}]),
    ("", "prep.", "in", []),
])
def test_a_dulat_label_leads_to_lexemes_and_back(label, pos, gloss, expected):
    items = LEXICON.resolve(label, pos, gloss)
    assert items == expected
    assert LEXICON.column(items, "dulat") == label


def test_a_chosen_entry_leads_to_its_lexeme_and_is_kept_if_the_lexicon_does_not_have_it():
    chosen = {"dulat": {"key": "5", "label": "yd (I)", "locator": "p. 1"}}
    assert LEXICON.resolve("yd (I)", references=chosen) == [{"id": "ULR-5"}]
    # A number of another edition is not followed to another word.
    other = {"dulat": {"key": "5", "label": "w", "locator": "p. 1"}}
    assert LEXICON.resolve("w", references=other) == [{"id": "ULR-3", "references": other}]
    glos = {"glos": {"key": "1:|b-ʕ-l| (2)#3", "label": "|b-ʕ-l| (2) → bʕl", "locator": "vol. 1"}}
    item, = LEXICON.resolve("", references=glos)
    assert item == {"id": "ULR-1", "references": glos}
    assert LEXICON.column([item], "dulat") == "bʕl (II)"


def test_the_glos_column_comes_from_the_lexicon():
    assert LEXICON.column([{"id": "ULR-1"}], "glos") == "|b-ʕ-l| (2)"
    assert LEXICON.column([{"id": "ULR-3"}], "glos") == ""


def test_parts_of_speech_and_glosses_are_read_as_the_tables_write_them():
    assert categories("DN/element of DN m. sg.") == categories("TN/DN sg.") == {"proper_name"}
    assert categories("vb G act. ptcpl. m. sg. n.") == {"verb"}
    assert categories("pers. pn.") == {"pronoun"}
    assert categories("postpositional functor") == {"functor"}
    assert categories("?") == set()
    assert phrases("1) to fall (down); to go down") == {"fall", "go down"}
    assert phrases("?") == set()


def analysed(label, pos, gloss):
    document, issues = import_tablet(
        f"# KTU 1.1 II:14\n12\tb\tb\tb/\t{label}\t{pos}\t{gloss}\t", SOURCE)
    assert issues == validate_document(document, SOURCE) == []
    return document


def edited(item, **changes):
    alternative = item["alternatives"][0]
    form = {**editor_fields(alternative), **changes}
    if "lexemes" not in changes:
        # An editor of an earlier version names dictionary labels and no lexemes.
        del form["lexemes"]
    return edit_place(SOURCE, [12], [item], [form], [alternative["id"]], ALEX)[0]["alternatives"][0]


def test_an_edit_keeps_the_lexemes_until_it_contradicts_them():
    item = analysed("yd (I)", "n. f. sg.", "hand")["annotations"][0]
    # Somebody has chosen another sense than the gloss suggests.
    item["alternatives"][0]["lexemes"] = chosen = [{"id": "ULR-5", "sense": "ULR-5-2"}]
    assert editor_fields(item["alternatives"][0])["dulat"] == "yd (I)"
    assert edited(item, analysis="yd/")["lexemes"] == chosen
    # Reviewer sends the DULAT entry that it found for the label with every save.
    found = {"dulat": {"key": "5", "label": "yd (I)", "locator": "p. 1"}}
    assert edited(item, analysis="yd/", links=found)["lexemes"] == chosen
    other = {"dulat": {"key": "77", "label": "yd (I)", "locator": "p. 9"}}
    assert edited(item, links=other)["lexemes"] == [{"id": "ULR-5", "sense": "ULR-5-1", "references": other}]
    assert edited(item, dulat="w")["lexemes"] == [{"id": "ULR-3"}]
    assert "lexemes" not in edited(item, dulat="")
    assert edited(item, dulat="?")["lexemes"] == [{"unresolved": "unidentified"}]

    god = analysed("bʕl (II)", "DN m. sg.", "Baal")["annotations"][0]
    assert edited(god, pos="n. m. sg.", gloss="lord")["lexemes"] == [{"id": "ULR-1"}]
    assert edited(god, pos="?", gloss="?")["lexemes"] == [{"id": "ULR-2"}]


def test_the_linter_still_reads_the_dulat_label():
    item = analysed("w | l (II)", "conj. | neg. functor", "and | not")["annotations"][0]
    assert annotation_fields(item, item["alternatives"][0])[3] == "w | l (II)"


def version_2(**fields):
    document = analysed("w", "conj.", "and")
    alternative = document["annotations"][0]["alternatives"][0]
    del alternative["lexemes"]
    alternative.update({"dulat": {"label": ""}, "glos": {"label": ""}, **fields})
    return {**document, "schemaVersion": 2}


RICHTER = {"key": "84a-374", "label": "eman=am-", "locator": "p. 84"}


@pytest.mark.parametrize("fields, expected", [
    ({"dulat": {"label": "w"}}, [{"id": "ULR-3"}]),
    ({"dulat": {"label": "?"}}, [{"unresolved": "unidentified"}]),
    ({"dulat": {"label": "?"}, "richter": RICHTER},
     [{"unresolved": "unidentified", "references": {"richter": RICHTER}}]),
    ({"richter": RICHTER}, [{"unresolved": "not-found", "references": {"richter": RICHTER}}]),
    ({"dulat": {"label": "w"}, "glos": {"label": "|w|"}}, [{"id": "ULR-3", "references": {"glos": {"label": "|w|"}}}]),
    ({}, None),
])
def test_version_2_names_of_dictionary_entries_become_lexemes(fields, expected):
    document = upgrade_document(version_2(**fields))
    assert validate_document(document, SOURCE) == []
    alternative = document["annotations"][0]["alternatives"][0]
    assert alternative.get("lexemes") == expected
    assert not {"dulat", "glos", "richter"} & alternative.keys()
    shown = editor_fields(alternative)
    assert (shown["dulat"], shown["glos"]) == tuple(
        fields.get(key, {"label": ""})["label"].strip("?") for key in ("dulat", "glos"))
    assert format_document(upgrade_document(document)) == format_document(document)


def test_the_upgrade_renews_links_to_merged_lexemes_and_labels_the_lexicon_has_since():
    document = analysed("yd (I)", "n. f. sg.", "hand")
    alternative = document["annotations"][0]["alternatives"][0]
    alternative["lexemes"] = [{"id": "ULR-9", "sense": "ULR-9-1"}, {
        "unresolved": "not-found", "references": {"dulat": {"label": "w"}}}]
    assert validate_document(document, SOURCE) == []
    warning, = outdated_lexemes(document)
    assert warning["severity"] == "warning" and "merged into ULR-5" in warning["message"]
    renewed = upgrade_document(document)
    assert renewed["annotations"][0]["alternatives"][0]["lexemes"] == [{"id": "ULR-5"}, {"id": "ULR-3"}]
    assert outdated_lexemes(renewed) == []


def test_an_analysis_without_a_label_stays_valid_when_it_is_looked_up_again():
    """An empty list of references is refused by the schema, and the tablet could not be opened."""
    assert LEXICON.refreshed([{"unresolved": "not-found"}], "vb G impv. m. sg.", "to scatter") == [{"unresolved": "not-found"}]


@pytest.mark.parametrize("item, message", [
    ({"id": "ULR-404"}, "The lexicon has no lexeme ULR-404"),
    ({"id": "ULR-3", "sense": "ULR-5-1"}, "Lexeme ULR-3 has no sense ULR-5-1"),
    ({"id": "ULR-3", "unresolved": "not-found"}, "is not valid"),
    ({"unresolved": "?"}, "is not valid"),
])
def test_a_link_to_nothing_is_refused(item, message):
    document = analysed("w", "conj.", "and")
    document["annotations"][0]["alternatives"][0]["lexemes"] = [item]
    assert message in validate_document(document, SOURCE)[0]["message"]


def test_a_retired_sense_is_a_warning():
    document = analysed("/q-l/", "vb Š", "to throw down")
    document["annotations"][0]["alternatives"][0]["lexemes"] = [{"id": "ULR-10", "sense": "ULR-10-3"}]
    assert validate_document(document, SOURCE) == []
    assert "ULR-10-3 is no longer used" in outdated_lexemes(document)[0]["message"]


def test_the_report_lists_what_a_person_has_to_decide(tmp_path, capsys):
    documents = [analysed(*fields) for fields in (
        ("ṯn (II)", "prep.", "two"), ("/m-w-t/", "vb G", "to die"), ("yd (I)", "prep.", "by"), ("?", "?", "?"), ("mly (I)", "n. m.", "?"))]
    report = lexeme_report(documents, LEXICON)
    assert "- `ṯn (II)`, prep., “two” (ambiguous): KTU 1.1 II:14\n  - ULR-7 ṯn, adjective: second\n" in report
    assert "- `/m-w-t/`, vb G, “to die” (not-found): KTU 1.1 II:14\n" in report
    assert "- prep., “by” → ULR-5 yd, noun: hand; portion, share: KTU 1.1 II:14\n" in report
    assert "→ ULR-11 mly (I), no category: : KTU 1.1 II:14\n" in report
    assert "| unidentified | 1 |" in report and "| several senses, none chosen | 1 |" in report

    path = tmp_path / "KTU 1.1.json"
    path.write_text(format_document(documents[0]), encoding="utf-8")
    import sys
    argv, sys.argv = sys.argv, ["annotations", "lexemes", str(path)]
    try:
        assert main() == 0
    finally:
        sys.argv = argv
    assert capsys.readouterr().out == lexeme_report(documents[:1], LEXICON)


def test_a_missing_lexicon_is_named(tmp_path):
    with pytest.raises(ValueError, match="no CUC lexicon"):
        Lexicon.load(tmp_path)
    (tmp_path / "ULR-3.json").write_text(json.dumps(lexeme("3", "w", "functor", "and", label="w")), encoding="utf-8")
    assert Lexicon.load(tmp_path).resolve("w") == [{"id": "ULR-3"}]


def test_a_question_mark_becomes_an_empty_field_and_a_reason():
    document = analysed("?", "?", "?")
    alternative = document["annotations"][0]["alternatives"][0]
    assert (alternative["pos"], alternative["gloss"]) == ("", "")
    assert alternative["lexemes"] == [{"unresolved": "unidentified"}]
    assert editor_fields(alternative)["dulat"] == ""
    old = version_2(analysis="?", pos="?", gloss="? ", dulat={"label": "?"})
    row = upgrade_document(old)["annotations"][0]["alternatives"][0]
    assert (row["analysis"], row["pos"], row["gloss"], row["lexemes"]) == ("", "", "", [{"unresolved": "unidentified"}])
    # An open question inside a field is a remark, not a placeholder.
    assert upgrade_document(version_2(gloss="lord?"))["annotations"][0]["alternatives"][0]["gloss"] == "lord?"


@pytest.mark.parametrize("field", ["analysis", "pos", "gloss"])
def test_a_question_mark_is_not_a_value(field):
    document = analysed("w", "conj.", "and")
    document["annotations"][0]["alternatives"][0][field] = " ?"
    problem, = validate_document(document, SOURCE)
    assert problem["path"].endswith(field)


def empty_analysis(document):
    return [issue["severity"] for issue in lint_morphology(document) if "analysis is empty" in issue["message"]]


def test_an_empty_analysis_needs_a_reason():
    document = analysed("w", "conj.", "and")
    item = document["annotations"][0]
    row = item["alternatives"][0]
    row["analysis"] = ""
    assert empty_analysis(document) == ["error"]
    del row["lexemes"]
    assert empty_analysis(document) == ["error"]
    row["lexemes"] = [{"unresolved": "unidentified"}]
    assert empty_analysis(document) == []
    # The linter's rows still mark such a word.
    assert annotation_fields(item, row)[2:4] == ["?", "?"]
    del row["lexemes"]
    row["language"] = "hurrian"
    assert empty_analysis(document) == []


def test_an_editor_can_choose_the_lexeme_itself():
    item = analysed("bʕl (II)", "DN m. sg.", "Baal")["annotations"][0]
    assert editor_fields(item["alternatives"][0])["lexemes"] == [{"id": "ULR-2"}]
    assert edited(item, lexemes=[{"id": "ULR-5", "sense": "ULR-5-2"}])["lexemes"] == [{"id": "ULR-5", "sense": "ULR-5-2"}]
    assert edited(item, lexemes=[{"id": "ULR-3"}, {"id": "ULR-4"}])["lexemes"] == [{"id": "ULR-3"}, {"id": "ULR-4"}]
    assert edited(item, lexemes=[{"unresolved": "unidentified"}])["lexemes"] == [{"unresolved": "unidentified", "by": "Alex"}]
    assert "lexemes" not in edited(item, lexemes=[])
    # Another gloss does not move a chosen lexeme.
    assert edited(item, lexemes=[{"id": "ULR-2"}], pos="n. m.", gloss="lord")["lexemes"] == [{"id": "ULR-2"}]
    with pytest.raises(ValueError, match="lexemes"):
        edited(item, lexemes="ULR-2")


def test_the_hurrian_link_goes_with_a_chosen_lexeme():
    item = analysed("w", "conj.", "and")["annotations"][0]
    richter = {"richter": RICHTER}
    chosen = edited(item, lexemes=[{"id": "ULR-5"}], links=richter)
    assert chosen["lexemes"] == [{"id": "ULR-5", "references": richter}]
    item["alternatives"][0] = {**chosen, "id": item["alternatives"][0]["id"]}
    assert editor_fields(item["alternatives"][0])["links"] == richter
    assert edited(item, lexemes=[{"id": "ULR-5"}], links={})["lexemes"] == [{"id": "ULR-5"}]
    assert edited(item, lexemes=[], links=richter)["lexemes"] == [{"unresolved": "not-found", "references": richter}]


def test_the_report_counts_what_is_not_checked_on_each_tablet():
    document = analysed("", "", "")
    assert "| KTU 1.1 | 1 | 0 | 0 |" in lexeme_report([document], LEXICON)


def test_unkeyed_homonym_number_from_another_dictionary():
    particle = lexeme("1", "mʕ", "functor", "please!; indeed", label="mʕ (I)")
    adjective = lexeme("2", "mʕ", "adjective", "strong, great; strength, greatness", homonym="III")
    lexicon = Lexicon([particle, adjective])
    label = "mʕ (I)"
    args = label, "adj. m. sg. abs. nom.", "strong, great"
    result = lexicon.resolve(*args)
    assert result == [{"id": "ULR-2", "references": {"dulat": {"label": label}}}]
    assert lexicon.column(result, "dulat") == label
    assert lexicon.resolve(label, "adv.", "indeed") == [{"id": "ULR-1"}]
    assert lexicon.resolve(*args, references={"dulat": {"key": "1", "label": label}}) == [{"id": "ULR-1"}]
    assert lexicon.resolve(label, "adj.", "strong, unrelated") == [{"id": "ULR-1"}]
