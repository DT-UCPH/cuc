"""The POS field: one list of categories in one order, and what the analysis says about them."""

from pathlib import Path
import re

import pytest

from agent.annotations import pos
from agent.annotations.lexemes import categories
from agent.annotations.pos import (
    CATEGORIES, FORMS, FUNCTION_WORDS, GROUPS, OLD_LABELS, contradictions, description, filled, followed,
    from_analysis, missing, parse, problems, render, word_of)

CONVENTIONS = Path(__file__).resolve().parents[1] / "lexicon_and_grammar/tagging_conventions_cuc.md"


def part(analysis, text, lexemes=()):
    return {"analysis": analysis, "pos": text, "gloss": "", "lexemes": list(lexemes)}


@pytest.mark.parametrize("text", [
    "n. m. sg. cstr. gen. + 3 f. sg. suff.",
    "n. m. pl. tant. abs. gen./acc.",
    "n. f. sg. cstr. case? voc. + 1 c. sg. suff.",
    "n./adj. m. sg. abs. nom.",
    "num. card. m. sg. abs. acc.",
    "DN/TN gender? sg. abs. gen.",
    "vb G suffc./impv. 2 m. sg.",
    "n. m. sg. abs. nom. + encl. -m + encl. -m",
    "vb G prefc. pret./juss. 3 m. sg. + energic -n + 3 m. sg. suff. + encl. -m",
    "vb G/D prefc. prefix? 2 m./f. sg.",
    "vb G suffc. 3 m. sg.",
    "vb G impv. leng. m. sg.",
    "vb Š act. ptcpl./pass. ptcpl. m. sg. abs. nom.",
    "vb G inf. abs. loc.",
    "vb stem? form?",
    "pers. pn. 1 c. sg. nom.",
    "neg. exist.",
    "prep./conj./adv.",
    "prep. + 1 c. sg. suff. + encl. -n",
    "n. f. sg. abs. acc. + dir. -h",
    "encl. -m",
    "3 m./f. number? suff.",
    "category?",
])
def test_a_pos_in_the_right_form_is_read_and_written_unchanged(text):
    fields, unread = parse(text)
    assert not unread
    assert render(fields) == text


@pytest.mark.parametrize("old, new", [
    ("vb S\u030c act./pass. ptcpl. m. sg. abs. nom.", "vb Š act. ptcpl./pass. ptcpl. m. sg. abs. nom."),
    ("dem./pers. pn.", "dem. pn."),
    ("vb G prefc. 3 m. sg. juss.", "vb G prefc. juss. 3 m. sg."),
    ("vb Š prefc. 3 f. sg. (juss.)", "vb Š prefc. juss. 3 f. sg."),
    ("vb G impv. 2 f. sg.", "vb G impv. f. sg."),
    ("vb Dt prefc. 3 m. pl.", "vb tD prefc. 3 m. pl."),
    ("vb G ptcpl. m. sg. abs. acc.", "vb G act. ptcpl./pass. ptcpl. m. sg. abs. acc."),
    ("vb G impv. m. du./pl.", "vb G impv. m. du./pl."),
    ("n. m. sg. abs. gen", "n. m. sg. abs. gen."),
    ("n. f. abs. nom. sg. / du.", "n. f. sg./du. abs. nom."),
    ("det. or rel. functor", "rel. pn."),
    ("Subordinating / completive functor", "compl."),
    ("conj. / interr. functor", "conj./interr."),
    ("num. or adj. m. sg. abs. gen.", "adj./num. m. sg. abs. gen."),
    ("dem. f. sg.", "dem. pn. f. sg."),
    ("prep. + encl. -n + 1 c. sg. suff.", "prep. + 1 c. sg. suff. + encl. -n"),
    ("vb G prefc. 3 m. sg. + energic-n + suff.", "vb G prefc. 3 m. sg. + energic -n + suff."),
])
def test_an_older_pos_is_read_and_written_in_the_present_form(old, new):
    fields, unread = parse(old)
    assert not unread
    assert render(fields) == new
    assert ("warning", f"Write POS as “{new}”.") in problems(part("", old)) or old == new


