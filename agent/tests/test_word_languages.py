"""The parser treats every word alike; only users of its tables ask for a word's language."""

from unittest.mock import patch

import pytest

from linter.lint import lint_file
from pipeline.tablet_parsing import PipelineConfig, TabletParsingPipeline
from scripts import seed_reviewed_column_range
from word_languages import words_outside_ugaritic


LANGUAGE_TF = (
    "@node\n@valueType=str\n\n"
    "10\tUgaritic\n"
    "Hurrian\n"
    "13-14,16\tAkkadian\n"
    "Ugaritic\n"
)


def write_languages(root, version="0.4.0"):
    directory = root / "tf" / version
    directory.mkdir(parents=True)
    (directory / "language.tf").write_text(LANGUAGE_TF, encoding="utf-8")
    return root / "tf"


def test_words_without_the_label_ugaritic_are_outside_ugaritic(tmp_path):
    root = write_languages(tmp_path)
    tokens = [str(token) for token in range(10, 18)]
    # 12 and 15 have no language in TF.
    assert words_outside_ugaritic(tokens, "0.4.0", root) == {"11", "12", "13", "14", "15", "16"}


def test_a_tf_version_without_word_languages_is_all_ugaritic(tmp_path):
    (tmp_path / "tf" / "0.2.8").mkdir(parents=True)
    assert words_outside_ugaritic(["10"], "0.2.8", tmp_path / "tf") == set()
    assert words_outside_ugaritic(["10"], "out", tmp_path / "tf") == set()


def test_the_parser_analyses_every_word_whatever_its_language(tmp_path):
    source = tmp_path / "source" / "KTU 1.53.tsv"
    source.parent.mkdir()
    source.write_text(
        "#---------------------------- KTU 1.53 1\n10\tbn\tbn\tbn\n11\tmlk\tmlk\tmlk\n14\t16\t16\t16\n", encoding="utf-8")
    (source.parent / "word_languages.json").write_text("{}", encoding="utf-8")
    pipeline = TabletParsingPipeline(PipelineConfig(
        source_dir=source.parent, out_dir=tmp_path / "out", dulat_db=tmp_path / "dulat.sqlite",
        udb_db=tmp_path / "udb.sqlite", refresh_reports=False))
    seen = []

    def refine(_targets):
        text = (tmp_path / "out" / source.name).read_text(encoding="utf-8")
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


@pytest.mark.parametrize("skipped, flagged", [(set(), {"10", "11"}), ({"11"}, {"10"})])
def test_the_linter_does_not_judge_other_languages_by_ugaritic_rules(tmp_path, skipped, flagged):
    path = tmp_path / "0.4.0" / "KTU 1.53.tsv"
    path.parent.mkdir()
    path.write_text("# KTU 1.53 1\n10\tmlkd\tmlk/+d\tmlk\tn. m.\tking\t\n11\tildd\til/+d\til\tn. m.\tgod\t\n", encoding="utf-8")
    issues = lint_file(
        path=path, dulat_forms={}, entry_meta={}, lemma_map={}, entry_stems={}, entry_gender={},
        udb_words=set(), baseline=None, db_checks=False, skipped_words=skipped)
    assert {issue.line_id for issue in issues if issue.level == "error"} == flagged


def test_seeding_leaves_other_languages_unparsed(tmp_path):
    rows = {"10": [("bn", "bn/", "bn", "n. m.", "son")], "11": [("il", "il/", "ỉl", "n. m.", "god")],
            "14": [("16", "16", "", "numeric", "")]}
    result = seed_reviewed_column_range.keep_ugaritic(rows, "0.4.0", write_languages(tmp_path))
    assert result == {"10": rows["10"], "11": [("il", "?", "?", "?", "?")], "14": rows["14"]}
