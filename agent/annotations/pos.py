"""The categories of the POS field, their order, and what an analysis already says about them.

POS is one line of text, ``n. m. sg. cstr. gen. + 3 f. sg. suff.``. Every analysis writes the same categories in
the same order. The files have the short names, editors show the long ones.

* ``gen./acc.``: both are possible.
* ``case?``: the reviewer looked and cannot tell. A category that is left out has not been filled in yet.
* What is attached to the word follows after `` + ``: energic -n, suffix, directive -h, enclitics.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import re
import unicodedata

from .lexemes import default_lexicon, dulat_headword


@dataclass(frozen=True)
class Group:
    name: str
    values: dict[str, str]
    # How the file writes that the value cannot be determined. An optional mark has none: it is there or not.
    unknown: str = ""


PERSON = {"1": "First person", "2": "Second person", "3": "Third person"}
GENDER = {"m.": "Masculine", "f.": "Feminine", "c.": "Common"}
NUMBER = {"sg.": "Singular", "du.": "Dual", "pl.": "Plural"}

GROUPS = {
    "type": Group("Numeral", {"card.": "Cardinal", "ord.": "Ordinal", "coll.": "Collective",
                              "frac.": "Fraction"}, "type?"),
    "stem": Group("Stem", {
        "G": "G", "Gpass": "G passive", "Gt": "Gt", "D": "D", "Dpass": "D passive", "tD": "tD",
        "L": "L", "Lpass": "L passive", "tL": "tL", "R": "R", "N": "N", "Š": "Š", "Špass": "Š passive", "Št": "Št",
    }, "stem?"),
    "form": Group("Form", {
        "suffc.": "Suffix conjugation (qatala)", "prefc.": "Prefix conjugation", "impv.": "Imperative",
        "inf.": "Infinitive", "act. ptcpl.": "Active participle", "pass. ptcpl.": "Passive participle",
    }, "form?"),
    "prefix": Group("Prefix form", {
        "pret.": "Preterite (short form, yaqtul)", "juss.": "Jussive (short form, yaqtul)",
        "long": "Long form (yaqtulu)", "vol.": "Volitive (yaqtula)",
    }, "prefix?"),
    "lengthened": Group("Lengthened imperative", {"leng.": "Lengthened (qutula)"}),
    "person": Group("Person", PERSON, "person?"),
    "gender": Group("Gender", GENDER, "gender?"),
    "number": Group("Number", NUMBER, "number?"),
    "tantum": Group("Plurale tantum", {"tant.": "Plurale tantum"}),
    "state": Group("State", {"abs.": "Absolute", "cstr.": "Construct"}, "state?"),
    "case": Group("Case", {"nom.": "Nominative", "gen.": "Genitive", "acc.": "Accusative",
                           "loc.": "Locative"}, "case?"),
    "pronoun_case": Group("Case", {"nom.": "Nominative", "obl.": "Oblique (genitive or accusative)"}, "case?"),
    "vocative": Group("Vocative", {"voc.": "Used as a vocative"}),
}
NOMINAL = ("gender", "number", "state", "case", "vocative")
FORMS = {
    "suffc.": ("person", "gender", "number"),
    "prefc.": ("prefix", "person", "gender", "number"),
    "impv.": ("lengthened", "gender", "number"),
    "inf.": ("state", "case"),
    "act. ptcpl.": NOMINAL,
    "pass. ptcpl.": NOMINAL,
}


@dataclass(frozen=True)
class Category:
    name: str
    section: str
    groups: tuple[str, ...] = ()


CATEGORIES = {
    "n.": Category("Noun", "Nouns", ("gender", "number", "tantum", "state", "case", "vocative")),
    "adj.": Category("Adjective", "Nouns", NOMINAL),
    "num.": Category("Numeral", "Nouns", ("type", *NOMINAL)),
    "DN": Category("Divine name", "Names", NOMINAL),
    "PN": Category("Personal name", "Names", NOMINAL),
    "TN": Category("Place name", "Names", NOMINAL),
    "GN": Category("Gentilic", "Names", NOMINAL),
    "MN": Category("Month name", "Names", NOMINAL),
    "vb": Category("Verb", "Verb", ("stem", "form")),
    "pers. pn.": Category("Personal pronoun", "Pronouns", ("person", "gender", "number", "pronoun_case")),
    "dem. pn.": Category("Demonstrative pronoun", "Pronouns", ("gender", "number", "case")),
    "rel. pn.": Category("Determinative or relative pronoun", "Pronouns", ("gender", "number", "case")),
    "interr. pn.": Category("Interrogative pronoun", "Pronouns"),
    "indef. pn.": Category("Indefinite pronoun", "Pronouns"),
    "prep.": Category("Preposition", "Function words"),
    "conj.": Category("Conjunction", "Function words"),
    "compl.": Category("Subordinating or completive functor", "Function words"),
    "adv.": Category("Adverb", "Function words"),
    "narr.": Category("Narrative adverb", "Function words"),
    "deict.": Category("Deictic functor", "Function words"),
    "interr.": Category("Interrogative functor", "Function words"),
    "neg.": Category("Negation", "Function words"),
    "exist.": Category("Existential functor", "Function words"),
    "neg. exist.": Category("Negative existential functor", "Function words"),
    "emph.": Category("Emphatic or asseverative functor", "Function words"),
    "voc.": Category("Vocative particle", "Function words"),
    "interj.": Category("Interjection", "Function words"),
}
UNKNOWN_CATEGORY = "category?"

# What can be attached to a word, in the order of the file.
ENERGIC = {"energic -n": "Energic -n", "energic -nn": "Energic -nn"}
SUFFIX = {"suffix_person": Group("Person", PERSON, "person?"), "suffix_gender": Group("Gender", GENDER, "gender?"),
          "suffix_number": Group("Number", NUMBER, "number?")}
DIRECTIVE = {"dir. -h": "Directive -h"}
ENCLITICS = {f"encl. -{letter}": f"Enclitic -{letter}" for letter in "mnyt"}

# The function words whose dictionary class is wider than the category of the POS field, or that have several.
FUNCTION_WORDS = {
    "ảḫr": "prep./conj./adv.", "ảl (I)": "neg.", "ảl (II)": "emph.", "ảp (I)": "conj./adv.", "ảphm": "narr.",
    "ảpn (II)": "narr.", "ảpnk": "narr.", "ảṯr (I)": "prep./adv.", "ảṯr (III)": "interr.",
    "bl (I)": "neg./emph.", "d": "rel. pn.", "dm (I)": "conj./emph.", "hl": "deict.", "hlm": "conj.",
    "hln": "deict.", "hlny": "deict.", "hm (II)": "conj./interr.", "hn": "deict.", "ỉdk": "narr.", "ỉk": "interr.",
    "ỉky": "interr.", "ỉn (I)": "neg. exist.", "ỉn": "neg. exist.", "ỉṯ (I)": "exist.", "ỉy": "interr.",
    "k (II)": "emph.", "k (III)": "compl.", "km": "prep./conj./adv.", "l (II)": "neg.", "l (III)": "emph.",
    "l (IV)": "voc.", "mk (II)": "deict.", "mʕ (I)": "emph.", "p (I)": "conj.", "pn": "neg.", "ủk": "emph.",
    "y": "voc.",
    "hn(h)mt": "dem. pn.", "hnd": "dem. pn.", "hnk(t)": "dem. pn.",
    "lm (II)": "interr. pn.", "m(h)": "interr. pn.", "mh": "interr. pn.", "mn (I)": "interr. pn.",
    "my (I)": "interr. pn.", "mnm": "indef. pn.", "mhk(m)": "indef. pn.",
    "ản (I)": "pers. pn. 1 c. sg. nom.", "ảnk": "pers. pn. 1 c. sg. nom.", "ảt (I)": "pers. pn. 2 sg. nom.",
    "ảtm": "pers. pn. 2 nom.", "hw": "pers. pn. 3 m. sg. nom.", "hy": "pers. pn. 3 f. sg. nom.",
    "hwt": "pers. pn. 3 m. sg. obl.", "hyt": "pers. pn. 3 f. sg. obl.", "hm (I)": "pers. pn. 3 m. pl. nom.",
    "hmt": "pers. pn. 3 m. pl. obl.",
}
LEXICON_CATEGORIES = {
    "noun": "n.", "adjective": "adj.", "numeral": "num.", "root": "vb", "verb": "vb", "personal_name": "PN",
    "divine_name": "DN", "toponym": "TN", "ethnonym": "GN", "gentilic": "GN", "month_name": "MN",
    "adverb": "adv.", "preposition": "prep.", "conjunction": "conj.", "interjection": "interj.",
}

# Labels of older analyses.
OLD_LABELS = {
    "det. or rel. functor": "rel. pn.", "det. / rel. functor": "rel. pn.", "rel. functor": "rel. pn.",
    "subordinating or completive functor": "compl.", "subordinating / completive functor": "compl.",
    "subordinating functor": "compl.", "postpositional emph. adv.": "emph.", "positive emph. functor": "emph.",
    "adv. or emph. functor": "neg./emph.", "adv. / emph. functor": "neg./emph.",
    "asseverative functor": "emph.", "aff. functor": "emph.", "pos. functor": "emph.",
    "narrative adv. functor": "narr.", "illative adv. functor": "narr.", "adv. functor of illation": "narr.",
    "adv. functor": "narr.", "deictic functor/adv.": "deict.", "deictic adv. functor": "deict.",
    "deictic functor": "deict.", "interr. adv.": "interr.", "neg. adv.": "neg.",
    "neg. existential functor": "neg. exist.", "existential functor": "exist.",
    "pn. interr.": "interr. pn.", "pers. pn. interr.": "interr. pn.", "interr. pron.": "interr. pn.",
    "dem. pn./pers. pn.": "dem. pn.", "interr. / indef. pn.": "interr. pn./indef. pn.",
    "num. or adj.": "num./adj.", "n. num.": "num.", "subst.": "n.", "DN/element": "DN",
}


def groups_of(fields: dict) -> tuple[list[str], set[str]]:
    """The groups that the chosen categories have, in order, and those that every one of them needs."""
    def merged(options):
        needed = set.intersection(*map(set, options)) if options else set()
        return {key for groups in options for key in groups}, {key for key in needed if GROUPS[key].unknown}

    shown, needed = merged([CATEGORIES[value].groups for value in fields.get("category", []) if value in CATEGORIES])
    if "form" in shown:
        after, needed_after = merged([FORMS[value] for value in fields.get("form", []) if value in FORMS])
        shown |= after
        if fields["category"] == ["vb"]:
            needed |= needed_after
    return [key for key in GROUPS if key in shown], needed


def missing(fields: dict) -> list[str]:
    """The groups that still need a value or a note that it cannot be determined."""
    order, needed = groups_of(fields)
    result = [key for key in order if key in needed and not fields.get(key)]
    if "suffix" in fields:
        result += [key for key in SUFFIX if not fields.get(key)]
    return result


def written(values: list[str], group: Group) -> str:
    return group.unknown if values == ["?"] else "/".join(value for value in group.values if value in values)


def written_suffix(fields: dict) -> str:
    if "suffix" not in fields:
        return ""
    return " ".join(filter(None, [*(written(fields.get(key, []), group) for key, group in SUFFIX.items()), "suff."]))


def render(fields: dict) -> str:
    """The POS text of the chosen values."""
    head = [written(fields.get("category", []), ANY_CATEGORY)]
    head += [written(fields.get(key, []), GROUPS[key]) for key in groups_of(fields)[0]]

    def attached(key, values):
        # An enclitic can be there twice: in~m~m.
        return [value for value in values for _ in range(fields.get(key, []).count(value))]

    return " + ".join(filter(None, [
        " ".join(filter(None, head)), *attached("energic", ENERGIC), written_suffix(fields),
        *attached("directive", DIRECTIVE), *attached("enclitic", ENCLITICS)]))


ANY_CATEGORY = Group("Category", {key: item.name for key, item in CATEGORIES.items()}, UNKNOWN_CATEGORY)


@lru_cache(maxsize=None)
def pattern(names: tuple[str, ...], unknown: str) -> re.Pattern:
    """One value or several with a slash, or the note that it is unknown."""
    one = "|".join(re.escape(name) for name in sorted(names, key=len, reverse=True))
    values = rf"(?:{one})(?:/(?:{one}))*(?![^\s])"
    return re.compile(f"{re.escape(unknown)}|{values}" if unknown else values)


def take(text: str, group: Group) -> tuple[list[str], str] | None:
    """The values of a group at the start of the text, and the rest of the text."""
    match = pattern(tuple(group.values), group.unknown).match(text)
    if not match:
        return None
    values = ["?"] if group.unknown and match[0] == group.unknown else match[0].split("/")
    return [value for value in ["?", *group.values] if value in values], text[match.end():].strip()


def modern(head: str) -> str:
    """The head of an older POS with the present names."""
    head = re.sub(r"\s+", " ", head).strip()
    head = re.sub(r"\bdem\.(?! pn)", "dem. pn.", re.sub(r"\bpn\.?(?= |$)", "pn.", head))
    if re.match(r"G (?:impv|inf)\.", head):
        head = "vb " + head
    for old, new in OLD_LABELS.items():
        if (head.lower() + " ").startswith(old.lower() + " "):
            return new + head[len(old):]
    head = re.sub(r"\b(sg|du|pl|abs|cstr|nom|gen|acc)(?= |$)", r"\1.", head)
    head = re.sub(r"(?<=\S)(?: or | ?/ ?)(?=\S)", "/", head)
    if head.startswith("vb"):
        head = head.replace("(juss.)", "juss.")
        head = re.sub(r"\bDt\b", "tD", head)
        head = re.sub(r"\b(act|pass)\./(act|pass)\. ptcpl\.", r"\1. ptcpl./\2. ptcpl.", head)
        head = re.sub(r"(?<!act\. )(?<!pass\. )\bptcpl\.", "act. ptcpl./pass. ptcpl.", head)
        # The person of an imperative is always the second. ``suffc./impv. 2`` needs it for the other form.
        head = re.sub(r"((?<!/)\bimpv\.(?: leng\.)?) 2(?= |$)", r"\1", head)
    return re.sub(r" functor(?=/| |$)", "", head)


def parse(text: str) -> tuple[dict, str]:
    """The values that a POS text has, and the part of it that is not in the list of categories.

    Older texts are read too: other names, another order. A text is as the files need it when ``render`` gives
    the same text again.
    """
    fields: dict[str, list[str]] = {}
    rest = []
    text = " ".join(unicodedata.normalize("NFC", text).split())
    for number, segment in enumerate(re.split(r"(?:^|(?<= ))\+(?= |$)", text)):
        segment = segment.strip()
        if segment and not read_attached(segment, fields):
            rest.append(segment if number else read_word(modern(segment), fields))
    return fields, " + ".join(filter(None, rest))


def read_word(head: str, fields: dict) -> str:
    """Read the word itself into ``fields``. Returns what is left."""
    found = take(head, ANY_CATEGORY)
    if not found:
        return head
    fields["category"], head = found
    unread = []
    while head:
        for key in groups_of(fields)[0]:
            if key not in fields and (found := take(head, GROUPS[key])):
                fields[key], head = found
                break
        else:
            word, _, head = head.partition(" ")
            unread.append(word)
    return " ".join(unread)


def read_attached(segment: str, fields: dict) -> bool:
    """Read an energic -n, a suffix, a directive -h or an enclitic."""
    segment = re.sub(r"^energ(?:ic|\.)\s*-\s*(?=n)", "energic -", segment)
    for key, values in (("energic", ENERGIC), ("directive", DIRECTIVE), ("enclitic", ENCLITICS)):
        if segment in values:
            found = [*fields.get(key, []), segment]
            fields[key] = sorted(found if key == "enclitic" else set(found), key=list(values).index)
            return True
    if not segment.endswith("suff.") or "suffix" in fields:
        return False
    found, text = {"suffix": ["suff."]}, segment[:-len("suff.")].strip()
    for key, group in SUFFIX.items():
        if value := take(text, group):
            found[key], text = value
    if not text:
        fields.update(found)
    return not text


# What the analysis says. The tables are those of the tagging conventions.

SUFFIXES = {
    "y": "1 c. sg.", "n=": "1 c. sg.", "ny": "1 c. sg.", "ny=": "1 c. du.", "n": "1 c. pl.",
    "k": "2 m. sg.", "k=": "2 f. sg.", "km=": "2 c. du.", "km": "2 m. pl.",
    "kn": "2 f. pl.", "h": "3 m. sg.", "h=": "3 f. sg.", "hm=": "3 c. du.", "hm": "3 m. pl.", "hn": "3 f. pl.",
}
# The automatic parser and older analyses write an -n- before the suffix as a part of it.
WITH_N = {"nn": "~n+(h&n", **{"n" + suffix: "~n+" + suffix
                              for suffix in ("h", "h=", "hm", "hn", "k", "k=", "km", "kn")}}
PREFIXES = {
    "(ʔ": "1 c. sg.", "n": "1 c. pl.", "t=": "2 m. sg.", "t==": "2 f. sg.", "t===": "2 m. pl.", "y=": "3 m. du.",
}
ENDINGS = {
    "": "3", "t": "1 c. sg.", "t=": "2 m. sg.", "t==": "2 f. sg.", "t===": "3 f. sg.", ":w": "3 m. pl.",
    "tm": "2 m. pl.", "tn": "2 f. pl.", "tm=": "2 m. du.", "tm==": "2 f. du.", "n": "1 c. pl.", "n=": "1 c. du.",
    "ny": "1 c. du.", "y": "1 c. du.",
}
STEMS = {"": "G", "t": "Gt", "š": "Š", "tš": "Št", "št": "Št", "n": "N", ":d": "D", "t:d": "tD", ":l": "L",
         "t:l": "tL", ":r": "R"}
STEM_MARK = re.compile(r":(d|l|r|pass)\b")
NOMINAL_CLASSES = {kind for kind, value in LEXICON_CATEGORIES.items() if "case" in CATEGORIES[value].groups}


def lexical(text: str) -> str:
    """The letters of the paradigm: with those in ``(``, without those after ``&``."""
    return re.sub(r"&.|\(", "", text)


def modern_n(analysis: str) -> str:
    """The analysis with an -n- before the suffix written separately."""
    return re.sub(rf"\+({'|'.join(sorted(WITH_N, key=len, reverse=True))})(?=$|[~+:\s])", lambda match: WITH_N[match[1]],
                  analysis.replace("~+(n&an", "~(n&a+(h&n"))


def features(text: str, prefix: str = "") -> dict:
    """``3 m. sg.`` as values of the three groups."""
    return {prefix + key: [value] for value in text.split()
            for key, values in (("person", PERSON), ("gender", GENDER), ("number", NUMBER)) if value in values}


def from_analysis(analysis: str, lemma: str = "", kind: str = "", genders=()) -> dict:
    """What the analysis of one word and its lexeme say about POS. What they leave open is not in the result.

    ``lemma`` and ``kind`` are the headword and the class of the lexeme in the lexicon, ``genders`` the genders of
    its sense.
    """
    text = re.sub(r"\([IVX]+\)", "", unicodedata.normalize("NFC", analysis.strip()))
    word, *pieces = re.split(r"(?=[~+])", modern_n(STEM_MARK.sub("", text)))
    fields: dict[str, list[str]] = {}
    if "[" in word:
        fields["category"] = ["vb"]
    elif lemma in FUNCTION_WORDS and not ("/" in word and kind in NOMINAL_CLASSES):
        # The noun ỉn "lack" has the headword of the functor, but it is written in/.
        fields.update(parse(FUNCTION_WORDS[lemma])[0])
        if fields["category"] == ["pers. pn."] and "&t" in word:
            # hw&t is the oblique form of hw.
            fields["pronoun_case"] = ["obl."]
    elif kind in LEXICON_CATEGORIES and word:
        fields["category"] = [LEXICON_CATEGORIES[kind]]

    finite = "[" in word and read_verb(word, set(STEM_MARK.findall(text)), fields)
    if "/" in word:
        read_nominal_ending(word, fields, genders)
    for piece, after in zip(pieces, [*pieces[1:], ""]):
        letters = lexical(piece[1:])
        if piece[0] == "+":
            if letters in SUFFIXES:
                fields.update(suffix=["suff."], **features(SUFFIXES[letters], "suffix_"))
        elif letters in ("n", "nn") and (finite or (not word or "[" in word) and after.startswith("+")):
            fields["energic"] = [f"energic -{letters}"]
        elif letters == "h":
            fields["directive"] = ["dir. -h"]
        elif f"encl. -{letters}" in ENCLITICS:
            read_attached(f"encl. -{letters}", fields)
    if "suffix" in fields and "/" in word:
        fields["state"] = ["cstr."]
    return fields


def read_verb(word: str, marks: set[str], fields: dict) -> bool:
    """Stem, form and person of a verb. Returns whether it is a finite form."""
    root, _, ending = word.partition("[")
    inserted = "".join(lexical(part) for part in re.findall(r"\]([^\[\]]*)\]", root))
    prefix = re.match(r"!([^!]*)!", root)
    deverbal = "/" in ending
    stem = STEMS.get(inserted + "".join(f":{mark}" for mark in sorted(marks - {"pass"})), "")
    if "pass" in marks and not deverbal:
        stem += "pass"
    if stem in GROUPS["stem"].values:
        fields["stem"] = [stem]
    if deverbal:
        fields["form"] = ["inf." if prefix and not prefix[1] else "pass. ptcpl." if "pass" in marks else "act. ptcpl."]
        return False
    ending = lexical(ending)
    if prefix and not prefix[1]:
        fields["form"] = ["impv."]
    elif not prefix:
        fields["form"] = ["suffc."]
        fields.update(features(ENDINGS.get(ending, "")))
    else:
        fields["form"] = ["prefc."]
        mark = "(ʔ" if prefix[1].startswith("(ʔ") else lexical(prefix[1])
        if mark in ("y", "t") and ending == ":w":
            fields.update(features("3 m. pl."))
        elif mark == "y":
            fields.update(features("3 m." if ending else "3 m. sg."))
        elif mark == "t" and ending == "n=":
            fields.update(features("2 f. pl."))
        else:
            fields.update(features(PREFIXES.get(mark, "")))
        if ending == "n" and mark != "t":
            # The -n shows the long form, but !t!qtl[n can be the feminine plural, which has it in every form.
            fields["prefix"] = ["long"]
    return True


def read_nominal_ending(word: str, fields: dict, genders) -> None:
    """Gender, number, state and case that the ending shows."""
    ending = word.partition("/")[2]
    # The plural -ht has no h in the paradigm: il(t(I)/&ht.
    letters = "ht" if ending == "&ht" else lexical(ending)
    if fields.get("category") == ["rel. pn."]:
        # dt is the feminine singular and the plural.
        return
    if fields.get("form") != ["inf."]:
        if letters in ("t", "t=", "tm", "ht"):
            fields["number"] = [{"t": "sg.", "tm": "du."}.get(letters, "pl.")]
        found = {gender.strip().rstrip(".") for gender in genders} & {"m", "f"}
        if fields.get("category") == ["adj."] or "form" in fields:
            fields["gender"] = ["f." if letters.startswith(("t", "ht")) else "m."]
        elif len(found) == 1 and fields.get("category") != ["num."]:
            fields["gender"] = [found.pop() + "."]
    if letters in ("m", "tm"):
        fields["state"] = ["abs."]
    if vowel := re.fullmatch(r"&([uia])", ending):
        fields["case"] = [{"u": "nom.", "i": "gen.", "a": "acc."}[vowel[1]]]


def filled(fields: dict, known: dict) -> dict:
    """``fields`` with what ``known`` (``from_analysis``) adds to the groups that are still empty."""
    if fields.get("category") and known.get("category") and not set(fields["category"]) & set(known["category"]):
        known = {key: value for key, value in known.items()
                 if key not in GROUPS or key in ("gender", "number", "state", "case")}
    if "encl. -n" in fields.get("enclitic", []):
        # On a verb ~n can be either. The reviewer has said which.
        known = {key: value for key, value in known.items() if key != "energic"}
    result = {**known, **{key: value for key, value in fields.items() if value}}
    order = groups_of(result)[0]
    return {key: value for key, value in result.items() if key not in GROUPS or key in order}


def contradictions(fields: dict, known: dict) -> list[str]:
    """Where POS says something else than the analysis."""
    def differ(key):
        said, marked = (item.get(key, []) for item in (fields, known))
        if key == "form" and marked != ["pass. ptcpl."]:
            # Only :pass shows the voice of a participle.
            said, marked = ([re.sub(r"^(?:act|pass)\. ", "", value) for value in values] for values in (said, marked))
        # Common gender and masculine or feminine do not exclude each other.
        common = key.endswith("gender") and "c." in {*said, *marked}
        return said and marked and said != ["?"] and not common and not set(said) & set(marked)

    def disagree(what, marked, said):
        return f"The analysis {what} {marked}, but POS says {said.removesuffix('.')}. Correct one of the two."

    result = [disagree("marks", "/".join(known[key]), "/".join(fields[key]))
              for key in ("stem", "form") if differ(key)]
    deverbal = known.get("form", [""])[0].endswith(("inf.", "ptcpl."))
    if differ("category") and "vb" in {*fields["category"], *known["category"]} and not deverbal:
        result.append(disagree("or the lexeme is", "/".join(known["category"]), "/".join(fields["category"])))
    if "suffix" in known and fields.get("state") == ["abs."] and not {"vb", "num.", "adj."} & {*fields["category"]}:
        result.append("A noun with a suffix is in the construct state (cstr.), but POS says abs. Correct one of the two.")
    said, marked = (written_suffix(item).removesuffix("suff.").strip() for item in (fields, known))
    if "suffix" in known and "suffix" not in fields:
        result.append(f"The analysis has the suffix {marked}, but POS does not name it.")
    elif "suffix" in fields and "suffix" not in known:
        result.append(f"POS names the suffix {said}, but the analysis does not mark it.".replace("  ", " "))
    elif any(map(differ, SUFFIX)):
        result.append(disagree("has the suffix", marked, said))

    def after_tilde(item):
        # An -n on a verb can be the enclitic too, so only the letters are compared.
        return {value.rpartition("-")[2] for key in ("energic", "directive", "enclitic") for value in item.get(key, [])}

    said, marked = after_tilde(fields), after_tilde(known)
    result += [f"The analysis has ~{letters}, but POS does not name it." for letters in sorted(marked - said)]
    result += [f"POS names an attached -{letters}, but the analysis has no ~{letters}."
               for letters in sorted(said - marked)]
    return result


def lexeme_facts(items: list[dict]) -> tuple[str, str, set[str]]:
    """Headword, class and genders of the lexeme of an analysis, for ``from_analysis``."""
    lexicon = default_lexicon()
    document = lexicon.documents.get(lexicon.current(items[0].get("id", ""))) if len(items) == 1 else None
    if not document:
        return "", "", set()
    senses = [sense for sense in document.get("senses", []) if not sense.get("retired")
              and items[0].get("sense", sense["id"]) == sense["id"]]
    kinds = {sense["pos"] for sense in senses if "pos" in sense}
    return (dulat_headword(document), kinds.pop() if len(kinds) == 1 else "",
            {gender for sense in senses for gender in sense.get("gender", [])})


def known_of(part: dict) -> dict:
    return from_analysis(part["analysis"], *lexeme_facts(part.get("lexemes", [])))


def word_of(part: dict) -> dict:
    """One word of an analysis for an editor: what its POS says, what its analysis and lexeme add, and where the
    two disagree."""
    fields, unread = parse(part["pos"])
    known = known_of(part)
    full = filled(fields, known)
    return {"fields": fields, "unread": unread,
            "suggested": {key: value for key, value in full.items() if key not in fields},
            "problems": contradictions(full, known) if fields and part["analysis"] else []}


def followed(part: dict, before: dict) -> str:
    """The POS after its analysis or lexeme was changed from those of ``before``. What it had from them is taken from
    the new ones. What the reviewer chose stays, unless the change says something else about the same thing."""
    fields, unread = parse(part["pos"])
    known, old = known_of(part), known_of(before)
    if unread or known == old:
        return part["pos"]

    def stays(key, value):
        if key not in known:
            # The gender of a noun came from its lexeme. Another one that says nothing does not make it wrong.
            return value != old.get(key) or key == "category" or key == "gender" and "person" not in fields
        return value != old.get(key) and (known[key] == old.get(key) or value == ["?"] or bool({*value} & {*known[key]}))

    return render(filled({key: value for key, value in fields.items() if stays(key, value)}, known))


def problems(part: dict) -> list[tuple[str, str]]:
    """Severity and text of what is wrong with the POS of one word."""
    text = part["pos"].strip()
    # A number in figures has a category of its own. The linter checks that no other word has it.
    if text in ("", "numeric"):
        return []
    word = word_of(part)
    if word["unread"]:
        return [("warning", f"POS “{text}”: “{word['unread']}” is not in the list of categories.")]
    # An editor shows what POS leaves out as a suggestion. In a file it is missing.
    result = [("warning", message) for message in contradictions(word["fields"], known_of(part))
              if part["analysis"]]
    if (analysis := modern_n(part["analysis"])) != part["analysis"]:
        result.append(("warning", f"Write the -n before the suffix separately: “{analysis}”."))
    if (canonical := render(word["fields"])) != text:
        result.append(("warning", f"Write POS as “{canonical}”."))
    if left := missing(word["fields"]):
        names = [({**GROUPS, **SUFFIX}[key].name.lower() + (" of the suffix" if key in SUFFIX else "")) for key in left]
        result.append(("info", f"POS does not say: {', '.join(names)}."))
    return result


def description() -> dict:
    """The list of categories for an editor."""
    def group(item: Group) -> dict:
        return {"name": item.name, "values": item.values, "unknown": item.unknown}

    return {
        "category": group(ANY_CATEGORY),
        "categories": {key: {"name": item.name, "section": item.section, "groups": item.groups}
                       for key, item in CATEGORIES.items()},
        "groups": {key: group(item) for key, item in GROUPS.items()},
        "forms": FORMS,
        "suffix": {key: group(item) for key, item in SUFFIX.items()},
        "energic": ENERGIC, "directive": DIRECTIVE, "enclitic": ENCLITICS,
    }
