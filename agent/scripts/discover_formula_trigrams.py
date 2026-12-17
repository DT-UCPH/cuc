#!/usr/bin/env python3
"""Discover frequent three-token formulas from parsed tablet TSV files."""

import argparse
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tablet_json import table_lines  # noqa: E402


@dataclass(frozen=True)
class TokenPayload:
    analysis: str
    dulat: str
    pos: str
    gloss: str


@dataclass(frozen=True)
class TrigramRecord:
    first_surface: str
    second_surface: str
    third_surface: str
    first_payload: TokenPayload
    second_payload: TokenPayload
    third_payload: TokenPayload


def _iter_rows(path: Path) -> list[tuple[str, TokenPayload]]:
    out: list[tuple[str, TokenPayload]] = []
    for line in table_lines(path):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = line.split("\t")
        if not parts or not parts[0].isdigit():
            continue
        surface = (parts[1] if len(parts) > 1 else "").strip()
        analysis = (parts[2] if len(parts) > 2 else "").strip()
        dulat = (parts[3] if len(parts) > 3 else "").strip()
        pos = (parts[4] if len(parts) > 4 else "").strip()
        gloss = (parts[5] if len(parts) > 5 else "").strip()
        if not surface or analysis == "?":
            continue
        out.append((surface, TokenPayload(analysis, dulat, pos, gloss)))
    return out


def discover_trigrams(
    out_dir: Path,
    file_glob: str = "KTU 1.*.json",
) -> tuple[Counter[tuple[str, str, str]], dict[tuple[str, str, str], Counter[TrigramRecord]]]:
    count_by_surface_trigram: Counter[tuple[str, str, str]] = Counter()
    payload_by_surface_trigram: dict[tuple[str, str, str], Counter[TrigramRecord]] = defaultdict(
        Counter
    )

    for path in sorted(out_dir.glob(file_glob)):
        rows = _iter_rows(path)
        for idx in range(len(rows) - 2):
            first, second, third = rows[idx], rows[idx + 1], rows[idx + 2]
            key = (first[0], second[0], third[0])
            count_by_surface_trigram[key] += 1
            payload_by_surface_trigram[key][
                TrigramRecord(
                    first_surface=first[0],
                    second_surface=second[0],
                    third_surface=third[0],
                    first_payload=first[1],
                    second_payload=second[1],
                    third_payload=third[1],
                )
            ] += 1
    return count_by_surface_trigram, payload_by_surface_trigram


def main() -> int:
    parser = argparse.ArgumentParser(description="Discover frequent three-token formulas.")
    parser.add_argument("--out-dir", default="out", help="Parsed tablet directory")
    parser.add_argument("--file-glob", default="KTU 1.*.json", help="Tablet filename glob")
    parser.add_argument("--top", type=int, default=60, help="Top N trigrams to print")
    parser.add_argument(
        "--min-count",
        type=int,
        default=6,
        help="Only print trigrams with count >= min-count",
    )
    args = parser.parse_args()

    counts, payloads = discover_trigrams(
        out_dir=Path(args.out_dir),
        file_glob=args.file_glob,
    )

    printed = 0
    for (first_surface, second_surface, third_surface), count in counts.most_common():
        if count < args.min_count:
            continue
        variants = payloads[(first_surface, second_surface, third_surface)]
        top_record, top_count = variants.most_common(1)[0]
        top_share = float(top_count) / float(count)
        print(
            f"{first_surface} {second_surface} {third_surface}\tcount={count}\t"
            f"payload_variants={len(variants)}\ttop_share={top_share:.3f}"
        )
        print(
            "  first:",
            top_record.first_payload.analysis,
            "|",
            top_record.first_payload.dulat,
            "|",
            top_record.first_payload.pos,
            "|",
            top_record.first_payload.gloss,
        )
        print(
            "  second:",
            top_record.second_payload.analysis,
            "|",
            top_record.second_payload.dulat,
            "|",
            top_record.second_payload.pos,
            "|",
            top_record.second_payload.gloss,
        )
        print(
            "  third:",
            top_record.third_payload.analysis,
            "|",
            top_record.third_payload.dulat,
            "|",
            top_record.third_payload.pos,
            "|",
            top_record.third_payload.gloss,
        )
        printed += 1
        if printed >= args.top:
            break

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
