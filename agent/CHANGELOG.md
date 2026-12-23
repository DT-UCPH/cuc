## 2026-12-20

- The lexicon has the Hurrian words of the alphabetic texts: 192 lexemes from
  Th. Richter's glossary (pp. 512–544), each linked to its article and page. Its
  articles on Ugaritic words and loanwords are linked to 137 Ugaritic lexemes,
  2 of them new. 16 articles that name no word, such as misreadings, are listed
  in `lexicon/unlinked-entries.json`. The glosses are preliminary (`decided:
  auto`); 38 words are unexplained in the glossary.
- `python -m agent.lexicon add-words` adds the words of a dictionary to the
  lexicon.

## 2026-12-17

- A field is empty when nothing is known; `?` is no longer a value in
  `annotations/` and `auto_parsing/0.4.0`. `lexemes` says why a word has no
  lexeme: `unidentified`, `not-found` or `ambiguous`. The annotations were
  converted with `python -m agent.annotations upgrade` and the tables were
  regenerated; nothing else in them changed. The linter's rows still show `?`.
- An editor can save the lexemes that a reviewer chose, without DULAT labels.
- `python -m agent.annotations lexemes` lists what is left on each tablet.

## 2026-12-16

- Annotation files have schema version 3. Each alternative names lexemes of
  `lexicon/` in `lexemes`, in place of `dulat`, `glos` and `richter`. All files in
  `annotations/` were converted with `python -m agent.annotations upgrade`. The
  DULAT labels that the linter and the editor show are unchanged.
- The parser writes `lexemes` for Ugaritic words. `auto_parsing/0.4.0` was
  regenerated; nothing else in it changed. Tables of older TF versions do not
  have the field.
- `python -m agent.annotations lexemes` lists the analyses whose lexeme a person
  has to decide.

## 2026-12-11

- The automatic tables are JSON (`auto_parsing/<TF version>/KTU *.json`). Each
  word has its `language` and `writingSystem` beside its alternatives. The
  analyses of all four versions are unchanged.
- The linter, the pre-commit hook, the reports and the audit scripts read these
  tables and `annotations/KTU *.json`. The reviewed TSV files, their TSV export
  and the scripts that wrote them are gone.
- The linter applies the Ugaritic rules only to words whose `language` is
  `ugaritic`, and in annotation files only to alternatives whose `language` is
  `ugaritic`.
- Annotation files have schema version 2. Each alternative has a list of
  `comments`, each with its own author, in place of `comment` and `reviewNotes`.
  All files in `annotations/` were converted with `python -m agent.annotations
  upgrade`. Their texts and lint results are unchanged.
- In annotation files each alternative has its own `language` and
  `writingSystem`, so the analyses of one word can read it in different
  languages. `upgrade` moves the fields of an annotation to its alternatives.
- The language of a word is recorded only in its `language` field. The editing
  code no longer looks for "No Ugaritic analysis (...)." comments.
- `language` also accepts `sumerian`, `hittite` and `egyptian`, and
  `writingSystem` accepts `alphabetic-short` and `hieroglyphic`.
- The parser stops if the output directory belongs to another TF version than
  the source. A table is replaced as a whole, never left half written.
- The release test checks how many words of each language have an analysis.

## 2026-08-13

- Added the source-backed KTU 2.18:5 Š-stem analysis of `yššil`
  (/š-ʔ-l/, Tropper §§74.622.1, 74.622.3) and the DULAT/Burns divine-name
  classification of `šḥr` to the parser's reviewed override sources.
- Expanded DULAT's initial-consonant alternation notation during lemma lookup,
  so an entry such as `s:śkn (I)` is indexed under both `skn` and `śkn`.
  This lets the ordinary surface-faithful analysis `skn(I)/` resolve to the
  attested “prefect” homonym instead of falling back to unrelated `skn`
  homonyms.
- Made generic parsing overrides exact-surface-and-analysis scoped for DULAT
  stem-inventory discrepancies, matching the existing reconstruction override
  behavior. This preserves source-backed alternatives such as Tropper's D and
  Dpass readings of KTU 2.16:12 `twḥln` without hiding related, unlisted stem
  errors.
- Added focused regressions proving that an exact override is informational
  while a second analysis of the same surface remains an error unless it is
  independently listed.
- Extended that exact-pair scope to DULAT comment/analysis discrepancies, so
  documented grammatical segmentations (`hnn~y`, `ṯmn~y`) do not broadly
  whitelist other analyses of the same lexeme.
- Personal-pronoun person/gender/number enrichment now normalizes to DULAT's
  coarse `pers. pn.` head during POS validation, while remaining present in
  the reviewed feature bundle.

## 2026-08-05

- The linter now reports an analysis whose lexical skeleton contradicts the
  DULAT entry declared in column 4. Both columns could be individually valid
  while naming different entries, so neither the DULAT lookup nor the surface
  reconstruction noticed: `!y!mṣḫ[` resolves to the real entry `mṣḫ` while its
  own column 4 declares `/m-ṣ-ḥ/`, and the row linted clean.
- Restricted to skeletons of equal length, because a shorter or longer analysis
  base is normally correct — DULAT lemmatises plurale tantum whole (`ddy`
  against declared `ddym`), keeps deverbal nouns as their own entries (`nṣṣ`
  against `mšṣṣ`), and carries both biconsonantal and triconsonantal roots for
  one verb (`bn` against `/b-n-y/`). Aleph and ayin spellings are folded so
  `sʔd` against `sỉd` does not read as a radical difference.
- Measured before landing: 46 occurrences over `reviewed/` without the length
  restriction, 1 with it (`ištmdh`, an unmarked Gt sibilant assimilation against
  declared `/ṣ-m-d/`); 28 over `auto_parsing/0.2.8/KTU 1.*`, where the parser
  writes `ṯt`, `ṣat` and `im` bare against declared `ṯn (I)`, `/y-ṣ-ʔ/` and
  `hm (II)` — reviewed data marks the same words `ṯ(n(t(II)/t` and
  `!!(yṣ(ʔ&a[(t/t`.
- Added regressions in:
  - `tests/test_linter_lexeme_radical_mismatch.py`
- Verified with:
  - `./.venv/bin/python -m unittest discover -s tests -t tests` (983 tests)

## 2026-07-22

- Operationalized Notarius, Chapter 6 on the Gt-stem as the project skill
  `parse-ugaritic-gt-stems`, including a conservative TSV audit and an
  evidence guide that separates explicit morphology from semantic typology.
- Extended verbal candidate generation for secure Gt patterns with elided
  root-initial `/n/` or `/h/`, I-aleph vowel spellings, and the Gt 1cs `i-`
  preformative; firm `vb Gt` POS labels now require the written `]t]` marker,
  while `Gt?` remains exempt.
- Corrected six reviewed Gt analyses (`yitmr`, `its`, `ttpl`, and three
  `/h-l-k/` forms) without promoting the debated assimilated `yṯṯbn` reading.
- Regenerated the 12 firm Gt rows missing `]t]` in automatic parsing 0.2.8;
  the scoped pass removes 12 lint errors without changing unrelated rows.

- Added sign-span-aware lexical lookup for safely interpreted KTU editorial
  notation. Content inside `[[...]]` and `{...}` can now be removed for DULAT
  candidate lookup after the full sign span is validated against the normalized
  physical surface; rendering still uses that physical surface and therefore
  marks excluded signs with `&` (for example `g[[m]]pn` -> `g&mpn(III)/`).
- Missing `<...>` and restored `[...]` signs remain part of the normalized
  reading. Parenthetical remarks, internal dividers, mismatching sign spans,
  and empty or one-letter corrected forms do not create automatic aliases.
- Added DULAT-gated suffix N-stem realization for restored initial nun and
  final aleph vocalization: `<n>ḫtu` now parses end to end as
  `]n]ḫt(ʔ[&u`, `vb N suffc. 3 m. sg.`.
- The direct-attestation index now unions exact references from
  `dulat_reverse_refs` with the narrower `attestations` table, allowing a
  corrected editorial lookup to retain all homonyms and then prune by exact
  textual evidence (for example `KTU 1.5 I:12` selects `gpn (III)`).

- Corrected suffix-conjugation N-stem encoding when the formative nun coincides
  with root-initial `/n/`: the written nun is now marked as `]n]` and the
  lexical radical as reconstructed `(n` (for example `/n-š-y/` `nšt` is
  `]n](nš(y[t`).
- Extended verbal candidate generation and the N-stem normalization step to
  emit this encoding, and taught the linter that `]n]` satisfies the explicit
  non-G stem-marker requirement.

## 2026-03-11

- Reference-specific DULAT sense definitions are now used for non-verbal entries during TSV rendering, not only for verbs.
- This means rows resolved by direct DULAT citations now take the attested sense gloss when available, e.g. `mt (III)` at `KTU 1.17 I:18` renders `hero` instead of the entry-default `man`.
- Fixed a pipeline wiring bug in `pipeline/tablet_parsing.py`: the main refinement stage now passes `DulatAttestationTranslationIndex` into `refine.refine_file(...)`, so the reference-specific sense logic is actually active in normal tablet runs.
- Added regressions in:
  - `tests/test_refine_results_mentions.py`
  - `tests/test_tablet_parsing_pipeline.py`
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_refine_results_mentions tests.test_tablet_parsing_pipeline`
  - `uv run ruff check pipeline/tablet_parsing.py scripts/refine_results_mentions.py tests/test_refine_results_mentions.py tests/test_tablet_parsing_pipeline.py`
  - focused rerun for `KTU 1.17.tsv`

- Stopped `l` and `k` quote-translation tie-breakers from appending indirect `DULAT quote ...` notes after an earlier step had already collapsed the token to a single candidate via a direct DULAT reference.
- `l` and `k` now use quote evidence only while real ambiguity remains, so rows like `l(II)` resolved by exact citation carry just `DULAT direct ref`.
- Added regressions in:
  - `tests/test_spacy_l_context.py`
  - `tests/test_spacy_l_context_step.py`
  - `tests/test_spacy_k_context.py`
  - `tests/test_spacy_k_context_step.py`
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_spacy_l_context tests.test_spacy_l_context_step tests.test_spacy_k_context tests.test_spacy_k_context_step`
  - `uv run ruff check spacy_ugaritic/components/l_context.py spacy_ugaritic/components/k_context.py tests/test_spacy_l_context.py tests/test_spacy_l_context_step.py tests/test_spacy_k_context.py tests/test_spacy_k_context_step.py`
  - focused rerun for `KTU 1.19.tsv`

- Added direct-reference audit comments for exact DULAT attestation collapses in:
  - `pipeline/steps/attestation_reference_disambiguator.py`
  - `spacy_ugaritic/components/lexical_context.py`
- Rows resolved by a direct DULAT citation now carry the compact comment `DULAT direct ref`.
- This applies both to the generic exact-reference disambiguator and to direct-attestation lexical-context decisions such as `bt`, `ˤnt`, and `mlk`.
- Added regressions in:
  - `tests/test_attestation_reference_disambiguator.py`
  - `tests/test_spacy_lexical_context.py`
  - `tests/test_spacy_lexical_context_step.py`
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_attestation_reference_disambiguator tests.test_spacy_lexical_context tests.test_spacy_lexical_context_step`
  - `uv run ruff check agent/pipeline/steps/attestation_reference_disambiguator.py agent/spacy_ugaritic/components/lexical_context.py agent/tests/test_attestation_reference_disambiguator.py agent/tests/test_spacy_lexical_context.py agent/tests/test_spacy_lexical_context_step.py`
  - focused rerun for `KTU 1.14.tsv` and `KTU 2.10.tsv`

- Added a generic late quote-translation tie-breaker in:
  - `pipeline/quote_translation_step_factory.py`
  - `pipeline/steps/spacy_quote_translation_context.py`
  - `spacy_ugaritic/components/quote_translation_context.py`
- The parser can now use exact-citation DULAT quote translations as a final fallback for any still-ambiguous surface after stronger context and attestation rules have already run.
- Indirect quote-based notes now cite the DULAT article head instead of the KTU line, e.g. `DULAT quote in /š-l-m/ (cue: well)`.
- This resolver only fires when:
  - the same cited line exists in DULAT
  - the quoted Ugaritic string contains the same surface
  - exactly one remaining candidate wins uniquely on explicit gloss/translation cue overlap
- Resolution notes are now written into TSV comments as audit trails like `DULAT quote KTU 1.14 III:10 (cue: day)`.
- Moved the quote-translation fallback to the very end of the refinement pipeline so comments attach only to final surviving rows instead of being copied onto later-expanded variants.
- Added regressions in:
  - `tests/test_spacy_quote_translation_context.py`
  - `tests/test_spacy_quote_translation_context_step.py`
  - `tests/test_spacy_l_context.py`
  - `tests/test_spacy_l_context_step.py`
  - `tests/test_spacy_k_context.py`
  - `tests/test_spacy_k_context_step.py`
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_dulat_attestation_translation_index tests.test_spacy_l_context tests.test_spacy_l_context_step tests.test_spacy_k_context tests.test_spacy_k_context_step tests.test_spacy_quote_translation_context tests.test_spacy_quote_translation_context_step`
  - `uv run ruff check agent/pipeline/dulat_attestation_translation_index.py agent/pipeline/tablet_parsing.py agent/spacy_ugaritic/components/k_context.py agent/spacy_ugaritic/components/l_context.py agent/spacy_ugaritic/language.py agent/pipeline/quote_translation_step_factory.py agent/pipeline/steps/spacy_quote_translation_context.py agent/spacy_ugaritic/components/quote_translation_context.py agent/tests/test_dulat_attestation_translation_index.py agent/tests/test_spacy_l_context.py agent/tests/test_spacy_l_context_step.py agent/tests/test_spacy_k_context.py agent/tests/test_spacy_k_context_step.py agent/tests/test_spacy_quote_translation_context.py agent/tests/test_spacy_quote_translation_context_step.py`

- Added citation-level DULAT quote-translation lookup for small-word tie-breaking in:
  - `pipeline/dulat_attestation_translation_index.py`
  - `spacy_ugaritic/components/k_context.py`
- The translation index now also maps cited quote surfaces to their DULAT translations, so rules can use same-line quote evidence even when the current homonym's own article is not cited directly.
- `k` now uses that quote evidence as a final fallback after existing local context rules, and only collapses when one homonym wins uniquely on explicit translation cues (`like/as`, `if/when/because/since/that`, `yes/truly/already`, `thus/here`).
- Added regressions in:
  - `tests/test_dulat_attestation_translation_index.py`
  - `tests/test_spacy_k_context.py`
  - `tests/test_spacy_k_context_step.py`
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_dulat_attestation_translation_index tests.test_spacy_k_context tests.test_spacy_k_context_step`
  - `uv run ruff check pipeline/dulat_attestation_translation_index.py pipeline/config/k_attestation_translation_cues.py spacy_ugaritic/components/k_context.py spacy_ugaritic/language.py pipeline/steps/spacy_k_context.py pipeline/k_context_step_factory.py pipeline/tablet_parsing.py tests/test_dulat_attestation_translation_index.py tests/test_spacy_k_context.py tests/test_spacy_k_context_step.py`

- Fixed `suffix_payload_collapse` so gloss cleanup now reliably drops the grammatical suffix gloss tail after DULAT/POS payload collapse, instead of keeping stray values like `in gen`.
- This corrects widespread rows where split `+m(I)` analyses were showing host glosses polluted by the morpheme gloss, e.g. `mrġṯm -> suckling, in gen` now collapses back to `suckling`.
- Added regression coverage in:
  - `tests/test_suffix_payload_collapse.py`
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_suffix_payload_collapse`
  - `uv run ruff check pipeline/steps/suffix_payload_collapse.py tests/test_suffix_payload_collapse.py`

- Fixed verbal surface matching so implicit plural `:w` is no longer deleted just because the written Ugaritic surface omits the final plural vowel marker.
- Added `analysis_matches_surface()` in `pipeline/steps/analysis_utils.py` and switched verbal candidate generation and related verbal normalization steps to use it in:
  - `morph_features/paradigm_matcher.py`
  - `pipeline/steps/verb_form_encoding_split.py`
  - `pipeline/steps/verb_pronominal_suffix_tail.py`
  - `pipeline/steps/weak_verb.py`
- This restores systematically missing `3 m. pl.` candidates such as:
  - `tˤn -> !t!ˤn(y[:w`
  - `tṯbr -> !t!(]n]ṯbr[:w`
  - `šn -> šn(w[:w`
- Added regressions in:
  - `tests/test_analysis_utils.py`
  - `tests/test_paradigm_matcher.py`
  - `tests/test_verbal_feature_completion.py`
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_analysis_utils tests.test_paradigm_matcher tests.test_verbal_feature_completion tests.test_verb_form_encoding_split`
  - focused rerun for `KTU 1.4.tsv` and `KTU 1.40.tsv`

- Fixed exact-reference ambiguity collapse in `pipeline/steps/attestation_reference_disambiguator.py` so it now keeps all rows for the single attested DULAT head token, instead of requiring exactly one matching row index.
- This fixes cases like `ym` in `KTU 1.14 III:2`, where two valid `ym (I)` case rows and one unattested `ym (II)` row previously survived together because the disambiguator treated the two attested `ym (I)` rows as a conflict.
- Added regression coverage in:
  - `tests/test_attestation_reference_disambiguator.py`
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_attestation_reference_disambiguator tests.test_tablet_parsing_pipeline`
  - `uv run ruff check agent/pipeline/steps/attestation_reference_disambiguator.py agent/tests/test_attestation_reference_disambiguator.py`
  - targeted rerun for `KTU 1.14.tsv`

- Added exact-reference DULAT verb sense lookup in:
  - `pipeline/dulat_attestation_translation_index.py`
  - `scripts/refine_results_mentions.py`
- The attestation translation index now loads structured `sense_definition` and `stem_name` fields from the DULAT sqlite cache and exposes exact-reference sense lookup by `entry_id`, citation, and stem.
- `refine_results_mentions.py` now prefers the DULAT attested sense definition for verb glosses when the current tablet reference is mentioned in DULAT, falling back to stem glosses and then the flat entry gloss only when no exact-reference sense is available.
- This lets verb rows pick the right sense for the cited line, e.g.:
  - `/š-l-m/` D at `CAT 1.103:54` -> `to re-establish > to pay`
  - `/š-l-m/` D at `CAT 2.11:9` -> `to restore / preserve health`