def test_text_outside_the_list_is_kept_and_reported():
    fields, unread = parse("n. m. sg. abs. nom. (?)")
    assert unread == "(?)" and render(fields) == "n. m. sg. abs. nom."
    assert parse("functor") == ({}, "functor")
    assert problems(part("p", "functor")) == [
        ("warning", "POS “functor”: “functor” is not in the list of categories.")]
    assert problems(part("p", "")) == []


def test_everything_that_is_not_said_is_named():
    assert missing(parse("vb")[0]) == ["stem", "form"]
    assert missing(parse("vb G prefc. 3 m. sg.")[0]) == ["prefix"]
    assert missing(parse("vb G prefc. prefix? 3 m. sg.")[0]) == []
    # What only one of two alternatives has is not demanded.
    assert missing(parse("vb G suffc./impv. m. sg.")[0]) == []
    assert missing(parse("adj./prep.")[0]) == []
    assert missing(parse("n. m. sg. cstr. nom. + suff.")[0]) == ["suffix_person", "suffix_gender", "suffix_number"]
    assert ("info", "POS does not say: case, number of the suffix.") in problems(
        part("mlk/+h", "n. m. sg. cstr. + 3 m. suff."))


@pytest.mark.parametrize("analysis, lexeme, expected", [
    ("mlk(I)/+h=", ("mlk (I)", "noun", ["m"]), "n. m. cstr. + 3 f. sg. suff."),
    ("am(t(I)/t", ("ảmt (I)", "noun", ["f"]), "n. f. sg."),
    ("am(t(I)/t=", ("ảmt (I)", "noun", ["f"]), "n. f. pl."),
    ("ks(u/&i", ("ksủ", "noun", ["m"]), "n. m. gen."),
    ("dl/t", ("dl", "adjective", []), "adj. f. sg."),
    ("arṣ/~h", ("ảrṣ", "noun", ["f"]), "n. f. + dir. -h"),
    ("bn(I)/", ("bn (I)", "noun", ["m", "f"]), "n."),
    ("bˤl(II)/", ("bʕl (II)", "divine_name", ["m"]), "DN m."),
    ("l(II)", ("l (II)", "adverb", []), "neg."),
    ("hm(II)", ("hm (II)", "conjunction", []), "conj./interr."),
    ("ank", ("ảnk", "pronoun", []), "pers. pn. 1 c. sg. nom."),
    ("hw&t", ("hw", "pronoun", []), "pers. pn. 3 m. sg. obl."),
    ("d/t", ("d", "pronoun", []), "rel. pn."),
    ("ṯṯ/", ("ṯṯ", "numeral", ["f"]), "num."),
    ("ˤm(I)~n+y", ("ʕm (I)", "preposition", []), "prep. + 1 c. sg. suff. + encl. -n"),
    ("~m", ("-m (II)", "particle", []), "encl. -m"),
    ("!y!rgm[~n", (), "vb G prefc. 3 m. sg. + energic -n"),
    ("!y!šql[:w", (), "vb G prefc. 3 m. pl."),
    # The long form of the masculine, but the feminine plural has the -n in every form.
    ("!t!qtl[n", (), "vb G prefc."),
    ("!y!qtl[n", (), "vb G prefc. long 3 m."),
    ("!t==!qtl[n", (), "vb G prefc. long 2 f. sg."),
    ("!t!qtl[n=", (), "vb G prefc. 2 f. pl."),
    ("qtl[y", (), "vb G suffc. 1 c. du."),
    ("il(t(I)/&ht", ("ỉlt (I)", "noun", ["f"]), "n. f. pl."),
    # The noun and the functor have the same headword.
    ("in/", ("ỉn", "noun", ["m"]), "n. m."),
    ("in", ("ỉn", "noun", ["m"]), "neg. exist."),
    ("d/t", ("d", "pronoun", []), "rel. pn."),
    ("in/~m~m", ("ỉn", "noun", ["m"]), "n. m. + encl. -m + encl. -m"),
    ("!t!qtl[", (), "vb G prefc."),
    ("!(ʔ&i!šty[~n+h", (), "vb G prefc. 1 c. sg. + energic -n + 3 m. sg. suff."),
    ("!t!l(ʔ&u(y(I)[~(n&a+(h&n", (), "vb G prefc. + energic -n + 3 m. sg. suff."),
    ("!t==!(ʔ&arš[+n=", (), "vb G prefc. 2 f. sg. + 1 c. sg. suff."),
    ("ydˤ(I)[t=+k=", (), "vb G suffc. 2 m. sg. + 2 f. sg. suff."),
    ("mḫṣ[", (), "vb G suffc. 3"),
    ("!!mḫṣ[~n", (), "vb G impv. + energic -n"),
    ("!!ˤdb[/~n+(h&n", (), "vb G inf. cstr. + energic -n + 3 m. sg. suff."),
    ("!!qtl[/~n", (), "vb G inf. + encl. -n"),
    ("!!ḥš(I)[/+k", (), "vb G inf. cstr. + 2 m. sg. suff."),
    ("!y!]š]]t]kn[", (), "vb Št prefc. 3 m. sg."),
    ("!t!](š&ṯ]ṯb[", (), "vb Š prefc."),
    ("!t!(]n](ʔ&adm[", (), "vb N prefc."),
    ("!y!mḥ(y[:pass", (), "vb Gpass prefc. 3 m. sg."),
    ("!y!kll[:d~n+h", (), "vb D prefc. 3 m. sg. + energic -n + 3 m. sg. suff."),
    ("š(ʔ&ib[/t=", (), "vb G act. ptcpl. f. pl."),
    ("!m!rgm[:d/", (), "vb D act. ptcpl. m."),
    ("hrg[:pass/", (), "vb G pass. ptcpl. m."),
    # The spelling of the automatic parser and of older analyses.
    ("!y!kbd[:d+nh", (), "vb D prefc. 3 m. sg. + energic -n + 3 m. sg. suff."),
    ("", (), ""),
    ("", ("mlk (I)", "noun", ["m"]), ""),
])
def test_the_analysis_and_the_lexeme_fill_what_they_say(analysis, lexeme, expected):
    known = from_analysis(analysis, *lexeme)
    assert render(known) == expected


