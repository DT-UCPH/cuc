#!/usr/bin/env python3
import argparse
import html
import json
import re
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

# Allow `python linter/lint.py` execution where sys.path[0] is `linter/`.
if __package__ in {None, ""}:
    _repo_root = Path(__file__).resolve().parents[1]
    if str(_repo_root) not in sys.path:
        sys.path.insert(0, str(_repo_root))

from dulat_patches import load_dulat_entry_patches
from linter.feature_validation import inferable_feature_issues
from pipeline.config.dulat_entry_forms_fallback import extract_forms_from_entry_text
from pipeline.config.dulat_form_morph_overrides import override_dulat_form_morphology
from pipeline.config.dulat_form_text_overrides import expand_dulat_form_texts
from pipeline.config.reviewed_source_disagreements import reviewed_disagreement_source
from pipeline.config.ytb_messenger_readings import (
    YTB_PARTICIPLE_WARNING,
    rejected_messenger_participle,
)
from pipeline.config.k_functor_bigram_surfaces import K_FUNCTOR_VERB_BIGRAM_SURFACES
from pipeline.config.l_body_compound_prep_rules import L_BODY_COMPOUND_PREP_RULES
from pipeline.config.l_functor_vocative_refs import expected_l_homonym_for_ref
from pipeline.config.l_negation_exception_refs import (
    extract_separator_ref,
    is_forced_l_negation_ref,
)
from pipeline.config.l_preposition_bigram_rules import (
    L_BAAL_ANALYSIS,
    L_BAAL_DULAT,
    L_BAAL_SURFACE,
    L_FORCE_I_BIGRAM_SURFACES,
    L_PN_FAMILY_FORCE_I_SURFACES,
    L_PN_PREP_CANONICAL_PAYLOADS,
)
from numeric_tokens import NUMERIC_POS, is_numeric_surface, numeric_row_error
from project_paths import get_project_paths
from reviewed_schema import reviewed_record_error
from word_languages import words_outside_ugaritic
from text_fabric.editorial_lookup import (
    analysis_target_surface,
    edited_reading_from_annotation,
)

# -----------------------------
# Utilities
# -----------------------------

ALEPH_NORMALIZE = str.maketrans(
    {
        "ả": "a",
        "ỉ": "i",
        "ủ": "u",
        "ʿ": "ʕ",
        "ˤ": "ʕ",
    }
)

ALEPH_NORMALIZE_UDB = str.maketrans(
    {
        "ˤ": "ʿ",
        "ʕ": "ʿ",
        "ả": "a",
        "ỉ": "i",
        "ủ": "u",
    }
)


def normalize_surface(s: str) -> str:
    return s.translate(ALEPH_NORMALIZE)


def normalize_udb(s: str) -> str:
    return s.translate(ALEPH_NORMALIZE_UDB)


def override_lexeme_keys(token: str) -> set[str]:
    """Return normalized key variants used for generic-override matching."""
    src = normalize_surface((token or "").strip())
    if not src:
        return set()
    out = {src.lower()}
    cleaned = _DECLARED_LEMMA_LETTER_RE.sub("", src).lower()
    if cleaned:
        out.add(cleaned)
    if src.startswith("-"):
        bare = src[1:].strip().lower()
        if bare:
            out.add(bare)
    if src.startswith("/") and src.endswith("/"):
        inner = src[1:-1].strip().lower()
        if inner:
            out.add(inner)
            compact = inner.replace("-", "")
            if compact:
                out.add(compact)
    return out


def load_generic_override_lexemes(path: Path) -> set[str]:
    """Load normalized lexeme keys from generic_parsing_overrides.tsv."""
    if not path.exists():
        return set()
    out: set[str] = set()
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.lower().startswith("surface form\t"):
            continue
        parts = raw.split("\t")
        if not parts:
            continue
        out.update(override_lexeme_keys(parts[0]))
        dulat_field = parts[2] if len(parts) > 2 else ""
        for d_variant in split_semicolon_field(dulat_field):
            for dtok in split_csv_field(d_variant):
                lemma, _hom = parse_declared_dulat_token(dtok)
                if lemma:
                    out.update(override_lexeme_keys(lemma))
                out.update(override_lexeme_keys(dtok))
    return out


def load_generic_override_analyses(path: Path) -> Dict[str, set[str]]:
    """Load surface -> allowed analysis variants from generic_parsing_overrides.tsv.

    Unlike ``load_generic_override_lexemes`` (which flattens every lexeme key in
    the table into one set), this preserves the per-surface scope so callers can
    demote an issue only when the linted surface/analysis pair itself is
    whitelisted by an override row.
    """
    out: Dict[str, set[str]] = {}
    if not path.exists():
        return out
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.lower().startswith("surface form\t"):
            continue
        parts = raw.split("\t")
        if len(parts) < 2:
            continue
        surface_key = normalize_surface((parts[0] or "").strip()).lower()
        if not surface_key:
            continue
        analyses = out.setdefault(surface_key, set())
        for variant in split_semicolon_field(parts[1]):
            variant = normalize_surface(variant.strip())
            if variant:
                analyses.add(variant)
    return out


def reconstruction_demotion_applies(
    surface: str,
    analysis_variant: str,
    generic_override_analyses: Optional[Dict[str, set[str]]],
) -> bool:
    """Return True when an override row whitelists this exact surface/analysis pair.

    Reconstruction failures are demoted to info only for analyses explicitly
    listed for the linted surface. A mere lexeme-key intersection (e.g. surface
    ``ttn`` analysed as ``ytn[`` while the override row is for surface ``tn``)
    must not demote: those are genuine parser errors.
    """
    if not generic_override_analyses:
        return False
    surface_key = normalize_surface((surface or "").strip()).lower()
    allowed = generic_override_analyses.get(surface_key)
    if not allowed:
        return False
    return normalize_surface((analysis_variant or "").strip()) in allowed


def load_onomastic_override_pos(path: Path) -> Dict[Tuple[str, str], set[str]]:
    """Load onomastic POS overrides keyed by (lemma, homonym)."""
    out: Dict[Tuple[str, str], set[str]] = {}
    if not path.exists():
        return out
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.lower().startswith("dulat\t"):
            continue
        parts = raw.split("\t")
        if len(parts) < 2:
            continue
        dulat_tok = (parts[0] or "").strip()
        pos_raw = (parts[1] or "").strip()
        if not dulat_tok or not pos_raw:
            continue
        lemma, hom = parse_declared_dulat_token(dulat_tok)
        key = (normalize_surface(lemma), hom or "")
        out.setdefault(key, set()).add(pos_raw)
    return out


def variant_uses_generic_override_lexeme(
    *,
    surface: str,
    analysis_variant: str,
    dulat_variant: str,
    generic_override_lexemes: set[str],
    extra_tokens: Optional[Iterable[str]] = None,
) -> bool:
    """Return True when variant tokens map to generic override lexeme keys."""
    if not generic_override_lexemes:
        return False
    tokens: set[str] = set()
    tokens.update(override_lexeme_keys(surface))
    lexeme, _is_verb, _hom = extract_lexeme_from_analysis((analysis_variant or "").strip())
    if lexeme:
        tokens.update(override_lexeme_keys(lexeme))
    for dtok in split_csv_field(dulat_variant or ""):
        lemma, _hom = parse_declared_dulat_token(dtok)
        if lemma:
            tokens.update(override_lexeme_keys(lemma))
        tokens.update(override_lexeme_keys(dtok))
    if extra_tokens:
        for token in extra_tokens:
            tokens.update(override_lexeme_keys(token or ""))
    return bool(tokens & generic_override_lexemes)


def analysis_is_standalone_clitic_or_suffix(analysis_variant: str) -> bool:
    """Return True when analysis consists only of clitic/suffix fragments."""
    parts = split_csv_field((analysis_variant or "").strip())
    if not parts:
        return False
    return all(part and part[0] in {"+", "~", "/", "["} for part in parts)


def is_structured_multiword_analysis(analysis_variant: str, dulat_variant: str) -> bool:
    """Return whether one TF token contains multiple independently tagged words.

    Multiword analyses separate word parses with whitespace and declare the
    corresponding DULAT entries as comma-aligned slots.  Per-slot structured
    validation remains authoritative; whole-surface DULAT lookup is not
    meaningful for the concatenated TF token.
    """

    analysis_words = (analysis_variant or "").split()
    dulat_tokens = split_csv_field(dulat_variant or "")
    return len(analysis_words) > 1 and len(dulat_tokens) > 1


def lemma_aliases(lemma: str) -> List[str]:
    """
    Generate additional lookup aliases for lemmas with optional/alternative segments.

    DULAT conventions include:
    - /ʔ-ḫ-d(/ḏ)/ : alternative reading of the last segment (d vs ḏ)
    - /ʕ-d(-d)/   : optional added segment
    - s:śkn       : alternative initial consonant (s vs ś)

    Expected aliases include:
    - /ʔ-ḫ-d/ and /ʔ-ḫ-ḏ/
    - /ʕ-d/ and /ʕ-d-d/
    - skn and śkn
    """
    if not lemma:
        return []
    out = {lemma}
    dulat_letter = r"[A-Za-zˤʔḫṣṯẓġḏḥṭšśʕʿảỉủ]"
    initial_alternation = re.match(rf"^({dulat_letter}):({dulat_letter})(.+)$", lemma)
    if initial_alternation:
        first, second, tail = initial_alternation.groups()
        out.update({first + tail, second + tail})
    queue = [lemma]
    seen = set()

    while queue:
        item = queue.pop()
        if item in seen:
            continue
        seen.add(item)
        m = re.search(r"\(([^)]*)\)", item)
        if not m:
            continue

        inner = (m.group(1) or "").strip()
        pre = item[: m.start()]
        suf = item[m.end() :]

        # Always allow the "without parenthetical" variant.
        drop = pre + suf
        if drop not in out:
            out.add(drop)
            queue.append(drop)

        if not inner:
            continue

        # Alternative reading variant, e.g. d(/ḏ) => d | ḏ (replacement of prior segment)
        if inner.startswith("/"):
            alts = [a for a in inner.split("/") if a]
            if not alts:
                continue
            sep = max(pre.rfind("-"), pre.rfind("/"))
            if sep >= 0 and sep + 1 < len(pre):
                base = pre[: sep + 1]
            else:
                base = pre
            for alt in alts:
                cand = base + alt + suf
                if cand not in out:
                    out.add(cand)
                    queue.append(cand)
            continue

        # Optional added segment, e.g. (-w:y) => (none) | -w | -y
        if inner.startswith("-"):
            payload = inner[1:]
            alts = [a for a in payload.split(":") if a] if payload else []
            for alt in alts:
                cand = pre + "-" + alt + suf
                if cand not in out:
                    out.add(cand)
                    queue.append(cand)
            continue

        # Generic parenthetical alternation/addition: (x:y) => x | y
        alts = [a for a in inner.split(":") if a]
        for alt in alts:
            cand = pre + alt + suf
            if cand not in out:
                out.add(cand)
                queue.append(cand)

    cleaned = set()
    for item in out:
        x = item
        x = re.sub(r"/{2,}", "/", x)
        x = re.sub(r"-{2,}", "-", x)
        x = x.replace("/-", "/").replace("-/", "/")
        x = x.strip()
        if x:
            cleaned.add(x)
    return sorted(cleaned)


def strip_missing(s: str) -> str:
    return re.sub(r"[xX]", "", s)


def strip_unmarked_missing(s: str) -> str:
    """Remove broken-sign x placeholders but preserve explicit ``&x`` signs."""
    return re.sub(r"(?<!&)[xX]", "", s or "")


def strip_markers_simple(s: str) -> str:
    # Remove prefix/stem markers and common morphology markers
    s = re.sub(r"!.*?!", "", s)
    s = re.sub(r"\].*?\]", "", s)
    s = re.sub(r"[\[\]/=:+~]", "", s)
    s = s.replace("(", "").replace(")", "").replace("&", "")
    return s.strip()


def has_letters(s: str) -> bool:
    return re.search(r"[A-Za-zˤʔḫṣṯẓġḏḥṭš]", s) is not None


LETTER_RE = re.compile(r"[A-Za-zˤʔḫṣṯẓġḏḥṭš]")
ANALYSIS_SURFACE_LETTER_RE = re.compile(r"[A-Za-zˤʔḫṣṯẓġḏḥṭšʕʿảỉủ]")
_CLITIC_SUFFIX_SEGMENTS = ("hm", "hn", "km", "kn", "ny", "nm", "nn", "h", "k", "n", "y")
_DECLARED_SUFFIX_NY_RE = re.compile(r",\s*-[ny](?:\s|\(|$)", flags=re.IGNORECASE)
_DECLARED_LEMMA_LETTER_RE = re.compile(r"[^A-Za-zˤʔḫṣṯẓġḏḥṭšʕʿảỉủ]")
_ANALYSIS_CLITIC_MARKER_RE = re.compile(r"(?:\+|~|\[)[A-Za-zˤʔḫṣṯẓġḏḥṭšʕʿảỉủ]+=?")
_DULAT_SUFFIX_LINK_RE = re.compile(
    r",\s*-[A-Za-zˤʔḫṣṯẓġḏḥṭšʕʿảỉủ]+=?\s*(?:\([IVX]+\))?=?",
    flags=re.IGNORECASE,
)
_PRONOMINAL_SUFFIX_SEGMENTS = (
    "nkm",
    "ny",
    "nk",
    "nh",
    "nn",
    "km",
    "kn",
    "hm",
    "hn",
    "y",
    "n",
    "k",
    "h",
)
_HOMONYM_MARKED_SUFFIX_RE = re.compile(
    r"(?:\+|~|\[)(?:" + "|".join(_PRONOMINAL_SUFFIX_SEGMENTS) + r")=?\((?:I|II|III|IV)\)=?"
)
_AFFIX_HOMONYM_TAG_RE = re.compile(r"\((?:I|II|III|IV|V)\)")

# Pronominal-suffix payloads allowed after '+', per the paradigm table in
# 'Tagging conventions.md' (disambiguating '=' runs are stripped before the
# lookup). Notably absent: 'm' - plural/dual/enclitic -m is never pronominal.
PRONOMINAL_SUFFIX_INVENTORY = frozenset(_PRONOMINAL_SUFFIX_SEGMENTS)

# Enclitic payloads allowed after '~': energic -n/-nn, emphatic/deictic -m,
# directive -h (II), emphatic -y (II), -k (II), and -t (blt-type).
ENCLITIC_INVENTORY = frozenset({"n", "nn", "m", "h", "y", "k", "t"})


_INLINE_COMMENT_HASH_RE = re.compile(r"(?<!#)#(?!#)")


def split_inline_comment(raw: str) -> Tuple[str, str]:
    """Split a raw row on its legacy inline-comment '#'.

    A doubled '##' is ours: it opens the part of the comment column addressed to
    the project, which is stripped before release. It must not be read as an
    inline-comment delimiter, or the row's fields are truncated at that point and
    the internal note is torn out of the column it belongs to.
    """
    match = _INLINE_COMMENT_HASH_RE.search(raw or "")
    if not match:
        return raw, ""
    return raw[: match.start()].rstrip(), raw[match.start() + 1 :].strip()


def comment_marker_problems(annotation_text: str) -> List[str]:
    """Validate the published/internal split of the comment column.

    Everything before a '##' is published to users of the corpus; everything
    after it is addressed to the project and is stripped before release. A
    comment may therefore be wholly internal ('## ...'), but it must never open
    with a single '#', which is the retired legacy form and would be published
    verbatim.
    """
    text = (annotation_text or "").strip()
    if not text:
        return []
    problems: List[str] = []
    if text.startswith("#") and not text.startswith("##"):
        problems.append(
            "Comment starts with '#'; the published column must not, and notes "
            "addressed to the project go after a '##' at the end"
        )
    if text.count("##") > 1:
        problems.append(
            "Comment has more than one '##'; the first ends the published text, "
            "so a later one cannot be recovered"
        )
    if text.rstrip().endswith("##"):
        problems.append("Comment ends with an empty '##' section")
    return problems


def todo_markers_in_comment(annotation_text: str) -> List[str]:
    """Return explicit review-task markers, without matching word fragments."""
    markers = ("merge", "???", "todo", "fix", "repair")
    value = (annotation_text or "").lower()
    return [marker for marker in markers if re.search(rf"(?<!\w){re.escape(marker)}(?!\w)", value)]


def invalid_affix_segments(analysis_variant: str) -> List[Tuple[str, str]]:
    """Return (marker, segment) pairs for affixes outside the inventories.

    Validates simple ``+payload`` (pronominal suffix) and ``~payload``
    (enclitic) segments of one analysis variant. Segments that contain
    reconstruction marks ('(', '&') or fused markers are skipped here; their
    shape is governed by the reconstruction checks instead.
    """
    out: List[Tuple[str, str]] = []
    value = (analysis_variant or "").strip()
    if not value or is_unresolved_placeholder(value):
        return out
    for chunk in re.split(r"(?=[+~])", value):
        chunk = chunk.strip()
        if len(chunk) < 2 or chunk[0] not in "+~":
            continue
        marker, payload = chunk[0], chunk[1:]
        # A following whitespace-delimited analysis belongs to the next word
        # in a structured multiword TF token, not to this suffix payload.
        payload = payload.split(None, 1)[0] if payload.split() else payload
        payload = _AFFIX_HOMONYM_TAG_RE.sub("", payload)
        if any(ch in payload for ch in "(&[]!+~"):
            continue
        core = payload.split(":")[0].rstrip("=,; ").strip()
        if not core:
            continue
        inventory = PRONOMINAL_SUFFIX_INVENTORY if marker == "+" else ENCLITIC_INVENTORY
        if normalize_surface(core).lower() not in inventory:
            out.append((marker, chunk))
    return out


_PLURAL_MORPH_RE = re.compile(r"\bpl\.", flags=re.IGNORECASE)
_PLURAL_WORD_MORPH_RE = re.compile(r"\bplur", flags=re.IGNORECASE)
_DUAL_MORPH_RE = re.compile(r"\bdu\.", flags=re.IGNORECASE)
_DUAL_WORD_MORPH_RE = re.compile(r"\bdual", flags=re.IGNORECASE)
_SINGULAR_MORPH_RE = re.compile(r"\bsg\.", flags=re.IGNORECASE)
_SINGULAR_WORD_MORPH_RE = re.compile(r"\bsing", flags=re.IGNORECASE)
_CONSTRUCT_MORPH_RE = re.compile(r"\bcst(?:r)?\.?\b", flags=re.IGNORECASE)
PLURALE_TANTUM_M_EXCLUDED_KEYS = {
    ("ḥlm", "II"),
    ("ʕgm", ""),
    ("ištnm", ""),
}
_OFFERING_SURFACES = {
    normalize_surface("gdlt"),
    normalize_surface("alp"),
    normalize_surface("alpm"),
    normalize_surface("šnpt"),
    normalize_surface("ʕr"),
    normalize_surface("npš"),
    normalize_surface("ššrt"),
    normalize_surface("š"),
    normalize_surface("ynt"),
}

OUT_TSV_HEADER_COLUMNS = [
    "id",
    "surface form",
    "morphological parsing",
    "dulat",
    "pos",
    "gloss",
    "comments",
]
SIGN_SPAN_HEADER = "sign span"


PL_TANT_RE = re.compile(
    r"(?:\bpl\.?\s*tant\b|\bplur(?:ale)?\.?\s*tant(?:um|u)?\b)\.?\??",
    flags=re.IGNORECASE,
)


def strip_plurale_tantum_marker(text: str) -> str:
    src = text or ""
    t = PL_TANT_RE.sub("", src)
    if t == src:
        return src.strip()
    # Remove punctuation residues left after marker stripping.
    t = re.sub(r"\s*[.;,]+\s*$", "", t)
    t = re.sub(r"\s+[.;,](?=\s|$)", " ", t)
    t = re.sub(r"\s{2,}", " ", t)
    return t.strip()


def has_plurale_tantum_note(text: str) -> bool:
    t = text or ""
    if "pl" not in t.lower() and "plur" not in t.lower():
        return False
    return PL_TANT_RE.search(t) is not None


def morphology_is_plural_or_dual(morph: str) -> bool:
    text = (morph or "").lower()
    return bool(
        _PLURAL_MORPH_RE.search(text)
        or _PLURAL_WORD_MORPH_RE.search(text)
        or _DUAL_MORPH_RE.search(text)
        or _DUAL_WORD_MORPH_RE.search(text)
    )


def morphology_is_explicit_singular(morph: str) -> bool:
    text = (morph or "").lower()
    return bool(_SINGULAR_MORPH_RE.search(text) or _SINGULAR_WORD_MORPH_RE.search(text))


def morphology_is_construct_state(morph: str) -> bool:
    text = (morph or "").lower()
    return bool(_CONSTRUCT_MORPH_RE.search(text))


def has_unprefixed_reconstructed_sequence(s: str, allow_weak_y_cluster: bool = False) -> bool:
    """
    Validate reconstruction marker grouping.

    '(' binds to exactly one reconstructed letter. Valid atoms are:
    - '(X' where X is a letter
    - '([X[' bracket-wrapped single-letter reconstructions
    - '(X&Y' substitution bundles where X is reconstructed and Y is surface-visible

    This check does not infer whether adjacent unmarked letters are reconstructed.
    """
    _ = allow_weak_y_cluster  # Backward-compatible arg; retained for call sites.

    i = 0
    while i < len(s):
        if s[i] != "(":
            i += 1
            continue

        # Skip homonym tags like (I), (II), (III), (IV).
        m_hom = re.match(r"\(([IV]+)\)", s[i:])
        if m_hom:
            i += len(m_hom.group(0))
            continue

        j = i + 1
        if j >= len(s):
            i += 1
            continue

        # Single reconstructed letter atom.
        if LETTER_RE.match(s[j]):
            j += 1
        # Bracket-wrapped single reconstructed letter, e.g. ([n[ or (]n]
        elif j + 2 < len(s) and s[j] == "[" and LETTER_RE.match(s[j + 1]) and s[j + 2] == "[":
            j += 3
        elif j + 2 < len(s) and s[j] == "]" and LETTER_RE.match(s[j + 1]) and s[j + 2] == "]":
            j += 3
        else:
            i += 1
            continue

        # Optional substitution bundle payload '&X'.
        if j < len(s) and s[j] == "&":
            j += 1
            if j < len(s) and LETTER_RE.match(s[j]):
                j += 1

        i = j

    return False


def reconstruct_surface_from_analysis(analysis: str) -> str:
    """
    Reconstruct expected surface letters from one analysis variant.

    Conventions:
    - '(' marks a lexeme letter absent in surface -> omitted from reconstruction.
    - '&X' marks surface-only letter X -> included in reconstruction.
    - substitution '(X&Y' contributes Y to reconstruction.
    - ':d', ':l', ':pass', ... are stem labels, not surface letters.
    - wrappers/markers (!, ], [, /, =, +, ~) are ignored as delimiters.
    - homonym tags '(I)/(II)/...' are ignored.
    """
    a = (analysis or "").strip()
    if not a:
        return ""

    out: List[str] = []
    i = 0
    n = len(a)
    while i < n:
        if a.startswith("(]n]", i):
            i += 4
            continue

        m_hom = re.match(r"\(([IV]+)\)", a[i:])
        if m_hom:
            i += len(m_hom.group(0))
            continue

        ch = a[i]

        if a.startswith(":pass", i):
            i += len(":pass")
            continue
        if (
            a.startswith(":d", i)
            or a.startswith(":l", i)
            or a.startswith(":r", i)
            or a.startswith(":w", i)
            or a.startswith(":n", i)
        ):
            # Stem labels plus the unwritten-ending markers ':w' (plural -u,
            # Tagging conventions, suffix/prefix conjugation) and ':n'.
            i += 2
            continue
        if ch == ":":
            i += 1
            continue

        if ch == "(":
            if i + 1 < n and ANALYSIS_SURFACE_LETTER_RE.match(a[i + 1]):
                if i + 3 < n and a[i + 2] == "&" and ANALYSIS_SURFACE_LETTER_RE.match(a[i + 3]):
                    out.append(a[i + 3])
                    i += 4
                    continue
                # Reconstructed lexeme-only letter, absent in surface.
                i += 2
                continue
            i += 1
            continue

        if ch == "&":
            if i + 1 < n and ANALYSIS_SURFACE_LETTER_RE.match(a[i + 1]):
                out.append(a[i + 1])
                i += 2
                continue
            i += 1
            continue

        if ch in {"!", "]", "[", "/", "=", "+", "~", ",", ")"}:
            i += 1
            continue

        if ANALYSIS_SURFACE_LETTER_RE.match(ch):
            out.append(ch)
        i += 1

    return "".join(out)


