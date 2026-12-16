"""Each analysis has a list of comments, and each comment has one author."""

import json
from pathlib import Path
import subprocess
import sys

import pytest

from agent.annotations.comments import PARSER, comment_form, make_comments
from agent.annotations.editing import edit_range, edit_word, editor_fields
from agent.annotations.legacy import import_tablet
from agent.annotations.source import TabletSource
from agent.annotations.upgrade import upgrade_document
from agent.annotations.validation import format_document, validate_document
from test_annotations import RAW, READINGS, TABLET, row

ROOT = Path(__file__).resolve().parents[1]
SOURCE = TabletSource(TABLET, "0.4.0", RAW, READINGS)
WHEN = "2026-12-11T10:00:00+00:00"
ALEX = {"reviewer": "Alex", "updated": WHEN}
FORM = {"analysis": "b/", "dulat": "?", "glos": "", "pos": "n. m. sg.", "gloss": "b", "parallels": "", "links": {}}


def text(value):
    return [{"kind": "text", "text": value}]


def stored(comments):
    document, issues = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "b/"), SOURCE)
    assert not issues
    document["annotations"][0]["alternatives"][0]["comments"] = comments
    assert validate_document(document, SOURCE) == []
    return document["annotations"][0]


def edit(original, comments, **options):
    alternative = original["alternatives"][0]
    form = {**editor_fields(alternative), "comments": comments}
    return edit_word(SOURCE, 12, original, [form], [alternative["id"]], ALEX, **options)["alternatives"][0]["comments"]


TANIA = {"author": "Tania", "created": "2026-12-01T08:00:00+00:00", "content": text("Unclear.")}


def test_a_new_comment_is_added_under_the_reviewers_name():
    original = stored([TANIA])
    kept, = editor_fields(original["alternatives"][0])["comments"]
    assert kept == {"author": "Tania", "created": TANIA["created"], "text": "Unclear."}
    assert edit(original, [kept, {"new": True, "text": " Agreed, see [Tropper](cuc-source:tropper?page=3). "}]) == [
        TANIA,
        {"author": "Alex", "created": WHEN, "content": [
            {"kind": "text", "text": "Agreed, see "},
            {"kind": "citation", "text": "Tropper", "source": "tropper", "locator": {"page": "3"}},
            {"kind": "text", "text": "."}]},
    ]


def test_comments_can_be_removed_and_an_empty_new_one_is_not_stored():
    original = stored([TANIA, {"content": text("Old note.")}])
    _, old = editor_fields(original["alternatives"][0])["comments"]
    assert edit(original, [old, {"new": True, "text": "  "}]) == [{"content": text("Old note.")}]
    assert edit(original, []) == []


@pytest.mark.parametrize("written", [
    "Unclear.", "Unclear. Possibly a divine name.", "LUPT lemma", "No Ugaritic analysis (Hurrian)."])
def test_a_new_comment_keeps_its_text_and_author_whatever_it_says(written):
    original = stored([TANIA])
    offered = make_comments("LUPT lemma", PARSER)
    assert edit(original, [{"new": True, "text": written}], offered_comments=offered) == [
        {"author": "Alex", "created": WHEN, "content": text(written)}]


def test_a_parser_comment_taken_over_keeps_the_parser_as_its_author():
    offered = make_comments("LUPT lemma", PARSER)
    form = {**FORM, "comments": [*map(comment_form, offered), {"new": True, "text": "; my remark"}]}
    word = edit_word(SOURCE, 12, None, [form], [None], ALEX, offered_comments=offered)
    assert word["alternatives"][0]["comments"] == [
        {"author": PARSER, "content": text("LUPT lemma")},
        {"author": "Alex", "created": WHEN, "content": text("; my remark")}]


def test_an_unknown_stored_comment_is_refused():
    original = stored([TANIA])
    with pytest.raises(ValueError, match="changed or removed meanwhile: “Quite clear.”"):
        edit(original, [{"author": "Tania", "created": TANIA["created"], "text": "Quite clear."}])


def test_a_kept_comment_may_come_back_with_its_citation_written_differently():
    citation = {"kind": "citation", "text": "p. 3", "source": "tropper", "locator": {"book": "tropper", "page": "3"}}
    comment = {"content": [citation]}
    assert edit(stored([comment]), [{"text": "[p. 3](cuc-source:tropper?page=3&book=tropper)"}]) == [comment]


def test_a_copied_analysis_keeps_the_authors_of_its_comments():
    original = stored([TANIA])
    form = editor_fields(original["alternatives"][0])
    copy = {**form, "gloss": "other"}
    edited = edit_word(SOURCE, 12, original, [form, copy], [original["alternatives"][0]["id"], None], ALEX)
    assert [item["comments"] for item in edited["alternatives"]] == [[TANIA], [TANIA]]


def test_an_internal_comment_is_marked_and_the_older_mark_in_the_text_still_works():
    original = stored([])
    assert edit(original, [{"new": True, "text": "Check the photo.", "internal": True},
                           {"new": True, "text": "Public. ##Ask Tania."}]) == [
        {"author": "Alex", "created": WHEN, "internal": True, "content": text("Check the photo.")},
        {"author": "Alex", "created": WHEN, "content": text("Public.")},
        {"author": "Alex", "created": WHEN, "internal": True, "content": text("Ask Tania.")}]


