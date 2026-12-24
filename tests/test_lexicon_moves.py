import json

import pytest

from agent.lexicon.__main__ import main
from agent.lexicon.model import check_lexicon, format_lexeme, read_lexicon
from agent.lexicon.moves import apply_moves


def lexeme(number, lemma, pos, *links, **fields):
    identifier = f"ULR-{number:05}"
    return {"id": identifier, "language": "ugaritic", "lemma": lemma, "pos": {"root": "verb"}.get(pos, pos),
            "senses": [{"id": f"{identifier}-1", "pos": pos, "gloss": {"en": lemma}, "decided": "auto"}],
            "sources": [{"source": source, "key": key, "decided": "auto", "confidence": 1.0,
                         "evidence": "only candidate for this lemma"} for source, key in links], **fields}


def lexicon(*documents):
    return {document["id"]: document for document in documents}


def test_a_link_moves_to_the_lexeme_the_article_is_about():
    documents = lexicon(lexeme(1, "bqʕ", "noun", ("dulat", "1"), ("lupt", "bqˁ")), lexeme(2, "/b-q-ʕ/", "root", ("dulat", "2")))
    assert apply_moves(documents, [{"move": [["lupt", "bqˁ"]], "to": "ULR-00002", "note": "a verb"}], "somebody") == []
    assert [link["key"] for link in documents["ULR-00001"]["sources"]] == ["1"]
    assert documents["ULR-00002"]["sources"][-1] == {
        "source": "lupt", "key": "bqˁ", "decided": "reviewed", "by": "somebody", "note": "a verb"}


def test_a_link_keeps_the_place_in_the_book_and_may_name_a_sense():
    documents = lexicon(lexeme(1, "a", "noun", ("dulat", "1"), ("kwu", "3:4")), lexeme(2, "/a/", "root"))
    documents["ULR-00001"]["sources"][1] |= {"label": "√a", "page": "3", "sense": "ULR-00001-1"}
    apply_moves(documents, [{"move": [["kwu", "3:4"]], "to": "ULR-00002-1", "note": "a verb", "uncertain": True}], "me")
    assert documents["ULR-00002"]["sources"] == [
        {"source": "kwu", "key": "3:4", "label": "√a", "page": "3", "sense": "ULR-00002-1", "decided": "review",
         "by": "me", "note": "a verb"}]


def test_links_without_a_lexeme_get_a_new_one():
    documents = lexicon(lexeme(1, "nkr", "adjective", ("dulat", "1"), ("lupt", "nkr-I"), ("kwu", "88:6")))
    identifier, = apply_moves(documents, [{
        "move": [["lupt", "nkr-I"], ["kwu", "88:6"]], "note": "a verb",
        "lexeme": {"language": "ugaritic", "lemma": "/n-k-r/", "pos": "root", "gloss": {"en": "to go away"}}}], "me")
    assert documents[identifier]["pos"] == "verb"
    assert [link["key"] for link in documents[identifier]["sources"]] == ["nkr-I", "88:6"]


def test_a_new_lexeme_may_be_spelled_as_the_old_one():
    documents = lexicon(lexeme(1, "bz", "noun", ("dulat", "1"), ("lupt", "bz")))
    moves = [{"move": [["lupt", "bz"]], "note": "plunder, not an udder",
              "lexeme": {"language": "ugaritic", "lemma": "bz", "pos": "noun", "gloss": {"en": "plunder"}}}]
    identifier, = apply_moves(documents, moves, "me")
    assert [link["key"] for link in documents[identifier]["sources"]] == ["bz"]
    assert apply_moves(documents, moves, "me") == []


def test_a_repeated_lexeme_redirects_to_the_other_and_gives_it_its_links():
    documents = lexicon(lexeme(1, "rbbt", "numeral", ("lupt", "rbbt"), ("ddd", "x"), variants=["ULR-00002", "ULR-00003"]),
                        lexeme(2, "rb(b)t", "numeral", ("dulat", "2"), ("ddd", "x"), variants=["ULR-00001"]),
                        lexeme(3, "rbt", "numeral", variants=["ULR-00001"]),
                        {"id": "ULR-00004", "mergedInto": "ULR-00001"})
    apply_moves(documents, [{"merge": "ULR-00001", "into": "ULR-00002", "note": "the same word"}], "me")
    assert documents["ULR-00001"] == {"id": "ULR-00001", "mergedInto": "ULR-00002", "note": "the same word"}
    assert documents["ULR-00004"]["mergedInto"] == "ULR-00002"
    assert [link["key"] for link in documents["ULR-00002"]["sources"]] == ["2", "x", "rbbt"]
    assert documents["ULR-00002"]["variants"] == ["ULR-00003"]
    assert documents["ULR-00003"]["variants"] == ["ULR-00002"]


def test_a_list_can_be_applied_again():
    documents = lexicon(lexeme(1, "a", "noun", ("lupt", "a")), lexeme(2, "/a/", "root"), lexeme(3, "b", "noun"))
    moves = [{"move": [["lupt", "a"]], "to": "ULR-00002", "note": "n"},
             {"merge": "ULR-00001", "into": "ULR-00003", "note": "n"}]
    apply_moves(documents, moves, "me")
    before = json.dumps(documents)
    apply_moves(documents, moves, "me")
    assert json.dumps(documents) == before


@pytest.mark.parametrize("move", [
    {"move": [["lupt", "missing"]], "to": "ULR-00001", "note": "n"},
    {"move": [["lupt", "a"]], "to": "ULR-00009", "note": "n"},
    {"move": [["lupt", "a"]], "to": "ULR-00001-7", "note": "n"},
    {"merge": "ULR-00001", "into": "ULR-00009", "note": "n"},
])
def test_a_list_with_a_mistake_is_refused(move):
    with pytest.raises(ValueError):
        apply_moves(lexicon(lexeme(1, "a", "noun", ("lupt", "a"))), [move], "me")


def test_the_command_rewrites_only_the_lexemes_that_change(tmp_path):
    folder = tmp_path / "lexicon"
    folder.mkdir()
    for document in (lexeme(1, "bk", "noun", ("dulat", "1"), ("lupt", "a")), lexeme(2, "/b-k/", "root", ("dulat", "2")),
                     lexeme(3, "b", "noun", ("dulat", "3"))):
        (folder / f"{document['id']}.json").write_text(format_lexeme(document), encoding="utf-8")
    moves = tmp_path / "moves.json"
    moves.write_text(json.dumps([{"move": [["lupt", "a"]], "to": "ULR-00002", "note": "a verb"}]), encoding="utf-8")
    untouched = (folder / "ULR-00003.json").stat().st_mtime_ns
    assert main(["move-links", str(moves), str(folder), "--by", "me"]) == 0
    assert check_lexicon(folder) == []
    assert len(read_lexicon(folder)["ULR-00002"]["sources"]) == 2
    assert (folder / "ULR-00003.json").stat().st_mtime_ns == untouched
