from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from text_fabric.tablet_source_exporter import TextFabricTabletSourceExporter


class _FakeOtypeFeature:
    def __init__(self, words: list[int]) -> None:
        self._words = words

    def s(self, node_type: str) -> list[int]:
        if node_type != "word":
            raise AssertionError(f"Unexpected node type: {node_type}")
        return list(self._words)


class _FakeValueFeature:
    def __init__(self, values: dict[int, str]) -> None:
        self._values = values

    def v(self, node: int) -> str:
        return self._values[node]


class _FakeF:
    def __init__(self, words: list[int], g_cons: dict[int, str]) -> None:
        self.otype = _FakeOtypeFeature(words)
        self.g_cons = _FakeValueFeature(g_cons)


class _FakeT:
    def __init__(
        self,
        sections: dict[int, tuple[str, str, int]],
        sign_spans: dict[int, str],
    ) -> None:
        self._sections = sections
        self._sign_spans = dict(sign_spans)

    def sectionFromNode(self, node: int) -> tuple[str, str, int]:
        return self._sections[node]

    def text(self, node: int, *, fmt: str) -> str:
        if fmt != "text-orig-full":
            raise AssertionError(f"Unexpected format: {fmt}")
        return self._sign_spans[node]


class _FakeL:
    def __init__(self, word_slots: dict[int, list[int]]) -> None:
        self._word_slots = word_slots

    def d(self, node: int, node_type: str) -> list[int]:
        if node_type != "sign":
            raise AssertionError(f"Unexpected node type: {node_type}")
        return self._word_slots[node]


class _FakeApi:
    def __init__(
        self, words: list[int], g_cons: dict[int, str], sections: dict[int, tuple[str, str, int]]
    ) -> None:
        self.F = _FakeF(words, g_cons)
        self.T = _FakeT(sections, g_cons)


