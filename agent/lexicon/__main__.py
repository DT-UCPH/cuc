"""Check and format the lexicon, and import it once from the Ugaritic Lexeme Registry."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import tempfile

from .additions import add_words
from .books import BOOKS, link_articles, read_articles, read_dulat_entries, report as books_report
from .cartu import DECISIONS, analysed_lines, link_glossary, read_glossary
from .evidence import read_dulat, read_eupt
from .model import UNLINKED, check_lexicon, format_lexeme, load_json, read_lexicon
from .moves import apply_moves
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


def link_books(arguments) -> int:
    issues = check_lexicon(arguments.directory)
    if issues:
        return print_issues(issues)
    articles = [article for source in BOOKS if getattr(arguments, source)
                for article in read_articles(source, *getattr(arguments, source))]
    documents = read_lexicon(arguments.directory)
    unlinked = arguments.directory / UNLINKED
    entries = load_json(unlinked.read_text(encoding="utf-8")) if unlinked.is_file() else {}
    result = link_articles(documents, entries, articles, read_dulat_entries(arguments.dulat_cache))
    for identifier, document in documents.items():
        (arguments.directory / f"{identifier}.json").write_bytes(format_lexeme(document).encode("utf-8"))
    unlinked.write_bytes(format_lexeme({"entries": result.unlinked}).encode("utf-8"))
    if arguments.report:
        arguments.report.write_text(books_report(result, documents), encoding="utf-8")
    for source, counts in result.counts.items():
        print(f"{source}: " + ", ".join(f"{count} {outcome}" for outcome, count in counts.items()))
    return print_issues(check_lexicon(arguments.directory))


def link_cartu(arguments) -> int:
    issues = check_lexicon(arguments.directory)
    if issues:
        return print_issues(issues)
    documents = read_lexicon(arguments.directory)
    before = {identifier: format_lexeme(document) for identifier, document in documents.items()}
    path = arguments.directory / UNLINKED
    unlinked = load_json(path.read_text(encoding="utf-8")) if path.is_file() else {}
    result = link_glossary(documents, unlinked, read_glossary(arguments.glossary), read_dulat_entries(arguments.dulat_cache),
                           analysed_lines(arguments.corpus), load_json(DECISIONS.read_text(encoding="utf-8")))
    write_changes(arguments.directory, documents, before)
    path.write_bytes(format_lexeme(unlinked).encode("utf-8"))
    if arguments.report:
        arguments.report.write_text("\n".join(result.lines) + "\n", encoding="utf-8")
    print(", ".join(f"{count} {outcome}" for outcome, count in result.counts.items()))
    return print_issues(check_lexicon(arguments.directory))


def add_list(arguments) -> int:
    issues = check_lexicon(arguments.directory)
    if issues:
        return print_issues(issues)
    documents = read_lexicon(arguments.directory)
    before = {identifier: format_lexeme(document) for identifier, document in documents.items()}
    path = arguments.directory / UNLINKED
    unlinked = load_json(path.read_text(encoding="utf-8")) if path.is_file() else {}
    made = add_words(documents, unlinked, load_json(arguments.words.read_text(encoding="utf-8")), arguments.by)
    write_changes(arguments.directory, documents, before)
    path.write_bytes(format_lexeme(unlinked).encode("utf-8"))
    print(f"{len(made)} new lexemes")
    return print_issues(check_lexicon(arguments.directory))


def move_links(arguments) -> int:
    issues = check_lexicon(arguments.directory)
    if issues:
        return print_issues(issues)
    documents = read_lexicon(arguments.directory)
    before = {identifier: format_lexeme(document) for identifier, document in documents.items()}
    made = apply_moves(documents, load_json(arguments.moves.read_text(encoding="utf-8")), arguments.by)
    changed = write_changes(arguments.directory, documents, before)
    print(f"{changed} lexemes changed, {len(made)} of them new")
    return print_issues(check_lexicon(arguments.directory))


def write_changes(directory: Path, documents: dict, before: dict[str, str]) -> int:
    changed = 0
    for identifier, document in documents.items():
        text = format_lexeme(document)
        if text != before.get(identifier):
            (directory / f"{identifier}.json").write_bytes(text.encode("utf-8"))
            changed += 1
    return changed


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
    load.add_argument("--dulat-cache", type=Path, help="DULAT's articles (SQLite)")
    load.add_argument("--lupt-glossary", type=Path, help="LUPT's glossary (TEI XML); needed with --eupt-philology")
    load.add_argument("--eupt-philology", type=Path, help="a directory of EUPT's *_philology.html pages")
    load.add_argument("--decisions", type=Path,
                      help="preliminary decisions for lexemes no source gives a category and senses no source glosses")
    books = commands.add_parser("link-books", help="link the lexicon to the articles of KWU and Halayqa")
    books.add_argument("directory", type=Path, nargs="?", default=DEFAULT)
    books.add_argument("--dulat-cache", type=Path, required=True, help="DULAT's article cache (SQLite)")
    for source in BOOKS:
        books.add_argument(f"--{source}", type=Path, nargs=2, metavar=("INDEX", "TEXT"),
                           help="an index of the dictionary's articles, and its text")
    books.add_argument("--report", type=Path, help="write the counts and what a person has to look at here")
    cartu = commands.add_parser("link-cartu", help="link the lexicon to the glossary of CARTU, and give its semantic categories")
    cartu.add_argument("glossary", type=Path, help="an index of the glossary (cartu-glossary.json)")
    cartu.add_argument("directory", type=Path, nargs="?", default=DEFAULT)
    cartu.add_argument("--corpus", type=Path, default=Path("."), help="the directory with annotations/ and auto_parsing/")
    cartu.add_argument("--dulat-cache", type=Path, required=True, help="DULAT's article cache (SQLite)")
    cartu.add_argument("--report", type=Path, help="write what a person has to look at here")
    add = commands.add_parser("add-words", help="add the words of another dictionary from a list (additions.py describes it)")
    add.add_argument("words", type=Path, help="the list (JSON)")
    add.add_argument("directory", type=Path, nargs="?", default=DEFAULT)
    add.add_argument("--by", required=True, help="who or what wrote the list")
    move = commands.add_parser("move-links", help="link articles to other lexemes, and merge lexemes, from a list "
                                                  "(moves.py describes it)")
    move.add_argument("moves", type=Path, help="the list (JSON)")
    move.add_argument("directory", type=Path, nargs="?", default=DEFAULT)
    move.add_argument("--by", required=True, help="who or what wrote the list")
    arguments = parser.parse_args(argv)

    if arguments.command == "check":
        return print_issues(check_lexicon(arguments.directory))
    if arguments.command == "format":
        for path in sorted(arguments.directory.glob("*.json")):
            try:
                data = format_lexeme(load_json(path.read_text(encoding="utf-8"))).encode("utf-8")
            except ValueError:
                continue  # check_lexicon reports it
            path.write_bytes(data)
        return print_issues(check_lexicon(arguments.directory))
    if arguments.command == "add-words":
        return add_list(arguments)
    if arguments.command == "move-links":
        return move_links(arguments)
    if arguments.command == "link-cartu":
        return link_cartu(arguments)
    if arguments.command == "link-books":
        return link_books(arguments)
    if bool(arguments.lupt_glossary) != bool(arguments.eupt_philology):
        parser.error("--lupt-glossary and --eupt-philology go together")
    files, report = import_registry(
        arguments.registry,
        dulat=read_dulat(arguments.dulat_cache) if arguments.dulat_cache else None,
        eupt=read_eupt(arguments.lupt_glossary, arguments.eupt_philology) if arguments.eupt_philology else None,
        decisions=json.loads(arguments.decisions.read_text(encoding="utf-8")) if arguments.decisions else None,
    )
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
