"""Comments on an analysis. Each one has a single author and is added or removed as a whole.

A stored comment is ``{"author", "created", "internal", "content"}``, where only ``content`` is
required: the author of most older comments is not recorded. Editors show the content as text,
with citations as Markdown links.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qsl, urlencode, urlsplit

PARSER = "CUC parser"
ATTRIBUTES = ("author", "created", "internal")
CITATION = re.compile(
    r"\[((?:\\[\[\]\\]|[^\[\]\\\n])+)\]\("
    r"(?:cuc-source:(?P<source>[a-z0-9-]+)(?:\?(?P<query>[^\s()<>]*))?"
    r"|(?P<url>https://[^\s()<>]+))\)"
)


def is_web_citation(url: str) -> bool:
    if not url.startswith("https://") or re.search(r"[\s()<>\\]", url):
        return False
    try:
        parts = urlsplit(url)
        return bool(parts.hostname) and parts.username is None and parts.password is None
    except ValueError:
        return False


def comment_parts(text: str) -> list[dict]:
    """Convert citation links into typed records, preserving the prose."""
    parts = []
    end = 0
    for match in CITATION.finditer(text):
        source = match["source"]
        if match["url"]:
            if not is_web_citation(match["url"]):
                continue
            source, locator = "web", {"url": match["url"]}
        else:
            params = parse_qsl(match["query"] or "", keep_blank_values=True)
            locator = dict(params)
            if len(params) != len(locator) or any(not key for key in locator):
                continue
        if match.start() > end:
            parts.append({"kind": "text", "text": text[end:match.start()]})
        label = re.sub(r"\\([\[\]\\])", r"\1", match[1])
        parts.append({"kind": "citation", "text": label, "source": source, "locator": locator})
        end = match.end()
    if end < len(text):
        parts.append({"kind": "text", "text": text[end:]})
    return parts


def comment_text(parts: list[dict]) -> str:
    """The content as text for an edit field, with citations as Markdown links."""
    output = []
    for part in parts:
        if part["kind"] == "text":
            output.append(part["text"])
        else:
            label = part["text"].replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")
            locator = part["locator"]
            if part["source"] == "web" and set(locator) == {"url"} and is_web_citation(locator["url"]):
                href = locator["url"]
            else:
                query = urlencode(sorted(locator.items()))
                href = "cuc-source:" + part["source"] + ("?" + query if query else "")
            output.append(f"[{label}]({href})")
    return "".join(output)


def make_comments(text: str, author: str | None = None, created: str | None = None, internal: bool = False) -> list[dict]:
    """The comments that a text holds. What follows ``##`` is a remark for the project only."""
    published, _, note = ("", "", text) if internal else text.partition("##")
    result = []
    for part, hidden in ((published, False), (note, True)):
        content = comment_parts(part.strip())
        if content:
            values = {"author": author, "created": created, "internal": hidden}
            result.append({**{key: value for key, value in values.items() if value}, "content": content})
    return result


def comment_form(comment: dict) -> dict:
    """A stored comment for an editor."""
    return {**{key: comment[key] for key in ATTRIBUTES if key in comment}, "text": comment_text(comment["content"])}


def identity(form: dict) -> dict:
    """A comment as an editor may return it: the same citation can be written in more than one way."""
    return {**form, "text": comment_text(comment_parts(form["text"]))}


def edited_comments(forms: list[dict], known: list[dict], reviewer: str | None, created: str | None) -> list[dict]:
    """The comments an editor returns: those it was given, without the removed ones, and new ones by the reviewer."""
    result = []
    for form in forms:
        if form.get("new"):
            result += make_comments(form["text"], reviewer, created, bool(form.get("internal")))
            continue
        comment = next((item for item in known if identity(comment_form(item)) == identity(form)), None)
        if comment is None:
            raise ValueError(f"This comment was changed or removed meanwhile: “{form['text'][:80]}”. "
                             "Delete it from the edit, or reopen the word.")
        result.append(comment)
    return result
