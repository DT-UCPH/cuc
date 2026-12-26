# CUC 0.5.0 (in preparation)

CUC 0.5.0 adds 816 texts to 0.4.0 and keeps all its 456 tablets. It holds the
text only: the analyses in `annotations/` are not part of these files.

| Node type | 0.4.0 | 0.5.0 |
| --- | ---: | ---: |
| `sign` | 177,132 | 294,912 |
| `word` | 33,012 | 61,297 |
| `line` | 9,554 | 20,001 |
| `column` | 534 | 1,439 |
| `tablet` | 456 | 1,272 |
| `boundary` | 1,417 | 3,895 |
| `alias` | 3 | 36 |
| `stroke` | 0 | 8 |

Of the signs, 3,896 are invisible synthetic slots (1,418 in 0.4.0). Node
numbers differ from those of 0.4.0. Match words by tablet, line and reading.

## New texts

| Source | `source_edition` | Texts |
| --- | --- | --- |
| ORACC, project aemw/ugarit (CC0) | `ORACC aemw/ugarit` | 804: 769 of KTU 4, 30 of KTU 6, 5 of KTU 2 |
| Finished reviews of KTU³ | no value | 10: KTU 1.110, 4.18, 4.52, 4.59, 4.63, 4.109, 4.432, 4.549, 4.731, 4.801 |
| RIH II | `RIH II` | 2: KTU 9.461, 9.470 |

The ORACC texts give ORACC's readings, not those of KTU³. They were converted
automatically and were not proofread tablet by tablet for this corpus. An
ORACC text is used only where no other source has the tablet.

There are 33 new catalogue aliases, such as KTU 1.34 → KTU 1.26 fragm. b,
KTU 1.145 → KTU 1.103 and KTU 4.26 → KTU 2.7.

## Changes within the tablets of 0.4.0

- KTU 1.16, 1.19 and 2.103 now come from finished reviews. Readings, spacing,
  certainty and surfaces change.
- KTU 1.152: lines 1-7 are in `fragm. a`; they were in column I.
- KTU 9.525: the three lines are 1′-3′. KTU 9.463, line 1 ends with a divider.
- KTU 4.48 has its Akkadian line.
- The words of KTU 1.111, 1.116 and 1.132, which mix Hurrian and Ugaritic, now
  have a `language`. Nine of them are still undecided. Three words of KTU 1.42
  are marked Ugaritic, and five of KTU 4.38 Akkadian.
- The other 449 tablets have the same lines and signs as in 0.4.0.

## New features

- Text formats print the text in the notation of KTU, UDB, EUPT, DULAT or
  D. Pardee: `text-trans-ktu`, `text-trans-udb` and so on. Only the notation
  is theirs. The readings are always those of this corpus.
- `stroke` nodes, with `stroke_function` and `stroke_function_source`, are
  lines drawn inside a line of text.
- `prime` counts the primes after a line number.

## Not included

- Fourteen RIH II texts whose heading or lines the converter does not
  understand yet: RIH 83/02, 2002/01, 97/01 + 97/02, 83/17+, 84/09, 84/05,
  83/47+, 83/23+, 89/01, 83/11A+, 98/02, 83/21, 83/15 and 84/[31,08]. ORACC has
  three of them (KTU 4.781, 4.813, 4.814). They wait for the RIH II text.
- Readings of other editions as variants, and nodes for lacunae.

## Checks

- Source lint: only the three findings already known in 0.3.0 and 0.4.0.
- Lint of the finished corpus: no findings.
- `tests/test_release_tf.py` checks 0.5.0 as it checks 0.3.0 and 0.4.0.
