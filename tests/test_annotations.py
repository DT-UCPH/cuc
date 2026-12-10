"""Regression coverage for legacy annotation import and the typed format."""

from copy import deepcopy
import json
import subprocess
import sys

from agent.annotations.export import comment_text, export_tablet
from agent.annotations.editing import edit_range, edit_word, editor_fields, editor_range
from agent.annotations.legacy import comment_parts, import_tablet
from agent.annotations.linguistics import lint_morphology
from agent.annotations.review_preview import preview_tablet
from agent.annotations.source import TabletSource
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


def test_links_and_citations_become_typed_fields_and_export_reports_loss():
    source = TabletSource(TABLET, "0.3.0", RAW, READINGS)
    suffix = ' ## CUC-LINKS {"v":1,"refs":{"dulat":{"key":"12","label":"b","locator":"p. 12"}}}'
    comment = "See [Tropper p. 602](cuc-source:tropper?book=tropper&page=624) for {b}." + suffix
    legacy = "# KTU 1.1 II:14\n" + row(12, "b", "b  ", "b/", comment, ("b", "KTU 1.2 I:1"))
    document, issues = import_tablet(legacy, source)
    assert issues == validate_document(document, source) == []
    assert format_document(document) == format_document(import_tablet(legacy, source)[0])
    annotation = document["annotations"][0]
    alternative = annotation["alternatives"][0]
    assert alternative["comment"][1] == {
        "kind": "citation", "text": "Tropper p. 602", "source": "tropper",
        "locator": {"book": "tropper", "page": "624"},
    }
    assert alternative["dulat"]["locator"] == "p. 12"
    assert alternative["parallels"] == ["KTU 1.2 I:1"]
    assert annotation["words"][0]["signSpan"] == "b  "
    tsv, losses = export_tablet(document, source)
    assert "omits entry keys" in losses[0]["message"]
    assert "CUC-LINKS" not in tsv
    assert "See [Tropper p. 602]" in tsv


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
    assert editor["annotation_metadata"] == {"language": "ugaritic", "writingSystem": "alphabetic"}
    editor["annotation_metadata"] = {"language": "hurrian"}
    edited = edit_range(source, editor, joined)
    assert edited["target"] == joined["target"]
    assert edited["alternatives"] == joined["alternatives"]
    assert annotation_metadata(edited) == {"language": "hurrian", "writingSystem": "alphabetic"}
    assert [word["tokenId"] for word in joined["words"]] == [10, 11]
    assert joined["alternatives"][0]["analysis"] == "inbb/"
    assert "\n" in pair["target"]["exact"]
    assert pair["target"]["exact"] == "[š/θ/ṯ] \n<m>"
    assert pair["target"]["start"]["occurrence"] == 1
    assert pair["target"]["end"]["occurrence"] == 2
    assert pair["role"] == "primary"
    assert len(pair["alternatives"]) == 1
    assert pair["alternatives"][0]["comment"] == [{"kind": "text", "text": "ʿ and <m> are marked."}]
    assert all(loss["message"].startswith("Omitted annotation") for loss in export_tablet(document, source)[1])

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
    assert alternative["dulat"] == {"label": ""}
    assert not any(issue["severity"] == "error" for issue in lint_morphology(document))
    tsv, _ = export_tablet(document, source)
    assert tsv.splitlines()[-1].split("\t")[4] == ""

    # Dictionary-dependent checks can be skipped while encoding and stem checks still run.
    alternative["analysis"] = "b["
    alternative["pos"] = "vb D"
    assert any(issue["severity"] == "error" and "stem marker" in issue["message"]
               for issue in lint_morphology(document))
    alternative["analysis"] = "d/"
    assert any(issue["severity"] == "error" and issue["field"] == "analysis"
               and "reconstruct" in issue["message"] for issue in lint_morphology(document))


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
    assert annotation["alternatives"][0]["reviewNotes"] == [
        [{"kind": "text", "text": "First."}],
        [{"kind": "text", "text": "Second."}],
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
    assert joined["alternatives"][1]["comment"] == [
        {"kind": "text", "text": "A."}, {"kind": "text", "text": "\n"}, {"kind": "text", "text": "B."},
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
    document["schemaVersion"] = 2
    assert validate_document(document, source) == [{"message": "Unsupported annotation schema version 2"}]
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
    alternative["comment"] = [{"kind": "citation", "text": "Tropper [ed.]", "source": "tropper", "locator": {"page": "624"}}]
    alternative["parallels"] = ["KTU 1.4", "KTU 1.5"]
    alternative["reviewNotes"] = [
        [{"kind": "text", "text": "First internal note.\nSecond line."}],
        [{"kind": "text", "text": "Second internal note."}],
    ]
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
    assert original.pop("language") == "ugaritic"
    assert original.pop("writingSystem") == "alphabetic"
    assert validate_document(doc, source) == []
    assert annotation_metadata(original) == {"language": "ugaritic", "writingSystem": "alphabetic"}

    alternative = original["alternatives"][0]
    edit = (source, 12, original, [editor_fields(alternative)], [alternative["id"]], {"reviewer": "Alex"})
    edited = edit_word(*edit, metadata={"language": "akkadian", "writingSystem": "logosyllabic"})
    assert edited["alternatives"] == original["alternatives"]
    reopened = strict_json(format_document(edited))
    assert reopened["language"] == "akkadian"
    assert reopened["writingSystem"] == "logosyllabic"
    assert annotation_metadata(reopened, overrides={"language": "hurrian"}) == {
        "language": "hurrian", "writingSystem": "logosyllabic",
    }
    doc["annotations"] = [reopened]
    assert validate_document(doc, source) == []
    assert any("omits the annotation's language" in issue["message"] for issue in export_tablet(doc, source)[1])
    with pytest.raises(ValueError, match="Choose a supported writing system"):
        edit_word(*edit, metadata={"writingSystem": "unknown"})
    reopened["language"] = "unknown"
    assert any(issue["path"] == "/annotations/0/language" for issue in validate_document(doc, source))


def test_native_edit_records_comment_author_and_keeps_prior_authors_on_append():
    source = TabletSource(TABLET, "0.3.0", RAW, READINGS)
    document, issues = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "b/", "Earlier reading."), source)
    assert not issues
    original = document["annotations"][0]
    previous = original["alternatives"][0]
    form = editor_fields(previous)
    form["comment"] += " See [Tropper, p. 62](https://example.org/reference)."
    result = edit_word(source, 12, original, [form], [previous["id"]], {"reviewer": "Alex"})
    parts = result["alternatives"][0]["comment"]
    assert comment_text(parts) == form["comment"]
    assert [part.get("reviewer") for part in parts] == [None, "Alex", "Alex", "Alex"]
    document["annotations"] = [result]
    assert validate_document(strict_json(format_document(document)), source) == []

    form["pos"] = "n. m. sg. abs."
    reedited = edit_word(source, 12, result, [form], [previous["id"]], {"reviewer": "Tania"})
    assert reedited["alternatives"][0]["comment"] == parts

    inherited = edit_word(source, 12, None, [form], [None], {"reviewer": "Tania"},
                          inherited_comments=(form["comment"],))
    assert [part.get("reviewer") for part in inherited["alternatives"][0]["comment"]] == [None, None, None]


