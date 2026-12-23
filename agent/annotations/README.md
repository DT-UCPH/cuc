# CUC annotation files

Each JSON file contains one tablet. The corpus version and transcription
fingerprint identify the source snapshot. An annotation is about
one place: one or more neighbouring words of the TF text. It has a stable ID and
one or more alternatives, which are all the ways to read and analyse that place.
Places do not overlap, so everything about a word is in one annotation.

## Reading

An alternative normally reads the TF word as it is. When it reads something else,
`reading` says what, as an edition prints it:

| Text | `reading` | |
|---|---|---|
| `in . bb` | `inbb` | the scribe or the edition divides one word |
| `dkym` | `d k ym` | one TF word is three words |
| `]šb` | `[n]šb` | a restored letter |
| `ašt . n` | `aštn<n>` | an added letter |

Restored letters stand in `[ ]`, added ones in `< >`, erased or superfluous ones in
`[[ ]]` or `{ }`. The letters outside `[[ ]]` and `{ }` have to agree with the analysis.
When a reading has several words, `parts` has one analysis for each of them, in the same
order. Alternatives of one place can divide it differently.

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
a separate batch. The TSVs held in Git remain the archive for the import.

```sh
python -m agent.annotations lint --morphology \
  --source-dir "$TF_EXPORT" --tf-version 0.3.0 "$NEW_DIRECTORY/KTU 1.1.json"
```

The linter checks the JSON schema, canonical formatting, places, source
snapshot and morphology. With `--morphology`, it runs the corpus rules that
are independent of licensed dictionaries. Linguistic diagnostics refer to
the annotation and alternative IDs. Existing linguistic errors can therefore
be tracked through the format conversion. Without a source export, lint
checks the schema, unique IDs and formatting.

Imported `MERGE WITH` pairs become one annotation with a joined reading. The import
puts project-only remarks after the old `##` separator into a comment marked `internal`.

Each alternative has its own `language`, `writingSystem` and list of
`comments`, so one word can have an Ugaritic and a Hurrian analysis. A comment
can name its author. `internal` marks a comment that is not meant for users of
the corpus. `schema-v4.json` lists the accepted values.

`lexemes` names the lexemes of the analysis in the corpus's own
[lexicon](../../docs/lexicon.md). When a lexeme cannot be given, `unresolved`
says why: `unidentified` (a reviewer could not identify the word), `not-found`
or `ambiguous`. Without `lexemes` nobody has checked the word yet.

A field is empty when nothing is known. A lone `?` is refused.

## Versions

`schemaVersion` identifies the annotation format. `python -m agent.annotations
upgrade FILE` converts a file of an older version. `tfVersion` and the
transcription fingerprint identify the text. Future schema updates need an
explicit converter and an import fixture for the previous version. The current
CLI reports unsupported versions before writing. Changes to corpus anchors
require a separate migration with the old and new transcription snapshots.
