"""Reusable pipeline for parsing KTU tablets into JSON tables (``tablet_json``)."""

import json
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import scripts.bootstrap_tablet_labeling as bootstrap
import scripts.refine_results_mentions as refine
from annotations.lexemes import default_lexicon
from annotations.source import word_languages
from lint_reports.generator import LintReportGenerator
from held_token_rows import HeldTokenRow
from numeric_tokens import hold_out_numeric_rows, restore_numeric_rows
from pipeline.config.surface_option_allowlist import SURFACE_OPTION_PROPAGATION_ALLOWLIST
from pipeline.dulat_attestation_index import DulatAttestationIndex
from pipeline.dulat_attestation_translation_index import DulatAttestationTranslationIndex
from pipeline.formula_context_step_factory import build_spacy_formula_context_steps
from pipeline.instruction_refiner import InstructionRefiner
from pipeline.k_context_step_factory import build_spacy_k_context_steps
from pipeline.l_context_step_factory import build_spacy_l_context_steps
from pipeline.lexical_context_step_factory import (
    build_spacy_baal_context_steps,
    build_spacy_mlk_context_steps,
    build_spacy_ydk_context_steps,
)
from pipeline.morph_context_step_factory import build_spacy_morph_context_steps
from pipeline.offering_context_step_factory import build_spacy_offering_context_steps
from pipeline.quote_translation_step_factory import build_spacy_quote_translation_steps
from pipeline.steps.aleph_prefix import AlephPrefixFixer
from pipeline.steps.attestation_reference_disambiguator import AttestationReferenceDisambiguator
from pipeline.steps.attestation_sort import AttestationSortFixer
from pipeline.steps.attested_split_token_merge import AttestedSplitTokenMergeFixer
from pipeline.steps.baal_gloss import BaalGlossFixer
from pipeline.steps.base import RefinementStep
from pipeline.steps.deictic_functor_enclitic_m import DeicticFunctorEncliticMFixer
from pipeline.steps.dulat_enclitic_m import DulatEncliticMFixer
from pipeline.steps.dulat_gate import DulatMorphGate
from pipeline.steps.dulat_source_provenance import DulatSourceProvenanceAnnotator
from pipeline.steps.editorial_morphology_normalizer import EditorialMorphologyNormalizer
from pipeline.steps.feminine_t_singular_split import FeminineTSingularSplitFixer
from pipeline.steps.function_word_clitic_notation import FunctionWordCliticNotationFixer
from pipeline.steps.function_word_clitic_pruner import FunctionWordCliticPruner
from pipeline.steps.generic_parsing_override import GenericParsingOverrideFixer
from pipeline.steps.iii_aleph_case_fixer import IIIAlephCaseFixer
from pipeline.steps.known_ambiguities import KnownAmbiguityExpander
from pipeline.steps.ktu1_family_homonym_pruner import Ktu1FamilyHomonymPruner
from pipeline.steps.nominal_case_ending_yh import NominalCaseEndingYHFixer
from pipeline.steps.nominal_feature_completion import NominalFeatureCompletionFixer
from pipeline.steps.nominal_form_morph_pos import NominalFormMorphPosFixer
from pipeline.steps.noun_closure import NounPosClosureFixer
from pipeline.steps.onomastic_gloss import OnomasticGlossOverrideFixer
from pipeline.steps.plural_split import PluralSplitFixer
from pipeline.steps.plurale_tantum_m import PluraleTantumMFixer
from pipeline.steps.post_verb_variant_unwrapper import (
    PostVerbUnwrappedDuplicatePruner,
    PostVerbVariantReconstructionPruner,
    PostVerbVariantRowUnwrapper,
)
from pipeline.steps.prefixed_iii_aleph_verb import PrefixedIIIAlephVerbFixer
from pipeline.steps.pronoun_closure import PronounClosureFixer
from pipeline.steps.redirect_reconstruction_comment import RedirectReconstructionCommentFixer
from pipeline.steps.schema_formatter import TsvSchemaFormatter
from pipeline.steps.scribal_anticipation import ScribalAnticipationAnnotator
from pipeline.steps.suffix_fixer import SuffixCliticFixer
from pipeline.steps.suffix_paradigm_normalizer import SuffixParadigmNormalizer
from pipeline.steps.suffix_payload_collapse import SuffixPayloadCollapseFixer
from pipeline.steps.surface_option_propagation import SurfaceOptionPropagationFixer
from pipeline.steps.surface_reconstructability_fixer import SurfaceReconstructabilityFixer
from pipeline.steps.toponym_directional_h import ToponymDirectionalHFixer
from pipeline.steps.unresolvable_token_fallback import UnresolvableTokenFallback
from pipeline.steps.unwrapped_duplicate_pruner import UnwrappedDuplicatePruner
from pipeline.steps.variant_reconstruction_pruner import VariantReconstructionPruner
from pipeline.steps.variant_row_unwrapper import VariantRowUnwrapper
from pipeline.steps.verb_form_encoding_split import VerbFormEncodingSplitFixer
from pipeline.steps.verb_form_morph_pos import VerbFormMorphPosFixer
from pipeline.steps.verb_gt_infix import VerbGtInfixFixer
from pipeline.steps.verb_l_stem_gemination import VerbLStemGeminationFixer
from pipeline.steps.verb_mixed_stem_split import VerbMixedStemSplitFixer
from pipeline.steps.verb_n_stem_assimilation import VerbNStemAssimilationFixer
from pipeline.steps.verb_pos_stem import VerbPosStemFixer
from pipeline.steps.verb_pronominal_suffix_tail import VerbPronominalSuffixTailFixer
from pipeline.steps.verb_stem_suffix_marker import VerbStemSuffixMarkerFixer
from pipeline.steps.verbal_feature_completion import VerbalFeatureCompletionFixer
from pipeline.steps.weak_final_sc import WeakFinalSuffixConjugationFixer
from pipeline.steps.weak_verb import WeakVerbFixer
from pipeline.steps.ytb_messenger_readings import YtbMessengerReadingPruner
from project_paths import get_project_paths
from tablet_json import build_table, require_source_words, table_lines, tablet_name, write_table
from text_fabric.editorial_lookup import load_edited_reading_overrides


