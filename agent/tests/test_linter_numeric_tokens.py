"""Linter acceptance of tokens written in figures (CUC word type `numeric`).

All rows are synthetic test inputs: tf/0.2.8, auto_parsing/ and reviewed/
contain no digit in any surface.
"""

import tempfile
import unittest
from pathlib import Path

from linter.lint import lint_file

OUT_HEADER = "id\tsurface form\tmorphological parsing\tDULAT\tPOS\tgloss\tcomments\n"
REVIEWED_HEADER = (
    "id\tsurface form\tsign span\tmorphological parsing\tDULAT\tPOS\tgloss\tcomments\n"
)


def _lint(directory: str, name: str, text: str):
    path = Path(directory) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return lint_file(
        path=path,
        dulat_forms={},
        entry_meta={},
        lemma_map={},
        entry_stems={},
        entry_gender={},
        udb_words=set(),
        baseline=None,
        input_format="auto",
        db_checks=True,
    )


class LinterNumericTokenTest(unittest.TestCase):
    def test_canonical_numeric_row_raises_nothing(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            issues = _lint(
                tmp_dir,
                "out/KTU 9.1.tsv",
                OUT_HEADER + "# KTU 9.1 1\n11\t16\t16\t\tnumeric\t\t\n",
            )
        self.assertEqual([issue for issue in issues if issue.line_no == 3], [])

    def test_canonical_reviewed_numeric_row_raises_nothing(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            issues = _lint(
                tmp_dir,
                "reviewed/KTU 9.1.tsv",
                REVIEWED_HEADER + "# KTU 9.1 1\t\t\t\t\t\t\t\n11\t½\t½ \t½\t\tnumeric\t\t\n",
            )
        self.assertEqual([issue for issue in issues if issue.line_no == 3], [])

    def test_figures_with_any_other_analysis_are_errors(self):
        for cells in ("?\t?\t?\t?", "16\t\tnum.\tsixteen", "16\tṯlṯ (I)\tnumeric\t"):
            with self.subTest(cells=cells), tempfile.TemporaryDirectory() as tmp_dir:
                issues = _lint(
                    tmp_dir, "out/KTU 9.1.tsv", OUT_HEADER + f"# KTU 9.1 1\n11\t16\t{cells}\t\n"
                )
                self.assertTrue(
                    any(issue.level == "error" and "figures" in issue.message for issue in issues),
                    [issue.message for issue in issues],
                )

    def test_numeric_pos_on_a_word_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            issues = _lint(
                tmp_dir,
                "out/KTU 9.1.tsv",
                OUT_HEADER + "# KTU 9.1 1\n11\tṯlṯ\tṯlṯ(I)/\tṯlṯ (I)\tnumeric\tthree\t\n",
            )
        self.assertTrue(any("reserved" in issue.message for issue in issues))

    def test_token_order_still_checked_across_numeric_rows(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            issues = _lint(
                tmp_dir,
                "out/KTU 9.1.tsv",
                OUT_HEADER + "# KTU 9.1 1\n12\t16\t16\t\tnumeric\t\t\n11\t7\t7\t\tnumeric\t\t\n",
            )
        self.assertTrue(any(issue.message == "Line numbers not increasing" for issue in issues))


if __name__ == "__main__":
    unittest.main()
