"""Validation helpers for inferable morphology features."""

from __future__ import annotations

import re

from morph_features.analysis_decoder import (
    DecodedAnalysis,
    decode_analysis,
    explicit_prefix_features,
    explicit_suffix_conjugation_features,
)

_NAME_CLASSES = ("DN", "PN", "RN", "TN", "GN", "MN")
_SPLIT_T_PLURAL_RE = re.compile(r"/t=(?=\s*$|[+;,~])")
_SPLIT_T_SINGULAR_RE = re.compile(r"/t(?=\s*$|[+;,~])")
_STEM_MARKER_RE = re.compile(r":(?:d|l|r|pass)(?=$|[+~/])")


def inferable_feature_issues(
    analysis: str,
    pos_field: str,
    surface: str = "",
    dulat: str = "",
) -> list[str]:
    # A physical token can contain several lexical words. Each POS belongs
    # to its corresponding analysis: a suffix on a later preposition must
    # not make an earlier noun construct (e.g. ib(I)/ ˤl(I)~t+n).
    components = analysis.split()
    positions = [part.strip() for part in pos_field.split("|")]
    lemmas = [part.strip() for part in dulat.split("|")]
    if len(components) > 1 and len(components) == len(positions):
        issues: list[str] = []
        for index, (component, position) in enumerate(zip(components, positions)):
            issues.extend(
                inferable_feature_issues(
                    component,
                    position,
                    dulat=lemmas[index] if len(lemmas) == len(components) else "",
                )
            )
        return list(dict.fromkeys(issues))
    return verbal_feature_issues(
        analysis,
        pos_field,
        surface=surface,
        dulat=dulat,
    ) + nominal_feature_issues(analysis, pos_field)


def verbal_feature_issues(
    analysis: str,
    pos_field: str,
    *,
    surface: str = "",
    dulat: str = "",
) -> list[str]:
    # Agreement belongs to the verb. A following object can have its own
    # person, gender and number, including a complete dual paradigm.
    pos = (pos_field or "").partition("+")[0].strip()
    if "vb" not in pos.lower():
        return []
    if _is_journey_formula_ytn_plural_notation(
        analysis=analysis,
        pos_field=pos_field,
        surface=surface,
        dulat=dulat,
    ):
        return []

    decoded = decode_analysis(analysis)
    if "prefc." in pos:
        person, gender, number = explicit_prefix_features(decoded)
        # A preformative marks person and gender; number is carried by the
        # written ending (dual -ā(ni), plural -ū(na)).  `!y!qtl[` reads as a
        # singular only because nothing follows the root -- the conventions
        # spell the endingless dual `!y=!qtl[` for exactly that reason.  Once
        # the analysis does write an ending, the mapped singular is no longer
        # explicit morphology, so keep the person/gender check but let the
        # reviewed POS carry the number.
        if _has_written_verbal_ending(decoded):
            number = ""
    elif "suffc." in pos:
        person, gender, number = explicit_suffix_conjugation_features(decoded)
        # The consonantal zero ending is shared by 3 m. sg., 3 m. du. and
        # 3 f. pl., so accept the reviewed POS that selects one of the others.
        if decoded.visible_suffix == "" and ("3 m. du." in pos or "3 f. pl." in pos):
            gender = number = ""
        # A plain -t is the first person singular or the third feminine dual.
        if (person, number) == ("1", "sg.") and "3 f. du." in pos:
            person = gender = number = ""
    else:
        person = gender = number = ""

    stated = set(re.split(r"[^\w.]+", pos))
    # CUC permits common or masculine for -tm. A feminine plural takes -tn.
    if gender == "c." and person == "2" and "m." in stated:
        gender = ""
    elif gender == "c." and person == "2" and "f." in stated:
        return ["The ending -tm marks 2 m. pl. or 2 c. pl. Use -tn for 2 f. pl."]
    # ``number?``: the reviewer looked and cannot tell.
    missing = [feature for name, feature in (("person", person), ("gender", gender), ("number", number))
               if feature and feature not in stated and f"{name}?" not in pos]
    return [_missing_message(missing)] if missing else []


def _missing_message(features: list[str]) -> str:
    return f"The analysis marks {' '.join(features)}, but POS does not say so. Correct one of the two."


def nominal_feature_issues(analysis: str, pos_field: str) -> list[str]:
    pos = pos_field or ""
    word = pos.partition(" + ")[0]
    if not _is_nominal_pos(pos):
        return []

    has_t_plural_split = _SPLIT_T_PLURAL_RE.search(analysis) is not None
    has_t_singular_split = (
        not has_t_plural_split and _SPLIT_T_SINGULAR_RE.search(analysis) is not None
    )

    conflicts: list[str] = []
    if has_t_plural_split and "sg." in pos and "pl." not in pos:
        conflicts.append("'/t=' marks feminine plural but POS is singular")
    if has_t_singular_split and "pl." in pos and "sg." not in pos:
        conflicts.append("'/t' marks feminine singular but POS is plural")
    if conflicts:
        return ["Nominal POS conflicts with analysis: " + "; ".join(conflicts)]

    expected: list[str] = []
    if "/tm" in analysis and "du." not in pos and "number?" not in word:
        expected.append("du.")
    elif has_t_plural_split:
        # /t= identifies the plural ending, but the lexeme itself may be
        # masculine (for example lḥ (II) 'missive').  Require a gender value,
        # not specifically feminine, when DULAT-backed POS already says m.
        if "f." not in pos and "m." not in pos and "gender?" not in word:
            expected.append("f.")
        if "pl." not in pos and "number?" not in word:
            expected.append("pl.")
    # Consonantal -m marks both masculine plural and dual. Require an explicit
    # number, but accept a reviewed dual as well as a plural.
    if analysis.endswith("/m") and not {"pl.", "du.", "number?"} & set(re.split(r"[ /]", word)):
        expected.append("pl.")
    if "+" in analysis and "cstr." not in pos and "state?" not in word:
        expected.append("cstr.")
    if expected:
        return [_missing_message(list(dict.fromkeys(expected)))]
    return []


def _has_written_verbal_ending(decoded: DecodedAnalysis) -> bool:
    """Report whether the analysis writes an ending after the root.

    `:d`, `:l`, `:r` and `:pass` name the stem, not an ending, so they leave a
    form as endingless as a bare `[`.  Everything else -- the dual/plural `n`,
    the enclitic `~n`, the plural `:w`, a vowel spelling such as `&a`, or a
    pronominal suffix -- is written material that the preformative's default
    number does not account for.
    """
    return _STEM_MARKER_RE.sub("", decoded.visible_suffix).strip() != ""


def _is_nominal_pos(pos: str) -> bool:
    return (
        pos.startswith("n.")
        or pos.startswith("adj.")
        or any(name_class in pos for name_class in _NAME_CLASSES)
    )


def _is_journey_formula_ytn_plural_notation(
    *,
    analysis: str,
    pos_field: str,
    surface: str,
    dulat: str,
) -> bool:
    pos = pos_field or ""
    return (
        (surface or "").strip() == "ytn"
        and (dulat or "").strip() == "/y-t-n/"
        and (analysis or "").strip() in {"!y!(ytn[", "ytn["}
        and "vb" in pos.lower()
        and "3 m. pl." in pos
        and ("prefc." in pos or "suffc." in pos)
    )
