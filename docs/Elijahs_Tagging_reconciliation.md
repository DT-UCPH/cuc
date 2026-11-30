# Reconciliation of the Elijahs_Tagging snapshot

Completed locally on 2026-09-29 against `review/claude-fable-5` at `00972a08`.
Source: `54c1e89b87164c9135a39d4ad05aa7692bf87cf8` (`origin/Elijahs_Tagging`).

## Scope and preservation

The [original snapshot](../reviewed/orig/Elijahs_Tagging/README.md) preserves all
15 source files byte-for-byte, with per-file Git provenance. This is a combined
snapshot of Elijah's uploads and Tania Notarius's subsequent edits, not a set of
readings attributable exclusively to Elijah. Its historical CSV/TXT layout is
retained in the archive.

Three tablets absent from the current reviewed collection are now integrated:

| Reviewed tablet | TF 0.2.8 token IDs | Analysis rows | Unresolved token IDs |
| --- | ---: | ---: | ---: |
| [KTU 2.33](../reviewed/KTU%202.33.tsv) | 153 | 159 | 17 |
| [KTU 2.36](../reviewed/KTU%202.36.tsv) | 128 | 138 | 24 |
| [KTU 2.39](../reviewed/KTU%202.39.tsv) | 105 | 114 | 9 |
| Total | 386 | 411 | 50 |

The other twelve tablets were already represented, largely through the earlier
reconciliation at `7af37cc7`. They were compared with the supplied snapshot:
2.10–2.17, 2.23, 2.26, 2.30 and 2.38. KTU 2.12 and 2.17 required no edits.
The complete comparison scope contains 975 distinct token IDs and 1,061 analysis
rows. Alternatives occupy separate rows.

All fifteen reviewed files use the current eight-column schema. Five older
rows in 2.10 and 2.11 were missing the final empty comments field; their final
tab has been restored. Empty eighth columns intentionally require trailing tabs.
Token coverage and surfaces match TF 0.2.8. New files retain its exact sign spans;
existing files retain their previous sign spans and nonempty comments.

## Notation and linguistic decisions

The review uses the repository's tagging conventions, local DULAT entries and
their contextual attestations, and selected passages of Tropper's grammar.
Alternative interpretations reported by DULAT are attributed as such in row
comments; this does not claim independent consultation of every cited article.
EUPT did not supply morphology coverage for the three new tablets. KTU 2.36
also had no hit in the local Tropper reference index, so its detailed lexical
decisions chiefly use DULAT and context.

### Shared encoding corrections

- Imperatives receive `!!`; infinitives receive `!!` and the nominalizing `/`;
  participles retain their own nominalizing marker. These categories are not
  inferred solely from reconstruction.
- Feminine lexical final `t`, inflectional endings, suffixes and enclitics are
  separated using the current notation, for example `ad(t/t+y`.
- Feminine singular addressees use `+k=` and prefix `!t==!`; masculine singular
  addressees use `+k`. First-person dual `+ny=` is distinguished from singular
  and plural suffixes.
- Explicit local syntax governs case assignments. Recipient appositions and
  complements of prepositions retain genitive; adverbial and object accusatives
  are not replaced by a blanket nominative default.
- Multiword physical tokens have space-separated analyses and corresponding
  ` | `-separated lexical/POS/gloss fields. Physical token splits representing
  one lexical word use paired `MERGE WITH` comments.

### Existing reviewed tablets

| Tablet | Material reconciliation |
| --- | --- |
| 2.10 | Restore schema; distinguish the N participle from the suffix-conjugation alternative; encode imperatives explicitly. |
| 2.11 | Restore schema; encode dual `+ny=`; restore the `hn~n~y` alternative; mark the Š imperative. |
| 2.13 | Mark the Š imperative explicitly. |
| 2.14 | Set recipient-apposition `bny` (176228) to genitive; mark the Š imperative. |
| 2.15 | Preserve the source enclitic interpretation of `aḫnnn` alongside the existing object interpretation in the comment. |
| 2.16 | Reconcile feminine address, `lk` and all `twḥln` alternatives; explain why the source's unsupported N-stem and `mảb` personal-name proposals are not adopted. |
| 2.23 | Set `ḥy` (176576), governed by `l`, to genitive. |
| 2.26 | Correct the masculine addressee suffix; add the DULAT-attested Mulukku town-name alternative to `mlk` (176707). |
| 2.30 | Mark the Š imperative explicitly. |
| 2.38 | Set recipient-apposition `aḫy` (177572) to genitive; encode plural blessing verbs, contracted first-person singular suffix and Š imperative. |

### KTU 2.33

The address to the queen controls feminine addressee morphology; the sender's
`ˤbdk` is singular. The analyses distinguish the Amanus place name `amn (II)`,
the messenger lexeme `uḏr (I)`, numerals from cattle readings of `alpm`, and horses
`śśw/m` from unrelated entries. Weak radicals, finite versus imperative readings,
and object suffix versus enclitic alternatives are recorded individually.

`yqḥhn` retains both the verb-plus-deictic and object-suffix interpretations.
`rgmt` retains supported person alternatives. The final `ˤlṣ` is treated as a
noun with uncertain syntax; Tropper p. 614 discusses a different reading `amṣ`
and does not establish an imperative `ˤlṣ`. The readable but uncertain `iġr`
remains unresolved rather than being assigned an invented lexeme.

### KTU 2.36

The morphology-only source lacked DULAT, POS and gloss fields; these have been
supplied where supported. Royal `špš` is not promoted to a divine name.
`štt` is analyzed under `/š-t/` rather than an unsupported Š form of `/y-t-n/`.
`ntbt` retains DULAT's masculine lexical final `t`; `mṣrm` is a place name, not
an automatically inferred plural. Joined `ušbtm` is analyzed as conjunction plus
verb, with supported number alternatives. The `ˤtq` forms retain plural subjects.

