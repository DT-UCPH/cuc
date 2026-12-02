import unittest

from pipeline.steps.base import TabletRow
from pipeline.steps.verb_mixed_stem_split import VerbMixedStemSplitFixer, VerbStemGlossIndex


class VerbMixedStemSplitFixerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.fixer = VerbMixedStemSplitFixer()

    def test_splits_g_and_d_prefixed_rows(self) -> None:
        row = TabletRow(
            "1",
            "yšlm",
            "!y!šlm[:d",
            "/š-l-m/",
            "vb G prefc. / vb D prefc.",
            "to be well",
            "",
        )

        result = self.fixer.refine_row(row)

        self.assertEqual(result.analysis, "!y!šlm[; !y!šlm[:d")
        self.assertEqual(result.dulat, "/š-l-m/; /š-l-m/")
        self.assertEqual(result.pos, "vb G prefc.; vb D prefc.")
        self.assertEqual(result.gloss, "to be well; to be well")

    def test_preserves_d_passive_marker_in_reviewed_override(self) -> None:
        row = TabletRow(
            "176326", "twḥln", "!t==!wḥl[:d:pass~n", "/y/w-ḥ-l/",
            "vb Dpass prefc. 2 f. sg.", "to be worried", "",
        )
        self.assertEqual(self.fixer.refine_row(row).analysis, row.analysis)

    def test_distinguishes_g_d_and_l_passive_variants(self) -> None:
        row = TabletRow(
            "1", "yqtl", "!y!qtl[:d:l:pass", "/q-t-l/",
            "vb Gpass prefc. / vb Dpass prefc. / vb Lpass prefc.", "", "",
        )
        self.assertEqual(
            self.fixer.refine_row(row).analysis,
            "!y!qtl[:pass; !y!qtl[:d:pass; !y!qtl[:l:pass",
        )

    def test_splits_g_n_and_gpass_rows_and_strips_union_markers(self) -> None:
        row = TabletRow(
            "1",
            "ybn",
            "!y!(]n]bn(y[:pass",
            "/b-n-y/",
            "vb G prefc. / vb N prefc. / vb Gpass prefc.",
            "to build",
            "",
        )

        result = self.fixer.refine_row(row)

        self.assertEqual(result.analysis, "!y!bn(y[; !y!(]n]bn(y[; !y!bn(y[:pass")
        self.assertEqual(result.dulat, "/b-n-y/; /b-n-y/; /b-n-y/")
        self.assertEqual(
            result.pos,
            "vb G prefc.; vb N prefc.; vb Gpass prefc.",
        )
        self.assertEqual(result.gloss, "to build; to build; to build")

    def test_pairs_preexpanded_analysis_variants_to_stem_groups(self) -> None:
        row = TabletRow(
            "1",
            "ybnn",
            "!y!(]n]bn(y[:pass+n; !y!(]n]bn(y[+n; !y!bn(y[:pass+n",
            "/b-n-y/; /b-n-y/; /b-n-y/",
            "vb G prefc. / vb N prefc. / vb Gpass prefc.",
            "to build; to build; to build",
            "",
        )

        result = self.fixer.refine_row(row)

        self.assertEqual(result.analysis, "!y!bn(y[+n; !y!(]n]bn(y[+n; !y!bn(y[:pass+n")
        self.assertEqual(
            result.pos,
            "vb G prefc.; vb N prefc.; vb Gpass prefc.",
        )

    def test_uses_stem_specific_glosses_when_splitting_mixed_stem_row(self) -> None:
        fixer = VerbMixedStemSplitFixer(
            stem_gloss_index=VerbStemGlossIndex(
                glosses_by_lemma_stem={
                    ("/š-l-m/", "G"): "to be well",
                    ("/š-l-m/", "D"): "to re-establish > to pay; to restore / preserve health",
                }
            )
        )
        row = TabletRow(
            "1",
            "yšlm",
            "!y!šlm[:d",
            "/š-l-m/",
            "vb G prefc. / vb D prefc.",
            "to be well",
            "",
        )

        result = fixer.refine_row(row)

        self.assertEqual(result.analysis, "!y!šlm[; !y!šlm[:d")
        self.assertEqual(
            result.gloss,
            "to be well; to re-establish > to pay; to restore / preserve health",
        )


if __name__ == "__main__":
    unittest.main()
