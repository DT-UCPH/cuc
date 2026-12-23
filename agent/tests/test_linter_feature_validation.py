"""Tests for inferable morphology validation in the linter."""

import tempfile
import unittest
from pathlib import Path

from linter.lint import lint_file


class LinterFeatureValidationTest(unittest.TestCase):
    HEADER = "id\tsurface form\tmorphological parsing\tDULAT\tPOS\tgloss\tcomments\n"

    def _lint_messages(self, body: str) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp_dir:
            out_dir = Path(tmp_dir) / "out"
            out_dir.mkdir(parents=True, exist_ok=True)
            path = out_dir / "KTU 1.test.tsv"
            path.write_text(self.HEADER + body, encoding="utf-8")
            issues = lint_file(
                path=path,
                dulat_forms={},
                entry_meta={},
                lemma_map={},
                entry_stems={},
                entry_gender={},
                udb_words=set(),
                baseline=None,
                input_format="auto",
                db_checks=False,
            )
            return [issue.message for issue in issues]

    def test_verb_agreement_is_not_supplied_by_the_object(self) -> None:
        for form, pos, missing in (
            ("qtl[tm=+hm=", "2 m. pl. + 3 m. du. suff.", "du."),
            ("qtl[tm==+h=", "2 m. du. + 3 f. sg. suff.", "f."),
            ("qtl[t+hm=", "3 m. sg. + 3 f. du. suff.", "1 c."),
            ("qtl[tm=+h", "2 m. du. + 3 m. sg. suff.", ""),
        ):
            surface = form.replace("[", "").replace("=", "").replace("+", "")
            messages = self._lint_messages(f"1\t{surface}\t{form}\t/q-t-l/\tvb G suffc. {pos}\tto kill\t\n")
            if missing:
                self.assertTrue(any(f"The analysis marks {missing}," in m for m in messages), messages)
            else:
                self.assertFalse(any("The analysis marks" in m for m in messages), messages)

    def test_second_feminine_plural_takes_tn(self) -> None:
        for ending in ("tm", "tn"):
            messages = self._lint_messages(
                f"1\tqtl{ending}\tqtl[{ending}\t/q-t-l/\tvb G suffc. 2 f. pl.\tto kill\t\n"
            )
            self.assertEqual(any("Use -tn" in m for m in messages), ending == "tm")

    def test_damage_is_not_an_extra_letter(self) -> None:
        for surface, analysis, mismatch in (
            ("bdxxxxx", "bdxxxxx", False),
            ("ġlmmxxx", "ġlm/mxxx", False),
            ("nxxšxxx", "nš", False),
            ("nxxšxxx", "nxxṣxxx", True),
            ("bdxx", "bd&x", True),
            ("bd", "bdx", True),
        ):
            with self.subTest(analysis=analysis):
                messages = self._lint_messages(f"1\t{surface}\t{analysis}\t?\t\t\t\n")
                self.assertEqual(any("does not reconstruct" in m for m in messages), mismatch, messages)

    def test_fused_energic_nun_is_distinct_from_an_invalid_clitic(self) -> None:
        messages = self._lint_messages(
            "1\ttluan\t!t!l(ʔ&u(y(I)[~(n&a+(h&n\t/l-ʔ-y/\tvb G prefc. 3 f. sg. + energic -n + 3 m. sg. suff.\tto overcome\t\n"
        )
        self.assertFalse(any("Enclitic marker" in m for m in messages), messages)
        messages = self._lint_messages("1\tbˤdn\tbˤd~+n\tbʕd\tprep.\tafter\t\n")
        self.assertTrue(any("Enclitic marker" in m for m in messages), messages)

    def test_misordered_n_stem_marker_is_reported_once(self) -> None:
        for marker, count in (("](n]", 1), ("(]n]", 0), ("", 1)):
            messages = self._lint_messages(
                f"1\ttṯbr\t!t!{marker}ṯbr[\t/ṯ-b-r/\tvb N prefc. 3 f. sg.\tto break\t\n"
            )
            self.assertEqual(sum("N-stem" in m for m in messages), count, messages)
            if marker == "](n]":
                self.assertTrue(any("Invalid N-stem marker order" in m for m in messages))

    def test_assimilation_and_coalescence_preserve_person_markers(self) -> None:
        for surface, analysis, root, pos in (
            ("yrt", "yr(d[t=", "/y-r-d/", "vb G suffc. 2 m. sg."),
            ("aḫd", "!(ʔ&a!(ʔḫd[", "/ʔ-ḫ-d(/ḏ)/", "vb G prefc. 1 c. sg."),
            ("ˤn", "!!ˤn(y(I)[/", "/ʕ-n-y/ (I)", "vb G inf."),
        ):
            messages = self._lint_messages(f"1\t{surface}\t{analysis}\t{root}\t{pos}\t\t\n")
            self.assertFalse(any("does not reconstruct" in m or "The analysis marks" in m for m in messages), messages)

    def test_errors_when_prefixed_verb_pos_omits_person_gender_number(self) -> None:
        messages = self._lint_messages("1\ttmḫṣ\t!t=!mḫṣ[\t/m-ḫ-ṣ/\tvb G prefc.\tto wound\t\n")
        self.assertIn("The analysis marks 2 m. sg., but POS does not say so. Correct one of the two.", messages)

    def test_errors_when_suffix_conjugation_pos_omits_plural(self) -> None:
        messages = self._lint_messages("1\tytn\tytn[:w\t/y-t-n/\tvb G suffc. 3 m. sg.\tto give\t\n")
        self.assertIn("The analysis marks pl., but POS does not say so. Correct one of the two.", messages)

    def test_accepts_unmarked_third_masculine_dual_suffix_form(self) -> None:
        messages = self._lint_messages(
            "1\thlk\thlk[\t/h-l-k/\tvb G suffc. 3 m. du.\tto go\t\n"
        )
        self.assertNotIn("The analysis marks sg., but POS does not say so. Correct one of the two.", messages)

    def test_accepts_third_masculine_dual_prefix_form_with_written_ending(self) -> None:
        # yingaṯikāni: the written -n carries the dual, so the `y-` preformative
        # no longer makes the singular explicit.
        messages = self._lint_messages(
            "1\tynṯkn\t!y!nṯk[n\t/n-ṯ-k/\tvb G prefc. 3 m. du.\tto bite each other\t\n"
        )
        self.assertNotIn("The analysis marks sg., but POS does not say so. Correct one of the two.", messages)

    def test_accepts_third_masculine_dual_prefix_form_with_enclitic_ending(self) -> None:
        # The same surface encoded with the final -n as an enclitic; the linter
        # does not adjudicate between the two encodings of the -n.
        messages = self._lint_messages(
            "1\tynṯkn\t!y!nṯk[~n\t/n-ṯ-k/\tvb G prefc. 3 m. du.\tto bite each other\t\n"
        )
        self.assertNotIn("The analysis marks sg., but POS does not say so. Correct one of the two.", messages)

    def test_accepts_second_masculine_dual_prefix_form_with_written_ending(self) -> None:
        messages = self._lint_messages(
            "1\ttġẓyn\t!t=!ġẓy[:d~n\t/ġ-ẓ-y/\tvb D prefc. 2 m. du. + energic -n\tto win over\t\n"
        )
        self.assertNotIn("The analysis marks sg., but POS does not say so. Correct one of the two.", messages)

    def test_second_person_dual_and_plural_of_the_suffix_conjugation(self) -> None:
        def messages(ending, pos):
            return [message for message in self._lint_messages(
                f"1\tqtltm\tqtl[{ending}\t/q-t-l/\tvb G suffc. {pos}\tto kill\t\n") if message.startswith("The analysis marks")]
        for ending, pos in (("tm=", "2 m. du."), ("tm==", "2 f. du."), ("tm", "2 m. pl."), ("tm", "2 c. pl."),
                            ("tn", "2 f. pl."), ("t", "3 f. du."), ("t", "1 c. sg."), ("", "3 f. pl."), ("", "3 m. du.")):
            self.assertEqual(messages(ending, pos), [], (ending, pos))
        self.assertEqual(messages("tm=", "2 m. pl."), ["The analysis marks du., but POS does not say so. Correct one of the two."])
        self.assertEqual(messages("tm", "2 m. du."), ["The analysis marks pl., but POS does not say so. Correct one of the two."])
        self.assertEqual(messages("tm==", "2 m. du."), ["The analysis marks f., but POS does not say so. Correct one of the two."])

    def test_the_word_suffc_does_not_stand_for_a_gender(self) -> None:
        self.assertIn("The analysis marks c., but POS does not say so. Correct one of the two.",
                      self._lint_messages("1\tqtlt\tqtl[t\t/q-t-l/\tvb G suffc. 1 sg.\tto kill\t\n"))

    def test_still_requires_number_for_endingless_prefix_form(self) -> None:
        # Nothing is written after the root, so `!y!` stays an explicit
        # singular; an endingless dual is spelled `!y=!`.
        messages = self._lint_messages(
            "1\tyṯb\t!y!(yṯb[\t/y-ṯ-b/\tvb G prefc. 3 m. du.\tto sit down\t\n"
        )
        self.assertIn("The analysis marks sg., but POS does not say so. Correct one of the two.", messages)

    def test_stem_marker_alone_is_not_a_written_ending(self) -> None:
        messages = self._lint_messages(
            "1\tymgn\t!y!mgn[:d\t/m-g-n/\tvb D prefc. 3 m. du.\tto regale\t\n"
        )
        self.assertIn("The analysis marks sg., but POS does not say so. Correct one of the two.", messages)

    def test_still_requires_person_and_gender_for_prefix_form_with_ending(self) -> None:
        messages = self._lint_messages(
            "1\tynṯkn\t!y!nṯk[n\t/n-ṯ-k/\tvb G prefc. 2 f. du.\tto bite\t\n"
        )
        self.assertIn("The analysis marks 3 m., but POS does not say so. Correct one of the two.", messages)

    def test_accepts_reviewed_journey_formula_ytn_plural_prefix_notation(self) -> None:
        messages = self._lint_messages(
            "1\tytn\t!y!(ytn[\t/y-t-n/\tvb G prefc. 3 m. pl.\tto give\t\n"
        )
        self.assertNotIn("The analysis marks sg., but POS does not say so. Correct one of the two.", messages)

    def test_accepts_reviewed_journey_formula_ytn_plural_suffix_notation(self) -> None:
        messages = self._lint_messages(
            "1\tytn\tytn[\t/y-t-n/\tvb G suffc. 3 m. pl.\tto give\t\n"
        )
        self.assertNotIn("The analysis marks sg., but POS does not say so. Correct one of the two.", messages)

    def test_errors_when_nominal_pos_omits_construct(self) -> None:
        messages = self._lint_messages("1\tipdk\tipd/+k\tỉpd\tn. m.\ttunic\t\n")
        self.assertIn("The analysis marks cstr., but POS does not say so. Correct one of the two.", messages)

    def test_suffix_on_following_preposition_does_not_make_noun_construct(self) -> None:
        messages = self._lint_messages(
            "1\tibˤltn\tib(I)/ ˤl(I)~t+n\tỉb (I) | ʕl (I)\t"
            "n. m. sg. abs. | prep. + encl. -t + 1 c. pl. suff.\tenemy | against us\t\n"
        )
        self.assertNotIn("The analysis marks cstr., but POS does not say so. Correct one of the two.", messages)

    def test_multiword_analysis_still_checks_each_nominal_suffix(self) -> None:
        messages = self._lint_messages(
            "1\tibˤbdn\tib(I)/ ˤbd(I)/+n\tỉb (I) | ʕbd (I)\t"
            "n. m. sg. abs. | n. m. sg. abs. + 1 c. pl. suff.\tenemy | our servant\t\n"
        )
        self.assertIn("The analysis marks cstr., but POS does not say so. Correct one of the two.", messages)

    def test_other_component_cannot_supply_missing_verbal_features(self) -> None:
        messages = self._lint_messages(
            "1\tyqḥhn\t!y!(lqḥ[ hn\t/l-q-ḥ/ | hn\t"
            "vb G prefc. | functor 3 m. sg.\ttake | behold\t\n"
        )
        self.assertIn("The analysis marks 3 m. sg., but POS does not say so. Correct one of the two.", messages)

    def test_errors_when_feminine_plural_markers_are_omitted(self) -> None:
        messages = self._lint_messages("1\tggt\tgg/t=\tgg\tn.\troofs\t\n")
        self.assertIn("The analysis marks f. pl., but POS does not say so. Correct one of the two.", messages)

    def test_accepts_m_ending_as_reviewed_dual(self) -> None:
        messages = self._lint_messages(
            "1\tmlakm\tmlak/m\tmlảk\tn. m. du. abs. acc.\tmessenger\t\n"
        )
        self.assertNotIn(
            "The analysis marks pl., but POS does not say so. Correct one of the two.",
            messages,
        )

    def test_errors_when_t_split_conflicts_with_plural_pos(self) -> None:
        messages = self._lint_messages("1\tġrt\tġr(t(I)/t\tġrt (I)\tn. f. pl. cstr. gen.\trock\t\n")
        self.assertIn(
            "Nominal POS conflicts with analysis: '/t' marks feminine singular but POS is plural",
            messages,
        )

    def test_errors_when_t_equals_split_conflicts_with_singular_pos(self) -> None:
        messages = self._lint_messages(
            "1\tġrt\tġr(t(I)/t=\tġrt (I)\tn. f. sg. cstr. gen.\trock\t\n"
        )
        self.assertIn(
            "Nominal POS conflicts with analysis: '/t=' marks feminine plural but POS is singular",
            messages,
        )

    def test_does_not_require_feminine_marker_for_singular_t_split(self) -> None:
        messages = self._lint_messages(
            "1\tˤšrt\tˤšr(I)/t\tʕšr(t) (I)\tn. m. sg. cstr. nom.\tbanquet\t\n"
        )
        self.assertNotIn(
            "The analysis marks f., but POS does not say so. Correct one of the two.",
            messages,
        )

    def test_accepts_masculine_lexeme_with_t_plural_ending(self) -> None:
        messages = self._lint_messages(
            "1\tlḥt\tlḥ(II)/t=\tlḥ (II)\tn. m. pl. abs. nom.\tmissive\t\n"
        )
        self.assertNotIn(
            "The analysis marks f., but POS does not say so. Correct one of the two.",
            messages,
        )


if __name__ == "__main__":
    unittest.main()