def test_a_parser_comment_taken_over_into_an_existing_analysis_is_not_credited_to_the_reviewer():
    source = TabletSource(TABLET, "0.4.0", RAW, READINGS)
    document, _ = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "?"), source)
    original = document["annotations"][0]
    identifier = original["alternatives"][0]["id"]

    def credit(previous, comment):
        original["alternatives"][0]["comment"] = previous
        form = {**editor_fields(original["alternatives"][0]), "analysis": "b/", "comment": comment}
        edited = edit_word(source, 12, original, [form], [identifier], {"reviewer": "Alex"},
                           inherited_comments=("", "LUPT lemma"))
        return [(part["text"], part.get("reviewer")) for part in edited["alternatives"][0]["comment"]]

    tania = [{"kind": "text", "text": "Unclear.", "reviewer": "Tania"}]
    assert credit([], "LUPT lemma") == [("LUPT lemma", None)]
    assert credit(tania, "Unclear. LUPT lemma") == [("Unclear.", "Tania"), (" LUPT lemma", None)]
    assert credit([], "My remark") == [("My remark", "Alex")]
    # A remark added after the parser's comment is the reviewer's; the comment itself is not.
    assert credit([], "LUPT lemma My remark") == [("LUPT lemma", None), (" My remark", "Alex")]
    assert credit(tania, "Unclear. LUPT lemma My remark") == [
        ("Unclear.", "Tania"), (" LUPT lemma", None), (" My remark", "Alex")]
    assert credit([], "LUPT lemmata") == [("LUPT lemmata", "Alex")]
    # A "##" note leaves a space at the end of the stored comment.
    noted = [{"kind": "text", "text": "Unclear. ", "reviewer": "Tania"}]
    assert credit(noted, "Unclear. Agreed. ##note") == [("Unclear.", "Tania"), (" Agreed. ", "Alex")]
    assert credit(noted, "Unclear.") == [("Unclear.", "Tania")]
    assert credit([], "LUPT lemma ##note") == [("LUPT lemma ", None)]