- Added regressions in:
  - `tests/test_dulat_attestation_translation_index.py`
  - `tests/test_refine_results_mentions.py`
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_dulat_attestation_translation_index tests.test_refine_results_mentions`
  - `uv run ruff format agent/pipeline/dulat_attestation_translation_index.py agent/scripts/refine_results_mentions.py agent/tests/test_dulat_attestation_translation_index.py agent/tests/test_refine_results_mentions.py`
  - `uv run ruff check agent/pipeline/dulat_attestation_translation_index.py agent/scripts/refine_results_mentions.py agent/tests/test_dulat_attestation_translation_index.py agent/tests/test_refine_results_mentions.py`
  - targeted rerun for `KTU 1.103.tsv`, `KTU 2.11.tsv`, and `KTU 2.38.tsv`

- Fixed rare two-radical `/k-n/` L-stem prefixed forms with bound pronoun suffixes so `yknnh` no longer overgenerates a false `vb L suffc.` row and now encodes consistently as `!y!knn[:l+h`.
- Tightened verb form-label extraction in `morph_features/dulat_feature_reader.py` and `pipeline/steps/verb_form_morph_pos.py`: bare DULAT `suff.` no longer creates a second `suffc.` form class when the same exact form is already labeled `prefc.`, `impv.`, `inf.`, or `ptcpl.`.
- Added `pipeline/steps/verb_pronominal_suffix_tail.py`, a late verb-only normalizer that rewrites raw suffix-pronoun tails like `[h:l` and `[k:d` to canonical `[:l+h` and `[:d+k` when exact DULAT verb-form morphology marks the surface as a non-suffix-conjugation form with suffix pronoun.
- Added regressions in:
  - `tests/test_dulat_feature_reader_forms.py`
  - `tests/test_verb_form_morph_pos.py`
  - `tests/test_verb_pronominal_suffix_tail.py`
  - `tests/test_tablet_parsing_pipeline.py`
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_dulat_feature_reader_forms tests.test_verb_form_morph_pos tests.test_verb_pronominal_suffix_tail tests.test_tablet_parsing_pipeline`
  - `uv run ruff check morph_features/dulat_feature_reader.py pipeline/steps/verb_form_morph_pos.py pipeline/steps/verb_pronominal_suffix_tail.py pipeline/tablet_parsing.py tests/test_dulat_feature_reader_forms.py tests/test_verb_form_morph_pos.py tests/test_verb_pronominal_suffix_tail.py tests/test_tablet_parsing_pipeline.py`
  - targeted rerun for `KTU 1.3.tsv` and `KTU 1.4.tsv`

- Fixed `/š-l-m/` stem gloss propagation so mixed verb rows no longer duplicate the G-stem gloss onto D-stem variants.
- Added DULAT-backed verb stem gloss lookup in `pipeline/steps/verb_mixed_stem_split.py` and wired `TabletParsingPipeline` to pass `dulat_db` into that step.
- The splitter now keeps the existing gloss when it already fits the chosen stem, but replaces it with the stem-specific DULAT gloss when the row was previously sharing one gloss across different stems.
- This fixes rows like `yšlm -> !y!šlm[ / !y!šlm[:d`, which now render `to be well` for G and `to re-establish > to pay` for D.
- Fixed the epistolary `šlm` letter-blessing rewrite in `spacy_ugaritic/components/morph_context.py` so synthetic D forms such as `!t!šlm[:d+k` use the letter sense `to restore / preserve health` instead of inheriting the G gloss.
- Extended regression coverage in:
  - `tests/test_verb_mixed_stem_split.py`
  - `tests/test_spacy_morph_context.py`
  - `tests/test_refine_results_mentions.py`
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_verb_mixed_stem_split tests.test_spacy_morph_context`
  - `uv run ruff check agent/pipeline/steps/verb_mixed_stem_split.py agent/pipeline/tablet_parsing.py agent/spacy_ugaritic/components/morph_context.py agent/tests/test_verb_mixed_stem_split.py agent/tests/test_spacy_morph_context.py`
  - targeted rerun for `KTU 1.103.tsv` and `KTU 2.38.tsv`

## 2026-03-10

- Fixed analysis/surface reconstruction for stem-marker payloads in:
  - `pipeline/steps/analysis_utils.py`
  - `linter/lint.py`
- The reconstructor now skips only the stem markers themselves (`:d`, `:l`, `:r`, `:pass`) instead of dropping all following letters.
- This prevents impossible verbal analyses such as `šlm[:dt===`, `šlm[:dt=`, `šlm[:dt==`, `šlm[:dt`, and `šlm[:d:w` from falsely reconstructing as bare `šlm`; they now reconstruct as `šlmt` or `šlmw` and are rejected upstream.
- This is a general fix for any verb carrying visible post-stem-marker payload letters, not just `šlm`.
- Updated regression coverage in:
  - `tests/test_analysis_utils.py`
  - `tests/test_linter_schema_enforcement.py`
  - `tests/test_paradigm_matcher.py`
  - `tests/test_verbal_feature_completion.py`
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_analysis_utils tests.test_linter_schema_enforcement tests.test_verbal_feature_completion tests.test_paradigm_matcher`
  - `uv run ruff check agent/pipeline/steps/analysis_utils.py agent/linter/lint.py agent/tests/test_analysis_utils.py agent/tests/test_linter_schema_enforcement.py agent/tests/test_paradigm_matcher.py agent/tests/test_verbal_feature_completion.py`
  - targeted reruns for `KTU 2.34.tsv`, `KTU 1.39.tsv`, and `KTU 1.161.tsv`

- Added a conservative attestation-translation tie-breaker for `l` in:
  - `pipeline/dulat_attestation_translation_index.py`
  - `spacy_ugaritic/components/l_context.py`
  - `pipeline/steps/spacy_l_context.py`
- The `l` resolver now looks at exact-reference DULAT attestation translations and only collapses a homonym when one non-prepositional `l` reading wins uniquely on explicit cue words:
  - `l(II)`: `not/no/without/...`
  - `l(III)`: `certainly/truly/yes/really/...`
  - `l(IV)`: `oh`
- This is intentionally narrow and currently experimental for `l` only; it does not use phrase-level English translation as a general parser oracle.
- Added regression coverage in:
  - `tests/test_spacy_l_context.py`
  - `tests/test_spacy_l_context_step.py`
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_spacy_l_context tests.test_spacy_l_context_step tests.test_tablet_parsing_pipeline`
  - `uv run ruff check pipeline/config/l_attestation_translation_cues.py pipeline/dulat_attestation_translation_index.py spacy_ugaritic/components/l_context.py spacy_ugaritic/language.py pipeline/steps/spacy_l_context.py pipeline/l_context_step_factory.py pipeline/tablet_parsing.py tests/test_spacy_l_context.py tests/test_spacy_l_context_step.py`
  - targeted `regenerate_tablets_and_reports.py --skip-source-refresh` on the reviewed tablet set
- Targeted reviewed-score delta for this experiment:
  - exact-set accuracy `0.5528 -> 0.5554`
  - macro F1 `0.6089 -> 0.6115`
  - micro F1 `0.5700 -> 0.5722`
  - gold coverage `0.6318 -> 0.6344`
  - no lint delta

- Corrected the mistaken epistolary `rgm` opening rule in `spacy_ugaritic/components/morph_context.py`.
- The opening `rgm` in KTU 2 letter formulas now resolves as imperative `!!rgm[` again instead of the previously forced infinitive `!!rgm[/`.
- This aligns the parser with the restored canonical reviewed files under `reviewed/orig/` and removes the normalization-driven regression introduced in the earlier `rgm` pass.
- Updated regression coverage in `tests/test_spacy_morph_context.py`.
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_spacy_morph_context tests.test_reviewed_morphology_evaluation tests.test_reviewed_tablet_migrator`
  - `uv run ruff check spacy_ugaritic/components/morph_context.py tests/test_spacy_morph_context.py tests/test_reviewed_morphology_evaluation.py tests/test_reviewed_tablet_migrator.py`
  - targeted reruns for `KTU 2.10.tsv`, `KTU 2.11.tsv`, `KTU 2.12.tsv`, `KTU 2.13.tsv`, `KTU 2.14.tsv`, `KTU 2.16.tsv`, and `KTU 2.38.tsv`
- Targeted score impact after the fix:
  - exact-set accuracy `0.5528 -> 0.5554`
  - macro F1 `0.6089 -> 0.6115`
  - micro F1 `0.5700 -> 0.5722`
  - gold coverage `0.6318 -> 0.6344`

- Restored migrated reviewed parses from the canonical source files under `reviewed/orig/` for:
  - `reviewed/KTU 1.14.txt`
  - `reviewed/KTU 2.10.txt`
  - `reviewed/KTU 2.11.txt`
  - `reviewed/KTU 2.12.txt`
  - `reviewed/KTU 2.13.txt`
  - `reviewed/KTU 2.14.txt`
  - `reviewed/KTU 2.15.txt`
  - `reviewed/KTU 2.16.txt`
  - `reviewed/KTU 2.38.txt`
- Used the existing `ReviewedTabletMigrator` to reapply the parsing and reviewer comments recorded in `reviewed/orig/` onto current ids and refs, instead of keeping the later scorer-side normalization artifacts in the live reviewed files.
- This restores distinctions such as imperative `!!(lqḥ[` versus infinitive `!!(lqḥ[/`, noun `rgm/` versus imperative `!!rgm[`, and legacy reviewer comments into the dedicated comment column.
- Recomputed the reviewed morphology score reports after the restoration with:
  - `./agent/.venv/bin/python agent/scripts/score_reviewed_morphology.py`
  - `./agent/.venv/bin/python agent/scripts/score_reviewed_morphology.py --json`

## 2026-03-09

- Normalized dropped-initial `/l-q-ḥ/` imperative and infinitive encoding in:
  - `pipeline/steps/weak_verb.py`
  - `pipeline/steps/verb_form_encoding_split.py`
  - `pipeline/steps/dulat_enclitic_m.py`
- Nonprefixed weak-`l` verb rows such as `qḥ` now keep the project’s canonical reconstructed imperative notation `!!(lqḥ[`, and mixed-form splitting preserves that marker instead of flattening it back to `(lqḥ[`.
- Added regression coverage in:
  - `tests/test_weak_verb.py`
  - `tests/test_verb_form_encoding_split.py`
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_weak_verb tests.test_verb_form_encoding_split`
  - `uv run ruff format ...`
  - `uv run ruff check ...`
  - direct source-phase replay of `KTU 1.14.tsv` through `bootstrap -> refine -> instruction -> refinement`
  - targeted tablet reruns for `KTU 1.14.tsv` and `KTU 1.16.tsv`
  - a full `regenerate_tablets_and_reports.py --skip-source-refresh` pass
- Reviewed-score improvement with no lint regression:
  - exact-set accuracy `0.5524 -> 0.5554`
  - macro F1 `0.6090 -> 0.6119`
  - micro F1 `0.5703 -> 0.5728`
  - gold coverage `0.6322 -> 0.6351`
  - lint totals unchanged at `9539` issues with `ERROR 1242`, `WARNING 1812`, `INFO 3478`
- Main reviewed gain in this pass:
  - `KTU 1.14.txt`: exact `+0.0076`, macro F1 `+0.0076`, micro F1 `+0.0067`, coverage `+0.0076`

- Pruned noisy bare `šlm` bundles in `spacy_ugaritic/components/morph_context.py` for KTU 2 letter texts.
- Bare `šlm` rows that carried the full noun/G/D/adjective bundle now keep only the real primary readings `šlm(I)/` and `šlm[`, dropping the noisy D-suffix and adjective overgeneration without forcing noun-versus-verb where the context remains ambiguous.
- Added regression coverage in `tests/test_spacy_morph_context.py`.
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_spacy_morph_context`
  - `uv run ruff format agent/spacy_ugaritic/components/morph_context.py agent/tests/test_spacy_morph_context.py`
  - `uv run ruff check agent/spacy_ugaritic/components/morph_context.py agent/tests/test_spacy_morph_context.py`
  - targeted tablet reruns for `KTU 2.11.tsv`, `KTU 2.13.tsv`, `KTU 2.16.tsv`, and `KTU 2.38.tsv`
  - a full `regenerate_tablets_and_reports.py --skip-source-refresh` pass
- Focused reviewed-letter wins include:
  - `KTU 2.11.txt`: `156617 šlm` now drops the D/adjective noise and keeps only noun + G
  - `KTU 2.13.txt`: `156674 šlm` and `156679 šlm` now drop the D/adjective noise and keep only noun + G
  - `KTU 2.16.txt`: `156804 šlm` and `156808 šlm` now drop the D/adjective noise and keep only noun + G
  - `KTU 2.38.txt`: `157866 šlm` now drops the D/adjective noise and keeps only noun + G
- Refreshed full-corpus reports now stand at:
  - exact-set accuracy `0.5524`
  - macro F1 `0.6090`
  - micro F1 `0.5703`
  - gold coverage `0.6322`
  - lint totals unchanged at `9539` issues with `ERROR 1242`, `WARNING 1812`, `INFO 3478`

- Extended legacy reviewed-homonym normalization in `reviewed_normalization.py`.
- Bare legacy `il/` and `bn/` now normalize to `il(I)/` and `bn(I)/`, matching the already-established `mlk/ -> mlk(I)/` scorer convention for migrated reviewed files.
- Updated regression coverage in:
  - `tests/test_reviewed_morphology_evaluation.py`
  - `tests/test_reviewed_tablet_migrator.py`
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_reviewed_morphology_evaluation tests.test_reviewed_tablet_migrator`
  - `uv run ruff check ...`
- Recomputed the scorer in memory against the current full corpus output. This review-normalization pass improved scoring without changing parser output:
  - exact-set accuracy `0.5448 -> 0.5524`
  - macro F1 `0.6005 -> 0.6083`
  - micro F1 `0.5598 -> 0.5666`
  - gold coverage `0.6242 -> 0.6322`
- Biggest gain was in `KTU 1.14.txt`:
  - exact `+0.0190`
  - macro F1 `+0.0194`
  - micro F1 `+0.0175`
  - coverage `+0.0199`

- Tightened `rgm` handling in `spacy_ugaritic/components/morph_context.py`.
- Added a narrow non-epistolary imperative builder for the reviewed `hyt / hmt + w + rgm + l ...` command pattern, producing canonical `!!rgm[` instead of leaving the mixed finite/non-finite bundle.
- Added noun-side pruning for the attested `dm rgm iṯ ...` and adjacent message-formula contexts, so `rgm/` survives without the noisy passive-participle fallback in those reviewed rows.
- Hardened reviewed-file comment handling in:
  - `reviewed_evaluation/loader.py`
  - `reviewed_migration/migrator.py`
  - `reviewed_normalization.py`
- The scorer/migrator now strip inline morphology notes written as both `analysis # note` and `analysis #note`, and normalize the legacy noun shorthand `!!rgm/` back to `rgm/`.
- Added regression coverage in:
  - `tests/test_spacy_morph_context.py`
  - `tests/test_reviewed_morphology_evaluation.py`
  - `tests/test_reviewed_tablet_migrator.py`
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_spacy_morph_context tests.test_reviewed_morphology_evaluation tests.test_reviewed_tablet_migrator`
  - `uv run ruff format ...`
  - `uv run ruff check ...`
  - targeted tablet reruns for `KTU 1.3.tsv`, `KTU 1.14.tsv`, and `KTU 2.14.tsv`
  - a full `regenerate_tablets_and_reports.py --skip-source-refresh` pass
- Full-run scoring improved with no lint regression:
  - exact-set accuracy `0.5342 -> 0.5448`
  - macro F1 `0.5886 -> 0.6005`
  - micro F1 `0.5481 -> 0.5598`
  - gold coverage `0.6114 -> 0.6242`
  - lint totals unchanged at `9539` issues with `ERROR 1242`, `WARNING 1812`, `INFO 3478`
- Biggest reviewed gains in this pass:
  - `KTU 1.14.txt`: exact `+0.0199`, macro F1 `+0.0269`, micro F1 `+0.0275`
  - `KTU 1.3.tsv`: exact `+0.0042`, macro F1 `+0.0011`, micro F1 `+0.0013`
  - `KTU 2.11.txt`: exact `+0.0286`
  - `KTU 2.14.txt`: exact `+0.0222`
  - `KTU 2.15.txt`: exact `+0.0400`

- Corrected reviewed-notation handling in `reviewed_normalization.py` so `!!...[` is no longer automatically rewritten to `!!...[/`.
- This preserves the distinction between imperative-style reviewed notation such as `!!(lqḥ[` and infinitive notation `!!(lqḥ[/`, instead of silently collapsing them into one scorer bucket.
- Updated regression coverage in:
  - `tests/test_reviewed_morphology_evaluation.py`
  - `tests/test_reviewed_tablet_migrator.py`
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_reviewed_morphology_evaluation tests.test_reviewed_tablet_migrator`
  - `uv run ruff check ...`
- Recomputed the reviewed-score summary in memory against the current corpus output. As expected for a correctness fix, this removes a small amount of false agreement:
  - exact-set accuracy unchanged at `0.5342`
  - macro F1 `0.5886 -> 0.5880`
  - micro F1 `0.5481 -> 0.5472`
  - gold coverage `0.6114 -> 0.6103`

- Extended the early lexical-context resolver in `spacy_ugaritic/components/lexical_context.py` to handle ambiguous `ˤnt` rows alongside the existing `bʕl` disambiguation family.
- The new rule keeps `ˤnt` as the DN `ʕnt (I)` in recurring Anat contexts such as `hln ˤnt`, `pˤn ˤnt`, `kbd ˤnt`, and parallel mythic-name sequences, while preserving the attested `eye` reading when DULAT directly supports `ʕn (I)` at the current reference.
- Wired the `ˤnt` rule into the existing lexical-context stage by extending `create_ugaritic_baal_context_nlp()` to load both `baal` and `anat` rule groups.
- Normalized legacy reviewed `ˤn/t` to canonical `ˤn(I)/t=` in `reviewed_normalization.py` so the scorer treats the legacy shorthand as the same `eye` reading.
- Added regression coverage in:
  - `tests/test_spacy_lexical_context.py`
  - `tests/test_reviewed_morphology_evaluation.py`
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_spacy_lexical_context tests.test_reviewed_morphology_evaluation`
  - `uv run ruff check ...`
  - targeted reruns of the main `ˤnt` families in `KTU 1.1.tsv`, `KTU 1.2.tsv`, `KTU 1.3.tsv`, `KTU 1.6.tsv`, `KTU 1.7.tsv`, `KTU 1.19.tsv`, `KTU 1.47.tsv`, `KTU 1.109.tsv`, `KTU 1.118.tsv`, `KTU 1.130.tsv`, `KTU 1.162.tsv`, and `KTU 2.42.tsv`
  - a full `regenerate_tablets_and_reports.py --skip-source-refresh` pass
- On the expanded reviewed set, this iteration improved scoring from:
  - exact-set accuracy `0.5310 -> 0.5342`
  - macro F1 `0.5870 -> 0.5886`
  - micro F1 `0.5468 -> 0.5481`
  - gold coverage `0.6111 -> 0.6114`
- Biggest reviewed gain was in `KTU 1.3.tsv`, where the `ˤnt` cleanup plus legacy `ˤn/t` normalization raised:
  - exact-set accuracy by `+0.0076`
  - macro F1 by `+0.0037`
  - micro F1 by `+0.0033`
- Lint severity totals stayed flat in the full rerun:
  - `ERROR 1242`
  - `WARNING 1824`
  - `INFO 3478`

- Added a new `aṯrt + ym` epithet rule in `pipeline/config/formula_bigram_rules.py` and extended `spacy_ugaritic/components/formula_context.py` coverage.
- The formula resolver now treats `aṯrt ym` as the Asherah-of-the-Sea epithet, rebuilding `aṯrt(II)/` when only the body-part noun survived upstream and pruning `ym(I)/` "day" in favor of `ym(II)/` "sea".
- Added a narrow `kbd` object-context rule in `spacy_ugaritic/components/morph_context.py` for the attested imperative pattern `kbd + pronoun`.
- The morph resolver now rebuilds `kbd[:d` `/k-b-d/ vb D impv. 2` before following object-pronoun surfaces such as `hyt`, `hwt`, and `hmt`, fixing rows that were previously stranded as `kbd(II)/`.
- Normalized legacy reviewed `!!kbd[:d` to canonical `kbd[:d` in `reviewed_normalization.py` so the scorer does not treat the same imperative reading as a mismatch.
- Added regression coverage in:
  - `tests/test_spacy_formula_context.py`
  - `tests/test_spacy_morph_context.py`
  - `tests/test_reviewed_morphology_evaluation.py`
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_spacy_formula_context tests.test_spacy_morph_context tests.test_reviewed_morphology_evaluation`
  - `uv run ruff format ...`
  - `uv run ruff check ...`
  - targeted reruns of `KTU 1.1.tsv`, `KTU 1.3.tsv`, `KTU 1.4.tsv`, `KTU 1.6.tsv`, and `KTU 1.17.tsv`
  - a full `regenerate_tablets_and_reports.py --skip-source-refresh` pass
- On the expanded reviewed set, this iteration improved scoring from:
  - exact-set accuracy `0.5291 -> 0.5310`
  - macro F1 `0.5859 -> 0.5870`
  - micro F1 `0.5459 -> 0.5468`
  - gold coverage `0.6103 -> 0.6111`
- Lint severity totals stayed flat in the full rerun:
  - `ERROR 1242`
  - `WARNING 1824`
  - `INFO 3478`

- Added a late `BaalGlossFixer` in `pipeline/steps/baal_gloss.py` and wired it into `pipeline/tablet_parsing.py` after morph disambiguation.
- The step resolves the recurring `bʕl (II)` gloss leak where suffixed rows already disambiguated to common-noun `n. ...` were still carrying the onomastic gloss `Baʿlu/Baal`.
- It now keeps:
  - suffixed noun `bʕl (II)` rows at gloss `lord`
  - unsuffixed `bʕl (II)` rows untouched, since many reviewed contexts still require the DN/noun ambiguity to remain visible through `Baʿlu/Baal`
  - pure `DN` `bʕl (II)` rows at gloss `Baʿlu/Baal`
  - unresolved mixed `n./DN` rows untouched until later disambiguation
- Added focused regression coverage in `tests/test_baal_gloss.py`.
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_baal_gloss tests.test_spacy_lexical_context tests.test_spacy_lexical_context_step`
  - `uv run ruff format ...`
  - `uv run ruff check ...`
  - targeted rerun of `KTU 2.55.tsv`, which now keeps `158552 bˤly` as `n. m. sg. cstr. gen.` with gloss `lord`
  - targeted rerun of `KTU 1.3.tsv`, which restores unsuffixed `138003 bˤl` to gloss `Baʿlu/Baal`

- Added a dedicated `mlk` lexical-context resolver in `spacy_ugaritic/components/lexical_context.py` and threaded it through the runtime pipeline via:
  - `spacy_ugaritic/language.py`
  - `pipeline/steps/spacy_lexical_context.py`
  - `pipeline/lexical_context_step_factory.py`
  - `pipeline/tablet_parsing.py`
- The new rule upgrades the recurrent bare `mlk` ambiguity from `mlk(II)/` "kingdom" vs `/m-l-k/` "to reign" to the attested title noun `mlk(I)/` "king" in high-confidence title contexts already visible at the early lexical stage:
  - `PN + mlk`
  - `mlk + TN`
  - epistolary/title formulas like `tḥm mlk bnk`
  - legacy nominal chains like `l/lpn + mlk + noun`
- Normalized legacy reviewed bare `mlk/` notation to `mlk(I)/` in `reviewed_normalization.py` so mixed old/new reviewed files score the same `king` reading consistently.
- Added focused regression coverage in:
  - `tests/test_spacy_lexical_context.py`
  - `tests/test_spacy_lexical_context_step.py`
  - `tests/test_reviewed_morphology_evaluation.py`
- Verified with focused unit tests, `ruff format`, `ruff check`, targeted tablet reruns, and a full `regenerate_tablets_and_reports.py --skip-source-refresh` pass.
- On the expanded reviewed set, this iteration improved scoring from:
  - exact-set accuracy `0.5171 -> 0.5237`
  - macro F1 `0.5743 -> 0.5805`
  - micro F1 `0.5348 -> 0.5413`
  - gold coverage `0.5991 -> 0.6049`
- Biggest per-file score gains were in:
  - `KTU 2.13.txt` micro F1 `+0.0472`
  - `KTU 2.15.txt` micro F1 `+0.0429`
  - `KTU 2.38.txt` micro F1 `+0.0415`
  - `KTU 2.14.txt` micro F1 `+0.0322`
- Full-corpus lint also improved against the previous full baseline:
  - total issues `9630 -> 9547`
  - `ERROR` unchanged at `1242`
  - `WARNING 1871 -> 1810`
  - `INFO` unchanged at `3478`
  - the largest meaningful lint drop was `Deverbal form matches both verb and noun entries in DULAT` `1057 -> 996`

- Broadened `pipeline/steps/weak_verb.py` from weak-initial `/y-/` handling to weak-initial dropped-radical verb handling for attested `/l-/` forms too.
- The step now rewrites `/l-q-ḥ/` surfaces with hidden initial `l` to reconstructable canonical analyses, including:
  - `yqḥ -> !y!(lqḥ[`
  - `iqḥ -> !(ʔ&i!(lqḥ[`
  - `qḥ -> (lqḥ[`
- Added focused regression coverage in `tests/test_weak_verb.py`, including a guard that leaves unrelated `/l-ʔ-y/w/` forms like `tlu` untouched until their own encoding family is fixed.
- Verified with:
  - `./.venv/bin/python -m unittest tests.test_weak_verb`
  - `./.venv/bin/python -m unittest tests.test_refinement_steps`
  - `uv run ruff check agent/pipeline/steps/weak_verb.py agent/tests/test_weak_verb.py`
  - targeted reruns confirming updated rows in `KTU 1.3`, `KTU 1.14`, `KTU 1.5`, `KTU 2.62`, and `KTU 3.2`

- Added a late `function-word-clitic-notation` cleanup step in `pipeline/steps/function_word_clitic_notation.py` to convert reconstructability-only `&...` tails on function words back into canonical clitic notation when the row is already a function-word analysis.
- The new step fixes recurring prepositional rows such as `lm`, `ˤlm`, `ˤmm`, and `ˤlt`, rewriting malformed forms like `l(I)&m`, `ˤl(I)&~m`, and `ˤl(I)&t` to canonical clitic analyses.
- Tightened `pipeline/steps/dulat_enclitic_m.py` so rows that already carry an explicit pronominal `+m...` suffix are not rewritten a second time into malformed mixed encodings like `+m(I)~m`.
- Threaded the new cleanup step into the runtime pipeline immediately after `surface-reconstructability` in `pipeline/tablet_parsing.py`.
- Added focused regression coverage in:
  - `tests/test_function_word_clitic_notation.py`
  - `tests/test_dulat_enclitic_m.py`
- Verified with targeted tests, `ruff format`, `ruff check`, a full parser rerun, and refreshed lint/scoring artifacts:
  - lint total issues `9796 -> 9682`
  - `ERROR 1438 -> 1305`
  - `WARNING 1869 -> 1860`
  - reviewed exact-set accuracy unchanged at `0.5171`
  - reviewed micro F1 effectively flat at `0.5344 -> 0.5345`

- Normalized legacy reviewed-analysis notation so the expanded `reviewed/` set scores against current CUC morphology conventions instead of old notation quirks.
- Added `reviewed_normalization.py` and threaded it through:
  - `reviewed_migration/migrator.py`
  - `reviewed_evaluation/loader.py`
- The normalization currently handles the high-confidence legacy patterns found in the new reviewed tablets:
  - `/(I)`-style homonym markers are reordered to current `(...)/` notation,
  - legacy infinitives like `!!rgm[` are normalized to `!!rgm[/`,
  - legacy `ʿ` analysis letters are normalized to current `ˤ`,
  - bare default-preposition forms `l` / `l+suffix` are normalized to `l(I)` / `l(I)+suffix`.
- Added focused regression coverage in:
  - `tests/test_reviewed_morphology_evaluation.py`
  - `tests/test_reviewed_tablet_migrator.py`
- Verified with targeted tests and a rescoring pass on the expanded local reviewed set that the normalized notation materially improves evaluation fidelity:
  - exact-set accuracy `0.4741 -> 0.5102`
  - macro F1 `0.5283 -> 0.5693`
  - micro F1 `0.4903 -> 0.5290`
  - gold coverage `0.5503 -> 0.5961`
- Tightened `spacy_ugaritic/components/morph_context.py` so epistolary `rgm` in KTU 2.* letters collapses to the infinitive opening formula when it introduces the greeting and to the noun `rgm/` in later message-content positions.
- Added focused regression coverage in `tests/test_spacy_morph_context.py`.
- Verified with a full regeneration, lint refresh, and rescoring pass that the new `rgm` rule improves agreement on the expanded reviewed set without introducing lint-severity regressions:
  - exact-set accuracy `0.5102 -> 0.5149`
  - macro F1 `0.5693 -> 0.5721`
  - micro F1 `0.5290 -> 0.5322`
  - gold coverage `0.5961 -> 0.5969`
  - lint severity totals unchanged on the refreshed corpus output
- Tightened `spacy_ugaritic/components/morph_context.py` again for the recurring letter-blessing pair `tġrk tšlmk` (and plural `tġrkm tšlmkm`), collapsing the malformed mixed candidates to single attested prefixed forms with bound pronominal suffixes.
- Added focused regression coverage in `tests/test_spacy_morph_context.py` for both the singular and plural blessing pair.
- Verified with targeted tablet reruns plus refreshed lint and reviewed scoring that the blessing-formula rule improves the expanded reviewed set again without lint-severity regression:
  - exact-set accuracy `0.5149 -> 0.5171`
  - macro F1 `0.5721 -> 0.5743`
  - micro F1 `0.5322 -> 0.5344`
  - gold coverage `0.5969 -> 0.5991`
  - lint severity totals unchanged on the refreshed corpus output

## 2026-03-07

- Tightened `spacy_ugaritic/components/lexical_context.py` so `bt` no longer carries an extra `bt(II)/` "house" reading next to `b(t(I)/t` "daughter" by default.
- The lexical-context resolver now keeps `bt(II)` only when the current reference has direct DULAT attestation for `bt (II)` or when the token participates in the recurring `bt l bˤl` / `bt lbˤl` phrase.
- Added focused regression coverage in:
  - `tests/test_spacy_lexical_context.py`
  - `tests/test_spacy_lexical_context_step.py`
- Verified with targeted and full reruns that the change improves reviewed morphology agreement again without lint-severity regression:
  - exact-set accuracy `0.5629 -> 0.5732`
  - macro F1 `0.6484 -> 0.6519`
  - micro F1 `0.6059 -> 0.6087`
  - lint severity totals unchanged on the refreshed corpus output

- Tightened `spacy_ugaritic/components/lexical_context.py` so `bˤl` no longer keeps an unattested verbal `/b-ʕ-l/` candidate beside the nominal `bʕl (II)` reading when the current tablet reference has no direct DULAT attestation for the verb.
- Threaded the DULAT attestation index through the spaCy lexical-context step in:
  - `pipeline/steps/spacy_lexical_context.py`
  - `pipeline/lexical_context_step_factory.py`
  - `pipeline/tablet_parsing.py`
- Added focused regression coverage in:
  - `tests/test_spacy_lexical_context.py`
  - `tests/test_spacy_lexical_context_step.py`
- Verified with targeted and full reruns that the change removes the noisy `bˤl[/` overgeneration in reviewed contexts without lint-severity regression:
  - exact-set accuracy `0.5548 -> 0.5629`
  - macro F1 `0.6457 -> 0.6484`
  - micro F1 `0.6037 -> 0.6059`
  - lint severity totals unchanged on the refreshed corpus output

- Tightened `pipeline/steps/dulat_enclitic_m.py` so noun/adjective/number rows no longer synthesize an extra `~m` enclitic variant when DULAT only gives a generic `suff.` note and the same exact surface is already attested as a plain plural/dual nominal form.
- This removes broad false overgeneration for forms like `ilm` while still preserving explicit `~m` rows and note-backed cases with more specific morphology such as `sg., suff.`.
- Added focused regression coverage in `tests/test_dulat_enclitic_m.py`.
- Verified with targeted and full reruns that the change improves reviewed morphology agreement again without lint-severity regression:
  - exact-set accuracy `0.5430 -> 0.5548`
  - macro F1 `0.6418 -> 0.6457`
  - micro F1 `0.6007 -> 0.6037`
  - lint severity totals unchanged on the refreshed corpus output

- Tightened `spacy_ugaritic/components/l_context.py` so non-verbal `l` tokens now prefer the preposition reading `l(I)` by default instead of carrying a stray `l(III)` "certainly" variant unless a forced reference, compound rule, or verb-following context keeps another homonym alive.
- Added focused regression coverage in:
  - `tests/test_spacy_l_context.py`
  - `tests/test_spacy_l_context_step.py`
- Verified with targeted and full reruns that the change improves reviewed morphology agreement without introducing new lint issues:
  - exact-set accuracy `0.5261 -> 0.5430`
  - macro F1 `0.6370 -> 0.6418`
  - micro F1 `0.5982 -> 0.6007`
  - lint severity totals unchanged on the refreshed corpus output

- Added `scripts/regenerate_tablets_and_reports.py` as a single entrypoint for the full refresh loop:
  - regenerates parsed tablets,
  - reruns lint report generation,
  - reruns reviewed morphology scoring,
  - writes before/after scoring snapshots plus combined lint/scoring delta summaries.
- Added `full_regeneration/` orchestration helpers and focused regression coverage in:
  - `tests/test_full_regeneration_reports.py`
  - `tests/test_full_regeneration_runner.py`
- The wrapper now keeps `--dry-run` side-effect free, honors the requested `reports_dir`, and defaults to the full-rerun behavior of allowing large per-step parser changes unless `--enforce-step-change-limit` is passed.

- Fixed DULAT plurale-tantum detection for live `-m` nouns with bare construct forms:
  - `pipeline/steps/dulat_gate.py` now treats construct-only non-suffix morphologies such as bare `cstr.` as compatible supporting evidence instead of rejecting the entire lemma.
  - This restores real plurale-tantum handling for `pnm`, so rows like `pnm/` can normalize to `pn(m/m` instead of staying unsplit or being re-split as `p/+nm`.
- Added a late journey-formula morphology rule in `spacy_ugaritic/components/morph_context.py` for plural-subject `... idk l ytn pnm ...` sequences:
  - forces `l` to `l(III)` in that formula window,
  - rewrites `ytn` verb rows to the reviewed plural reading there,
  - rewrites `pnm` to the project plurale-tantum object analysis/accusative POS in that window.
- Narrowed `linter/feature_validation.py` so the reviewed plural journey-formula notation for `ytn` (`!y!(ytn[` / `ytn[`) is accepted without weakening generic explicit-feature validation for other verb analyses.
- Added focused regression coverage in:
  - `tests/test_dulat_gate_plurale_tantum.py`
  - `tests/test_spacy_morph_context.py`
  - `tests/test_linter_feature_validation.py`
- Verified on `KTU 1.5.tsv` that:
  - `139811 l` now resolves to `l(III)`,
  - `139812 ytn` now matches the reviewed `prefc./suffc. 3 m. pl.` pair,
  - `139813 pnm` now matches the reviewed `pn(m/m` analysis and accusative noun reading.

- Tightened `pipeline/steps/suffix_fixer.py` so exact DULAT surface forms are no longer forced into `+suffix` analyses when the same written form is lexically attested without a suffix or when DULAT marks the exact form as suffix-vs-other ambiguous (`or`, `allog.`, or mixed exact morph labels).
- This removes the false `suffix-clitic` rewrites behind rows like `pnm -> p/+nm` and `mh -> m/+h`, while still allowing genuinely suffix-only exact forms such as `npšh` to keep `+h`.
- Added focused regression coverage in `tests/test_refinement_steps.py` for:
  - exact-surface mixed `pl.` / `suff.` forms staying unsplit,
  - exact-surface `suff., or, allog.` forms staying unsplit,
  - legitimate suffix-only forms still splitting.

- Tightened proper-name candidate generation so rare `PN` readings are only kept when they are directly attested for the current tablet line in DULAT or when no competing non-onomastic lexical reading survives:
  - `scripts/refine_results_mentions.py` now prunes unattested `PN` variants during initial DULAT-backed candidate building while preserving `pers. pn.` pronouns.
  - `pipeline/tablet_parsing.py` now passes the direct DULAT attestation index into the main refine pass, so full-tablet runs use the same gate as the standalone refine script.
  - `pipeline/steps/attested_split_token_merge.py` now also passes the direct attestation index into merged-token candidate generation.
- Made `pipeline/steps/onomastic_gloss.py` reference-aware so it no longer blindly appends onomastic override variants to non-onomastic rows:
  - unattested `PN` override rows are now suppressed when the same token already has a viable non-onomastic reading for that line,
  - directly attested `PN` rows are still appended when DULAT cites that exact section reference.
- Corrected `agent/data_sources/onomastic_gloss_overrides.tsv` so `šlyṭ` is treated as `DN m.` rather than `PN m.` in the override source.
- Added focused regression coverage in:
  - `tests/test_refine_results_mentions.py`
  - `tests/test_tablet_parsing_pipeline.py`
  - `tests/test_attested_split_token_merge.py`
  - `tests/test_onomastic_gloss_overrides_format.py`

## 2026-03-06

- Added a reviewed-vs-auto morphology agreement scorer under `reviewed_evaluation/` plus `scripts/score_reviewed_morphology.py`.
- The scorer uses `reviewed/` as the gold source, compares unordered unique morphology-option sets per token id, and reports exact-set accuracy, macro/micro precision/recall/F1, Jaccard, coverage, and over/under-generation counts with ambiguous/unambiguous splits.
- Added focused regression tests in `tests/test_reviewed_morphology_evaluation.py` for TSV loading, reviewed `.txt` to auto `.tsv` matching, collapsed `surface + analysis` recovery, set-based scoring, and JSON serialization.
- Extended the reviewed morphology loader to include reviewed `.txt` files and recover malformed rows where the surface form and morphology analysis were collapsed into the same field, without modifying the reviewed source files.
- Documented the reviewed morphology agreement metrics and usage in `docs/reviewed_morphology_metrics.md` and linked the evaluator from `README.md`.

- Fixed DULAT forms-block fallback extraction in `pipeline/config/dulat_entry_forms_fallback.py` so suffix-note clitic fragments like `-nn` / `-n` are no longer harvested as standalone fallback forms from raw `¶ Forms:` HTML.
- Tightened suffix splitting in `scripts/refine_results_mentions.py`:
  - exact non-clitic lexical hits now block fallback-only split generation,
  - direct lexical hits are no longer split into themselves,
  - direct lexical hits also suppress competing function-word splits such as `hn + ny` / `hnn + y` when the surface already matches a lexical `hnny`.
- Added/updated regression coverage in:
  - `tests/test_dulat_entry_forms_fallback.py`
  - `tests/test_refine_results_mentions.py`
- Re-ran the focused parsing pipeline for `KTU 1.114`, `KTU 1.16`, and `KTU 2.38` against a clean DULAT cache rebuilt from the fixed parser output without the reviewed-lexicon overlay.
- Verified that the parser-side `/g-r-š/` pollution is gone and that `157864 hnny` no longer produces the malformed `hn+ny` / DULAT-comment-mismatch row.
- Verified that the clean cache restores the reported DULAT regressions in focused outputs:
  - `153804 šbˤ -> num.`
  - `153827 ḫṭm -> n. m. abs. nom. sg.`
  - `143342 špš -> n. f. sg. abs. gen.` (alongside the DN row)
- Fixed Text-Fabric raw-source reference formatting for single-column tablets: when a tablet's only exported column is `I`, generated separator comments now use `KTU X.Y line` instead of `KTU X.Y I:line` (for example `KTU 2.38 27`).
- Added exporter regression coverage in `tests/test_text_fabric_tablet_source_exporter.py` for both true multi-column tablets and single-column `I` tablets.
- Noted two remaining non-parser follow-ups from the focused rerun:
  - `153883/143929 nn` and `143578 nny` still admit separate `ks/+n` / `ks/+ny` false-positive split candidates.
  - `143217 ġr (III)` is still pruned downstream by attestation disambiguation because only `ġr (I)` is attested at `CAT 1.16 I:6` in the clean DULAT cache.

## 2026-03-05

- Fixed `tD` stem handling for suffixed fallback rewrites and validation:
  - `morph_features/verbal_completion.py` now rewrites fallback `tD` analyses with the required `]t]` stem marker (e.g. `tgr` -> `]t]gr[:d`) instead of `&...` host prefixing.
  - `linter/lint.py` now treats `]t]` as required when POS includes `vb tD`, and accepts `]t]` compatibility for DULAT `tD`/`tL` stems in the legacy `Xt` marker check.
  - updated regression coverage in `tests/test_verbal_feature_completion.py` and `tests/test_linter_verb_pos_stem.py`.
- Fixed drift in `tests/test_linter_generic_override_demotions.py` for clitic-missing message matching after recent lint message normalization.

- Refined generic-override lint demotions to apply only to stand-alone clitic/suffix analyses (`+...`, `~...`, `/...`, `[...]`) for three high-noise classes: `DULAT comment ... not in candidates`, `Missing DULAT entry token(s) in column 4`, and duplicate semantic bundle errors.
- Improved DULAT comment mismatch diagnostics to include declared token and candidate list, e.g. `DULAT comment 'X' not in candidates: ...`.
- Added regression coverage in `tests/test_linter_generic_override_demotions.py` for scoped demotion and non-standalone guard behavior.

- Fixed N-stem marker policy and suffixed short-root fallback in parser/linter:
  - `morph_features/verbal_completion.py` now rewrites suffc fallback analyses for short roots using stem-aware encoding, producing `&...[` for visible non-lexeme prefixes in G (for example `nˤr -> &nˤr[`) and `]n]...[`/`(]n]...[` for N depending on visibility.
  - `pipeline/steps/verb_n_stem_assimilation.py` now uses canonical `(]n]` insertion for prefixed N forms, normalizes legacy `](n]`, and applies variant-by-variant so non-N POS variants do not keep N markers.
  - `morph_features/paradigm_matcher.py` switched prefixed N candidate construction to canonical `(]n]`.
  - `pipeline/steps/verb_mixed_stem_split.py` and `pipeline/steps/weak_verb.py` were updated to recognize and normalize `(]n]`/`]n]` markers consistently.
- Tightened linter N-marker validation:
  - `linter/lint.py` now flags deprecated `](n]` ordering as error, enforces `(]n]`/`]n]` usage only in N-stem verb analyses, and updates required-marker checks/messages for prefixed N forms.
  - reconstruction helpers were aligned so `(]n]` behaves as reconstructed-hidden `n` for surface reconstruction checks.
- Added/updated regression coverage in:
  - `tests/test_verbal_feature_completion.py`
  - `tests/test_linter_warning_predicates.py`
  - `tests/test_linter_verb_pos_stem.py`
  - `tests/test_verb_mixed_stem_split.py`
  - `tests/test_verb_form_morph_pos.py`
  - `tests/test_refinement_steps.py`

- Fixed preposition-suffix handling in spaCy morphology context:
  - `spacy_ugaritic/components/morph_context.py` now skips post-preposition genitive forcing when the preposition itself carries a bound pronoun (`+...` or `~...`), so sequences like `ˤm(I)+y pˤn/+k` no longer force the following nominal into genitive.
  - added regression coverage in `tests/test_spacy_morph_context.py`.
- Hardened suffix/clitic normalization and DULAT host lookup:
  - `pipeline/steps/suffix_paradigm_normalizer.py` now normalizes invalid `&+` / `&~` sequences to `+` / `~` (for example `ˤm(I)&+y -> ˤm(I)+y`).
  - `linter/lint.py` now strips both `+` and `~` tails when deriving the host analysis for lexeme-level DULAT checks, and only treats explicit `+...`/`~...` segments as clitic parts.
  - added regression coverage in `tests/test_suffix_paradigm_normalizer.py` and `tests/test_linter_warning_predicates.py`.
- Re-ran full parsing pipeline (`--include-existing --allow-large-step-changes`) in `cuc-origin` and regenerated `auto_parsing/0.2.6`.

- Fixed parser-side reconstruction regressions in `scripts/refine_results_mentions.py` for recurring weak/prefixed and slash-variant forms:
  - added prefixed fallback encoding for weak-final, weak-initial `h`, I-aleph, and II-aleph verbs (e.g. `tbnn`, `ylkn`, `tusp`, `ynaṣn`) so col3 stays reconstructable and prefix markers are preserved.
  - preserved full non-root slash lemmas in DULAT labels (e.g. `ʕllmy/n`) and added nominal `-y` to surface `-n` encoding support (`ˤllm(y/n`).
  - changed non-nominal variant fallback to append visible tail as surface-only markers (`&...`) instead of collapsing to raw surface (`d&t`, `b&d`), keeping lexeme identity aligned with DULAT.
- Tightened verbal completion form selection in `morph_features/verbal_completion.py`: when explicit POS form labels conflict with DULAT exact-form metadata, completion now trusts DULAT forms.
- Added regression coverage for the above in:
  - `tests/test_refine_results_mentions.py`
  - `tests/test_verbal_feature_completion.py`
- Re-ran full parser pipeline and full linter report regeneration in `cuc-origin` (`auto_parsing/0.2.6`, `agent/reports/lint_report.{txt,html}`).

- Rolled back two linter-side compatibility workarounds so parser/data issues are surfaced again:
  - removed malformed onomastic POS payload coercion from `load_onomastic_override_pos(...)`,
  - removed `nuf.`/`nuf` POS alias normalization to `num.`.
- Fixed the parser-side `nuf.` regression in `pipeline/steps/nominal_form_morph_pos.py` by tightening `m.`/`f.` token replacement to standalone gender markers only (so `num.` is no longer mutated to `nuf.`).
- Added/updated regression coverage:
  - `tests/test_nominal_form_morph_pos.py` now asserts numeral POS remains `num. ...` under feminine morphology enrichment,
  - `tests/test_linter_onomastic_pos_allowlist.py` now verifies malformed onomastic override POS payloads are rejected instead of silently normalized.
- Extended generic-override-scoped demotions to cover `No DULAT entry found for lexeme/surface` in addition to the previously demoted generic-override message classes.
- Improved POS validation compatibility:
  - composed POS labels like `adv. or prep.` now validate when each component POS is allowed,
  - legacy typo alias `nuf.` now normalizes to `num.` for validation.
- Hardened onomastic POS allowlist normalization so malformed override payloads like `DN m. the Ocean/Primordial Ocean` still contribute a valid onomastic POS head (`DN m.`) during validation.
- Extended linter POS compatibility checks with an onomastic allowlist loaded from `data_sources/onomastic_gloss_overrides.tsv`; onomastic readings (for example `DN m. ...`) now validate against DULAT noun entries when the lexeme is explicitly listed in the overrides table.
- Added CLI wiring in `linter/lint.py` via `--onomastic-overrides` (defaulting to the migrated data-source path) and regression coverage in `tests/test_linter_onomastic_pos_allowlist.py`.
- Added scoped lint demotions for lexemes listed in `data_sources/generic_parsing_overrides.tsv`: only those override-mapped lexemes now downgrade three high-noise classes to `info` (`POS token ... not allowed`, `Analysis does not reconstruct to surface`, and `No DULAT entry found for clitic part ...`).
- Added helper loading/matching in `linter/lint.py` (`load_generic_override_lexemes`, `variant_uses_generic_override_lexeme`) plus CLI wiring via `--generic-overrides`.
- Added regression coverage in `tests/test_linter_generic_override_demotions.py`.
- Linter POS validation now strips `functor` role qualifiers during DULAT-token compatibility checks, so enriched tags like `prep. functor` validate against DULAT coarse POS heads such as `prep.`.
- Demoted `Deverbal form matches both verb and noun entries in DULAT` from `error` to `warning` so ambiguous deverbal matches are review signals instead of hard failures.
- Added regression coverage in `tests/test_linter_pos_normalization.py` and `tests/test_linter_deverbal_warning.py`.
- Fixed parser-side reconstructability regressions in `cuc-origin` for recurring clitic/enclitic forms:
  - `pipeline/steps/suffix_fixer.py`: expanded suffix candidate inventory (`+nh` etc.), made suffix injection reconstructability-safe, and prevented host-letter truncation in forms like `ḥtk(I)/+k`.
  - `pipeline/steps/dulat_gate.py`: added conservative surface-tail suffix inference (`...h`, `...nh`, `...k`, etc.) when exact-form morphology labels omit `suff.`.
  - `pipeline/steps/surface_reconstructability_fixer.py`: restores missing single-tail letters in nominal/pronoun variants where col3 is one visible letter short (e.g. `ˤn(I)&n/`, `at(I)&m`).
  - `pipeline/steps/dulat_enclitic_m.py`: normalized `/ʔ-t-w/` imperative `atm` with enclitic `-m` to `!!(ʔ&at(w[~m`.
  - `pipeline/steps/suffix_payload_collapse.py`: added late-stage repair from `+h` to `+nh` when surface explicitly requires `nh`.
  - added/updated regressions in:
    - `tests/test_refinement_steps.py`
    - `tests/test_dulat_gate_plurale_tantum.py`
    - `tests/test_surface_reconstructability_fixer.py`
    - `tests/test_dulat_enclitic_m.py`
    - `tests/test_suffix_payload_collapse.py`
  - re-ran parsing for `KTU 1.1.tsv` in `cuc-origin`; target errors for `135597`, `135608`, `135644`, `135745`, `135747` are resolved.

## 2026-03-04 Morphology Feature Groundwork

- Added a new `morph_features/` package with typed feature payloads, analysis decoding, vocalized-to-non-vocalized normalization, sqlite-backed DULAT exact-form lookup, and a first deterministic verbal completion helper.
- Added a reviewed gold-case fixture for `KTU 1.5` under `tests/fixtures/reviewed_ktu_1_5_cases.tsv` plus focused tests for analysis decoding and deterministic verbal completion.
- Added `pipeline/steps/verbal_feature_completion.py` as the first parser integration step for the new morphology layer, but left it inactive in the runtime pipeline after smoke validation exposed a late semicolon-unwrapper regression on `KTU 1.5` that still needs a second iteration to resolve safely.
- Added conservative nominal completion scaffolding in `morph_features/nominal_completion.py`, extended the POS renderer to emit nominal feature strings from structured bundles, and added focused tests for exact-surface DULAT-driven number/state splitting (`bn`), suffix-driven construct state (`ipdk`), and feminine singular preservation (`brlt`).
- Integrated both morphology completion steps into the runtime parser as file-level expanders on already-unwrapped rows: nominal completion now runs after the main variant-unwrapper stage, and verbal completion now runs after the post-verb unwrapper stage. This avoided the earlier semicolon-compounding corruption on `KTU 1.5` while keeping the completion logic active in the real pipeline.
- Added `linter/feature_validation.py` and the first direct morphology-consistency checks in `linter/lint.py`. The linter now errors when POS omits verb person/gender/number that is explicitly encoded in the analysis, or when noun/adjective/name POS omits directly visible feminine/plural/dual/construct information from the analysis string.
- Replaced the old concrete-paradigm matcher stub with a `morphology.py`-backed verbal candidate generator in `morph_features/paradigm_matcher.py`. The verbal completer now uses pattern-table-backed candidate generation when a verb row lacks explicit PNG in its analysis, which allows rows like `tmḫṣ` and `tṯkḥ` to split into multiple valid person/gender/number readings before later context pruning.
- Added the first spaCy-based `morph_context` component and pipeline step. The initial rule prunes ambiguous verbal PNG bundles when a local masculine plural/dual nominal subject provides a clear agreement target, which already improves `KTU 1.5 I:4` by keeping the `3 m. pl.` reading of `tṯkḥ` before `šmm`.

- Added an attested adjacent split-token merge step so cases like `la` + unresolved `nk` can yield an extra `lảnk`-based variant without rewriting unrelated rows such as `anh`.
# Changelog

## 2026-03-04
- Consolidated the remaining lexical-context rules (`bʕl` heuristics and `ydk`) into the shared spaCy context layer with stage-correct placement (`spacy-baal-context` before `l`, `spacy-ydk-context` after `k`), then removed the deleted legacy context step implementations, comparison scripts, and direct legacy-step tests that were no longer part of the active parser.
- Simplified the context-step factories so they expose only the active spaCy strategies, rewrote the remaining spaCy step tests to assert expected output directly instead of diffing against deleted legacy steps, and removed obsolete step-specific docs for the old context chain.
- Replaced the legacy `formula-trigram` + `formula-bigram` chain with a row-level spaCy `pipeline/steps/spacy_formula_context.py` pass, added `pipeline/formula_context_step_factory.py`, and introduced `scripts/compare_formula_context_strategies.py` for exact-output comparison against the historical formula steps.
- Added row-level spaCy helpers in `spacy_ugaritic/row_builder.py` and `spacy_ugaritic/row_rewriter.py`, plus focused coverage in `tests/test_spacy_formula_context.py`, exact-output equivalence coverage in `tests/test_spacy_formula_context_step.py`, and updated `tests/test_tablet_parsing_pipeline.py` for the new `spacy-formula-context` slot.
- Ran the corpus comparison across all `278` target tablets after the swap: `0` output diffs versus the legacy formula chain.
- Replaced the legacy `k-functor-bigram-context` step with a spaCy-backed `pipeline/steps/spacy_k_context.py` pass, added `pipeline/k_context_step_factory.py`, and introduced `scripts/compare_k_context_strategies.py` for exact-output comparison against the historical `k` step.
- Added focused coverage in `tests/test_spacy_k_context.py`, exact-output equivalence coverage in `tests/test_spacy_k_context_step.py`, and updated `tests/test_tablet_parsing_pipeline.py` for the new `spacy-k-context` slot.
- Ran the corpus comparison across all `278` target tablets after the swap: `0` output diffs versus the legacy `k` step.
- Moved the spaCy-based parser support code out of the `agent/` root into the dedicated `agent/spacy_ugaritic/` package so parser-related modules no longer live as top-level files.
- Replaced the five-step legacy `l`-context chain (`l-negation-verb-context`, `l-functor-vocative-context`, `l-kbd-compound-prep`, `l-body-compound-prep`, `l-preposition-bigram-context`) with a single document-level `pipeline/steps/spacy_l_context.py` pass backed by the isolated spaCy spike.
- Split `TabletParsingPipeline` into explicit pre-`l`, `l`, and post-`l` sections so the `l` strategy can be compared and swapped independently.
- Added `pipeline/l_context_step_factory.py`, `spacy_ugaritic_rewriter.py`, and `scripts/compare_l_context_strategies.py` to compare the integrated spaCy step against the legacy chain on the same pre-`l` parser state.
- Added exact-output equivalence coverage in `tests/test_spacy_l_context_step.py` and pipeline wiring coverage in `tests/test_tablet_parsing_pipeline.py`.
- Ran the corpus comparison across all `278` target tablets after the swap: `0` output diffs versus the legacy `l` chain.
- Added an isolated spaCy-based `l`-context spike that groups TSV candidate rows into token-level documents and applies current `l` disambiguation heuristics in one rule component without changing the main parsing pipeline.
- Added `spacy_ugaritic_*` helper modules, a `scripts/spacy_l_context_spike.py` debug runner, and focused regressions in `tests/test_spacy_l_context.py` covering token grouping, forced `l(IV)` references, `l + kbd`, high-confidence `l` bigrams, and `l(II)` pruning/retention by verbal context.
- Narrowed `scripts/refine_results_mentions.py` host slash rendering to nouns and adjectives only, so non-nominal suffix variants such as pronouns and adverbs no longer inherit nominal `/` in col3 (for example `anh -> an(I)+h; an(II)+h` instead of `an(I)/+h; an(II)+h`).
- Added `pipeline/steps/verb_mixed_stem_split.py` so rows whose verb POS carries multiple stem signatures are split into aligned semicolon variants before stem-marker normalization; this prevents collapsed rows like `yšlm -> vb G prefc. / vb D prefc.` from forcing `:d` onto the shared analysis and lets the post-verb unwrapper emit separate `G` and `D` rows.
- Fixed bracketed-form fallback extraction in `pipeline/config/dulat_entry_forms_fallback.py` so forms like `yq[bh]` no longer get indexed as standalone tails such as `bh`, and added `pipeline/steps/function_word_clitic_pruner.py` to drop unreconstructable host-only function-word rows when the same lexeme already has a clitic-bearing sibling (for example `bh: b+h` now survives, bare `b` does not).
- Refreshed `auto_parsing/0.2.6` against a rebuilt DULAT cache that preserves curly-brace uncertainty inside single forms (for example `ḥ{q}kpt`).
- This removes the one-letter false TN match class caused by fragmented DULAT forms, so rows like `155086 ḥ -> ḥkpt/` and `155820 qd -> ḥkpt/+d` no longer appear after regeneration.

## 2026-03-03
- Made DULAT note-backed `-m` handling ambiguity-aware across the corpus:
  - `pipeline/config/dulat_form_note_index.py` now indexes both exact `encl. -m` form notes and note-listed extended `...m` surfaces.
  - `pipeline/steps/dulat_enclitic_m.py` now preserves plain surface matches when DULAT attests both a regular form and an `encl. -m` form for the same surface (for example `ilm -> il(I)/m` and `il(I)/~m`) instead of overwriting the plain row with `...m~m`.
  - the enclitic step now preserves hidden radicals and finite prefixes when building `~m` analyses (for example `ymtm -> !y!mt[~m`, `atm -> ʔtw[~m`, `bkm -> !!bk(y[/~m`).
  - the step is now file-group aware, so late unwrapped sibling rows do not generate duplicate `~m` rows for already-attested ambiguities like `šlmm`.
  - `pipeline/steps/deictic_functor_enclitic_m.py` now accepts DULAT note-listed extended forms such as `hlm`, not just exact form-table matches, and restores `hl~m`.
  - `pipeline/steps/onomastic_gloss.py` now appends missing onomastic variants from `onomastic_gloss_overrides.tsv` only when the tablet surface exactly matches the declared DULAT token (for example `špš` now yields both the DN and common-noun rows, while inflected forms like `ilm` do not spuriously gain DN rows).
  - added/updated regressions in:
    - `tests/test_dulat_enclitic_m.py`
    - `tests/test_deictic_functor_enclitic_m.py`
    - `tests/test_onomastic_gloss_overrides_format.py`
  - re-ran the full `auto_parsing/0.2.6` pipeline after the fix.

- Added DULAT-note-backed enclitic `-m` handling so forms like `/b-k-y/` `bkm` rewrite to `!!bk(y[/~m` and nominal note-backed forms rewrite to `.../~m` instead of absorbing `m` into the host lexeme.

## 2026-03-03

- Restored global I-aleph non-finite verb reconstruction after the non-finite split rollout:
  - `pipeline/steps/verb_form_encoding_split.py` now preserves and reconstructs `(ʔ&...` for I-aleph infinitives and participles instead of flattening them to bare surface forms.
  - the fixer now handles three attested failure modes: reduced cores like `ny[ -> (ʔ&any[`, full-surface cores like `ikl[ -> (ʔ&ikl[`, and malformed retained finite tails like `ʔḫr[r -> (ʔ&aḫr[`.
  - leading reconstructed aleph is no longer promoted away during non-finite canonicalization.
  - added regressions in `tests/test_verb_form_encoding_split.py` for `any`, `aṯr`, `aklt`, and `maḫr`.
  - re-ran the affected `auto_parsing/0.2.6` tablets and verified that no `/ʔ-/` non-finite verb rows remain without `(ʔ`.

- Fixed global non-finite verb encoding cleanup for exact-surface ambiguities:
  - `pipeline/steps/verb_form_encoding_split.py` now canonicalizes infinitive and participle analyses from inherited finite variants instead of mechanically reusing finite preformative layers.
  - prefixed finite analyses such as `!y!(ydy(I)[` now split to canonical non-finite rows like `!!ydy(I)[/` and `ydy(I)[/`, instead of invalid encodings like `!!!y!(ydy(I)[/` and `!y!(ydy(I)[/`.
  - the converter now validates candidate non-finite analyses against surface reconstructability and falls back to a surface-preserving host rewrite only when needed.
  - `linter/lint.py` now warns when infinitive or participle rows retain finite preformative markers.
  - added regressions in:
    - `tests/test_verb_form_encoding_split.py`
    - `tests/test_linter_infinitive_encoding.py`
  - re-ran the full parsing pipeline to apply the fix across `auto_parsing/0.2.6`.

- Fixed Baal genre pruning to match the DULAT attestation restriction:
  - `pipeline/steps/baal_labourer_ktu1.py` now removes `bʕl (I) "labourer"` outside `KTU 4.*`, not just in `KTU 1.*`.
  - the Baal pruner now handles both packed semicolon rows and already-unwrapped row format.
  - packed-row matching now normalizes instruction-refined spacing around semicolon-separated variants, so the rule still fires after `InstructionRefiner`.
  - `linter/lint.py` now warns on `bʕl (I) "labourer"` outside `KTU 4.*`.
  - added regressions in:
    - `tests/test_refinement_steps.py`
    - `tests/test_linter_warning_predicates.py`
  - re-ran the affected `auto_parsing/0.2.6` tablets and verified that no non-`KTU 4.*` labourer rows remain.

- Replaced the migrated static raw source fallback with reproducible Text-Fabric export:
  - added `reviewed_migration/migrator.py` and `scripts/migrate_reviewed_tablet.py` to remap reviewed tablets onto the latest TF token ids and current auto-parsing POS/gloss conventions where alignment is reliable, with auto-row fallback for TF tokenization mismatches.
  - refined reviewed-tablet migration preservation rules so simple token concatenations and splits keep the original reviewed rows under the remapped TF ids/surfaces, and x/`<>`-only surface edits keep the original reviewed analysis with a `Token changed from previous version.` comment.
  - migrated `reviewed/KTU 1.3.tsv` to latest TF ids and current row schema, preserving reviewed comments where possible and marking fallback rows as migrated from legacy tokenization.
  - `scripts/bootstrap_tablet_labeling.py` now supports default TF-backed source discovery (`--source-dir`, `--source-glob`, and automatic refresh) instead of requiring manually enumerated prebuilt raw TSV inputs.
  - removed the obsolete copied fallback directory under `agent/local_sources/cuc_tablets_tsv/`.
  - added `text_fabric/tablet_source_exporter.py` and `scripts/export_text_fabric_tablet_sources.py` to build canonical `cuc_tablets_tsv` files from the latest in-repo `tf/<version>/` dataset.
  - `project_paths.py` now resolves the default raw source directory to `agent/generated_sources/cuc_tablets_tsv/<latest-tf-version>` instead of `agent/local_sources/cuc_tablets_tsv`.
  - `scripts/run_tablet_parsing_pipeline.py` and `scripts/notarius_refinement_pass.py` now refresh generated raw sources automatically when they target that generated directory (with `--skip-source-refresh` available for manual control).
  - added regression coverage in `tests/test_project_paths.py` and `tests/test_text_fabric_tablet_source_exporter.py`.

## 2026-02-25

- Fixed verb stem/form enrichment gaps for suffixed/enclitic verb spellings:
  - `pipeline/steps/verb_pos_stem.py` and
    `pipeline/steps/verb_form_morph_pos.py` now fallback to host-form lookup by
    reconstructing analysis before suffix/enclitic payload markers (`+`, `~`).
  - this restores `vb <STEM> <FORM>` enrichment for rows like
    `yšqynh !y!šqy[+nh /š-q-y/` where DULAT form tables attest only host forms.
  - added regressions in:
    - `tests/test_refinement_steps.py` (`VerbPosStemFixerTest`)
    - `tests/test_verb_form_morph_pos.py`
  - re-ran full `--include-existing` pipeline to apply globally.

- Fixed include-existing pipeline behavior to keep DULAT-backed lexical refinement
  reproducible on preserved outputs:
  - `pipeline/tablet_parsing.py` now runs `refine_targets(...)` for all selected
    targets when `--include-existing` is used (not only freshly bootstrapped files).
  - this restores expected regeneration of stale glosses from DULAT metadata
    (for example `/ʕ-š-r/` verb rows no longer keep legacy attestational quotes).
  - added regression coverage in `tests/test_tablet_parsing_pipeline.py`.

- Added construct-state propagation for ambiguous nominal number POS:
  - `pipeline/steps/nominal_form_morph_pos.py` now carries DULAT
    construct labels into plural ambiguity rendering (for example
    `n. m. sg. / n. m. pl. cstr.` for `sg.` + `pl., cst./cstr.` forms).
  - construct morphology matching now accepts both `cst.` and `cstr.`
    spellings in:
    - `pipeline/steps/dulat_gate.py`
    - `linter/lint.py`
  - added/updated regressions:
    - `tests/test_nominal_form_morph_pos.py`
    - `tests/test_linter_plurale_tantum_m.py`
  - re-ran full `--include-existing` pipeline to apply globally.

- Fixed two regressions introduced by verb-form encoding split rollout:
  - `nominal-form-morph-pos` ambiguity rendering is now idempotent for
    slash-packed POS heads (dedupes repeated number alternatives and avoids
    dropping `du.` during ambiguity normalization).
  - added a post-verb unwrapping pass so late semicolon payloads from
    `verb-form-encoding-split` are emitted as separate rows:
    - `variant-row-unwrapper-post-verb`
    - `unwrapped-duplicate-pruner-post-verb`
  - added regression coverage in
    `tests/test_nominal_form_morph_pos.py` and
    `tests/test_tablet_parsing_pipeline.py`.
  - re-ran full `--include-existing` pipeline to apply globally.

- Added verb form encoding split refinement to enforce analysis/POS compatibility:
  - new step `pipeline/steps/verb_form_encoding_split.py`
    (`VerbFormEncodingSplitFixer`) splits mixed finite/non-finite verb POS
    options by encoding (`[` vs `[/`) and normalizes single-class mismatches.
  - wired in pipeline after `verb-form-morph-pos`.
  - added tests:
    - `tests/test_verb_form_encoding_split.py`
    - `tests/test_tablet_parsing_pipeline.py` (step ordering update).
  - documented strategy in `docs/verb_form_encoding_split_pipeline.md`.
  - re-ran full `--include-existing` pipeline to apply globally.

- Added full DULAT form-level POS enrichment for ambiguous exact-surface
  matches across the corpus:
  - new step `pipeline/steps/verb_form_morph_pos.py`
    (`VerbFormMorphPosFixer`) adds verbal form payloads from
    `forms.morphology` (for example `prefc.`, `suffc.`, `impv.`, `inf.`,
    `act. ptcpl.`, `pass. ptcpl.`), preserving ambiguity as explicit
    slash-separated options.
  - nominal exact-form number ambiguity is now explicit in POS where surface
    form does not disambiguate (for example `n. m. pl. / n. m. du.`) via
    `pipeline/steps/nominal_form_morph_pos.py`.
  - linter POS option splitting now accepts spaced slash options (`A / B`) in
    `linter/lint.py`.
  - added tests:
    - `tests/test_verb_form_morph_pos.py`
    - `tests/test_nominal_form_morph_pos.py` (ambiguous-number updates)
    - `tests/test_linter_pos_normalization.py` (slash splitting)
  - documented the strategy in
    `docs/verb_form_morph_pos_pipeline.md`.
  - re-ran full `--include-existing` pipeline to apply changes globally.

- Added DULAT reference-based ambiguity collapse for unwrapped token groups:
  - new index capability in `pipeline/dulat_attestation_index.py`:
    `has_reference_for_variant_token(...)` with normalized `KTU`/`CAT`
    citation matching.
  - new refinement step
    `pipeline/steps/attestation_reference_disambiguator.py`:
    for each `(line_id, surface)` group within a `# KTU ...` section, if
    exactly one option is attested at that section reference, keep it and
    remove the rest.
  - wired into pipeline after `unwrapped-duplicate-pruner`.
  - added tests:
    - `tests/test_dulat_attestation_index.py`
    - `tests/test_attestation_reference_disambiguator.py`
    - `tests/test_tablet_parsing_pipeline.py` (step ordering)
  - documented strategy in
    `docs/attestation_reference_disambiguator_pipeline.md`.
  - re-ran full `--include-existing` pipeline to apply globally.

- Extended feminine `-t` singular splitting for generic nominal POS rows:
  - `pipeline/steps/feminine_t_singular_split.py` now also applies
    DULAT-backed lexical-`t` splitting when POS is generic `n.`/`adj.` (no
    explicit gender), surface ends in `t`, and the declared lemma is `t`-final.
  - keeps explicit masculine rows unchanged.
  - added regressions in `tests/test_feminine_t_singular_split.py`:
    `test_splits_t_final_noun_for_generic_noun_pos`,
    `test_keeps_t_final_noun_with_explicit_masculine_pos`.

- Removed repeated header-like pseudo-data rows from preserved outputs:
  - `pipeline/steps/schema_formatter.py` now drops junk rows whose first two
    columns are `id` / `surface form` (for example
    `id\tsurface form\t?\t?\t?\t?\tDULAT: NOT FOUND`).
  - added regression in `tests/test_refinement_steps.py`:
    `test_drops_repeated_header_like_junk_rows`.
  - re-ran full `--include-existing` tablet pipeline to apply globally.

- Fixed global POS enrichment coverage and made it reproducible for
  `--include-existing` runs:
  - `pipeline/tablet_parsing.py` now runs `instruction_refine_targets(...)` for
    all selected targets (not only freshly bootstrapped files), preventing
    gender enrichment regressions on preserved outputs.
  - added regression in `tests/test_tablet_parsing_pipeline.py`:
    `test_run_include_existing_applies_instruction_refinement`.
- Extended `InstructionRefiner` with DULAT form-based number enrichment:
  - POS slots now receive `sg./pl./du.` when an exact surface form maps to a
    single unambiguous number in `forms.morphology`.
  - gender enrichment is still conservative and now shares token-key resolution
    with number enrichment for consistency.
  - added regressions in `tests/test_instruction_refiner.py`:
    `test_enriches_pos_number_from_surface_form_morphology`,
    `test_keeps_pos_number_when_form_number_is_ambiguous`.

- Fixed suffix-split nominal heads to preserve visible non-lexeme tail letters
  before clitic suffixes in parser rendering:
  - `scripts/refine_results_mentions.py` now rewrites split heads like
    `qdqd/ + +k` to `qdqd&h/+k` when base surface is `qdqdh`.
  - implemented via `inject_surface_only_tail_before_nominal_closure(...)`
    in split-variant rendering.
  - added regression in `tests/test_refine_results_mentions.py`:
    `test_render_split_variant_preserves_surface_only_tail_before_suffix`.
  - re-ran parser regeneration and full refinement-step pipeline across all
    tablets to apply this globally.

- Normalized aleph-prefix preformative encoding in verbal analyses:
  - canonicalized `!a!`, `!i!`, `!u!` to `!(ʔ&a!`, `!(ʔ&i!`, `!(ʔ&u!` in parser generation (`scripts/refine_results_mentions.py`) and legacy III-aleph fixer (`pipeline/steps/prefixed_iii_aleph_verb.py`).
  - updated prefix-marker detection in refinement/lint paths to accept canonical aleph-prefix markers:
    - `pipeline/steps/weak_verb.py`,
    - `pipeline/steps/weak_final_sc.py`,
    - `pipeline/steps/verb_n_stem_assimilation.py`,
    - `linter/lint.py`.
  - added regression coverage in:
    - `tests/test_refine_results_mentions.py`,
    - `tests/test_refinement_steps.py`,
    - `tests/test_linter_verb_pos_stem.py`.
  - re-ran parser regeneration (`scripts.refine_results_mentions`) and full refinement-step pipeline across all tablets, then regenerated reports.

- Fixed fallback-direct ambiguity suppression in `scripts/refine_results_mentions.py`:
  - suffix split variants are now generated when direct hits come only from
    lemma fallback (no exact DULAT form hit), instead of being suppressed.
  - split variants now deduplicate suffix homonym entries by suffix segment
    (for example `-y (I)/(II)`), preventing top-N crowding that hid lexical
    alternatives.
  - strong-score single-variant collapse is now disabled when split variants
    are present.
- Added regression in `tests/test_refine_results_mentions.py`:
  - `test_fallback_direct_hit_does_not_suppress_suffix_split_variants`.
- Re-ran refinement + full step pipeline across all tablets so affected
  fallback-direct cases (including `152206 yry`) are reproducibly restored.

- Fixed suffix segmentation for `...ny` surfaces where the final `n` belongs to
  the lexeme (e.g. `bn (I)` + suffix `y`):
  - `SuffixCliticFixer` now tries all matching suffix candidates and applies the
    first reconstructable one, instead of stopping at greedy longest match.
  - This corrects rows like `bny` from `bn(I)/` to `bn(I)/+y` (not `+ny`).
- Added regression in `tests/test_refinement_steps.py`:
  - `test_prefers_y_suffix_over_ny_when_lemma_ends_with_n`.

- Fixed weak-initial N-stem interaction between `weak-verb` and `verb-n-stem-assimilation`:
  - `WeakVerbFixer` now preserves leading `](n]` and inserts `(y` after it (instead of in front of it).
  - `VerbNStemAssimilationFixer` now normalizes semicolon variants independently and collapses legacy repeated `](n](y` insertions to a single canonical marker.
  - resolves runaway forms like `!y!](n](y](n](y...` to `!y!](n](y...`.

- Fixed global L-stem geminate placement in verbal analyses:
  - added `VerbLStemGeminationFixer` (`pipeline/steps/verb_l_stem_gemination.py`) to move stem-internal doubled radicals from tail position to stem position (for example `!t!qṭ[ṭ:l` -> `!t!qṭṭ[:l`).
  - wired step into pipeline between `verb-pos-stem` and `verb-stem-suffix-marker`.
- Improved parser generation parity for L stems in `scripts/refine_results_mentions.py`:
  - `analysis_for_entry` now expands terminal gemination for L-stem forms when the surface explicitly shows the doubled radical.
- Added regression coverage in:
  - `tests/test_refine_results_mentions.py`,
  - `tests/test_refinement_steps.py`,
  - `tests/test_tablet_parsing_pipeline.py`.

- Fixed legacy prefixed III-aleph verb rows that were encoded without preformative and aleph-contraction markers (e.g. `ḫṭʔ[u`):
  - added `PrefixedIIIAlephVerbFixer` (`pipeline/steps/prefixed_iii_aleph_verb.py`) to normalize to reconstructable form (`!t!ḫṭ(ʔ[&u`) from row-local evidence (`surface`, `POS`, `DULAT` root).
  - wired step into pipeline before verb stem enrichment/assimilation steps.
- Improved generation parity in `scripts/refine_results_mentions.py`:
  - prefixed III-aleph roots (`/...-ʔ/`) now generate `!preformative!...[&<vowel>` directly, including non-weak roots (e.g. `/ḫ-ṭ-ʔ/`, `/q-r-ʔ/`, `/b-ʔ/`).
- Added regression coverage:
  - `tests/test_refinement_steps.py`,
  - `tests/test_refine_results_mentions.py`,
  - `tests/test_tablet_parsing_pipeline.py`.
- Documented rule in `docs/prefixed_iii_aleph_verb_pipeline.md`.
- Re-ran full tablet pipeline and reports; target rows like `148130 tḫṭu` now normalize to `!t!ḫṭ(ʔ[&u`.

- Fixed Š-stem non-prefixed verb tail reconstruction bug that produced spurious duplicated final letters (e.g. `]š]qrb[b`):
  - `scripts/refine_results_mentions.py::analysis_for_entry` now computes non-prefixed verbal tails against `stem-marker + stem` when present, not just bare stem length.
  - This prevents extra-tail output for surface-aligned forms like `šqrb` (`]š]qrb[`).
- Added a global cleanup rule in `SurfaceReconstructabilityFixer`:
  - removes pure-letter tails after `[` when the analysis head already reconstructs the full surface (non-prefixed forms),
  - fixes existing corpus rows without manual `/out` edits.
- Added regression coverage:
  - `tests/test_refine_results_mentions.py`,
  - `tests/test_surface_reconstructability_fixer.py`.
- Re-ran full pipeline across all tablets and regenerated reports to apply the fix globally.

- Added global N-stem assimilated nun enforcement for prefixed verb forms:
  - new step `VerbNStemAssimilationFixer` (`pipeline/steps/verb_n_stem_assimilation.py`) inserts `](n]` after verbal preformatives for `vb N` rows where assimilated `n` is not visible.
  - example normalization: `!t!ṯbr[` -> `!t!](n]ṯbr[`.
- Added matching linter error in `linter/lint.py`:
  - `Prefixed N-stem forms should encode assimilated nun as '](n]'`.
- Added regression coverage in:
  - `tests/test_refinement_steps.py`,
  - `tests/test_linter_warning_predicates.py`,
  - `tests/test_linter_verb_pos_stem.py`,
  - `tests/test_tablet_parsing_pipeline.py`.
- Documented the rule pipeline in `docs/n_stem_assimilated_n_pipeline.md`.

- Fixed DULAT gloss compaction for comma-bearing parenthetical translations:
  - `scripts/refine_results_mentions.py::compact_gloss` now splits only on top-level commas (outside `()` / `[]`),
  - prevents truncation like `"(one"` for `ảlp (II)` and preserves `"(one, a) thousand"`.
- Added regression coverage in `tests/test_refine_results_mentions.py`:
  - `test_compact_gloss_keeps_parenthetical_comma`,
  - `test_compact_gloss_still_splits_top_level_comma`.
- Re-ran full reproducible bootstrap+refine+instruction+steps pipeline across all tablets (`KTU *.tsv`, `278` targets), regenerating `out/*.tsv` and `reports/*`.

- Added parser enforcement for POS-implied verbal stem suffix markers:
  - new step `VerbStemSuffixMarkerFixer` (`pipeline/steps/verb_stem_suffix_marker.py`) inserts required `:d`, `:l`, `:r`, `:pass` from POS stem labels (`vb D/L/R/*pass`),
  - step is wired after `VerbPosStemFixer` in `pipeline/tablet_parsing.py`.
- Aligned linter enforcement and stem consistency:
  - new POS-driven error when required markers are missing (`Verb stem marker(s) required by POS but missing in analysis: ...`),
  - extended stem compatibility checks for `:r`, `tD/tL`, and `Lpass`.
- Added regression coverage:
  - `tests/test_refinement_steps.py`,
  - `tests/test_linter_warning_predicates.py`,
  - `tests/test_linter_verb_pos_stem.py`,
  - `tests/test_tablet_parsing_pipeline.py`.
- Documented the rule as a reproducible pipeline strategy in `docs/verb_stem_suffix_marker_pipeline.md`.
- Re-ran the full parsing pipeline over all tablets (`278` targets) with safeguard override for the known high-churn duplicate-pruning stage, then regenerated `out/*.tsv` and `reports/*`.

- Fixed fallback `¶ Forms:` token cleaning to preserve non-ASCII transliteration letters (notably `ś`) instead of stripping them into false short keys:
  - `pipeline/config/dulat_entry_forms_fallback.py` now normalizes fallback form tokens via Unicode-letter filtering (`isalpha`) and keeps `-` where present.
  - Prevents spurious fallback keys like `wm`/`wt` derived from valid forms such as `śśwm`/`śśwt`.
- Aligned DULAT exact-surface matching paths to the same Unicode-letter normalization policy:
  - `pipeline/steps/dulat_gate.py`,
  - `pipeline/steps/verb_pos_stem.py`.
- Added regression coverage:
  - `tests/test_dulat_entry_forms_fallback.py`,
  - `tests/test_bootstrap_tablet_labeling.py`,
  - `tests/test_dulat_gate_plurale_tantum.py`.
- Re-ran full reproducible bootstrap+refine+instruction+steps pipeline across all tablets (`KTU *.tsv`, `278` targets), regenerating `out/*.tsv` and `reports/*`.
- Verified removal of the incorrect horse mapping for `wm`:
  - `152680` (`KTU 1.104.tsv`), `149498` (`KTU 1.67.tsv`), `139306` (`KTU 1.4.tsv`) no longer resolve to `s:śs/św`.

- Added provenance comments for redirect-derived reconstructions:
  - new step `pipeline/steps/redirect_reconstruction_comment.py` marks non-`→` rows in redirect ambiguity groups with `Based on DULAT reconstruction.`,
  - wired into pipeline after variant unwrapping so comments are applied per row (not to the whole packed group),
  - preserved existing comments and prevented duplicate insertions.
- Added tests in `tests/test_redirect_reconstruction_comment.py`.

- Fixed redirect-derived Š-initial verb reconstruction when DULAT target is a bare root:
  - `scripts/refine_results_mentions.py::analysis_for_entry` now handles redirect-restored verbs where surface is `š + root` but target lemma is bare (for example `/b-ʕ-r/`),
  - emits `]š]...[` instead of fallback `...[last-radical]` tails (for example `šbˤr` no longer becomes `bˤr(I)[r`; now `]š]bˤr(I)[`).
- Added regression test in `tests/test_refine_results_mentions.py`:
  - `test_redirect_entry_restores_initial_sh_for_bare_verb_lemma`.
- Re-ran targeted regeneration for all tablets containing `→` entries (38 files) so this redirect-derived verb fix is applied corpus-wide.

- Extended redirect (`→`) restoration to support root targets in `cf.` clauses:
  - `scripts/refine_results_mentions.py::extract_redirect_targets` now recognizes plain `cf. /root/` references (not only `<i>...</i>` targets),
  - redirect expansion now prefers slash-root entries when the target itself is slash-root notation (for example `/y-l-d/`),
  - redirect-derived verb rendering now supports weak-initial `y` -> surface `w` reconstructability (`wld` -> `(y&wld[`).
- Added regression in `tests/test_refine_results_mentions.py`:
  - `test_redirect_entry_resolves_slash_root_target_with_weak_restoration`.
- Re-ran targeted pipeline regeneration for all tablets containing `→` entries (38 files), so redirect-based root restoration is applied corpus-wide.

- Added redirect-aware reconstruction for DULAT `→` entries in refinement:
  - `scripts/refine_results_mentions.py` now parses redirect targets from entry notes (`cf. <i>target</i>`),
  - keeps the original `→` variant (`gloss = ?`) and adds a lexical target variant when resolvable (for example `rdmn` -> `(prdmn/`),
  - enables conservative nominal prefix restoration for redirect-derived variants so reconstructed surface loss is explicit.
- Wired redirect-target resolution into pipeline refinement invocation:
  - `pipeline/tablet_parsing.py` now passes `lemma_map` to `refine_file` / `build_variants`.
- Added regression coverage in `tests/test_refine_results_mentions.py`:
  - `test_redirect_entry_adds_target_restoration_variant` validates dual-row behavior (`→` row + restored lexical row).
- Re-ran targeted regeneration for tablets containing `→` entries to apply the rule deterministically across outputs.

- Fixed prefix-conjugation detection for Š/Št-stem analyses with explicit stem markers:
  - `scripts/refine_results_mentions.py::analysis_for_entry` now matches preformative bodies against both plain stems and marker+stem realizations (`š+root`, `št+root`),
  - restores missing `!preformative!` for forms like `yštḥwyn`, `tštḥwy`, `yšlḥm`,
  - prevents invalid long residual tails (for example `[ḥwyn`) by producing valid short endings (`[n` or empty).
- Added regression tests in `tests/test_refine_results_mentions.py` for:
  - `yštḥwyn` -> `!y!]š]]t]ḥwy(II)[n`,
  - `tštḥwy` -> `!t!]š]]t]ḥwy(II)[`,
  - `yšlḥm` -> `!y!]š]lḥm(I)[`.
- Re-ran targeted regeneration for all tablets containing this error class (33 files, including `KTU 1.1.tsv`, `KTU 1.2.tsv`, `KTU 1.3.tsv`, `KTU 1.4.tsv`, `KTU 1.6.tsv`, `KTU 1.100.tsv`, and relevant `KTU 2.*`/`KTU 3.*` files).

- Fixed contracted prefixed weak-form reconstruction for hidden terminal radicals:
  - `scripts/refine_results_mentions.py::analysis_for_entry` now marks hidden stem-final letters in contracted prefix forms as reconstructed (`(`),
  - example correction: `twtḥ` `/w-ḥ-y/` Gt prefc. now emits `!t!w]t]ḥ(y[` (not `!t!w]t]ḥy[`).
- Added regression update in `tests/test_refine_results_mentions.py` for contracted `twtḥ`.
- Re-ran targeted regeneration for affected tablets:
  - `KTU 1.1.tsv`, `KTU 1.3.tsv`, `KTU 1.7.tsv`.

- Fixed contracted `/n-...-ʔ/` prefix-conjugation verb encoding in parser generation:
  - `scripts/refine_results_mentions.py::analysis_for_entry` now uses DULAT form morphology (`prefc.`) + root shape to encode contracted forms as reconstructable prefix analyses (for example `yšu` -> `!y!(nš(ʔ[&u`, `tšun` -> `!t!(nš(ʔ[&un`, `ytšu` -> `!y!(n]t]š(ʔ[&u`).
  - prevents fallback reductions like `nšʔ[` for these prefixed forms.
- Added regression coverage in `tests/test_refine_results_mentions.py` for `yšu`, `tšan`, and `ytšu`.
- Re-ran targeted tablet regeneration (source->bootstrap->refine->instruction->steps) for all files containing `/n-...-ʔ/` prefixed verb forms:
  - `KTU 1.1.tsv`, `KTU 1.103.tsv`, `KTU 1.119.tsv`, `KTU 1.122.tsv`, `KTU 1.14.tsv`, `KTU 1.15.tsv`, `KTU 1.16.tsv`, `KTU 1.167.tsv`, `KTU 1.17.tsv`, `KTU 1.18.tsv`, `KTU 1.19.tsv`, `KTU 1.2.tsv`, `KTU 1.23.tsv`, `KTU 1.3.tsv`, `KTU 1.4.tsv`, `KTU 1.40.tsv`, `KTU 1.41.tsv`, `KTU 1.5.tsv`, `KTU 1.6.tsv`, `KTU 1.92.tsv`, `KTU 2.31.tsv`, `KTU 2.82.tsv`, `KTU 3.19.tsv`.

- Fixed global reverse-mention disambiguation drift for tablets using compact section separators:
  - updated `scripts/refine_results_mentions.py::parse_separator_ref` to support both `KTU x.y COL:line` and `KTU x.y line` separator formats,
  - restored DULAT reverse-mention scoring for no-column tablets (for example `# ... KTU 1.101 5` -> `CAT 1.101:5`),
  - added regression tests in `tests/test_refine_results_mentions.py` for separator parsing and mention-driven DN selection.
- Added global DULAT form-text alias overrides for known source-table form typos:
  - new `pipeline/config/dulat_form_text_overrides.py`,
  - wired into bootstrap/refine loaders, linter loader, and verb stem index so form aliases are applied consistently across parser and linter.
- Fixed verb analysis reconstructability for prefixed forms with residual consonantal tails:
  - `scripts/refine_results_mentions.py::analysis_for_entry` now preserves trailing form letters after the stem (for example `tlsmn` -> `!t!lsm[n`).
- Extended tests for the new behavior:
  - `tests/test_bootstrap_tablet_labeling.py`,
  - `tests/test_refine_results_mentions.py`,
  - `tests/test_linter_dulat_form_morph_overrides.py`,
  - `tests/test_refinement_steps.py` (`VerbPosStemFixerTest` alias coverage).
- Re-ran the full parser pipeline across all tablets (`278` files) with explicit all-target bootstrap+refine+instruction+step passes and regenerated lint reports, so `out/` reflects only reproducible rule-based transformations.
- Fixed global prefixed-verb preformative detection for contracted weak forms:
  - `scripts/refine_results_mentions.py::analysis_for_entry` now recognizes prefixed forms by stem/body structural matching instead of raw markerized length checks,
  - preserves `!preformative!` for contracted prefixed realizations (for example `twtḥ` -> `!t!w]t]ḥy[`).
- Added regression test coverage for the contracted prefixed case in `tests/test_refine_results_mentions.py`.
- Re-ran full all-tablet bootstrap+refine+instruction+step pipeline after the fix (`278` targets), regenerating `out/*.tsv` and lint reports from rules only.
- Corrected DULAT form-morph override for `tḥm` suffixed forms:
  - added `("tḥm", "", "tḥmk", "sg.") -> "suff."` in `pipeline/config/dulat_form_morph_overrides.py`,
  - propagated to parser/linter loaders (including `scripts/refine_results_mentions.py`) so `tḥmk` is parsed as `tḥm/+k` corpus-wide.
- Added reproducible unresolved-surface override for `ḫršnr` in `data/generic_parsing_overrides.tsv`:
  - now normalized to `ḫršn&r/ | ḫršn (I) | n. m. | (divine) mountain` with UDB note.
- Added regression coverage:
  - `tests/test_linter_dulat_form_morph_overrides.py`,
  - `tests/test_dulat_gate_plurale_tantum.py`,
  - `tests/test_refine_results_mentions.py`,
  - `tests/test_refinement_steps.py` (`GenericParsingOverrideFixerTest` default override assertion).
- Re-ran targeted pipeline regeneration for affected tablets:
  - `KTU 1.1.tsv`, `KTU 1.3.tsv`, `KTU 1.4.tsv`, `KTU 2.36.tsv`, `KTU 2.77.tsv`, `KTU 2.83.tsv`.
- Extended III-aleph normalization to plural `-m` forms using exact DULAT form morphology (`pl.`):
  - `pipeline/steps/iii_aleph_case_fixer.py` now rewrites III-aleph plural forms to convention-aligned encodings:
    - oblique plural: `... (u&i/m` (e.g. `iqnim`),
    - same-vowel plural: `... (u&/m` (e.g. `rpum`).
  - wired gate-backed morphology checks into pipeline instantiation (`pipeline/tablet_parsing.py`).
- Added regression coverage in `tests/test_iii_aleph_case_fixer.py` for both oblique and same-vowel plural `-m` III-aleph cases.
- Re-ran targeted pipeline regeneration for all detected III-aleph plural `-m` candidates:
  - `KTU 1.1.tsv`, `KTU 1.161.tsv`, `KTU 1.20.tsv`, `KTU 1.21.tsv`, `KTU 1.22.tsv`,
    `KTU 1.3.tsv`, `KTU 1.4.tsv`, `KTU 1.6.tsv`, `KTU 1.7.tsv`, `KTU 1.82.tsv`, `KTU 2.73.tsv`.

- Replaced deletion-style variant pruning with linguistics-based reconstructability fixes driven by DULAT form evidence and Tagging conventions:
  - `FeminineTSingularSplitFixer` now handles feminine surface forms of masculine lemmas (for example `pḥl/` + `pḥlt` -> `pḥl/t`),
  - added reconstructable aleph substitution in `AlephPrefixFixer` (`ʔbd[` -> `(ʔ&abd[`),
  - `DulatMorphGate` now treats dual form morphology as split-eligible for nominal `-m` endings.
- Added new targeted parser steps:
  - `ToponymDirectionalHFixer` (`pipeline/steps/toponym_directional_h.py`) for TN `-h` directional/enclitic encoding (`.../` -> `.../~h`),
  - `DeicticFunctorEncliticMFixer` (`pipeline/steps/deictic_functor_enclitic_m.py`) for deictic functor extended `-m` forms (`hl` -> `hl~m` when attested),
  - `NominalFormMorphPosFixer` (`pipeline/steps/nominal_form_morph_pos.py`) to enrich nominal POS with form-level feminine/dual markers.
- Extended linter parity (`linter/lint.py`):
  - no `Suffix form without '+'` warning for `~`-encoded enclitics,
  - allow feminine noun POS when exact DULAT surface morphology is feminine,
  - normalize nominal number markers (`sg./du./pl.`) during POS-vs-DULAT validation.
- Added regression coverage:
  - `tests/test_nominal_form_morph_pos.py`,
  - `tests/test_toponym_directional_h.py`,
  - `tests/test_deictic_functor_enclitic_m.py`,
  - `tests/test_linter_form_gender_match.py`,
  - `tests/test_linter_pos_normalization.py`,
  - plus updates to `tests/test_feminine_t_singular_split.py`, `tests/test_refinement_steps.py`, `tests/test_dulat_gate_plurale_tantum.py`, and `tests/test_linter_warning_predicates.py`.
- Re-ran full parser + refinement pipeline over all `out/KTU *.tsv` files (278 tablets) with `--allow-large-step-changes`, regenerating `reports/*`.
- Fixed false feminine detection from `suff.` morphology tokens:
  - parser steps now require token-level `f.` morphology markers (not substring matches),
  - linter feminine-form override now also uses token-level morphology parsing.
- Extended `DulatMorphGate` with `token_genders(...)` and updated `NominalFormMorphPosFixer` to correct false `n. f.` assignments back to `n. m.` when token gender is unambiguously masculine and exact form morphology is non-feminine (e.g. `ab/+n` for `ảb`).
- Refined dual POS enrichment in `NominalFormMorphPosFixer`: `du.` is now added only for unambiguous dual-only surfaces, and removed when the same surface is explicitly `sg.`/`pl.`-competing (e.g. `ỉl` no longer forced to `n. m. du.` from `du., cstr.` overlap).
- Added regression tests for the `suff.` vs `f.` collision and token-gender correction:
  - `tests/test_nominal_form_morph_pos.py`,
  - `tests/test_dulat_gate_plurale_tantum.py`,
  - `tests/test_linter_form_gender_match.py`.
- Added source-level DULAT form-morph overrides for known table-parsing errors in `ỉl (I)` construct forms:
  - new `pipeline/config/dulat_form_morph_overrides.py`,
  - remaps `du., cstr.` to `sg., cstr.` for `ỉl` and to `pl., cstr.` for `ỉly`/`-y`.
- Wired DULAT form-morph overrides into both parser and linter loaders:
  - `pipeline/steps/dulat_gate.py`,
  - `linter/lint.py`.
- Refined `NominalFormMorphPosFixer` to remove stale `du.` when exact-surface DULAT morphology is explicitly non-dual (for example `pl., cstr.`).
- Added regression coverage:
  - `tests/test_linter_dulat_form_morph_overrides.py`,
  - updates in `tests/test_dulat_gate_plurale_tantum.py`,
  - updates in `tests/test_nominal_form_morph_pos.py`.
- Re-ran only `nominal-form-morph-pos` over all `out/KTU *.tsv` files; 3 row updates (`KTU 2.16.tsv`, `KTU 3.10.tsv`, `KTU 3.20.tsv`).
- Global rollback/correction for post-`c005507` destructive output drift:
  - restored all `out/KTU *.tsv` files to pre-regression baseline (`1d1775a`),
  - re-applied only safe form-driven nominal POS refinement (`nominal-form-morph-pos`) corpus-wide with current DULAT overrides (`415` row updates in `112` files).
- Updated pipeline execution strategy for `--include-existing` reprocessing:
  - existing `out/*.tsv` files are now preserved through bootstrap/refine/instruction phases,
  - bootstrap/refine/instruction run only for targets without an existing output file,
  - refinement steps still run over all selected targets.
- Added pipeline regression coverage for target partitioning:
  - `tests/test_tablet_parsing_pipeline.py::test_partition_targets_for_bootstrap_preserves_existing_outputs`.

- Reverted noun-side POS coercion in `l + noun` compound-preposition passes so suffix-friendly noun payloads are retained:
  - `L_PN_PREP_CANONICAL_PAYLOADS` now keeps `pn*` payloads as `n. m. pl. tant.` (not `prep.`),
  - `L_BODY_COMPOUND_PREP_RULES` now keeps `pˤn` as `n. f.` and `ẓr` as `n. m.` (not `prep.`),
  - `LKbdCompoundPrepDisambiguator` now emits `kbd(I)` as `n.` with gloss `within`.
- Updated linter parity in `linter/lint.py` to enforce the same noun-side payload policy and refreshed warning messages accordingly.
- Added/updated regression coverage for parser+linter alignment:
  - `tests/test_l_preposition_bigram_context.py`,
  - `tests/test_l_body_compound_prep.py`,
  - `tests/test_l_kbd_compound_prep.py`,
  - `tests/test_linter_l_preposition_bigram_context.py`,
  - `tests/test_linter_l_body_compound_prep.py`,
  - `tests/test_linter_l_kbd_compound_prep.py`.
- Applied only targeted steps across all `out/KTU *.tsv` files:
  - `l-kbd-compound-prep` (`14` row updates),
  - `l-body-compound-prep` (`48` row updates),
  - `l-preposition-bigram-context` (`21` row updates).

- Added `BaalVerbalSlashFixer` (`pipeline/steps/baal_verbal_slash.py`) and wired it into `pipeline/tablet_parsing.py` after `BaalLabourerKtu1Fixer`.
- New rule: for verbal `/b-ʕ-l/` readings, normalize analysis payloads from bare `...[` to canonical `...[/` (for example `bˤl[` -> `bˤl[/`, `!y!bˤl[` -> `!y!bˤl[/`).
- Updated `BaalLabourerKtu1Fixer` to emit canonical retained verbal variant `bˤl[/` and accept both legacy and canonical target payloads.
- Added linter parity:
  - new predicate `row_has_baal_verbal_missing_slash` in `linter/lint.py`,
  - new error when `/b-ʕ-l/` variants are encoded without `[/`.
- Added regression coverage:
  - parser step tests in `tests/test_refinement_steps.py` (`BaalVerbalSlashFixerTest`),
  - linter predicate tests in `tests/test_linter_warning_predicates.py`,
  - lint integration tests in `tests/test_linter_baal_verbal_slash.py`.
- Documented the strategy in `docs/baal_verbal_slash_pipeline.md`.
- Added `VerbPosStemFixer` (`pipeline/steps/verb_pos_stem.py`) and wired it into `pipeline/tablet_parsing.py` after `YdkContextDisambiguator` and before final `TsvSchemaFormatter`.
- New rule: enrich verbal POS in column 5 from exact DULAT form morphology stems (for example `vb` -> `vb G`, `vb` -> `vb Gt`, `vb` -> `vb G/Š`), while leaving non-verb and `vb. n.` rows unchanged.
- Added linter parity warning in `linter/lint.py`: when exact-surface verb stems are attested in DULAT but POS lacks a stem label (`Verb POS should include stem label(s): ...`).
- Added regression coverage:
  - parser step tests in `tests/test_refinement_steps.py` (`VerbPosStemFixerTest`),
  - linter regression tests in `tests/test_linter_verb_pos_stem.py`,
  - pipeline ordering guard update in `tests/test_tablet_parsing_pipeline.py`.
- Documented strategy in `docs/verb_pos_stem_pipeline.md`.

## 2026-02-24

- Added `VariantRowUnwrapper` (`pipeline/steps/variant_row_unwrapper.py`) and wired it into `pipeline/tablet_parsing.py` as the final content step before schema formatting.
- New output policy for `out/*.tsv`: one parsing option per row (no semicolon-packed variant payloads in col3-col6), with repeated `id`+`surface` across option rows.
- `VariantRowUnwrapper` formalized behavior:
  - split col3-col6 semicolon variants into aligned one-option rows,
  - preserve `col1` (`id`), `col2` (`surface`), and `col7` (`comments`) per emitted row,
  - reuse singleton col4/col5/col6 payload across emitted rows when needed,
  - drop duplicate emitted options with identical `(id, surface, col3, col4, col5, col6)`.
- Added linter enforcement in `linter/lint.py`:
  - error on packed semicolon variants in `out/*.tsv`,
  - error on duplicate unwrapped payload rows (`id`+`surface`+`col3`-`col6`),
  - context-sequence lint checks now collapse variant-expanded rows to one token stream entry per `(id, surface)`.
- Added regression tests:
  - `tests/test_variant_row_unwrapper.py`,
  - `tests/test_linter_unwrapped_rows.py`.
- Documented strategy in `docs/variant_row_unwrapper_pipeline.md`.
- Applied only `VariantRowUnwrapper` over `out/KTU 1.*.tsv` (`4,778` source rows rewritten in `133` files); packed variant rows in col3-col6 are now `0`.
- Follow-up fix for `k`-option alignment after unwrapping:
  - `VariantRowUnwrapper` now preserves explicit empty semicolon slots and trims only trailing empty slots,
  - added non-empty-anchor projection for gloss slots when legacy packed rows encode alignment empties in POS but not gloss (for example `k` override rows with `;;POS...` + compact gloss list),
  - added regression test `test_preserves_empty_slot_alignment_for_k_variants` in `tests/test_variant_row_unwrapper.py`.
- Re-applied only `VariantRowUnwrapper` from pre-unwrapped baseline (`6e8a89e`) across `out/KTU 1.*.tsv`; user-flagged rows (for example `135829` / `143662`) now map `k(III)` -> `when`, `k(I)` -> `like`, `k(II)` -> `yes` without shifted POS/gloss.
- Added `UnwrappedDuplicatePruner` (`pipeline/steps/unwrapped_duplicate_pruner.py`) after variant unwrapping to remove duplicated option rows with identical `(id, surface, col3, col4, col5, col6)` payload.
- Added regression coverage for duplicate pruning in `tests/test_unwrapped_duplicate_pruner.py`.
- Expanded pipeline scope defaults from `KTU 1.*.tsv` to `KTU *.tsv` (`pipeline/tablet_parsing.py`) and added `--source-glob` to `scripts/run_tablet_parsing_pipeline.py` for explicit family-scoped runs.
- Added pipeline test coverage for default all-family target selection (`tests/test_tablet_parsing_pipeline.py`).
- Applied the post-`c7ebe6f` instruction + refinement chain across all tablet families (`KTU *.tsv`) and regenerated lint reports; packed semicolon rows in `col3`-`col6` are now `0` corpus-wide and duplicate unwrapped payload rows are `0` corpus-wide.
- Corrective rollback after `7afe8cf` output overreach:
  - restored `out/KTU *.tsv` and `reports/*` to pre-commit state to preserve researcher comments and approved edits,
  - retained the code-level `ydk` parser/linter fixes from `7afe8cf`,
  - re-applied only the targeted context result in `out/KTU 1.22.tsv` (`146856` collapsed to `yd(II)/+k= | yd (II) | n. m. | love`).
- Added `LNegationVerbContextPruner` (`pipeline/steps/l_negation_verb_context.py`) and wired it into `pipeline/tablet_parsing.py` after unwrapping.
  - Rule: keep `l(II)` (`adv.`, `no/not`) only when the following token-group is verbal; otherwise prune `l(II)` from ambiguous `l` groups.
  - Guard: if `l(II)` is the only analysis row for a token, leave it unchanged.
- Added linter context warning in `linter/lint.py` for non-verbal `l(II)` usage: `l(II) ('no/not') should be used only before verbal forms`.
- Added tests:
  - `tests/test_l_negation_verb_context.py`,
  - `tests/test_linter_l_negation_context.py`,
  - updated `tests/test_tablet_parsing_pipeline.py` ordering guard.
- Applied only this targeted step across `out/KTU *.tsv` (`835` rows pruned in `163` files), including `out/KTU 1.6.tsv` `140451` (removed `l(II)` before `bˤl`).
- Follow-up exception refinement for DULAT-attested non-verbal `l(II)` contexts:
  - added shared exception matcher `pipeline/config/l_negation_exception_refs.py` for `KTU/CAT 1.3 IV:5`, `KTU/CAT 4.348:1`, and `KTU/CAT 4.213:2-23`,
  - updated `LNegationVerbContextPruner` to force a single `l(II)` reading in these refs (including restoration when historical passes already pruned `l(II)`),
  - updated linter behavior to enforce this exception-specific single-`l(II)` rule while suppressing the generic non-verbal warning in those refs,
  - added regression tests `tests/test_l_negation_exception_refs.py` and expanded parser/linter `l(II)` context tests.
- Added `l(III)` / `l(IV)` contextual disambiguation layer from DULAT reference sets:
  - new shared reference matcher `pipeline/config/l_functor_vocative_refs.py` (supports both `KTU x.y Z:n` and `KTU x.y n` separator styles),
  - new parser step `LFunctorVocativeContextDisambiguator` (`pipeline/steps/l_functor_vocative_context.py`) wired after `l-negation-verb-context`,
  - context policy:
    - `l(III)` refs force single `l(III)`,
    - `l(IV)` refs force single `l(IV)` only before non-verbal next tokens,
    - overlap refs (e.g. `KTU 1.17 I:23`) resolve by next-token verbality (`vb` -> `III`, non-`vb` -> `IV`).
- Extended linter parity in `linter/lint.py` to enforce the same `l(III)`/`l(IV)` context constraints with dedicated warnings.
- Added regression tests:
  - `tests/test_l_functor_vocative_refs.py`,
  - `tests/test_l_functor_vocative_context.py`,
  - `tests/test_linter_l_functor_vocative_context.py`,
  - updated pipeline ordering guard in `tests/test_tablet_parsing_pipeline.py`.
- Documented the strategy in `docs/l_functor_vocative_context_pipeline.md`.
- Applied only `l-functor-vocative-context` over `out/KTU *.tsv`: 124 row updates across 15 files (first pass 112 + format-variant pass 12), including `KTU 1.24`, `KTU 2.61`, and `KTU 2.72` section-style variants.
- Follow-up fix for over-forcing `l(III)/l(IV)`:
  - made `l` context reference keys section-aware in `pipeline/config/l_functor_vocative_refs.py` so Roman-column refs are not conflated (for example `KTU 1.4 I:23` vs `KTU 1.4 VII:23`),
  - added parser/linter regression tests for this collision class,
  - reapplied the corrected `l-functor-vocative-context` pass after restoring the previously over-pruned output files, preserving `l(I)` where no section-exact forcing is attested.
- Added `l + kbd(I)` compound-preposition normalization:
  - new parser step `LKbdCompoundPrepDisambiguator` (`pipeline/steps/l_kbd_compound_prep.py`) wired after `l-functor-vocative-context`,
  - context rule collapses `l` + `kbd` pairs (when `kbd(I)` is available) to single rows: `l(I)` and `kbd(I)/` with `POS=prep.` and `gloss=within`,
  - added linter parity warning for non-canonical `l kbd` payloads and regression tests for parser/linter behavior,
  - documented strategy in `docs/l_kbd_compound_prep_pipeline.md`.
- Added two additional high-frequency `l`/`k` bigram context refinements:
  - `LBodyCompoundPrepDisambiguator` (`pipeline/steps/l_body_compound_prep.py`) for `l + pˤn` and `l + ẓr` compound prepositions, collapsing to canonical single-row payloads with prepositional POS/gloss;
  - `KFunctorBigramContextDisambiguator` (`pipeline/steps/k_functor_bigram_context.py`) forcing `k(III)` in selected verb-leading bigrams (`yraš`, `tld`, `yṣḥ`, `yiḫd`, `ygˤr`) when the second token is verbal.
- Added shared config files for these context sets:
  - `pipeline/config/l_body_compound_prep_rules.py`,
  - `pipeline/config/k_functor_bigram_surfaces.py`.
- Added linter parity warnings for both new context layers and corresponding regression tests.
- Documented both strategies:
  - `docs/l_body_compound_prep_pipeline.md`,
  - `docs/k_functor_bigram_context_pipeline.md`.
- Added `LPrepositionBigramContextDisambiguator`
  (`pipeline/steps/l_preposition_bigram_context.py`) for high-confidence `l + X`
  contexts:
  - force single `l(I)` before `arṣ`, `špš`, `mlkt`, `ṣpn`, `il`, `kḥṯ`,
    `ršp`, `inš`, `bˤlt`, `ˤṯtrt`, `ˤpr`,
  - force `l(I) + bˤl(II)` outside `KTU 4.*`,
  - normalize lexicalized `l pn*` prepositions (`pn`, `pnm`, `pnh`, `pnk`,
    `pny`, `pnwh`) to canonical prepositional payloads with gloss `in front`.
- Added shared config for this context layer:
  - `pipeline/config/l_preposition_bigram_rules.py`.
- Extended linter parity with warnings for:
  - non-single `l(I)` in the targeted `l + X` bigrams,
  - non-collapsed `l bˤl` outside `KTU 4.*`,
  - non-canonical lexicalized `l pn*` prepositional payloads.
- Added regression tests:
  - `tests/test_l_preposition_bigram_context.py`,
  - `tests/test_linter_l_preposition_bigram_context.py`,
  - updated step-order guard in `tests/test_tablet_parsing_pipeline.py`.
- Documented strategy in `docs/l_preposition_bigram_context_pipeline.md`.

- Added `SuffixPayloadCollapseFixer` (`pipeline/steps/suffix_payload_collapse.py`) and wired it into `pipeline/tablet_parsing.py` after suffix normalization to collapse clitic-linked DULAT payloads to host-lexeme metadata.
- Rule: when `col3` already encodes suffix/enclitic markers (`+`, `~`, or bracketed clitic tails), strip `col4` suffix payload segments (`, -x ...`) and trim aligned suffix-function/suffix-gloss tails in `col5`/`col6`.
- Added linter support in `linter/lint.py` for this pattern (`variant_has_suffix_payload_linked_dulat`), warning when clitic-bearing analyses still link suffix payload lexemes in `col4`.
- Added regression coverage:
  - `tests/test_suffix_payload_collapse.py`,
  - `tests/test_linter_suffix_payload.py`,
  - expanded `tests/test_linter_warning_predicates.py`.
- Documented the strategy in `docs/suffix_payload_collapse_pipeline.md`.
- Re-ran only `SuffixPayloadCollapseFixer` across `out/KTU 1.*.tsv` outputs (`831` rows updated in `139` files), including `out/KTU 1.6.tsv` row `140617` (`g/+h | g | n. m. | (loud) voice`).

- Added `SuffixParadigmNormalizer` (`pipeline/steps/suffix_paradigm_normalizer.py`) and wired it into `pipeline/tablet_parsing.py` directly after `SuffixCliticFixer` to enforce canonical suffix/enclitic marker encoding in col3.
- Normalization rule: remove homonym numerals from pronominal suffix/enclitic segments while preserving marker and `=` (for example `+n(I)` -> `+n`, `+h(II)` -> `+h`, `+ny(III)=` -> `+ny=`, `~n(IV)` -> `~n`, `[n(II)=` -> `[n=`).
- Extended linter suffix marker validation in `linter/lint.py`: homonym numerals on marker slots are now flagged across the full pronominal suffix set (not only `n`), with updated warning text.
- Added regression coverage:
  - `tests/test_suffix_paradigm_normalizer.py`,
  - expanded `tests/test_linter_warning_predicates.py` for generalized marker checks.
- Documented the strategy in `docs/suffix_paradigm_pipeline.md`.
- Re-ran only `SuffixParadigmNormalizer` over current `out/KTU 1.*.tsv` outputs (`395` rows updated in `139` files), including user-facing `KTU 1.16` fixes (`143222`, `143578`, `143835`, `144119`, `144123`).

- Added `PronounClosureFixer` (`pipeline/steps/pronoun_closure.py`) and wired it into `pipeline/tablet_parsing.py` to remove noun-style trailing `/` from pronoun variants (for example `hw/` -> `hw`).
- Added morphology-aware `NominalCaseEndingYHFixer` (`pipeline/steps/nominal_case_ending_yh.py`) and wired it into `pipeline/tablet_parsing.py` to normalize noun/adjective terminal case endings `...y/` / `...h/` to explicit `/y` / `/h` when DULAT surface-form evidence supports it (for example `umy/` -> `um/y`).
- Extended `DulatMorphGate` with `surface_morphologies(token, surface)` for exact token+surface morphology lookup and used it as the gate for the new nominal case-ending step.
- Added linter warning support in `linter/lint.py` for pronoun rows that still use noun-style `/` closure.
- Added regression tests:
  - `tests/test_nominal_case_ending_yh.py`,
  - `tests/test_pronoun_closure.py`,
  - `tests/test_linter_pronoun_closure.py`,
  - extended `tests/test_dulat_gate_plurale_tantum.py` with `surface_morphologies` coverage.
- Re-ran only the new targeted refinement steps over current `out/KTU 1.*.tsv` outputs (`pronoun-closure`: `94` rows; `nominal-case-ending-yh`: `159` rows), including requested fixes in `out/KTU 1.6.tsv` (`140849`: `hw`, `141287`/`141303`: `um/y`).

- Added `IIIAlephCaseFixer` (`pipeline/steps/iii_aleph_case_fixer.py`) and wired it into `pipeline/tablet_parsing.py` to normalize III-aleph noun/adjective case-vowel encoding using `(u|i|a` + `/&u|&i|&a`.
- Added linter warning support for missing III-aleph case encoding in `linter/lint.py`:
  - detects stem-matching final-vowel noun/adjective variants that omit `/&` encoding and do not reconstruct surface.
- Added regression tests:
  - `tests/test_iii_aleph_case_fixer.py`,
  - `tests/test_linter_iii_aleph_case.py`.
- Documented strategy in `docs/iii_aleph_case_pipeline.md`.
- Re-ran only `IIIAlephCaseFixer` across `out/KTU *.tsv` (278 files scanned, 52 row updates), including `rpủ -> rpi`, `ỉqnủ -> iqni`, `nnủ (I) -> nni`, `ṣbủ (II) -> ṣba`, and `llủ -> lla/lli`.
- Corpus linter snapshot after this pass: reconstructability issues reduced from `4219` to `4164` (delta `-55`); III-aleph style warnings: `0`.

- Follow-up reconstructability pass for feminine `-t` and `ỉlt (I)` allographs:
  - added `ỉlt (I)` surface-`h` rewrites in `SurfaceReconstructabilityFixer` (`ilh -> il(t(I)/&h`, `ilht -> il(t(I)/&ht`) so `col3` reconstructs `col2`,
  - normalized sg/pl-ambiguous `ảṯt` and `ṯảt` surface forms from forced `/t=` to `/t` in targeted rows (`aṯ(t/t`, `ṯa(t/t`).
- Extended regression coverage in `tests/test_surface_reconstructability_fixer.py` for `ilh`, `ilht`, `aṯt`, and `ṯat`.
- Re-ran only `SurfaceReconstructabilityFixer` across `out/KTU *.tsv` (278 files scanned, 39 row updates), including user-flagged `153291`, `143704`, `153565`, and `153971`.

- Added `SurfaceReconstructabilityFixer` (`pipeline/steps/surface_reconstructability_fixer.py`) and wired it into `pipeline/tablet_parsing.py` before generic overrides to repair known surface/analysis mismatch classes in a dedicated pass.
- Implemented targeted reconstructability rewrites for user-flagged classes:
  - `thmt` singular ambiguity expansion (`thm(t/t; thm/t` with aligned DULAT/POS/gloss),
  - `thmtm` dual reconstruction (`thm(t/tm`),
  - `mtm` aligned variant repairs (`mt(II)/~m`, `mt[~m`, `mt(I)/m`, `mt(III)/m`),
  - `bnwt`/`bnwth` allographs (`bn&w(t(II)/t=`, `bn&w(t(II)/t=+h`),
  - `ymm`/`ymt`/`ymy` nominal allographs (`ym(I)/m`, `ym(I)/t=`, `ym(I)&y/`).
- Updated linter feminine `/t=` enforcement in `linter/lint.py` to skip plural-ending warnings when the same DULAT surface is explicitly singular+plural ambiguous (for example `thmt` with both `sg.` and `pl.` evidence).
- Added regression tests:
  - `tests/test_surface_reconstructability_fixer.py`,
  - `tests/test_linter_feminine_plural_t_ambiguous.py`.
- Documented the strategy in `docs/surface_reconstructability_pipeline.md`.
- Re-ran only `SurfaceReconstructabilityFixer` across `out/KTU *.tsv` (278 files scanned, 10 incremental row updates), including user-flagged `135723`, `138684`, `154087`, `152088`, `152470`.

- Added curated DULAT exclusions for automatic lexeme-final `-m` plurale-tantum classification (`pipeline/config/plurale_tantum_m_overrides.py`): `ḥlm (II)`, `ʕgm`, `ỉštnm`.
- Applied the same exclusion logic in both parser gate (`pipeline/steps/dulat_gate.py`) and linter (`linter/lint.py`) so `pl. tant.` expectations stay consistent.
- Extended non-plurale `-m` repair in `PluraleTantumMFixer` to restore truncated split forms (`ḥl(II)/m` -> `ḥlm(II)/m`) and strip stale `pl. tant.` POS markers even when analysis is already reconstructable.
- Extended feminine `-t` normalization (`pipeline/steps/feminine_t_singular_split.py`) to:
  - repair lexical `-t` in `/t=` variants (`hml/t=` -> `hml(t/t=`),
  - promote lexical `/t` to `/t=` in feminine plural contexts,
  - force `/t=` for curated tokens (`hmlt`, `ṯnt (II)`).
- Added regression coverage for these changes in:
  - `tests/test_dulat_gate_plurale_tantum.py`,
  - `tests/test_linter_plurale_tantum_m.py`,
  - `tests/test_plurale_tantum_m.py`,
  - `tests/test_feminine_t_singular_split.py`.
- Updated strategy docs:
  - `docs/plurale_tantum_m_pipeline.md`,
  - `docs/feminine_t_singular_split_pipeline.md`.
- Re-ran only targeted rules across `out/KTU *.tsv` (`PluralSplitFixer`, `PluraleTantumMFixer`, `FeminineTSingularSplitFixer`): 292 row updates in 69 files, including user-flagged `150689` (`ḥlm (II)` no longer `pl. tant.`) and `155988` (`ṯn(t(II)/t=`).
- Added `PluraleTantumMFixer` (`pipeline/steps/plurale_tantum_m.py`) as a dedicated targeted pass for lexeme-final `-m` plurale-tantum nouns, and wired it into `pipeline/tablet_parsing.py` after `PluralSplitFixer`.
- Extended `DulatMorphGate` (`pipeline/steps/dulat_gate.py`) with `is_plurale_tantum_noun_token(...)` using DULAT form morphology (`pl./du.` non-suffix inventory) to conservatively gate this rule.
- Normalized `col3` and `col5` for targeted rows:
  - enforced lexical + ending split style `...(m/m` (for example `šm(I)/m` -> `šm(m(I)/m`, `nš/m` -> `nš(m/m`, `šˤr/m` -> `šˤr(m/m`),
  - repaired unsplit forms (for example `šmm(I)/` -> `šm(m(I)/m`),
  - added `&y` allograph insertion when required (`šmym` -> `šm&y(m(I)/m`),
  - normalized spurious `+nm` tails in this class (for example `pn/m+nm` -> `pn(m/m`),
  - added `pl. tant.` in POS for targeted noun variants.
- Added dedicated parser tests (`tests/test_plurale_tantum_m.py`) for `šmm`, `šmym`, `šmmh`, `pnm`, `nšm`, `šʕrm`, multi-variant POS alignment, and non-target lemma safety.
- Added linter predicate `analysis_has_missing_lexeme_m_before_plural_split(...)` plus predicate tests (`tests/test_linter_warning_predicates.py`).
- Added linter rule for DULAT-backed lexeme-final `-m` nouns requiring `(m` before `/m` when reconstruction evidence indicates missing lexical `m`.
- Added linter rule for DULAT-backed plurale-tantum `-m` nouns requiring `pl. tant.` in POS, and regression coverage (`tests/test_linter_plurale_tantum_m.py`).
- Fixed a linter variable-clobber bug in `linter/lint.py` (`parts = analysis.split('+')`) that could corrupt downstream POS-column checks inside DB validation.
- Documented the rule workflow in `docs/plurale_tantum_m_pipeline.md`.
- Applied only the new `plurale-tantum-m` step across `out/KTU 1.*.tsv`: 475 rows updated in 78 files, including user-flagged IDs (`9544`, `139911`, `141623`, `146476`) and related `šmmh`/`pnm`/`nšm`/`šʕrm` classes.
- Follow-up fix: narrowed the `plurale-tantum-m` scope to DULAT lemmas that are explicitly lexeme-final `-m` (gate + step), preventing false `pl. tant.` POS promotion on non-`-m` lemmas (for example `pʕn`, `šp`).
- Reapplied only the corrected `plurale-tantum-m` step after restoring `out/KTU 1.*.tsv` to pre-pass state: 123 rows in 53 files updated, preserving intended `-m` targets and reverting over-broad POS changes.
- Extended `PluraleTantumMFixer` for host-drop terminal `-m` cases:
  - normalize `.../m` and `...m/` to `...(m/` when the host surface drops `m` (for example `pn/m; pn` -> `pn(m/; pn`, `pnm/+h` -> `pn(m/+h`),
  - infer missing suffix tails (`+h`, `+k`, `+y`, etc.) only when reconstruction becomes exact (for example `pnm/` -> `pn(m/+h`, `ḥym/` -> `ḥy(m/+k`),
  - normalize overlong `+n...` tails when dropping `n` is required by reconstruction (for example `+ny` -> `+y`).
- Hardened `PluraleTantumMFixer` rewrite safety: apply canonical rewrite only when it reconstructs to `col2`, or preserve already-reconstructable original.
- Extended linter predicate `analysis_has_missing_lexeme_m_before_plural_split(...)` to catch host-drop `-m` mismatches (for example `pnm/+h`, `pn/m`) and updated warning text accordingly.
- Expanded tests for `plurale_tantum_m` and linter predicates with `pnh`, `pn`, `pny`, `ḥyk`, and `+ny` normalization scenarios.
- Updated `docs/plurale_tantum_m_pipeline.md` with the formalized host-drop `-m` strategy, suffix inference, and tail-normalization rules.
- Re-ran only `PluraleTantumMFixer` across the full corpus (`out/KTU *.tsv`) from clean baseline: 36 rows updated in 25 files, including user-flagged `152464`/`152465` and related `143246`, `143400`, `143536`, `144092`, `150081`, `157515`, `160118`.
- Fixed plurale-tantum misclassification for `šlm (II)` by tightening DULAT gate logic: explicit singular morphology (`sg./sing`, including `sg., suff.`) now blocks `pl. tant.` classification in both parser gate (`pipeline/steps/dulat_gate.py`) and linter entry classification (`linter/lint.py`).
- Added regression coverage for this distinction:
  - new gate-level sqlite fixture test `tests/test_dulat_gate_plurale_tantum.py`,
  - parser repair test for `šl(m(II)/m~m; šlm(II)/m -> šlm(II)/~m; šlm(II)/m` in `tests/test_plurale_tantum_m.py`,
  - linter regression test ensuring no forced `pl. tant.` warning for `šlm (II)` with `sg., suff.` evidence in `tests/test_linter_plurale_tantum_m.py`.
- Extended `PluraleTantumMFixer` with a non-target repair path to clean historical false positives for non-plurale `-m` lemmas: restores lexical `m` heads and strips `pl. tant.` from aligned POS slots when reconstruction confirms the repair.
- Re-ran only `PluraleTantumMFixer` across `out/KTU *.tsv`: 40 rows in 19 files repaired for `šlm (II)` (including user-flagged `152787`).
- Tightened plurale-tantum classification to exclude cstr-only plural evidence (`pl., cstr.` without any absolute plural/dual form), fixing `qm` false positives.
- Added regression coverage for this case in parser/linter tests and re-ran only `PluraleTantumMFixer` across `out/KTU *.tsv` (2 rows updated), including user-flagged `136160` (`qm[; qm/`, POS `vb; n. m.`).

## 2026-02-23

- Clarified and simplified `README.md` pipeline-stage documentation for linguist-facing readability while matching the actual executed flow (upstream CUC-to-TSV input, bootstrap + context-aware candidate scoring, instruction refiner pass, ordered heuristic step chain, final report regeneration).
- Added shared onomastic override loader `pipeline/steps/onomastic_overrides.py` with support for the updated three-column TSV format (`dulat`, `POS`, `gloss`) while keeping backward compatibility for two-column files.
- Updated `pipeline/steps/onomastic_gloss.py` to consume the shared loader so gloss overrides now read the actual `gloss` column (not `POS`) from `data/onomastic_gloss_overrides.tsv`.
- Added `FeminineTSingularSplitFixer` (`pipeline/steps/feminine_t_singular_split.py`) and wired it into `pipeline/tablet_parsing.py` to normalize feminine singular unsplit analyses:
  - `Xt/ -> X/t`
  - `Xt(I)/ -> X(t(I)/t`
  - with conservative gates for feminine evidence, onomastic gender, and plural-form exclusion.
- Refined feminine singular split behavior for lexeme-final `-t` nouns so DULAT reconstruction remains faithful:
  - `Xt/ -> X(t/t`
  - `X/t -> X(t/t`
  - `Xt(I)/ -> X(t(I)/t`
  - `X(I)/t -> X(t(I)/t`
  - while preserving `.../t` for non-`t`-final lemmas.
- Added dedicated tests for the new feminine singular split step and for three-column onomastic override parsing (`tests/test_feminine_t_singular_split.py`, `tests/test_onomastic_gloss_overrides_format.py`).
- Extended linter predicates with `analysis_has_missing_feminine_singular_split` and added a noun-level warning for missing feminine singular `/t` splits in `linter/lint.py` plus predicate tests.
- Extended linter predicates with `analysis_has_lexeme_t_split_without_reconstructed_t` and added a warning for lexeme-final `-t` nouns that use `/t` without reconstructed `(t`.
- Added conservative linter fallback for feminine `/t` analyses so declared DULAT feminine headwords ending in `-t` can be validated via surface candidates when lexeme-only lookup omits them.
- Documented the rule-specific refinement workflow in `docs/feminine_t_singular_split_pipeline.md`.
- Re-ran only the new feminine singular split rule across `out/KTU *.tsv`: 1,350 rows updated in 184 files (including `9837`, `138163`, `160344`).
- Follow-up pass refined existing `/t` feminine splits for lexeme-final `-t` nouns to `...(t/t` and injected missing homonyms from declared DULAT tokens where needed (for example `9584`, `9588`): 624 rows updated in 143 files.
- Added terminal-`m` reconstructability completion for lexeme-final `-t` feminine splits where surface ends with `tm` (for example `thmtm` -> `thm(t/tm`), applied in a rule-only pass (72 rows).

## 2026-02-22

- Added generic surface-level parsing override support:
  - new step `GenericParsingOverrideFixer` in `pipeline/steps/generic_parsing_override.py`,
  - new curated source file `data/generic_parsing_overrides.tsv`,
  - pipeline wiring in `pipeline/tablet_parsing.py` (runs near the end of refinement, before final schema formatting),
  - unit coverage for full override application, optional-column preservation, and unresolved-row overrides.
- Enforced clitic-`n` annotation style in linter (`linter/lint.py`): column 3 now flags homonym-marked enclitic notation (for example `+n(I)`, `~n(II)`, `[n(III)`, `-n(IV)`) and requires host-style forms (`+n`, `+n=`, `~n`, `[n`, `[n=`).
- Updated `data/generic_parsing_overrides.tsv` high-frequency `n`/`tn` entries to host-style clitic notation in column 3 (no homonym numerals).
- Re-applied the latest curated `data/onomastic_gloss_overrides.tsv` updates across all generated tablet outputs (`out/KTU *.tsv`), refreshing onomastic glosses in 58 files (218 rows).
- Synced DN/PN/TN/MN/GN gloss payloads in regenerated outputs to the updated override table without changing pipeline code.
- Added canonical variant-divider spacing normalization in `pipeline/steps/schema_formatter.py` for structured columns (`col3`-`col6`): semicolons and commas now render with one following space (e.g. `a;b` -> `a; b`, `x,y` -> `x, y`).
- Added regression coverage in `tests/test_refinement_steps.py` for standard variant spacing and the edge case where the next variant begins with a clitic-leading comma.
- Re-ran schema formatting over `out/KTU 1.*.tsv` so variant separators are consistently spaced in all parsed tablet outputs.
- Added centralized onomastic gloss overrides file `data/onomastic_gloss_overrides.tsv` keyed by DULAT labels (with homonym markers where applicable).
- Added `OnomasticGlossOverrideFixer` (`pipeline/steps/onomastic_gloss.py`) and wired it into `pipeline/tablet_parsing.py` so onomastic glosses are overridden from the source file and DN/PN/TN/MN/GN glosses are normalized to `ʾ/ʿ` (not `ʔ/ʕ/ˀ/ˁ`).
- Added unit coverage for onomastic override behavior (direct override, slot-level override, non-onomastic guard, and transliteration normalization).
- Applied the onomastic pass across `out/KTU 1.*.tsv`, including global fixes for `ỉlmlk -> ʾIlimalku` and `kṯr (III)`/`ḫss` -> `Kôṯaru`/`Ḫasisu`.

## 2026-02-21

- Added lemma fallback indexing to `scripts/refine_results_mentions.py` so DULAT entries are considered even when `forms` has no matching rows for a token (for example `ủgrt` -> `ugrt`).
- Added `--only-not-found` mode to `scripts/refine_results_mentions.py` for targeted repopulation of rows marked `DULAT: NOT FOUND`, preserving unresolved rows (and their existing human comments) when no new candidates are found.
- Added regression coverage in `tests/test_refine_results_mentions.py` to ensure lemma-only DULAT entries still produce candidates.
- Re-ran targeted repopulation on `out/KTU 1.*.tsv`; 583 previously `DULAT: NOT FOUND` rows were filled from DULAT entry metadata.

## 2026-02-19

- Reversed the temporary `tnn`-only fallback scope and restored global KTU1-family homonym preference in bootstrap fallback (`scripts/bootstrap_tablet_labeling.py`): for lemma fallback rows, prefer homonyms attested in `CAT/KTU 1.*` when available.
- Added `Ktu1FamilyHomonymPruner` (`pipeline/steps/ktu1_family_homonym_pruner.py`) and wired it into `TabletParsingPipeline` to remove non-KTU1 homonym variants from aligned multi-option rows in `out/KTU 1.*.tsv` when at least one KTU1-attested homonym exists.
- Added unit coverage for the new pruner and updated bootstrap fallback tests (`tests/test_refinement_steps.py`, `tests/test_bootstrap_tablet_labeling.py`).
- Applied the new KTU1-family pruning rule across `out/KTU 1.*.tsv` (325 rows updated across 70 tablets) and regenerated lint reports under `reports/`.
- Added hardcoded bigram normalization for `ṯr il` in `pipeline/config/formula_bigram_rules.py` to force `ṯr (I)` (`n. m.`, `bull`) in the epithet formula “Bull Ilu”.
- Added regression coverage in `tests/test_refinement_steps.py` and applied the bigram pass across `out/KTU 1.*.tsv`, removing remaining `ṯr (IV)` “foul-smelling” ambiguity in `ṯr il` contexts.
- Tightened the same `ṯr il` rule to force the second token `il` to `DN` with gloss `ˀIlu` (instead of nominal readings such as `n. m. god`/`El`) for all occurrences of the epithet formula.
- Fixed slash-variant DN handling in `scripts/refine_results_mentions.py` for lemmas like `ỉ/ủšḫry`: prevent truncation to one-letter headwords in col3/col4, prefer the observed long surface shape in analysis when slash variants collapse to a short fragment, and added regression tests in `tests/test_refine_results_mentions.py`.
- Corrected affected rows for `ušḫry/išḫry` in `out/KTU 1.102.tsv`, `out/KTU 1.118.tsv`, `out/KTU 1.119.tsv`, `out/KTU 1.39.tsv`, and `out/KTU 1.47.tsv`.

## 2026-02-18

- Added conservative lemma-key fallback to `scripts/bootstrap_tablet_labeling.py` for DULAT entries that exist in `entries` but are missing from `forms`, while preserving explicit-form priority when form rows exist.
- Refined lemma fallback to prefer KTU 1-attested homonyms when available (using `attestations.citation` family parsing) so KTU 4-only homonyms are not imported into `KTU 1.*` fallback parses.
- Narrowed family-based fallback pruning to an explicit lemma allowlist (`tnn` only) so other cross-family homonym variants remain available for contextual interpretation.
- Added unit tests for bootstrap fallback behavior and precedence (`tests/test_bootstrap_tablet_labeling.py`).
- Corrected `out/KTU 1.6.tsv` row `141444` (`tnn`) from `DULAT: NOT FOUND` to DULAT-backed ambiguity (`tnn (I)`/`tnn (II)`) with explicit fallback comment.
- Normalized remaining mis-propagated `tnn` rows in `out/KTU 1.16.tsv` (`143862`) and `out/KTU 1.82.tsv` (`150000`) to the same DULAT-backed ambiguity payload.
- Tightened all current `tnn` rows in `KTU 1.*` back to KTU 1-attested `tnn (I)` only (`DN`, `dragon`) after validating `tnn (II)` is attested in `CAT 4.*`, not `CAT 1.*`.
- Added trigram formula discovery utility: `scripts/discover_formula_trigrams.py` (profiles top adjacent three-token formulas and dominant parsing payloads in `out/KTU 1.*.tsv`).
- Added hardcoded trigram formula normalization layer:
  - config: `pipeline/config/formula_trigram_rules.py`
  - step: `pipeline/steps/formula_trigram.py`
  - pipeline wiring: `pipeline/tablet_parsing.py` (runs before bigram disambiguation).
- Hardcoded high-confidence formula trigrams from corpus frequency/context:
  - `rbt aṯrt ym` -> enforce `rbt (I)` (`n. f.`, `Lady`)
  - `zbl bˤl arṣ` -> enforce `zbl (I)` (`n. m.`, `prince`)
  - `idk l ttn` and `l ttn pnm` -> enforce `l (III)` (`functor`, `certainly`)
  - `il tˤḏr bˤl` -> enforce `bʕl (II)` as `DN` (`Baʿlu`)
- Added unit tests for trigram rule application and DULAT-safety guards.
- Applied trigram normalization across `out/KTU 1.*.tsv` (34 row updates in 10 tablets) and refreshed reports.
- Expanded hardcoded formula-bigram normalization with three additional high-confidence rules:
  - `bn il` -> enforce `bn (I)` (`n. m.`, `son`)
  - `bn ilm` -> enforce `bn (I)` (`n. m.`, `son`)
  - `bt bˤl` -> enforce `bʕl (II)` as `DN` (`Baʿlu`)
- Added regression tests for all three new formula bigram rules in `tests/test_refinement_steps.py`.
- Applied the updated formula-bigram pass across `out/KTU 1.*.tsv` (34 row updates in 11 tablets) and regenerated lint reports.
- Added frequency-based formula-bigram discovery utility: `scripts/discover_formula_bigrams.py` (profiles top adjacent-token combinations and dominant parsing payloads in `out/KTU 1.*.tsv`).
- Added hardcoded DN-epithet bigram normalization layer:
  - config: `pipeline/config/formula_bigram_rules.py`
  - step: `pipeline/steps/formula_bigram.py`
  - pipeline wiring: `pipeline/tablet_parsing.py` (runs before offering-`l` disambiguation).
- Hardcoded high-confidence formula bigrams from corpus frequency detection:
  - `aliyn bˤl` -> enforce `bˤl (II)` as `DN` (`Baʿlu`)
  - `zbl bˤl` -> enforce `bˤl (II)` as `DN` (`Baʿlu`)
  - `bˤl ṣpn` -> enforce `bˤl (II)` as `DN` (`Baʿlu`)
  - `btlt ˤnt` -> enforce `ʕnt (I)` as `DN` (`ʿAnatu`)
  - `rbt aṯrt` -> enforce `ảṯrt (II)` as `DN` (`Asherah`)
- Added unit tests for formula-bigram rule application and safety guards.
- Applied formula-bigram normalization + follow-up offering-`l` cleanup across `out/KTU 1.*.tsv` (53 direct formula-row updates + 5 context updates).
- Refined `SurfaceOptionPropagationFixer` canonicalization to prevent malformed propagated ambiguity bundles:
  - collapse duplicated `(analysis, DULAT, POS)` variants and merge same-entry glosses with `/`,
  - harmonize glosses across variants that share the same `(DULAT, POS)` entry pair,
  - normalize weak-final `/...-...-w/` prefix variants from `...y[` to `...(w&y[` when needed,
  - compare subset compatibility by `(analysis, DULAT, POS)` instead of gloss text so canonical gloss rewrites can apply safely.
- Updated propagation allowlist to exclude `abn` and `bˤlm` from automatic cross-tablet propagation.
- Expanded `BaalPluralGodListFixer` to collapse mixed `bˤlm` plural rows already encoded as `bˤl(II)/m;bˤl(I)/m` to `bˤl(II)/m` (`lord`) in `KTU 1.*`.
- Repaired affected tablet rows:
  - fixed duplicated `ytn` alternatives (`!y!(ytn[;!y!(ytn[` -> single parse + slash-gloss),
  - fixed `hwt` gloss alignment to `word/matter;word/matter` when both options map to `hwt (I)`,
  - fixed `tˤny` weak-final `w` option to `!t!ˤn(w&y[`,
  - restored `out/KTU 1.3.tsv` to pre-whitelist state except requested row `9910` (`abn/;!a!bn[`).
- Added explicit `SURFACE_OPTION_PROPAGATION_ALLOWLIST` (`pipeline/config/surface_option_allowlist.py`) and wired `TabletParsingPipeline` to run `SurfaceOptionPropagationFixer` only on lint-vetted surfaces.
- Applied whitelist-only propagation across `out/KTU 1.*.tsv`: 384 rows in 54 files updated, with zero newly introduced lint issues and one resolved lint issue versus baseline.
- Excluded currently unsafe surfaces from propagation (`anš`, `imt`, `tbn`, `ˤnn`) based on lint-delta vetting.
- Tightened `SurfaceOptionPropagationFixer` safeguards to prevent low-confidence ambiguity spreading:
  - require aligned tuple-subset matching across `analysis`/`DULAT`/`POS`/`gloss` before expansion,
  - skip surfaces with competing equally-rich canonical payloads,
  - require all propagated analysis variants to reconstruct to the exact surface form.
- Added regression tests for the new safeguards (aligned-subset requirement, competing payload skip, and reconstruction gate).
- Generalized DULAT matching in the linter: when analysis-derived lexeme lookup fails but the surface form exists in DULAT, the linter now falls back to surface matching and reports a dedicated warning (`Lexeme parse did not match DULAT; matched by surface form`) instead of a hard `No DULAT entry found` error.
- Added reusable `SurfaceOptionPropagationFixer` pipeline step to propagate richer aligned option sets (`col3`-`col6`) across parallel rows sharing the same surface token when DULAT overlap confirms compatibility.
- Wired `SurfaceOptionPropagationFixer` into `TabletParsingPipeline` before attestation sorting so propagated options are normalized/sorted consistently downstream.
- Added tests for lookup fallback selection and surface-option propagation (positive case + overlap guard + short-surface guard).
- Added `KnownAmbiguityExpander` pipeline refinement step and wired it into `TabletParsingPipeline` so known high-value ambiguities are preserved on every run (currently `ydk` and `šlmm` full option sets).
- Added unit tests for pipeline ambiguity expansion behavior (`ydk`, `šlmm`, and non-matching rows).
- Follow-up test cleanup: restored `WeakVerbFixer` non-weak/non-verb assertions to `WeakVerbFixerTest` class scope after adding ambiguity-step tests.
- Expanded ambiguous lexeme rows to preserve all user-provided parsing alternatives for later contextual disambiguation:
  - `ydk`: added six aligned options (`yd(I)/+k`, `yd(I)/+k=`, `yd(II)/+k`, `yd(II)/+k=`, `!y!dk[`, `!y=!dk[`) with aligned DULAT/POS/gloss variants.
  - `šlmm`: added both nominal alternatives (`šlm(II)/~m` and `šlm(II)/m`) with aligned DULAT/POS/gloss variants.
- Normalized DULAT token spelling to `d-k(-k)/` in `out/*.tsv` so multi-option `ydk` rows remain linter-clean while keeping the expanded ambiguity.
- Fixed false-positive `No DULAT entry found for lexeme/surface` hits for `ydk` by expanding verb-root lookup keys in `linter/lint.py` to support both slash-wrapped (`/d-k/`) and non-leading-slash (`d-k/`) lemma conventions used in DULAT.
- Hardened `PluralSplitFixer` against malformed homonym plural splits (for example `šl(II)/m`) by repairing truncated lemma-final consonants when DULAT + surface reconstruction evidence is explicit.
- Normalized high-confidence TSV rows accordingly (including `šl(II)/m` -> `šlm(II)/m` and `d-k(-k)/` token normalization) across `out/*.tsv`, eliminating `ydk` and `šlmm` from `No DULAT entry found` top offenders.
- Reverted the recent `out/KTU 1.5.tsv` simplification pass for the user-flagged rows (`139778`, `139852`, `139857`, `140202`) and restored the prior multi-option analyses/POS values.
- Propagated the validated `KTU 1.1` formula fixes to true parallels in other tablets: `tḥmk -> tḥm/+k` with `tḥm, -k (I)` / `n. m.,pers. pn.` / `message, your(s)` in `out/KTU 1.3.tsv` (`10488`, `10496`) and `out/KTU 1.4.tsv` (`138769`, `138777`), and `twtḥ -> !t!w]t]ḥ(y[` in `out/KTU 1.7.tsv` (`141600`).
- Moved morphology lint report generation from GitHub Actions to a local pre-commit workflow.
- Added `scripts/generate_lint_reports.py` and `lint_reports/` modules to run linter with local DULAT/UDB databases and materialize committed reports under `reports/`.
- Added tracked hook `.githooks/pre-commit` and installer `scripts/install_git_hooks.sh` to enforce report refresh before commit.
- Added report parser `scripts/parse_lint_reports.py` and simplified `.github/workflows/morphology-lint.yml` to parse committed reports only.
- Added unit tests for lint output parsing and SVG trend chart rendering.
- Updated pre-commit hook to run Ruff on staged Python files (`ruff format` + `ruff check --fix` + `ruff check`) before report generation.
- Bootstrapped first-pass structured morphology outputs for all remaining `cuc_tablets_tsv/KTU 1.*.tsv` files into `out/` (coverage now matches all `KTU 1.*` sources).
- Added reusable tablet parsing pipeline (`pipeline/tablet_parsing.py` + `scripts/run_tablet_parsing_pipeline.py`) to automate missing/new tablet processing: bootstrap, mention-based refinement, and report regeneration.
- Added unit tests for pipeline target selection and dry-run behavior.
- Added instruction-driven refinement (`pipeline/instruction_refiner.py`) to normalize disallowed col2/col3 characters and force unresolved `?` rows when DULAT is explicitly missing.
- Applied instruction-driven cleanup to newly parsed `out/KTU 1.*.tsv` tablets (excluding curated `KTU 1.1-1.6`) and refreshed reports.
- Extended instruction-driven refinement to inject DULAT-backed POS gender markers for `n.`/`adj.` slots when gender is uniquely known (including pipeline wiring and unit tests).
- Re-ran refinement across non-curated `out/KTU 1.*.tsv` outputs and regenerated reports, removing 8,350 warning-level issues in this pass.
- Strengthened `.githooks/pre-commit` to use `uv` + `.venv` for repo-wide Ruff checks and full test-suite execution before commit; kept report regeneration for lint-relevant staged changes.
- Cleared pre-existing Ruff blockers in helper scripts (`scripts/generate_lint_reports.py`, `scripts/refine_results_mentions.py`, `scripts/notarius_refinement_pass.py`) and modules (`lint_reports/charts.py`, `linter/lint.py`) so the stricter gate passes.
- Migrated project runtime baseline to Python 3.13 (`pyproject.toml` + hook guard) and updated setup docs accordingly.
- Added pre-commit safeguard fallback: when `uv run` is unavailable, checks execute directly via `.venv` so commits remain enforceable.
- Converted refinement-step tests to `unittest.TestCase` style so they run under `unittest discover` in pre-commit.
- Added DULAT-backed token/form gate (`pipeline/steps/dulat_gate.py`) and wired `PluralSplitFixer`/`SuffixCliticFixer` to require matching DULAT evidence before rewriting analyses.
- Added refinement safety guard in `pipeline/tablet_parsing.py` to abort when any step changes too high a share of rows unless explicitly overridden.
- Extended pipeline CLI with safeguard controls (`--max-step-change-ratio`, `--allow-large-step-changes`) and reran full `out/KTU 1.*.tsv` + reports with the guarded step chain.
- Refined `SuffixCliticFixer` fallback for lemma-style analyses (e.g., `l(I)`, `šmm(I)/`) when exact DULAT surface forms are suffixal, and added regression tests for these patterns.
- Applied the improved suffix step across non-curated `out/KTU 1.*.tsv` files and regenerated reports (substantial reduction in suffix-related warnings/errors).
- Refined `WeakVerbFixer` for weak-initial `/y-/` prefix forms to enforce `!preformative!` + hidden `(y` normalization (including conversion of `!y!y...` to `!y!(y...`) and added focused unit tests.
- Applied a weak-verb-only refinement pass to `out/KTU 1.*.tsv` and regenerated reports, eliminating all weak-initial `(y` lint errors and reducing total issues from `8602` to `8223`.
- Added `WeakFinalSuffixConjugationFixer` to normalize weak-final finite forms with surface `-t` from `[` to `[t` when DULAT root is `/...-...-(y|w)/` (non-prefixed SC context), with dedicated tests.
- Applied the weak-final SC fixer across `out/KTU 1.*.tsv` and regenerated reports, eliminating all weak-final `"[t"` warnings.
- Refined `PluralSplitFixer` for lemma-style plural surfaces (for example `il(I)/` + surface `ilm` -> `il(I)/m`) using DULAT-gated morphology plus analysis-to-surface reconstruction checks; kept safeguards for lexemes whose lemma already ends in `m/t`.
- Refined `SuffixCliticFixer` confidence checks via analysis/surface reconstruction while preserving lemma-style suffix injection for DULAT-confirmed forms.
- Added shared reconstruction utilities (`pipeline/steps/analysis_utils.py`) and predicate tests for linter warning precision.
- Tightened linter warning predicates for `"Suffix form without '+'"` and `"Plural form missing split ending"` to trigger only on analysis/surface pairs with explicit missing-split evidence.
- Applied plural/suffix refinements across `out/KTU 1.*.tsv` and regenerated reports: total issues `8199 -> 6612`, warning count `1173 -> 126`, with `"Suffix form without '+'"` reduced to `32` and `"Plural form missing split ending"` reduced to `10`.
- Corrected enclitic/suffix encoding for lexeme-final `n/y` and enclitic `~` forms in `SuffixCliticFixer`: normalize `~+x` to `~x`, preserve lemma-final `n/y` (e.g., `mṯn`, `lšn`), and enforce `bʕd~n` instead of `bʕd+n`.
- Added linter guards for invalid enclitic `~+` usage and for false `/+n`/`/+y` splits when `n/y` is part of the declared lexeme (with unit tests).
- Reverted affected `out/*.tsv` cases (including the requested `9950`, `10199`, `10504`, `138180`, `139921`) and restored `klnyy` alternative parsing as `klny~y;kl(I)+ny~y`.
- Added `BaalPluralGodListFixer` and wired it into the parsing pipeline to normalize mixed `bˤlm` ambiguity rows to a single noun plural reading (`bˤl(II)/m`, `bʕl (II)`, `n. m.`, `lord`).
- Added a linter predicate/rule to flag the known bad `bˤlm` mix (`Baʿlu` DN + `labourer` plural) and unit tests for both the rule and the refinement step.
- Applied the fixer across `out/KTU 1.*.tsv` and corrected all currently matching rows (20 rows in 8 tablets), including `149082`.
- Added context-aware `OfferingListLPrepFixer` and wired it into the parsing pipeline to normalize sacrificial offering-list sequences (`offering noun + l + recipient`) from ambiguous `l(I);l(II);l(III)` to `l(I)` (`prep.`, `to`).
- Added a linter predicate for offering-list `l` ambiguity and unit tests for both the new refinement step and predicate.
- Applied the offering-list `l` normalization across `out/KTU 1.*.tsv` (34 rows in 17 tablets), including `KTU 1.119` row `154177`.
- Added `BaalLabourerKtu1Fixer` and pipeline wiring to remove `bʕl (I)` "labourer" from `KTU 1.*` `bˤl` ambiguity rows while preserving `bʕl (II)` and `/b-ʕ-l/`.
- Added linter predicate/guard for forbidden `bʕl (I)` "labourer" usage in `KTU 1.*` plus unit tests for both fixer and predicate.
- Applied the rule across `out/KTU 1.*.tsv` (171 rows in 50 tablets), including `152715` in `KTU 1.105`.
- Added `TsvSchemaFormatter` and pipeline wiring to normalize separator rows to compact `# KTU ...` format and enforce exactly 7 columns on labeled rows.
- Updated row serialization in pipeline steps to always emit 7 columns (`id`, `surface`, `analysis`, `DULAT`, `POS`, `gloss`, `comment`).
- Added strict linter check for `out/*.tsv` rows that are not exactly 7 columns and fixed parsing so `#` inside column-7 comments is preserved.
- Applied schema formatting across all `out/KTU 1.*.tsv` files; separator rows now use `# KTU ...` and data rows are normalized to 7 columns.
- Extended `TsvSchemaFormatter` to enforce a canonical TSV header row (`id`, `surface form`, `morphological parsing`, `DULAT`, `POS`, `gloss`, `comments`) and escape double quotes in data cells for safer GitHub TSV rendering.
- Added linter support for headered `out/*.tsv`: require a valid first header row and skip it from numeric-ID/content checks.
- Re-applied schema formatting across all `out/*.tsv` files to inject headers and quote-escape existing comments/glosses.
- Switched quote escaping from backslash style to RFC TSV quoting (for example `"..."` with doubled inner quotes `""`) to satisfy GitHub TSV parser requirements.
- Normalized separator rows to full 7-column TSV shape (for example `# KTU ...` in column 1 plus six empty columns) so files remain tabular under GitHub rendering.
- Added regeneratable DULAT attestation index support (`pipeline/dulat_attestation_index.py`) based on the `attestations` table, plus CLI builder script `scripts/build_dulat_attestation_index.py`.
- Added `AttestationSortFixer` and pipeline wiring to reorder aligned parsing options (`col3`–`col6`, and aligned `col7` comments) by DULAT attestation frequency descending, using the first DULAT entry per option when multiple entries/clitics are present.
- Applied attestation-based option sorting across all `out/*.tsv` files (1,036 rows updated in 112 tablets).
- Hardened base refinement separator handling to preserve separator row TSV column shape across all steps after schema normalization.
- Added a final `TsvSchemaFormatter` pass at the end of the refinement chain so later steps cannot reintroduce non-canonical quoting/shape issues.
- Switched schema formatter quote handling to GitHub-safe normalization: embedded double quotes in data fields are converted to single quotes.
- Re-applied schema formatting to `out/*.tsv` and removed remaining double-quote patterns that triggered GitHub TSV "Illegal quoting" rendering errors.
- Refined `KTU 1.1` lines with DULAT/UDB-backed parses in the `tlsmn`/`twtḥ` formula and nearby broken context (`ḫršnr`, `tḥmk`, `rdyk`), plus normalized `tptq` Gt stem marking (`]t]`) for correct DULAT mapping.
- Refined high-confidence `KTU 1.5` parses from DULAT-backed evidence: collapsed `šlyṭ` to the DULAT-supported nominal reading, normalized `/m-t/` verbal variants (`!i!mt[`) and POS token casing (`vb`), and normalized `bˤl` POS from `DN m.` to `DN`.
- Manual TCS-aligned pass on `out/KTU 1.5.tsv`: normalized the repeated `šlyṭ ... krs` formula payload across the parallel block (including `krs` as DULAT-backed `n. m. belt` baseline with explicit note-212 caveat), tightened the `nšt` note to keep both `/š-t-y/` and `/n-š-y/` readings, normalized the parallel `l(II)` gloss to `not`, and preserved unresolved broken tokens as explicit `?` payloads in cols 3-6.
- Added global fallback extraction of `¶ Forms:` tokens from `entries.text` (`pipeline/config/dulat_entry_forms_fallback.py`) so form lookup is no longer limited to the imperfect parsed `forms` table.
- Integrated the fallback into all DULAT loaders used by parsing and linting (`scripts/bootstrap_tablet_labeling.py`, `scripts/refine_results_mentions.py`, `linter/lint.py`) with deduplication safeguards.
- Extended form-text alias expansion for weak-final prefixed contractions (`/…-…-(y|w)/`: e.g., `tġly` -> `tġl`) in `pipeline/config/dulat_form_text_overrides.py`.
- Fixed fallback handling of word-break markers in forms (`<i>ytn</i>{.}<i>hm</i>`): fragments are now merged to full tokens (`ytnhm`) and no longer indexed as standalone fake forms (`hm`, `nn`).
- Tightened fallback `¶ Forms` truncation so extraction continues across genuine stem sections (`G ... . D ...`) but stops before lexical examples/prose, preventing spillover tokens like `ảlp`/`kbdm` from being indexed as forms of unrelated lemmas (`ảrḫ`, `mtnt`, `zbl`).
- Added fallback support for restoration-encoded split forms (`<i>mt</i>&lt;<i>n</i>&gt;<i>tm</i>` -> `mtntm`) and removed non-morphological `cf.` from abbreviation handling.
- Added regression coverage for both alias and forms-block fallback paths across parser/refiner/linter loaders, plus direct extractor tests.
- Re-ran the full tablet parsing pipeline (bootstrap + refine + refinement steps) for all tablets using explicit-file mode; regenerated `out/*.tsv` and lint reports with the new form recovery behavior.
- Refined gloss selection in `scripts/refine_results_mentions.py` to ignore attestation-style/cross-reference `senses.definition` rows (for example rows containing citations like `1.43:2` or `cf.`) and fall back to `translations` for compact gloss output.
- Added regression tests in `tests/test_refine_results_mentions.py` for attestation-sense filtering and translation fallback behavior.
- Refined `FeminineTSingularSplitFixer` to emit both singular and plural feminine `-t` parses for sg/pl-ambiguous DULAT surface forms (for example `ṣrrt/` -> `ṣrr(t/t;ṣrr(t/t=`), while keeping explicit `pl. tant.` rows plural-only.
- Extended `FeminineTSingularSplitFixer` to cover unlabeled numeral POS (`num.`) with lexical final `-t` (for example `rb(b)t` -> `rb(t/t`), and prevented numeral rows from auto-expanding to `;.../t=` in sg/pl-ambiguous form lists.
- Added regression coverage in `tests/test_feminine_t_singular_split.py` for sg/pl-ambiguous feminine `-t` reconstruction.
- Re-applied the feminine `-t` split step across `out/KTU *.tsv` (66 files touched, 275 rows updated) to propagate this fix corpus-wide.
- Refined `NominalFormMorphPosFixer` so feminine split analyses carry explicit POS number markers: `/t` -> `sg.`, `/t=` -> `pl.` (including `num.` rows such as `rb(b)t`), while preserving existing number labels.
- Added regression tests in `tests/test_nominal_form_morph_pos.py` for noun and numeral rows with feminine split endings.
- Re-applied `nominal-form-morph-pos` across `out/KTU *.tsv` to propagate sg./pl. POS normalization after feminine split unwrapping.
- Refined `VerbFormEncodingSplitFixer` to encode infinitives as `!!...[/` and participles as `...[/`, and to split mixed finite/infinitive/participle POS bundles into distinct aligned variants before unwrapping.
- Added linter guardrails for verbal non-finite encoding: `vb ... inf.` now warns unless analysis is `!!...[/`, and participles warn when they incorrectly use the infinitive `!!` marker.
- Added regression tests in `tests/test_verb_form_encoding_split.py` and `tests/test_linter_infinitive_encoding.py`, and applied a targeted global post-refinement pass (`verb-form-encoding-split` + post-verb unwrap/dedupe) across all `out/KTU *.tsv`.
- Added `agent/project_paths.py` to centralize migrated path resolution for local databases, reports, raw sources, and generated TSV outputs in the new `cuc-origin` layout.
- Updated migrated entrypoints (`scripts/run_tablet_parsing_pipeline.py`, `scripts/generate_lint_reports.py`, `scripts/build_dulat_attestation_index.py`, `scripts/token_ref_index.py`, `scripts/bootstrap_tablet_labeling.py`, `scripts/refine_results_mentions.py`, `scripts/extract_notarius_evidence.py`, `scripts/notarius_refinement_pass.py`, `linter/lint.py`, and `pipeline/steps/ktu1_family_homonym_pruner.py`) to use agent-local path defaults instead of the old `sources/`, `out/`, and `reports/` layout.
- Added regression tests for migrated path resolution (`tests/test_project_paths.py`) and copied required local-only runtime assets into ignored `agent/local_sources/`.

- Replaced the legacy `OfferingListLPrepFixer` pipeline step with a row-level spaCy `spacy-offering-context` component, added an offering strategy comparison harness, and kept exact-output equivalence against the legacy offering-list normalization before activating the new step.

- Consolidated the spaCy support layer onto one token/candidate document model, removed the separate row-builder/row-rewriter path, and moved formula/offering context onto the same `resolved_candidates` flow used by `l` and `k`.

- Added shared spaCy lexical-context components for `bʕl` and `ydk` disambiguation, keeping the historical pre-`l` and post-`k` stage placements while validating exact corpus equivalence against the legacy lexical heuristics.
- Extended `morph_features/paradigm_matcher.py` with sparse-table fallback form inventories plus weak-initial/weak-final body variants, so under-specified `morphology.py` stems can still generate valid parser analyses for cases like `tkly`, `ttrp`, and weak-initial `ytn`.
- Extended `spacy_ugaritic/components/morph_context.py` with backward plural/dual agreement across transparent function-word context, so later verbs can prune against an earlier plural nominal subject as well as a following one.
- Refined `NominalFeatureCompleter` to default unresolved name-class rows (`DN/PN/TN/GN/MN/RN`) to singular when no other number evidence is available, improving rows like `ṣpn/ -> TN/DN sg.` without inventing gender.
- Refined nominal and adjectival morphology completion to default eligible rows to `abs. nom.` when no stronger state/case evidence is available; participial verbal rows now render the same default state/case payload.
- Switched the Baal lexical spaCy step to grouped-token mode and added a dedicated `aliyn bˤl` rule that collapses the cluster to the divine-name reading `bˤl(II)/ -> DN m. sg. abs. nom.` in all immediate `aliyn bˤl` contexts.
- Moved the Baal lexical spaCy stage after nominal/attestation expansion so the grouped-token `aliyn bˤl` collapse survives later morphology completion and remains the final lexical choice before `l`-context.
- Extended the grouped-token lexical spaCy stage with a `ṯr il` rule that collapses immediate `ṯr il` bigrams to `ṯr (I) -> n. m. sg. abs. nom. bull` and `ỉl (I) -> DN m. sg. abs. nom. El`, removing plural, construct, and common-noun alternatives in that fixed context.
- Extended `spacy_morph_context` so a preposition governs `gen.` on the following contiguous nominal/adjectival/name/participial phrase, preserving existing state ambiguity while replacing default `nom.` with `gen.` where the context makes case deterministic.
- Added explicit Asherah formula builds in `spacy_formula_context`: `rbt aṯrt` and `bn aṯrt` now rebuild the DN reading `aṯrt(II)` even when upstream candidates have collapsed to the common-noun `aṯrt(I)` reading.
- Added regression coverage in `tests/test_spacy_formula_context.py` for rebuilding Asherah from both `rbt aṯrt` and `bn aṯrt` contexts.

- Relaxed lexicalized `l + X` compound-preposition resolution in `spacy_l_context`: `l + kbd`, `l + pˤn`, and `l + ẓr` now build the canonical compound payload even when the upstream candidate set has already lost the canonical second-token reading.
- Added regression coverage in `tests/test_spacy_l_context.py` and `tests/test_spacy_l_context_step.py` for rebuilding `kbd(I)/` and `ẓr(I)/` compound readings from noncanonical surviving candidates.

- Refined `spacy_morph_context` to model construct chains explicitly: after a preposition, only the first nominal is normally `gen.`, while adjacent construct-chain nominals become `cstr. gen.` until the final `abs. gen.`; without a preposition, construct chains now resolve to first `cstr. nom.`, interior `cstr. gen.`, and final `abs. gen.`.
- Extended suffix-conjugation candidate generation to include explicit `3fs` (`[t===`) and N-stem suffix analyses with assimilated nun encoded as `(]n]...`, including sparse-form fallback generation for `ypˤt`-type rows.
- Normalized verbal-candidate surface matching to allographic equivalence (`ʕ`/`ˤ`) so DULAT-root-derived candidates can match non-vocalized corpus orthography without dropping valid analyses.
- Updated `analysis_utils.reconstruct_surface_from_analysis` to treat `(]n]` as a non-surface reconstructed marker, preventing false surface `n` leakage in N-stem suffix encodings.
- Refined `VerbalFeatureCompleter` to expand under-specified suffix-conjugation rows (`...[` with no visible suffix marker) via pattern candidates when the generated analyses do not include the current bare analysis.
- Extended `spacy_morph_context` with a second-singular agreement rule: after `ảt (I)` personal pronoun context, mixed suffix-conjugation bundles are pruned to `2 sg.` verbal candidates.
- Re-ran `KTU 1.2` parsing and confirmed `136034 ypˤt` resolves to the four second-singular candidates (`G/N 2 m. sg.` and `G/N 2 f. sg.`), with non-`2 sg.` variants removed by context.
- Added strict linter sanity checks for feminine ending consistency: `'/t'` now errors when paired with plural-only POS, and `'/t='` now errors when paired with singular-only POS.
- Added strict linter sanity checks for semantic duplicate variants: rows with identical `id + surface + col4-col6` but different col3 analyses now error, preventing duplicate feature bundles from entering `auto_parsing`.
- Added regression tests for both sanity classes (`tests/test_linter_feature_validation.py`, `tests/test_linter_unwrapped_rows.py`) and verified all linter tests pass (`111` tests).
- Fixed POS normalization in DULAT compatibility lint: state/case tokens (`abs./cstr./nom./gen./acc.`) and standalone gender markers are now stripped during validation, so enriched parser POS like `n. m. sg. cstr. nom.` correctly matches DULAT base POS `n`.
- Added regression coverage in `tests/test_linter_pos_normalization.py` for noun and DN rows carrying extended morphology in POS.
- Refined `NominalFeatureCompleter` so analysis-level feminine singular split (`/t`) forces `sg.` and no longer expands to `pl.` when DULAT lists both `sg./pl.` for the same surface (fixes duplicate-bundle rows like `135691 ġrt` and `135995 aylt`).
- Refined nominal gender completion precedence to trust explicit DULAT form gender before `/t` heuristics, so masculine lexical-`t` nouns like `ʕšr(t) (I)` retain `n. m.` POS (`152759`, `152764`).
- Extended `DulatEncliticMFixer` weak-verb normalization for imperative + enclitic `-m`: forms like `ṯny[~m` are canonicalized to `ṯn(y[~m` when the surface lacks visible `y` (`152672`).
- Relaxed inferable nominal linting for singular `/t`: linter no longer requires auto-injected `f.` solely from `/t` in column 3, avoiding false positives on masculine lexical-`t` entries while keeping `/t=` plural checks strict.
- Added regression tests in `tests/test_nominal_feature_completion.py`, `tests/test_dulat_enclitic_m.py`, and `tests/test_linter_feature_validation.py` for the above fixes.

- Fixed verbal form-label extraction so `with suff.` in DULAT morphology is no longer misread as suffix-conjugation (`suffc.`); this removes false `prefc./suffc.` ambiguity for rows like `135906 ynaṣn` and preserves true bare `suff.` conjugation labels.
- Fixed `verb-form-morph-pos` morphology parsing to ignore `with suff.` as a conjugation label while still mapping true `suff.`/`suffc.` verb forms to `suffc.`.
- Refined linter semantic-duplicate detection: rows with identical `id+surface+col4-col6` are now allowed when col3 differs only by explicit clitic payload (`+...`/`~...`), matching the project rule that clitic distinctions may share identical POS morphology.
- Added regression tests: `tests/test_dulat_feature_reader_forms.py`, `test_verb_form_morph_pos.py` (`with suff.` case), and `test_linter_unwrapped_rows.py` (clitic-payload duplicate allowance).

- Committed the parser-side implementation for bound-pronoun preposition handling and clitic ampersand normalization, with matching regression tests (`suffix_paradigm_normalizer`, `spacy_morph_context`, and related test suites).
- Tightened slash-variant nominal reconstruction in `scripts/refine_results_mentions.py`: short non-root slash lemmas now prefer the observed surface shape from length >=2 (not >=4), fixing fallback analyses like `a/r` -> `ar/` and `m/` -> `bqr/`.
- Extended `SurfaceReconstructabilityFixer` to restore visible case-vowel tails (`a/i/u`) for nominal/pronominal hosts and added a targeted rewrite for `tmtḫṣn` (`/m-ḫ-ṣ/`) to `!t!m]t]ḫṣ[~n` with forced `vb Gt prefc.` POS.
- Hardened `FeminineTSingularSplitFixer` against cross-variant drift: sg/pl pair expansion now runs only on single-variant rows and no longer injects extra semicolon variants into already-packed rows, preventing downstream column misalignment.
- Added parser regressions:
  - `tests/test_refine_results_mentions.py` for short slash-lemma surface preference (`ả/ỉr`, `m/bqr`).
  - `tests/test_surface_reconstructability_fixer.py` for `ksi` tail restoration and `tmtḫṣn` Gt+`~n` rewrite.
  - `tests/test_feminine_t_singular_split.py` for explicit-number and multi-variant non-expansion behavior.
- Updated HTML linter report rendering (`linter/lint.py`) to include a top-of-page statistical summary block (`total/errors/warnings/info`) and a top problem-type table before detailed issues.
- Re-ran full parser pipeline on all tablets, full unit test suite, and full lint report generation (text + HTML + JSON stats/history/trends) in `agent/reports/`.
- Added parser-side reconstructability normalization for weak-final-y verb analyses ending with `y[t...`: rows now rewrite to `(y[t...` when needed to reconstruct the attested surface (fixes `klt` class regressions such as `137030`).
- Added deterministic verbal gating for `tmtḫṣn` (`/m-ḫ-ṣ/`): analysis is forced to `!t!m]t]ḫṣ[~n` and POS to `vb Gt prefc. 3 f. sg.`.
- Added regressions for both fixes in `tests/test_surface_reconstructability_fixer.py` and `tests/test_verbal_feature_completion.py`.
- Re-ran targeted parse/lint for `KTU 1.1`, `KTU 1.106`, `KTU 1.14`, `KTU 1.149`, and `KTU 1.3`; verified `137140` now resolves as `vb Gt prefc. 3 f. sg.` and `137030` no longer triggers reconstructability errors.
- Re-ran full unit tests (`622`), full parse (`278` tablets), full lint, and regenerated HTML/text/stats reports with top-of-page statistical summary.
- Updated `linter/lint.py` HTML renderer so “Top Problem Types” is now split into three severity-specific sections (`ERROR`, `WARNING`, `INFO`) instead of a single combined table.
- Added regression test `tests/test_linter_html_report.py` to enforce severity-separated top-problem reporting in HTML output.
