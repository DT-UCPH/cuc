from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from pipeline.tablet_parsing import PipelineConfig, TabletParsingPipeline
from scripts.export_held_out_words import held_out_analyses
from word_languages import WORD_LANGUAGES_FILENAME, load_word_languages, skipped_word_languages


TABLET = "KTU 1.53.tsv"
RAW = (
    "#---------------------------- KTU 1.53 1\n"
    "10\tbn\tbn\tbn\n"
    "11\tʿil\tʿil\tʿil\n"
    "#---------------------------- KTU 1.53 2\n"
    "12\tmlk\tmlk\tmlk\n"
    "13\tṯlṯ\tṯlṯ\tṯlṯ\n"
    "14\t16\t16\t16\n"
)


def export_fixture(tmp_path: Path) -> Path:
    directory = tmp_path / "source"
    directory.mkdir()
    source = directory / TABLET
    source.write_text(RAW, encoding="utf-8")
    manifest = {
        TABLET: {
            "sha256": sha256(source.read_bytes()).hexdigest(),
            "skipped": {"11": "Hurrian", "12": "Akkadian", "13": None, "14": None},
        },
    }
    (directory / WORD_LANGUAGES_FILENAME).write_text(json.dumps(manifest), encoding="utf-8")
    return source


@pytest.mark.parametrize("include_existing", [False, True])
def test_pipeline_holds_words_out_and_keeps_their_positions(tmp_path, include_existing):
    source = export_fixture(tmp_path)
    output = tmp_path / "out" / TABLET
    output.parent.mkdir()
    if include_existing:
        output.write_text(
            "#---------------------------- KTU 1.53 1\n"
            "10\tbn\tbn/\tbn\tn.\tson\t\n"
            "11\tʿil\til/\til\tn.\tgod\t\n"
            "11\tʿil\til/\til\tDN\tEl\t\n"
            "#---------------------------- KTU 1.53 2\n"
            "12\tmlk\tmlk/\tmlk\tn.\tking\t\n"
            "13\tṯlṯ\tṯlṯ/\tṯlṯ\tnum.\tthree\t\n"
            "14\t16\t?\t?\t?\t?\t\n",
            encoding="utf-8",
        )
    pipeline = TabletParsingPipeline(PipelineConfig(
        source_dir=source.parent,
        out_dir=output.parent,
        dulat_db=tmp_path / "dulat.sqlite",
        udb_db=tmp_path / "udb.sqlite",
        include_existing=include_existing,
        refresh_reports=False,
    ))

    class Forms(dict):
        def get(self, word, default):
            assert word == "bn" or word == "16", word
            return default

    def refine(_targets):
        text = output.read_text(encoding="utf-8")
        assert all(f"{token}\t" not in text for token in range(11, 15))
        output.write_text(text.replace("#---------------------------- ", "# "), encoding="utf-8")
        return {}

    with (
        patch("pipeline.tablet_parsing.bootstrap.load_dulat_forms", return_value=Forms()),
        patch.object(pipeline, "refine_targets", side_effect=refine),
        patch.object(pipeline, "instruction_refine_targets", side_effect=refine),
        patch.object(pipeline, "apply_refinement_steps", side_effect=refine),
    ):
        summary = pipeline.run()

    lines = output.read_text(encoding="utf-8").splitlines()
    assert summary["words_skipped_for_language"] == 3
    assert summary["numeric_tokens_held_out"] == 1
    assert lines[0] == "# KTU 1.53 1"
    assert lines[1].startswith("10\tbn\t")
    assert lines[2:] == [
        "11\tˤil\t?\t?\t?\t?\t",
        "# KTU 1.53 2",
        "12\tmlk\t?\t?\t?\t?\t",
        "13\tṯlṯ\t?\t?\t?\t?\t",
        "14\t16\t16\t\tnumeric\t\t",
    ]


def test_parser_rejects_language_metadata_from_a_different_export(tmp_path):
    source = export_fixture(tmp_path)
    source.write_text(RAW.replace("13\tṯlṯ", "13\tṯlṯm"), encoding="utf-8")
    with pytest.raises(ValueError, match="metadata does not match"):
        skipped_word_languages(source, load_word_languages(source.parent))


def test_held_out_words_can_be_analysed_as_ugaritic(tmp_path):
    source = export_fixture(tmp_path)
    pipeline = TabletParsingPipeline(PipelineConfig(
        source_dir=source.parent,
        out_dir=tmp_path / "staging",
        dulat_db=tmp_path / "dulat.sqlite",
        udb_db=tmp_path / "udb.sqlite",
        refresh_reports=False,
        analyse_skipped_languages=True,
    ))
    seen = []

    def refine(_targets):
        path = tmp_path / "staging" / TABLET
        text = path.read_text(encoding="utf-8")
        seen.append([token for token in range(10, 15) if f"\n{token}\t" in text])
        return {}

    with (
        patch("pipeline.tablet_parsing.bootstrap.load_dulat_forms", return_value={}),
        patch.object(pipeline, "refine_targets", side_effect=refine),
        patch.object(pipeline, "instruction_refine_targets", return_value={}),
        patch.object(pipeline, "apply_refinement_steps", return_value={}),
    ):
        summary = pipeline.run()
    assert seen == [[10, 11, 12, 13]]
    assert summary["words_skipped_for_language"] == 0
    assert summary["numeric_tokens_held_out"] == 1


def test_only_held_out_words_with_an_analysis_are_exported(tmp_path):
    source = export_fixture(tmp_path)
    (tmp_path / TABLET).write_text(
        "id\tsurface form\tmorphological parsing\tDULAT\tPOS\tgloss\tcomments\n"
        "# KTU 1.53 1\n"
        "10\tbn\tbn/\tbn\tn.\tson\t\n"
        "11\tˤil\til/\til\tn.\tgod\t\n"
        "11\tˤil\til/\til\tDN\tEl\tnote\n"
        "# KTU 1.53 2\n"
        "12\tmlk\t?\t?\t?\t?\tDULAT: NOT FOUND\n"
        "13\tṯlṯ\tṯlṯ/\tṯlṯ\tnum.\tthree\t\n"
        "14\t16\t16\t\tnumeric\t\t\n",
        encoding="utf-8",
    )
    assert held_out_analyses(source.parent, tmp_path) == {
        "11": [["ˤil", "il/", "il", "n.", "god", ""], ["ˤil", "il/", "il", "DN", "El", "note"]],
        "13": [["ṯlṯ", "ṯlṯ/", "ṯlṯ", "num.", "three", ""]],
    }
