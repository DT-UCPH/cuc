"""Stable comparison of morphology linter errors across token renumbering."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

_ISSUE_RE = re.compile(
    r"^(?P<level>ERROR|WARNING|INFO)\s+(?P<file>.+?):(?P<line>\d+) (?P<details>.*)$"
)
_FIRST_SEEN_LINE_RE = re.compile(r"(?<=first seen on line) \d+")
_IDS_RE = re.compile(r"(?<=ids:) [^;)]+")
_LINES_RE = re.compile(r"(?<=lines:) [^;)]+")
_VERSION_DIR_RE = re.compile(r"^auto_parsing/[^/]+/")


@dataclass(frozen=True)
class RegressionIssue:
    """One linter issue with both diagnostic and comparison representations."""

    level: str
    file: str
    line_id: str
    surface: str
    message: str
    rendered: str

    @property
    def signature(self) -> tuple[str, str, str, str]:
        """Return an identity that deliberately excludes mutable row and token IDs."""
        return (
            self.level,
            normalize_issue_file(self.file),
            self.surface,
            normalize_regression_message(self.message),
        )


def normalize_issue_file(filename: str) -> str:
    """The stable logical path, without temporary checkout prefixes and the file type.

    Tables were TSV files until December 2026, and a baseline can still be one.
    """
    normalized = filename.replace("\\", "/").removesuffix(".json").removesuffix(".tsv")
    marker = "auto_parsing/"
    marker_index = normalized.find(marker)
    if marker_index != -1:
        return normalized[marker_index:]
    return normalized.rsplit("/", maxsplit=1)[-1]


def normalize_regression_message(message: str) -> str:
    """Remove only row/token references that change during TF migrations."""
    normalized = _FIRST_SEEN_LINE_RE.sub(" <line>", message)
    normalized = _IDS_RE.sub(" <ids>", normalized)
    return _LINES_RE.sub(" <lines>", normalized)


def parse_lint_issues(lint_output: str, *, level: str = "ERROR") -> list[RegressionIssue]:
    """Parse linter text while preserving the original line for useful hook output."""
    issues: list[RegressionIssue] = []
    for raw_line in lint_output.splitlines():
        match = _ISSUE_RE.match(raw_line)
        if not match or match.group("level") != level:
            continue

        details = match.group("details")
        if details.startswith("  "):
            line_id = ""
            surface = ""
            message = details.lstrip()
        else:
            parts = details.split(maxsplit=2)
            if len(parts) < 3:
                line_id = ""
                surface = ""
                message = details.strip()
            else:
                line_id, surface, message = parts

        issues.append(
            RegressionIssue(
                level=match.group("level"),
                file=match.group("file"),
                line_id=line_id,
                surface=surface,
                message=message,
                rendered=raw_line,
            )
        )
    return issues


def read_lint_issues(path: Path, *, level: str = "ERROR") -> list[RegressionIssue]:
    """Read and parse one linter output file."""
    return parse_lint_issues(path.read_text(encoding="utf-8"), level=level)


def cross_version_signature(issue: RegressionIssue) -> tuple[str, str, str, str]:
    """The signature of an issue with the TF version directory left out.

    Used when a new automatic version is compared with the same tablet in an
    earlier version; ordinary comparisons keep versions apart.
    """
    level, filename, surface, message = issue.signature
    return level, _VERSION_DIR_RE.sub("auto_parsing/", filename), surface, message


def find_new_issues(
    baseline: list[RegressionIssue],
    candidate: list[RegressionIssue],
    *,
    across_versions: bool = False,
    known_surfaces: set[str] | None = None,
) -> list[RegressionIssue]:
    """Return candidate occurrences not covered by the baseline multiset.

    With ``known_surfaces``, issues on a surface the baseline text does not
    contain are left out: a word the earlier text did not have cannot regress.
    """
    key = cross_version_signature if across_versions else (lambda issue: issue.signature)
    remaining = Counter(key(issue) for issue in baseline)
    new_issues: list[RegressionIssue] = []
    for issue in candidate:
        if known_surfaces is not None and issue.surface and issue.surface not in known_surfaces:
            continue
        if remaining[key(issue)] > 0:
            remaining[key(issue)] -= 1
        else:
            new_issues.append(issue)
    return new_issues
