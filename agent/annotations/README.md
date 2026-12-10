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
  --source-dir "$TF_EXPORT" --tf-version 0.3.0 'reviewed/KTU 1.1.tsv'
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

The linter checks the JSON schema, canonical formatting, ranges, source
snapshot and morphology. With `--morphology`, it runs the corpus rules that
are independent of licensed dictionaries. Linguistic diagnostics refer to
the annotation and alternative IDs. Existing linguistic errors can therefore
be tracked through the format conversion. Without a source export, lint
checks the schema, unique IDs and formatting.

An alternative can carry a `richter` link to an entry in Th. Richter's
*Bibliographisches Glossar des Hurritischen* (label, key and page). It is
meant for Hurrian words. The TSV has no column for it, so a TSV export
reports the loss.

Imported `MERGE WITH` pairs record the legacy reconstruction convention,
which checks the combined TF surface. Newly entered ranges use the
edited-reading rules. The import puts project-only remarks after the old
`##` separator into the typed `reviewNotes` field.

Each word or range has one `language` and one `writingSystem` across its
alternatives. Missing fields in older JSON mean `ugaritic` and `alphabetic`.
Imports and edits record both fields. Other values are `hurrian` and
`akkadian` for language, and `logosyllabic` for writing system.

## Compatibility export

```sh
python -m agent.annotations export-tsv \
  --source-dir "$TF_EXPORT" --tf-version 0.3.0 "$NEW_DIRECTORY/KTU 1.1.json"
```

The preview lists ranges and metadata that the old word table cannot carry.
Use `--allow-loss --out-dir "$PROJECTION_DIRECTORY"` to write the reported
projection for an older tool. DULAT and GlOS remain readable labels in the
projection. Review and publish the JSON files.

## Versions

`schemaVersion` identifies the annotation format. `tfVersion` and the
transcription fingerprint identify the text. Future schema updates need an
explicit converter and an import fixture for the previous version. The current
CLI reports unsupported versions before writing. Changes to corpus anchors
require a separate migration with the old and new transcription snapshots.
