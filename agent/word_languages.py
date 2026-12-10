"""The language Text-Fabric gives each word.

The automatic tables analyse every word as Ugaritic, whatever its language. Whoever uses them
asks here which words are not Ugaritic, so that their analyses are only taken as a proposal.
"""

from __future__ import annotations

from collections.abc import Iterable
from functools import lru_cache
from pathlib import Path

from project_paths import get_project_paths


WORD_LANGUAGES_FILENAME = "word_languages.json"


@lru_cache(maxsize=4)
def _ugaritic_words(path: Path) -> frozenset[int]:
    """Nodes with the value "Ugaritic" in a TF node feature.

    A line is "value" for the node after the previous one, or "nodes<TAB>value",
    where nodes are numbers and ranges such as "13-14,16".
    """
    _metadata, _, data = path.read_text(encoding="utf-8").partition("\n\n")
    words = set()
    last = 0
    for line in data.splitlines():
        nodes, tab, value = line.partition("\t")
        if not tab:
            nodes, value = str(last + 1), line
        for part in nodes.split(","):
            first, _, end = part.partition("-")
            last = int(end or first)
            if value == "Ugaritic":
                words.update(range(int(first), last + 1))
    return frozenset(words)


def words_outside_ugaritic(tokens: Iterable[str], version: str, tf_root: Path | None = None) -> set[str]:
    """Words that this TF version labels with another language or leaves without one.

    Empty for a version that has no word languages.
    """
    path = (tf_root or get_project_paths().tf_root_dir) / version / "language.tf"
    if not path.is_file():
        return set()
    ugaritic = _ugaritic_words(path)
    return {token for token in tokens if int(token) not in ugaritic}
