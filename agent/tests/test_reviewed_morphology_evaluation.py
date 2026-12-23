from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from reviewed_evaluation.loader import EvaluationTargetResolver, MorphologyLoader
from reviewed_evaluation.scorer import MorphologyAgreementScorer
from tablet_json import build_table, write_table


def write_rows(path: Path, *rows: str) -> None:
    """Write an automatic table from token, surface and analysis."""
    fields = [row.split("\t") for row in rows]
    write_table(path, build_table(
        ["# KTU 1.1 I:1", *("\t".join([*item, "", "", "", ""]) for item in fields)], path.stem, "0.4.0", None))


class MorphologyLoaderTest(unittest.TestCase):
    def test_each_word_of_a_joined_annotation_has_its_analyses(self) -> None:
        document = {"annotations": [{
            "target": {"start": {"line": "KTU 1.1 II:19"}},
            "words": [{"tokenId": 10, "surface": "ˤp", "signSpan": "ʿp"}, {"tokenId": 11, "surface": "rm", "signSpan": "[rm  ] "}],
            "alternatives": [{"analysis": "ʿprm/", "reading": "ˤp[rm]"}, {"analysis": "ˤpr/m", "reading": "ˤp[rm]"}],
        }]}
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "KTU 1.1.json"
            path.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
            dataset = MorphologyLoader().load(path)
        self.assertEqual([token.surface for token in dataset.tokens_by_id.values()], ["ˤp", "rm"])
        for token in dataset.tokens_by_id.values():
            self.assertEqual(token.ref, "KTU 1.1 II:19")
            self.assertEqual(token.analyses, frozenset({"ˤprm/", "ˤpr/m"}))

    def test_normalizes_legacy_reviewed_analysis_notation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "KTU 1.1.json"
            write_rows(path, "1\tl\tl", "2\tlk\tl+k", "3\taḫy\taḫ/(I)+y", "4\trgm\t!!rgm[", "5\tˤmy\tʿm(I)+y", "6\tmlk\tmlk/", "7\tkbd\t!!kbd[:d", "8\tˤnt\tˤn/t", "9\trgm\t!!rgm/", "10\til\til/", "11\tbn\tbn/")

            dataset = MorphologyLoader().load(path)

        self.assertEqual(dataset.tokens_by_id["1"].analyses, frozenset({"l(I)"}))
        self.assertEqual(dataset.tokens_by_id["2"].analyses, frozenset({"l(I)+k"}))
        self.assertEqual(dataset.tokens_by_id["3"].analyses, frozenset({"aḫ(I)/+y"}))
        self.assertEqual(dataset.tokens_by_id["4"].analyses, frozenset({"!!rgm["}))
        self.assertEqual(dataset.tokens_by_id["5"].analyses, frozenset({"ˤm(I)+y"}))
        self.assertEqual(dataset.tokens_by_id["6"].analyses, frozenset({"mlk(I)/"}))
        self.assertEqual(dataset.tokens_by_id["7"].analyses, frozenset({"kbd[:d"}))
        self.assertEqual(dataset.tokens_by_id["8"].analyses, frozenset({"ˤn(I)/t="}))
        self.assertEqual(dataset.tokens_by_id["9"].analyses, frozenset({"rgm/"}))
        self.assertEqual(dataset.tokens_by_id["10"].analyses, frozenset({"il(I)/"}))
        self.assertEqual(dataset.tokens_by_id["11"].analyses, frozenset({"bn(I)/"}))