_KTU_CORRECTED_SURFACE_RE = re.compile(r"(?:^|\|)\s*KTU corrected:\s*([^|;\t]+)")


def ktu_corrected_surface_from_annotation(annotation: str) -> str | None:
    """Backward-compatible extractor for an automatic edited-reading note."""
    return edited_reading_from_annotation(annotation)


def detect_suffix_segment(surface: str) -> Optional[str]:
    """Return recognized clitic suffix segment from surface, if present."""
    s = normalize_surface((surface or "").strip())
    for seg in _CLITIC_SUFFIX_SEGMENTS:
        if len(s) > len(seg) and s.endswith(seg):
            return seg
    return None


def verb_root_lookup_keys(lexeme: str) -> List[str]:
    """Return normalized root spellings used for verb lemma-map lookups."""
    letters = (lexeme or "").strip()
    if not letters:
        return []
    root = "-".join(list(letters))
    keys = [f"/{root}/", f"{root}/", f"/{root}", root]
    out: List[str] = []
    seen = set()
    for key in keys:
        if key in seen:
            continue
        seen.add(key)
        out.append(key)
    return out


def choose_lookup_candidates(
    lexeme: str,
    lexeme_candidates: List["DulatEntry"],
    surface_candidates: List["DulatEntry"],
) -> Tuple[List["DulatEntry"], str]:
    """Pick candidate source and lookup mode, with lexeme->surface fallback."""
    if lexeme:
        if lexeme_candidates:
            return lexeme_candidates, "lexeme"
        if surface_candidates:
            return surface_candidates, "surface-fallback"
        return [], "lexeme"
    return surface_candidates, "surface"


def surface_form_has_feminine_morph(
    dulat_forms: Dict[str, List["DulatEntry"]],
    surface: str,
    lemma_tok: str,
    hom_tok: str,
) -> bool:
    """True when exact DULAT surface candidates for token carry `f.` morphology."""
    surface_key = normalize_surface(surface or "")
    if not surface_key:
        return False
    token_lemma = normalize_surface((lemma_tok or "").strip())
    if not token_lemma:
        return False
    token_hom = (hom_tok or "").strip()

    for candidate in dulat_forms.get(surface_key, []):
        cand_lemma = normalize_surface((candidate.lemma or "").strip())
        cand_hom = (candidate.homonym or "").strip()
        if cand_lemma != token_lemma:
            continue
        if token_hom and cand_hom != token_hom:
            continue
        morph_parts = split_csv_field((candidate.morph or "").lower())
        if any(part == "f." for part in morph_parts):
            return True
    return False


def analysis_has_missing_suffix_plus(analysis: str, surface: str) -> bool:
    """True if analysis/surface pair strongly indicates missing '+' suffix split."""
    if "+" in (analysis or ""):
        return False
    seg = detect_suffix_segment(surface)
    if not seg:
        return False

    s_norm = normalize_surface(surface)
    base = s_norm[: -len(seg)]
    variants = split_semicolon_field(analysis) or [analysis]
    for var in variants:
        v = (var or "").strip()
        if not v:
            continue
        if "~" in v:
            continue
        core = v.rstrip("/")
        if core.endswith(seg):
            return True
        recon = normalize_surface(reconstruct_surface_from_analysis(v))
        if recon == base:
            return True
    return False


def analysis_has_missing_plural_split(analysis: str, surface: str) -> bool:
    """True if analysis/surface pair strongly indicates missing /m or /t= split."""
    s_norm = normalize_surface(surface)
    if not s_norm.endswith(("m", "t")):
        return False
    target = s_norm[:-1]

    variants = split_semicolon_field(analysis) or [analysis]
    for var in variants:
        v = (var or "").strip()
        if not v:
            continue
        if "/" not in v:
            continue
        if v.endswith(("/m", "/t", "/m=", "/t=")):
            continue
        recon = normalize_surface(reconstruct_surface_from_analysis(v))
        if recon == target:
            return True
    return False


def analysis_has_missing_lexeme_m_before_plural_split(
    analysis: str, surface: str, declared_lemma: str
) -> bool:
    """True when '/m' split omits required lexical '(m' reconstruction."""
    lemma_letters = _DECLARED_LEMMA_LETTER_RE.sub(
        "", normalize_surface((declared_lemma or "").strip())
    ).lower()
    if not lemma_letters.endswith("m"):
        return False

    surface_norm = normalize_surface(surface).lower()
    variants = split_semicolon_field(analysis) or [analysis]
    for var in variants:
        v = (var or "").strip()
        if not v or "[" in v:
            continue
        head, tail = _split_analysis_head_tail(v)
        if not head:
            continue

        head_reconstructed = normalize_surface(reconstruct_surface_from_analysis(head)).lower()
        if tail and head_reconstructed == surface_norm:
            tail = ""

        host_surface = _host_surface_after_tail(surface_norm, tail)
        unsplit = re.match(r"^.+m(?:\([IVX]+\))?/$", head)
        split = re.match(r"^(.+?)(\([IVX]+\))?/m$", head)

        if host_surface.endswith("m"):
            if unsplit:
                return True
            if not split:
                continue
            if "(m" in split.group(1):
                continue

            base = split.group(1)
            base_surface = normalize_surface(reconstruct_surface_from_analysis(base)).lower()
            head_surface = head_reconstructed
            missing_case = head_surface == host_surface and len(base_surface) == max(
                0, len(lemma_letters) - 1
            )
            overshoot_case = head_surface == host_surface + "m" and base_surface.endswith("m")
            allograph_case = (
                bool(head_surface)
                and len(base_surface) == max(0, len(lemma_letters) - 1)
                and head_surface[:-1] + "y" + head_surface[-1] == host_surface
            )
            if missing_case or overshoot_case or allograph_case:
                return True
            continue

        if unsplit and "(m" not in head and head_reconstructed == host_surface + "m":
            return True
        if not split:
            continue

        base = split.group(1)
        base_surface = normalize_surface(reconstruct_surface_from_analysis(base)).lower()
        if "(m" in base:
            return True
        if head_reconstructed == host_surface + "m" and len(base_surface) == max(
            0, len(lemma_letters) - 1
        ):
            return True

    return False


def _split_analysis_head_tail(analysis_variant: str) -> Tuple[str, str]:
    value = (analysis_variant or "").strip()
    if not value:
        return "", ""
    cut = len(value)
    for marker in ("+", "~"):
        idx = value.find(marker)
        if idx != -1:
            cut = min(cut, idx)
    if cut >= len(value):
        return value, ""
    return value[:cut], value[cut:]


def _host_surface_after_tail(surface_norm: str, tail: str) -> str:
    if not tail:
        return surface_norm
    tail_letters = normalize_surface(reconstruct_surface_from_analysis(tail)).lower()
    if tail_letters and surface_norm.endswith(tail_letters):
        return surface_norm[: -len(tail_letters)]
    return surface_norm


def analysis_has_missing_feminine_singular_split(analysis: str, surface: str) -> bool:
    """True if analysis/surface pair strongly indicates missing feminine '/t' split."""
    s_norm = normalize_surface(surface)
    if not s_norm.endswith("t"):
        return False

    variants = split_semicolon_field(analysis) or [analysis]
    for var in variants:
        v = (var or "").strip()
        if not v or "[" in v:
            continue
        if "/" not in v:
            continue
        if v.endswith(("/t", "/t=")):
            continue
        if not re.match(r"^.+t(?:\([IVX]+\))?/$", v):
            continue
        recon = normalize_surface(reconstruct_surface_from_analysis(v))
        if recon == s_norm:
            return True
    return False


def analysis_has_lexeme_t_split_without_reconstructed_t(analysis: str) -> bool:
    """True when a '/t' split variant lacks lexical '(t' reconstruction."""
    variants = split_semicolon_field(analysis) or [analysis]
    for var in variants:
        v = (var or "").strip()
        if not v or "[" in v:
            continue
        if re.search(r"/t=(?=\s*$|[+;,])", v):
            continue
        if re.search(r"/t(?=\s*$|[+;,])", v) is None:
            continue
        base = re.split(r"/t(?=\s*$|[+;,])", v, maxsplit=1)[0]
        if "(t" not in base:
            return True
    return False


def analysis_has_missing_iii_aleph_case_encoding(
    analysis: str,
    surface: str,
    declared_lemma: str,
) -> bool:
    """True when III-aleph nominal form should use `(V/.../&X` encoding."""
    lemma_norm = normalize_surface((declared_lemma or "").strip()).lower()
    surface_norm = normalize_surface((surface or "").strip()).lower()
    if len(lemma_norm) < 2 or len(surface_norm) < 2:
        return False

    lex_vowel = lemma_norm[-1]
    surface_vowel = surface_norm[-1]
    if lex_vowel not in {"u", "i", "a"} or surface_vowel not in {"u", "i", "a"}:
        return False
    if lemma_norm[:-1] != surface_norm[:-1]:
        return False

    variants = split_semicolon_field(analysis) or [analysis]
    base_re = re.compile(r"^(?P<lemma>[A-Za-zˤʔḫṣṯẓġḏḥṭšʕʿảỉủ]+)(?P<hom>\([IVX]+\))?/$")
    for var in variants:
        value = (var or "").strip()
        if not value or value == "?":
            continue
        if any(ch in value for ch in ("+", "~", "[")):
            continue
        if "/&" in value:
            continue

        reconstructed = normalize_surface(reconstruct_surface_from_analysis(value)).lower()
        if reconstructed == surface_norm:
            continue

        match = base_re.match(value)
        if not match:
            continue
        variant_lemma_norm = normalize_surface((match.group("lemma") or "").strip()).lower()
        if len(variant_lemma_norm) < 2:
            continue
        if variant_lemma_norm[-1] not in {"u", "i", "a"}:
            continue
        if variant_lemma_norm[:-1] != surface_norm[:-1]:
            continue
        return True
    return False


def analysis_has_invalid_enclitic_plus(analysis: str) -> bool:
    """True when analysis uses invalid '~+x' enclitic encoding."""
    variants = split_semicolon_field(analysis) or [analysis]
    return any("~+" in (v or "") for v in variants)


def analysis_has_nominal_slash_on_pronoun(analysis: str) -> bool:
    """True when pronoun variants still use noun-style trailing '/' closure."""
    variants = split_semicolon_field(analysis) or [analysis]
    pattern = re.compile(r"(?:\([IVX]+\))?/(?=\s*$|[+;,])")
    for var in variants:
        value = (var or "").strip()
        if not value or value == "?":
            continue
        if "+" in value or "~" in value or "[" in value:
            continue
        if pattern.search(value):
            return True
    return False


def analysis_has_homonym_marked_n_clitic(analysis: str) -> bool:
    """True when suffix/enclitic markers carry homonym numerals in col3."""
    variants = split_semicolon_field(analysis) or [analysis]
    return any(_HOMONYM_MARKED_SUFFIX_RE.search((v or "").strip()) for v in variants)


def variant_has_lexeme_terminal_single_suffix_split(
    analysis_variant: str, declared_token: str
) -> bool:
    """Detect '/+n' or '/+y' split when n/y belongs to declared lemma.

    Intended to catch false splits like:
    - mṯ/+n  with DULAT token mṯn
    - lš/+n  with DULAT token lšn
    """
    a_txt = (analysis_variant or "").strip()
    if not a_txt:
        return False
    m_suffix = re.search(r"/\+([ny])(?![A-Za-z])", a_txt)
    if not m_suffix:
        return False
    suffix = m_suffix.group(1)

    d_tok = (declared_token or "").strip()
    if not d_tok:
        return False
    if _DECLARED_SUFFIX_NY_RE.search(d_tok):
        return False

    lemma_raw, _hom = parse_declared_dulat_token(d_tok)
    if not lemma_raw or lemma_raw.startswith("/"):
        return False
    lemma_letters = _DECLARED_LEMMA_LETTER_RE.sub("", normalize_surface(lemma_raw)).lower()
    return bool(lemma_letters) and lemma_letters.endswith(suffix)


def variant_has_baad_plus_n(analysis_variant: str, declared_token: str) -> bool:
    """Detect bʕd forms where enclitic n is encoded with '+' instead of '~'."""
    a_txt = (analysis_variant or "").strip()
    if not a_txt or "+n" not in a_txt:
        return False
    d_tok = (declared_token or "").strip()
    lemma_raw, _hom = parse_declared_dulat_token(d_tok)
    lemma_letters = _DECLARED_LEMMA_LETTER_RE.sub("", normalize_surface(lemma_raw)).lower()
    return lemma_letters == normalize_surface("bʕd")


def variant_has_suffix_payload_linked_dulat(analysis_variant: str, dulat_variant: str) -> bool:
    """Detect clitic-bearing analysis that still encodes suffix lexeme in DULAT."""
    a_txt = (analysis_variant or "").strip()
    d_txt = (dulat_variant or "").strip()
    if not a_txt or not d_txt:
        return False
    if not _ANALYSIS_CLITIC_MARKER_RE.search(a_txt):
        return False
    return bool(_DULAT_SUFFIX_LINK_RE.search(d_txt))


def _pos_looks_nominal(pos_text: str) -> bool:
    p = (pos_text or "").strip()
    if not p:
        return False
    return any(tag in p for tag in ("n.", "adj.", "num.", "DN", "PN", "TN"))


def row_has_ambiguous_l_in_offering_sequence(
    surface: str,
    analysis_field: str,
    pos_field: str,
    prev_surface: str,
    prev_pos: str,
    next_pos: str,
) -> bool:
    """Detect offering-list context where ambiguous `l` should be preposition."""
    if (surface or "").strip() != "l":
        return False
    if (analysis_field or "").strip() != "l(I);l(II);l(III)":
        return False
    if (pos_field or "").strip() != "prep.;adv.;functor":
        return False

    prev_surface_norm = normalize_surface((prev_surface or "").strip())
    if prev_surface_norm not in _OFFERING_SURFACES:
        return False
    if not _pos_looks_nominal(prev_pos):
        return False

    next_pos_text = (next_pos or "").strip()
    if "vb" in next_pos_text:
        return False
    return _pos_looks_nominal(next_pos_text)


def row_has_baal_labourer_outside_ktu4(
    file_path: str,
    surface: str,
    analysis_field: str,
    dulat_field: str,
    pos_field: str,
    gloss_field: str,
) -> bool:
    """Detect forbidden bʕl(I) 'labourer' variant outside KTU 4.* rows."""
    if Path(file_path).name.startswith("KTU 4."):
        return False
    if (surface or "").strip() != "bˤl":
        return False
    if "bˤl(I)/" not in (analysis_field or ""):
        return False
    if "bʕl (I)" not in (dulat_field or ""):
        return False
    if "n. m." not in (pos_field or ""):
        return False
    return "labourer" in (gloss_field or "").lower()


def row_has_baal_verbal_missing_slash(analysis_field: str, dulat_field: str) -> bool:
    """Detect /b-ʕ-l/ verbal variants missing the canonical `[/` closure."""
    analysis_variants = split_semicolon_field(analysis_field)
    dulat_variants = split_semicolon_field(dulat_field)

    if not analysis_variants or not dulat_variants:
        return False

    if len(analysis_variants) != len(dulat_variants):
        if (dulat_field or "").strip() != "/b-ʕ-l/":
            return False
        token = (analysis_field or "").strip()
        return token.endswith("[") and "/" not in token

    for analysis_variant, dulat_variant in zip(analysis_variants, dulat_variants):
        if (dulat_variant or "").strip() != "/b-ʕ-l/":
            continue
        token = (analysis_variant or "").strip()
        if token.endswith("[") and "/" not in token:
            return True
    return False


def row_has_mixed_baal_dn_labourer_reading(
    surface: str,
    analysis_field: str,
    dulat_field: str,
    pos_field: str,
    gloss_field: str,
) -> bool:
    """Detect known bad bˤlm ambiguity: Baʿlu(DN) + labourer plural mix."""
    if normalize_surface((surface or "").strip()) != normalize_surface("bʕlm"):
        return False

    analysis_variants = split_semicolon_field(analysis_field)
    dulat_variants = split_semicolon_field(dulat_field)
    pos_variants = split_semicolon_field(pos_field)
    gloss_variants = split_semicolon_field(gloss_field)

    has_ii_variant = any(v in {"bˤl(II)/", "bˤlm(II)/"} for v in analysis_variants)
    has_i_plural_variant = "bˤl(I)/m" in analysis_variants
    if not (has_ii_variant and has_i_plural_variant):
        return False

    has_dulat_ii = "bʕl (II)" in dulat_variants
    has_dulat_i = "bʕl (I)" in dulat_variants
    if not (has_dulat_ii and has_dulat_i):
        return False

    has_dn = any("DN" in p for p in pos_variants)
    has_baalu = any("baʿlu" in (g or "").lower() for g in gloss_variants)
    has_labourer = any("labourer" in (g or "").lower() for g in gloss_variants)
    return has_dn and has_baalu and has_labourer


def dedupe_entries(entries: List["DulatEntry"]) -> List["DulatEntry"]:
    seen = set()
    out = []
    for e in entries:
        if e.entry_id in seen:
            continue
        seen.add(e.entry_id)
        out.append(e)
    return out


STEM_RE = re.compile(r"\b(Gt|Dt|Lt|Nt|tD|tL|Št|Gpass|Dpass|Lpass|Špass|G|D|L|N|R|Š)\b")
VERB_POS_STEM_RE = re.compile(
    r"\bvb\.?\s+(?:Gt|Dt|Lt|Nt|tD|tL|Št|Gpass|Dpass|Lpass|Špass|G|D|L|N|R|Š)"
    r"(?:/(?:Gt|Dt|Lt|Nt|tD|tL|Št|Gpass|Dpass|Lpass|Špass|G|D|L|N|R|Š))*\b",
    flags=re.IGNORECASE,
)
VERBAL_NOUN_POS_RE = re.compile(r"\bvb\.\s*n\.", flags=re.IGNORECASE)
VERB_INF_POS_RE = re.compile(r"\binf\.", flags=re.IGNORECASE)
VERB_PTCP_POS_RE = re.compile(
    r"(?:\bact\.\s*ptcpl\.|\bpass\.\s*ptcpl\.|\bptcpl\.)",
    flags=re.IGNORECASE,
)
STEM_DISPLAY_ORDER = (
    "G",
    "Gt",
    "N",
    "D",
    "tD",
    "Dt",
    "L",
    "tL",
    "Lt",
    "R",
    "Š",
    "Št",
    "Gpass",
    "Dpass",
    "Lpass",
    "Špass",
    "Nt",
)
PREFIXED_VERB_ANALYSIS_RE = re.compile(
    r"^(?:![ytan](?:=+)?!|!\(ʔ&[aiu]!)",
    flags=re.IGNORECASE,
)
PREFIXED_VERB_ANALYSIS_INLINE_RE = re.compile(
    r"(?:![ytan](?:=|==|===)?!|!\(ʔ&[aiu]!)",
    flags=re.IGNORECASE,
)


def pos_option_is_verb_infinitive(option: str) -> bool:
    """Return True when one POS option denotes a verbal infinitive."""
    text = (option or "").strip()
    if not re.search(r"^\s*vb\.?\b", text, flags=re.IGNORECASE):
        return False
    if VERBAL_NOUN_POS_RE.search(text):
        return False
    return bool(VERB_INF_POS_RE.search(text))


def pos_option_is_verb_participle(option: str) -> bool:
    """Return True when one POS option denotes a verbal participle."""
    text = (option or "").strip()
    if not re.search(r"^\s*vb\.?\b", text, flags=re.IGNORECASE):
        return False
    if VERBAL_NOUN_POS_RE.search(text):
        return False
    return bool(VERB_PTCP_POS_RE.search(text))


def analysis_has_finite_preformative(option: str) -> bool:
    """Return True when analysis retains a finite preformative marker."""
    text = (option or "").strip()
    if text.startswith("!!"):
        text = text[2:]
    return bool(PREFIXED_VERB_ANALYSIS_RE.match(text))


def extract_stems(morph: str) -> set:
    stems = set()
    for m in STEM_RE.findall(morph or ""):
        stems.add(m)
    return stems


def sort_stems_for_display(stems: Iterable[str]) -> List[str]:
    ranking = {stem: idx for idx, stem in enumerate(STEM_DISPLAY_ORDER)}
    return sorted(set(stems), key=lambda stem: (ranking.get(stem, 999), stem))


def pos_has_verb_stem_label(pos_field: str) -> bool:
    return VERB_POS_STEM_RE.search(pos_field or "") is not None


def extract_verb_stems_from_pos(pos_field: str) -> set[str]:
    """Extract verb stem labels from structured POS variants/options."""
    if not pos_field:
        return set()

    stems: set[str] = set()
    for token in split_csv_field(pos_field):
        for opt in split_pos_options(token):
            opt_text = (opt or "").strip()
            if not opt_text:
                continue
            if not re.search(r"^\s*vb\.?\b", opt_text, flags=re.IGNORECASE):
                continue
            if VERBAL_NOUN_POS_RE.search(opt_text):
                continue
            stems.update(extract_stems(opt_text))
    return stems


def required_verb_stem_markers_from_pos(pos_field: str) -> set[str]:
    """Return required analysis markers implied by POS stem labels."""
    stems = extract_verb_stems_from_pos(pos_field)
    required: set[str] = set()
    if stems & {"D", "Dt", "tD"}:
        required.add(":d")
    if stems & {"L", "Lt", "tL"}:
        required.add(":l")
    if "R" in stems:
        required.add(":r")
    if stems & {"Gpass", "Dpass", "Lpass", "Špass"}:
        required.add(":pass")
    if "tD" in stems:
        required.add("]t]")
    # A firm Gt label in the current secure inventory entails the normally
    # explicit infixed formative.
    # Keep uncertain `Gt?` and slash alternatives out of this hard check.
    if any(
        re.search(r"^\s*vb\.?\s+Gt(?![?/\w])", token or "", flags=re.IGNORECASE)
        for token in split_csv_field(pos_field or "")
    ):
        required.add("]t]")
    return required


def missing_required_verb_stem_markers(analysis: str, pos_field: str) -> List[str]:
    """Return required stem markers from POS that are absent in analysis."""
    required = required_verb_stem_markers_from_pos(pos_field)
    if not required:
        return []
    a_txt = (analysis or "").strip()
    if not a_txt or "[" not in a_txt or "[/" in a_txt:
        return []
    return sorted(marker for marker in required if marker not in a_txt)


def missing_required_n_assimilation_marker(analysis: str, pos_field: str) -> bool:
    """Return True when prefixed N-stem forms miss `(]n]`/`]n]` marker."""
    stems = extract_verb_stems_from_pos(pos_field)
    if "N" not in stems:
        return False

    a_txt = (analysis or "").strip()
    if not a_txt or "[/" in a_txt or "[" not in a_txt:
        return False
    match = PREFIXED_VERB_ANALYSIS_RE.match(a_txt)
    if match is None:
        return False

    tail = a_txt[match.end() :]
    if not tail:
        return False
    if (
        tail.startswith("(]n]")
        or tail.startswith("]n]")
        or tail.startswith("(n")
        or tail.startswith("n")
    ):
        return False
    return True


def analysis_has_invalid_n_assimilation_order(analysis: str) -> bool:
    """Return True when deprecated `](n]` order is present."""
    variants = split_semicolon_field(analysis) or [analysis]
    return any("](n]" in ((value or "").strip()) for value in variants)


