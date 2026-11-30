"""Import, validate and format versioned CUC annotation documents."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
import tempfile

from .export import export_tablet
from .legacy import import_tablet
from .linguistics import lint_morphology
from .source import SourceExport
from .validation import format_document, strict_json, validate_document


def write_batch(directory: Path, files: dict[str, str]):
    if directory.exists():
        raise FileExistsError(f"Choose a new output directory: {directory}")
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".cuc-import-", dir=directory.parent) as stage:
        output = Path(stage) / "annotations"
        output.mkdir()
        for name, text in files.items():
            (output / name).write_bytes(text.encode("utf-8"))
        output.rename(directory)


def import_legacy(args) -> int:
    source_export = SourceExport(args.source_dir, args.tf_version)
    files = {}
    results = []
    names = set()
    for path in args.files:
        if not re.fullmatch(r"KTU [0-9]+\.[0-9]+\.tsv", path.name):
            raise ValueError(f"Expected a legacy tablet TSV name: {path}")
        if path.stem in names:
            raise ValueError(f"More than one input for {path.stem}")
        names.add(path.stem)
        source = source_export.tablet(path.stem)
        document, errors = import_tablet(path.read_text(encoding="utf-8-sig"), source)
        errors.extend(validate_document(document, source))
        if not errors:
            files[path.stem + ".json"] = format_document(document)
        results.append({
            "file": str(path), "annotations": len(document["annotations"]), "issues": errors,
        })

    success = not any(result["issues"] for result in results)
    print(json.dumps({"tablets": results}, ensure_ascii=False, indent=2))
    if success and args.out_dir is not None:
        write_batch(args.out_dir, files)
    return int(not success)


def lint(args) -> int:
    results = []
    export = SourceExport(args.source_dir, args.tf_version) if args.source_dir else None
    for path in args.files:
        raw = path.read_bytes().decode("utf-8")
        document = strict_json(raw)
        problems = validate_document(document)
        if not problems:
            if path.name != document["tablet"] + ".json":
                problems.append({"message": "Filename must match the tablet identifier"})
            if export is not None:
                problems.extend(validate_document(document, export.tablet(document["tablet"])))
            if raw != format_document(document):
                problems.append({"message": "JSON formatting differs from the canonical representation"})
        if args.morphology and not problems:
            problems.extend(lint_morphology(document))
        results.append({"file": str(path), "issues": problems})
    print(json.dumps({"tablets": results}, ensure_ascii=False, indent=2))
    return int(any(issue.get("severity", "error") == "error"
                   for result in results for issue in result["issues"]))


def export_tsv(args) -> int:
    files = {}
    results = []
    export = SourceExport(args.source_dir, args.tf_version)
    blocked = False
    for path in args.files:
        document = strict_json(path.read_text(encoding="utf-8"))
        problems = validate_document(document)
        if problems:
            blocked = True
        else:
            source = export.tablet(document["tablet"])
            problems = validate_document(document, source)
            if problems:
                blocked = True
            else:
                name = document["tablet"] + ".tsv"
                if name in files:
                    raise ValueError(f"More than one input for {document['tablet']}")
                files[name], problems = export_tablet(document, source)
                blocked |= bool(problems) and not args.allow_loss
        results.append({"file": str(path), "issues": problems})
    print(json.dumps({"tablets": results}, ensure_ascii=False, indent=2))
    if not blocked and args.out_dir is not None:
        write_batch(args.out_dir, files)
    return int(blocked)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    importer = commands.add_parser("import-legacy", help="Preview or convert reviewed TSV files")
    importer.add_argument("--out-dir", type=Path, help="New directory for a successful import")
    importer.add_argument("--source-dir", type=Path, required=True, help="Export of the matching TF version")
    importer.add_argument("--tf-version", required=True)
    importer.add_argument("files", type=Path, nargs="+")
    importer.set_defaults(run=import_legacy)
    linter = commands.add_parser("lint", help="Validate schema, formatting and optional TF anchors")
    linter.add_argument("--source-dir", type=Path, help="Export of the matching TF version")
    linter.add_argument("--tf-version")
    linter.add_argument("--morphology", action="store_true", help="Run the corpus morphology linter")
    linter.add_argument("files", type=Path, nargs="+")
    linter.set_defaults(run=lint)
    exporter = commands.add_parser("export-tsv", help="Preview or write a word-aligned TSV projection")
    exporter.add_argument("--source-dir", type=Path, required=True, help="Export of the matching TF version")
    exporter.add_argument("--tf-version", required=True)
    exporter.add_argument("--out-dir", type=Path, help="New directory for the projected files")
    exporter.add_argument("--allow-loss", action="store_true", help="Write even with reported omissions")
    exporter.add_argument("files", type=Path, nargs="+")
    exporter.set_defaults(run=export_tsv)
    args = parser.parse_args()
    if bool(args.source_dir) != bool(args.tf_version):
        parser.error("--source-dir and --tf-version must be used together")
    try:
        return args.run(args)
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
