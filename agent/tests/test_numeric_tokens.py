"""Tokens written in figures (CUC word type `numeric`) stay out of the Ugaritic analysis.

The figures below are synthetic test inputs. Real ones only arrive with CUC
0.3.0 (e.g. KTU 9.463 `yṯpṭ . 16`); tf/0.2.8 holds no digit in any feature.
"""

import unittest

from numeric_tokens import (
    NUMERIC_POS,
    hold_out_numeric_rows,
    is_numeric_surface,
    numeric_row,
    numeric_row_error,
    restore_numeric_rows,
)


class NumericSurfaceTest(unittest.TestCase):
    def test_figures_and_fractions_are_numeric(self):
        for surface in ("7", "16", "½", " 16 "):
            with self.subTest(surface=surface):
                self.assertTrue(is_numeric_surface(surface))

    def test_letters_gaps_and_mixed_tokens_are_not_numeric(self):
        for surface in ("", "   ", "bn", "x", "l1", "1.", "?"):
            with self.subTest(surface=surface):
                self.assertFalse(is_numeric_surface(surface))


class NumericRowTest(unittest.TestCase):
    def test_row_keeps_figures_and_assigns_no_lexeme_or_language(self):
        self.assertEqual(numeric_row("181590", "16"), "181590\t16\t16\t\tnumeric\t\t")

    def test_canonical_row_passes(self):
        self.assertIsNone(numeric_row_error("16", "16", "", NUMERIC_POS, ""))

    def test_row_of_an_annotation_says_that_there_is_no_lexeme(self):
        self.assertIsNone(numeric_row_error("16", "16", "?", NUMERIC_POS, ""))

    def test_figures_with_a_lexical_or_unresolved_analysis_fail(self):
        for cells in (
            ("?", "?", "?", "?"),
            ("16", "", "num.", ""),
            ("16", "ṯlṯ (I)", NUMERIC_POS, ""),
            ("16", "", NUMERIC_POS, "sixteen"),
        ):
            with self.subTest(cells=cells):
                self.assertIn("figures", numeric_row_error("16", *cells))

    def test_numeric_pos_on_a_word_fails(self):
        self.assertIn("reserved", numeric_row_error("ṯlṯ", "ṯlṯ(I)/", "ṯlṯ (I)", NUMERIC_POS, ""))

    def test_ordinary_word_is_not_concerned(self):
        self.assertIsNone(numeric_row_error("ṯlṯ", "ṯlṯ(I)/", "ṯlṯ (I)", "num.", "three"))


class HoldOutAndRestoreTest(unittest.TestCase):
    AUTO = [
        "id\tsurface form\tmorphological parsing\tDULAT\tPOS\tgloss\tcomments",
        "#---------------------------- KTU 9.1 1",
        "10\tpls\tpls/\tpls\tPN\tpls\t",
        "11\t7\t7\t\tnumeric\t\t",
        "#---------------------------- KTU 9.1 2",
        "12\t16\t16\t\tnumeric\t\t",
        "13\tbn\tbn(I)/\tbn (I)\tn. m.\tson\t",
    ]

    def test_hold_out_removes_only_numeric_rows(self):
        kept, held = hold_out_numeric_rows(self.AUTO)
        self.assertEqual([row.token_id for row in held], [11, 12])
        self.assertEqual(kept, [line for line in self.AUTO if "numeric" not in line])

    def test_rows_return_to_their_own_line_after_separators_are_respelled(self):
        kept, held = hold_out_numeric_rows(self.AUTO)
        # Refinement normalizes separators to the compact form.
        respelled = [line.replace("#---------------------------- ", "# ") for line in kept]
        restored = restore_numeric_rows(respelled, held)
        self.assertEqual(
            restored, [line.replace("#---------------------------- ", "# ") for line in self.AUTO]
        )

    def test_last_token_of_a_line_does_not_move_to_the_next_line(self):
        kept, held = hold_out_numeric_rows(self.AUTO)
        restored = restore_numeric_rows(kept, held)
        self.assertEqual(restored.index("11\t7\t7\t\tnumeric\t\t"), 3)
        self.assertEqual(restored[4], "#---------------------------- KTU 9.1 2")

    def test_repeated_line_labels_keep_their_own_section(self):
        lines = [
            "# KTU 9.1 1",
            "10\tpls\tpls/\tpls\tPN\tpls\t",
            "# KTU 9.1 1",
            "20\t3\t3\t\tnumeric\t\t",
            "21\tbn\tbn(I)/\tbn (I)\tn. m.\tson\t",
        ]
        kept, held = hold_out_numeric_rows(lines)
        self.assertEqual(restore_numeric_rows(kept, held), lines)

    def test_held_rows_come_back_canonical_and_once(self):
        stale = [
            "# KTU 9.1 1",
            "11\t7\t?\t?\t?\t?\t",
            "11\t7\t7\t\tnum.\tseven\t",
        ]
        kept, held = hold_out_numeric_rows(stale)
        self.assertEqual(
            restore_numeric_rows(kept, held), ["# KTU 9.1 1", "11\t7\t7\t\tnumeric\t\t"]
        )

    def test_a_lost_section_still_keeps_the_token_in_order(self):
        kept, held = hold_out_numeric_rows(self.AUTO)
        without_line_two = [line for line in kept if not line.endswith("KTU 9.1 2")]
        restored = restore_numeric_rows(without_line_two, held)
        self.assertIn("12\t16\t16\t\tnumeric\t\t", restored)
        self.assertLess(
            restored.index("12\t16\t16\t\tnumeric\t\t"),
            restored.index("13\tbn\tbn(I)/\tbn (I)\tn. m.\tson\t"),
        )


if __name__ == "__main__":
    unittest.main()