def analysis_has_n_assimilation_marker_without_n_stem(analysis: str, pos_field: str) -> bool:
    """Return True when `(]n]`/`]n]` marker appears outside N-stem verb POS."""
    variants = split_semicolon_field(analysis) or [analysis]
    if not any(("(]n]" in (value or "")) or ("]n]" in (value or "")) for value in variants):
        return False
    stems = extract_verb_stems_from_pos(pos_field)
    return "N" not in stems


# In a III-ʔ (III-aleph) noun, adjective, participle, or bound infinitive the
# word-final aleph grapheme spells the case vowel: u→nominative, i→genitive,
# a→accusative.  See lexicon_and_grammar/tagging_conventions_cuc.md ("In III-ˀ
# nouns aleph letters show case endings … ks(u/&u nominative, ks(u/&i genitive,
# ks(u/&a accusative") and Notarius, *The Ugaritic passive participle*, §2.2.2
# criterion (4), which uses the same contrast (ptcpl. nom. mrủ vs. G-passive SC
# pršả) as a diagnostic.  The realized case aleph is encoded right after the
# nominal/participial boundary as `/&u`, `/&i`, or `/&a` (optionally after `[`
# for a deverbal `[/`), so the labelled case must agree with that vowel.
_III_ALEPH_CASE = {"u": "nom.", "i": "gen.", "a": "acc."}
_III_ALEPH_CASE_ENDING_RE = re.compile(r"\[?/&([uia])(?=$|[+~=(;#\s])")


# A passive-stem verb (Gpass/Dpass/Lpass/Špass) is marked in the encoding by
# the `:pass` stem marker after the root and endings (e.g. `prš[&a:pass`,
# `!t!(ʔ&usp[:pass`).  The stem token is contiguous (`Gpass`), distinct from
# the participle voice `G pass. ptcpl.` (a space, and no `:pass`).
_PASSIVE_STEM_RE = re.compile(r"\b(?:G|D|L|Š)pass\b")


def analysis_missing_pass_marker(analysis: str, pos_field: str) -> bool:
    """True when the POS names a passive stem but the encoding lacks `:pass`."""
    if not _PASSIVE_STEM_RE.search(pos_field or ""):
        return False
    return ":pass" not in (analysis or "")


# `[/` closes a deverbal form (participle/infinitive) on a *verb root*.  A noun,
# adjective, or lexicalised patient-noun attaches to its own noun lemma and
# closes with `/`, never `[/`.  So `[/` on a purely nominal POS is an error.
_VERBAL_POS_RE = re.compile(r"\bvb\b|ptcpl|\binf\.")


def deverbal_marker_on_nonverbal_pos(analysis: str, pos_field: str) -> bool:
    """True when `[/` appears on a non-verbal (noun/adjective) POS."""
    if "[/" not in (analysis or ""):
        return False
    return not _VERBAL_POS_RE.search(pos_field or "")


def iii_aleph_case_mismatch(analysis: str, pos_field: str):
    """Return (expected_case, stated_cases) when a III-ʔ realized case-ending
    aleph contradicts the labelled case; otherwise None.

    A `nom.` label on a `/&i` encoding is an internal inconsistency: either the
    case or the realized vowel is wrong.  Oblique `gen., acc.` accepts both `i`
    and `a`.  Fires only when the boundary aleph is present and the POS states
    an explicit case, so it never guesses a case that is not written.
    """
    match = _III_ALEPH_CASE_ENDING_RE.search(analysis or "")
    if not match:
        return None
    expected = _III_ALEPH_CASE[match.group(1)]
    stated = {c + "." for c in re.findall(r"\b(nom|gen|acc)\.", pos_field or "")}
    if not stated or expected in stated:
        return None
    return expected, ", ".join(sorted(stated))


@dataclass
class DulatEntry:
    entry_id: int
    lemma: str
    homonym: str
    pos: str
    gloss: str
    morph: str
    form_text: str


@dataclass
class Issue:
    level: str  # error|warning|info
    file: str
    line_no: int
    line_id: str
    surface: str
    analysis: str
    message: str
    field: str | None = None


# -----------------------------
# DULAT / UDB loaders
# -----------------------------


def load_dulat(dulat_db: Path):
    conn = sqlite3.connect(str(dulat_db))
    cur = conn.cursor()

    cur.execute("SELECT entry_id, text FROM translations ORDER BY entry_id, rowid")
    translations: Dict[int, str] = {}
    for entry_id, text_val in cur.fetchall():
        if entry_id not in translations and text_val:
            translations[entry_id] = text_val

    cur.execute("PRAGMA table_info(entries)")
    entry_columns = {row[1] for row in cur.fetchall()}
    has_text = "text" in entry_columns

    if has_text:
        cur.execute("SELECT entry_id, lemma, homonym, pos, data, text FROM entries")
    else:
        cur.execute("SELECT entry_id, lemma, homonym, pos, data FROM entries")
    entry_meta: Dict[int, Tuple[str, str, str, str]] = {}
    entry_stems: Dict[int, set] = {}
    entry_gender: Dict[int, str] = {}
    entry_text_by_id: Dict[int, str] = {}
    entry_patches = load_dulat_entry_patches(
        get_project_paths(Path(__file__).resolve().parents[1]).data_sources_dir
        / "dulat_entry_patches.tsv"
    )
    for row in cur.fetchall():
        entry_id, lemma, homonym, pos, data_json = row[:5]
        if has_text and len(row) >= 6 and row[5]:
            entry_text_by_id[int(entry_id)] = row[5]
        patch = entry_patches.get(int(entry_id), {})
        lemma = (patch.get("lemma", lemma) or "").strip()
        homonym = (patch.get("homonym", homonym) or "").strip()
        pos = patch.get("pos", pos)
        if lemma and not homonym:
            m = re.match(r"^(.*)\s*\(([IV]+)\)\s*$", lemma)
            if m:
                lemma = m.group(1).strip()
                homonym = m.group(2)
        entry_meta[entry_id] = (
            lemma,
            homonym,
            pos or "",
            translations.get(entry_id, ""),
        )

        # Prefer explicit stem metadata from entry JSON when available.
        if data_json:
            try:
                data_obj = json.loads(data_json)
                gender = (data_obj.get("gender") or "").strip()
                if gender:
                    entry_gender[entry_id] = gender
                for stem_item in data_obj.get("stems_structured") or []:
                    stem_name = stem_item.get("name", "")
                    if stem_name:
                        entry_stems.setdefault(entry_id, set()).update(extract_stems(stem_name))
                for form_item in data_obj.get("forms_structured") or []:
                    morph = form_item.get("morphology", "")
                    if morph:
                        entry_stems.setdefault(entry_id, set()).update(extract_stems(morph))
            except Exception:
                pass

    cur.execute("SELECT forms.text, forms.morphology, forms.entry_id FROM forms")
    forms_map: Dict[str, List[DulatEntry]] = {}
    seen_form_entry: set[Tuple[str, int, str]] = set()
    for form_text, morph_raw, entry_id in cur.fetchall():
        if entry_id not in entry_meta or not form_text:
            continue
        lemma, hom, pos, gloss = entry_meta[entry_id]
        morph = override_dulat_form_morphology(
            lemma=lemma,
            homonym=hom,
            form_text=form_text,
            morphology=morph_raw or "",
        )
        if morph:
            entry_stems.setdefault(entry_id, set()).update(extract_stems(morph))
        for form_variant in expand_dulat_form_texts(
            lemma=lemma,
            homonym=hom,
            form_text=form_text,
        ):
            key = normalize_surface(form_variant)
            marker = (key, int(entry_id), morph or "")
            if marker in seen_form_entry:
                continue
            seen_form_entry.add(marker)
            entry = DulatEntry(
                entry_id=entry_id,
                lemma=lemma,
                homonym=hom,
                pos=pos,
                gloss=gloss,
                morph=morph or "",
                form_text=form_variant,
            )
            forms_map.setdefault(key, []).append(entry)

    for entry_id, entry_text in entry_text_by_id.items():
        if entry_id not in entry_meta:
            continue
        lemma, hom, pos, gloss = entry_meta[entry_id]
        for fallback_form in extract_forms_from_entry_text(entry_text):
            for form_variant in expand_dulat_form_texts(
                lemma=lemma,
                homonym=hom,
                form_text=fallback_form,
            ):
                key = normalize_surface(form_variant)
                marker = (key, int(entry_id), "")
                if marker in seen_form_entry:
                    continue
                seen_form_entry.add(marker)
                entry = DulatEntry(
                    entry_id=entry_id,
                    lemma=lemma,
                    homonym=hom,
                    pos=pos,
                    gloss=gloss,
                    morph="",
                    form_text=form_variant,
                )
                forms_map.setdefault(key, []).append(entry)

    # Optional disambiguated lemma transliterations (if present in DB)
    lemma_translit: Dict[int, set] = {}
    try:
        cur.execute("SELECT entry_id, translit FROM lemmas")
        for entry_id, translit in cur.fetchall():
            if not translit:
                continue
            t = translit.strip()
            if not t:
                continue
            lemma_translit.setdefault(entry_id, set()).add(t)
    except sqlite3.Error:
        pass

    # Build lemma map for lexeme-based lookups
    lemma_map: Dict[str, List[DulatEntry]] = {}
    for entry_id, (lemma, hom, pos, gloss) in entry_meta.items():
        if not lemma:
            continue
        aliases = set(lemma_aliases(lemma))
        for t in lemma_translit.get(entry_id, set()):
            aliases.add(t)
            # For root-like transliterations, also index slash-wrapped alias.
            if "-" in t and not (t.startswith("/") and t.endswith("/")):
                aliases.add("/" + t + "/")
        for alias in aliases:
            key = normalize_surface(alias)
            lemma_map.setdefault(key, []).append(
                DulatEntry(
                    entry_id=entry_id,
                    lemma=lemma,
                    homonym=hom,
                    pos=pos,
                    gloss=gloss,
                    morph="",
                    form_text="",
                )
            )

    conn.close()
    return forms_map, entry_meta, lemma_map, entry_stems, entry_gender


def load_udb_words(udb_db: Path):
    conn = sqlite3.connect(str(udb_db))
    cur = conn.cursor()
    cur.execute("SELECT word FROM concordance")
    words = {row[0] for row in cur.fetchall() if row and row[0]}
    conn.close()
    return words


# -----------------------------
# Parsing helpers
# -----------------------------

HEAD_RE = re.compile(r"DULAT:\s*([^#;]+?)(?:\s+—|$)")


def parse_dulat_comment(line: str) -> Tuple[Optional[str], Optional[str]]:
    m = HEAD_RE.search(line)
    if not m:
        return None, None
    head = m.group(1).strip()
    # Allow comment heads formatted as "lemma (I) [POS]" by trimming POS.
    head = re.sub(r"\s*\[[^\]]*\]\s*$", "", head).strip()
    if head == "NOT FOUND":
        return None, None
    m_hom = re.match(r"^(.*)\s+\(([IV]+)\)\s*$", head)
    if m_hom:
        return m_hom.group(1).strip(), m_hom.group(2)
    return head, ""


def extract_lexeme_from_analysis(analysis: str) -> Tuple[str, bool, str]:
    """
    Derive lexeme string from analysis.
    Returns (lexeme, is_verb, homonym).
    """
    if not analysis:
        return "", False, ""

    is_verb = "[" in analysis
    hom = ""
    m_hom = re.search(r"\(([IV]+)\)", analysis)
    if m_hom:
        hom = m_hom.group(1)

    # take portion before verb/nominal endings
    if "[" in analysis:
        base = analysis.split("[", 1)[0]
    else:
        base = analysis.split("/", 1)[0]

    # remove homonym markers like (II)
    base = re.sub(r"\([IV]+\)", "", base)

    # strip prefix markers !...! and stem markers ]...]
    while "!" in base:
        m = re.search(r"!.*?!", base)
        if not m:
            break
        base = base[: m.start()] + base[m.end() :]
    while "]" in base:
        m = re.search(r"\].*?\]", base)
        if not m:
            break
        base = base[: m.start()] + base[m.end() :]

    # remove stray markers
    base = base.replace("=", "").replace(":", "").replace("~", "")

    # reconstruct lexeme using ( and &
    res: List[str] = []
    i = 0
    while i < len(base):
        ch = base[i]
        if ch == "(":
            i += 1
            if i < len(base):
                res.append(base[i])
                # if next is &, skip it and the following char
                if i + 1 < len(base) and base[i + 1] == "&":
                    i += 2
                    if i < len(base):
                        i += 1
                else:
                    i += 1
            continue
        if ch == "&":
            # skip this and the next character
            i += 2
            continue
        # skip marker characters
        if ch in {"!", "]", "[", "/", "+", ")"}:
            i += 1
            continue
        res.append(ch)
        i += 1

    lex = "".join(res)
    # Verbal roots: initial a/i/u represent ʔ
    if is_verb and lex and lex[0] in {"a", "i", "u"}:
        lex = "ʔ" + lex[1:]
    return lex, is_verb, hom


def _extract_marked_clitic_parts(text: str) -> List[str]:
    """Extract explicit +x/~x clitic tails from analysis text."""
    value = (text or "").strip()
    if not value:
        return []
    out: List[str] = []
    for chunk in re.split(r"(?=[+~])", value):
        chunk = chunk.strip()
        if not chunk or chunk[0] not in {"+", "~"}:
            continue
        part = chunk[1:].strip()
        if part:
            out.append(part)
    return out


def split_analysis_for_lexeme_and_clitics(analysis: str) -> Tuple[str, List[str]]:
    """Return host analysis and explicit +/~ clitic parts for DULAT host checks."""
    value = (analysis or "").strip()
    if not value:
        return "", []

    host = value
    clitic_parts: List[str] = []

    # Verbal/inflectional tail: only harvest explicit +/~ clitics from tail.
    if "[" in host:
        base, tail = host.split("[", 1)
        host = base.strip()
        clitic_parts.extend(_extract_marked_clitic_parts(tail))

    # Host-level suffix/enclitic markers.
    marker_positions = [pos for pos in (host.find("+"), host.find("~")) if pos != -1]
    if marker_positions:
        split_idx = min(marker_positions)
        host_tail = host[split_idx:]
        host = host[:split_idx].strip()
        clitic_parts.extend(_extract_marked_clitic_parts(host_tail))

    return host.strip(), clitic_parts


def analyses_differ_only_by_clitic_payload(first: str, second: str) -> bool:
    """Return True when analyses differ only in explicit +/~ clitic payloads."""
    first_host, first_clitics = split_analysis_for_lexeme_and_clitics(first)
    second_host, second_clitics = split_analysis_for_lexeme_and_clitics(second)
    if first_host != second_host:
        return False
    if not first_clitics or not second_clitics:
        return False
    return True


ALT_FORM_RE = re.compile(r"\b[!\](/[&\(\)A-Za-z0-9ˤʔḫḫṣṯẓġḏḫḥṭš]+\b")


def extract_alt_forms(comment: str) -> List[str]:
    # Alt forms are introduced by "# OR:", "# or", or "# variant"
    m = re.search(r"\b(?:OR:|or|variant)\b(.*)", comment)
    if not m:
        return []
    tail = m.group(1)
    # stop at another marker or DULAT or ??? etc.
    stop = re.search(r"(#|DULAT:|\\?\\?\\?)", tail)
    if stop:
        tail = tail[: stop.start()]
    tokens = []
    for tok in re.split(r"[;,\\s]+", tail.strip()):
        if tok and any(ch in tok for ch in ("/", "[", "!", "]", "(", "&")):
            tokens.append(tok)
    return tokens


def split_semicolon_field(value: str) -> List[str]:
    if value is None:
        return []
    out = [x.strip() for x in value.split(";")]
    return [x for x in out if x != ""]


def split_csv_field(value: str) -> List[str]:
    """Split a structured column into its per-lexeme items.

    '|' is the lexeme separator, because ',' and ';' both occur inside DULAT's
    own glosses -- a comma between synonyms, a semicolon between non-synonyms --
    so neither can delimit anything of ours. DULAT's gloss for ḏd (III) is
    'flock, herd'; on a two-lexeme row that has to read as one item, not two.

    Rows written before the '|' convention still separate with a comma, so a
    value without '|' falls back to the old behaviour.
    """
    if value is None:
        return []
    sep = "|" if "|" in value else ","
    out = [x.strip() for x in value.split(sep)]
    return [x for x in out if x != ""]


def has_semicolon_packed_variants(parts: List[str]) -> bool:
    """
    Packed variant payloads are legacy format for out/*.tsv:
    col3-col5 store multiple options delimited by ';' in one row.

    The gloss column is excluded: DULAT separates non-synonymous senses with a
    semicolon of its own, so 'behold!; look!; thus' is one gloss, not three
    packed variants. Lexemes are separated with '|' (see split_csv_field).
    """
    if len(parts) < 6:
        return False
    for idx in (2, 3, 4):
        if len(split_semicolon_field(parts[idx])) > 1:
            return True
    return False


def is_unresolved_placeholder(value: str) -> bool:
    tok = (value or "").strip()
    return bool(tok) and re.fullmatch(r"\?+", tok) is not None


POS_LABEL_NORMALIZATION = {
    "det. / rel. functor": "det. or rel. functor",
    "subordinating / completive functor": "Subordinating or completive functor",
    "emph./det. encl. morph.": "emph. or det. encl. morph.",
    "adv./emph. functor": "adv. or emph. functor",
    "adv./prep.": "adv. or prep.",
    "adj./n.": "adj. or n.",
    "adj. /n.": "adj. or n.",
    "n./adj. (?)": "n. or adj. (?)",
    "pn/dn": "PN or DN",
    "pn/gn": "PN or GN",
    "pn/tn (?)": "PN or TN (?)",
    "dn/tn": "DN or TN",
    "gn/tn": "GN or TN",
    "tn/toponymic element": "TN or toponymic element",
}


def normalize_pos_label(value: str) -> str:
    tok = re.sub(r"\s+", " ", (value or "").strip())
    if not tok:
        return ""
    lowered = tok.lower()
    if lowered in POS_LABEL_NORMALIZATION:
        return POS_LABEL_NORMALIZATION[lowered]
    return tok


def is_known_slash_pos_label(value: str) -> bool:
    tok = re.sub(r"\s+", " ", (value or "").strip()).lower()
    return tok in POS_LABEL_NORMALIZATION


def split_pos_options(value: str) -> List[str]:
    """
    Split POS options for a single morpheme token.
    Convention:
      - ',' separates morphemes
      - '/' separates POS options within one morpheme token
    DULAT labels that internally use '/' (e.g., 'det. / rel. functor') are
    normalized to '... or ...' and treated as a single option.
    """
    if value is None:
        return []
    tok = value.strip()
    if not tok:
        return []
    if is_known_slash_pos_label(tok):
        return [normalize_pos_label(tok)]
    # Verb stem alternatives often use slash without repeating `vb`
    # (e.g., `vb G/D`, `vb G/Š`). Expand them into full verb tokens so
    # validation can treat each option as a verb POS.
    if tok.lower().startswith("vb ") and "/" in tok:
        parts = [p.strip() for p in tok.split("/") if p.strip()]
        expanded: List[str] = []
        for idx, part in enumerate(parts):
            if idx == 0:
                expanded.append(normalize_pos_label(part))
                continue
            if part.lower().startswith("vb"):
                expanded.append(normalize_pos_label(part))
            else:
                expanded.append(normalize_pos_label(f"vb {part}"))
        return expanded
    parts = [p.strip() for p in re.split(r"\s*/\s*", tok)]
    return [normalize_pos_label(p) for p in parts if p]


def pos_option_matches_allowed(option: str, allowed: set[str]) -> bool:
    """Return True when POS option is directly or compositionally allowed."""
    opt = (option or "").strip()
    if not opt or not allowed:
        return False
    opt_norm = normalize_pos_option_for_validation(opt)
    if opt_norm in allowed:
        return True
    # Allow enriched concrete tags when DULAT allowlist is composite
    # (e.g. allowed contains `adj. or n` and option is `adj. m. sg. abs. nom.`).
    for allowed_opt in allowed:
        allowed_parts = [
            normalize_pos_option_for_validation(part)
            for part in re.split(r"\s+or\s+", normalize_pos_label(allowed_opt))
            if part.strip()
        ]
        if len(allowed_parts) > 1 and opt_norm in set(allowed_parts):
            return True
    # Accept composed labels like "adv. or prep." when each arm is allowed.
    parts = [p.strip() for p in re.split(r"\s+or\s+", normalize_pos_label(opt)) if p.strip()]
    if len(parts) <= 1:
        return False
    part_norms = {normalize_pos_option_for_validation(p) for p in parts}
    if not part_norms:
        return False
    return part_norms.issubset(allowed)


NOUN_GENDER_POS_RE = re.compile(r"n\.\s*(m|f)\.?(?=\s|$|[,;/])", re.IGNORECASE)
NOUN_BASE_POS_RE = re.compile(r"\bn\.\s*", re.IGNORECASE)
ADJ_GENDER_POS_RE = re.compile(r"adj\.\s*(m|f)\.?(?=\s|$|[,;/])", re.IGNORECASE)
POS_NUMBER_RE = re.compile(r"\b(?:sg|du|pl)\.?(?=\s|$|[,;/])", re.IGNORECASE)
POS_GENDER_RE = re.compile(r"\b(?:m|f|c)\.?(?=\s|$|[,;/])", re.IGNORECASE)
POS_PERSON_RE = re.compile(r"\b(?:1|2|3)(?=\s|$|[,;/])", re.IGNORECASE)
POS_STATE_CASE_RE = re.compile(
    r"\b(?:abs|cstr|nom|gen|acc|voc)\.?(?=\s|$|[,;/])",
    re.IGNORECASE,
)
# Trailing affix morphology appended to a POS head with `+`, e.g.
# `n. m. sg. cstr. gen. + 3 m. sg. suff.` or `prep. + encl. -n`.
POS_AFFIX_TAIL_RE = re.compile(
    r"\s*\+\s*(?:encl\.|dir\.|\d\s*[a-z]\.|.*?\bsuff\.).*$",
    re.IGNORECASE,
)


def normalize_pos_option_for_validation(value: str) -> str:
    """
    Normalize POS option for comparison against DULAT-allowed labels.
    Allows project-side noun gender enrichment (n. m./n. f.) to match
    DULAT noun labels encoded as plain n.
    """
    tok = normalize_pos_label((value or "").strip())
    tok = strip_plurale_tantum_marker(tok)
    # Attached pronominal suffixes and enclitics (`+ 3 m. sg. suff.`,
    # `+ encl. -m`) are affix morphology tracked by the affix-inventory lint,
    # not POS-head information. DULAT labels never carry them, so drop the tail
    # before comparing heads — otherwise every clitic-bearing row fails.
    tok = POS_AFFIX_TAIL_RE.sub("", tok)
    # Number ambiguity is internal morphology, not a POS-head alternative.
    # Collapse it before removing number features so `n. pl. or du.` still
    # validates against DULAT's coarse `n.` label.
    tok = re.sub(
        r"\b(?:sg|du|pl)\.?\s+or\s+(?:sg|du|pl)\.?",
        "pl.",
        tok,
        flags=re.IGNORECASE,
    )
    tok = NOUN_GENDER_POS_RE.sub("n ", tok)
    tok = NOUN_BASE_POS_RE.sub("n ", tok)
    tok = ADJ_GENDER_POS_RE.sub("adj.", tok)
    tok = POS_PERSON_RE.sub("", tok)
    tok = POS_GENDER_RE.sub("", tok)
    tok = POS_NUMBER_RE.sub("", tok)
    tok = POS_STATE_CASE_RE.sub("", tok)
    # DULAT source labels are inconsistent about the terminal period in the
    # personal-pronoun abbreviation; CUC consistently writes `pers. pn.`.
    tok = re.sub(r"\bpers\.\s*pn\.?", "pers. pn", tok, flags=re.IGNORECASE)
    # Project-side role qualifiers like `prep. functor` should validate
    # against DULAT coarse POS heads (e.g. `prep.`).
    tok = re.sub(r"\bfunctor\b\.?", "", tok, flags=re.IGNORECASE)
    # DULAT POS inventory encodes verbs as `vb`; stem labels are tracked
    # separately (see verb stem lint), so collapse `vb <stem>` for this
    # validation layer.
    if re.match(r"^vb(?:\s+.+)?$", tok, flags=re.IGNORECASE):
        tok = "vb"
    tok = re.sub(r"\s+([,;])", r"\1", tok)
    tok = re.sub(r"\s+", " ", tok).strip()
    return tok.lower()


