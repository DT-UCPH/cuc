"""Linking the lexicon to the glossary of CARTU, and the semantic categories that come with it."""

import json
from pathlib import Path

import pytest

from agent.lexicon.books import Dulat
from agent.lexicon.cartu import DECISIONS, analysed_lines, link_glossary, read_glossary
from agent.lexicon.model import check_lexicon, format_lexeme, semantic_categories
from agent.lexicon.moves import apply_moves


def lexeme(identifier, lemma, gloss, pos="noun", dulat=None, **values):
    return {"id": identifier, "language": "ugaritic", "lemma": lemma, "pos": pos,
            "senses": [{"id": f"{identifier}-1", "decided": "auto", "gloss": {"en": gloss}}],
            "sources": [{"source": "dulat", "key": dulat, "label": lemma, "decided": "auto"}] if dulat else [], **values}


def entry(key, lemma, senses, categories, **values):
    return {"key": key, "page": int(key.split(":")[0]), "lemma": lemma, "headword": lemma,
            "senses": [{"gloss": gloss, "citations": [{"cartu": "B I.i.1", "ktu": place} for place in places],
                        **({"stem": stem} if stem else {})} for gloss, stem, *places in senses],
            "categories": [item if isinstance(item, dict) else {"number": item} for item in categories], **values}


def link(documents, *entries, dulat=None, lines=None, decisions=None, unlinked=None):
    documents = {document["id"]: document for document in documents}
    unlinked = {} if unlinked is None else unlinked
    link_glossary(documents, unlinked, {"entries": list(entries)}, dulat or {}, lines or {}, decisions or {})
    return documents, unlinked["entries"]


def categories(document):
    return {item["number"]: item["decided"] for item in document.get("categories", [])}


def test_the_line_and_the_gloss_choose_between_homonyms():
    documents, _ = link(
        [lexeme("ULR-00001", "ym", "day", dulat="1", homonym="I"), lexeme("ULR-00002", "ym", "sea", dulat="2", homonym="II")],
        entry("143:19", "ym", [("sea", "", ["1.3", "II", 7])], [13, 15]),
        entry("143:20", "ym", [("day", "", ["1.4", "VI", 24])], [7]),
        dulat={"1": Dulat(lemma="ym", citations={("1.4", "VI", 24)}), "2": Dulat(lemma="ym")},
        # DULAT does not cite the line, but an analysis names the lexeme there.
        lines={"ULR-00002": {("1.3", "II", 7)}})
    assert categories(documents["ULR-00001"]) == {7: "auto"}
    assert categories(documents["ULR-00002"]) == {13: "auto", 15: "auto"}
    assert documents["ULR-00002"]["sources"][-1] == {
        "source": "cartu", "key": "143:19", "label": "ym", "page": "143", "decided": "auto", "by": "link-cartu",
        "evidence": "1 KTU line in common; same gloss"}


def test_a_category_of_a_name_goes_to_the_name():
    documents, _ = link(
        [lexeme("ULR-00001", "špš", "sun", dulat="1"), lexeme("ULR-00002", "špš", "Šapšu, the sun goddess", "proper_name", dulat="1")],
        entry("172:20", "špš", [("sun", "", ["1.3", "V", 17]), ("Shapshu (goddess)", "", ["1.6", "I", 9])],
              [{"number": 12}, {"number": 16, "of": "word"}, {"number": 66, "of": "name"}]),
        dulat={"1": Dulat(lemma="špš", citations={("1.3", "V", 17), ("1.6", "I", 9)}, glosses=("sun", "goddess"))})
    assert categories(documents["ULR-00001"]) == {12: "auto", 16: "auto"}
    assert categories(documents["ULR-00002"]) == {12: "auto", 66: "auto"}


def test_what_is_doubtful_is_left_for_a_person():
    documents, unlinked = link(
        [lexeme("ULR-00001", "ảln", "oak", dulat="1"), lexeme("ULR-00002", "bk", "jug", dulat="2"), lexeme("ULR-00003", "gd", "sinew", dulat="3")],
        entry("125:13", "ʾaln", [("plain", "", ["1.12", "I", 20])], [13]),
        entry("130:21", "bk", [("weeping", "")], [62]),
        entry("132:7", "gd", [("sinew", "", ["1.17", "VI", 21])], [21, {"number": 60, "uncertain": True}]),
        entry("133:1", "gwl", [("see gl", "")], [5], see=["gl"]),
        dulat={"1": Dulat(lemma="ảln", citations={("1.12", "I", 20)}), "3": Dulat(lemma="gd", citations={("1.17", "VI", 21)})},
        decisions={"125:13": {"headword": "ʾaln", "otherMeaning": True}, "130:21": {"headword": "bk", "lexemes": [], "note": "another word"}})
    assert documents["ULR-00001"]["categories"][0]["note"] == "CARTU gives the word another meaning"
    assert categories(documents["ULR-00001"]) == {13: "review"}
    assert categories(documents["ULR-00002"]) == {}
    assert categories(documents["ULR-00003"]) == {21: "auto", 60: "review"}
    assert unlinked == [{"source": "cartu", "key": "130:21", "label": "bk", "page": "130", "decision": "no-lexeme", "by": "link-cartu"}]