def test_a_range_credits_comments_like_a_word():
    word = SOURCE.words[12]
    target = SOURCE.target(SOURCE.words[11].point(0), word.point(len(word.text)))
    record = {"id": "11111111-1111-4111-8111-111111111111", "tf_version": "0.4.0",
              "start": {"token": "11", "offset": 0}, "end": {"token": "12", "offset": len(word.text)},
              "reference": word.line, "text": target["exact"], "reviewer": "Alex", "updated": WHEN,
              "analyses": [{**FORM, "comments": [{"new": True, "text": "One word."}]}], "alternative_ids": [None]}
    saved = edit_range(SOURCE, record, None)
    assert saved["alternatives"][0]["comments"] == [{"author": "Alex", "created": WHEN, "content": text("One word.")}]
    identifier = saved["alternatives"][0]["id"]
    kept = editor_fields(saved["alternatives"][0])["comments"]
    again = edit_range(SOURCE, {**record, "reviewer": "Tania", "alternative_ids": [identifier],
                                "analyses": [{**FORM, "comments": kept}]}, saved)
    assert again["alternatives"] == saved["alternatives"]


def version_1(comment, **extra):
    document, _ = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "b/"), SOURCE)
    alternative = document["annotations"][0]["alternatives"][0]
    del alternative["comments"], alternative["lexemes"]
    alternative.update(comment=comment, dulat={"label": "b"}, glos={"label": ""}, **extra)
    return {**document, "schemaVersion": 1}


def upgraded(comment, **extra):
    document = upgrade_document(version_1(comment, **extra))
    assert validate_document(document, SOURCE) == []
    return document["annotations"][0]["alternatives"][0]["comments"]


def test_version_1_comments_are_split_by_author():
    citation = {"kind": "citation", "text": "Tropper", "source": "tropper", "locator": {"page": "3"}}
    assert upgraded(
        [*text("LUPT lemma"), {"kind": "text", "text": " See ", "reviewer": "Alex"}, {**citation, "reviewer": "Alex"},
         {"kind": "text", "text": " ", "reviewer": "Tania"}],
        reviewNotes=[text("First."), [{"kind": "text", "text": "Second.", "reviewer": "Alex"}]],
    ) == [
        {"content": text("LUPT lemma")},
        {"author": "Alex", "content": [{"kind": "text", "text": "See "}, citation]},
        {"internal": True, "content": text("First.")},
        {"author": "Alex", "internal": True, "content": text("Second.")},
    ]
    assert upgraded([]) == []


def test_the_upgrade_removes_the_language_sentence_of_the_parser_once():
    """The parser of TF 0.4.0 first wrote the language into the comment. It has its own field."""
    sentence = "No Ugaritic analysis (language unassigned)."
    assert upgraded(text(sentence)) == []
    assert upgraded(text(sentence + " Maybe a name.")) == [{"content": text(sentence + " Maybe a name.")}]
    signed = [{"kind": "text", "text": sentence, "reviewer": "Tania"}]
    assert upgraded(signed) == [{"author": "Tania", "content": text(sentence)}]


def test_a_current_document_is_not_changed_by_the_upgrade():
    document = upgrade_document(version_1(text("No Ugaritic analysis (see TO).")))
    document["annotations"][0]["alternatives"][0]["comments"].append({"content": text("No Ugaritic analysis (Hurrian).")})
    before = format_document(document)
    assert format_document(upgrade_document(document)) == before


@pytest.mark.parametrize("annotations", [None, [3], [{"alternatives": [{"comment": ["text"]}]}]])
def test_a_broken_old_file_is_reported(annotations):
    with pytest.raises(ValueError, match="schema version 1"):
        upgrade_document({"schemaVersion": 1, "annotations": annotations})
    assert upgrade_document([]) == []


def test_the_upgrade_command_rewrites_old_files_only(tmp_path):
    old, current = tmp_path / "KTU 1.1.json", tmp_path / "KTU 1.2.json"
    old.write_text(format_document(version_1(text("Old."))), encoding="utf-8")
    current.write_text("{}", encoding="utf-8")

    def run(command, *paths):
        return subprocess.run([sys.executable, "-m", "agent.annotations", command, *map(str, paths)],
                              cwd=ROOT, check=False, capture_output=True, text=True)
    refused = run("lint", old)
    assert refused.returncode == 1 and "agent.annotations upgrade" in refused.stdout
    assert run("upgrade", old).returncode == 0
    document = json.loads(old.read_text(encoding="utf-8"))
    assert document["schemaVersion"] == 3
    assert run("lint", old).returncode == 0
    assert run("upgrade", current).returncode == 2
    assert current.read_text(encoding="utf-8") == "{}"


def test_several_parallels_stay_separate_items_after_an_edit():
    from agent.annotations.legacy import analysis
    fields = {key: "" for key in ("analysis", "dulat", "pos", "gloss", "comment", "glos", "parallels")}
    stored = {"analysis": "b", "lexemes": [{"id": "ULR-01018"}], "pos": "prep.", "gloss": "in",
              "comments": [], "parallels": ["KTU 1.3 II 5", "KTU 1.4 I 2"]}
    shown = editor_fields(stored)
    record = analysis({**fields, "analysis": "b", "dulat": "b", "pos": "prep.", "gloss": "in",
                       "parallels": shown["parallels"]}, {}, comments=[])
    assert record["parallels"] == ["KTU 1.3 II 5", "KTU 1.4 I 2"]