def extract_noun_gender_from_pos(value: str) -> Optional[str]:
    m = NOUN_GENDER_POS_RE.search(value or "")
    if not m:
        return None
    g = (m.group(1) or "").lower().rstrip(".")
    if g in {"m", "f"}:
        return f"{g}."
    return None


def extract_adj_gender_from_pos(value: str) -> Optional[str]:
    m = ADJ_GENDER_POS_RE.search(value or "")
    if not m:
        return None
    g = (m.group(1) or "").lower().rstrip(".")
    if g in {"m", "f"}:
        return f"{g}."
    return None


def is_cuc_separator_line(raw: str) -> bool:
    return raw.lstrip().startswith("#")


def is_out_tsv_header_row(parts: List[str]) -> bool:
    if len(parts) != 7:
        return False
    lowered = [part.strip().lower() for part in parts]
    return lowered == OUT_TSV_HEADER_COLUMNS


def is_labeled_tsv_header_row(parts: List[str]) -> bool:
    lowered = [part.strip().lower() for part in parts]
    if len(lowered) == 10 and lowered[-2:] == ["glos", "parallels"]:
        lowered = lowered[:-2]
    if lowered == OUT_TSV_HEADER_COLUMNS:
        return True
    return (
        len(lowered) == len(OUT_TSV_HEADER_COLUMNS) + 1
        and lowered[:2] == OUT_TSV_HEADER_COLUMNS[:2]
        and lowered[2] == SIGN_SPAN_HEADER
        and lowered[3:] == OUT_TSV_HEADER_COLUMNS[2:]
    )


def file_has_reviewed_sign_span_column(path: Path, lines: List[str]) -> bool:
    for raw in lines:
        if not raw.strip() or is_cuc_separator_line(raw):
            continue
        parts = raw.split("\t")
        if is_labeled_tsv_header_row(parts):
            return len(parts) >= 3 and parts[2].strip().lower() == SIGN_SPAN_HEADER
        first = (parts[0] if parts else "").strip()
        if first.isdigit():
            return path.parent.name == "reviewed" and len(parts) >= 8
    return False


def drop_reviewed_sign_span_column(parts: List[str], has_sign_span_column: bool) -> List[str]:
    if has_sign_span_column and len(parts) >= 3 and (parts[0] or "").strip().isdigit():
        # Reference columns do not become part of the morphology/comment payload.
        if len(parts) == 10:
            parts = parts[:8]
        return parts[:2] + parts[3:]
    return parts


def is_cuc_placeholder_row(parts: List[str]) -> bool:
    """
    Raw cuc_tablets_tsv token rows are typically:
      id<TAB>surface<TAB>surface
    i.e. analysis not yet annotated.
    """
    if len(parts) != 3:
        return False
    line_id = (parts[0] or "").strip()
    surface = (parts[1] or "").strip()
    analysis = (parts[2] or "").strip()
    if not line_id.isdigit():
        return False
    return analysis == surface


_ALEPH_FAMILY_RE = re.compile(r"[ʔảỉủʼʾaiu]")
_AYIN_FAMILY_RE = re.compile(r"[ʕˤʿ]")


def lexeme_skeleton(value: str) -> str:
    """Bare consonant skeleton for comparing an analysis base to a DULAT lemma.

    Roots arrive as '/m-ṣ-ḥ/' and analysis bases as 'mṣḫ', and the two sides
    spell aleph differently: DULAT writes 'ʔ' or 'ỉ', the project writes the
    vowel letter it is realised by.  Folding both families keeps an aleph
    spelling difference (sʔd against sỉd) from reading as a radical difference.
    """
    text = normalize_surface(value or "").strip("/").replace("-", "")
    text = _ALEPH_FAMILY_RE.sub("ʔ", text)
    return _AYIN_FAMILY_RE.sub("ʕ", text)


def parse_declared_dulat_token(token: str) -> Tuple[str, str]:
    """
    Parse a structured col4 token such as:
      - /q-t-l/
      - bʕl (II)
      - bʕl(II)
    Returns (lemma, homonym).
    """
    tok = (token or "").strip()
    if not tok:
        return "", ""
    m = re.match(r"^(.*?)(?:\s*\(([IV]+)\))?$", tok)
    if not m:
        return tok, ""
    lemma = (m.group(1) or "").strip()
    hom = (m.group(2) or "").strip()
    return lemma, hom


def declared_lemma_looks_t_final(lemma: str) -> bool:
    """Conservative check whether a declared DULAT lemma is t-final."""
    normalized = normalize_surface((lemma or "").strip())
    if not normalized:
        return False
    raw_letters = _DECLARED_LEMMA_LETTER_RE.sub("", normalized).lower()
    normalized_no_tail_group = re.sub(r"\([^)]*\)\s*$", "", normalized).strip()
    trimmed_letters = _DECLARED_LEMMA_LETTER_RE.sub("", normalized_no_tail_group).lower()
    return raw_letters.endswith("t") or trimmed_letters.endswith("t")


def extract_homonyms_for_lemma(analysis_field: str, dulat_field: str, lemma: str) -> set:
    """
    Collect homonym markers for a lemma from row-level analysis (col3)
    and declared DULAT entries (col4).
    """
    out = set()
    lemma_norm = normalize_surface(lemma)

    analysis_variants = split_semicolon_field(analysis_field) or (
        [analysis_field.strip()] if analysis_field else []
    )
    for a_var in analysis_variants:
        a_txt = (a_var or "").strip()
        m = re.match(rf"^{re.escape(lemma)}\(([IV]+)\)", a_txt)
        if m:
            out.add(m.group(1))

    for d_var in split_semicolon_field(dulat_field):
        for dtok in split_csv_field(d_var):
            d_lemma, d_hom = parse_declared_dulat_token(dtok)
            if d_hom and normalize_surface(d_lemma) == lemma_norm:
                out.add(d_hom)
    return out


def variant_is_weak_initial_y_verb(analysis_variant: str, d_field: str) -> bool:
    a_txt = (analysis_variant or "").strip()
    if "[" not in a_txt:
        return False
    d_tokens = split_csv_field(d_field)
    if not d_tokens:
        return False
    lemma_tok, _hom_tok = parse_declared_dulat_token(d_tokens[0])
    lemma_norm = normalize_surface(lemma_tok)
    return lemma_norm.startswith("/y-")


def variant_is_weak_initial_y_prefix_form(analysis_variant: str, d_field: str) -> bool:
    a_txt = (analysis_variant or "").strip()
    if not variant_is_weak_initial_y_verb(a_txt, d_field):
        return False
    return bool(PREFIXED_VERB_ANALYSIS_INLINE_RE.search(a_txt))


def variant_root_radicals(d_field: str) -> Optional[Tuple[str, str, str]]:
    d_tokens = split_csv_field(d_field)
    if not d_tokens:
        return None
    lemma_tok, _hom_tok = parse_declared_dulat_token(d_tokens[0])
    lemma_tok = (lemma_tok or "").strip()
    if not (lemma_tok.startswith("/") and lemma_tok.endswith("/")):
        return None
    core = lemma_tok[1:-1]
    radicals = [seg.strip() for seg in core.split("-") if seg.strip()]
    if len(radicals) != 3:
        return None
    return radicals[0], radicals[1], radicals[2]


def entry_pos_options(pos_raw: str) -> List[str]:
    """
    Convert DULAT POS cell into acceptable single-tag values.
    Example: 'n., DN' -> ['n.', 'DN']
    """
    if not pos_raw:
        return []
    return [normalize_pos_label(p.strip()) for p in pos_raw.split(",") if p.strip()]


def pos_token_is_ambiguous(pos_tok: str) -> bool:
    t = (pos_tok or "").strip().lower()
    if not t:
        return False
    if len(split_pos_options(t)) > 1:
        return True
    return ("|" in t) or (";" in t)