The damaged joined `ṣḥrtxnṯb` remains unresolved. So does readable `ṯnnty`:
the source's ordinal proposal cannot safely be equated with DULAT's `ṯnn`
archer/name entries. Its proposed reading survives in the comment and archive.

### KTU 2.39

`ydˤm ydˤt` distinguishes infinitive from suffix conjugation; the second-person
masculine singular analysis is supported by Tropper p. 636. Missing possessive
suffixes in the source's `bˤlk` analyses are restored. `šnt šntm` is distributive
accusative with enclitic `m`, not a mechanical dual. `ḏrˤ` is the masculine
offspring lexeme `d/ḏrʕ`, not feminine “arm.”

The multiword token `ibˤltn` receives component analyses `ib(I)/ ˤl(I)~t+n`.
The bronze interpretation of `spr` is retained alongside the source's register
reading and the scribes interpretation reported by DULAT; corresponding
`ṭhrm` and `adm` alternatives are explicit. The existential `iṯ` keeps its
nominal analysis. Damaged text is not reconstructed into an unsupported name.

## Changed token boundaries

Source IDs are recorded in the new rows' internal comments. Significant mappings
are listed below; preserved erased material is not treated as a surviving word.

| Tablet | Legacy form(s) | TF 0.2.8 disposition |
| --- | --- | --- |
| 2.33 | `xxx` + `nn` | Joined damaged `xxxnn`, 177155; unresolved. |
| 2.33 | `yqḥ` + `hn` | Joined 177164, with explicit interpretation alternatives. |
| 2.33 | Absent line-22 material | Empty 177223 and erased `lm` 177224 preserved. |
| 2.33 | `ˤmyd` | `ˤmy` 177275 and erased `d` 177276. |
| 2.33 | `ytn` + `hm` | Separate physical tokens 177237–177238; paired whole-word analysis. |
| 2.36 | `ṣḥrt` + `xnṯb` | Joined 177459; unresolved. |
| 2.36 | Absent empty tokens | Preserve 177472 and 177511. |
| 2.36 | `xxxxḥwtm` | Damaged 177514 and lexical `ḥwtm` 177515. |
| 2.36 | `hnxxx` | Deictic 177526 and damaged 177527. |
| 2.39 | `alkxxx` | Readable 177716 and damaged 177717. |
| 2.39 | `ib` + `ˤltn` | Joined 177730; two lexical analyses in one physical-token row. |

## Parser and linter repairs

The reconciliation exposed three implementation defects, repaired with regression
tests:

1. The reconstruction decoder omitted `ś` from its accepted letters, silently
   dropping that consonant from forms such as `śśw/m`.
2. Feature validation applied suffixes in a later lexical component to an earlier
   noun in a multiword token. It now validates aligned components separately.
3. Stem normalization removed `:d` from D-passive analyses. Dpass now requires
   `:d:pass`, and the corresponding Lpass rule requires `:l:pass`.

The generic `twḥln` override also now encodes its already-declared second-person
feminine singular POS with `!t==!` in both D and Dpass alternatives.

## Validation and limits

- All 15 archived sources match the supplied Git revision byte-for-byte.
- All reviewed rows have eight columns; token coverage, surfaces and sign spans
  pass the preservation checks described above. Existing nonempty comments survive.
- Final reviewed lint: **0 errors, 31 warnings** across all 15 files. The earlier
  twelve-file baseline had five schema errors. Warnings include DULAT lookup
  fallbacks, lexicalized-preposition policies and retained uncertain analyses;
  zero errors does not mean every philological reading is settled.
- Reconstruction: **983 analysis variants, 0 mismatches**, with four explicitly
  paired merge rows checked separately.
- Split audit: **2 merge pairs, 0 issues** (2.15 and 2.33).
- Full agent unit suite: **1,065 tests passed**.
- The current pipeline successfully regenerated 2.16, 2.33, 2.36 and 2.39 under
  TF 0.2.8 into scratch output with its step-change safeguard enabled. In
  particular, `twḥln` retains both `!t==!wḥl[:d~n` and `!t==!wḥl[:d:pass~n`.

Tracked `auto_parsing/**` files are not part of this import. Scratch regeneration
still exposes the previously identified automatic nominal-case/state defaults;
the generator does not copy reviewed case assignments. Neither reconstruction
nor the analysis-string agreement score proves that its POS case assignments
are correct. This review therefore does not claim to fix the earlier KTU 1.5
automatic nominative issue.

The three added tablets retain 50 unresolved token IDs, principally damage,
erasures and empty tokens, including the readable uncertainties identified above.
Alternative rows and qualified comments are deliberate review decisions, not
unqualified acceptance of every source proposal.

### Reproduce the main checks

From the repository root (Bash):

```bash
tablets=(2.10 2.11 2.12 2.13 2.14 2.15 2.16 2.17 2.23 2.26 2.30 2.33 2.36 2.38 2.39)
files=()
for tablet in "${tablets[@]}"; do files+=("reviewed/KTU $tablet.tsv"); done
agent/.venv/bin/python agent/linter/lint.py "${files[@]}"
agent/.venv/bin/python .agents/skills/audit-ugaritic-analysis-reconstruction/scripts/check_reconstruction.py "${files[@]}"
agent/.venv/bin/python .agents/skills/audit-split-token-migrations/scripts/audit_split_token_pairs.py "${files[@]}"
(cd agent && .venv/bin/python -m unittest discover -s tests)
git -c core.whitespace=-blank-at-eol diff --check
```
