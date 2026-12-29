# CUC 0.6.0

CUC 0.6.0 has the same 1,284 texts as 0.5.0 and adds the analyses to the
Text-Fabric files. For 511 tablets every analysed word now has its lexeme,
gloss and grammar, and the notes on it. 30 lines of texts from ORACC are
corrected after KTU³.

The analyses are based on the scholarly literature. Most of them were compiled
with AI from DULAT, Tropper's grammar (2012), KTU³, EUPT, and studies and
translations of the single texts. Where a word is discussed or a reading is not
obvious, a note names the work, usually with the page. Most of the analyses still
await review by a specialist. `reviewer` says who made or checked an analysis.

| Node type | 0.5.0 | 0.6.0 |
| --- | ---: | ---: |
| `sign` | 297,999 | 298,016 |
| `word` | 61,872 | 61,880 |
| `line` | 20,252 | 20,252 |
| `column` | 1,451 | 1,451 |
| `tablet` | 1,284 | 1,284 |
| `boundary` | 3,976 | 3,975 |
| `alias` | 38 | 38 |
| `stroke` | 8 | 8 |
| `analysis` | 0 | 39,174 |
| `comment` | 0 | 24,339 |
| `lex` | 0 | 3,787 |

Node numbers differ from those of 0.5.0. Match words by tablet, line and reading.

## The analyses

35,016 words in 511 tablets have an analysis: the 440 tablets that were
analysed for 0.4.0, and 71 of those that came with 0.5.0. The analyses are those of
the folders `annotations/` and `lexicon/`.

A word has the values of its first analysis:

| | |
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
for word in F.sp.s("vb"):
    print(T.text(word), F.lex.v(word), F.vs.v(word), F.vt.v(word), F.gloss.v(word))
```

## Corrected readings

The texts from ORACC were compared with KTU³ in 43 tablets. These lines did not
have what KTU³ prints and now do:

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

The sides of KTU 4.149 are now in the order of KTU³: the lines 1-9 of 0.5.0 are
lines 10-18, and its lines 10-18 are lines 1-9. There is no ruling after line 18.

The other texts from ORACC have not been compared line by line.

## Checks

- Lint of the finished corpus: no findings.
- Every analysis stands on the word it was made for; none was left out.
- `tests/test_release_tf.py` checks 0.6.0 as it checks the earlier releases.