@dataclass(frozen=True)
class PipelineConfig:
    """Configuration for tablet parsing pipeline."""

    # The TF export to parse. The directory is named after its TF version.
    source_dir: Path
    out_dir: Path
    dulat_db: Path
    udb_db: Path
    include_existing: bool = False
    source_glob: str = "KTU *.tsv"
    max_step_change_ratio: float = 0.25
    allow_large_step_changes: bool = False
    refresh_reports: bool = True


class TabletParsingPipeline:
    """Runs bootstrap, refinement, and report regeneration for tablets."""

    def __init__(self, config: PipelineConfig) -> None:
        self.config = config
        # The steps refine rows in working files. Only a run that finishes
        # writes its tables to out_dir.
        self._working_files = tempfile.TemporaryDirectory(prefix="cuc-parsing-")
        self.work_dir = Path(self._working_files.name)
        self.instruction_refiner = InstructionRefiner(dulat_db=self.config.dulat_db)
        self.morph_gate = DulatMorphGate(self.config.dulat_db)
        self.attestation_index = DulatAttestationIndex.from_sqlite(self.config.dulat_db)
        self._pre_formula_context_steps: List[RefinementStep] = [
            TsvSchemaFormatter(),
            NounPosClosureFixer(),
        ]
        self._formula_context_steps: List[RefinementStep] = build_spacy_formula_context_steps()
        self._post_formula_context_steps: List[RefinementStep] = []
        self._pre_offering_context_steps: List[RefinementStep] = []
        self._offering_context_steps: List[RefinementStep] = build_spacy_offering_context_steps()
        self._post_offering_context_steps: List[RefinementStep] = []
        self._pre_baal_context_steps: List[RefinementStep] = [
            PluralSplitFixer(gate=self.morph_gate),
            PluraleTantumMFixer(gate=self.morph_gate),
            FeminineTSingularSplitFixer(gate=self.morph_gate),
            Ktu1FamilyHomonymPruner(dulat_db=self.config.dulat_db),
            SuffixCliticFixer(gate=self.morph_gate),
            ToponymDirectionalHFixer(gate=self.morph_gate),
            DeicticFunctorEncliticMFixer(
                gate=self.morph_gate,
                dulat_db=self.config.dulat_db,
            ),
            SuffixParadigmNormalizer(),
            WeakVerbFixer(),
            WeakFinalSuffixConjugationFixer(),
            AlephPrefixFixer(),
            PronounClosureFixer(),
            SurfaceOptionPropagationFixer(
                corpus_dir=self.work_dir,
                allowed_surfaces=SURFACE_OPTION_PROPAGATION_ALLOWLIST,
            ),
            AttestationSortFixer(index=self.attestation_index),
            KnownAmbiguityExpander(),
            OnomasticGlossOverrideFixer(attestation_index=self.attestation_index),
            IIIAlephCaseFixer(gate=self.morph_gate),
            NominalCaseEndingYHFixer(gate=self.morph_gate),
            NominalFormMorphPosFixer(gate=self.morph_gate),
            SurfaceReconstructabilityFixer(),
            FunctionWordCliticNotationFixer(),
            GenericParsingOverrideFixer(),
            SuffixPayloadCollapseFixer(),
            VariantRowUnwrapper(),
            RedirectReconstructionCommentFixer(),
            UnwrappedDuplicatePruner(),
            FunctionWordCliticPruner(),
            # Runs after the marker fixers so repairable rows are repaired
            # first; what still cannot reconstruct next to a healthy sibling
            # is a parser artifact (cross-token leakage like gh -> ytn[).
            VariantReconstructionPruner(),
            NominalFeatureCompletionFixer(dulat_db=self.config.dulat_db),
            AttestationReferenceDisambiguator(index=self.attestation_index),
            # Must precede the split-token merge: an annotated anticipation
            # fragment no longer carries 'DULAT: NOT FOUND', which keeps the
            # merge fixer from joining it with its neighbour.
            ScribalAnticipationAnnotator(),
            AttestedSplitTokenMergeFixer(
                dulat_db=self.config.dulat_db,
                udb_db=self.config.udb_db,
            ),
        ]
        self._baal_context_steps: List[RefinementStep] = build_spacy_baal_context_steps(
            attestation_index=self.attestation_index
        )
        self._post_baal_context_steps: List[RefinementStep] = []
        self._pre_mlk_context_steps: List[RefinementStep] = []
        self._mlk_context_steps: List[RefinementStep] = build_spacy_mlk_context_steps(
            attestation_index=self.attestation_index
        )
        self._post_mlk_context_steps: List[RefinementStep] = []
        self._pre_l_context_steps: List[RefinementStep] = []
        self._l_context_steps: List[RefinementStep] = build_spacy_l_context_steps(
            dulat_db=self.config.dulat_db
        )
        self._pre_k_context_steps: List[RefinementStep] = []
        self._k_context_steps: List[RefinementStep] = build_spacy_k_context_steps(
            dulat_db=self.config.dulat_db
        )
        self._post_k_context_steps: List[RefinementStep] = []
        self._pre_ydk_context_steps: List[RefinementStep] = []
        self._ydk_context_steps: List[RefinementStep] = build_spacy_ydk_context_steps()
        self._post_ydk_context_steps: List[RefinementStep] = [
            PrefixedIIIAlephVerbFixer(),
            VerbPosStemFixer(dulat_db=self.config.dulat_db),
            VerbFormMorphPosFixer(dulat_db=self.config.dulat_db),
            VerbMixedStemSplitFixer(dulat_db=self.config.dulat_db),
            VerbFormEncodingSplitFixer(),
            DulatEncliticMFixer(dulat_db=self.config.dulat_db, gate=self.morph_gate),
            VerbLStemGeminationFixer(),
            VerbStemSuffixMarkerFixer(),
            VerbPronominalSuffixTailFixer(dulat_db=self.config.dulat_db),
            VerbNStemAssimilationFixer(),
            PostVerbVariantRowUnwrapper(),
            PostVerbUnwrappedDuplicatePruner(),
            VerbGtInfixFixer(dulat_db=self.config.dulat_db),
            VerbalFeatureCompletionFixer(dulat_db=self.config.dulat_db),
            # Exact-form completion can distinguish suffix conjugations only
            # after the first generic marker pass. Re-run the idempotent stem
            # renderers against the completed POS payload.
            VerbStemSuffixMarkerFixer(),
            VerbNStemAssimilationFixer(),
            *build_spacy_morph_context_steps(),
            BaalGlossFixer(),
            *build_spacy_quote_translation_steps(dulat_db=self.config.dulat_db),
            # Late verbal completion can introduce a non-reconstructable
            # sibling after the first reconstruction-pruning pass.
            PostVerbVariantReconstructionPruner(),
            # Run after candidate expansion; preserve both sourced finite readings.
            YtbMessengerReadingPruner(),
            # Curated overrides are final readings, but the verb and POS steps
            # above rewrite them (ˤryt lost its D notation and person). Apply
            # them again and expand their variants.
            GenericParsingOverrideFixer(restore_rewritten_only=True),
            VariantRowUnwrapper(),
            UnwrappedDuplicatePruner(),
            # After every repair step has run, tokens that still cannot
            # reconstruct fall back to '?' with a DULAT candidate hint.
            EditorialMorphologyNormalizer(),
            # Only after the erased signs are removed can a variant (btk:
            # b(t(I)/t) shadow a sibling that keeps an erased sign as a suffix.
            VariantReconstructionPruner(),
            UnresolvableTokenFallback(),
            DulatSourceProvenanceAnnotator(dulat_db=self.config.dulat_db),
            # Keep schema pass last so any content-changing steps still end in
            # strict 7-column/quote-safe TSV for GitHub rendering.
            TsvSchemaFormatter(),
        ]
        self._refinement_steps: List[RefinementStep] = [
            *self._pre_formula_context_steps,
            *self._formula_context_steps,
            *self._post_formula_context_steps,
            *self._pre_offering_context_steps,
            *self._offering_context_steps,
            *self._post_offering_context_steps,
            *self._pre_baal_context_steps,
            *self._baal_context_steps,
            *self._post_baal_context_steps,
            *self._pre_mlk_context_steps,
            *self._mlk_context_steps,
            *self._post_mlk_context_steps,
            *self._pre_l_context_steps,
            *self._l_context_steps,
            *self._pre_k_context_steps,
            *self._k_context_steps,
            *self._post_k_context_steps,
            *self._pre_ydk_context_steps,
            *self._ydk_context_steps,
            *self._post_ydk_context_steps,
        ]

    @property
    def pre_formula_context_steps(self) -> Sequence[RefinementStep]:
        return tuple(self._pre_formula_context_steps)

    @property
    def formula_context_steps(self) -> Sequence[RefinementStep]:
        return tuple(self._formula_context_steps)

    @property
    def post_formula_context_steps(self) -> Sequence[RefinementStep]:
        return tuple(
            [
                *self._post_formula_context_steps,
                *self._pre_offering_context_steps,
                *self._offering_context_steps,
                *self._post_offering_context_steps,
                *self._pre_baal_context_steps,
                *self._baal_context_steps,
                *self._post_baal_context_steps,
                *self._pre_mlk_context_steps,
                *self._mlk_context_steps,
                *self._post_mlk_context_steps,
                *self._pre_l_context_steps,
                *self._l_context_steps,
                *self._pre_k_context_steps,
                *self._k_context_steps,
                *self._post_k_context_steps,
                *self._pre_ydk_context_steps,
                *self._ydk_context_steps,
                *self._post_ydk_context_steps,
            ]
        )

    @property
    def pre_offering_context_steps(self) -> Sequence[RefinementStep]:
        return tuple(
            [
                *self._pre_formula_context_steps,
                *self._formula_context_steps,
                *self._post_formula_context_steps,
            ]
        )

    @property
    def offering_context_steps(self) -> Sequence[RefinementStep]:
        return tuple(self._offering_context_steps)

    @property
    def pre_baal_context_steps(self) -> Sequence[RefinementStep]:
        return tuple(
            [
                *self._pre_formula_context_steps,
                *self._formula_context_steps,
                *self._post_formula_context_steps,
                *self._pre_offering_context_steps,
                *self._offering_context_steps,
                *self._post_offering_context_steps,
                *self._pre_baal_context_steps,
            ]
        )

    @property
    def post_offering_context_steps(self) -> Sequence[RefinementStep]:
        return tuple(
            [
                *self._post_offering_context_steps,
                *self._pre_baal_context_steps,
                *self._baal_context_steps,
                *self._post_baal_context_steps,
                *self._pre_l_context_steps,
                *self._l_context_steps,
                *self._pre_k_context_steps,
                *self._k_context_steps,
                *self._post_k_context_steps,
                *self._pre_ydk_context_steps,
                *self._ydk_context_steps,
                *self._post_ydk_context_steps,
            ]
        )

    @property
    def pre_l_context_steps(self) -> Sequence[RefinementStep]:
        return tuple(
            [
                *self._pre_formula_context_steps,
                *self._formula_context_steps,
                *self._post_formula_context_steps,
                *self._pre_offering_context_steps,
                *self._offering_context_steps,
                *self._post_offering_context_steps,
                *self._pre_baal_context_steps,
                *self._baal_context_steps,
                *self._post_baal_context_steps,
            ]
        )

    @property
    def baal_context_steps(self) -> Sequence[RefinementStep]:
        return tuple(self._baal_context_steps)

    @property
    def post_baal_context_steps(self) -> Sequence[RefinementStep]:
        return tuple(
            [
                *self._post_baal_context_steps,
                *self._pre_l_context_steps,
                *self._l_context_steps,
                *self._pre_k_context_steps,
                *self._k_context_steps,
                *self._post_k_context_steps,
            ]
        )

    @property
    def l_context_steps(self) -> Sequence[RefinementStep]:
        return tuple(self._l_context_steps)

    @property
    def post_l_context_steps(self) -> Sequence[RefinementStep]:
        return tuple(
            [
                *self._pre_k_context_steps,
                *self._k_context_steps,
                *self._post_k_context_steps,
                *self._pre_ydk_context_steps,
                *self._ydk_context_steps,
                *self._post_ydk_context_steps,
            ]
        )

    @property
    def pre_k_context_steps(self) -> Sequence[RefinementStep]:
        return tuple(self._pre_k_context_steps)

    @property
    def k_context_steps(self) -> Sequence[RefinementStep]:
        return tuple(self._k_context_steps)

    @property
    def post_k_context_steps(self) -> Sequence[RefinementStep]:
        return tuple(
            [
                *self._post_k_context_steps,
                *self._pre_ydk_context_steps,
                *self._ydk_context_steps,
                *self._post_ydk_context_steps,
            ]
        )

    @property
    def ydk_context_steps(self) -> Sequence[RefinementStep]:
        return tuple(self._ydk_context_steps)

    @property
    def post_ydk_context_steps(self) -> Sequence[RefinementStep]:
        return tuple(self._post_ydk_context_steps)

    def discover_source_files(self) -> List[Path]:
        return sorted(self.config.source_dir.glob(self.config.source_glob))

    def table_path(self, source: Path) -> Path:
        return self.config.out_dir / f"{source.stem}.json"

    def partition_targets_for_bootstrap(
        self, targets: Sequence[Path]
    ) -> tuple[List[Path], List[Path]]:
        """Split targets into files that need bootstrap and files to preserve."""
        needs_bootstrap: List[Path] = []
        preserved_existing: List[Path] = []
        for src in targets:
            if self.config.include_existing and self.table_path(src).exists():
                preserved_existing.append(src)
                continue
            needs_bootstrap.append(src)
        return needs_bootstrap, preserved_existing

    def select_targets(self, explicit_names: Optional[Sequence[str]] = None) -> List[Path]:
        source_files = self.discover_source_files()
        source_by_name = {item.stem: item for item in source_files}

        if explicit_names:
            names = sorted({tablet_name(name) for name in explicit_names if name and name.strip()})
            return [source_by_name[name] for name in names if name in source_by_name]

        if self.config.include_existing:
            return source_files

        return [item for item in source_files if not self.table_path(item).exists()]

    def bootstrap_targets(self, targets: Sequence[Path]) -> Dict[str, int]:
        forms_map = bootstrap.load_dulat_forms(self.config.dulat_db)
        written = 0
        for src in targets:
            dst = self.work_dir / src.name
            bootstrap.process_file(src, dst, forms_map)
            written += 1
        return {"bootstrap_written": written}

    def refine_targets(self, targets: Sequence[Path]) -> Dict[str, int]:
        _entries_by_id, forms_map, lemma_map, suffix_map, forms_morph = refine.load_entries(
            self.config.dulat_db
        )
        translation_index = DulatAttestationTranslationIndex.from_sqlite(self.config.dulat_db)
        reverse_mentions, entry_ref_count, entry_tablets, entry_family_count = (
            refine.load_reverse_mentions(
                self.config.dulat_db,
                self.config.udb_db,
            )
        )

        rows_total = 0
        changed_total = 0
        for src in targets:
            out_file = self.work_dir / src.name
            editorial_lookup_overrides = load_edited_reading_overrides(src)
            rows, changed = refine.refine_file(
                out_file,
                out_file,
                forms_map,
                lemma_map,
                suffix_map,
                forms_morph,
                reverse_mentions,
                entry_ref_count,
                entry_tablets,
                entry_family_count,
                direct_reference_index=self.attestation_index,
                translation_index=translation_index,
                editorial_lookup_overrides=editorial_lookup_overrides,
            )
            rows_total += rows
            changed_total += changed

        return {
            "refine_rows": rows_total,
            "refine_changed": changed_total,
        }

    def instruction_refine_targets(self, targets: Sequence[Path]) -> Dict[str, int]:
        target_out_files = [self.work_dir / src.name for src in targets]
        result = self.instruction_refiner.refine_files(target_out_files)
        return {
            "instruction_refine_files": result.files,
            "instruction_refine_rows": result.rows,
            "instruction_refine_changed": result.changed,
        }

    def hold_out_numeric_rows(self, targets: Sequence[Path]) -> Dict[Path, List[HeldTokenRow]]:
        """Take rows for tokens written in figures out of the target outputs.

        A number in figures is not a Ugaritic word, so no refinement step may
        reinterpret it or read it as linguistic context. It returns, in its
        canonical shape, through ``restore_numeric_rows``.
        """
        held: Dict[Path, List[HeldTokenRow]] = {}
        for src in targets:
            path = self.work_dir / src.name
            kept, rows = hold_out_numeric_rows(path.read_text(encoding="utf-8").splitlines())
            if rows:
                path.write_text("\n".join(kept) + "\n", encoding="utf-8")
                held[path] = rows
        return held

    @staticmethod
    def restore_numeric_rows(held: Dict[Path, List[HeldTokenRow]]) -> None:
        for path, rows in held.items():
            lines = path.read_text(encoding="utf-8").splitlines()
            path.write_text("\n".join(restore_numeric_rows(lines, rows)) + "\n", encoding="utf-8")

    def require_one_tf_version(self) -> None:
        """Word IDs differ between TF versions, so tables of two versions must not be mixed."""
        version, out_dir = self.config.source_dir.name, self.config.out_dir
        if re.fullmatch(r"\d+(\.\d+)+", out_dir.name) and out_dir.name != version:
            raise ValueError(f"The source is TF {version}, but the output directory is for {out_dir.name}: {out_dir}")
        tablets = {path.stem for path in self.config.source_dir.glob("*.tsv")}
        for path in sorted(out_dir.glob("KTU *.json")):
            found = json.loads(path.read_text(encoding="utf-8"))["tfVersion"]
            if found != version:
                raise ValueError(f"{path.name} in {out_dir} is for TF {found}, but the source is TF {version}")
            if path.stem not in tablets:
                raise ValueError(f"{path.name} in {out_dir} is for a tablet that TF {version} does not have. "
                                 "Regenerate into an empty directory.")

    def load_existing_tables(self) -> None:
        """Put the published tables in the working files: some steps read the whole corpus."""
        for path in self.config.out_dir.glob("KTU *.json"):
            rows = [row for row in table_lines(path) if row]
            (self.work_dir / f"{path.stem}.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")

    def publish(self, targets: Sequence[Path]) -> None:
        version = self.config.source_dir.name
        languages = word_languages(self.config.source_dir)
        if languages is None and (get_project_paths().tf_root_dir / version / "language.tf").is_file():
            raise ValueError(f"TF {version} labels the language of each word, but {self.config.source_dir} has no "
                             "word_languages.json. Export the TF source again.")
        tables = {}
        for src in targets:
            if languages is not None and src.stem not in languages:
                raise ValueError(f"The word languages of {self.config.source_dir} do not cover {src.name}.")
            tables[src] = build_table(
                (self.work_dir / src.name).read_text(encoding="utf-8").splitlines(),
                src.stem, version, None if languages is None else languages[src.stem], default_lexicon(),
            )
        for src, table in tables.items():
            require_source_words(table, src.read_text(encoding="utf-8"))
        tables = {self.table_path(src): table for src, table in tables.items()}
        # All tables are valid here, so a bad one leaves the published set as it was.
        for path, table in tables.items():
            write_table(path, table)

    def regenerate_reports(self) -> int:
        generator = LintReportGenerator(
            out_dir=self.config.out_dir,
            reports_dir=Path("reports"),
            dulat_db=self.config.dulat_db,
            udb_db=self.config.udb_db,
            linter_path=Path("linter") / "lint.py",
        )
        return generator.run()

    def apply_refinement_steps(self, targets: Sequence[Path]) -> Dict[str, int]:
        """Run all registered refinement steps on target output files."""
        target_out_files = [self.work_dir / src.name for src in targets]
        total_changed = 0
        step_details: Dict[str, int] = {}
        for step in self._refinement_steps:
            step_changed = 0
            step_rows = 0
            for path in target_out_files:
                result = step.refine_file(path)
                step_changed += result.rows_changed
                step_rows += result.rows_processed

            step_limit = getattr(step, "max_change_ratio", None)
            if step_limit is None:
                step_limit = self.config.max_step_change_ratio

            if (
                step_rows > 0
                and getattr(step, "enforce_change_ratio", True)
                and not self.config.allow_large_step_changes
                and (float(step_changed) / float(step_rows)) > step_limit
            ):
                ratio = float(step_changed) / float(step_rows)
                raise RuntimeError(
                    "Refinement safeguard tripped for step '%s': %d/%d rows changed (%.2f%%),"
                    " above max %.2f%%."
                    % (
                        step.name,
                        step_changed,
                        step_rows,
                        ratio * 100.0,
                        step_limit * 100.0,
                    )
                )
            step_details[f"step_{step.name}_changed"] = step_changed
            total_changed += step_changed
        step_details["refinement_steps_total_changed"] = total_changed
        return step_details

    def run(
        self, explicit_names: Optional[Sequence[str]] = None, dry_run: bool = False
    ) -> Dict[str, object]:
        self.require_one_tf_version()
        targets = self.select_targets(explicit_names=explicit_names)
        bootstrap_targets, preserved_targets = self.partition_targets_for_bootstrap(targets)
        summary: Dict[str, object] = {
            "targets": [path.name for path in targets],
            "target_count": len(targets),
            "bootstrap_target_count": len(bootstrap_targets),
            "preserved_target_count": len(preserved_targets),
            "dry_run": dry_run,
        }

        if dry_run or not targets:
            return summary

        self.load_existing_tables()
        if bootstrap_targets:
            summary.update(self.bootstrap_targets(bootstrap_targets))
        else:
            summary.update(
                {
                    "bootstrap_written": 0,
                }
            )

        held_numeric_rows = self.hold_out_numeric_rows(targets)
        summary["numeric_tokens_held_out"] = sum(len(rows) for rows in held_numeric_rows.values())
        # When include_existing is enabled, preserved outputs must still pass through
        # DULAT-backed refinement so stale rows (e.g., legacy gloss payloads) are
        # regenerated from authoritative lexical data.
        refine_targets = targets if self.config.include_existing else bootstrap_targets
        if refine_targets:
            summary.update(self.refine_targets(refine_targets))
        else:
            summary.update(
                {
                    "refine_rows": 0,
                    "refine_changed": 0,
                }
            )
        summary.update(self.instruction_refine_targets(targets))
        summary.update(self.apply_refinement_steps(targets))
        self.restore_numeric_rows(held_numeric_rows)
        self.publish(targets)
        if self.config.refresh_reports:
            summary["report_exit_code"] = self.regenerate_reports()

        return summary
