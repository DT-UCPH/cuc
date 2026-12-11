"""The parser treats every word alike; its tables record which words are not Ugaritic."""

import json
from unittest.mock import patch

import pytest

from linter.lint import lint_file
from pipeline.tablet_parsing import PipelineConfig, TabletParsingPipeline
from tablet_json import build_table, write_table


def test_the_parser_analyses_every_word_and_records_its_language(tmp_path):
    source = tmp_path / "0.4.0" / "KTU 1.53.tsv"
    source.parent.mkdir()
    source.write_text(
        "#---------------------------- KTU 1.53 1\n10\tbn\tbn\tbn\n11\tmlk\tmlk\tmlk\n14\t16\t16\t16\n", encoding="utf-8")
    (source.parent / "word_languages.json").write_text(json.dumps(
        {source.name: {"skipped": {"11": "Hurrian", "14": None}}}), encoding="utf-8")
    pipeline = TabletParsingPipeline(PipelineConfig(
        source_dir=source.parent, out_dir=tmp_path / "out", dulat_db=tmp_path / "dulat.sqlite",
        udb_db=tmp_path / "udb.sqlite", refresh_reports=False))
    seen = []

    def refine(_targets):
        text = (pipeline.work_dir / source.name).read_text(encoding="utf-8")
        seen.append([token for token in (10, 11, 14) if f"\n{token}\t" in text])
        return {}

    with (
        patch("pipeline.tablet_parsing.bootstrap.load_dulat_forms", return_value={}),
        patch.object(pipeline, "refine_targets", side_effect=refine),
        patch.object(pipeline, "instruction_refine_targets", return_value={}),
        patch.object(pipeline, "apply_refinement_steps", return_value={}),
    ):
        summary = pipeline.run()
    assert seen == [[10, 11]]
    assert summary["numeric_tokens_held_out"] == 1
    assert [path.name for path in (tmp_path / "out").iterdir()] == ["KTU 1.53.json"]
    table = json.loads((tmp_path / "out" / "KTU 1.53.json").read_text(encoding="utf-8"))
    assert (table["tablet"], table["tfVersion"]) == ("KTU 1.53", "0.4.0")
    assert [(word["surface"], word["language"], word["writingSystem"]) for word in table["lines"][0]["words"]] == [
        ("bn", "ugaritic", "alphabetic"), ("mlk", "hurrian", "alphabetic"), ("16", "unassigned", "alphabetic")]


def pipeline(tmp_path, out_dir):
    source = tmp_path / "source" / "0.4.0"
    source.mkdir(parents=True)
    (source / "KTU 1.53.tsv").write_text("# KTU 1.53 1\n10\tbn\tbn\tbn\n", encoding="utf-8")
    return TabletParsingPipeline(PipelineConfig(
        source_dir=source, out_dir=out_dir, dulat_db=tmp_path / "dulat.sqlite",
        udb_db=tmp_path / "udb.sqlite", refresh_reports=False))


def test_tables_are_not_written_to_the_directory_of_another_tf_version(tmp_path):
    out_dir = tmp_path / "auto_parsing" / "0.2.8"
    with pytest.raises(ValueError, match="0.4.0.*0.2.8"):
        pipeline(tmp_path, out_dir).run()
    assert not out_dir.exists()


def test_tables_of_another_tf_version_are_not_read_as_context(tmp_path):
    out_dir = tmp_path / "out"
    write_table(out_dir / "KTU 1.1.json", build_table(["# KTU 1.1 1", "1\tb\tb\tb\tprep.\tin\t"], "KTU 1.1", "0.2.8", None))
    with pytest.raises(ValueError, match="KTU 1.1.json.*0.2.8.*0.4.0"):
        pipeline(tmp_path, out_dir).run()
    assert [path.name for path in out_dir.iterdir()] == ["KTU 1.1.json"]


@pytest.mark.parametrize("languages, flagged", [(None, {"10", "11"}), ({"11": "hurrian"}, {"10"})])
def test_the_linter_does_not_judge_other_languages_by_ugaritic_rules(tmp_path, languages, flagged):
    path = tmp_path / "KTU 1.53.json"
    write_table(path, build_table(
        ["# KTU 1.53 1", "10\tmlkd\tmlk/+d\tmlk\tn. m.\tking\t", "11\tildd\til/+d\til\tn. m.\tgod\t"],
        "KTU 1.53", "0.4.0", languages))
    issues = lint_file(
        path=path, dulat_forms={}, entry_meta={}, lemma_map={}, entry_stems={}, entry_gender={},
        udb_words=set(), baseline=None, db_checks=False)
    errors = [issue for issue in issues if issue.level == "error"]
    assert {issue.line_id for issue in errors} == flagged
    # The reported line is the line of the analysis in the JSON file.
    printed = path.read_text(encoding="utf-8").splitlines()
    assert all(json.dumps(issue.analysis) in printed[issue.line_no - 1] for issue in errors)
