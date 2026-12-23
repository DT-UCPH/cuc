import json
from hashlib import sha256
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pipeline.tablet_parsing import PipelineConfig, TabletParsingPipeline
from tablet_json import build_table, table_lines, write_table


def write_rows(path: Path, rows: str) -> None:
    write_table(path, build_table(("# KTU 1.1 1\n" + rows).splitlines(), path.stem, "0.4.0", None))



def describe_languages(directory: Path, skipped: dict | None = None) -> None:
    """The exporter's word-language manifest for the tablet files of a test source."""
    (directory / "word_languages.json").write_text(json.dumps({
        path.name: {"sha256": sha256(path.read_bytes()).hexdigest(), "skipped": (skipped or {}).get(path.name, {})}
        for path in directory.glob("*.tsv")}), encoding="utf-8")

class TabletParsingPipelineTest(unittest.TestCase):
    def test_pipeline_uses_integrated_spacy_formula_context_step(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            src = root / "cuc_tablets_tsv" / "0.4.0"
            out = root / "out"
            src.mkdir(parents=True)
            out.mkdir(parents=True)

            config = PipelineConfig(
                source_dir=src,
                out_dir=out,
                dulat_db=root / "dulat.sqlite",
                udb_db=root / "udb.sqlite",
                include_existing=False,
            )
            pipeline = TabletParsingPipeline(config=config)

            self.assertEqual(
                [step.name for step in pipeline.formula_context_steps],
                ["spacy-formula-context"],
            )
            self.assertNotIn("formula-trigram", [step.name for step in pipeline._refinement_steps])
            self.assertNotIn("formula-bigram", [step.name for step in pipeline._refinement_steps])

    def test_overrides_and_reconstruction_pruning_follow_the_rewriting_steps(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            (root / "src").mkdir()
            (root / "out").mkdir()
            config = PipelineConfig(
                source_dir=root / "src",
                out_dir=root / "out",
                dulat_db=root / "dulat.sqlite",
                udb_db=root / "udb.sqlite",
                include_existing=False,
            )
            names = [step.name for step in TabletParsingPipeline(config=config)._refinement_steps]

            def last(name):
                return len(names) - 1 - names[::-1].index(name)

            # Curated overrides have the final word over verb and POS rewriting.
            self.assertGreater(last("generic-parsing-override"), last("verbal-feature-completion"))
            self.assertGreater(last("generic-parsing-override"), last("verb-stem-suffix-marker"))
            # Pruning sees analyses only after erased signs are removed.
            self.assertGreater(
                last("variant-reconstruction-pruner"), last("editorial-morphology-normalizer")
            )

    def test_pipeline_uses_integrated_spacy_offering_context_step(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            src = root / "cuc_tablets_tsv" / "0.4.0"
            out = root / "out"
            src.mkdir(parents=True)
            out.mkdir(parents=True)

            config = PipelineConfig(
                source_dir=src,
                out_dir=out,
                dulat_db=root / "dulat.sqlite",
                udb_db=root / "udb.sqlite",
                include_existing=False,
            )
            pipeline = TabletParsingPipeline(config=config)

            self.assertEqual(
                [step.name for step in pipeline.offering_context_steps],
                ["spacy-offering-context"],
            )
            self.assertNotIn(
                "offering-l-prep",
                [step.name for step in pipeline._refinement_steps],
            )

    def test_pipeline_uses_integrated_spacy_l_context_step(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            src = root / "cuc_tablets_tsv" / "0.4.0"
            out = root / "out"
            src.mkdir(parents=True)
            out.mkdir(parents=True)

            config = PipelineConfig(
                source_dir=src,
                out_dir=out,
                dulat_db=root / "dulat.sqlite",
                udb_db=root / "udb.sqlite",
                include_existing=False,
            )
            pipeline = TabletParsingPipeline(config=config)

            self.assertEqual([step.name for step in pipeline.l_context_steps], ["spacy-l-context"])
            self.assertNotIn(
                "l-negation-verb-context", [step.name for step in pipeline._refinement_steps]
            )

    def test_pipeline_uses_integrated_spacy_baal_and_ydk_context_steps(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            src = root / "cuc_tablets_tsv" / "0.4.0"
            out = root / "out"
            src.mkdir(parents=True)
            out.mkdir(parents=True)

            config = PipelineConfig(
                source_dir=src,
                out_dir=out,
                dulat_db=root / "dulat.sqlite",
                udb_db=root / "udb.sqlite",
                include_existing=False,
            )
            pipeline = TabletParsingPipeline(config=config)

            self.assertEqual(
                [step.name for step in pipeline.baal_context_steps],
                ["spacy-baal-context"],
            )
            self.assertEqual(
                [step.name for step in pipeline.ydk_context_steps],
                ["spacy-ydk-context"],
            )
            self.assertIn("spacy-morph-context", [step.name for step in pipeline._refinement_steps])
            self.assertNotIn(
                "ydk-context-disambiguator", [step.name for step in pipeline._refinement_steps]
            )
            self.assertNotIn(
                "baal-labourer-ktu1", [step.name for step in pipeline._refinement_steps]
            )
            self.assertIn(
                "nominal-feature-completion",
                [step.name for step in pipeline._refinement_steps],
            )
            self.assertIn(
                "verbal-feature-completion",
                [step.name for step in pipeline._refinement_steps],
            )

    def test_pipeline_uses_integrated_spacy_k_context_step(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            src = root / "cuc_tablets_tsv" / "0.4.0"
            out = root / "out"
            src.mkdir(parents=True)
            out.mkdir(parents=True)

            config = PipelineConfig(
                source_dir=src,
                out_dir=out,
                dulat_db=root / "dulat.sqlite",
                udb_db=root / "udb.sqlite",
                include_existing=False,
            )
            pipeline = TabletParsingPipeline(config=config)

            self.assertEqual([step.name for step in pipeline.k_context_steps], ["spacy-k-context"])
            self.assertNotIn(
                "k-functor-bigram-context",
                [step.name for step in pipeline._refinement_steps],
            )

    def test_default_glob_includes_ktu2_family(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            src = root / "cuc_tablets_tsv" / "0.4.0"
            out = root / "out"
            src.mkdir(parents=True)
            out.mkdir(parents=True)

            (src / "KTU 2.1.tsv").write_text("", encoding="utf-8")

            config = PipelineConfig(
                source_dir=src,
                out_dir=out,
                dulat_db=root / "dulat.sqlite",
                udb_db=root / "udb.sqlite",
                include_existing=False,
            )
            pipeline = TabletParsingPipeline(config=config)
            targets = pipeline.select_targets()

            self.assertEqual([p.name for p in targets], ["KTU 2.1.tsv"])

    def test_select_targets_missing_only(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            src = root / "cuc_tablets_tsv" / "0.4.0"
            out = root / "out"
            src.mkdir(parents=True)
            out.mkdir(parents=True)

            (src / "KTU 1.1.tsv").write_text("", encoding="utf-8")
            (src / "KTU 1.2.tsv").write_text("", encoding="utf-8")
            (src / "KTU 1.3.tsv").write_text("", encoding="utf-8")
            (out / "KTU 1.1.json").write_text("", encoding="utf-8")

            config = PipelineConfig(
                source_dir=src,
                out_dir=out,
                dulat_db=root / "dulat.sqlite",
                udb_db=root / "udb.sqlite",
                include_existing=False,
            )
            pipeline = TabletParsingPipeline(config=config)
            targets = pipeline.select_targets()

            self.assertEqual([p.name for p in targets], ["KTU 1.2.tsv", "KTU 1.3.tsv"])

    def test_select_targets_explicit(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            src = root / "cuc_tablets_tsv" / "0.4.0"
            out = root / "out"
            src.mkdir(parents=True)
            out.mkdir(parents=True)

            (src / "KTU 1.170.tsv").write_text("", encoding="utf-8")
            (src / "KTU 1.171.tsv").write_text("", encoding="utf-8")

            config = PipelineConfig(
                source_dir=src,
                out_dir=out,
                dulat_db=root / "dulat.sqlite",
                udb_db=root / "udb.sqlite",
                include_existing=False,
            )
            pipeline = TabletParsingPipeline(config=config)
            targets = pipeline.select_targets(explicit_names=["KTU 1.171.tsv", "KTU 1.170"])

            self.assertEqual([p.name for p in targets], ["KTU 1.170.tsv", "KTU 1.171.tsv"])

    def test_run_dry_run_returns_summary(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            src = root / "cuc_tablets_tsv" / "0.4.0"
            out = root / "out"
            src.mkdir(parents=True)
            out.mkdir(parents=True)
            (src / "KTU 1.180.tsv").write_text("", encoding="utf-8")

            config = PipelineConfig(
                source_dir=src,
                out_dir=out,
                dulat_db=root / "dulat.sqlite",
                udb_db=root / "udb.sqlite",
                include_existing=False,
            )
            pipeline = TabletParsingPipeline(config=config)
            result = pipeline.run(dry_run=True)

            self.assertEqual(result["targets"], ["KTU 1.180.tsv"])
            self.assertEqual(result["target_count"], 1)
            self.assertEqual(result["bootstrap_target_count"], 1)
            self.assertEqual(result["preserved_target_count"], 0)
            self.assertTrue(result["dry_run"])

    def test_partition_targets_for_bootstrap_preserves_existing_outputs(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            src = root / "cuc_tablets_tsv" / "0.4.0"
            out = root / "out"
            src.mkdir(parents=True)
            out.mkdir(parents=True)

            (src / "KTU 1.1.tsv").write_text("", encoding="utf-8")
            (src / "KTU 1.2.tsv").write_text("", encoding="utf-8")
            (out / "KTU 1.1.json").write_text("", encoding="utf-8")

            config = PipelineConfig(
                source_dir=src,
                out_dir=out,
                dulat_db=root / "dulat.sqlite",
                udb_db=root / "udb.sqlite",
                include_existing=True,
            )
            pipeline = TabletParsingPipeline(config=config)
            targets = pipeline.select_targets()
            bootstrap_targets, preserved_targets = pipeline.partition_targets_for_bootstrap(targets)

            self.assertEqual([p.name for p in targets], ["KTU 1.1.tsv", "KTU 1.2.tsv"])
            self.assertEqual([p.name for p in bootstrap_targets], ["KTU 1.2.tsv"])
            self.assertEqual([p.name for p in preserved_targets], ["KTU 1.1.tsv"])

    def test_run_include_existing_applies_instruction_refinement(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            src = root / "cuc_tablets_tsv" / "0.4.0"
            out = root / "out"
            src.mkdir(parents=True)
            out.mkdir(parents=True)

            (src / "KTU 1.1.tsv").write_text("# KTU 1.1 1\n1\thwt\thwt\thwt\n", encoding="utf-8")
            describe_languages(src)
            write_rows(out / "KTU 1.1.json", "1\thwt\thwt(I)/\thwt (I)\tn.\tword\t\n")

            config = PipelineConfig(
                source_dir=src,
                out_dir=out,
                dulat_db=root / "missing.sqlite",
                udb_db=root / "missing.sqlite",
                include_existing=True,
            )
            pipeline = TabletParsingPipeline(config=config)
            with (
                patch.object(
                    pipeline,
                    "refine_targets",
                    return_value={"refine_rows": 0, "refine_changed": 0},
                ),
                patch.object(
                    pipeline,
                    "instruction_refine_targets",
                    return_value={
                        "instruction_refine_files": 1,
                        "instruction_refine_rows": 1,
                        "instruction_refine_changed": 1,
                    },
                ) as mock_instruction_refine,
                patch.object(
                    pipeline,
                    "apply_refinement_steps",
                    return_value={"refinement_steps_total_changed": 0},
                ),
                patch.object(
                    pipeline,
                    "regenerate_reports",
                    return_value=0,
                ),
            ):
                result = pipeline.run(dry_run=False)

            mock_instruction_refine.assert_called_once()
            self.assertEqual(result["instruction_refine_files"], 1)
            self.assertEqual(result["instruction_refine_rows"], 1)
            self.assertEqual(result["instruction_refine_changed"], 1)

    def test_run_include_existing_runs_refine_targets_for_preserved_outputs(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            src = root / "cuc_tablets_tsv" / "0.4.0"
            out = root / "out"
            src.mkdir(parents=True)
            out.mkdir(parents=True)

            (src / "KTU 1.1.tsv").write_text("# KTU 1.1 1\n1\tyˤšr\tyˤšr\tyˤšr\n", encoding="utf-8")
            describe_languages(src)
            write_rows(
                out / "KTU 1.1.json",
                "1\tyˤšr\t!y!ˤšr[:d\t/ʕ-š-r/\tvb D prefc.\tlegacy gloss\t\n",
            )

            config = PipelineConfig(
                source_dir=src,
                out_dir=out,
                dulat_db=root / "missing.sqlite",
                udb_db=root / "missing.sqlite",
                include_existing=True,
            )
            pipeline = TabletParsingPipeline(config=config)
            with (
                patch.object(
                    pipeline,
                    "refine_targets",
                    return_value={"refine_rows": 1, "refine_changed": 1},
                ) as mock_refine,
                patch.object(
                    pipeline,
                    "instruction_refine_targets",
                    return_value={
                        "instruction_refine_files": 1,
                        "instruction_refine_rows": 1,
                        "instruction_refine_changed": 0,
                    },
                ),
                patch.object(
                    pipeline,
                    "apply_refinement_steps",
                    return_value={"refinement_steps_total_changed": 0},
                ),
                patch.object(
                    pipeline,
                    "regenerate_reports",
                    return_value=0,
                ),
            ):
                result = pipeline.run(dry_run=False)

            mock_refine.assert_called_once()
            called_targets = mock_refine.call_args.args[0]
            self.assertEqual([path.name for path in called_targets], ["KTU 1.1.tsv"])
            self.assertEqual(result["refine_rows"], 1)
            self.assertEqual(result["refine_changed"], 1)

    def test_refine_targets_passes_direct_attestation_index(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            src = root / "cuc_tablets_tsv" / "0.4.0"
            out = root / "out"
            src.mkdir(parents=True)
            out.mkdir(parents=True)

            target = src / "KTU 1.5.tsv"
            target.write_text("", encoding="utf-8")

            config = PipelineConfig(
                source_dir=src,
                out_dir=out,
                dulat_db=root / "missing.sqlite",
                udb_db=root / "missing.sqlite",
                include_existing=True,
            )
            pipeline = TabletParsingPipeline(config=config)

            with (
                patch(
                    "pipeline.tablet_parsing.refine.load_entries",
                    return_value=({}, {}, {}, {}, {}),
                ),
                patch(
                    "pipeline.tablet_parsing.DulatAttestationTranslationIndex.from_sqlite",
                    return_value=object(),
                ) as mock_translation_index,
                patch(
                    "pipeline.tablet_parsing.refine.load_reverse_mentions",
                    return_value=({}, {}, {}, {}),
                ),
                patch(
                    "pipeline.tablet_parsing.refine.refine_file",
                    return_value=(1, 1),
                ) as mock_refine_file,
            ):
                result = pipeline.refine_targets([target])

            self.assertEqual(result["refine_rows"], 1)
            self.assertEqual(result["refine_changed"], 1)
            self.assertIs(
                mock_refine_file.call_args.kwargs["direct_reference_index"],
                pipeline.attestation_index,
            )
            self.assertIs(
                mock_refine_file.call_args.kwargs["translation_index"],
                mock_translation_index.return_value,
            )

    def test_suffix_payload_collapse_runs_after_known_ambiguities(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            src = root / "cuc_tablets_tsv" / "0.4.0"
            out = root / "out"
            src.mkdir(parents=True)
            out.mkdir(parents=True)

            config = PipelineConfig(
                source_dir=src,
                out_dir=out,
                dulat_db=root / "dulat.sqlite",
                udb_db=root / "udb.sqlite",
                include_existing=False,
            )
            pipeline = TabletParsingPipeline(config=config)
            names = [step.name for step in pipeline._refinement_steps]

            self.assertLess(
                names.index("tsv-schema"),
                names.index("noun-pos-closure"),
            )
            self.assertLess(
                names.index("noun-pos-closure"),
                names.index("spacy-formula-context"),
            )
            self.assertLess(
                names.index("spacy-formula-context"),
                names.index("spacy-offering-context"),
            )
            self.assertLess(
                names.index("spacy-offering-context"),
                names.index("spacy-baal-context"),
            )
            self.assertLess(
                names.index("spacy-baal-context"),
                names.index("spacy-l-context"),
            )
            self.assertLess(
                names.index("known-ambiguity-expander"),
                names.index("suffix-payload-collapse"),
            )
            self.assertLess(
                names.index("unwrapped-duplicate-pruner"),
                names.index("attestation-reference-disambiguator"),
            )
            self.assertLess(
                names.index("attestation-reference-disambiguator"),
                names.index("spacy-l-context"),
            )
            self.assertLess(
                names.index("spacy-l-context"),
                names.index("spacy-k-context"),
            )
            self.assertLess(
                names.index("spacy-k-context"),
                names.index("spacy-ydk-context"),
            )
            self.assertLess(
                names.index("spacy-ydk-context"),
                names.index("prefixed-iii-aleph-verb"),
            )
            self.assertLess(
                names.index("prefixed-iii-aleph-verb"),
                names.index("verb-pos-stem"),
            )
            self.assertLess(
                names.index("verb-pos-stem"),
                names.index("verb-form-morph-pos"),
            )
            self.assertLess(
                names.index("verb-form-morph-pos"),
                names.index("verb-mixed-stem-split"),
            )
            self.assertLess(
                names.index("verb-mixed-stem-split"),
                names.index("verb-form-encoding-split"),
            )
            self.assertLess(
                names.index("verb-form-encoding-split"),
                names.index("verb-l-stem-gemination"),
            )
            self.assertLess(
                names.index("verb-l-stem-gemination"),
                names.index("verb-stem-suffix-marker"),
            )
            self.assertLess(
                names.index("verb-stem-suffix-marker"),
                names.index("verb-pronominal-suffix-tail"),
            )
            self.assertLess(
                names.index("verb-pronominal-suffix-tail"),
                names.index("verb-n-stem-assimilation"),
            )
            self.assertLess(
                names.index("verb-n-stem-assimilation"),
                names.index("variant-row-unwrapper-post-verb"),
            )
            self.assertLess(
                names.index("variant-row-unwrapper-post-verb"),
                names.index("unwrapped-duplicate-pruner-post-verb"),
            )
            final_schema_index = len(names) - 1 - names[::-1].index("tsv-schema")
            self.assertLess(
                names.index("unwrapped-duplicate-pruner-post-verb"),
                final_schema_index,
            )

    def test_pipeline_includes_attested_split_token_merge_step(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            src = root / "cuc_tablets_tsv" / "0.4.0"
            out = root / "out"
            src.mkdir(parents=True)
            out.mkdir(parents=True)

            config = PipelineConfig(
                source_dir=src,
                out_dir=out,
                dulat_db=root / "dulat.sqlite",
                udb_db=root / "udb.sqlite",
                include_existing=False,
            )
            pipeline = TabletParsingPipeline(config=config)
            names = [step.name for step in pipeline._refinement_steps]

            self.assertIn("attested-split-token-merge", names)
            self.assertLess(
                names.index("attestation-reference-disambiguator"),
                names.index("attested-split-token-merge"),
            )
            self.assertLess(
                names.index("attested-split-token-merge"),
                names.index("spacy-l-context"),
            )

    # Synthetic tablet: a personal name followed by a number in figures, the
    # shape of KTU 9.463 `pls . 7` in CUC 0.3.0 (tf/0.2.8 has no figures).
    NUMERIC_TABLET = (
        "#---------------------------- KTU 9.1 1\n"
        "10\tpls\tpls/\tpls\tPN\tpls\t\n"
        "11\t7\t?\t?\t?\t?\t\n"
        "#---------------------------- KTU 9.1 2\n"
        "12\tbn\tbn(I)/\tbn (I)\tn. m.\tson\t\n"
    )

    def _numeric_pipeline(self, root: Path) -> TabletParsingPipeline:
        src = root / "cuc_tablets_tsv" / "0.4.0"
        out = root / "out"
        src.mkdir(parents=True)
        out.mkdir(parents=True)
        (src / "KTU 9.1.tsv").write_text(
            "#---------------------------- KTU 9.1 1\n10\tpls\tpls\tpls\n11\t7\t7\t7\n"
            "#---------------------------- KTU 9.1 2\n12\tbn\tbn\tbn\n", encoding="utf-8")
        describe_languages(src)
        write_table(
            out / "KTU 9.1.json",
            build_table(self.NUMERIC_TABLET.splitlines(), "KTU 9.1", "0.4.0", None),
        )
        return TabletParsingPipeline(
            config=PipelineConfig(
                source_dir=src,
                out_dir=out,
                dulat_db=root / "missing.sqlite",
                udb_db=root / "missing.sqlite",
                include_existing=True,
                refresh_reports=False,
            )
        )

    def test_run_keeps_numeric_tokens_out_of_every_refinement_stage(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            pipeline = self._numeric_pipeline(root)
            work_file = pipeline.work_dir / "KTU 9.1.tsv"
            seen_by_stage = {}

            def stage(name, summary):
                def run_stage(targets):
                    text = work_file.read_text(encoding="utf-8")
                    seen_by_stage[name] = text
                    # Refinement respells separators; numeric rows must still find their line.
                    work_file.write_text(
                        text.replace("# ", "#---------------------------- "), encoding="utf-8"
                    )
                    return summary

                return run_stage

            with (
                patch.object(
                    pipeline, "refine_targets", side_effect=stage("refine", {"refine_rows": 0})
                ),
                patch.object(
                    pipeline,
                    "instruction_refine_targets",
                    side_effect=stage("instruction", {"instruction_refine_rows": 0}),
                ),
                patch.object(
                    pipeline,
                    "apply_refinement_steps",
                    side_effect=stage("steps", {"refinement_steps_total_changed": 0}),
                ),
            ):
                summary = pipeline.run(dry_run=False)

            self.assertEqual(summary["numeric_tokens_held_out"], 1)
            for name, text in seen_by_stage.items():
                with self.subTest(stage=name):
                    self.assertNotIn("11\t7", text)
            self.assertEqual(
                "".join(f"{row}\n" for row in table_lines(root / "out" / "KTU 9.1.json")[1:] if row),
                "# KTU 9.1 1\n"
                "10\tpls\tpls/\tpls\tPN\tpls\t\n"
                "11\t7\t7\t\tnumeric\t\t\n"
                "# KTU 9.1 2\n"
                "12\tbn\tbn(I)/\tbn (I)\tn. m.\tson\t\n",
            )

    def test_a_stage_that_fails_leaves_the_published_table_alone(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            pipeline = self._numeric_pipeline(root)
            published = (root / "out" / "KTU 9.1.json").read_bytes()
            with (
                patch.object(pipeline, "refine_targets", return_value={}),
                patch.object(pipeline, "instruction_refine_targets", return_value={}),
                patch.object(
                    pipeline, "apply_refinement_steps", side_effect=RuntimeError("safeguard")
                ),
            ):
                with self.assertRaises(RuntimeError):
                    pipeline.run(dry_run=False)

            self.assertEqual((root / "out" / "KTU 9.1.json").read_bytes(), published)

    def test_an_invalid_table_keeps_the_other_tables_from_being_published(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            pipeline = self._numeric_pipeline(root)
            published = (root / "out" / "KTU 9.1.json").read_bytes()
            row = "10\tpls\tnew/\tpls\tPN\tpls\t"
            source = pipeline.config.source_dir
            (source / "KTU 9.2.tsv").write_text("# KTU 9.2 1\n10\tpls\tpls\tpls\n", encoding="utf-8")
            describe_languages(source)
            pipeline.work_dir.mkdir(parents=True, exist_ok=True)
            (pipeline.work_dir / "KTU 9.1.tsv").write_text(f"# KTU 9.1 1\n{row}\n", encoding="utf-8")
            (pipeline.work_dir / "KTU 9.2.tsv").write_text(f"# KTU 9.2 1\n{row}\textra\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "KTU 9.2: expected 7 fields"):
                pipeline.publish([pipeline.config.source_dir / f"KTU 9.{n}.tsv" for n in (1, 2)])
            self.assertEqual((root / "out" / "KTU 9.1.json").read_bytes(), published)

    def test_a_table_that_lost_a_word_is_not_published(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            pipeline = self._numeric_pipeline(root)
            published = (root / "out" / "KTU 9.1.json").read_bytes()
            pipeline.work_dir.mkdir(parents=True, exist_ok=True)
            (pipeline.work_dir / "KTU 9.1.tsv").write_text(
                "# KTU 9.1 1\n10\tpls\tpls/\tpls\tPN\tpls\t\n# KTU 9.1 2\n12\tbn\tbn(I)/\tbn (I)\tn. m.\tson\t\n",
                encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "KTU 9.1: the table's word 2 is .*12.*but TF has .*11"):
                pipeline.publish([pipeline.config.source_dir / "KTU 9.1.tsv"])
            self.assertEqual((root / "out" / "KTU 9.1.json").read_bytes(), published)

    def test_a_language_manifest_of_an_earlier_export_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            pipeline = self._numeric_pipeline(root)
            source = pipeline.config.source_dir / "KTU 9.1.tsv"
            source.write_text(source.read_text(encoding="utf-8") + "13\tmlk\tmlk\tmlk\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "does not describe KTU 9.1.tsv"):
                pipeline.publish([source])

    def test_a_tf_version_with_word_languages_needs_the_manifest(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            pipeline = self._numeric_pipeline(root)
            (pipeline.config.source_dir / "word_languages.json").unlink()
            with self.assertRaisesRegex(ValueError, "no word_languages.json"):
                pipeline.publish([pipeline.config.source_dir / "KTU 9.1.tsv"])

    def test_a_kept_table_of_a_tablet_tf_no_longer_has_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            pipeline = self._numeric_pipeline(root)
            write_rows(root / "out" / "KTU 1.1.json", "1\thwt\thwt(I)/\thwt (I)\tn.\tword\t\n")
            with self.assertRaisesRegex(ValueError, "KTU 1.1.json .* tablet that TF 0.4.0 does not have"):
                pipeline.require_one_tf_version()


if __name__ == "__main__":
    unittest.main()
