#!/usr/bin/env python3
"""Export the Ugaritic analyses of words the automatic parsing leaves out because of their language.

The automatic TSVs keep "?" for words that TF labels Hurrian or Akkadian, or leaves without a
language. A reviewer who decides that such a word is Ugaritic needs the parser's proposal for it.
This script parses every word as Ugaritic in a temporary directory and writes the analyses of
just those words to held_out_words.json beside the automatic TSVs:

    {"<word ID>": [[surface, analysis, DULAT, POS, gloss, comment], ...]}

A word for which the parser finds nothing is not listed.
"""

import argparse
import json
from pathlib import Path
import sys
import tempfile

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from project_paths import get_project_paths  # noqa: E402
from word_languages import load_word_languages, skipped_word_languages  # noqa: E402


HELD_OUT_FILENAME = "held_out_words.json"


def held_out_analyses(source_dir: Path, parsed_dir: Path) -> dict[str, list[list[str]]]:
    """The analyses in parsed_dir of the words that source_dir marks as skipped."""
    manifest = load_word_languages(source_dir)
    if manifest is None:
        raise ValueError(f"{source_dir} has no word-language metadata. Export it again.")
    words: dict[str, list[list[str]]] = {}
    for name in sorted(manifest):
        skipped = skipped_word_languages(source_dir / name, manifest)
        if not skipped:
            continue
        for raw in (parsed_dir / name).read_text(encoding="utf-8").splitlines():
            token, *fields = raw.split("\t")
            if token in skipped and fields[1] != "?" and fields[3] != "numeric":
                words.setdefault(token, []).append(fields)
    return dict(sorted(words.items(), key=lambda item: int(item[0])))


def write_analyses(path: Path, words: dict[str, list[list[str]]]) -> None:
    lines = [f"{json.dumps(token)}: {json.dumps(rows, ensure_ascii=False)}" for token, rows in words.items()]
    path.write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8")


def main() -> int:
    from pipeline.tablet_parsing import PipelineConfig, TabletParsingPipeline

    paths = get_project_paths(REPO_ROOT)
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source-dir", type=Path, required=True, help="Exported raw tablets of one TF version")
    parser.add_argument("--out-dir", type=Path, required=True, help="auto_parsing/<the same TF version>")
    parser.add_argument("--dulat-db", type=Path, default=paths.default_dulat_db())
    parser.add_argument("--udb-db", type=Path, default=paths.default_udb_db())
    args = parser.parse_args()
    source_dir = args.source_dir.resolve()
    with tempfile.TemporaryDirectory() as staging:
        # The whole corpus, so that the corpus-wide steps and the change limit see what they expect.
        parsed = Path(staging) / args.out_dir.name
        TabletParsingPipeline(PipelineConfig(
            source_dir=source_dir, out_dir=parsed, dulat_db=args.dulat_db, udb_db=args.udb_db,
            refresh_reports=False, analyse_skipped_languages=True,
        )).run()
        words = held_out_analyses(source_dir, parsed)
    write_analyses(args.out_dir / HELD_OUT_FILENAME, words)
    print(f"{len(words)} words written to {args.out_dir / HELD_OUT_FILENAME}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
