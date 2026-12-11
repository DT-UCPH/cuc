# cuc-morph

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.10695308.svg)](https://doi.org/10.5281/zenodo.10695308)
[![License: CC BY-NC 4.0](https://img.shields.io/badge/License-CC_BY--NC_4.0-lightgrey.svg)](https://creativecommons.org/licenses/by-nc/4.0/)

This is an experiment on semi-automatic morphological parsing/agent-assisted data labeling for Ugaritic cuneiform texts. It is still work in progress.

This work is based on [DT-UCPH/cuc](https://github.com/DT-UCPH/cuc), if you want to cite, please cite them.



## Local Lint Reports

This repository now generates morphology lint reports locally and commits them under `reports/`.

### One-time setup

1. Create Python 3.13 virtual environment: `UV_CACHE_DIR=.uv-cache uv venv --python 3.13 .venv`
2. Configure tracked Git hooks: `./scripts/install_git_hooks.sh`

### Pre-commit behavior

For staged `auto_parsing/**/*.json` files, the pre-commit hook lints both the
staged file and its `HEAD` version. It blocks only newly introduced `ERROR`
occurrences. The comparison deliberately ignores Text-Fabric token IDs and
line numbers, while retaining the surface, full diagnostic message, and number
of occurrences.

Generated files include:

- `reports/lint_report.txt`
- `reports/lint_summary.md`
- `reports/lint_stats.json`
- `reports/lint_history.json`
- `reports/lint_severity_trend.svg`
- `reports/lint_issue_types_trend.svg`
- `reports/lint_trends.md`

## Tablet Parsing Pipeline

Use the reusable pipeline from inside `agent/`. It auto-detects local DBs under `local_sources/`, exports raw source TSVs from the latest available `../tf/<version>/` into `agent/generated_sources/cuc_tablets_tsv/<version>/`, writes one JSON table per tablet to `../auto_parsing/<latest-version>/`, and refreshes reports under `agent/reports`:

- Dry-run target discovery: `UV_CACHE_DIR=.uv-cache uv run --python .venv/bin/python python scripts/run_tablet_parsing_pipeline.py --dry-run`
- Export raw tablet sources only: `UV_CACHE_DIR=.uv-cache uv run --python .venv/bin/python python scripts/export_text_fabric_tablet_sources.py`
- Parse only missing tablets (default): `UV_CACHE_DIR=.uv-cache uv run --python .venv/bin/python python scripts/run_tablet_parsing_pipeline.py`
- Parse specific tablets: `UV_CACHE_DIR=.uv-cache uv run --python .venv/bin/python python scripts/run_tablet_parsing_pipeline.py --files 'KTU 1.181' 'KTU 1.182'`
- Reprocess existing outputs too: `UV_CACHE_DIR=.uv-cache uv run --python .venv/bin/python python scripts/run_tablet_parsing_pipeline.py --include-existing`
- Tighten/relax step safety threshold: `python scripts/run_tablet_parsing_pipeline.py --max-step-change-ratio 0.20` or `python scripts/run_tablet_parsing_pipeline.py --allow-large-step-changes`

Pipeline stages are:

1. Export canonical raw TSV inputs from the latest available Text-Fabric release in `../tf/<version>/` into `generated_sources/cuc_tablets_tsv/<version>/` (or run `python scripts/export_text_fabric_tablet_sources.py` directly). These generated files keep the legacy `cuc_tablets_tsv` shape: token IDs plus `# ... KTU ...` line references. `word_languages.json` beside them lists the words that TF does not label Ugaritic; the annotation toolkit reads it.
2. Build first-pass analyses from DULAT (`scripts/bootstrap_tablet_labeling.py`): for each surface form, fill columns 3-6 from DULAT form matches; keep unresolved rows explicit as `DULAT: NOT FOUND`.
3. Re-rank and refine candidates with context (`scripts/refine_results_mentions.py`): combine direct form matches with conservative suffix splitting, then score using local context, reverse references (`dulat_reverse_refs`, `ktu_to_dulat`), and attestation/tablet-family signals.
4. Keep the best aligned options per token: up to 3 analysis/DULAT/POS/gloss options per row (or 1 when evidence is clearly stronger), while preserving meaningful human comments.
5. Run conservative normalization (`pipeline/instruction_refiner.py`): clean character/POS formatting, convert unresolved rows to `?` in cols 3-6, and add noun/adjective gender where DULAT gives a unique value.
6. Apply ordered linguistic heuristics with safeguards (`pipeline/tablet_parsing.py`): formula disambiguation, plural/suffix/feminine and weak-verb normalization, KTU1-specific pruning, controlled ambiguity expansion, onomastic/generic overrides, and schema formatting (first and last).
7. Regenerate lint reports in `reports/`.

The parser analyses every word as if it were Ugaritic, also words that TF labels Hurrian or Akkadian or leaves without a language. Each word in a table has its `language` and `writingSystem`. An analysis of a word that is not Ugaritic is only a proposal for the case that the label is wrong: the linter skips it, and CUC Reviewer shows it only once a reviewer changes the word to Ugaritic.

`tablet_json.py` defines the tables and reads them and the annotation files. Between bootstrap and publication the stages work on tab-separated rows in a temporary directory; a run that fails publishes nothing. Until December 2026 the tables were TSV files, and the reviewed tablets were in `reviewed/`. Both are in the git history up to commit `039e5370`.

Numbers written in figures (CUC ≥ 0.3.0 word `type=numeric`, e.g. `16`, `½`) are not Ugaritic words. The exporter takes their figures from the sign layer (their `g_cons` is empty), bootstrap gives them the one fixed row `id  16  16  (empty DULAT)  numeric  (empty gloss)`, and `run()` holds them out of stages 3–6 so no step reinterprets them or reads them as context; they return in place afterwards. They get no DULAT lexeme, no morphology and no language. The linter accepts exactly that row and rejects any other analysis of figures, or the `numeric` POS on a word (`numeric_tokens.py`).

## Reviewed Agreement Evaluation

Use `scripts/score_reviewed_morphology.py` to compare automatic parses against the reviewed tablets in `../annotations/`.

- From inside `agent/`: `./.venv/bin/python scripts/score_reviewed_morphology.py`
- From the repo root: `agent/.venv/bin/python agent/scripts/score_reviewed_morphology.py`
- Full JSON payload: add `--json`

Metric definitions and scoring behavior are documented in [docs/reviewed_morphology_metrics.md](docs/reviewed_morphology_metrics.md).

## GitHub Actions

GitHub Actions no longer runs the linter itself. It parses committed files under `reports/` and publishes the summary in the workflow UI.
