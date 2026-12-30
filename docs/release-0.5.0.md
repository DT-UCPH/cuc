# CUC 0.5.0

The corpus has grown from 456 to 1,284 texts. Most of the 828 additions are
administrative records, including lists of people and accounts of goods.

You can now search the text and the word analyses together in Text-Fabric.
You can find verbs by stem, read them in context and check what
other readings the annotators considered. The analyses cover 35,016 of the
61,880 words in the corpus.

See the [quick start](../README.md#getting-started) for a first example.
If you used 0.4.0, look up saved references by tablet, line and reading.
Node numbers have changed.

## Corpus size

| Node type | 0.4.0 | 0.5.0 |
| --- | ---: | ---: |
| `sign` | 177,132 | 298,016 |
| `word` | 33,012 | 61,880 |
| `line` | 9,554 | 20,252 |
| `column` | 534 | 1,451 |
| `tablet` | 456 | 1,284 |
| `boundary` | 1,417 | 3,975 |
| `alias` | 3 | 38 |
| `stroke` | 0 | 8 |
| `analysis` | 0 | 39,174 |
| `comment` | 0 | 24,339 |
| `lex` | 0 | 3,787 |

The sign count includes 3,976 invisible slots that mark positions in the text
(1,418 in 0.4.0).

## New texts

| Source | `source_edition` | Texts |
| --- | --- | --- |
| ORACC, project aemw/ugarit (CC0) | `ORACC aemw/ugarit` | 803: 769 of KTU 4, 29 of KTU 6, 5 of KTU 2 |
| Finished reviews of KTU³ | no value | 10: KTU 1.110, 4.18, 4.52, 4.59, 4.63, 4.109, 4.432, 4.549, 4.731, 4.801 |
| RIH II | `RIH II` | 15: KTU 4.781, 4.813, 4.814, 6.75, 9.461, 9.468, 9.470, 9.474, 9.481, 9.489, 9.491, 9.507, RIH 2002/01, 89/01, 97/01 + 97/02 |

We used [ORACC](https://oracc.museum.upenn.edu/aemw/ugarit/) where no other
source was available for a tablet. We converted the texts automatically,
checked 43 against KTU³ and corrected 30 lines in 16 tablets.
The [table below](#corrected-readings) lists those lines.

There are 35 new catalogue aliases, such as KTU 1.34 → KTU 1.26 fragm. b,
KTU 1.145 → KTU 1.103 and KTU 4.26 → KTU 2.7.

## The analyses

The [annotations](../annotations/) cover all 440 tablets analysed for 0.4.0
and 71 of the new texts. The [lexicon](lexicon.md) describes the entries
linked to those analyses.

The analyses are based on the scholarly literature. Most of them were compiled
with AI from DULAT, Tropper's grammar (2012), KTU³, EUPT, and studies and
translations of the single texts. Where a word is discussed or a reading is not
obvious, a note names the work, usually with the page. Most of the analyses still
await review by a specialist. `reviewer` says who made or checked an analysis.

For most analysed words, the word node gives the preferred analysis. If an analysis
splits a word into parts, check `parts` and the individual analysis nodes.
When several words form one unit, count the analysis once.

| Information | Features |
| --- | --- |
| lexeme | `lex`, `lex_id`, `gloss` |
| word class | `sp` (`n`, `vb`, `prep`, `DN` …), `num_type` |
| verb | `vs` stem, `vt` form, `mood`, `ps`, `gn`, `nu`, `energic` |
| noun | `gn`, `nu`, `st`, `case`, `tantum`, `vocative` |
| suffixes and endings | `prs_ps`, `prs_gn`, `prs_nu`, `directive`, `enclitic` |
| as written in the analysis | `analysis`, `pos`, `reading` |
| about the analysis | `reviewer`, `analyses` (how many there are) |

`a/b` means either of two values, and `?` one that cannot be determined. Where a
word has a `reading`, its values are of that reading, not of the letters of the
text.

- An `analysis` node is one analysis of a word. The preferred one has `rank=1`.
  `E.analyses_word.t(word)` gives them all, the preferred one first.
- A `lex` node is a lexeme, over all its occurrences, with glosses in English,
  German, Hebrew, Russian and Ukrainian and the page in DULAT and other dictionaries.
- A `comment` node is a note on an analysis, with its author and the works it cites.
- The text formats `lex-default` and `lex-gloss` print a line in lexemes or glosses.

```python
from tf.app import use

A = use("DT-UCPH/cuc", version="0.5.0")
F, T = A.api.F, A.api.T
for word in F.otype.s("word"):
    if F.sp.v(word) != "vb":
        continue
    print(T.text(word), F.lex.v(word), F.vs.v(word), F.vt.v(word), F.gloss.v(word))
```

## Corrected readings

These lines now follow KTU³. The other ORACC texts have not been checked
line by line.

| Tablet | Lines |
| --- | --- |
| KTU 4.68 | 33 |
| KTU 4.69 | II 10; III 2, 7, 8, 9, 10 |
| KTU 4.102 | 30 |
| KTU 4.110 | 13 |
| KTU 4.141 | II 24; III 8 |
| KTU 4.149 | 13, 14 |
| KTU 4.158 | 10 |
| KTU 4.165 | 8, 16 |
| KTU 4.232 | 6 |
| KTU 4.269 | 7, 30 |
| KTU 4.282 | 1, 16, 17 |
| KTU 4.348 | 9 |
| KTU 4.365 | 12, 17, 33 |
| KTU 4.750 | 3 |
| KTU 4.780 | 2, 12 |
| KTU 4.793 | 12 |

KTU 4.149 follows the order of the sides in KTU³. The first nine lines
in ORACC correspond to lines 10–18 here and vice versa. There is no ruling
after line 18.

## Changes to previously published tablets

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
- In 0.4.0, corrections to KTU³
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

## Text formats and editorial features

- Text formats print the text in the notation of KTU, UDB, EUPT, DULAT or
  D. Pardee: `text-trans-ktu`, `text-trans-udb` and so on. Only the notation
  is theirs. The readings are always those of this corpus.
- `stroke` nodes, with `stroke_function` and `stroke_function_source`, are
  lines drawn inside a line of text.
- `prime` counts the primes after a line number.
- `erratum_text` and `erratum_note`: see above.