def test_a_remark_after_a_parser_comment_is_credited_in_a_first_annotation():
    source = TabletSource(TABLET, "0.4.0", RAW, READINGS)
    form = {"analysis": "b/", "dulat": "?", "glos": "", "pos": "n. m. sg.", "gloss": "b", "parallels": "", "links": {}}

    def credit(comment):
        word = edit_word(source, 12, None, [{**form, "comment": comment}], [None], {"reviewer": "Alex"},
                         inherited_comments=("LUPT lemma ",))
        return [(part["text"], part.get("reviewer")) for part in word["alternatives"][0]["comment"]]

    assert credit("LUPT lemma") == [("LUPT lemma", None)]
    assert credit("LUPT lemma My remark") == [("LUPT lemma", None), (" My remark", "Alex")]
    assert credit("My remark") == [("My remark", "Alex")]


LANGUAGES = {"10": "hurrian", "11": "unassigned"}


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
    assert [item["language"] for item in document["annotations"]] == ["hurrian", "unassigned", "ugaritic"]
    assert validate_document(document, source) == []


@pytest.mark.parametrize("reason", ["language unassigned", "Hurrian", "Akkadian"])
def test_the_generated_language_comment_is_not_kept(reason):
    generated = f"No Ugaritic analysis ({reason})."
    source = TabletSource(TABLET, "0.4.0", RAW, READINGS, languages=LANGUAGES)
    document, issues = import_tablet("# KTU 1.1 II:14\n" + "\n".join((
        row(10, "in", "[   ]in", "?", generated), row(11, "bb", "bb", "?", generated + " Maybe a name."),
        row(12, "b", "b", "b/", "No Ugaritic analysis (see TO)."))), source)
    assert not issues
    comments = [comment_text(item["alternatives"][0]["comment"]) for item in document["annotations"]]
    assert comments == ["", generated + " Maybe a name.", "No Ugaritic analysis (see TO)."]
    assert document["annotations"][0]["language"] == "hurrian"


def test_a_linked_citation_is_never_taken_for_the_generated_comment():
    source = TabletSource(TABLET, "0.4.0", RAW, READINGS)
    comment = "No Ugaritic analysis ([Hurrian](cuc-source:to?page=3))."
    document, _ = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "?", comment), source)
    assert [part["kind"] for part in document["annotations"][0]["alternatives"][0]["comment"]] == ["text", "citation", "text"]


def test_editing_a_word_imported_earlier_drops_the_generated_language_comment():
    source = TabletSource(TABLET, "0.4.0", RAW, READINGS)
    document, _ = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "?"), source)
    original = document["annotations"][0]
    alternative = original["alternatives"][0]
    alternative["comment"] = [{"kind": "text", "text": "No Ugaritic analysis (language unassigned).", "reviewer": "Alex"}]
    form = editor_fields(alternative)
    assert form["comment"] == ""
    for identifier in (alternative["id"], None):
        edited = edit_word(source, 12, original, [form], [identifier], {"reviewer": "Alex"})
        assert edited["alternatives"][0]["comment"] == []


@pytest.mark.parametrize("value", ["unassigned", "non-linguistic"])
def test_unassigned_and_non_linguistic_are_valid_for_both_fields(value):
    source = TabletSource(TABLET, "0.4.0", RAW, READINGS)
    document, _ = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "b/"), source)
    original = document["annotations"][0]
    alternative = original["alternatives"][0]
    edited = edit_word(source, 12, original, [editor_fields(alternative)], [alternative["id"]],
                       {"reviewer": "Alex"}, metadata={"language": value, "writingSystem": value})
    assert (edited["language"], edited["writingSystem"]) == (value, value)
    document["annotations"] = [edited]
    assert validate_document(document, source) == []


def test_a_new_word_annotation_starts_from_its_tf_language():
    source = TabletSource(TABLET, "0.4.0", RAW, READINGS, languages=LANGUAGES)
    fields = {"analysis": "in/", "dulat": "", "pos": "", "gloss": "", "comment": "",
              "glos": "", "parallels": "", "links": {}}
    created = edit_word(source, 10, None, [fields], [None], {"reviewer": "Alex"})
    assert created["language"] == "hurrian"
    chosen = edit_word(source, 10, None, [fields], [None], {"reviewer": "Alex"}, metadata={"language": "ugaritic"})
    assert chosen["language"] == "ugaritic"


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
        "KTU 1.1.tsv": {"sha256": "0" * 64, "skipped": {"10": "Hurrian", "11": None}},
    }), encoding="utf-8")
    source = SourceExport(tmp_path, "0.4.0").tablet("KTU 1.1")
    assert [source.word_metadata(token)["language"] for token in (10, 11, 12)] == ["hurrian", "unassigned", "ugaritic"]


