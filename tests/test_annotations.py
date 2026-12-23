"""Regression coverage for legacy annotation import and the typed format."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from agent.annotations.comments import comment_parts, comment_text
from agent.annotations.editing import edit_range, edit_word, editor_fields, editor_range
from agent.annotations.legacy import import_tablet
from agent.annotations.linguistics import lint_morphology
from agent.annotations.review_preview import preview_tablet
from agent.annotations.source import TabletSource
from agent.annotations.upgrade import upgrade_document
from agent.annotations.validation import annotation_metadata, format_document, strict_json, validate_document

import pytest


TABLET = "KTU 1.1"
RAW = (
    "#---------------------------- KTU 1.1 II:14\n"
    "10\tin\tin\t[   ]in\n"
    "11\tbb\tbb\tbb\n"
    "12\tb\tb\tb\n"
    "#---------------------------- KTU 1.1 II:15\n"
    "13\tš\tš\t[š  ]   \n"
    "#---------------------------- KTU 1.1 II:15\n"
    "14\tm\tm\t<m>\n"
)
READINGS = {
    "10": [["[   ]i", False], ["n", True], [" {. }", False]],
    "11": [["bb", True], [". ", False]],
    "12": [["b", False]],
    "13": [["[", False], ["š/θ/ṯ", True], ["] ", False]],
    "14": [["<m>", False]],
}


def row(token, surface, signs, analysis, comment="", extra=()):
    return "\t".join((str(token), surface, signs, analysis, surface, "n. m. sg.", surface, comment, *extra))


def test_links_and_citations_become_typed_fields():
    source = TabletSource(TABLET, "0.3.0", RAW, READINGS)
    suffix = ' ## CUC-LINKS {"v":1,"refs":{"dulat":{"key":"12","label":"b","locator":"p. 12"}}}'
    comment = "See [Tropper p. 602](cuc-source:tropper?book=tropper&page=624) for {b}." + suffix
    legacy = "# KTU 1.1 II:14\n" + row(12, "b", "b  ", "b/", comment, ("b", "KTU 1.2 I:1"))
    document, issues = import_tablet(legacy, source)
    assert issues == validate_document(document, source) == []
    assert format_document(document) == format_document(import_tablet(legacy, source)[0])
    annotation = document["annotations"][0]
    alternative = annotation["alternatives"][0]
    assert alternative["comments"][0]["content"][1] == {
        "kind": "citation", "text": "Tropper p. 602", "source": "tropper",
        "locator": {"book": "tropper", "page": "624"},
    }
    assert alternative["lexemes"][0]["references"]["dulat"]["locator"] == "p. 12"
    assert alternative["parallels"] == ["KTU 1.2 I:1"]
    assert annotation["words"][0]["signSpan"] == "b  "
    assert "CUC-LINKS" not in format_document(document)


def test_public_citation_keeps_its_url_and_printed_citations_stay_plain():
    public = "https://eupt.uni-goettingen.de/api/eupt/html/KTU_1.14_philology.html#unit_1_14_I_1"
    text = f"[EUPT translation, KTU 1.14 I:1]({public}) and Tropper, p. 758. GlOS, |l| (2), vol. 2."
    parts = comment_parts(text)
    assert parts[0] == {
        "kind": "citation", "text": "EUPT translation, KTU 1.14 I:1",
        "source": "web", "locator": {"url": public},
    }
    assert parts[1]["kind"] == "text"
    assert comment_text(parts) == text


def test_joined_annotation_keeps_exact_range_and_multiple_source_lines():
    source = TabletSource(TABLET, "0.3.0", RAW, READINGS)
    range_data = {
        "id": "6b0859ec-77d8-40f6-81c4-e335cf875bb9",
        "tf_version": "0.3.0",
        "start": {"token": "10", "offset": 5}, "end": {"token": "11", "offset": 2},
        "reference": "KTU 1.1 II:14", "text": "in {. } bb",
        "analyses": [{
            "analysis": "inbb/", "dulat": "ỉnbb", "pos": "TN sg. abs.",
            "gloss": "Inbb", "comment": "", "glos": "", "parallels": "",
        }],
        "reviewer": "Tania", "updated": "2026-11-28T14:00:00Z", "replaces": ["10", "11"],
    }
    data = "\n".join((
        "# KTU 1.1 II:15",
        row(13, "š", "[š  ]   ", "šm/", "MERGE WITH THE NEX: ʿ and <m> are marked."),
        row(14, "m", "<m>", "šm/", "MERGE WITH THE PREVIOUS."),
        "# CUC-RANGE\t" + json.dumps(range_data),
    ))
    # The whole-word parse and glossary/gloss agree on both sides of the
    # legacy pair even though the two TF component surfaces differ.
    data = data.replace("\tš\tn. m. sg.\tš\t", "\tšm\tn. m. sg.\tname\t")
    data = data.replace("\tm\tn. m. sg.\tm\t", "\tšm\tn. m. sg.\tname\t")
    document, issues = import_tablet(data, source)
    assert issues == validate_document(document, source) == []
    joined, pair = document["annotations"]
    assert joined["target"]["exact"] == "in {. } bb"
    editor = editor_range(source, joined)
    assert editor["analysis_metadata"] == [{"language": "ugaritic", "writingSystem": "alphabetic"}]
    editor["analysis_metadata"] = [{"language": "hurrian"}]
    edited = edit_range(source, editor, joined)
    assert edited["target"] == joined["target"]
    assert [{**row, "language": "ugaritic"} for row in edited["alternatives"]] == joined["alternatives"]
    assert annotation_metadata(edited["alternatives"][0]) == {"language": "hurrian", "writingSystem": "alphabetic"}
    assert [word["tokenId"] for word in joined["words"]] == [10, 11]
    assert joined["alternatives"][0]["analysis"] == "inbb/"
    assert "\n" in pair["target"]["exact"]
    assert pair["target"]["exact"] == "[š/θ/ṯ] \n<m>"
    assert pair["target"]["start"]["occurrence"] == 1
    assert pair["target"]["end"]["occurrence"] == 2
    assert pair["role"] == "primary"
    assert len(pair["alternatives"]) == 1
    assert pair["alternatives"][0]["comments"] == [{"content": [{"kind": "text", "text": "ʿ and <m> are marked."}]}]

    changed_readings = {**READINGS, "11": [["bb", False], [". ", False]]}
    changed = TabletSource(TABLET, "0.3.0", RAW, changed_readings)
    assert changed.text == source.text
    assert validate_document(document, changed)[0]["message"] == "Annotation document and TF transcription snapshot differ"


def test_morphology_reports_at_the_typed_annotation_and_alternative():
    source = TabletSource(TABLET, "0.2.8", RAW)
    document, errors = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "d/"), source)
    assert errors == []
    annotation = document["annotations"][0]
    diagnostics = lint_morphology(document)
    assert any(
        issue["severity"] == "error" and issue["annotation"] == annotation["id"]
        and issue["alternative"] == annotation["alternatives"][0]["id"]
        for issue in diagnostics
    )


def test_blank_dulat_is_valid_but_morphology_is_still_checked():
    source = TabletSource(TABLET, "0.3.0", RAW)
    legacy = "# KTU 1.1 II:14\n12\tb\tb\tb/\t\tprep.\tin\t"
    document, errors = import_tablet(legacy, source)
    assert errors == validate_document(document, source) == []
    alternative = document["annotations"][0]["alternatives"][0]
    assert "lexemes" not in alternative
    assert not any(issue["severity"] == "error" for issue in lint_morphology(document))

    # Dictionary-dependent checks can be skipped while encoding and stem checks still run.
    alternative["analysis"] = "b["
    alternative["pos"] = "vb D"
    assert any(issue["severity"] == "error" and "stem marker" in issue["message"]
               for issue in lint_morphology(document))
    alternative["analysis"] = "d/"
    assert any(issue["severity"] == "error" and issue["field"] == "analysis"
               and "reconstruct" in issue["message"] for issue in lint_morphology(document))


def test_a_feature_that_pos_leaves_out_is_reported_at_pos():
    source = TabletSource(TABLET, "0.3.0", RAW)
    document, _ = import_tablet("# KTU 1.1 II:14\n12\tb\tb\tb/\t\tprep.\tin\t", source)
    document["annotations"][0]["alternatives"][0].update(analysis="b[t", pos="vb G suffc. 1 c.")
    assert [issue["field"] for issue in lint_morphology(document) if "POS does not say so" in issue["message"]] == ["pos"]


def test_ugaritic_rules_apply_only_to_analyses_that_read_a_word_as_ugaritic():
    source = TabletSource(TABLET, "0.2.8", RAW)
    document, errors = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "d/") + "\n" + row(12, "b", "b", "d/"), source)
    assert errors == []
    first, second = document["annotations"][0]["alternatives"]
    assert {issue["alternative"] for issue in lint_morphology(document) if issue["severity"] == "error"} == {
        first["id"], second["id"]}
    for language in ("hurrian", "akkadian", "unassigned", "non-linguistic"):
        second["language"] = language
        # The same word read as Ugaritic by one analysis and in another language by the other.
        assert {issue["alternative"] for issue in lint_morphology(document) if issue["severity"] == "error"} == {first["id"]}
    first["language"] = "hurrian"
    assert lint_morphology(document) == []
    # Files from before the field existed are Ugaritic.
    del first["language"], first["writingSystem"]
    assert any(issue["severity"] == "error" for issue in lint_morphology(document))


def test_legacy_merge_keeps_its_reconstruction_and_component_notes():
    source = TabletSource(TABLET, "0.2.8", RAW.replace("13\tš\tš\t[š  ]   ", "13\tkrk\tkrk\tkr{k}")
                          .replace("14\tm\tm\t<m>", "14\tt\tt\tt"))
    legacy = "\n".join((
        "# KTU 1.1 II:15",
        "13\tkrk\tkr{k}\tkr&kt/\tkrt\tPN sg. abs. gen.\tKirta\tMERGE WITH THE NEXT: Kirta. ##First.",
        "14\tt\tt\tkr&kt/\tkrt\tPN sg. abs. gen.\tKirta\tMERGE WITH THE PREVIOUS. ##Second.",
    ))
    document, errors = import_tablet(legacy, source)
    assert errors == validate_document(document, source) == []
    annotation = document["annotations"][0]
    assert annotation["words"][0]["signSpan"] == "kr{k}"
    assert annotation["alternatives"][0]["comments"] == [
        {"content": [{"kind": "text", "text": "Kirta."}]},
        {"internal": True, "content": [{"kind": "text", "text": "First."}]},
        {"internal": True, "content": [{"kind": "text", "text": "Second."}]},
    ]
    assert not any(issue["severity"] == "error" for issue in lint_morphology(document))
    del annotation["reconstruction"]
    assert any("expected: krt" in issue["message"] for issue in lint_morphology(document))


def test_merge_preserves_variant_pos_and_gloss_on_one_range():
    source = TabletSource(TABLET, "0.3.0", RAW, READINGS)
    legacy = "\n".join((
        "# KTU 1.1 II:14",
        "10\tin\t[   ]in\tinbb/\tỉnbb\tTN sg. abs.\tInbb\tMERGE WITH THE NEXT: A.",
        "11\tbb\tbb\tinbb/\tỉnbb\tTN sg. abs. gen.\tInbub\tMERGE WITH THE PREVIOUS; B.",
    ))
    document, errors = import_tablet(legacy, source)
    assert errors == validate_document(document, source) == []
    joined, = document["annotations"]
    assert [word["tokenId"] for word in joined["words"]] == [10, 11]
    assert joined["role"] == "primary"
    assert [(alt["pos"], alt["gloss"]) for alt in joined["alternatives"]] == [
        ("TN sg. abs.", "Inbb"), ("TN sg. abs. gen.", "Inbub"),
    ]
    assert joined["alternatives"][1]["comments"] == [
        {"content": [{"kind": "text", "text": "A."}]}, {"content": [{"kind": "text", "text": "B."}]},
    ]


def test_inconsistent_merge_produces_report_without_creating_output(tmp_path):
    export = tmp_path / "source"
    export.mkdir()
    (export / "KTU 1.1.tsv").write_text(RAW, encoding="utf-8")
    legacy = tmp_path / "KTU 1.1.tsv"
    legacy.write_text("\n".join((
        "# KTU 1.1 II:14",
        row(10, "in", "[   ]in", "inbb/", "MERGE WITH THE NEXT."),
        row(11, "bb", "bb", "bb/", "MERGE WITH THE PREVIOUS."),
    )), encoding="utf-8")
    output = tmp_path / "annotations"
    process = subprocess.run(
        [
            sys.executable, "-m", "agent.annotations", "import-legacy", "--source-dir", str(export),
            "--tf-version", "0.3.0", "--out-dir", str(output), str(legacy),
        ],
        check=False, capture_output=True, text=True,
    )
    assert process.returncode == 1
    issues = json.loads(process.stdout)["tablets"][0]["issues"]
    assert [issue["line"] for issue in issues] == [2, 3]
    assert all("MERGE" in issue["input"] for issue in issues)
    assert not output.exists()


def test_validation_rejects_duplicate_ids_overlaps_and_unsupported_versions():
    source = TabletSource(TABLET, "0.3.0", RAW, READINGS)
    document, issues = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "b/"), source)
    assert issues == []
    document["annotations"].append(deepcopy(document["annotations"][0]))
    messages = [issue["message"] for issue in validate_document(document, source)]
    assert "Primary annotations overlap" in messages
    assert any(message.startswith("Duplicate identifier") for message in messages)
    document["schemaVersion"] = 4
    assert validate_document(document, source) == [{"message": "Unsupported annotation schema version 4"}]
    with pytest.raises(ValueError, match="Duplicate JSON key"):
        strict_json('{"schemaVersion":1,"schemaVersion":2}')


def test_saved_review_preview_retains_the_surviving_alternative_id_and_reviewer():
    source = TabletSource(TABLET, "0.3.0", RAW, READINGS)
    header = "# KTU 1.1 II:14\n"
    unchanged = row(10, "in", "[   ]in", "in/", "Other word.")
    first = row(12, "b", "b", "b/", "First reading.")
    second = row(12, "b", "b", "b/", "Second reading.")
    before = header + "\n".join((unchanged, first, second))
    after = header + "\n".join((unchanged, second))
    actions = [{
        "id": "old-review-card", "status": "edited", "tokens": [12], "reviewer": "Tania",
        "note": "This belongs in the local backup.",
    }]
    result = preview_tablet(source, before, after, actions)
    assert result["download"]
    assert len(result["changes"]) == 1
    change = result["changes"][0]
    assert change["after"]["alternatives"][0]["id"] == change["before"]["alternatives"][1]["id"]
    assert change["after"]["attribution"] == {"reviewer": "Tania"}
    assert actions[0]["note"] not in result["download"]


def test_comment_text_a_saved_decision_adds_is_credited_to_its_reviewer():
    source = TabletSource(TABLET, "0.3.0", RAW, READINGS)
    header = "# KTU 1.1 II:14\n"
    before = header + "\n".join((row(10, "in", "[   ]in", "in/", "Other word."), row(12, "b", "b", "b/", "Old remark.")))
    after = header + "\n".join((row(10, "in", "[   ]in", "in/", "Other word. Mine."),
                                row(12, "b", "b", "b/", "Old remark. Added later. ## Ask Tania."),
                                row(11, "bb", "bb", "bb/", "Parser note. Seen.")))
    actions = [{"id": "a", "status": "edited", "tokens": [12], "reviewer": "Tania"},
               {"id": "b", "status": "accepted", "tokens": [11], "reviewer": "Alex", "offered": ["Parser note. Seen."]}]
    result = preview_tablet(source, before, after, actions)
    document = json.loads(result["download"])

    def comments(token):
        item = next(item for item in document["annotations"] if item["words"][0]["tokenId"] == token)
        return [(c.get("author"), "".join(part["text"] for part in c["content"]), c.get("internal", False))
                for c in item["alternatives"][0]["comments"]]

    assert comments(12) == [(None, "Old remark.", False), ("Tania", "Added later.", False), ("Tania", "Ask Tania.", True)]
    assert comments(11) == [("CUC parser", "Parser note. Seen.", False)]
    # A word without a decision keeps its comments as the file has them.
    assert comments(10) == [(None, "Other word. Mine.", False)]


def test_saved_review_preview_allows_existing_errors_and_blocks_new_ones():
    source = TabletSource(TABLET, "0.3.0", RAW, READINGS)
    correct = "# KTU 1.1 II:14\n" + row(12, "b", "b", "b/")
    invalid = "# KTU 1.1 II:14\n" + row(12, "b", "b", "d/")
    blocked = preview_tablet(source, correct, invalid, [])
    assert blocked["download"] is None
    assert any(issue["severity"] == "error" and not issue["existing"] for issue in blocked["issues"])
    existing = preview_tablet(source, invalid, invalid, [])
    assert existing["download"]
    assert any(issue["existing"] for issue in existing["issues"])


def test_native_edit_keeps_identity_and_structured_fields_for_existing_alternative():
    source = TabletSource(TABLET, "0.3.0", RAW, READINGS)
    doc, issues = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "b/"), source)
    assert not issues
    original = doc["annotations"][0]
    alternative = original["alternatives"][0]
    alternative["comments"] = [
        {"content": [{"kind": "citation", "text": "Tropper [ed.]", "source": "tropper", "locator": {"page": "624"}}]},
        {"author": "Tania", "internal": True, "content": [{"kind": "text", "text": "First internal note.\nSecond line."}]},
        {"internal": True, "content": [{"kind": "text", "text": "Second internal note."}]},
    ]
    alternative["parallels"] = ["KTU 1.4", "KTU 1.5"]
    form = editor_fields(alternative)
    form["pos"] = "n. m. sg. abs."
    result = edit_word(source, 12, original, [form, form], [alternative["id"], None], {"reviewer": "Pilot"})
    assert result["id"] == original["id"]
    saved, added = result["alternatives"]
    assert saved == {**alternative, "pos": "n. m. sg. abs."}
    assert added["id"] != saved["id"]
    assert original["alternatives"][0]["pos"] == "n. m. sg."


def test_annotation_metadata_round_trips_with_defaults_for_existing_files():
    source = TabletSource(TABLET, "0.3.0", RAW, READINGS)
    doc, errors = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "b/"), source)
    assert not errors
    original = doc["annotations"][0]
    alternative = original["alternatives"][0]
    assert (alternative["language"], alternative["writingSystem"]) == ("ugaritic", "alphabetic")
    assert validate_document(doc, source) == []
    # An analysis without the fields is refused, and the upgrade gives it the historical default.
    del alternative["language"], alternative["writingSystem"]
    assert any(issue["path"] == "/annotations/0/alternatives/0" for issue in validate_document(doc, source))
    assert validate_document(upgrade_document(doc), source) == []
    assert annotation_metadata(alternative) == {"language": "ugaritic", "writingSystem": "alphabetic"}

    edit = (source, 12, original, [editor_fields(alternative)], [alternative["id"]], {"reviewer": "Alex"})
    edited = edit_word(*edit, metadata=[{"language": "akkadian", "writingSystem": "logosyllabic"}])
    reopened = strict_json(format_document(edited))
    assert "language" not in reopened
    assert reopened["alternatives"] == [{**alternative, "language": "akkadian", "writingSystem": "logosyllabic"}]
    doc["annotations"] = [reopened]
    assert validate_document(doc, source) == []
    with pytest.raises(ValueError, match="Choose a supported writing system"):
        edit_word(*edit, metadata=[{"writingSystem": "unknown"}])
    reopened["alternatives"][0]["language"] = "unknown"
    assert any(issue["path"] == "/annotations/0/alternatives/0/language" for issue in validate_document(doc, source))


def test_each_analysis_of_a_word_has_its_own_language():
    source = TabletSource(TABLET, "0.4.0", RAW, READINGS, languages=LANGUAGES)
    doc, _ = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "b/"), source)
    original = doc["annotations"][0]
    kept = original["alternatives"][0]
    hurrian = {**editor_fields(kept), "analysis": "b/", "gloss": "Hurrian reading"}
    edit = (source, 12, original, [editor_fields(kept), hurrian], [kept["id"], None], {"reviewer": "Alex"})
    edited = edit_word(*edit, metadata=[None, {"language": "hurrian"}])
    assert [(row["language"], row["writingSystem"]) for row in edited["alternatives"]] == [
        ("ugaritic", "alphabetic"), ("hurrian", "alphabetic")]
    doc["annotations"] = [edited]
    assert validate_document(doc, source) == []
    # Without a language of its own a new analysis takes the word's TF language; a kept one keeps its own.
    again = edit_word(source, 12, edited, [editor_fields(row) for row in edited["alternatives"]] + [{**hurrian, "gloss": "third"}],
                      [row["id"] for row in edited["alternatives"]] + [None], {"reviewer": "Alex"})
    assert [row["language"] for row in again["alternatives"]] == ["ugaritic", "hurrian", "ugaritic"]
    # One mapping sets every analysis, as the language view does.
    assert {row["language"] for row in edit_word(*edit, metadata={"language": "akkadian"})["alternatives"]} == {"akkadian"}
    with pytest.raises(ValueError, match="analysis list changed"):
        edit_word(*edit, metadata=[None])
    # An identifier that is not text is refused as changed, before its analysis is looked up.
    with pytest.raises(ValueError, match="identifier changed"):
        edit_word(source, 12, original, [editor_fields(kept)], [[kept["id"]]], {"reviewer": "Alex"})


def test_an_annotation_language_of_an_early_file_moves_to_its_analyses():
    source = TabletSource(TABLET, "0.4.0", RAW, READINGS)
    doc, _ = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "b/"), source)
    item = doc["annotations"][0]
    rows = [{key: value for key, value in row.items() if key not in ("language", "writingSystem")} for row in item["alternatives"]]
    doc["annotations"] = [{**item, "language": "hurrian", "writingSystem": "alphabetic-short", "alternatives": rows}]
    upgraded = upgrade_document(doc)
    assert "language" not in upgraded["annotations"][0]
    assert [(row["language"], row["writingSystem"]) for row in upgraded["annotations"][0]["alternatives"]] == [
        ("hurrian", "alphabetic-short")]
    assert validate_document(upgraded, source) == []


LANGUAGES = {"10": "hurrian", "11": "unassigned"}


@pytest.mark.parametrize("values", [
    {"language": "sumerian"}, {"language": "hittite"}, {"language": "egyptian"},
    {"writingSystem": "alphabetic-short"}, {"writingSystem": "hieroglyphic"}])
def test_languages_and_scripts_found_on_ktu_texts_can_be_recorded(values):
    source = TabletSource(TABLET, "0.4.0", RAW, READINGS)
    document, _ = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "b/"), source)
    document["annotations"][0]["alternatives"][0].update(annotation_metadata(overrides=values))
    assert validate_document(document, source) == []


def test_word_language_comes_from_tf_and_does_not_change_the_corpus_hash():
    plain = TabletSource(TABLET, "0.4.0", RAW, READINGS)
    labelled = TabletSource(TABLET, "0.4.0", RAW, READINGS, languages=LANGUAGES)
    assert labelled.corpus == plain.corpus
    assert labelled.word_metadata(10) == {"language": "hurrian", "writingSystem": "alphabetic"}
    assert labelled.word_metadata(11) == {"language": "unassigned", "writingSystem": "alphabetic"}
    # Words TF labels Ugaritic are left out of the export.
    assert labelled.word_metadata(12) == {"language": "ugaritic", "writingSystem": "alphabetic"}
    # Older exports carry no word languages: keep the historical default.
    assert plain.word_metadata(11) == {"language": "ugaritic", "writingSystem": "alphabetic"}


def test_import_records_the_tf_language_of_each_word():
    source = TabletSource(TABLET, "0.4.0", RAW, READINGS, languages=LANGUAGES)
    legacy = "# KTU 1.1 II:14\n" + "\n".join(
        (row(10, "in", "[   ]in", "in/"), row(11, "bb", "bb", "bb/"), row(12, "b", "b", "b/")))
    document, issues = import_tablet(legacy, source)
    assert not issues
    assert [item["alternatives"][0]["language"] for item in document["annotations"]] == ["hurrian", "unassigned", "ugaritic"]
    assert validate_document(document, source) == []


@pytest.mark.parametrize("value", ["unassigned", "non-linguistic"])
def test_unassigned_and_non_linguistic_are_valid_for_both_fields(value):
    source = TabletSource(TABLET, "0.4.0", RAW, READINGS)
    document, _ = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "b/"), source)
    original = document["annotations"][0]
    alternative = original["alternatives"][0]
    edited = edit_word(source, 12, original, [editor_fields(alternative)], [alternative["id"]],
                       {"reviewer": "Alex"}, metadata=[{"language": value, "writingSystem": value}])
    assert (edited["alternatives"][0]["language"], edited["alternatives"][0]["writingSystem"]) == (value, value)
    document["annotations"] = [edited]
    assert validate_document(document, source) == []


def test_a_new_word_annotation_starts_from_its_tf_language():
    source = TabletSource(TABLET, "0.4.0", RAW, READINGS, languages=LANGUAGES)
    fields = {"analysis": "in/", "dulat": "", "pos": "", "gloss": "", "comments": [],
              "glos": "", "parallels": "", "links": {}}
    created = edit_word(source, 10, None, [fields], [None], {"reviewer": "Alex"})
    assert created["alternatives"][0]["language"] == "hurrian"
    chosen = edit_word(source, 10, None, [fields], [None], {"reviewer": "Alex"}, metadata=[{"language": "ugaritic"}])
    assert chosen["alternatives"][0]["language"] == "ugaritic"


def test_source_export_reads_word_languages(tmp_path):
    from agent.annotations.source import SourceExport
    (tmp_path / "KTU 1.1.tsv").write_text(RAW, encoding="utf-8")
    (tmp_path / "readings.json").write_text(json.dumps(READINGS), encoding="utf-8")
    (tmp_path / "languages.json").write_text(json.dumps({"version": 1, "tablets": {"KTU 1.1": LANGUAGES}}), encoding="utf-8")
    assert SourceExport(tmp_path, "0.4.0").tablet("KTU 1.1").word_metadata(11)["language"] == "unassigned"


def test_source_export_reads_the_toolkit_word_language_manifest(tmp_path):
    from agent.annotations.source import SourceExport
    (tmp_path / "KTU 1.1.tsv").write_text(RAW, encoding="utf-8")
    (tmp_path / "word_languages.json").write_text(json.dumps({
        "KTU 1.1.tsv": {"sha256": hashlib.sha256(RAW.encode("utf-8")).hexdigest(), "skipped": {"10": "Hurrian", "11": None}},
    }), encoding="utf-8")
    source = SourceExport(tmp_path, "0.4.0").tablet("KTU 1.1")
    assert [source.word_metadata(token)["language"] for token in (10, 11, 12)] == ["hurrian", "unassigned", "ugaritic"]
    # A file exported again without its manifest would get the languages of other words.
    (tmp_path / "KTU 1.1.tsv").write_text(RAW + "13\tx\tx\tx\n", encoding="utf-8")
    with pytest.raises(ValueError, match="does not describe KTU 1.1.tsv"):
        SourceExport(tmp_path, "0.4.0")


RICHTER = {"key": "84a-374", "label": "eman=am-", "locator": "p. 84"}


def test_a_word_can_be_linked_to_richters_hurrian_glossary():
    source = TabletSource(TABLET, "0.4.0", RAW, READINGS)
    suffix = " ## CUC-LINKS " + json.dumps({"v": 1, "refs": {"richter": RICHTER}})
    document, issues = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "?", "Hurrian." + suffix), source)
    assert issues == validate_document(document, source) == []
    original = document["annotations"][0]
    alternative = original["alternatives"][0]
    assert alternative["lexemes"][0]["references"] == {"richter": RICHTER}
    form = editor_fields(alternative)
    assert form["links"] == {"richter": RICHTER}
    edited = edit_word(source, 12, original, [form], [alternative["id"]], {"reviewer": "Alex"})
    assert edited["alternatives"][0]["lexemes"] == alternative["lexemes"]
    unlinked = edit_word(source, 12, original, [{**form, "links": {}}], [alternative["id"]], {"reviewer": "Alex"})
    assert "references" not in unlinked["alternatives"][0]["lexemes"][0]


@pytest.mark.parametrize("link", [{"label": "eman"}, {**RICHTER, "label": ""}, {**RICHTER, "extra": "x"}])
def test_an_incomplete_richter_link_is_rejected(link):
    source = TabletSource(TABLET, "0.4.0", RAW, READINGS)
    suffix = " ## CUC-LINKS " + json.dumps({"v": 1, "refs": {"richter": link}})
    _, issues = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "?", suffix), source)
    assert "richter link does not match" in issues[0]["message"]
    document, _ = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "?"), source)
    document["annotations"][0]["alternatives"][0]["lexemes"] = [{"unresolved": "unidentified", "references": {"richter": link}}]
    assert validate_document(document, source)

def test_a_first_annotation_spells_ayin_as_the_reviewed_files_do():
    # TF prints ʿ. Reviewed words have ˤ, and the linter refuses any other ayin in the surface.
    raw = "#---------------------------- KTU 1.1 1\n10\tʿṣrm\tʿṣrm\tʿṣrm\n11\tyʿrb\tyʿrb\tyʿrb\n"
    source = TabletSource(TABLET, "0.4.0", raw)
    form = {"analysis": "?", "dulat": "?", "glos": "", "pos": "?", "gloss": "?", "parallels": "", "comments": [], "links": {}}
    word = edit_word(source, 10, None, [form], [None], {"reviewer": "Alex", "updated": "2026-01-01T00:00:00+00:00"})
    assert word["words"] == [{"tokenId": 10, "surface": "ˤṣrm", "signSpan": "ʿṣrm"}]
    document = {"schemaVersion": 3, "tablet": TABLET, "corpus": source.corpus, "annotations": [word]}
    assert validate_document(document, source) == []
    assert [issue for issue in lint_morphology(document) if issue["severity"] == "error"] == []


def test_part_of_a_word_spells_ayin_as_the_reviewed_files_do():
    raw = "#---------------------------- KTU 1.1 1\n10\tiṭʿnk\tiṭʿnk\tiṭʿnk\n"
    source = TabletSource(TABLET, "0.4.0", raw)
    form = {"analysis": "?", "dulat": "?", "glos": "", "pos": "?", "gloss": "?", "parallels": "", "comments": [], "links": {}}
    record = {"id": "00000000-0000-4000-8000-000000000001", "tf_version": "0.4.0", "reference": source.words[10].line,
              "start": {"token": 10, "offset": 1}, "end": {"token": 10, "offset": 4}, "text": "ṭʿn",
              "reviewer": "Alex", "updated": "2026-01-01T00:00:00+00:00", "analyses": [form], "alternative_ids": [None]}

    def check(item):
        assert item["editedSurface"] == "ṭˤn"
        assert item["target"]["exact"] == "ṭʿn"
        document = {"schemaVersion": 3, "tablet": TABLET, "corpus": source.corpus, "annotations": [item]}
        assert validate_document(document, source) == []
        assert [issue for issue in lint_morphology(document) if issue["severity"] == "error"] == []

    new = edit_range(source, record, None)
    check(new)
    for typed in ("ṭʿn", "ṭʕn"):
        check(edit_range(source, {**record, "edited_surface": typed}, None))
        check(edit_range(source, {**record, "edited_surface": typed, "alternative_ids": [new["alternatives"][0]["id"]]}, new))


def test_the_parsers_language_sentence_is_not_imported_from_an_old_table():
    source = TabletSource(TABLET, "0.4.0", RAW, READINGS)
    document, issues = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "?", "No Ugaritic analysis (Hurrian). See Richter."), source)
    assert not issues
    assert [[part["text"] for part in comment["content"]] for comment in document["annotations"][0]["alternatives"][0]["comments"]] == [["See Richter."]]


def test_schema_errors_of_each_annotation_are_the_errors_of_the_whole_document():
    from agent.annotations.validation import schema_errors, validator
    path = next(Path(__file__).resolve().parents[1].glob("annotations/KTU 1.1.json"))
    document = strict_json(path.read_text(encoding="utf-8"))
    assert schema_errors(document) == []
    document["annotations"][1]["role"] = "main"
    del document["annotations"][2]["alternatives"][0]["analysis"]
    document["annotations"][3] = "word"
    document["tablet"] = "1.1"
    expected = [{"path": "/" + "/".join(map(str, error.absolute_path)), "message": error.message}
                for error in validator().iter_errors(document)]

    def ordered(errors):
        return sorted(errors, key=lambda error: (error["path"], error["message"]))
    assert len(expected) == 5
    assert ordered(schema_errors(document)) == ordered(expected)


def test_a_table_is_linted_again_only_after_a_change():
    from agent.annotations.linguistics import table_issues
    path = next(Path(__file__).resolve().parents[1].glob("annotations/KTU 1.1.json"))
    document = strict_json(path.read_text(encoding="utf-8"))
    first = lint_morphology(document)
    checked = table_issues.cache_info().misses
    assert lint_morphology(deepcopy(document)) == first
    assert table_issues.cache_info().misses == checked
    changed = next(row for item in document["annotations"] for row in item["alternatives"] if row["analysis"].endswith("["))
    changed["pos"] = "vb G suffc. 2 f. pl."
    assert any(issue.get("alternative") == changed["id"] for issue in lint_morphology(document))
