import tempfile
import unittest
from pathlib import Path

from pipeline.steps.base import TabletRow
from pipeline.steps.generic_parsing_override import GenericOverride, GenericParsingOverrideFixer

OVERRIDES = {
    "ˤryt": GenericOverride(
        analysis="ˤry[:d:pass[t===; ˤry[:d[t===", dulat="/ʕ-r-y/; /ʕ-r-y/",
        pos="vb Dpass suffc. 3 f. sg.; vb D suffc. 3 f. sg.", gloss="to be emptied; to empty",
    ),
    "l": GenericOverride(
        analysis="l(I); l(II); l(III)", dulat="l (I); l (II); l (III)",
        pos="prep.; adv.; functor", gloss="to; no; certainly",
    ),
}


class LateOverrideRestorationTest(unittest.TestCase):
    def run_step(self, text: str) -> str:
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "KTU 2.38.tsv"
            path.write_text(text, encoding="utf-8")
            GenericParsingOverrideFixer(overrides=OVERRIDES, restore_rewritten_only=True).refine_file(path)
            return path.read_text(encoding="utf-8")

    def test_restores_an_override_that_later_steps_rewrote(self) -> None:
        output = self.run_step(
            "# KTU 2.38 14\n"
            "1\tˤryt\tˤry[:dt===\t/ʕ-r-y/\tvb D suffc. 3 f. sg.\tto empty\t\n"
            "1\tˤryt\tˤry[:dt=\t/ʕ-r-y/\tvb D suffc. 2 m. sg.\tto empty\t\n"
        )
        self.assertIn("\tˤry[:d:pass[t===; ˤry[:d[t===\t", output)
        self.assertNotIn("ˤry[:dt=", output)

    def test_keeps_a_variant_that_context_selected(self) -> None:
        text = "# KTU 1.1 IV:1\n2\tl\tl(III)\tl (III)\tfunctor\tcertainly\t\n"
        self.assertEqual(self.run_step(text), text)


class StandaloneNunOverrideTest(unittest.TestCase):
    def test_preserves_the_encoded_contracted_suffix_variant(self) -> None:
        row = GenericParsingOverrideFixer().refine_row(TabletRow("1", "n", "?", "?", "?", "?", ""))
        analyses = [analysis.strip() for analysis in row.analysis.split(";")]
        self.assertEqual(analyses, ["~n", "[n, [n=", "+n, +n=", "+n"])
        self.assertEqual(row.dulat.split("; "), ["-n (I)", "-n (II)", "-n (III)", "-n (IV)"])


if __name__ == "__main__":
    unittest.main()
