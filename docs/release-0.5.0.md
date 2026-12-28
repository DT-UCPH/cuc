# CUC 0.5.0 (in preparation)

CUC 0.5.0 adds 828 texts to 0.4.0 and keeps all its 456 tablets. It holds the
text only: the analyses in `annotations/` are not part of these files.

| Node type | 0.4.0 | 0.5.0 |
| --- | ---: | ---: |
| `sign` | 177,132 | 297,999 |
| `word` | 33,012 | 61,872 |
| `line` | 9,554 | 20,252 |
| `column` | 534 | 1,451 |
| `tablet` | 456 | 1,284 |
| `boundary` | 1,417 | 3,976 |
| `alias` | 3 | 38 |
| `stroke` | 0 | 8 |

Of the signs, 3,977 are invisible synthetic slots (1,418 in 0.4.0). Node
numbers differ from those of 0.4.0. Match words by tablet, line and reading.

## New texts

| Source | `source_edition` | Texts |
| --- | --- | --- |
| ORACC, project aemw/ugarit (CC0) | `ORACC aemw/ugarit` | 803: 769 of KTU 4, 29 of KTU 6, 5 of KTU 2 |
| Finished reviews of KTU³ | no value | 10: KTU 1.110, 4.18, 4.52, 4.59, 4.63, 4.109, 4.432, 4.549, 4.731, 4.801 |
| RIH II | `RIH II` | 15: KTU 4.781, 4.813, 4.814, 6.75, 9.461, 9.468, 9.470, 9.474, 9.481, 9.489, 9.491, 9.507, RIH 2002/01, 89/01, 97/01 + 97/02 |

The ORACC texts give ORACC's readings, not those of KTU³. They were converted
automatically and were not proofread tablet by tablet for this corpus. An
ORACC text is used only where no other source has the tablet.

There are 35 new catalogue aliases, such as KTU 1.34 → KTU 1.26 fragm. b,
KTU 1.145 → KTU 1.103 and KTU 4.26 → KTU 2.7.

## Changes within the tablets of 0.4.0

- KTU 1.16, 1.17, 1.19 and 2.103 now come from finished reviews. Readings, spacing,
  certainty and surfaces change.
- KTU 1.81 has all its 28 lines; 0.4.0 stopped at line 17.
- KTU 1.152: lines 1-7 are in `fragm. a`; they were in column I.
- KTU 9.446 and 9.525: the line numbers have primes (1′-7′ and 1′-3′). KTU
  9.463, line 1 ends with a divider.
- KTU 4.48 has its Akkadian line.
- Slips of the transcription are corrected in single lines of KTU 1.39,
  1.41, 1.43, 1.55, 1.57, 1.63, 1.71, 1.87, 1.92, 1.96, 1.102, 2.14, 2.32,
  2.70, 2.90, 2.107, 2.111, 3.16, 3.21, 4.22, 4.38, 4.44 and 4.46.
- The text of every line is that of its edition. In 0.4.0, corrections to KTU³
  from later studies stood in the text of 41 lines. They now stand beside it:
  `erratum` names the source, `erratum_text` has the corrected line, and
  `erratum_note` a remark. 43 lines in 12 tablets have one. In KTU 1.17 VI 52
  the text is `[tqll . kdd . dn]il`, as in KTU³, and `erratum_text` has
  `[xxx(x) . kdd . dn]⸢i⸣l` (Müller / Steinberger 2021, 167). To find a
  corrected word, search `erratum_text`. Most of the corrections are from
  Clemens Steinberger, *Verbesserungen zu KTU³*; `erratum_text` and
  `erratum_note` are under its licence, CC BY-SA 4.0.
- The ruling above KTU 1.107, line 1 is no longer a `boundary` but a remark:
  KTU³ does not print it.
- Word division follows the dividers more closely. A divider without a space
  after it now separates two words, and an erased or superfluous divider no
  longer splits one: `yʿny.nn` in KTU 1.124, line 4 is two words, and
  `yrt{. }ḥṣ` in KTU 1.112, line 16 is one.
- KTU 1.7 names its edition in `source_edition`: `Pardee 2020`.
- The words of KTU 1.111, 1.116 and 1.132, which mix Hurrian and Ugaritic, now
  have a `language`. Nine of them are still undecided. Three words of KTU 1.42
  are marked Ugaritic, and five of KTU 4.38 Akkadian.
- 376 of the 456 tablets have the same lines and signs as in 0.4.0.

## New features

- Text formats print the text in the notation of KTU, UDB, EUPT, DULAT or
  D. Pardee: `text-trans-ktu`, `text-trans-udb` and so on. Only the notation
  is theirs. The readings are always those of this corpus.
- `stroke` nodes, with `stroke_function` and `stroke_function_source`, are
  lines drawn inside a line of text.
- `prime` counts the primes after a line number.
- `erratum_text` and `erratum_note`: see above.

## Not included

- Readings of other editions as variants, and nodes for lacunae.

## Checks

- Source lint: only the three findings already known in 0.3.0 and 0.4.0.
- Lint of the finished corpus: no findings.
- `tests/test_release_tf.py` checks 0.5.0 as it checks 0.3.0 and 0.4.0.