def test_an_enclitic_n_on_a_verb_is_not_named_twice():
    known = from_analysis("!(ʔ&i!(ʔḫd[~n")
    assert render(filled(parse("vb G prefc. 1 c. sg. + encl. -n")[0], known)) == "vb G prefc. 1 c. sg. + encl. -n"


def test_what_a_reviewer_wrote_is_kept_when_the_rest_is_filled():
    known = from_analysis("mlk(I)/+h", "mlk (I)", "noun", ["m"])
    assert render(filled(parse("n. case?")[0], known)) == "n. m. cstr. case? + 3 m. sg. suff."
    # Another category takes only what it has itself.
    assert render(filled(parse("prep.")[0], known)) == "prep. + 3 m. sg. suff."
    assert render(filled(parse("adj. f.")[0], known)) == "adj. f. cstr. + 3 m. sg. suff."


@pytest.mark.parametrize("analysis, text, expected", [
    ("mlk/+h", "n. m. sg. cstr. nom. + 3 f. sg. suff.",
     ["The analysis has the suffix 3 m. sg., but POS says 3 f. sg. Correct one of the two."]),
    ("mlk/+h", "n. m. sg. cstr. nom.", ["The analysis has the suffix 3 m. sg., but POS does not name it."]),
    ("mlk/", "n. m. sg. cstr. nom. + 3 f. sg. suff.",
     ["POS names the suffix 3 f. sg., but the analysis does not mark it."]),
    ("mlk/+h", "n. m. sg. cstr. nom. + 3 m./f. sg. suff.", []),
    ("mlk/+h", "n. m. sg. cstr. nom. + person? gender? number? suff.", []),
    ("!y!qtl[:d", "vb G prefc. 3 m. sg.", ["The analysis marks D, but POS says G. Correct one of the two."]),
    ("qtl[", "vb G prefc. 3 m. sg.",
     ["The analysis marks suffc., but POS says prefc. Correct one of the two."]),
    ("qtl[/", "vb G pass. ptcpl. m. sg. abs. nom.", []),
    ("g/+hm=", "n. m. du. cstr. acc. + 3 m. du. suff.", []),
    ("!y!qtl[~n", "vb G prefc. 3 m. sg. + encl. -n", []),
    ("!y!qtl[~n", "vb G prefc. 3 m. sg.", ["The analysis has ~n, but POS does not name it."]),
    ("qtl[:pass/", "vb G act. ptcpl. m. sg. abs. nom.",
     ["The analysis marks pass. ptcpl., but POS says act. ptcpl. Correct one of the two."]),
    ("qtl[", "n. m. sg. abs. nom.",
     ["The analysis or the lexeme is vb, but POS says n. Correct one of the two."]),
    ("mlk/+h", "n. m. sg. abs. nom. + 3 m. sg. suff.",
     ["A noun with a suffix is in the construct state (cstr.), but POS says abs. Correct one of the two."]),
    ("mlk/", "n. m. sg. abs. nom. + encl. -m",
     ["POS names an attached -m, but the analysis has no ~m."]),
])
def test_analysis_and_pos_have_to_agree(analysis, text, expected):
    assert contradictions(parse(text)[0], from_analysis(analysis)) == expected