def collapse_token_rows(token_rows: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """
    Reduce variant-expanded token rows to one row per (line_id, surface) token.
    Keeps first occurrence order.
    """
    out: List[Dict[str, str]] = []
    seen: set[Tuple[str, str]] = set()
    for row in token_rows:
        key = ((row.get("line_id", "") or "").strip(), (row.get("surface", "") or "").strip())
        if key in seen:
            continue
        seen.add(key)
        out.append(row)
    return out


def group_token_rows(token_rows: List[Dict[str, str]]) -> List[Dict[str, object]]:
    """Group contiguous variant rows into one token-group per (line_id, surface)."""
    groups: List[Dict[str, object]] = []
    current: Dict[str, object] | None = None
    current_key: Tuple[str, str] | None = None
    for row in token_rows:
        key = ((row.get("line_id", "") or "").strip(), (row.get("surface", "") or "").strip())
        if current_key is None or key != current_key:
            current_key = key
            current = {
                "line_id": key[0],
                "surface": key[1],
                "section_ref": (row.get("section_ref", "") or "").strip(),
                "rows": [row],
            }
            groups.append(current)
            continue
        assert current is not None
        current["rows"].append(row)
    return groups


def row_is_l_negation_variant(row: Dict[str, str]) -> bool:
    """True when row is the exact `l(II)` negation reading."""
    return (
        (row.get("surface", "") or "").strip() == "l"
        and (row.get("analysis_field", "") or "").strip() == "l(II)"
        and (row.get("dulat_field", "") or "").strip() == "l (II)"
        and (row.get("pos_field", "") or "").strip() == "adv."
        and (row.get("gloss_field", "") or "").strip() in {"no", "not"}
    )


def row_is_l_homonym_variant(row: Dict[str, str], homonym: str) -> bool:
    """True when row is the exact `l(<homonym>)` reading."""
    return (
        (row.get("surface", "") or "").strip() == "l"
        and (row.get("analysis_field", "") or "").strip() == f"l({homonym})"
        and (row.get("dulat_field", "") or "").strip() == f"l ({homonym})"
    )


def row_is_k_homonym_variant(row: Dict[str, str], homonym: str) -> bool:
    """True when row is the exact `k(<homonym>)` reading."""
    return (
        (row.get("surface", "") or "").strip() == "k"
        and (row.get("analysis_field", "") or "").strip() == f"k({homonym})"
        and (row.get("dulat_field", "") or "").strip() == f"k ({homonym})"
    )


def row_is_kbd_i_variant(row: Dict[str, str]) -> bool:
    """True when row is the exact `kbd(I)` lexical reading."""
    return (
        (row.get("surface", "") or "").strip() == "kbd"
        and (row.get("analysis_field", "") or "").strip() == "kbd(I)/"
        and (row.get("dulat_field", "") or "").strip() == "kbd (I)"
    )


def row_is_kbd_compound_prep_variant(row: Dict[str, str]) -> bool:
    """True when row matches compound-preposition `l kbd` payload."""
    return (
        row_is_kbd_i_variant(row)
        and (row.get("pos_field", "") or "").strip() == "n."
        and (row.get("gloss_field", "") or "").strip() == "within"
    )


def row_is_l_body_compound_variant(row: Dict[str, str], second_surface: str) -> bool:
    """True when row matches canonical compound-preposition payload for `l + <surface>`."""
    rule = L_BODY_COMPOUND_PREP_RULES.get(second_surface)
    if rule is None:
        return False
    return (
        (row.get("surface", "") or "").strip() == second_surface
        and (row.get("analysis_field", "") or "").strip() == rule.second_analysis
        and (row.get("dulat_field", "") or "").strip() == rule.second_dulat
        and (row.get("pos_field", "") or "").strip() == rule.second_pos
        and (row.get("gloss_field", "") or "").strip() == rule.second_gloss
    )


def row_is_baal_ii_variant(row: Dict[str, str]) -> bool:
    """True when row is the exact `bˤl(II)` lexical reading."""
    return (
        (row.get("surface", "") or "").strip() == L_BAAL_SURFACE
        and (row.get("analysis_field", "") or "").strip() == L_BAAL_ANALYSIS
        and (row.get("dulat_field", "") or "").strip() == L_BAAL_DULAT
    )


def row_is_l_pn_prep_variant(row: Dict[str, str], second_surface: str) -> bool:
    """True when row matches canonical lexicalized `l pn*` prepositional payload."""
    payload = L_PN_PREP_CANONICAL_PAYLOADS.get(second_surface)
    if payload is None:
        return False
    return (
        (row.get("surface", "") or "").strip() == second_surface
        and (row.get("analysis_field", "") or "").strip() == payload.analysis
        and (row.get("dulat_field", "") or "").strip() == payload.dulat
        and (row.get("pos_field", "") or "").strip() == payload.pos
        and (row.get("gloss_field", "") or "").strip() == payload.gloss
    )


def is_ktu4_tablet(path: Path) -> bool:
    """True when file belongs to KTU 4.* family."""
    return path.name.startswith("KTU 4.")


L_NEGATION_VERB_CONTEXT_MSG = "l(II) ('no/not') should be used only before verbal forms"
L_NEGATION_FORCED_EXCEPTION_MSG = "DULAT exception context requires a single l(II) reading"
L_FUNCTOR_VOCATIVE_FORCED_MSG = "DULAT context requires a single l({homonym}) reading"
L_KBD_COMPOUND_PREP_MSG = (
    "Compound preposition `l kbd` should use single readings: l(I) and "
    "kbd(I) with POS `n.` and gloss `within`"
)
L_BODY_COMPOUND_PREP_MSG = (
    "Compound preposition `l {surface}` should use single readings: l(I) and "
    "{analysis} with POS `{pos}` and gloss `{gloss}`"
)
L_FORCE_I_BIGRAM_MSG = "Bigram `l {surface}` should use a single l(I) reading"
L_BAAL_NON_KTU4_MSG = "Outside KTU 4.*, `l bˤl` should use single readings: l(I) and bˤl(II)"
L_PN_PREP_MSG = (
    "Lexicalized preposition `l {surface}` should use single readings: l(I) and "
    "{analysis} with POS `{pos}` and gloss `in front`"
)
K_FUNCTOR_BIGRAM_MSG = "Formula bigram `k {surface}` should use a single k(III) reading"


# -----------------------------
# Linter
# -----------------------------

_POS_PERSON_TOKENS = {"1", "2", "3"}
_POS_GENDER_TOKENS = {"m.", "f.", "c."}
_POS_NUMBER_TOKENS = {"sg.", "pl.", "du."}


def pos_grammar_problems(pos_value: str) -> List[str]:
    """Return grammar problems of one POS string (empty list when fine).

    Two deterministic shape rules, both sourced from real review findings:

    - a person digit (1/2/3) must be followed by a gender token (m./f./c.),
      as in ``vb G prefc. 2 m. sg.``; a dangling ``vb G impv. 2`` is malformed;
    - a number token (sg./pl./du.) must not repeat within one POS option,
      as in ``n. f. pl. tant. pl.``.
    """
    problems: List[str] = []
    value = (pos_value or "").strip()
    if not value or is_unresolved_placeholder(value):
        return problems
    for option in split_semicolon_field(value) or [value]:
        tokens = option.split()
        for idx, token in enumerate(tokens):
            if token in _POS_PERSON_TOKENS:
                next_token = tokens[idx + 1] if idx + 1 < len(tokens) else None
                if next_token not in _POS_GENDER_TOKENS:
                    problems.append(
                        f"person digit '{token}' must be followed by a gender token "
                        f"(m./f./c.) in '{option}'"
                    )
        # A '+ ... suff.' tail describes the suffix, so number tokens may
        # legitimately recur there; count duplicates per clause only.
        for clause in option.split("+"):
            number_counts: Dict[str, int] = {}
            for token in clause.split():
                if token in _POS_NUMBER_TOKENS:
                    number_counts[token] = number_counts.get(token, 0) + 1
            for token, count in number_counts.items():
                if count > 1:
                    problems.append(f"repeated number token '{token}' in '{option}'")
    return problems


MERGE_NEXT_RE = re.compile(r"\bMERGE WITH THE NEXT?\b", re.IGNORECASE)
MERGE_PREVIOUS_RE = re.compile(r"\bMERGE WITH THE PREVIOUS\b", re.IGNORECASE)


@dataclass
class MergeAnnotation:
    """One row annotated as half of a word split across physical lines."""

    line_no: int
    line_id: str
    surface: str
    analysis: str
    direction: str  # next|previous


def merge_direction_from_comment(text: str) -> Optional[str]:
    """Return 'next'/'previous' for structured MERGE annotations, else None."""
    if not text:
        return None
    if MERGE_NEXT_RE.search(text):
        return "next"
    if MERGE_PREVIOUS_RE.search(text):
        return "previous"
    return None


def _expected_merge_surface(first_surface: str, second_surface: str) -> str:
    combined = strip_missing(first_surface).strip() + strip_missing(second_surface).strip()
    letters = "".join(ch for ch in combined if ANALYSIS_SURFACE_LETTER_RE.match(ch))
    return normalize_surface(letters or combined)


def validate_merge_pairs(
    merge_annotations: List[MergeAnnotation],
    token_sequence: List[Tuple[int, str, str]],
    file_path: str,
) -> List["Issue"]:
    """Validate MERGE WITH THE NEXT/PREVIOUS pairs.

    Args:
        merge_annotations: rows carrying a MERGE annotation, in file order.
        token_sequence: (line_no, token_id, surface) for every data token, in
            file order, with one entry per token (variant rows collapsed).
        file_path: linted file path used in emitted issues.

    Returns:
        Error issues for unpaired annotations, analysis mismatches inside a
        pair, and merged analyses that do not reconstruct to the concatenated
        surfaces. Valid pairs yield no issues; the caller is expected to skip
        the per-row reconstruction check for annotated rows.
    """
    issues: List[Issue] = []
    if not merge_annotations:
        return issues

    token_pos = {token_id: pos for pos, (_ln, token_id, _surface) in enumerate(token_sequence)}
    by_token: Dict[str, List[MergeAnnotation]] = {}
    for ann in merge_annotations:
        by_token.setdefault(ann.line_id, []).append(ann)

    def _directions(anns: List[MergeAnnotation]) -> set:
        return {a.direction for a in anns}

    for token_id, anns in by_token.items():
        first = anns[0]
        pos = token_pos.get(token_id)
        if pos is None:
            continue
        if "next" in _directions(anns):
            partner = token_sequence[pos + 1] if pos + 1 < len(token_sequence) else None
            partner_anns = by_token.get(partner[1], []) if partner else []
            if not partner or "previous" not in _directions(partner_anns):
                issues.append(
                    Issue(
                        "error",
                        file_path,
                        first.line_no,
                        token_id,
                        first.surface,
                        first.analysis,
                        "MERGE WITH THE NEXT has no matching MERGE WITH THE PREVIOUS "
                        "on the following token",
                    )
                )
                continue
            own_analyses = {normalize_surface(a.analysis) for a in anns}
            partner_analyses = {normalize_surface(a.analysis) for a in partner_anns}
            if own_analyses != partner_analyses:
                issues.append(
                    Issue(
                        "error",
                        file_path,
                        first.line_no,
                        token_id,
                        first.surface,
                        first.analysis,
                        "MERGE pair carries different analyses: "
                        f"{sorted(own_analyses)} vs {sorted(partner_analyses)}",
                    )
                )
                continue
            combined = strip_missing(first.surface) + strip_missing(partner[2])
            if "x" in combined.lower():
                continue
            expected = _expected_merge_surface(first.surface, partner[2])
            for ann in anns:
                reconstructed = normalize_surface(reconstruct_surface_from_analysis(ann.analysis))
                if reconstructed != expected:
                    issues.append(
                        Issue(
                            "error",
                            file_path,
                            ann.line_no,
                            token_id,
                            ann.surface,
                            ann.analysis,
                            "Merged analysis does not reconstruct to combined surface "
                            f"(reconstructs as: {reconstructed}, expected: {expected})",
                        )
                    )
        elif "previous" in _directions(anns):
            prev = token_sequence[pos - 1] if pos > 0 else None
            prev_anns = by_token.get(prev[1], []) if prev else []
            if not prev or "next" not in _directions(prev_anns):
                issues.append(
                    Issue(
                        "error",
                        file_path,
                        first.line_no,
                        token_id,
                        first.surface,
                        first.analysis,
                        "MERGE WITH THE PREVIOUS has no matching MERGE WITH THE NEXT "
                        "on the preceding token",
                    )
                )
    return issues


def lint_file(
    path: Path,
    dulat_forms: Dict[str, List[DulatEntry]],
    entry_meta,
    lemma_map: Dict[str, List[DulatEntry]],
    entry_stems: Dict[int, set],
    entry_gender: Dict[int, str],
    udb_words,
    baseline: Optional[Path],
    input_format: str = "auto",
    db_checks: bool = True,
    generic_override_lexemes: Optional[set[str]] = None,
    onomastic_override_pos: Optional[Dict[Tuple[str, str], set[str]]] = None,
    generic_override_analyses: Optional[Dict[str, set[str]]] = None,
    skipped_words: Iterable[str] = (),
):
    """Check one file. Rows of `skipped_words` are not Ugaritic, so its rules do not apply to them."""
    issues: List[Issue] = []
    generic_override_lexemes = generic_override_lexemes or set()
    onomastic_override_pos = onomastic_override_pos or {}
    generic_override_analyses = generic_override_analyses or {}

    skipped_words = set(skipped_words)
    lines = [
        "" if raw.split("\t", 1)[0] in skipped_words else raw
        for raw in path.read_text(encoding="utf-8").splitlines()
    ]
    is_out_tsv_file = path.parent.name == "out"
    has_reviewed_sign_span_column = file_has_reviewed_sign_span_column(path, lines)

    invalid_reviewed_lines: set[int] = set()
    if has_reviewed_sign_span_column:
        for line_no, raw in enumerate(lines, 1):
            if not raw.strip() or is_cuc_separator_line(raw):
                continue
            parts = raw.split("\t")
            if is_labeled_tsv_header_row(parts):
                continue
            error = reviewed_record_error(parts)
            if error:
                invalid_reviewed_lines.add(line_no)
                issues.append(Issue(
                    "error", str(path), line_no, parts[0],
                    parts[1] if len(parts) > 1 else "", "", error,
                ))

    # Baseline map for CUC comparison
    baseline_map = {}
    if baseline and baseline.exists():
        for line in baseline.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            parts = line.split("\t")
            if len(parts) >= 2:
                baseline_map[parts[0]] = parts[1]

    if is_out_tsv_file:
        first_non_empty_line = None
        for line_no, raw in enumerate(lines, 1):
            if raw.strip():
                first_non_empty_line = (line_no, raw)
                break
        if first_non_empty_line is None or not is_out_tsv_header_row(
            first_non_empty_line[1].split("\t")
        ):
            line_no = first_non_empty_line[0] if first_non_empty_line else 1
            issues.append(
                Issue(
                    "error",
                    str(path),
                    line_no,
                    "",
                    "",
                    "",
                    "Missing or invalid TSV header row in out/*.tsv",
                )
            )

    data_parts_by_line: Dict[int, List[str]] = {}
    data_line_numbers: List[int] = []
    for line_no, raw in enumerate(lines, 1):
        if line_no in invalid_reviewed_lines or not raw.strip() or is_cuc_separator_line(raw):
            continue
        core = raw
        if not is_out_tsv_file:
            core, _comment = split_inline_comment(raw)
        parts = core.split("\t")
        if is_out_tsv_header_row(parts):
            continue
        if (not is_out_tsv_file) and is_labeled_tsv_header_row(parts):
            continue
        parts = drop_reviewed_sign_span_column(parts, has_reviewed_sign_span_column)
        if len(parts) >= 3:
            data_parts_by_line[line_no] = parts
            data_line_numbers.append(line_no)

    prev_data_line: Dict[int, Optional[int]] = {}
    next_data_line: Dict[int, Optional[int]] = {}
    for idx, line_no in enumerate(data_line_numbers):
        prev_data_line[line_no] = data_line_numbers[idx - 1] if idx > 0 else None
        next_data_line[line_no] = (
            data_line_numbers[idx + 1] if idx + 1 < len(data_line_numbers) else None
        )

    prev_id = None

    # For parsing consistency (by surface form)
    surface_to_analyses: Dict[str, set] = {}
    surface_to_ids: Dict[str, set] = {}
    lemma_to_stems: Dict[str, set] = {}
    lemma_stem_ids: Dict[Tuple[str, str], set] = {}
    lemma_stem_lines: Dict[Tuple[str, str], set] = {}
    seen_pairs: List[Tuple[str, Tuple[str, str]]] = []
    token_rows: List[Dict[str, str]] = []
    seen_unwrapped_row_payloads: Dict[Tuple[str, str, str, str, str, str], int] = {}
    seen_unwrapped_semantic_payloads: Dict[Tuple[str, str, str, str, str], Tuple[int, str]] = {}
    entry_index: Dict[Tuple[str, str], set] = {}
    entry_gender_index: Dict[Tuple[str, str], set] = {}
    entry_morph_index: Dict[int, set] = {}
    for entries in dulat_forms.values():
        for item in entries:
            morph = (item.morph or "").strip().lower()
            if morph:
                entry_morph_index.setdefault(item.entry_id, set()).add(morph)
    for _entry_id, (lemma, hom, pos, _gloss) in entry_meta.items():
        if not lemma:
            continue
        key = (normalize_surface(lemma), hom or "")
        entry_index.setdefault(key, set()).add(pos or "")
    for _entry_id, (lemma, hom, _pos, _gloss) in entry_meta.items():
        if not lemma:
            continue
        g = (entry_gender.get(_entry_id) or "").strip().lower()
        if g not in {"m.", "f."}:
            continue
        key = (normalize_surface(lemma), hom or "")
        entry_gender_index.setdefault(key, set()).add(g)
    entry_plurale_tantum_m: Dict[int, bool] = {}
    for _entry_id, (lemma, _hom, pos_raw, _gloss) in entry_meta.items():
        lemma_letters = _DECLARED_LEMMA_LETTER_RE.sub(
            "", normalize_surface((lemma or "").strip())
        ).lower()
        key = (normalize_surface((lemma or "").strip()), (_hom or "").strip())
        pos_low = (pos_raw or "").strip().lower()
        if not lemma_letters.endswith("m"):
            continue
        if key in PLURALE_TANTUM_M_EXCLUDED_KEYS:
            continue
        if not pos_low.startswith("n.") or "num" in pos_low:
            continue
        morph_values = entry_morph_index.get(_entry_id, set())
        non_suffix_morphs = [morph for morph in morph_values if "suff" not in morph]
        if not non_suffix_morphs:
            continue
        if any(morphology_is_explicit_singular(morph) for morph in morph_values):
            continue
        if not any(
            morphology_is_plural_or_dual(morph) and not morphology_is_construct_state(morph)
            for morph in non_suffix_morphs
        ):
            continue
        if all(morphology_is_plural_or_dual(morph) for morph in non_suffix_morphs):
            entry_plurale_tantum_m[_entry_id] = True

    current_separator_ref = ""
    reviewed_context_by_line: Dict[int, Tuple[str, List[str]]] = {}
    merge_annotations: List[MergeAnnotation] = []
    data_token_sequence: List[Tuple[int, str, str]] = []
    for i, raw in enumerate(lines, 1):
        if i in invalid_reviewed_lines or not raw.strip():
            continue
        if is_cuc_separator_line(raw):
            section_ref = extract_separator_ref(raw)
            if section_ref:
                current_separator_ref = section_ref
            continue
        comment = ""
        core = raw
        if not is_out_tsv_file:
            core, comment = split_inline_comment(raw)
        parts = core.split("\t")
        if is_out_tsv_header_row(parts):
            continue
        if (not is_out_tsv_file) and is_labeled_tsv_header_row(parts):
            continue
        reviewed_sign_span = (
            parts[2]
            if has_reviewed_sign_span_column
            and len(parts) >= 3
            and (parts[0] or "").strip().isdigit()
            else ""
        )
        parts = drop_reviewed_sign_span_column(parts, has_reviewed_sign_span_column)

        if has_reviewed_sign_span_column:
            reviewed_context_by_line[i] = (current_separator_ref, parts)

        if is_out_tsv_file and len(parts) != 7:
            issues.append(
                Issue(
                    "error",
                    str(path),
                    i,
                    parts[0] if parts else "",
                    parts[1] if len(parts) > 1 else "",
                    parts[2] if len(parts) > 2 else "",
                    f"Expected exactly 7 columns in out/*.tsv row, got {len(parts)}",
                )
            )

        if (
            len(parts) >= 6
            and (parts[0] or "").strip().isdigit()
            and (is_numeric_surface(parts[1]) or (parts[4] or "").strip() == NUMERIC_POS)
        ):
            # A token written in figures is not a Ugaritic word: check its one
            # fixed shape, keep the token order bookkeeping, and skip every
            # lexical check.
            line_id, surface, analysis = parts[0], parts[1], parts[2]
            problem = numeric_row_error(surface, analysis, parts[3], parts[4], parts[5])
            if problem:
                issues.append(Issue("error", str(path), i, line_id, surface, analysis, problem))
            token_id = line_id.strip()
            if not data_token_sequence or data_token_sequence[-1][1] != token_id:
                data_token_sequence.append((i, token_id, surface))
            if prev_id is not None and int(token_id) < prev_id:
                issues.append(Issue(
                    "warning", str(path), i, line_id, surface, analysis,
                    "Line numbers not increasing",
                ))
            prev_id = int(token_id)
            note_text = "\t".join(parts[6:]).strip() if len(parts) > 6 else ""
            annotation_text = " ".join(x for x in (note_text, comment) if x).strip()
            for problem in comment_marker_problems(annotation_text):
                issues.append(Issue("error", str(path), i, line_id, surface, analysis, problem))
            continue

        if len(parts) >= 5 and rejected_messenger_participle(
            current_separator_ref, parts[1], parts[2], parts[4]
        ):
            issues.append(Issue(
                "warning", str(path), i, parts[0], parts[1], parts[2],
                YTB_PARTICIPLE_WARNING,
            ))

        if len(parts) < 3:
            issues.append(
                Issue(
                    "error",
                    str(path),
                    i,
                    parts[0] if parts else "",
                    "",
                    "",
                    "Missing tabs / columns",
                )
            )
            continue

        line_id, surface, analysis = parts[0], parts[1], parts[2]
        in_cuc_dir = "cuc_tablets_tsv" in str(path)
        is_raw_cuc_row = False
        if input_format == "cuc_tablets_tsv":
            is_raw_cuc_row = is_cuc_placeholder_row(parts)
        elif input_format == "auto":
            is_raw_cuc_row = is_cuc_placeholder_row(parts) and (
                in_cuc_dir or path.suffix.lower() == ".tsv"
            )
        is_labeled_parsed_row = (len(parts) >= 6) and not is_raw_cuc_row

        if is_labeled_parsed_row and not (analysis or "").strip():
            issues.append(
                Issue(
                    "error",
                    str(path),
                    i,
                    line_id,
                    surface,
                    analysis,
                    "Empty morphological parsing cell; use '?' for unresolved tokens",
                )
            )
        if is_labeled_parsed_row and "," in (analysis or ""):
            issues.append(
                Issue(
                    "error",
                    str(path),
                    i,
                    line_id,
                    surface,
                    analysis,
                    "Comma-packed analysis variants are not allowed; "
                    "split each option into its own row",
                )
            )
        if is_labeled_parsed_row and has_semicolon_packed_variants(parts):
            issues.append(
                Issue(
                    "error",
                    str(path),
                    i,
                    line_id,
                    surface,
                    analysis,
                    "Semicolon-packed variants are not allowed in out/*.tsv; split each option into its own row",
                )
            )
        if is_labeled_parsed_row:
            payload_key = (
                line_id.strip(),
                surface.strip(),
                (parts[2] or "").strip(),
                (parts[3] or "").strip(),
                (parts[4] or "").strip(),
                (parts[5] or "").strip(),
            )
            first_seen_line = seen_unwrapped_row_payloads.get(payload_key)
            if first_seen_line is not None:
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        analysis,
                        "Duplicate unwrapped row payload (same id, surface, and col3-col6); "
                        f"first seen on line {first_seen_line}",
                    )
                )
            else:
                seen_unwrapped_row_payloads[payload_key] = i
            semantic_key = (
                line_id.strip(),
                surface.strip(),
                (parts[3] or "").strip(),
                (parts[4] or "").strip(),
                (parts[5] or "").strip(),
            )
            first_seen_semantic = seen_unwrapped_semantic_payloads.get(semantic_key)
            current_analysis = (parts[2] or "").strip()
            if first_seen_semantic is not None:
                first_line, first_analysis = first_seen_semantic
                if (
                    first_analysis != current_analysis
                    and not analyses_differ_only_by_clitic_payload(first_analysis, current_analysis)
                ):
                    is_generic_override = variant_uses_generic_override_lexeme(
                        surface=surface,
                        analysis_variant=current_analysis,
                        dulat_variant=parts[3] if len(parts) >= 4 else "",
                        generic_override_lexemes=generic_override_lexemes,
                        extra_tokens=[first_analysis],
                    ) and analysis_is_standalone_clitic_or_suffix(current_analysis)
                    issues.append(
                        Issue(
                            "info" if is_generic_override else "error",
                            str(path),
                            i,
                            line_id,
                            surface,
                            analysis,
                            "Duplicate feature bundle with different analysis "
                            "(same id, surface, and col4-col6); "
                            f"first seen on line {first_line}",
                        )
                    )
            else:
                seen_unwrapped_semantic_payloads[semantic_key] = (i, current_analysis)

        analysis_variants = [analysis.strip()] if analysis.strip() else [analysis]
        declared_head: Optional[str] = None
        declared_hom: Optional[str] = None
        dulat_variants: List[str] = []
        pos_variants: List[str] = []
        gloss_variants: List[str] = []
        # For clitic ambiguity resolution: map declared col4 token -> selected col5 POS
        selected_pos_by_declared: Dict[Tuple[str, str], str] = {}
        unresolved_declared_variant_indexes = set()
        # A reviewed analysis can have a POS and gloss without a DULAT entry.
        no_dulat_reference = has_reviewed_sign_span_column and len(parts) >= 6 and not parts[3].strip()

        # Structured 6-column format:
        # 1=id, 2=surface, 3=analysis variants, 4=DULAT entries, 5=POS tags, 6=glosses
        if len(parts) >= 6:
            analysis_variants = split_semicolon_field(parts[2]) or (
                [parts[2].strip()] if parts[2].strip() else []
            )
            dulat_variants = split_semicolon_field(parts[3])
            pos_variants = split_semicolon_field(parts[4])
            gloss_variants = split_semicolon_field(parts[5])

            has_core_letters = has_letters(strip_missing(surface).strip()) or any(
                has_letters(strip_missing(v)) for v in analysis_variants if v
            )

            prev_parts = data_parts_by_line.get(prev_data_line.get(i) or -1)
            next_parts = data_parts_by_line.get(next_data_line.get(i) or -1)
            prev_surface = prev_parts[1] if prev_parts and len(prev_parts) > 1 else ""
            prev_pos_field = prev_parts[4] if prev_parts and len(prev_parts) > 4 else ""
            next_pos_field = next_parts[4] if next_parts and len(next_parts) > 4 else ""

            if row_has_ambiguous_l_in_offering_sequence(
                surface=surface,
                analysis_field=parts[2],
                pos_field=parts[4],
                prev_surface=prev_surface,
                prev_pos=prev_pos_field,
                next_pos=next_pos_field,
            ):
                issues.append(
                    Issue(
                        "warning",
                        str(path),
                        i,
                        line_id,
                        surface,
                        analysis,
                        "In offering-list sequences, parse 'l' as l(I) preposition",
                    )
                )

            if row_has_baal_labourer_outside_ktu4(
                file_path=str(path),
                surface=surface,
                analysis_field=parts[2],
                dulat_field=parts[3],
                pos_field=parts[4],
                gloss_field=parts[5],
            ):
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        analysis,
                        "Outside KTU 4.*, remove bʕl(I) 'labourer' and keep bʕl (II) /b-ʕ-l/ readings",
                    )
                )

            if row_has_baal_verbal_missing_slash(
                analysis_field=parts[2],
                dulat_field=parts[3],
            ):
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        analysis,
                        "For /b-ʕ-l/ verbal readings, use canonical analysis with `[/` (e.g., bˤl[/)",
                    )
                )

            if row_has_mixed_baal_dn_labourer_reading(
                surface=surface,
                analysis_field=parts[2],
                dulat_field=parts[3],
                pos_field=parts[4],
                gloss_field=parts[5],
            ):
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        analysis,
                        "bˤlm must not mix Baʿlu(DN) with labourer plural; use noun plural bˤl(II)/m",
                    )
                )

            if analysis_variants:
                analysis = analysis_variants[0]

            if (
                analysis_variants
                and dulat_variants
                and len(dulat_variants) != len(analysis_variants)
            ):
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        analysis,
                        "Column 4 count must match analysis variant count",
                        field="dulat",
                    )
                )
            if analysis_variants and pos_variants and len(pos_variants) != len(analysis_variants):
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        analysis,
                        "Column 5 count must match analysis variant count",
                        field="pos",
                    )
                )
            if (
                analysis_variants
                and gloss_variants
                and len(gloss_variants) != len(analysis_variants)
            ):
                issues.append(
                    Issue(
                        "warning",
                        str(path),
                        i,
                        line_id,
                        surface,
                        analysis,
                        "Column 6 count should match analysis variant count",
                        field="gloss",
                    )
                )

            # Validate declared DULAT entries and POS tags in structured columns.
            if has_core_letters:
                for vi, a_var in enumerate(analysis_variants):
                    d_field = dulat_variants[vi] if vi < len(dulat_variants) else ""
                    p_field = pos_variants[vi] if vi < len(pos_variants) else ""
                    g_field = gloss_variants[vi] if vi < len(gloss_variants) else ""
                    d_tokens = split_csv_field(d_field)
                    # POS structure:
                    #   ';' variant groups, ',' morphemes, '/' POS options.
                    p_tokens = split_csv_field(p_field)
                    # Gloss fields frequently contain commas as punctuation for a
                    # single lexeme gloss (e.g., "earth, ground"). Only treat
                    # commas as token separators when multiple DULAT tokens are
                    # declared for the variant.
                    if len(d_tokens) <= 1:
                        g_tokens = [g_field.strip()] if g_field.strip() else []
                    else:
                        # Prefer right-splitting so commas inside the main gloss
                        # do not inflate token count for clitic/enclitic tails.
                        g_tokens = [
                            p.strip() for p in g_field.rsplit(",", len(d_tokens) - 1) if p.strip()
                        ]

                    if not d_tokens and not no_dulat_reference:
                        is_generic_override = variant_uses_generic_override_lexeme(
                            surface=surface,
                            analysis_variant=a_var,
                            dulat_variant=d_field,
                            generic_override_lexemes=generic_override_lexemes,
                        ) and analysis_is_standalone_clitic_or_suffix(a_var)
                        issues.append(
                            Issue(
                                "info" if is_generic_override else "error",
                                str(path),
                                i,
                                line_id,
                                surface,
                                a_var,
                                "Missing DULAT entry token(s) in column 4",
                                field="dulat",
                            )
                        )
                        continue
                    unresolved_analysis = is_unresolved_placeholder(a_var)
                    unresolved_declared = bool(d_tokens) and all(is_unresolved_placeholder(x) for x in d_tokens)
                    if unresolved_analysis:
                        if d_tokens and not unresolved_declared:
                            issues.append(
                                Issue(
                                    "warning",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    a_var,
                                    "Morphology placeholder '?' should use unresolved DULAT placeholder '?' in column 4",
                                )
                            )
                        if p_tokens and any(not is_unresolved_placeholder(x) for x in p_tokens):
                            issues.append(
                                Issue(
                                    "warning",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    a_var,
                                    "Unresolved morphology placeholder '?' should use '?' or empty POS",
                                )
                            )
                        if g_tokens and any(not is_unresolved_placeholder(x) for x in g_tokens):
                            issues.append(
                                Issue(
                                    "warning",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    a_var,
                                    "Unresolved morphology placeholder '?' should use '?' or empty gloss",
                                )
                            )
                        if unresolved_declared:
                            unresolved_declared_variant_indexes.add(vi)
                        continue
                    if unresolved_declared:
                        unresolved_declared_variant_indexes.add(vi)
                        # Explicit unresolved placeholder variant.
                        issues.append(
                            Issue(
                                "warning",
                                str(path),
                                i,
                                line_id,
                                surface,
                                a_var,
                                "Unresolved DULAT placeholder '?' should also use '?' in morphology (column 3)",
                            )
                        )
                        if p_tokens and any(not is_unresolved_placeholder(x) for x in p_tokens):
                            issues.append(
                                Issue(
                                    "warning",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    a_var,
                                    "Unresolved DULAT placeholder '?' should use '?' or empty POS",
                                )
                            )
                        if g_tokens and any(not is_unresolved_placeholder(x) for x in g_tokens):
                            issues.append(
                                Issue(
                                    "warning",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    a_var,
                                    "Unresolved DULAT placeholder '?' should use '?' or empty gloss",
                                )
                            )
                        continue
                    missing_pos_markers = missing_required_verb_stem_markers(a_var, p_field)
                    if missing_pos_markers:
                        issues.append(
                            Issue(
                                "error",
                                str(path),
                                i,
                                line_id,
                                surface,
                                a_var,
                                "Verb stem marker(s) required by POS but missing in analysis: "
                                + ", ".join(missing_pos_markers),
                            )
                        )
                    if missing_required_n_assimilation_marker(a_var, p_field):
                        issues.append(
                            Issue(
                                "error",
                                str(path),
                                i,
                                line_id,
                                surface,
                                a_var,
                                "Prefixed N-stem forms should encode assimilated nun as '(]n]' (or ']n]' when visible)",
                            )
                        )
                    for feature_message in inferable_feature_issues(
                        a_var,
                        p_field,
                        surface=surface,
                        dulat=d_field,
                    ):
                        issues.append(
                            Issue(
                                "error",
                                str(path),
                                i,
                                line_id,
                                surface,
                                a_var,
                                feature_message,
                            )
                        )
                    if d_tokens and len(p_tokens) > len(d_tokens):
                        issues.append(
                            Issue(
                                "error",
                                str(path),
                                i,
                                line_id,
                                surface,
                                a_var,
                                "POS tokens must map to existing DULAT tokens in column 4",
                                field="pos",
                            )
                        )
                    if d_tokens and len(g_tokens) > len(d_tokens):
                        issues.append(
                            Issue(
                                "error",
                                str(path),
                                i,
                                line_id,
                                surface,
                                a_var,
                                "Gloss tokens must map to existing DULAT tokens in column 4",
                                field="gloss",
                            )
                        )

                    for di, dtok in enumerate(d_tokens):
                        lemma_tok, hom_tok = parse_declared_dulat_token(dtok)
                        if not lemma_tok:
                            issues.append(
                                Issue(
                                    "error",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    a_var,
                                    "Empty DULAT token in column 4",
                                    field="dulat",
                                )
                            )
                            continue

                        if di < len(p_tokens):
                            pos_tok = p_tokens[di].strip()
                            if is_known_slash_pos_label(pos_tok):
                                suggested = normalize_pos_label(pos_tok)
                                issues.append(
                                    Issue(
                                        "warning",
                                        str(path),
                                        i,
                                        line_id,
                                        surface,
                                        a_var,
                                        f"Replace '/' with 'or' in POS label: '{pos_tok}' -> '{suggested}'",
                                    )
                                )

                        if not db_checks:
                            continue

                        key = (normalize_surface(lemma_tok), hom_tok or "")
                        pos_matches = set(entry_index.get(key, set()))
                        gender_matches = set(entry_gender_index.get(key, set()))
                        onomastic_pos_matches = set(onomastic_override_pos.get(key, set()))
                        # Fallback: if homonym omitted in col4 token, allow any homonym with same lemma.
                        if not pos_matches and not hom_tok:
                            for (k_lemma, _k_hom), pos_set in entry_index.items():
                                if k_lemma == normalize_surface(lemma_tok):
                                    pos_matches.update(pos_set)
                        if not onomastic_pos_matches and not hom_tok:
                            for (k_lemma, _k_hom), pos_set in onomastic_override_pos.items():
                                if k_lemma == normalize_surface(lemma_tok):
                                    onomastic_pos_matches.update(pos_set)
                        if not gender_matches and not hom_tok:
                            for (k_lemma, _k_hom), g_set in entry_gender_index.items():
                                if k_lemma == normalize_surface(lemma_tok):
                                    gender_matches.update(g_set)
                        pos_matches.update(onomastic_pos_matches)
                        if not pos_matches:
                            issues.append(
                                Issue(
                                    "error",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    a_var,
                                    f"Unknown DULAT token in column 4: {dtok}",
                                    field="dulat",
                                )
                            )
                            continue

                        if di < len(p_tokens):
                            pos_tok = p_tokens[di].strip()
                            allowed = set()
                            for pos_raw in pos_matches:
                                for opt in entry_pos_options(pos_raw):
                                    allowed.add(normalize_pos_option_for_validation(opt))
                                    for sub_opt in split_pos_options(opt):
                                        allowed.add(normalize_pos_option_for_validation(sub_opt))
                            pos_tok_opts = split_pos_options(pos_tok) if pos_tok else []
                            for opt in pos_tok_opts:
                                if opt and allowed and not pos_option_matches_allowed(opt, allowed):
                                    allowed_list = ", ".join(sorted(allowed))
                                    is_generic_override = variant_uses_generic_override_lexeme(
                                        surface=surface,
                                        analysis_variant=a_var,
                                        dulat_variant=d_field,
                                        generic_override_lexemes=generic_override_lexemes,
                                        extra_tokens=[dtok],
                                    )
                                    issues.append(
                                        Issue(
                                            "info" if is_generic_override else "error",
                                            str(path),
                                            i,
                                            line_id,
                                            surface,
                                            a_var,
                                            f"POS token '{opt}' not allowed for {dtok}; choose one of: {allowed_list}",
                                        )
                                    )

                            noun_like_token = any(
                                re.search(r"\bn(?:\.|\b)", (opt or "").lower())
                                for opt in pos_tok_opts
                            )
                            adj_like_token = any(
                                "adj." in (opt or "").lower() for opt in pos_tok_opts
                            )
                            noun_gender = extract_noun_gender_from_pos(pos_tok)
                            adj_gender = extract_adj_gender_from_pos(pos_tok)
                            if noun_like_token and len(gender_matches) == 1:
                                expected_gender = next(iter(gender_matches))
                                if noun_gender is None:
                                    issues.append(
                                        Issue(
                                            "warning",
                                            str(path),
                                            i,
                                            line_id,
                                            surface,
                                            a_var,
                                            f"Noun POS should include DULAT gender marker for {dtok}: n. {expected_gender}",
                                        )
                                    )
                                elif noun_gender != expected_gender:
                                    feminine_surface_override = (
                                        expected_gender == "m."
                                        and noun_gender == "f."
                                        and surface_form_has_feminine_morph(
                                            dulat_forms=dulat_forms,
                                            surface=strip_missing(surface).strip(),
                                            lemma_tok=lemma_tok,
                                            hom_tok=hom_tok,
                                        )
                                    )
                                    if not feminine_surface_override:
                                        issues.append(
                                            Issue(
                                                "error",
                                                str(path),
                                                i,
                                                line_id,
                                                surface,
                                                a_var,
                                                f"Noun POS gender mismatch for {dtok}: expected n. {expected_gender}, got n. {noun_gender}",
                                            )
                                        )
                            if adj_like_token and len(gender_matches) == 1:
                                expected_gender = next(iter(gender_matches))
                                if adj_gender is None:
                                    issues.append(
                                        Issue(
                                            "warning",
                                            str(path),
                                            i,
                                            line_id,
                                            surface,
                                            a_var,
                                            f"Adjective POS should include DULAT gender marker for {dtok}: adj. {expected_gender}",
                                        )
                                    )
                                elif adj_gender != expected_gender:
                                    feminine_surface_override = (
                                        expected_gender == "m."
                                        and adj_gender == "f."
                                        and surface_form_has_feminine_morph(
                                            dulat_forms=dulat_forms,
                                            surface=strip_missing(surface).strip(),
                                            lemma_tok=lemma_tok,
                                            hom_tok=hom_tok,
                                        )
                                    )
                                    if not feminine_surface_override:
                                        issues.append(
                                            Issue(
                                                "error",
                                                str(path),
                                                i,
                                                line_id,
                                                surface,
                                                a_var,
                                                f"Adjective POS gender mismatch for {dtok}: expected adj. {expected_gender}, got adj. {adj_gender}",
                                            )
                                        )
                            selected_pos_by_declared[
                                (normalize_surface(lemma_tok), hom_tok or "")
                            ] = pos_tok

            if analysis_variants and dulat_variants:
                first_d = split_csv_field(dulat_variants[0])
                if first_d and not all(is_unresolved_placeholder(x) for x in first_d):
                    declared_head, declared_hom = parse_declared_dulat_token(first_d[0])
        seen_pairs.append((line_id, (surface, analysis)))

        # Check numbering order
        try:
            num_id = int(line_id)
            if prev_id is not None and num_id < prev_id:
                issues.append(
                    Issue(
                        "warning",
                        str(path),
                        i,
                        line_id,
                        surface,
                        analysis,
                        "Line numbers not increasing",
                    )
                )
            prev_id = num_id
        except ValueError:
            issues.append(
                Issue(
                    "warning",
                    str(path),
                    i,
                    line_id,
                    surface,
                    analysis,
                    "Non-numeric line id",
                )
            )

        # Compare with baseline (CUC)
        if baseline_map:
            if line_id not in baseline_map:
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        analysis,
                        "Line id missing in baseline",
                    )
                )
            else:
                base_surface = baseline_map[line_id]
                if normalize_surface(base_surface) != normalize_surface(surface):
                    issues.append(
                        Issue(
                            "error",
                            str(path),
                            i,
                            line_id,
                            surface,
                            analysis,
                            "Surface differs from baseline",
                        )
                    )
                else:
                    # Detect missing ʿ/ʕ → ˤ normalization
                    if any(ch in base_surface for ch in ("ʿ", "ʕ")) and any(
                        ch in surface for ch in ("ʿ", "ʕ")
                    ):
                        issues.append(
                            Issue(
                                "warning",
                                str(path),
                                i,
                                line_id,
                                surface,
                                analysis,
                                "Surface not normalized: ʿ/ʕ should be ˤ",
                            )
                        )

        # Raw cuc_tablets_tsv rows are source tokens, not morphology parses.
        # Keep only structural checks (above) and skip morphology-specific lint.
        if is_raw_cuc_row:
            continue

        token_rows.append(
            {
                "line_no": str(i),
                "line_id": line_id,
                "surface": surface,
                "section_ref": current_separator_ref,
                "analysis_field": parts[2] if len(parts) >= 3 else analysis,
                "dulat_field": parts[3] if len(parts) >= 4 else "",
                "pos_field": parts[4] if len(parts) >= 5 else "",
                "gloss_field": parts[5] if len(parts) >= 6 else "",
            }
        )

        # Unicode constraints in columns 2-3
        for bad in ("ʕ", "ʿ", "ả", "ỉ", "ủ"):
            if bad in surface or bad in analysis:
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        analysis,
                        f"Disallowed character in columns 2-3: {bad}",
                    )
                )
                break
        # ʔ is allowed only as a reconstructed radical after '(' in column 3; never in column 2
        if "ʔ" in surface:
            issues.append(
                Issue(
                    "error",
                    str(path),
                    i,
                    line_id,
                    surface,
                    analysis,
                    "Disallowed character in column 2: ʔ",
                )
            )
        elif "ʔ" in analysis and "(ʔ" not in analysis:
            issues.append(
                Issue(
                    "error",
                    str(path),
                    i,
                    line_id,
                    surface,
                    analysis,
                    "ʔ must be preceded by '(' in column 3",
                )
            )

        # Check ( precedes & only when they are part of the same substitution sequence
        if "(" in analysis and "&" in analysis:
            if re.search(r"&[^A-Za-zˤʔḫṣṯẓġḏḥṭš]*\(", analysis):
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        analysis,
                        "'&' appears before '('",
                    )
                )
        variant_texts = analysis_variants or ([analysis.strip()] if analysis.strip() else [])
        if not variant_texts:
            variant_texts = [analysis]
        for vi, a_var in enumerate(variant_texts):
            a_txt = (a_var or "").strip()
            if not a_txt:
                continue
            d_field = dulat_variants[vi] if vi < len(dulat_variants) else ""
            p_field = (
                pos_variants[vi]
                if vi < len(pos_variants)
                else (pos_variants[0] if pos_variants else "")
            )
            pos_opts = split_pos_options(p_field) if p_field else []
            has_infinitive_pos = any(pos_option_is_verb_infinitive(opt) for opt in pos_opts)
            has_participle_pos = any(pos_option_is_verb_participle(opt) for opt in pos_opts)
            if has_infinitive_pos and not has_participle_pos:
                if not (a_txt.startswith("!!") and "[/" in a_txt):
                    issues.append(
                        Issue(
                            "warning",
                            str(path),
                            i,
                            line_id,
                            surface,
                            a_txt,
                            "Infinitive should use `!!...[/` analysis encoding",
                        )
                    )
                elif analysis_has_finite_preformative(a_txt):
                    issues.append(
                        Issue(
                            "warning",
                            str(path),
                            i,
                            line_id,
                            surface,
                            a_txt,
                            "Non-finite verb analysis should not retain finite preformative markers",
                        )
                    )
            if has_participle_pos and not has_infinitive_pos:
                if a_txt.startswith("!!"):
                    issues.append(
                        Issue(
                            "warning",
                            str(path),
                            i,
                            line_id,
                            surface,
                            a_txt,
                            "Participles should not use infinitive marker `!!`",
                        )
                    )
                elif analysis_has_finite_preformative(a_txt):
                    issues.append(
                        Issue(
                            "warning",
                            str(path),
                            i,
                            line_id,
                            surface,
                            a_txt,
                            "Non-finite verb analysis should not retain finite preformative markers",
                        )
                    )
            if "~+" in a_txt:
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        a_txt,
                        "Enclitic marker '~' must not be followed by '+' (use '~n'/'~y')",
                    )
                )
            if analysis_has_invalid_n_assimilation_order(a_txt):
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        a_txt,
                        "Invalid N-stem marker order `](n]`; use `(]n]` (reconstructed) or `]n]` (visible)",
                    )
                )
            if analysis_has_n_assimilation_marker_without_n_stem(a_txt, p_field):
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        a_txt,
                        "Markers `(]n]`/`]n]` are only valid in N-stem verb analyses",
                    )
                )
            iii_case = iii_aleph_case_mismatch(a_txt, p_field)
            if iii_case is not None:
                expected_case, stated_cases = iii_case
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        a_txt,
                        (
                            "III-ʔ case-ending aleph encodes {exp} but analysis states "
                            "{got}; align the case or the realized vowel".format(
                                exp=expected_case, got=stated_cases
                            )
                        ),
                    )
                )
            if analysis_missing_pass_marker(a_txt, p_field):
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        a_txt,
                        "Passive-stem POS requires the `:pass` marker in the encoding",
                    )
                )
            if deverbal_marker_on_nonverbal_pos(a_txt, p_field):
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        a_txt,
                        "Deverbal `[/` is only valid on a verbal POS; encode a noun with `/` on its noun lemma",
                    )
                )
            if analysis_has_homonym_marked_n_clitic(a_txt):
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        a_txt,
                        "Do not use homonym numerals on suffix/enclitic markers in col3; use canonical +x/~x/[x forms",
                    )
                )
            if variant_has_lexeme_terminal_single_suffix_split(a_txt, d_field):
                issues.append(
                    Issue(
                        "warning",
                        str(path),
                        i,
                        line_id,
                        surface,
                        a_txt,
                        "Lexeme-final n/y should stay in stem; avoid '/+n' or '/+y' split without explicit DULAT suffix token",
                    )
                )
            if variant_has_baad_plus_n(a_txt, d_field):
                issues.append(
                    Issue(
                        "warning",
                        str(path),
                        i,
                        line_id,
                        surface,
                        a_txt,
                        "For bʕd with enclitic n, use '~n' (not '+n')",
                    )
                )
            if variant_has_suffix_payload_linked_dulat(a_txt, d_field):
                issues.append(
                    Issue(
                        "warning",
                        str(path),
                        i,
                        line_id,
                        surface,
                        a_txt,
                        "For clitic-bearing analyses, keep suffix/enclitic in col3 only; do not use ', -x' suffix payload in DULAT col4",
                    )
                )
            is_weak_initial_y_verb = variant_is_weak_initial_y_verb(a_txt, d_field)
            if variant_is_weak_initial_y_prefix_form(a_txt, d_field) and "(y" not in a_txt:
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        a_txt,
                        "For weak-initial /y-.../ prefix forms, mark preformative in !...! and reconstruct hidden initial radical as '(y'",
                    )
                )
            root_radicals = variant_root_radicals(d_field)
            has_prefix_preformative = bool(PREFIXED_VERB_ANALYSIS_INLINE_RE.search(a_txt))
            if (
                root_radicals
                and root_radicals[2] in {"y", "w"}
                and root_radicals[1] != "t"
                and surface.endswith("t")
                and "[" in a_txt
                and "/" not in a_txt
                and not has_prefix_preformative
                and "[t" not in a_txt
                and not is_unresolved_placeholder(a_txt)
            ):
                issues.append(
                    Issue(
                        "warning",
                        str(path),
                        i,
                        line_id,
                        surface,
                        a_txt,
                        "Weak-final finite verb with surface '-t' should encode suffix-conjugation ending as '[t'",
                    )
                )
            allow_weak_y_cluster = is_weak_initial_y_verb and "(y" in a_txt
            if has_unprefixed_reconstructed_sequence(
                a_txt, allow_weak_y_cluster=allow_weak_y_cluster
            ):
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        a_txt,
                        "Each reconstructed letter must be prefixed by '('",
                    )
                )

        # Check ! pairs in analysis
        if analysis.count("!") % 2 != 0:
            issues.append(
                Issue(
                    "error",
                    str(path),
                    i,
                    line_id,
                    surface,
                    analysis,
                    "Unpaired '!' marker",
                )
            )

        note_text = "\t".join(parts[6:]).strip() if len(parts) > 6 else ""
        annotation_text = " ".join(x for x in (note_text, comment) if x).strip()

        merge_direction = merge_direction_from_comment(annotation_text)
        token_id = line_id.strip()
        if token_id.isdigit():
            if not data_token_sequence or data_token_sequence[-1][1] != token_id:
                data_token_sequence.append((i, token_id, surface))
            if merge_direction:
                merge_annotations.append(
                    MergeAnnotation(i, token_id, surface, (analysis or "").strip(), merge_direction)
                )

        # The comment column is published to corpus users. Everything before a
        # '##' reaches them; everything after it is addressed to us and is
        # stripped before release. A single leading '#' is the retired legacy
        # form and would survive into the published text.
        for problem in comment_marker_problems(annotation_text):
            issues.append(Issue("error", str(path), i, line_id, surface, analysis, problem))

        # Comments TODO markers. Structured MERGE annotations are a recognized
        # convention for words split across physical lines, not an uncertainty
        # marker, so they do not count as a 'merge' TODO hit.
        hit_markers = [
            marker
            for marker in todo_markers_in_comment(annotation_text)
            if not (marker == "merge" and merge_direction)
        ]
        if hit_markers:
            issues.append(
                Issue(
                    "warning",
                    str(path),
                    i,
                    line_id,
                    surface,
                    analysis,
                    f"TODO/uncertain marker in comment: {', '.join(hit_markers)}",
                )
            )

        surface_clean = strip_missing(surface).strip()
        analysis_surface = analysis_target_surface(
            surface,
            annotation=annotation_text,
            sign_span=reviewed_sign_span,
        )
        editorial_lookup_surface = (
            analysis_surface if normalize_surface(analysis_surface) != normalize_surface(surface) else None
        )
        lexical_surface_clean = strip_missing(analysis_surface).strip()

        # POS strings must keep the paradigm shape (person digit + gender,
        # no repeated number tokens).
        if is_labeled_parsed_row and len(parts) > 4:
            for pos_variant in split_semicolon_field(parts[4]) or [parts[4]]:
                for pos_slot in split_csv_field(pos_variant) or [pos_variant]:
                    for problem in pos_grammar_problems(pos_slot):
                        issues.append(
                            Issue(
                                "warning",
                                str(path),
                                i,
                                line_id,
                                surface,
                                analysis,
                                f"POS grammar: {problem}",
                                field="pos",
                            )
                        )

        # Pronominal suffixes and enclitics must come from the paradigm
        # inventories (catches plural/enclitic -m mis-marked as '+m').
        for a_var in analysis_variants or [analysis]:
            for marker, segment in invalid_affix_segments(a_var):
                kind = "pronominal suffixes" if marker == "+" else "enclitics"
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        a_var,
                        f"Suffix segment '{segment}' is not in the affix inventory ({kind})",
                    )
                )

        # Column 3 reconstructs the edited linguistic reading: erased and
        # redundant signs are already removed by the sign-level apparatus.
        # Rows annotated as MERGE halves are validated jointly against the
        # concatenated surfaces by validate_merge_pairs instead.
        if lexical_surface_clean and "x" not in lexical_surface_clean.lower() and merge_direction is None:
            expected_letters = "".join(
                ch for ch in lexical_surface_clean if ANALYSIS_SURFACE_LETTER_RE.match(ch)
            )
            expected_norm = normalize_surface(expected_letters)
            if not expected_norm:
                expected_norm = normalize_surface(lexical_surface_clean)
            variant_rows = analysis_variants or [analysis]
            for idx, a_var in enumerate(variant_rows):
                a_txt = (a_var or "").strip()
                if not a_txt:
                    continue
                if is_unresolved_placeholder(a_txt):
                    continue
                reconstructed = normalize_surface(reconstruct_surface_from_analysis(a_txt))
                if reconstructed != expected_norm:
                    is_whitelisted_pair = reconstruction_demotion_applies(
                        surface=surface,
                        analysis_variant=a_txt,
                        generic_override_analyses=generic_override_analyses,
                    )
                    issues.append(
                        Issue(
                            "info" if is_whitelisted_pair else "error",
                            str(path),
                            i,
                            line_id,
                            surface,
                            a_txt,
                            "Analysis does not reconstruct to surface/edited reading "
                            f"(reconstructs as: {reconstructed}, expected: {expected_norm})",
                        )
                    )

        # UDB compare
        if udb_words is not None and surface_clean and surface_clean not in {"ˤ", "ʕ", "ʿ"}:
            udb_key = normalize_udb(surface_clean)
            if udb_key not in udb_words:
                issues.append(
                    Issue(
                        "info",
                        str(path),
                        i,
                        line_id,
                        surface,
                        analysis,
                        "Surface not found in UDB concordance",
                    )
                )

        if db_checks and not no_dulat_reference and not is_structured_multiword_analysis(
            analysis,
            parts[3] if len(parts) >= 4 else "",
        ):
            # Handle clitic splits (e.g., b+h=, hl~m). Base lexeme is checked normally.
            analysis_for_lexeme, clitic_parts = split_analysis_for_lexeme_and_clitics(analysis)
            lexical_surface_lookup = normalize_surface(lexical_surface_clean)
            clitic_surface = normalize_surface(
                "".join(reconstruct_surface_from_analysis(part) for part in clitic_parts)
            )
            if (
                analysis_for_lexeme.strip()
                and clitic_surface
                and lexical_surface_lookup.endswith(clitic_surface)
            ):
                lexical_surface_lookup = lexical_surface_lookup[: -len(clitic_surface)]

            seen_clitics = set()
            for part in clitic_parts:
                part = part.lstrip("~")
                if not part:
                    continue
                if part.startswith(":"):
                    continue
                if ":" in part:
                    # Post-[ finite endings can carry stem labels (e.g., t:n).
                    # These are verbal morphology, not clitic lexeme parts.
                    continue
                if not has_letters(strip_markers_simple(part)):
                    continue
                if part in seen_clitics:
                    continue
                seen_clitics.add(part)
                part_lexeme, _, part_hom = extract_lexeme_from_analysis(part)
                if not part_lexeme:
                    continue
                part_candidates: List[DulatEntry] = []
                if part_lexeme:
                    # In +clitic slots, prefer suffix entries (-x) over free lexemes (x)
                    # when both exist; this avoids false ambiguity for parts like +k, +h.
                    suffix_candidates = lemma_map.get(normalize_surface("-" + part_lexeme), [])
                    if suffix_candidates:
                        part_candidates.extend(suffix_candidates)
                    else:
                        part_candidates.extend(lemma_map.get(normalize_surface(part_lexeme), []))
                    if part_hom:
                        part_candidates = [c for c in part_candidates if c.homonym == part_hom]
                if not part_candidates:
                    part_surface = strip_markers_simple(part)
                    if part_surface:
                        part_candidates.extend(dulat_forms.get(normalize_surface(part_surface), []))
                        if part_hom:
                            part_candidates = [c for c in part_candidates if c.homonym == part_hom]
                if not part_candidates:
                    is_generic_override = variant_uses_generic_override_lexeme(
                        surface=surface,
                        analysis_variant=analysis,
                        dulat_variant=parts[3] if len(parts) >= 4 else "",
                        generic_override_lexemes=generic_override_lexemes,
                        extra_tokens=[part, part_lexeme],
                    )
                    issues.append(
                        Issue(
                            "info" if is_generic_override else "error",
                            str(path),
                            i,
                            line_id,
                            surface,
                            analysis,
                            f"No DULAT entry found for clitic part: {part}",
                        )
                    )
                else:
                    pos_set = {c.pos for c in part_candidates if c.pos}
                    if len(pos_set) > 1:
                        # DULAT ambiguity for clitics is acceptable if column 5
                        # resolves it. Report only when POS selection itself is
                        # ambiguous.
                        selected_pos_tok = ""
                        norm_part = normalize_surface(part_lexeme)
                        cand_keys = [
                            (norm_part, part_hom or ""),
                            (normalize_surface("-" + part_lexeme), part_hom or ""),
                        ]
                        if part_hom:
                            cand_keys.extend(
                                [
                                    (norm_part, ""),
                                    (normalize_surface("-" + part_lexeme), ""),
                                ]
                            )
                        for ck in cand_keys:
                            if ck in selected_pos_by_declared and selected_pos_by_declared[ck]:
                                selected_pos_tok = selected_pos_by_declared[ck]
                                break
                        if selected_pos_tok and pos_token_is_ambiguous(selected_pos_tok):
                            pos_list = ", ".join(sorted(pos_set))
                            issues.append(
                                Issue(
                                    "info",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    f"POS ambiguous in DULAT for clitic part {part}: {pos_list}; POS column token is ambiguous: {selected_pos_tok}",
                                )
                            )

            # DULAT candidates (prefer lexeme from base analysis)
            analysis_for_lexeme = strip_unmarked_missing(analysis_for_lexeme).strip()
            is_verb_global = "[" in analysis
            lexeme, is_verb, lex_hom = extract_lexeme_from_analysis(analysis_for_lexeme)
            if is_verb_global:
                is_verb = True
                if lexeme and lexeme[0] in {"a", "i", "u"}:
                    lexeme = "ʔ" + lexeme[1:]
            is_noun = ("/" in analysis_for_lexeme) and (not is_verb_global)
            is_deverbal = is_verb_global and ("/" in analysis)
            has_sh_stem = "]š]" in analysis
            has_t_stem = "]t]" in analysis
            has_n_stem = "]n]" in analysis
            has_colon_stem = re.search(r":[A-Za-z]+", analysis) is not None
            analysis_has_stem = has_sh_stem or has_t_stem or has_n_stem or has_colon_stem

            base_candidates: List[DulatEntry] = []
            root_candidates: List[DulatEntry] = []
            verb_candidates_for_stem: List[DulatEntry] = []
            if lexeme:
                lex_key = normalize_surface(lexeme)
                base_candidates.extend(lemma_map.get(lex_key, []))
                if is_verb_global:
                    for root_key in verb_root_lookup_keys(lexeme):
                        root_candidates.extend(lemma_map.get(normalize_surface(root_key), []))
                verb_candidates_for_stem = [
                    c for c in (base_candidates + root_candidates) if "vb" in c.pos.lower()
                ]
                if lex_hom:
                    verb_candidates_for_stem = [
                        c for c in verb_candidates_for_stem if c.homonym == lex_hom
                    ]

            lexeme_candidates: List[DulatEntry] = []
            if is_deverbal and lexeme:
                verb_candidates = [
                    c for c in (base_candidates + root_candidates) if "vb" in c.pos.lower()
                ]
                noun_candidates = [c for c in base_candidates if "vb" not in c.pos.lower()]
                if lex_hom:
                    verb_candidates = [c for c in verb_candidates if c.homonym == lex_hom]
                    noun_candidates = [c for c in noun_candidates if c.homonym == lex_hom]
                if verb_candidates and noun_candidates:
                    issues.append(
                        Issue(
                            "warning",
                            str(path),
                            i,
                            line_id,
                            surface,
                            analysis,
                            "Deverbal form matches both verb and noun entries in DULAT",
                        )
                    )
                elif noun_candidates and not verb_candidates:
                    issues.append(
                        Issue(
                            "warning",
                            str(path),
                            i,
                            line_id,
                            surface,
                            analysis,
                            "Deverbal form marked with '[' but only noun entry found in DULAT",
                        )
                    )
                lexeme_candidates = dedupe_entries(verb_candidates + noun_candidates)
            elif base_candidates or root_candidates:
                lexeme_candidates = base_candidates + root_candidates

                # Prefer verb/non-verb candidates based on analysis
                if lexeme_candidates:
                    if is_verb:
                        lexeme_candidates = [c for c in lexeme_candidates if "vb" in c.pos.lower()]
                    elif is_noun:
                        non_vb = [c for c in lexeme_candidates if "vb" not in c.pos.lower()]
                        if non_vb:
                            lexeme_candidates = non_vb
                    else:
                        non_vb = [c for c in lexeme_candidates if "vb" not in c.pos.lower()]
                        if non_vb:
                            lexeme_candidates = non_vb
                    if lex_hom:
                        hom_matched = [c for c in lexeme_candidates if c.homonym == lex_hom]
                        if lexeme_candidates and not hom_matched:
                            attested = sorted({c.homonym or "(none)" for c in lexeme_candidates})
                            issues.append(
                                Issue(
                                    "error",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    f"Declared homonym ({lex_hom}) is not attested in DULAT "
                                    f"for lemma '{lexeme}'; attested: {', '.join(attested)}",
                                )
                            )
                        lexeme_candidates = hom_matched

            analysis_plain = analysis.strip()
            # Surface-only excised tokens (for example "&š") intentionally carry no lexical parse.
            is_surface_only_excised = (
                analysis_plain.startswith("&")
                and "/" not in analysis_plain
                and "[" not in analysis_plain
                and "(" not in analysis_plain
                and "+" not in analysis_plain
                and "~" not in analysis_plain
            )
            skip_dulat = (
                (
                    not lexeme
                    and (not lexical_surface_clean or lexical_surface_clean in {"ˤ", "ʕ", "ʿ"})
                )
                or (lexeme in {"ˤ", "ʕ", "ʿ"})
                or is_surface_only_excised
                or is_unresolved_placeholder(analysis_plain)
                or (0 in unresolved_declared_variant_indexes)
            )
            lookup_mode = "surface"
            if skip_dulat:
                d_candidates = []
            else:
                surface_candidates = dulat_forms.get(lexical_surface_lookup, [])
                d_candidates, lookup_mode = choose_lookup_candidates(
                    lexeme=lexeme,
                    lexeme_candidates=lexeme_candidates,
                    surface_candidates=surface_candidates,
                )
                # Editorially corrected tokens are deliberately parsed against
                # the corrected reading rather than the physical signs.  Some
                # DULAT entries lack that corrected form in their form table,
                # so accept the explicitly declared entry by lemma in this
                # narrowly annotated case (the structured-column validation
                # above has already verified that the entry itself exists).
                if editorial_lookup_surface is not None and declared_head:
                    editorial_declared_candidates = list(
                        lemma_map.get(normalize_surface(declared_head), [])
                    )
                    if declared_hom:
                        editorial_declared_candidates = [
                            candidate
                            for candidate in editorial_declared_candidates
                            if candidate.homonym == declared_hom
                        ]
                    if editorial_declared_candidates:
                        d_candidates = dedupe_entries(editorial_declared_candidates)
                        lookup_mode = "editorial-declared"
                if (
                    d_candidates
                    and declared_head
                    and declared_head.endswith("t")
                    and lexical_surface_clean.endswith("t")
                    and "/t" in analysis
                ):
                    declared_homonym = declared_hom or ""
                    has_declared_match = any(
                        c.lemma == declared_head and c.homonym == declared_homonym
                        for c in d_candidates
                    )
                    if not has_declared_match and surface_candidates:
                        declared_surface_matches = [
                            c
                            for c in surface_candidates
                            if c.lemma == declared_head and c.homonym == declared_homonym
                        ]
                        if declared_surface_matches:
                            d_candidates = dedupe_entries(d_candidates + declared_surface_matches)
                            lookup_mode = "surface-fallback"
                if d_candidates:
                    if is_verb:
                        vb_only = [c for c in d_candidates if "vb" in c.pos.lower()]
                        if vb_only:
                            d_candidates = vb_only
                    elif is_noun:
                        non_vb = [c for c in d_candidates if "vb" not in c.pos.lower()]
                        if non_vb:
                            d_candidates = non_vb

            if not skip_dulat:
                if not d_candidates:
                    is_generic_override = variant_uses_generic_override_lexeme(
                        surface=surface,
                        analysis_variant=analysis_for_lexeme or analysis,
                        dulat_variant=parts[3] if len(parts) >= 4 else "",
                        generic_override_lexemes=generic_override_lexemes,
                    )
                    issues.append(
                        Issue(
                            "info" if is_generic_override else "error",
                            str(path),
                            i,
                            line_id,
                            surface,
                            analysis,
                            "No DULAT entry found for lexeme/surface",
                        )
                    )
                else:
                    if lookup_mode == "surface-fallback":
                        issues.append(
                            Issue(
                                "warning",
                                str(path),
                                i,
                                line_id,
                                surface,
                                analysis,
                                "Lexeme parse did not match DULAT; matched by surface form",
                            )
                        )
                    # The analysis resolved on its own, but to a different DULAT
                    # entry than column 4 declares.  Both columns are individually
                    # valid, so nothing else notices that they contradict each
                    # other -- which is how an unmarked consonant substitution
                    # (mṣḫ against declared /m-ṣ-ḥ/) stays silent.
                    #
                    # Restricted to skeletons of equal length.  A shorter or
                    # longer analysis base is normally correct: DULAT lemmatises
                    # plurale tantum whole (ddy against declared ddym), keeps
                    # deverbal nouns as their own entries (nṣṣ against mšṣṣ), and
                    # carries both biconsonantal and triconsonantal roots for one
                    # verb (bn against /b-n-y/).  Only a same-length difference
                    # means the analysis spells a radical the lexeme does not.
                    if lookup_mode == "lexeme" and declared_head:
                        declared_entries = lemma_map.get(normalize_surface(declared_head), [])
                        if declared_hom:
                            declared_entries = [
                                c for c in declared_entries if c.homonym == declared_hom
                            ]
                        declared_ids = {c.entry_id for c in declared_entries}
                        found_ids = {c.entry_id for c in d_candidates}
                        analysis_skeleton = lexeme_skeleton(lexeme)
                        declared_skeleton = lexeme_skeleton(declared_head)
                        if (
                            declared_ids
                            and found_ids
                            and not (declared_ids & found_ids)
                            and analysis_skeleton
                            and len(analysis_skeleton) == len(declared_skeleton)
                            and analysis_skeleton != declared_skeleton
                        ):
                            issues.append(
                                Issue(
                                    "error",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    "Analysis lexeme '%s' spells a radical the declared %s does "
                                    "not have; mark it with '(' and '&' (lexical letter first) "
                                    "or correct a column" % (lexeme, first_d[0].strip()),
                                )
                            )
                    # Stem presence: if DULAT has no G-stem for this verb, require a :stem marker
                    if (is_verb_global or is_deverbal) and verb_candidates_for_stem:
                        stems = set()
                        for c in verb_candidates_for_stem:
                            stems.update(entry_stems.get(c.entry_id, set()))
                        has_exact_stem_override = reconstruction_demotion_applies(
                            surface=surface,
                            analysis_variant=analysis,
                            generic_override_analyses=generic_override_analyses,
                        )
                        stem_issue_level = "info" if has_exact_stem_override else "error"
                        if stems and "G" not in stems and not analysis_has_stem:
                            issues.append(
                                Issue(
                                    stem_issue_level,
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    "Non-G stem in DULAT requires stem marker",
                                )
                            )
                        if has_sh_stem and not ({"Š", "Št", "Špass"} & stems):
                            issues.append(
                                Issue(
                                    stem_issue_level,
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    "Š stem marker present but DULAT lacks Š/Št/Špass",
                                )
                            )
                        if has_t_stem and not ({"Gt", "Št", "Dt", "Lt", "Nt", "tD", "tL"} & stems):
                            issues.append(
                                Issue(
                                    stem_issue_level,
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    "Xt stem marker present but DULAT lacks *t stem",
                                )
                            )
                        if ":d" in analysis and not ({"D", "Dt", "tD"} & stems):
                            issues.append(
                                Issue(
                                    stem_issue_level,
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    "D stem marker present but DULAT lacks D/Dt/tD",
                                )
                            )
                        if ":l" in analysis and not ({"L", "Lt", "tL"} & stems):
                            issues.append(
                                Issue(
                                    stem_issue_level,
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    "L stem marker present but DULAT lacks L/Lt/tL",
                                )
                            )
                        if ":r" in analysis and "R" not in stems:
                            issues.append(
                                Issue(
                                    stem_issue_level,
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    "R stem marker present but DULAT lacks R",
                                )
                            )
                        if ":pass" in analysis and not (
                            {"Špass", "Gpass", "Dpass", "Lpass", "N"} & stems
                        ):
                            issues.append(
                                Issue(
                                    stem_issue_level,
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    "Passive stem marker present but DULAT lacks passive/N stem",
                                )
                            )

                    # POS ambiguity
                    pos_set = {c.pos for c in d_candidates if c.pos}
                    if declared_head:
                        head, hom = declared_head, (declared_hom or "")
                    else:
                        head, hom = parse_dulat_comment(raw)
                    if head:
                        pos_set = {
                            c.pos
                            for c in d_candidates
                            if c.pos and c.lemma == head and c.homonym == hom
                        }
                    if len(pos_set) > 1:
                        pos_list = ", ".join(sorted(pos_set))
                        issues.append(
                            Issue(
                                "error",
                                str(path),
                                i,
                                line_id,
                                surface,
                                analysis,
                                f"POS ambiguous in DULAT: {pos_list}",
                            )
                        )

                    # Unambiguous DULAT entry
                    if len(d_candidates) > 1 and head:
                        if not any(c.lemma == head and c.homonym == hom for c in d_candidates):
                            is_generic_override = reconstruction_demotion_applies(
                                surface=surface,
                                analysis_variant=analysis,
                                generic_override_analyses=generic_override_analyses,
                            ) or (
                                variant_uses_generic_override_lexeme(
                                    surface=surface,
                                    analysis_variant=analysis,
                                    dulat_variant=parts[3] if len(parts) >= 4 else "",
                                    generic_override_lexemes=generic_override_lexemes,
                                )
                                and analysis_is_standalone_clitic_or_suffix(analysis)
                            )
                            declared = f"{head} ({hom})" if hom else head
                            cand_list = ", ".join(
                                sorted(
                                    f"{c.lemma} ({c.homonym})" if c.homonym else c.lemma
                                    for c in d_candidates
                                )
                            )
                            issues.append(
                                Issue(
                                    "info" if is_generic_override else "error",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    f"DULAT comment '{declared}' not in candidates: {cand_list}",
                                )
                            )
                    elif len(d_candidates) > 1 and not head:
                        cand_list = []
                        for c in d_candidates:
                            hom = f"({c.homonym})" if c.homonym else ""
                            gloss = c.gloss or "—"
                            cand_list.append(f"{c.lemma}{hom} [{c.pos}] — {gloss}")
                        msg = f"Multiple DULAT candidates for {lookup_mode}: " + "; ".join(
                            cand_list
                        )
                        issues.append(Issue("error", str(path), i, line_id, surface, analysis, msg))

                    # POS -> noun/verb ending checks
                    if head:
                        matched = [c for c in d_candidates if c.lemma == head and c.homonym == hom]
                    else:
                        matched = d_candidates
                    if matched:
                        pos_raw = matched[0].pos or ""
                        pos = pos_raw.lower()
                        is_pronoun = "pn." in pos
                        is_proper_noun = "PN" in pos_raw
                        matched_entry_ids = {m.entry_id for m in matched}
                        surface_form_morphs_raw = {
                            (f.morph or "").strip()
                            for f in dulat_forms.get(normalize_surface(lexical_surface_clean), [])
                            if f.entry_id in matched_entry_ids and (f.morph or "").strip()
                        }
                        surface_form_morphs = {morph.lower() for morph in surface_form_morphs_raw}
                        expected_verb_stems = set()
                        for morph in surface_form_morphs_raw:
                            expected_verb_stems.update(extract_stems(morph))
                        gender_values = {
                            (entry_gender.get(eid) or "").lower()
                            for eid in matched_entry_ids
                            if (entry_gender.get(eid) or "").strip()
                        }
                        has_f_gender = any(g.startswith("f") for g in gender_values)
                        head_lemma = (matched[0].lemma or "").strip()
                        analysis_trim = analysis.rstrip()
                        has_t_split = re.search(r"/t=?(?=\s*$|[+;,])", analysis_trim) is not None
                        has_t_plural_split = (
                            re.search(r"/t=(?=\s*$|[+;,])", analysis_trim) is not None
                        )
                        has_m_split = re.search(r"/m=?(?=\s*$|[+;,])", analysis_trim) is not None
                        surface_form_has_fem = any("f." in m for m in surface_form_morphs)
                        surface_form_has_pl = any("pl." in m for m in surface_form_morphs)
                        surface_form_has_sg = any(
                            morphology_is_explicit_singular(m) for m in surface_form_morphs
                        )
                        noun_like = not is_pronoun and (
                            is_proper_noun
                            or any(tag in pos for tag in ("n.", "dn", "gn", "tn", "mn"))
                        )
                        adjectival = "adj" in pos
                        deverbal_like = "[/" in analysis
                        pos_field_text = parts[4] if len(parts) >= 5 else ""
                        pos_field_lower = (pos_field_text or "").lower()
                        if (
                            "vb" in pos
                            and "vb" in pos_field_lower
                            and not VERBAL_NOUN_POS_RE.search(pos_field_lower)
                            and expected_verb_stems
                            and not pos_has_verb_stem_label(pos_field_text)
                        ):
                            expected_stems_text = "/".join(
                                sort_stems_for_display(expected_verb_stems)
                            )
                            issues.append(
                                Issue(
                                    "warning",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    f"Verb POS should include stem label(s): {expected_stems_text}",
                                )
                            )
                        is_plurale_tantum_marked = has_plurale_tantum_note(
                            annotation_text
                        ) or has_plurale_tantum_note(pos_field_text)
                        has_plurale_tantum_m_entry = any(
                            entry_plurale_tantum_m.get(eid, False) for eid in matched_entry_ids
                        )

                        if "vb" in pos and "[" not in analysis:
                            issues.append(
                                Issue(
                                    "error",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    "Verb lacks '[' ending",
                                )
                            )
                        if is_pronoun and analysis_has_nominal_slash_on_pronoun(analysis):
                            issues.append(
                                Issue(
                                    "warning",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    "Pronouns should not use '/' closure in analysis",
                                )
                            )
                        if not is_pronoun and (
                            is_proper_noun
                            or any(tag in pos for tag in ("n.", "adj", "dn", "gn", "tn", "mn"))
                        ):
                            if "/" not in analysis:
                                issues.append(
                                    Issue(
                                        "error",
                                        str(path),
                                        i,
                                        line_id,
                                        surface,
                                        analysis,
                                        "Noun/adjective lacks '/' ending",
                                    )
                                )
                        if (
                            noun_like
                            and has_plurale_tantum_m_entry
                            and not is_plurale_tantum_marked
                            and "pl. tant" not in pos_field_text.lower()
                            and "plurale tant" not in pos_field_text.lower()
                        ):
                            issues.append(
                                Issue(
                                    "warning",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    "DULAT plurale tantum noun should include 'pl. tant.' in POS",
                                )
                            )
                        if (
                            noun_like
                            and has_plurale_tantum_m_entry
                            and analysis_has_missing_lexeme_m_before_plural_split(
                                analysis=analysis,
                                surface=lexical_surface_clean,
                                declared_lemma=head_lemma,
                            )
                        ):
                            issues.append(
                                Issue(
                                    "warning",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    "Lexeme-final '-m' noun should encode dropped host -m as '(m/' and keep '/m' only when surface host ends with m",
                                )
                            )
                        if noun_like and analysis_has_missing_iii_aleph_case_encoding(
                            analysis=analysis,
                            surface=lexical_surface_clean,
                            declared_lemma=head_lemma,
                        ):
                            issues.append(
                                Issue(
                                    "warning",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    "III-aleph noun/adjective should encode lexeme-final case vowel as '(u|i|a' and inflection as '/&u|&i|&a'",
                                )
                            )

                        # Gender-aware checks from DULAT metadata.
                        # For feminine singular noun forms, '/t' is the expected split ending.
                        if (
                            noun_like
                            and has_f_gender
                            and surface.endswith("t")
                            and not surface_form_has_pl
                            and not has_t_split
                            and analysis_has_missing_feminine_singular_split(
                                analysis=analysis,
                                surface=lexical_surface_clean,
                            )
                            and not analysis_has_missing_plural_split(
                                analysis=analysis,
                                surface=lexical_surface_clean,
                            )
                        ):
                            issues.append(
                                Issue(
                                    "warning",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    "Feminine singular noun in DULAT should use '/t'",
                                )
                            )

                        if (
                            noun_like
                            and has_f_gender
                            and surface.endswith("t")
                            and not surface_form_has_pl
                            and declared_lemma_looks_t_final(head_lemma)
                            and has_t_split
                            and analysis_has_lexeme_t_split_without_reconstructed_t(analysis)
                        ):
                            issues.append(
                                Issue(
                                    "warning",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    "Feminine noun with lexeme-final '-t' should use '(t' before '/t'",
                                )
                            )

                        # For feminine plural noun forms, '/t=' is the expected split ending.
                        if (
                            noun_like
                            and has_f_gender
                            and surface.endswith("t")
                            and surface_form_has_pl
                            and not surface_form_has_sg
                            and has_t_split
                            and not has_t_plural_split
                        ):
                            issues.append(
                                Issue(
                                    "warning",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    "Feminine plural noun in DULAT should use '/t='",
                                )
                            )
                        if (
                            noun_like
                            and has_f_gender
                            and (not head_lemma.endswith("t"))
                            and surface.endswith("t")
                            and surface_form_has_pl
                            and not surface_form_has_sg
                            and not has_t_split
                        ):
                            issues.append(
                                Issue(
                                    "warning",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    "Feminine plural noun in DULAT should be tagged with '/t='",
                                )
                            )
                        if (
                            (adjectival or deverbal_like)
                            and surface.endswith("t")
                            and surface_form_has_fem
                            and not has_t_split
                        ):
                            issues.append(
                                Issue(
                                    "warning",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    "Feminine adjective/participle in DULAT should mark '-t' explicitly",
                                )
                            )
                        if (
                            (adjectival or deverbal_like)
                            and surface.endswith("t")
                            and surface_form_has_fem
                            and surface_form_has_pl
                            and has_t_split
                            and not has_t_plural_split
                        ):
                            issues.append(
                                Issue(
                                    "warning",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    "Feminine plural adjective/participle in DULAT should use '/t='",
                                )
                            )
                        # Variant-level pl.tant. checks are only reliable on single-variant rows.
                        if (
                            noun_like
                            and is_plurale_tantum_marked
                            and "/" in analysis
                            and "+" not in analysis
                            and ";" not in analysis
                            and "," not in analysis
                            and ";" not in pos_field_text
                            and "," not in pos_field_text
                        ):
                            if surface.endswith("t") and not has_t_plural_split:
                                issues.append(
                                    Issue(
                                        "warning",
                                        str(path),
                                        i,
                                        line_id,
                                        surface,
                                        analysis,
                                        "Plurale tantum noun ending in '-t' should mark plural with '/t='",
                                    )
                                )
                            if surface.endswith("m") and not has_m_split:
                                issues.append(
                                    Issue(
                                        "warning",
                                        str(path),
                                        i,
                                        line_id,
                                        surface,
                                        analysis,
                                        "Plurale tantum noun ending in '-m' should mark plural with '/m'",
                                    )
                                )

                        # Morpheme link checks
                        morph_values = set()
                        if (matched[0].morph or "").strip():
                            morph_values.add((matched[0].morph or "").lower())
                        morph_values.update(surface_form_morphs)
                        morph = " ; ".join(sorted(morph_values))
                        if (
                            ("suff" in morph and ("pn" in morph or "pers." in morph))
                            and "+" not in analysis
                            and "~" not in analysis
                        ):
                            lemma_letters = re.sub(
                                r"[^A-Za-zˤʔḫṣṯẓġḏḥṭšʕʿảỉủ]", "", head_lemma or ""
                            )
                            if len(normalize_surface(lexical_surface_clean)) > len(
                                normalize_surface(lemma_letters)
                            ):
                                issues.append(
                                    Issue(
                                        "error",
                                        str(path),
                                        i,
                                        line_id,
                                        surface,
                                        analysis,
                                        "Suffixed pronominal form in DULAT should use '+' in analysis",
                                    )
                                )
                        # DULAT "prefc., suff." can mark finite prefix-conjugation
                        # endings (e.g., -n) rather than clitic +suffix slots.
                        if (
                            "suff." in morph
                            and "+" not in analysis
                            and "prefc." not in morph
                            and not is_plurale_tantum_marked
                            and analysis_has_missing_suffix_plus(
                                analysis=analysis,
                                surface=lexical_surface_clean,
                            )
                        ):
                            issues.append(
                                Issue(
                                    "warning",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    "Suffix form without '+'",
                                )
                            )
                        if (
                            "pl." in morph
                            and surface.endswith(("m", "t"))
                            and "/" in analysis
                            and not analysis_trim.endswith(("/m", "/t", "/m=", "/t="))
                            and not is_plurale_tantum_marked
                            and analysis_has_missing_plural_split(
                                analysis=analysis,
                                surface=lexical_surface_clean,
                            )
                        ):
                            issues.append(
                                Issue(
                                    "warning",
                                    str(path),
                                    i,
                                    line_id,
                                    surface,
                                    analysis,
                                    "Plural form missing split ending",
                                )
                            )

                        # Consistency tracking by surface
                        surface_to_analyses.setdefault(surface, set()).add(analysis)
                        surface_to_ids.setdefault(surface, set()).add(line_id)
                        stem_markers = set()
                        if ":d" in analysis:
                            stem_markers.add(":d")
                        if ":l" in analysis:
                            stem_markers.add(":l")
                        if ":r" in analysis:
                            stem_markers.add(":r")
                        if ":pass" in analysis:
                            stem_markers.add(":pass")
                        if "]š]" in analysis:
                            stem_markers.add("]š]")
                        if "]t]" in analysis:
                            stem_markers.add("]t]")
                        if stem_markers:
                            lemma_key = head or (matched[0].lemma if matched else "")
                            if lemma_key:
                                lemma_to_stems.setdefault(lemma_key, set()).update(stem_markers)
                                for marker in stem_markers:
                                    lemma_stem_ids.setdefault((lemma_key, marker), set()).add(
                                        line_id
                                    )
                                    lemma_stem_lines.setdefault((lemma_key, marker), set()).add(
                                        str(i)
                                    )

        # Alt forms in comments
        for alt in extract_alt_forms(comment):
            if "(" in alt and "&" in alt and alt.find("&") < alt.find("("):
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        analysis,
                        "Alt form has '&' before '('",
                    )
                )
            if has_unprefixed_reconstructed_sequence(alt):
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        analysis,
                        "Alt form must prefix each reconstructed letter with '('",
                    )
                )
            if alt.count("!") % 2 != 0:
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        analysis,
                        "Alt form has unpaired '!'",
                    )
                )
            for bad in ("ʕ", "ʿ", "ả", "ỉ", "ủ"):
                if bad in alt:
                    issues.append(
                        Issue(
                            "error",
                            str(path),
                            i,
                            line_id,
                            surface,
                            analysis,
                            f"Alt form has disallowed char: {bad}",
                        )
                    )
                    break
            if "ʔ" in alt and "(ʔ" not in alt:
                issues.append(
                    Issue(
                        "error",
                        str(path),
                        i,
                        line_id,
                        surface,
                        analysis,
                        "Alt form uses ʔ without preceding '('",
                    )
                )

    token_stream = collapse_token_rows(token_rows)
    token_groups = group_token_rows(token_rows)

    # Formula-sensitive homonym checks for l:
    #   tbˤ w l yṯb ilm  -> l(II) "not"
    #   idk l ytn       -> l(III) "truly/certainly"
    for idx in range(len(token_stream) - 4):
        seq = [token_stream[idx + k]["surface"] for k in range(5)]
        if seq != ["tbˤ", "w", "l", "yṯb", "ilm"]:
            continue
        l_row = token_stream[idx + 2]
        homs = extract_homonyms_for_lemma(
            l_row.get("analysis_field", ""), l_row.get("dulat_field", ""), "l"
        )
        line_no = int(l_row.get("line_no", "0") or 0)
        line_id = l_row.get("line_id", "")
        analysis_field = l_row.get("analysis_field", "")
        if "II" not in homs:
            issues.append(
                Issue(
                    "error",
                    str(path),
                    line_no,
                    line_id,
                    "l",
                    analysis_field,
                    "Formula tbˤ w l yṯb ilm expects l(II) ('not')",
                )
            )
        elif homs != {"II"}:
            issues.append(
                Issue(
                    "warning",
                    str(path),
                    line_no,
                    line_id,
                    "l",
                    analysis_field,
                    "Formula tbˤ w l yṯb ilm should use a single l(II) reading",
                )
            )

    for idx in range(len(token_stream) - 2):
        seq = [token_stream[idx + k]["surface"] for k in range(3)]
        if seq != ["idk", "l", "ytn"]:
            continue
        l_row = token_stream[idx + 1]
        homs = extract_homonyms_for_lemma(
            l_row.get("analysis_field", ""), l_row.get("dulat_field", ""), "l"
        )
        line_no = int(l_row.get("line_no", "0") or 0)
        line_id = l_row.get("line_id", "")
        analysis_field = l_row.get("analysis_field", "")
        if "III" not in homs:
            issues.append(
                Issue(
                    "error",
                    str(path),
                    line_no,
                    line_id,
                    "l",
                    analysis_field,
                    "Formula idk l ytn expects l(III) ('truly/certainly')",
                )
            )
        elif homs != {"III"}:
            issues.append(
                Issue(
                    "warning",
                    str(path),
                    line_no,
                    line_id,
                    "l",
                    analysis_field,
                    "Formula idk l ytn should use a single l(III) reading",
                )
            )

    # l(II) "no/not" should only appear when the following token is verbal,
    # except explicit DULAT exception refs that force single l(II).
    for idx, group in enumerate(token_groups):
        if (group.get("surface", "") or "").strip() != "l":
            continue
        group_rows = group.get("rows", [])
        if not isinstance(group_rows, list) or not group_rows:
            continue
        has_l2_variant = any(row_is_l_negation_variant(row) for row in group_rows)
        section_ref = (group.get("section_ref", "") or "").strip()
        if is_forced_l_negation_ref(section_ref):
            forced_ok = len(group_rows) == 1 and row_is_l_negation_variant(group_rows[0])
            if forced_ok:
                continue
            anchor = next(
                (row for row in group_rows if row_is_l_negation_variant(row)), group_rows[0]
            )
            line_no = int((anchor.get("line_no", "0") or "0"))
            line_id = anchor.get("line_id", "")
            analysis_field = anchor.get("analysis_field", "")
            issues.append(
                Issue(
                    "warning",
                    str(path),
                    line_no,
                    line_id,
                    "l",
                    analysis_field,
                    L_NEGATION_FORCED_EXCEPTION_MSG,
                )
            )
            continue

        if not has_l2_variant:
            continue
        # Keep conservative behavior when l(II) is the only available reading.
        if all(row_is_l_negation_variant(row) for row in group_rows):
            continue

        next_group = token_groups[idx + 1] if idx + 1 < len(token_groups) else None
        next_group_rows = next_group.get("rows", []) if next_group else []
        if not isinstance(next_group_rows, list):
            continue
        next_has_verb = any(
            "vb" in ((row.get("pos_field", "") or "").strip()) for row in next_group_rows
        )
        if next_has_verb:
            continue

        l2_row = next((row for row in group_rows if row_is_l_negation_variant(row)), group_rows[0])
        line_no = int((l2_row.get("line_no", "0") or "0"))
        line_id = l2_row.get("line_id", "")
        analysis_field = l2_row.get("analysis_field", "")
        issues.append(
            Issue(
                "warning",
                str(path),
                line_no,
                line_id,
                "l",
                analysis_field,
                L_NEGATION_VERB_CONTEXT_MSG,
            )
        )

    # Force `l(III)`/`l(IV)` in DULAT-backed context references.
    for idx, group in enumerate(token_groups):
        if (group.get("surface", "") or "").strip() != "l":
            continue
        group_rows = group.get("rows", [])
        if not isinstance(group_rows, list) or not group_rows:
            continue

        next_group = token_groups[idx + 1] if idx + 1 < len(token_groups) else None
        next_group_rows = next_group.get("rows", []) if next_group else []
        if not isinstance(next_group_rows, list):
            continue
        next_has_verb = any(
            "vb" in ((row.get("pos_field", "") or "").strip()) for row in next_group_rows
        )

        section_ref = (group.get("section_ref", "") or "").strip()
        expected_homonym = expected_l_homonym_for_ref(
            section_ref=section_ref,
            next_has_verb=next_has_verb,
        )
        if expected_homonym is None:
            continue

        if len(group_rows) == 1 and row_is_l_homonym_variant(
            group_rows[0], homonym=expected_homonym
        ):
            continue

        anchor = next(
            (row for row in group_rows if row_is_l_homonym_variant(row, homonym=expected_homonym)),
            group_rows[0],
        )
        line_no = int((anchor.get("line_no", "0") or "0"))
        line_id = anchor.get("line_id", "")
        analysis_field = anchor.get("analysis_field", "")
        issues.append(
            Issue(
                "warning",
                str(path),
                line_no,
                line_id,
                "l",
                analysis_field,
                L_FUNCTOR_VOCATIVE_FORCED_MSG.format(homonym=expected_homonym),
            )
        )

    # Compound preposition usage: `l(I) + kbd(I)` where `kbd` carries
    # prepositional function ("within").
    for idx, group in enumerate(token_groups):
        if (group.get("surface", "") or "").strip() != "l":
            continue
        next_group = token_groups[idx + 1] if idx + 1 < len(token_groups) else None
        if next_group is None or (next_group.get("surface", "") or "").strip() != "kbd":
            continue

        group_rows = group.get("rows", [])
        next_group_rows = next_group.get("rows", [])
        if not isinstance(group_rows, list) or not group_rows:
            continue
        if not isinstance(next_group_rows, list) or not next_group_rows:
            continue
        if not any(row_is_kbd_i_variant(row) for row in next_group_rows):
            continue

        l_ok = len(group_rows) == 1 and row_is_l_homonym_variant(group_rows[0], homonym="I")
        kbd_ok = len(next_group_rows) == 1 and row_is_kbd_compound_prep_variant(next_group_rows[0])
        if l_ok and kbd_ok:
            continue

        anchor = next(
            (row for row in next_group_rows if row_is_kbd_i_variant(row)),
            next_group_rows[0],
        )
        line_no = int((anchor.get("line_no", "0") or "0"))
        line_id = anchor.get("line_id", "")
        analysis_field = anchor.get("analysis_field", "")
        issues.append(
            Issue(
                "warning",
                str(path),
                line_no,
                line_id,
                "kbd",
                analysis_field,
                L_KBD_COMPOUND_PREP_MSG,
            )
        )

    # Compound preposition usage: `l(I) + <body-part>` where `<body-part>`
    # carries prepositional function.
    for idx, group in enumerate(token_groups):
        if (group.get("surface", "") or "").strip() != "l":
            continue
        next_group = token_groups[idx + 1] if idx + 1 < len(token_groups) else None
        if next_group is None:
            continue
        next_surface = (next_group.get("surface", "") or "").strip()
        body_rule = L_BODY_COMPOUND_PREP_RULES.get(next_surface)
        if body_rule is None:
            continue

        group_rows = group.get("rows", [])
        next_group_rows = next_group.get("rows", [])
        if not isinstance(group_rows, list) or not group_rows:
            continue
        if not isinstance(next_group_rows, list) or not next_group_rows:
            continue

        has_second_target = any(
            row_is_l_body_compound_variant(row, second_surface=next_surface)
            or (
                (row.get("surface", "") or "").strip() == next_surface
                and (row.get("analysis_field", "") or "").strip() == body_rule.second_analysis
                and (row.get("dulat_field", "") or "").strip() == body_rule.second_dulat
            )
            for row in next_group_rows
        )
        if not has_second_target:
            continue

        l_ok = len(group_rows) == 1 and row_is_l_homonym_variant(group_rows[0], homonym="I")
        second_ok = len(next_group_rows) == 1 and row_is_l_body_compound_variant(
            next_group_rows[0], second_surface=next_surface
        )
        if l_ok and second_ok:
            continue

        anchor = next(
            (
                row
                for row in next_group_rows
                if (row.get("analysis_field", "") or "").strip() == body_rule.second_analysis
                and (row.get("dulat_field", "") or "").strip() == body_rule.second_dulat
            ),
            next_group_rows[0],
        )
        line_no = int((anchor.get("line_no", "0") or "0"))
        line_id = anchor.get("line_id", "")
        analysis_field = anchor.get("analysis_field", "")
        issues.append(
            Issue(
                "warning",
                str(path),
                line_no,
                line_id,
                next_surface,
                analysis_field,
                L_BODY_COMPOUND_PREP_MSG.format(
                    surface=next_surface,
                    analysis=body_rule.second_analysis,
                    pos=body_rule.second_pos,
                    gloss=body_rule.second_gloss,
                ),
            )
        )

    # High-confidence `l + X` prepositional contexts:
    # - force single `l(I)` for selected followers,
    # - force `l(I) + bˤl(II)` outside KTU 4.*,
    # - normalize lexicalized `l pn*` forms to prepositional payload.
    for idx, group in enumerate(token_groups):
        if (group.get("surface", "") or "").strip() != "l":
            continue
        next_group = token_groups[idx + 1] if idx + 1 < len(token_groups) else None
        if next_group is None:
            continue

        next_surface = (next_group.get("surface", "") or "").strip()
        group_rows = group.get("rows", [])
        next_group_rows = next_group.get("rows", [])
        if not isinstance(group_rows, list) or not group_rows:
            continue
        if not isinstance(next_group_rows, list) or not next_group_rows:
            continue

        l_ok = len(group_rows) == 1 and row_is_l_homonym_variant(group_rows[0], homonym="I")

        if next_surface == L_BAAL_SURFACE and not is_ktu4_tablet(path):
            has_baal_ii = any(row_is_baal_ii_variant(row) for row in next_group_rows)
            if not has_baal_ii:
                continue
            baal_ok = len(next_group_rows) == 1 and row_is_baal_ii_variant(next_group_rows[0])
            if l_ok and baal_ok:
                continue

            anchor = next(
                (row for row in next_group_rows if row_is_baal_ii_variant(row)),
                next_group_rows[0],
            )
            line_no = int((anchor.get("line_no", "0") or "0"))
            line_id = anchor.get("line_id", "")
            analysis_field = anchor.get("analysis_field", "")
            issues.append(
                Issue(
                    "warning",
                    str(path),
                    line_no,
                    line_id,
                    next_surface,
                    analysis_field,
                    L_BAAL_NON_KTU4_MSG,
                )
            )
            continue

        pn_payload = L_PN_PREP_CANONICAL_PAYLOADS.get(next_surface)
        if pn_payload is not None:
            second_ok = len(next_group_rows) == 1 and row_is_l_pn_prep_variant(
                next_group_rows[0], second_surface=next_surface
            )
            if l_ok and second_ok:
                continue

            anchor = next(
                (row for row in next_group_rows if row_is_l_pn_prep_variant(row, next_surface)),
                next_group_rows[0],
            )
            line_no = int((anchor.get("line_no", "0") or "0"))
            line_id = anchor.get("line_id", "")
            analysis_field = anchor.get("analysis_field", "")
            issues.append(
                Issue(
                    "warning",
                    str(path),
                    line_no,
                    line_id,
                    next_surface,
                    analysis_field,
                    L_PN_PREP_MSG.format(
                        surface=next_surface,
                        analysis=pn_payload.analysis,
                        pos=pn_payload.pos,
                    ),
                )
            )
            continue

        if (
            next_surface in L_FORCE_I_BIGRAM_SURFACES
            or next_surface in L_PN_FAMILY_FORCE_I_SURFACES
        ):
            if l_ok:
                continue
            anchor = next(
                (row for row in group_rows if row_is_l_homonym_variant(row, homonym="I")),
                group_rows[0],
            )
            line_no = int((anchor.get("line_no", "0") or "0"))
            line_id = anchor.get("line_id", "")
            analysis_field = anchor.get("analysis_field", "")
            issues.append(
                Issue(
                    "warning",
                    str(path),
                    line_no,
                    line_id,
                    "l",
                    analysis_field,
                    L_FORCE_I_BIGRAM_MSG.format(surface=next_surface),
                )
            )

    # Force `k(III)` in selected high-frequency bigrams with verbal second token.
    for idx, group in enumerate(token_groups):
        if (group.get("surface", "") or "").strip() != "k":
            continue
        next_group = token_groups[idx + 1] if idx + 1 < len(token_groups) else None
        if next_group is None:
            continue
        next_surface = (next_group.get("surface", "") or "").strip()
        if next_surface not in K_FUNCTOR_VERB_BIGRAM_SURFACES:
            continue

        group_rows = group.get("rows", [])
        next_group_rows = next_group.get("rows", [])
        if not isinstance(group_rows, list) or not group_rows:
            continue
        if not isinstance(next_group_rows, list) or not next_group_rows:
            continue
        next_has_verb = any(
            "vb" in ((row.get("pos_field", "") or "").strip()) for row in next_group_rows
        )
        if not next_has_verb:
            continue

        if len(group_rows) == 1 and row_is_k_homonym_variant(group_rows[0], homonym="III"):
            continue

        anchor = next(
            (row for row in group_rows if row_is_k_homonym_variant(row, homonym="III")),
            group_rows[0],
        )
        line_no = int((anchor.get("line_no", "0") or "0"))
        line_id = anchor.get("line_id", "")
        analysis_field = anchor.get("analysis_field", "")
        issues.append(
            Issue(
                "warning",
                str(path),
                line_no,
                line_id,
                "k",
                analysis_field,
                K_FUNCTOR_BIGRAM_MSG.format(surface=next_surface),
            )
        )

    # Long repeated sequences are usually formulaic parallels.
    # Surface-identical windows should not drift in col3-col6 payload unless
    # there is explicit reason to keep them different.
    parallel_window = 8
    parallel_occurrences: Dict[Tuple[str, ...], List[int]] = {}
    for start in range(len(token_stream) - parallel_window + 1):
        window = token_stream[start : start + parallel_window]
        surfaces = tuple((row.get("surface", "") or "").strip() for row in window)
        if not all(surfaces):
            continue
        if any("x" in s.lower() for s in surfaces):
            continue
        if (surfaces[0] or "").lower() in {"d", "w", "l", "b", "m", "n", "p"}:
            continue
        # Reduce noise from high-frequency function-word chains.
        lexical_slots = 0
        for s in surfaces:
            letters = re.sub(r"[^A-Za-zˤḫṣṯẓġḏḥṭš]", "", s)
            if len(letters) >= 2:
                lexical_slots += 1
        if lexical_slots < 4:
            continue
        parallel_occurrences.setdefault(surfaces, []).append(start)

    for surfaces, starts in parallel_occurrences.items():
        if len(starts) <= 1:
            continue
        payload_to_spans: Dict[Tuple[Tuple[str, str, str, str], ...], List[Tuple[str, str]]] = {}
        for start in starts:
            window = token_stream[start : start + parallel_window]
            payload = tuple(
                (
                    (row.get("analysis_field", "") or "").strip(),
                    (row.get("dulat_field", "") or "").strip(),
                    (row.get("pos_field", "") or "").strip(),
                    (row.get("gloss_field", "") or "").strip(),
                )
                for row in window
            )
            span = (window[0].get("line_id", ""), window[-1].get("line_id", ""))
            payload_to_spans.setdefault(payload, []).append(span)
        if len(payload_to_spans) <= 1:
            continue
        span_parts = []
        for spans in payload_to_spans.values():
            ids = [f"{a}-{b}" if a and b else (a or b) for a, b in spans]
            span_parts.append(",".join(ids))
        surface_key = " ".join(surfaces)
        issues.append(
            Issue(
                "info",
                str(path),
                0,
                "",
                surface_key,
                "",
                "Repeated 8-token surface sequence has inconsistent col3-col6 payload across parallels: "
                + " ; ".join(span_parts),
            )
        )

    # Consistency checks
    # Group ids by analysis variant per surface for easier review
    for surface, analyses in surface_to_analyses.items():
        if len(analyses) > 1:
            variant_map: Dict[str, List[str]] = {}
            for line_id, (srf, analysis) in seen_pairs:
                if srf != surface:
                    continue
                variant_map.setdefault(analysis.strip(), []).append(line_id)
            parts = []
            for analysis in sorted(variant_map.keys()):
                ids = ",".join(sorted(set(variant_map[analysis])))
                parts.append(f"{analysis} (ids: {ids})")
            issues.append(
                Issue(
                    "info",
                    str(path),
                    0,
                    "",
                    surface,
                    "",
                    f"Surface {surface} parsed inconsistently: " + "; ".join(parts),
                )
            )
    for lemma, stems in lemma_to_stems.items():
        if len(stems) > 1:
            marker_ids = {m: lemma_stem_ids.get((lemma, m), set()) for m in stems}
            all_ids = set().union(*marker_ids.values()) if marker_ids else set()
            # If all markers occur only within the same single id, it's acceptable (multiple infixes in one verb)
            if len(all_ids) <= 1:
                continue
            # If all markers occur on the same set of ids, it's still consistent enough; warn only if they differ
            id_sets = list(marker_ids.values())
            if id_sets and all(s == id_sets[0] for s in id_sets):
                continue

            parts = []
            for marker in sorted(stems):
                ids = ",".join(sorted(marker_ids.get(marker, set())))
                lines = ",".join(sorted(lemma_stem_lines.get((lemma, marker), set())))
                parts.append(f"{marker} (ids: {ids}; lines: {lines})")
            issues.append(
                Issue(
                    "warning",
                    str(path),
                    0,
                    "",
                    "",
                    "",
                    f"Lemma {lemma} has multiple stem markers: " + "; ".join(parts),
                )
            )

    issues.extend(validate_merge_pairs(merge_annotations, data_token_sequence, str(path)))

    for issue in issues:
        context = reviewed_context_by_line.get(issue.line_no)
        if issue.level != "error" or context is None:
            continue
        source = reviewed_disagreement_source(context[0], context[1], issue.message)
        if source:
            issue.level = "info"
            issue.message += f" (documented source disagreement: {source})"

    return issues


