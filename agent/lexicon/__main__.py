"""Check and format the lexicon, and import it once from the Ugaritic Lexeme Registry."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
import tempfile

from .model import check_lexicon, format_lexeme, read_lexicon
from .ulr_import import import_registry

DEFAULT = Path("lexicon")


def write_new_directory(directory: Path, files: dict[str, str]):
    if directory.exists():
        raise FileExistsError(f"Choose a new output directory: {directory}")
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".cuc-lexicon-", dir=directory.parent) as stage:
        output = Path(stage) / "lexicon"
        output.mkdir()
        for name, text in files.items():
            (output / name).write_bytes(text.encode("utf-8"))
        output.rename(directory)


def print_issues(issues) -> int:
    for issue in issues:
        print(f"{issue['file']}: {issue['message']}")
    return 1 if issues else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m agent.lexicon", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="report every problem with the lexicon")
    check.add_argument("directory", nargs="?", type=Path, default=DEFAULT)
    tidy = commands.add_parser("format", help="rewrite every lexeme file in canonical form")
    tidy.add_argument("directory", nargs="?", type=Path, default=DEFAULT)
    load = commands.add_parser("import-ulr", help="convert the registry's TSV files into a new lexicon directory")
    load.add_argument("registry", type=Path, help="the registry's data/lexeme_registry directory")
    load.add_argument("--out-dir", type=Path, required=True, help="a directory that does not exist yet")
    load.add_argument("--report", type=Path, help="write the list of decisions to review here")
    arguments = parser.parse_args(argv)

    if arguments.command == "check":
        return print_issues(check_lexicon(arguments.directory))
    if arguments.command == "format":
        for document in read_lexicon(arguments.directory).values():
            path = arguments.directory / f"{document['id']}.json"
            if path.is_file():
                path.write_text(format_lexeme(document), encoding="utf-8")
        return print_issues(check_lexicon(arguments.directory))
    files, report = import_registry(arguments.registry)
    try:
        write_new_directory(arguments.out_dir, files)
    except FileExistsError as error:
        print(error, file=sys.stderr)
        return 2
    if arguments.report:
        arguments.report.write_text(report, encoding="utf-8")
    print(report.split("\n\n")[1])
    return print_issues(check_lexicon(arguments.out_dir))


if __name__ == "__main__":
    sys.exit(main())