def test_tsv_export_reports_that_it_drops_a_tf_language():
    source = TabletSource(TABLET, "0.4.0", RAW, READINGS, languages=LANGUAGES)
    document, _ = import_tablet("# KTU 1.1 II:14\n" + row(10, "in", "[   ]in", "in/"), source)
    assert any("omits the annotation's language" in issue["message"] for issue in export_tablet(document, source)[1])


RICHTER = {"key": "84a-374", "label": "eman=am-", "locator": "p. 84"}


def test_a_word_can_be_linked_to_richters_hurrian_glossary():
    source = TabletSource(TABLET, "0.4.0", RAW, READINGS)
    suffix = " ## CUC-LINKS " + json.dumps({"v": 1, "refs": {"richter": RICHTER}})
    document, issues = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "?", "Hurrian." + suffix), source)
    assert issues == validate_document(document, source) == []
    original = document["annotations"][0]
    alternative = original["alternatives"][0]
    assert alternative["richter"] == RICHTER
    form = editor_fields(alternative)
    assert form["links"] == {"richter": RICHTER}
    edited = edit_word(source, 12, original, [form], [alternative["id"]], {"reviewer": "Alex"})
    assert edited["alternatives"][0]["richter"] == RICHTER
    unlinked = edit_word(source, 12, original, [{**form, "links": {}}], [alternative["id"]], {"reviewer": "Alex"})
    assert "richter" not in unlinked["alternatives"][0]
    _, losses = export_tablet(document, source)
    assert any("Hurrian glossary" in loss["message"] for loss in losses)


@pytest.mark.parametrize("link", [{"label": "eman"}, {**RICHTER, "label": ""}, {**RICHTER, "extra": "x"}])
def test_an_incomplete_richter_link_is_rejected(link):
    source = TabletSource(TABLET, "0.4.0", RAW, READINGS)
    suffix = " ## CUC-LINKS " + json.dumps({"v": 1, "refs": {"richter": link}})
    _, issues = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "?", suffix), source)
    assert "richter link does not match" in issues[0]["message"]
    document, _ = import_tablet("# KTU 1.1 II:14\n" + row(12, "b", "b", "?"), source)
    document["annotations"][0]["alternatives"][0]["richter"] = link
    assert validate_document(document, source)

def test_a_first_annotation_spells_ayin_as_the_reviewed_files_do():
    # TF prints ʿ. Reviewed words have ˤ, and the linter refuses any other ayin in the surface.
    raw = "#---------------------------- KTU 1.1 1\n10\tʿṣrm\tʿṣrm\tʿṣrm\n11\tyʿrb\tyʿrb\tyʿrb\n"
    source = TabletSource(TABLET, "0.4.0", raw)
    form = {"analysis": "?", "dulat": "?", "glos": "", "pos": "?", "gloss": "?", "parallels": "", "comment": "", "links": {}}
    word = edit_word(source, 10, None, [form], [None], {"reviewer": "Alex", "updated": "2026-01-01T00:00:00+00:00"})
    assert word["words"] == [{"tokenId": 10, "surface": "ˤṣrm", "signSpan": "ʿṣrm"}]
    document = {"schemaVersion": 1, "tablet": TABLET, "corpus": source.corpus, "annotations": [word]}
    assert validate_document(document, source) == []
    assert [issue for issue in lint_morphology(document) if issue["severity"] == "error"] == []


def test_part_of_a_word_spells_ayin_as_the_reviewed_files_do():
    raw = "#---------------------------- KTU 1.1 1\n10\tiṭʿnk\tiṭʿnk\tiṭʿnk\n"
    source = TabletSource(TABLET, "0.4.0", raw)
    form = {"analysis": "?", "dulat": "?", "glos": "", "pos": "?", "gloss": "?", "parallels": "", "comment": "", "links": {}}
    record = {"id": "00000000-0000-4000-8000-000000000001", "tf_version": "0.4.0", "reference": source.words[10].line,
              "start": {"token": 10, "offset": 1}, "end": {"token": 10, "offset": 4}, "text": "ṭʿn",
              "reviewer": "Alex", "updated": "2026-01-01T00:00:00+00:00", "analyses": [form], "alternative_ids": [None]}

    def check(item):
        assert item["editedSurface"] == "ṭˤn"
        assert item["target"]["exact"] == "ṭʿn"
        document = {"schemaVersion": 1, "tablet": TABLET, "corpus": source.corpus, "annotations": [item]}
        assert validate_document(document, source) == []
        assert [issue for issue in lint_morphology(document) if issue["severity"] == "error"] == []

    new = edit_range(source, record, None)
    check(new)
    for typed in ("ṭʿn", "ṭʕn"):
        check(edit_range(source, {**record, "edited_surface": typed}, None))
        check(edit_range(source, {**record, "edited_surface": typed, "alternative_ids": [new["alternatives"][0]["id"]]}, new))
