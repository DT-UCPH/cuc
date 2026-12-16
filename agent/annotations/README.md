# CUC annotation files

Each JSON file contains one tablet. The corpus version and transcription
fingerprint identify the source snapshot. An annotation has a stable ID,
a selection in that snapshot and one or more alternatives. Primary
annotations occupy disjoint ranges. Secondary annotations can record a
competing segmentation alongside the primary analyses.

The start and end positions use Unicode code points within a printed line.
The end position is exclusive. An occurrence number distinguishes repeated
line labels in the source export. A selection that crosses a line includes a
line break. The exact text and surrounding context let the reviewer verify
the selection after a corpus update. The source fingerprint includes italic
runs and line boundaries when the export provides them.

## Import and validate

Install the root `requirements.txt` and run these commands from the corpus
checkout. Use the exported raw TF tablet directory for word-aligned legacy TSV.
For Reviewer range records, use the export from the matching Reviewer
navigation cache with its `readings.json` and `boundaries.json` files.

```sh
python -m agent.annotations import-legacy \
  --source-dir "$TF_EXPORT" --tf-version 0.3.0 'KTU 1.1.tsv'
```

The preview reports issues by input file and row. Add
`--out-dir "$NEW_DIRECTORY"` to write the converted files after a clean
preview. Each batch writes to a new directory. If any input requires a
decision, resolve the source records or import the unaffected tablets as
a separate batch. The reviewed TSVs were removed in December 2026. Git keeps them
up to commit `039e5370`.

```sh
python -m agent.annotations lint --morphology \
  --source-dir "$TF_EXPORT" --tf-version 0.3.0 "$NEW_DIRECTORY/KTU 1.1.json"
```

The linter checks the JSON schema, canonical formatting, ranges, source
snapshot and morphology. With `--morphology`, it runs the corpus rules that
are independent of licensed dictionaries. Linguistic diagnostics refer to
the annotation and alternative IDs. Existing linguistic errors can therefore
be tracked through the format conversion. Without a source export, lint
checks the schema, unique IDs and formatting.

Imported `MERGE WITH` pairs record the legacy reconstruction convention,
which checks the combined TF surface. Newly entered ranges use the
edited-reading rules. The import puts project-only remarks after the old
`##` separator into a comment marked `internal`.

## Comments

Each alternative has a list of `comments`. A comment has its `content` (text and
citations) and, when they are known, one `author` and the time it was `created`.
`internal` marks a remark for the project that is not meant for users of the
corpus. Reviewers add and remove whole comments. `CUC parser` is the author of a
comment that a reviewer took over from the automatic parsing. Comments without
an `author` date from before authors were recorded.

The language of an analysis belongs in its `language` field, never in a comment.

## Lexemes

Each alternative names lexemes of the corpus's own lexicon
([docs/lexicon.md](../../docs/lexicon.md)) in `lexemes`, with one item for each
lexeme, in the order of the analysis. Most alternatives have one. Suffixes and
enclitics are morphology and are not listed.

```json
"lexemes": [{"id": "ULR-00033"}, {"id": "ULR-03548", "sense": "ULR-03548-1"}]
```

`sense` is given when the lexeme has several senses and the meaning is known.
An item without a lexeme says why:

| `unresolved` | meaning |
|---|---|
| `not-found` | a program looked and found no lexeme for the label |
| `ambiguous` | the label fits several lexemes, and neither the part of speech nor the gloss decides |
| `unidentified` | a reviewer could not identify the word. `by` can say who |

An alternative without `lexemes` has not been checked.

`references` on an item keeps what a reviewer named in DULAT (`dulat`), GlOS
(`glos`) or Th. Richter's *Bibliographisches Glossar des Hurritischen*
(`richter`) and the lexicon does not say: an entry chosen by hand, with its key
and page, or a label that leads to no lexeme.

DULAT labels are not stored otherwise. The linter and the editor derive them
from the lexeme's links, and turn a label that a reviewer types back into
lexemes: by the label, then by the part of speech, then by the gloss. `bʕl (II)`
is the god with `DN m. sg.` and the common noun with `n. m. sg.`. An edit that
changes neither the dictionary fields nor the part of speech nor the gloss keeps
the lexemes as they are. The code is in `lexemes.py`. The lexicon is the
`lexicon/` directory beside the toolkit, or the one that `CUC_LEXICON` names.

```sh
python -m agent.annotations lexemes annotations/*.json
```

lists what a person has to decide: labels that lead to no lexeme or to several,
and analyses whose part of speech is not the lexeme's. `lint` refuses a lexeme
or sense that the lexicon does not have. It warns about a lexeme that was merged
into another, and `upgrade` replaces it.

The parser writes the same field in `auto_parsing/`, for Ugaritic words only.
Its tables keep the DULAT label in `dulat`, so they have no `references`.

## Language and writing system

Each alternative has its own `language` and `writingSystem`: the language it
reads the word or range in, and the writing system it reads the signs in. One
word can have an Ugaritic and a Hurrian analysis. Imports and edits record both
fields on every alternative; a new analysis starts from the language TF gives
the word. The other languages are `hurrian`,
`akkadian`, `sumerian`, `hittite` and `egyptian`. The other writing systems are
`alphabetic-short` (the short alphabet), `logosyllabic` and `hieroglyphic`. Both
fields also accept `unassigned` and `non-linguistic`.

The morphology rules are Ugaritic, so the linter applies them only to analyses
with the language `ugaritic`. Numbers in figures keep their own check in any
language.

## Versions

`schemaVersion` identifies the annotation format, now 3. Files of version 1 had
one comment text per alternative and separate `reviewNotes`. Files of versions 1
and 2 had DULAT, GlOS and Richter entries in `dulat`, `glos` and `richter`
instead of `lexemes`. Convert such files in place with

```sh
python -m agent.annotations upgrade annotations/*.json
```

The conversion also drops the sentence "No Ugaritic analysis (...)." with which
the parser once recorded the language of a word. It moves a `language` and
`writingSystem` of the annotation, as files of version 1 and early files of
version 2 had them, to each of its alternatives; where neither has them, they
are `ugaritic` and `alphabetic`. Run `upgrade` on current files too when lexemes
have been merged or the lexicon has grown: it looks up again the labels that led
to no lexeme.

`tfVersion` and the
transcription fingerprint identify the text. Future schema updates need an
explicit converter and an import fixture for the previous version. The current
CLI reports unsupported versions before writing. Changes to corpus anchors
require a separate migration with the old and new transcription snapshots.