# -----------------------------
# HTML
# -----------------------------


def render_html(issues: List[Issue], out_path: Path):
    rows = []
    by_severity = {"error": 0, "warning": 0, "info": 0}
    by_message_by_severity: Dict[str, Dict[str, int]] = {
        "error": {},
        "warning": {},
        "info": {},
    }
    for it in issues:
        level = (it.level or "").lower()
        if level in by_severity:
            by_severity[level] += 1
        severity_bucket = by_message_by_severity.get(level)
        if severity_bucket is not None:
            severity_bucket[it.message] = severity_bucket.get(it.message, 0) + 1
        rows.append(
            f"<tr class='{it.level}'>"
            f"<td>{html.escape(it.level)}</td>"
            f"<td>{html.escape(it.file)}</td>"
            f"<td>{it.line_no}</td>"
            f"<td>{html.escape(it.line_id)}</td>"
            f"<td>{html.escape(it.surface)}</td>"
            f"<td>{html.escape(it.analysis)}</td>"
            f"<td>{html.escape(it.message)}</td>"
            f"</tr>"
        )

    body = "\n".join(rows) if rows else "<tr><td colspan='7'>No issues</td></tr>"

    total = len(issues)

    severity_order = ("error", "warning", "info")
    top_sections: list[str] = []
    for severity in severity_order:
        messages = by_message_by_severity.get(severity, {})
        top_messages = sorted(messages.items(), key=lambda item: (-item[1], item[0]))[:10]
        top_rows = "\n".join(
            f"<tr><td>{html.escape(message)}</td><td>{count}</td></tr>"
            for message, count in top_messages
        )
        if not top_rows:
            top_rows = "<tr><td colspan='2'>No issues</td></tr>"
        top_sections.append(
            "\n".join(
                [
                    f"<h3>{severity.upper()}</h3>",
                    "<table>",
                    "<thead>",
                    "<tr><th>Message</th><th>Count</th></tr>",
                    "</thead>",
                    "<tbody>",
                    top_rows,
                    "</tbody>",
                    "</table>",
                ]
            )
        )
    top_sections_html = "\n".join(top_sections)

    html_text = f"""
<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>Morphology Lint Report</title>
<style>
body {{ font-family: Arial, sans-serif; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #ccc; padding: 4px 6px; font-size: 12px; }}
tr.error {{ background: #ffe5e5; }}
tr.warning {{ background: #fff3cd; }}
tr.info {{ background: #e8f4ff; }}
.summary {{ margin-bottom: 16px; }}
.summary-grid {{ display: grid; grid-template-columns: repeat(4, max-content); gap: 8px 14px; align-items: center; }}
.summary-label {{ font-weight: 700; }}
</style>
</head>
<body>
<h1>Morphology Lint Report</h1>
<div class="summary">
  <h2>Statistical Summary</h2>
  <div class="summary-grid">
    <div class="summary-label">Total issues</div><div>{total}</div>
    <div class="summary-label">Errors</div><div>{by_severity["error"]}</div>
    <div class="summary-label">Warnings</div><div>{by_severity["warning"]}</div>
    <div class="summary-label">Info</div><div>{by_severity["info"]}</div>
  </div>
</div>
<h2>Top Problem Types</h2>
{top_sections_html}
<h2>Detailed Issues</h2>
<table>
<thead>
<tr>
<th>Level</th><th>File</th><th>Line</th><th>ID</th><th>Surface</th><th>Analysis</th><th>Message</th>
</tr>
</thead>
<tbody>
{body}
</tbody>
</table>
</body>
</html>
"""
    out_path.write_text(html_text, encoding="utf-8")