@pytest.mark.parametrize("before, after, old, new", [
    # The suffix follows the analysis, the case is the reviewer's.
    ("mlk/+h", "mlk/+h=", "n. m. sg. cstr. gen. + 3 m. sg. suff.", "n. m. sg. cstr. gen. + 3 f. sg. suff."),
    ("mlk/+h", "mlk/", "n. m. sg. cstr. gen. + 3 m. sg. suff.", "n. m. sg. gen."),
    # The change says something else than the reviewer did.
    ("mlk/", "mlk/+h", "n. m. sg. abs. gen.", "n. m. sg. cstr. gen. + 3 m. sg. suff."),
    ("!t!qtl[", "!y!qtl[", "vb G prefc. juss. 3 f. sg.", "vb G prefc. juss. 3 m. sg."),
    ("!y!qtl[", "!y!qtl[n", "vb G prefc. juss. 3 m. pl.", "vb G prefc. long 3 m. pl."),
    ("qtl[+h", "qtl[+h=", "vb G suffc./impv. 2 m. sg. + 3 m. sg. suff.", "vb G suffc./impv. 2 m. sg. + 3 f. sg. suff."),
    ("!y!qtl[", "!t=!qtl[:d", "vb G prefc. juss. 3 m. sg.", "vb D prefc. juss. 2 m. sg."),
    ("!y!qtl[", "!!qtl[", "vb G prefc. juss. 3 m. sg.", "vb G impv."),
    # Nothing changes that the analysis does not speak of.
    ("mlk/", "mlk(I)/", "n. m. sg. abs. (?)", "n. m. sg. abs. (?)"),
    ("mlk/", "mlk(I)/", "n. m. sg. abs. nom.", "n. m. sg. abs. nom."),
    ("", "!y!qtl[", "", "vb G prefc. 3 m. sg."),
])
def test_pos_follows_a_change_of_the_analysis(before, after, old, new):
    assert followed(part(after, old), part(before, "")) == new