def test_a_second_run_changes_nothing():
    glossary = entry("143:19", "ym", [("sea", "", ["1.3", "II", 7])], [13])
    dulat = {"1": Dulat(lemma="ym", citations={("1.3", "II", 7)})}
    documents, unlinked = link([lexeme("ULR-00001", "ym", "sea", dulat="1")], glossary, dulat=dulat)
    documents["ULR-00001"]["sources"].append({"source": "kwu", "key": "1:1", "decided": "auto"})
    first = format_lexeme(documents["ULR-00001"])
    documents, _ = link(documents.values(), glossary, dulat=dulat, unlinked={"entries": unlinked})
    assert format_lexeme(documents["ULR-00001"]) == first
    assert [item["source"] for item in documents["ULR-00001"]["sources"]] == ["dulat", "cartu", "kwu"]


def test_an_entry_that_a_person_decided_about_is_left_alone():
    glossary = entry("143:19", "ym", [("sea", "", ["1.3", "II", 7])], [13, 15])
    dulat = {"1": Dulat(lemma="ym", citations={("1.3", "II", 7)})}
    # Somebody confirmed one category and removed the other.
    documents, unlinked = link([lexeme("ULR-00001", "ym", "sea", dulat="1")], glossary, dulat=dulat)
    kept = documents["ULR-00001"]["categories"]
    kept[:] = [{**kept[0], "decided": "reviewed", "by": "Somebody"}]
    before = format_lexeme(documents["ULR-00001"])
    documents, _ = link(documents.values(), glossary, dulat=dulat)
    assert format_lexeme(documents["ULR-00001"]) == before
    # Somebody found that the glossary means no lexeme.
    person = {"source": "cartu", "key": "143:19", "decision": "no-lexeme", "by": "Somebody"}
    documents, unlinked = link([lexeme("ULR-00001", "ym", "sea", dulat="1")], glossary, dulat=dulat, unlinked={"entries": [person]})
    assert "categories" not in documents["ULR-00001"] and unlinked == [person]


def test_a_decision_must_name_an_entry_and_a_lexeme():
    with pytest.raises(ValueError, match="does not have: 1:1"):
        link([], decisions={"1:1": {"lexemes": []}})
    with pytest.raises(ValueError, match="ULR-00009 is not a lexeme"):
        link([], entry("1:1", "ym", [], []), decisions={"1:1": {"lexemes": ["ULR-00009"], "note": "x"}})


def test_the_lines_of_a_lexeme_come_from_the_reviewed_file_first(tmp_path):
    def write(path, document):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(document), encoding="utf-8")

    write(tmp_path / "annotations/KTU 1.1.json", {"annotations": [
        {"target": {"start": {"line": "KTU 1.1 II:3"}}, "alternatives": [{"parts": [{"lexemes": [{"id": "ULR-00001"}]}]}]}]})
    parsed = {"lines": [{"line": "KTU 1.2 5", "words": [{"alternatives": [{"lexemes": [{"id": "ULR-00002"}]}]}]}]}
    write(tmp_path / "auto_parsing/0.4.0/KTU 1.1.json", parsed)
    write(tmp_path / "auto_parsing/0.4.0/KTU 1.2.json", parsed)
    assert analysed_lines(tmp_path) == {"ULR-00001": {("1.1", "II", 3)}, "ULR-00002": {("1.2", "", 5)}}


def test_the_check_knows_the_categories(tmp_path):
    document = lexeme("ULR-00001", "ym", "sea", categories=[
        {"source": "cartu", "number": 78, "entry": "143:19", "decided": "auto"},
        {"source": "cartu", "number": 13, "entry": "143:20", "decided": "auto"}])
    document["sources"] = [{"source": "cartu", "key": "143:19", "decided": "auto"}]
    (tmp_path / "ULR-00001.json").write_text(format_lexeme(document), encoding="utf-8")
    assert [issue["message"] for issue in check_lexicon(tmp_path)] == [
        "Category 78 of cartu does not exist",
        "Category 13 of cartu names the entry 143:20, to which this lexeme has no link"]
    assert len(semantic_categories("cartu")) == 77


def test_a_merged_lexeme_gives_its_categories_up():
    given = {"source": "cartu", "number": 13, "entry": "143:19", "decided": "auto"}
    other = {**given, "number": 15}
    documents = {document["id"]: document for document in (
        lexeme("ULR-00001", "ym", "sea", categories=[given]), lexeme("ULR-00002", "ym", "sea", categories=[given, other]))}
    apply_moves(documents, [{"merge": "ULR-00002", "into": "ULR-00001", "note": "the same word"}], "Somebody")
    assert documents["ULR-00001"]["categories"] == [given, other]


def test_the_decisions_are_well_formed(tmp_path):
    decisions = json.loads(DECISIONS.read_text(encoding="utf-8"))
    for key, decision in decisions.items():
        assert decision["headword"], key
        assert ("note" in decision) == ("lexemes" in decision), key
        for identifier in decision.get("lexemes", []):
            assert (Path(__file__).parents[1] / "lexicon" / f"{identifier}.json").is_file(), identifier
    other = tmp_path / "other.json"
    other.write_text('{"version": 1, "source": "kwu"}', encoding="utf-8")
    with pytest.raises(ValueError, match="not an index of the glossary of CARTU"):
        read_glossary(other)