# -----------------------------
# CLI
# -----------------------------


def other_language_words(path: Path) -> set[str]:
    """Words, but not figures, of an automatic table (<TF version>/KTU *.tsv) that TF does not label Ugaritic."""
    rows = (line.split("\t") for line in path.read_text(encoding="utf-8").splitlines())
    tokens = (row[0] for row in rows if row[0].isdigit() and len(row) > 1 and not is_numeric_surface(row[1]))
    return words_outside_ugaritic(tokens, path.parent.name)


def main():
    parser = argparse.ArgumentParser(description="Morphology linter")
    parser.add_argument(
        "files",
        nargs="+",
        help="Input labeled files (.txt) or raw CUC tablet files (.tsv)",
    )
    parser.add_argument("--html", help="Write HTML report to file")
    paths = get_project_paths(Path(__file__).resolve().parents[1])
    parser.add_argument(
        "--dulat", default=str(paths.default_dulat_db()), help="Path to DULAT sqlite"
    )
    parser.add_argument("--udb", default=str(paths.default_udb_db()), help="Path to UDB sqlite")
    parser.add_argument(
        "--no-db",
        action="store_true",
        help="Run only checks that do not require DULAT/UDB sqlite databases",
    )
    parser.add_argument(
        "--input-format",
        choices=["auto", "labeled", "cuc_tablets_tsv"],
        default="auto",
        help="Input row format: auto-detect, fully labeled files, or raw cuc_tablets_tsv rows",
    )
    parser.add_argument(
        "--generic-overrides",
        default=str(paths.data_sources_dir / "generic_parsing_overrides.tsv"),
        help="Path to generic parsing overrides table used for scoped lint demotions",
    )
    parser.add_argument(
        "--onomastic-overrides",
        default=str(paths.data_sources_dir / "onomastic_gloss_overrides.tsv"),
        help="Path to onomastic override table used for POS allowlist expansion",
    )
    args = parser.parse_args()

    if args.no_db:
        dulat_forms = {}
        entry_meta = {}
        lemma_map = {}
        entry_stems = {}
        entry_gender = {}
        udb_words = None
    else:
        dulat_forms, entry_meta, lemma_map, entry_stems, entry_gender = load_dulat(Path(args.dulat))
        udb_words = load_udb_words(Path(args.udb)) if Path(args.udb).exists() else None
    generic_override_lexemes = load_generic_override_lexemes(Path(args.generic_overrides))
    generic_override_analyses = load_generic_override_analyses(Path(args.generic_overrides))
    onomastic_override_pos = load_onomastic_override_pos(Path(args.onomastic_overrides))

    all_issues: List[Issue] = []

    for file_path in args.files:
        fpath = Path(file_path)
        if not fpath.exists():
            print(f"File not found: {file_path}", file=sys.stderr)
            continue
        baseline = None
        if fpath.name.endswith(".txt"):
            candidate = fpath.with_name(fpath.stem + "_original.txt")
            if candidate.exists():
                baseline = candidate
        issues = lint_file(
            fpath,
            dulat_forms,
            entry_meta,
            lemma_map,
            entry_stems,
            entry_gender,
            udb_words,
            baseline,
            input_format=args.input_format,
            db_checks=(not args.no_db),
            generic_override_lexemes=generic_override_lexemes,
            onomastic_override_pos=onomastic_override_pos,
            generic_override_analyses=generic_override_analyses,
            skipped_words=other_language_words(fpath),
        )
        all_issues.extend(issues)

    # CLI output
    levels = {"error": 0, "warning": 1, "info": 2}
    all_issues.sort(key=lambda x: (levels.get(x.level, 9), x.file, x.line_no))

    if args.html:
        render_html(all_issues, Path(args.html))
        print(f"HTML report written to {args.html}")
    else:
        for it in all_issues:
            loc = f"{it.file}:{it.line_no}" if it.line_no else it.file
            print(f"{it.level.upper()} {loc} {it.line_id} {it.surface} {it.message}")

        print(f"Total issues: {len(all_issues)}")


if __name__ == "__main__":
    main()
