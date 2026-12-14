"""Reading what DULAT, LUPT and EUPT say about a word's part of speech."""

import json
import sqlite3

import pytest

from agent.lexicon.evidence import dulat_parts, dulat_reference, eupt_reading, read_dulat, read_eupt


@pytest.mark.parametrize("pos, parts", [
    ("n. m.", [("noun", "noun", ["m"])]),
    ("n. m., n. f.", [("noun", "noun", ["f", "m"])]),
    ("adj. /n.", [("adjective", "adjective", []), ("noun", "noun", [])]),
    ("n. m., PN", [("noun", "noun", ["m"]), ("proper_name", "personal_name", [])]),
    ("DN, element", [("proper_name", "divine_name", [])]),
    ("GN", [("gentilic", "gentilic", [])]),
    ("pers. pn. m., pers. pn. f.", [("pronoun", "pronoun", ["f", "m"])]),
    ("deictic adv. functor", [("functor", "functor", [])]),
    ("?", []), ("→", []), ("", []),
])
def test_dulat_parts_of_speech(pos, parts):
    assert dulat_parts(pos) == parts


@pytest.mark.parametrize("text, reference", [
    ("<b>ảpk</b>, 3.33:7; see <i>ảpq</i>.", ("see", "ảpq", "")),
    ("<b>ỉ (II)</b> see <b>ỉy</b>.", ("see", "ỉy", "")),
    ("<b>ảbdʕn</b>, cf. <b>ʕbdʕn</b>.", ("cf.", "ʕbdʕn", "")),
    ("<b>x</b> see <i>mlk</i> (II).", ("see", "mlk", "II")),
    ("<b>x</b> see <b>mlk (I)</b>.", ("see", "mlk", "I")),
    ("<b>*/g-p-r/</b> Cf. <i>gpr</i> .", ("cf.", "gpr", "")),
    ("<b>amḥt</b> see /m-ḥ-y/", ("see", "/m-ḥ-y/", "")),
    ("<b>mrmr</b>, see /m-r(-r)/ (II).", ("see", "/m-r(-r)/", "II")),
    ("<b>mdll</b>, cf. /d-l-l/.", ("cf.", "/d-l-l/", "")),
    ("<b>dkym</b> see / <b>d-k(-k)/ </b>", ("see", "d-k(-k)/", "")),
    ("<b>mdḫ</b>, 4.783:7, allog. of <i>midḫ</i> (Bordreuil).", ("see", "midḫ", "")),
    ("<b>mlk</b> n. m. king", None),
])
def test_a_dulat_cross_reference(text, reference):
    assert dulat_reference(text) == reference


@pytest.mark.parametrize("label, reading", [
    ("Präp.", ("preposition", None)), ("Gen.m.Sg.", ("noun", "m")), ("*.f.Sg.", ("noun", "f")),
    ("Adj. Akk.m.Pl. St.cs.", ("adjective", "m")), ("GN Gen.f.Sg.", ("divine_name", "f")),
    ("G-PKK 3.m.Sg.", ("verb", None)), ("Š-SK", ("verb", None)), ("Pers.Pron.", ("pronoun", None)),
    ("Affirmationspart.", ("particle", None)), ("Kardinalzahl", ("numeral", None)), ("", None),
])
def test_eupt_labels(label, reading):
    assert eupt_reading(label) == reading


def test_the_readers_take_the_local_copies(tmp_path):
    cache = tmp_path / "dulat.sqlite"
    with sqlite3.connect(cache) as connection:
        connection.execute("CREATE TABLE entries (entry_id INTEGER, data TEXT, page_from TEXT, page_to TEXT)")
        connection.execute("INSERT INTO entries VALUES (502, ?, 'p.86', 'p.86')",
                           (json.dumps({"lemma": "ảpq", "homonym": None, "pos": "n. m.", "text": "<b>ảpq</b>"}),))
    assert read_dulat(cache) == {"502": {"lemma": "ảpq", "homonym": "", "pos": "n. m.", "text": "<b>ảpq</b>",
                                         "page": "86"}}

    glossary = tmp_path / "lupt.xml"
    glossary.write_text(
        '<TEI xmlns="http://www.tei-c.org/ns/1.0" xmlns:e="http://sub.uni-goettingen.de/edxml#"><text><body>'
        '<entry xml:id="d2e3"><form><term><e:w>bˁl</e:w> II</term></form><sense xml:id="bˁl-II-1"/></entry>'
        '<entry xml:id="d2e9"><form><term><e:w>tpky</e:w></term></form><gramGrp/></entry>'
        '</body></text></TEI>', encoding="utf-8")
    pages = tmp_path / "html"
    pages.mkdir()
    word = '<span class="ling_information"><span class="morph">{}</span>\n<span class="lem">{}</span></span>'
    (pages / "KTU_1.14_philology.html").write_text(
        word.format("Gen.m.Sg.", "lemma:d2e3") + word.format("Gen.m.Sg.", "lemma:d2e3")
        + word.format("Adj. Gen.m.Sg.", "lemma:d2e9 lemma:d2e3"), encoding="utf-8")
    assert read_eupt(glossary, pages) == {
        "bˁl-II": {"Adj. Gen.m.Sg.": 1, "Gen.m.Sg.": 2},
        "tpky": {"Adj. Gen.m.Sg.": 1},
    }