class TextFabricTabletSourceExporterTest(unittest.TestCase):
    def test_latest_version_uses_highest_semver_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            tf_root = root / "tf"
            (tf_root / "0.2.5").mkdir(parents=True)
            (tf_root / "0.10.0").mkdir(parents=True)
            (tf_root / "0.2.6").mkdir(parents=True)

            exporter = TextFabricTabletSourceExporter(repo_root=root, tf_root=tf_root)

            self.assertEqual(exporter.latest_version(), "0.10.0")

    def test_export_latest_writes_canonical_cuc_tablet_tsv_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            tf_root = root / "tf"
            (tf_root / "0.2.6").mkdir(parents=True)
            generated_root = root / "agent" / "generated_sources"
            api = _FakeApi(
                words=[136937, 136938, 136940, 136941, 200001],
                g_cons={
                    136937: "al",
                    136938: "tġl",
                    136940: "p",
                    136941: "bn",
                    200001: "ilm",
                },
                sections={
                    136937: ("KTU 1.3", "I", 1),
                    136938: ("KTU 1.3", "I", 1),
                    136940: ("KTU 1.3", "I", 2),
                    136941: ("KTU 1.3", "II", 1),
                    200001: ("KTU 1.4", "II", 3),
                },
            )

            exporter = TextFabricTabletSourceExporter(
                repo_root=root,
                tf_root=tf_root,
                generated_root=generated_root,
                loader=lambda _repo_root, _version: api,
            )

            summary = exporter.export_latest()

            self.assertEqual(summary.tf_version, "0.2.6")
            self.assertEqual(summary.file_count, 2)
            self.assertEqual(summary.token_count, 5)
            self.assertEqual(
                summary.output_dir,
                (generated_root / "cuc_tablets_tsv" / "0.2.6").resolve(),
            )
            self.assertEqual(
                (summary.output_dir / "KTU 1.3.tsv").read_text(encoding="utf-8"),
                "#---------------------------- KTU 1.3 I:1\n"
                "136937\tal\tal\tal\n"
                "136938\ttġl\ttġl\ttġl\n"
                "#---------------------------- KTU 1.3 I:2\n"
                "136940\tp\tp\tp\n"
                "#---------------------------- KTU 1.3 II:1\n"
                "136941\tbn\tbn\tbn\n",
            )
            self.assertEqual(
                (summary.output_dir / "KTU 1.4.tsv").read_text(encoding="utf-8"),
                "#---------------------------- KTU 1.4 II:3\n200001\tilm\tilm\tilm\n",
            )

    def test_export_names_a_rih_text_with_a_slash_safely(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            tf_root = root / "tf"
            (tf_root / "0.4.0").mkdir(parents=True)
            api = _FakeApi(
                words=[300001],
                g_cons={300001: "ṯlṯ"},
                sections={300001: ("RIH 83/20C", "I", 1)},
            )

            exporter = TextFabricTabletSourceExporter(
                repo_root=root,
                tf_root=tf_root,
                generated_root=root / "generated",
                loader=lambda _repo_root, _version: api,
            )

            summary = exporter.export_latest()

            self.assertEqual(
                (summary.output_dir / "RIH 83_20C.tsv").read_text(encoding="utf-8"),
                "#---------------------------- RIH 83/20C 1\n300001\tṯlṯ\tṯlṯ\tṯlṯ\n",
            )

    def test_export_omits_column_i_for_single_column_tablet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            tf_root = root / "tf"
            (tf_root / "0.2.6").mkdir(parents=True)
            generated_root = root / "agent" / "generated_sources"
            api = _FakeApi(
                words=[157900, 157901],
                g_cons={
                    157900: "rb",
                    157901: "rb",
                },
                sections={
                    157900: ("KTU 2.38", "I", 27),
                    157901: ("KTU 2.38", "I", 27),
                },
            )

            exporter = TextFabricTabletSourceExporter(
                repo_root=root,
                tf_root=tf_root,
                generated_root=generated_root,
                loader=lambda _repo_root, _version: api,
            )

            summary = exporter.export_latest()

            self.assertEqual(
                (summary.output_dir / "KTU 2.38.tsv").read_text(encoding="utf-8"),
                "#---------------------------- KTU 2.38 27\n"
                "157900\trb\trb\trb\n"
                "157901\trb\trb\trb\n",
            )

    def test_export_marks_safe_ktu_editorial_features_in_sign_span(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            tf_root = root / "tf"
            (tf_root / "0.2.8").mkdir(parents=True)
            generated_root = root / "agent" / "generated_sources"
            api = _FakeApi(
                words=[158591, 158592, 158593],
                g_cons={158591: "š", 158592: "xy", 158593: ""},
                sections={
                    158591: ("KTU 1.5", "I", 2),
                    158592: ("KTU 1.5", "I", 2),
                    158593: ("KTU 1.5", "I", 2),
                },
            )
            api.F.sign = _FakeValueFeature(
                {
                    23080: "a",
                    23081: "b",
                    23082: "c",
                    23083: "d",
                    23084: "e",
                    23085: "f",
                    23086: "g",
                    23087: "h",
                    23088: ".",
                    23089: "i",
                    23090: ".",
                    23091: "x",
                    23092: "y",
                    23093: " ",
                    23094: ".",
                    23095: ".",
                }
            )
            api.F.emen = _FakeValueFeature(
                {
                    23080: "restored",
                    23081: "restored",
                    23082: "remark",
                    23083: "redundant",
                    23084: "missing",
                    23085: "excised",
                    23086: "excised",
                    23087: "",
                    23088: "redundant",
                    23089: "",
                    23090: "restored",
                    23091: "",
                    23092: "",
                    23093: "",
                    23094: "",
                    23095: "",
                }
            )
            api.F.trailer = _FakeValueFeature({158591: "."})
            api.F.trailer_emen = _FakeValueFeature({158591: "redundant"})
            api.L = _FakeL(
                {
                    158591: [
                        23080,
                        23081,
                        23082,
                        23083,
                        23084,
                        23085,
                        23086,
                        23087,
                        23088,
                        23089,
                        23090,
                    ],
                    158592: [23091, 23092, 23093, 23094],
                    158593: [23095],
                }
            )
            api.T._sign_spans[158591] = "š  "
            api.T._sign_spans[158592] = "xy . "
            api.T._sign_spans[158593] = ".  "

            exporter = TextFabricTabletSourceExporter(
                repo_root=root,
                tf_root=tf_root,
                generated_root=generated_root,
                loader=lambda _repo_root, _version: api,
            )

            summary = exporter.export_latest()

            self.assertEqual(
                (summary.output_dir / "KTU 1.5.tsv").read_text(encoding="utf-8"),
                "#---------------------------- KTU 1.5 2\n"
                "158591\tš\tš\t[ab](c){d}<e>[[fg]]h{.}i  \n"
                "158592\txy\txy\txy  \n"
                "158593\t\t\t  \n",
            )

    def _numeric_export(self, word_type: dict[int, str] | None) -> str:
        """Export a synthetic `pls . 16` line (cf. KTU 9.463 in CUC 0.3.0)."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            tf_root = root / "tf"
            (tf_root / "0.3.0").mkdir(parents=True)
            api = _FakeApi(
                words=[300001, 300002, 300003],
                g_cons={300001: "pls", 300002: "", 300003: ""},
                sections={node: ("KTU 9.463", "I", 9) for node in (300001, 300002, 300003)},
            )
            api.F.sign = _FakeValueFeature(
                {1: "p", 2: "l", 3: "s", 4: " ", 5: "1", 6: "6", 7: " "}
            )
            api.F.emen = _FakeValueFeature({slot: "" for slot in range(1, 8)})
            if word_type is not None:
                api.F.type = _FakeValueFeature(word_type)
            api.L = _FakeL({300001: [1, 2, 3, 4], 300002: [5, 6], 300003: [7]})
            api.T._sign_spans.update({300001: "pls . ", 300002: "16", 300003: " "})
            exporter = TextFabricTabletSourceExporter(
                repo_root=root,
                tf_root=tf_root,
                generated_root=root / "generated",
                loader=lambda _repo_root, _version: api,
            )
            summary = exporter.export_latest()
            return (summary.output_dir / "KTU 9.463.tsv").read_text(encoding="utf-8")

    def test_export_writes_figures_as_the_surface_of_a_numeric_word(self) -> None:
        expected = (
            "#---------------------------- KTU 9.463 9\n"
            "300001\tpls\tpls\tpls . \n"
            "300002\t16\t16\t16\n"
            "300003\t\t\t \n"
        )
        typed = {300001: "lexical", 300002: "numeric", 300003: "gap"}
        self.assertEqual(self._numeric_export(typed), expected)
        # Before CUC 0.3.0 there is no word `type`; the sign layer decides.
        self.assertEqual(self._numeric_export(None), expected)

    def test_export_trusts_a_non_numeric_word_type(self) -> None:
        typed = {300001: "lexical", 300002: "logogram", 300003: "gap"}
        self.assertIn("300002\t\t\t16\n", self._numeric_export(typed))


if __name__ == "__main__":
    unittest.main()
