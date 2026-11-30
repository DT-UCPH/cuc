"""Convert a saved review plan to typed annotations without applying the plan."""

from __future__ import annotations

from collections import defaultdict, deque
from uuid import UUID, uuid5

from .legacy import import_tablet
from .linguistics import lint_morphology
from .source import TabletSource
from .validation import format_document, validate_document


def content_key(alternative: dict) -> str:
    return format_document({key: value for key, value in alternative.items() if key != "id"})


def preserve_alternatives(before: dict, after: dict) -> None:
    """Keep identity for surviving alternatives when the TSV order changes."""
    original = before["alternatives"]
    proposed = after["alternatives"]
    by_content = defaultdict(deque)
    for row in original:
        by_content[content_key(row)].append(row["id"])
    preserved = set()
    unmatched = []
    for row in proposed:
        matches = by_content[content_key(row)]
        if matches:
            row["id"] = matches.popleft()
            preserved.add(row["id"])
        else:
            unmatched.append(row)
    old = [row["id"] for row in original if row["id"] not in preserved]
    if len(old) == len(unmatched) == 1:
        unmatched[0]["id"] = old[0]
        return
    for index, row in enumerate(unmatched):
        row["id"] = str(uuid5(UUID(after["id"]), f"review/{index}/{content_key(row)}"))


def add_reviewers(document: dict, actions: list[dict]) -> None:
    by_token = defaultdict(list)
    for item in document["annotations"]:
        for word in item.get("words", []):
            by_token[word["tokenId"]].append(item)
    for action in actions:
        if not action.get("reviewer") or action["status"] == "removed":
            continue
        # Range records already carry their recorded author and date.
        tokens = set(action.get("tokens", []))
        attribution = {"reviewer": action["reviewer"]}
        if action.get("updated"):
            attribution["updated"] = action["updated"]
        for token in tokens:
            for item in by_token[token]:
                words = item["words"]
                if (
                    "attribution" not in item and words[0]["tokenId"] == token
                    and all(word["tokenId"] in tokens for word in words)
                ):
                    item["attribution"] = attribution


def issue_key(issue: dict) -> tuple:
    return issue.get("annotation"), issue.get("alternative"), issue["message"]


def preview_tablet(source: TabletSource, before: str, after: str, actions: list[dict]) -> dict:
    """Return the file, scoped changes, and blocking and pre-existing diagnostics."""
    result = {"tablet": source.tablet, "actions": actions}
    old, old_errors = import_tablet(before, source)
    proposed, errors = import_tablet(after, source)
    if errors:
        return {**result, "issues": errors, "download": None}
    if old_errors:
        # The preview cannot safely distinguish a new failure when the
        # comparison snapshot itself cannot be imported.
        return {
            **result, "issues": [{**issue, "baseline": True} for issue in old_errors], "download": None,
        }
    old_by_id = {item["id"]: item for item in old["annotations"]}
    new_by_id = {item["id"]: item for item in proposed["annotations"]}
    for identifier in old_by_id.keys() & new_by_id.keys():
        preserve_alternatives(old_by_id[identifier], new_by_id[identifier])
    add_reviewers(proposed, actions)
    return compare_documents(source, old, proposed, actions)


def compare_documents(source: TabletSource, old: dict, proposed: dict, actions: list[dict]) -> dict:
    result = {"tablet": source.tablet, "actions": actions}
    errors = validate_document(old, source)
    if errors:
        return {
            **result, "issues": [{**issue, "baseline": True} for issue in errors], "download": None,
        }
    errors = validate_document(proposed, source)
    if errors:
        return {**result, "issues": errors, "download": None}
    old_by_id = {item["id"]: item for item in old["annotations"]}
    new_by_id = {item["id"]: item for item in proposed["annotations"]}

    before_issues = {
        issue_key(issue) for issue in lint_morphology(old) if issue["severity"] == "error"
    }
    issues = [
        {**issue, "existing": issue["severity"] == "error" and issue_key(issue) in before_issues}
        for issue in lint_morphology(proposed)
    ]
    blocked = any(issue["severity"] == "error" and not issue["existing"] for issue in issues)
    changed = [
        {
            "id": item["id"],
            "target": item["target"]["start"],
            "before": old_by_id.get(item["id"]),
            "after": item,
        }
        for item in proposed["annotations"]
        if item != old_by_id.get(item["id"])
    ]
    changed.extend(
        {"id": item["id"], "target": item["target"]["start"], "before": item, "after": None}
        for item in old["annotations"] if item["id"] not in new_by_id
    )
    changed.sort(key=lambda entry: source.sort_key(entry["after"] or entry["before"]))
    return {
        **result, "changes": changed, "issues": issues,
        "download": None if blocked else format_document(proposed),
    }
