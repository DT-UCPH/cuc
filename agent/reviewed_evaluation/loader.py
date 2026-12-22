"""Load the analyses of tablet files and pair reviewed files with automatic tables."""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path

from annotations.readings import analyses_of_word
from reviewed_normalization import normalize_reviewed_analysis

from .models import EvaluationPair, MorphologyDataset, MorphologyToken


def _word_analyses(document: dict) -> Iterator[tuple[str, dict, list[dict]]]:
    """The line, the word and its alternatives. An analysis that joins TF words belongs to each of them."""
    for annotation in document.get("annotations", []):
        for index, word in enumerate(annotation["words"]):
            yield annotation["target"]["start"]["line"], word, analyses_of_word(annotation, index)
    for line in document.get("lines", []):
        for word in line["words"]:
            yield line["line"], word, word["alternatives"]


class MorphologyLoader:
    """Load the analyses of an annotation file or an automatic table by word."""

    def load(self, path: Path) -> MorphologyDataset:
        analyses_by_id: dict[str, set[str]] = defaultdict(set)
        words: dict[str, tuple[str, str]] = {}
        for reference, word, alternatives in _word_analyses(json.loads(path.read_text(encoding="utf-8"))):
            token_id = str(word["tokenId"])
            words.setdefault(token_id, (word["surface"], reference))
            analyses = (normalize_reviewed_analysis(item["analysis"]) for item in alternatives)
            analyses_by_id[token_id].update(value for value in analyses if value)
        return MorphologyDataset(
            label=path.name,
            source_path=path,
            tokens_by_id={
                token_id: MorphologyToken(
                    token_id=token_id, surface=surface, ref=reference,
                    analyses=frozenset(analyses_by_id[token_id]),
                )
                for token_id, (surface, reference) in sorted(words.items(), key=lambda item: int(item[0]))
            },
        )

    @staticmethod
    def empty(label: str) -> MorphologyDataset:
        return MorphologyDataset(label=label, source_path=None, tokens_by_id={})


class EvaluationTargetResolver:
    """Pair each reviewed file with the automatic table of the same name."""

    def resolve(self, reviewed_path: Path, auto_path: Path | None) -> list[EvaluationPair]:
        if not reviewed_path.exists():
            raise FileNotFoundError(f"Reviewed path not found: {reviewed_path}")
        single = reviewed_path.is_file()
        if not single and auto_path is not None and auto_path.is_file():
            raise ValueError("Auto path must be a directory when reviewed path is a directory.")
        pairs = []
        for path in [reviewed_path] if single else sorted(reviewed_path.glob("KTU *.json")):
            match = auto_path
            if auto_path is not None and auto_path.is_dir():
                match = auto_path / path.name if (auto_path / path.name).exists() else None
            pairs.append(EvaluationPair(label=path.name, reviewed_path=path, auto_path=match))
        return pairs