def test_the_gender_of_a_noun_stays_when_the_new_lexeme_says_nothing_about_it(monkeypatch):
    facts = {"noun": ("mlk (I)", "noun", {"m"}), "name": ("mlk", "divine_name", set()), "": ("", "", set())}
    monkeypatch.setattr(pos, "lexeme_facts", lambda items: facts[items[0] if items else ""])
    for lexemes, expected in ((["name"], "DN m. sg. cstr. gen."), ([], "n. m. sg. cstr. gen.")):
        assert followed(part("mlk/", "n. m. sg. cstr. gen.", lexemes), part("mlk/", "", ["noun"])) == expected


def test_a_file_has_to_name_what_the_analysis_has():
    assert problems(part("mlk/+h", "n. m. sg. cstr. nom.")) == [
        ("warning", "The analysis has the suffix 3 m. sg., but POS does not name it.")]
    assert problems(part("mlk/~m", "n. m. sg. abs. nom.")) == [
        ("warning", "The analysis has ~m, but POS does not name it.")]
    assert not problems(part("!y!qtl[~n", "vb G prefc. juss. 3 m. sg. + encl. -n"))


def test_an_editor_gets_what_is_said_and_what_can_be_added():
    word = word_of(part("mlk/+h", "n. m. sg. gen."))
    assert word["fields"] == {"category": ["n."], "gender": ["m."], "number": ["sg."], "case": ["gen."]}
    assert word["suggested"] == {"state": ["cstr."], "suffix": ["suff."], "suffix_person": ["3"],
                                 "suffix_gender": ["m."], "suffix_number": ["sg."]}
    assert word["problems"] == []
    assert word_of(part("mlk/+h", "n. m. sg. cstr. gen. + 3 f. sg. suff."))["problems"]


def test_the_spelling_of_n_before_a_suffix():
    assert ("warning", "Write the -n before the suffix separately: “!y!qtl[~n+(h&n”.") in problems(
        part("!y!qtl[+nn", "vb G prefc. long 3 m. sg. + energic -n + 3 m. sg. suff."))
    assert problems(part("!y!qtl[~n+(h&n", "vb G prefc. long 3 m. sg. + energic -n + 3 m. sg. suff.")) == []


def test_the_lists_agree_with_each_other_and_with_the_conventions():
    for labels in (FUNCTION_WORDS.values(), OLD_LABELS.values()):
        for label in labels:
            fields, unread = parse(label)
            assert not unread and render(fields) == render(parse(render(fields))[0])
    assert all(key in GROUPS for item in CATEGORIES.values() for key in item.groups)
    assert set(FORMS) == set(GROUPS["form"].values)

    text = CONVENTIONS.read_text(encoding="utf-8")
    section = text.partition("## Parts of speech and their categories")[2].partition("\n## ")[0]
    for name in [*CATEGORIES, *pos.ENERGIC, *pos.DIRECTIVE, *pos.ENCLITICS]:
        assert f"`{name}`" in section, name
    for group in GROUPS.values():
        for value in group.values:
            assert re.search(rf"`[^`]*{re.escape(value)}[^`]*`", section), value
        assert not group.unknown or f"`{group.unknown}`" in section
    # Every whole POS among the examples is in the right form.
    for example in re.findall(r"`((?:n\.|num\.|vb|prep\.|pers\. pn\.|dem\. pn\.) [^`]+)`", text):
        fields, unread = parse(example)
        assert not unread and render(fields) == example, example


def test_an_editor_gets_every_group_of_the_list():
    shown = description()
    assert set(shown["categories"]) == set(shown["category"]["values"])
    assert {key for item in shown["categories"].values() for key in item["groups"]} <= set(shown["groups"])
    assert shown["groups"]["case"]["values"]["gen."] == "Genitive"


def test_a_word_with_two_classes_can_have_a_lexeme_of_either():
    assert categories("adj./num. m. sg.") == categories("num./adj. m. sg.") == {"adjective", "numeral"}
    assert categories("n./adj. m. sg.") == {"noun", "adjective"}
    assert categories("vb G/D suffc. 3 m. sg.") == {"verb"}
