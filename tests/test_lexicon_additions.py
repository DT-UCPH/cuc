import json

import pytest

from agent.lexicon.__main__ import main
from agent.lexicon.additions import add_words
from agent.lexicon.model import check_lexicon, format_lexeme, read_lexicon


def article(key, label, page="527"):
    return {"key": key, "label": label, "page": page}


def lexeme(lemma, **fields):
    return {"language": "hurrian", "lemma": lemma, **fields}


HEAVEN = {"pos": "noun", "gloss": {"en": "heaven"}}


def ugaritic():
    return {"ULR-00001": {"id": "ULR-00001", "language": "ugaritic", "lemma": "kḥṯ", "pos": "noun", "sources": [],
                          "senses": [{"id": "ULR-00001-1", "pos": "noun", "decided": "auto"}]}}


def test_an_article_gives_a_lexeme_of_its_own_language():
    documents, unlinked = {}, {}
    identifier, = add_words(documents, unlinked, [
        {"source": "richter", "articles": [article("527b-571", "ḫwrn")],
         "lexeme": lexeme("ḫwrn", **HEAVEN, uncertain=["pos", "gloss"])}], "somebody")
    document = documents[identifier]
    assert (document["language"], document["lemma"], document["pos"]) == ("hurrian", "ḫwrn", "noun")
    assert document["uncertain"] == ["pos"]
    assert document["senses"] == [{"id": f"{identifier}-1", "pos": "noun", "gloss": {"en": "heaven"},
                                   "uncertain": ["pos", "gloss"], "decided": "auto", "by": "somebody"}]
    assert document["sources"] == [{"source": "richter", "key": "527b-571", "label": "ḫwrn", "page": "527",
                                    "decided": "auto", "by": "somebody"}]


def test_spellings_of_one_word_name_each_other():
    documents = {}
    one, other = add_words(documents, {}, [
        {"source": "richter", "articles": [article("1", "ḫwrn")], "lexeme": lexeme("ḫwrn", **HEAVEN, variants=["ḫủrn"])},
        {"source": "richter", "articles": [article("2", "ḫủrn")], "lexeme": lexeme("ḫủrn", **HEAVEN)}], "somebody")
    assert (documents[one]["variants"], documents[other]["variants"]) == ([other], [one])


def test_an_article_on_a_known_word_links_to_it():
    documents = ugaritic()
    made = add_words(documents, {}, [
        {"source": "richter", "articles": [article("528b-864", "kḥṯ")], "links": ["ULR-00001"], "note": "a loanword"}], "x")
    link, = documents["ULR-00001"]["sources"]
    assert (made, link["key"], link["decided"], link["note"]) == ([], "528b-864", "review", "a loanword")


def test_a_link_to_a_lexeme_that_does_not_exist_is_refused():
    with pytest.raises(ValueError, match="kḥṯ: ULR-00002"):
        add_words(ugaritic(), {}, [{"source": "richter", "articles": [article("1", "kḥṯ")], "links": ["ULR-00002"]}], "x")


def test_an_article_without_a_word_is_listed_with_the_reason():
    unlinked = {}
    add_words({}, unlinked, [{"source": "richter", "articles": [article("1", "ktž")], "decision": "not-a-lexeme", "note": "a misreading"}], "x")
    assert unlinked["entries"] == [{"source": "richter", "key": "1", "label": "ktž", "page": "527", "by": "x",
                                    "decision": "not-a-lexeme", "note": "a misreading"}]


def test_the_command_adds_each_word_once(tmp_path, capsys):
    directory = tmp_path / "lexicon"
    directory.mkdir()
    for identifier, document in ugaritic().items():
        (directory / f"{identifier}.json").write_text(format_lexeme(document), encoding="utf-8")
    words = tmp_path / "words.json"
    words.write_text(json.dumps([
        {"source": "richter", "articles": [article("1", "ḫwrn")], "lexeme": lexeme("ḫwrn", **HEAVEN)},
        {"source": "richter", "articles": [article("2", "ktž")], "decision": "not-a-lexeme", "note": "a misreading"},
    ]), encoding="utf-8")
    for expected in ("1 new lexemes", "0 new lexemes"):
        assert main(["add-words", str(words), str(directory), "--by", "somebody"]) == 0
        assert expected in capsys.readouterr().out
    assert len(read_lexicon(directory)) == 2
    assert check_lexicon(directory) == []