class EvaluationTargetResolverTest(unittest.TestCase):
    def test_matches_reviewed_and_auto_files_by_basename(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            reviewed_dir = root / "reviewed"
            auto_dir = root / "auto"
            reviewed_dir.mkdir()
            auto_dir.mkdir()
            (reviewed_dir / "KTU 1.1.json").write_text("", encoding="utf-8")
            (reviewed_dir / "KTU 1.2.json").write_text("", encoding="utf-8")
            (auto_dir / "KTU 1.1.json").write_text("", encoding="utf-8")

            pairs = EvaluationTargetResolver().resolve(reviewed_dir, auto_dir)

            self.assertEqual([pair.label for pair in pairs], ["KTU 1.1.json", "KTU 1.2.json"])
            self.assertIsNotNone(pairs[0].auto_path)
            self.assertIsNone(pairs[1].auto_path)


class MorphologyAgreementScorerTest(unittest.TestCase):
    maxDiff = None

    def test_scores_unordered_option_sets_and_missing_auto_rows(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            reviewed_path = root / "KTU 1.1.json"
            auto_path = root / "auto.json"
            write_rows(reviewed_path, "1\tab\ta1", "1\tab\ta2", "2\tcd\tb1", "3\tef\tc1", "3\tef\tc2")
            write_rows(auto_path, "1\tab\ta2", "1\tab\ta1", "1\tab\ta1", "2\tcd\tb1", "2\tcd\tb2", "4\tgh\td1")

            loader = MorphologyLoader()
            scorer = MorphologyAgreementScorer()
            result = scorer.score_file_pair(
                label="KTU 1.1.json",
                reviewed=loader.load(reviewed_path),
                auto=loader.load(auto_path),
            )

        self.assertEqual(result.reviewed_token_count, 3)
        self.assertEqual(result.auto_token_count, 3)
        self.assertEqual(result.missing_auto_ids, ("3",))
        self.assertEqual(result.extra_auto_ids, ("4",))

        summary = result.summary
        self.assertEqual(summary.compared_ids, 3)
        self.assertAlmostEqual(summary.exact_set_accuracy, 1 / 3)
        self.assertAlmostEqual(summary.macro_precision, 0.5)
        self.assertAlmostEqual(summary.macro_recall, 2 / 3)
        self.assertAlmostEqual(summary.macro_f1, 5 / 9)
        self.assertAlmostEqual(summary.macro_jaccard, 0.5)
        self.assertAlmostEqual(summary.micro_precision, 0.75)
        self.assertAlmostEqual(summary.micro_recall, 0.6)
        self.assertAlmostEqual(summary.micro_f1, 2 / 3)
        self.assertAlmostEqual(summary.gold_coverage, 2 / 3)
        self.assertAlmostEqual(summary.mean_extra_options, 1 / 3)
        self.assertAlmostEqual(summary.mean_missing_options, 2 / 3)
        self.assertAlmostEqual(summary.mean_option_count_error, 1.0)

        self.assertIsNotNone(result.unambiguous_summary)
        self.assertIsNotNone(result.ambiguous_summary)
        self.assertEqual(result.unambiguous_summary.compared_ids, 1)
        self.assertEqual(result.ambiguous_summary.compared_ids, 2)
        self.assertAlmostEqual(result.unambiguous_summary.exact_set_accuracy, 0.0)
        self.assertAlmostEqual(result.ambiguous_summary.exact_set_accuracy, 0.5)

        mismatch = next(item for item in result.per_id if item.token_id == "2")
        self.assertEqual(mismatch.reviewed_analyses, ("b1",))
        self.assertEqual(mismatch.auto_analyses, ("b1", "b2"))
        self.assertEqual(mismatch.extra_analyses, ("b2",))
        self.assertEqual(mismatch.missing_analyses, ())
        self.assertFalse(mismatch.exact_set_match)

    def test_result_serializes_to_json_ready_payload(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            reviewed_path = root / "KTU 1.1.json"
            write_rows(reviewed_path, "1\tab\ta1")

            loader = MorphologyLoader()
            scorer = MorphologyAgreementScorer()
            result = scorer.score_file_pair(
                label="reviewed.json",
                reviewed=loader.load(reviewed_path),
                auto=loader.empty("auto.json"),
            )

        payload = result.to_dict()
        encoded = json.dumps(payload, ensure_ascii=False)

        self.assertIn('"label": "reviewed.json"', encoded)
        self.assertIn('"missing_auto_ids": ["1"]', encoded)
        self.assertIn('"micro_f1"', encoded)


if __name__ == "__main__":
    unittest.main()
