"""Linking the lexicon to the articles of two scanned dictionaries, KWU and Halayqa."""

import json
import sqlite3
import subprocess
import sys

from agent.lexicon.books import Dulat, citations, link_articles, page_map, read_articles, read_dulat_entries
from agent.lexicon.model import check_lexicon, format_lexeme


def entry(key, headword, anchor=None, aliases=()):
    page = int(key.split(":")[0])
    return {"headword": headword, "ref": {"key": key, "label": headword, "locator": f"p. {page}"}, "page": page,
            "gloss": "", "search_gloss": "", "aliases": list(aliases), "anchor": anchor or headword, "y": 0.2}


def book(tmp_path, source, entries, pages):
    """An index and the text of its scan, one form feed between pages."""
    index, text = tmp_path / f"{source}.index.json", tmp_path / f"{source}.txt"
    index.write_text(json.dumps({item["ref"]["key"]: item for item in entries}), encoding="utf-8")
    text.write_text("\f".join(pages), encoding="utf-8")
    return read_articles(source, index, text)


def lexeme(identifier, lemma, pos="noun", dulat=None, gloss=None, **values):
    sources = [{"source": "dulat", "key": dulat, "decided": "auto"}] if dulat else []
    sense = {"id": f"{identifier}-1", "decided": "auto"}
    if gloss:
        sense["gloss"] = gloss
    return {"id": identifier, "language": "ugaritic", "lemma": lemma, "pos": pos, "senses": [sense],
            "sources": sources, **values}


def lexicon(*documents):
    return {document["id"]: document for document in documents}


def dulat(**entries):
    return {key.lstrip("_"): Dulat(**value) for key, value in entries.items()}


def linked(documents, source="kwu"):
    return {(identifier, link["key"]): link["decided"] for identifier, document in documents.items()
            for link in document.get("sources", []) if link["source"] == source}


def test_a_citation_is_a_tablet_a_column_and_a_line():
    assert citations("1.1:IV:6& (PK), 4.691:7; 4.182:56,58") == {
        ("1.1", "IV", 6), ("4.691", "", 7), ("4.182", "", 56), ("4.182", "", 58)}
    assert citations("KTU 1.16 I:3") == {("1.16", "I", 3)}
    assert citations("1.2:I:43, III:12; 1.17:VI:19.25") == {
        ("1.2", "I", 43), ("1.2", "III", 12), ("1.17", "VI", 19), ("1.17", "VI", 25)}
    assert citations("RS 15.145:8 and KAI 24:3, in the year 1993") == set()


def test_an_article_runs_to_the_next_heading(tmp_path):
    articles = book(tmp_path, "kwu", [entry("1:1", "√bʿl"), entry("1:2", "bʿl₁"), entry("2:1", "akl", aliases=["ʾkl"])], [
        "Title", "1\n√bʿl\n\n< *pʿl G ›machen, herstellen‹ 1.17:VI:24& | zsem. ›tun‹\n\nbʿl₁\n\n/baʿlu/ ›Herr,\nBesitzer‹ 1.1:IV:6&",
        "akl\n\n›Nahrung‹ 4.14:9"])
    root, lord, food = articles
    assert (root.key, root.label, root.page, root.kind) == ("1:1", "√bʿl", 1, "verb")
    assert root.glosses == ("machen, herstellen",)  # what follows the bar is etymology
    assert root.citations == {("1.17", "VI", 24)}
    assert (lord.kind, lord.glosses, lord.citations) == ("word", ("Herr, Besitzer",), {("1.1", "IV", 6)})
    assert food.citations == {("4.14", "", 9)}


def test_halayqa_names_the_ugaritic_word_and_the_pages_of_dulat(tmp_path):
    first = "yṯ/šn: Ug yṯn adj.m. “old, rancid”; 4.14:9"
    noun, = book(tmp_path, "halayqa", [entry("1:1", "yṯ/šn", first)], [f"1\n{first}\npassim (DUL 890). BH yšn “old” (HAL 379)"])
    assert noun.spellings[0] == "yṯn"
    assert (noun.kind, noun.category, noun.cited_pages) == ("word", "adjective", (890,))
    assert noun.glosses == ("old, rancid",)


def test_the_pages_of_the_earlier_dulat_are_mapped_to_ours():
    ours = page_map([(100, 99), (200, 197), (210, 207), (220, 530), (300, 295), (310, 305)], nearest=3)
    assert ours(205) == 202
    assert ours(305) == 300
    assert page_map([])(7) == 7


KWU_PAGE = "1\nlḥ₂\n\n›Botschaft‹ 2.34:5, 2.39:17\n\nlḥ₁\n\n›Wange‹\n"


def test_shared_citations_choose_between_homonyms(tmp_path):
    articles = book(tmp_path, "kwu", [entry("1:1", "lḥ₂")], [KWU_PAGE])
    documents = lexicon(lexeme("ULR-00001", "lḥ", dulat="1"), lexeme("ULR-00002", "lḥ", dulat="2"))
    result = link_articles(documents, {}, articles, dulat(
        _1={"pages": (490, 490), "citations": {("1.19", "II", 9)}},
        _2={"pages": (490, 491), "citations": {("2.34", "", 5), ("2.39", "", 17)}}))
    assert linked(documents) == {("ULR-00002", "1:1"): "auto"}
    link = documents["ULR-00002"]["sources"][-1]
    assert link == {"source": "kwu", "key": "1:1", "label": "lḥ₂", "page": "1", "decided": "auto", "by": "link-books",
                    "evidence": "2 KTU lines in common with DULAT"}
    assert result.counts["kwu"] == {"auto": 1, "review": 0, "undecidable": 0, "no-lexeme": 0}


def test_the_cited_page_of_dulat_chooses_between_homonyms(tmp_path):
    head = "lḥ: Ug lḥ II n.m. “message”"
    articles = book(tmp_path, "halayqa", [entry("1:1", "lḥ", head)], [f"1\n{head} (DUL 495)"])
    documents = lexicon(lexeme("ULR-00001", "lḥ", dulat="1", gloss={"en": "message"}),
                        lexeme("ULR-00002", "lḥ", dulat="2", gloss={"en": "message"}))
    link_articles(documents, {}, articles, dulat(_1={"pages": (480, 480)}, _2={"pages": (495, 496)}))
    assert linked(documents, "halayqa") == {("ULR-00002", "1:1"): "auto"}
    assert documents["ULR-00002"]["sources"][-1]["evidence"] == (
        "cites DUL 495, the page of the DULAT article; same gloss")


def test_spelling_alone_is_for_review_and_a_tie_is_undecidable(tmp_path):
    articles = book(tmp_path, "kwu", [entry("1:1", "ky"), entry("1:2", "lḥ₂")], ["1\nky\n\nunklar\n\nlḥ₂\n\nunklar"])
    documents = lexicon(lexeme("ULR-00001", "ky", "functor", "3"), lexeme("ULR-00002", "lḥ", dulat="1"),
                        lexeme("ULR-00003", "lḥ", dulat="2"))
    result = link_articles(documents, {}, articles, dulat(_1={}, _2={}, _3={}))
    assert linked(documents) == {("ULR-00001", "1:1"): "review"}
    assert result.unlinked == [{"source": "kwu", "key": "1:2", "label": "lḥ₂", "page": "1", "decision": "undecidable",
                                "by": "link-books", "note": "fits ULR-00002, ULR-00003 equally well"}]


def test_a_long_word_that_one_lexeme_spells_exactly_so_needs_no_more_evidence(tmp_path):
    articles = book(tmp_path, "kwu", [entry("1:1", "mšmʿt"), entry("1:2", "azmr")], ["1\nmšmʿt\n\nx\n\nazmr\n\nx"])
    documents = lexicon(lexeme("ULR-00001", "mšmʕt", dulat="1"), lexeme("ULR-00002", "ủzmr", dulat="2"))
    link_articles(documents, {}, articles, dulat(_1={}, _2={}))
    assert linked(documents) == {("ULR-00001", "1:1"): "auto", ("ULR-00002", "1:2"): "review"}
    assert documents["ULR-00001"]["sources"][-1]["evidence"] == "the only lexeme spelled so"


def test_a_name_does_not_compete_with_a_word_for_an_article_about_a_word(tmp_path):
    articles = book(tmp_path, "kwu", [entry("1:1", "ltḥ"), entry("1:2", "ltn")],
                    ["1\nltḥ\n\n›ein Maß‹ 4.14:9\n\nltn\n\n(GN) ›Lītānu‹ 1.5:I:1"])
    documents = lexicon(lexeme("ULR-00001", "ltḥ", dulat="1", gloss={"de": "Trockenmaß"}),
                        lexeme("ULR-00002", "ltḥ", "proper_name", "2"),
                        lexeme("ULR-00003", "ltn", "proper_name", "3"), lexeme("ULR-00004", "ltn", dulat="4"))
    link_articles(documents, {}, articles, dulat(_1={}, _2={}, _3={}, _4={}))
    assert linked(documents) == {("ULR-00001", "1:1"): "review", ("ULR-00003", "1:2"): "review"}


def test_strong_evidence_outweighs_an_unread_part_of_speech(tmp_path):
    head = "yrd: Ug yrd y, G “to go down”"
    articles = book(tmp_path, "halayqa", [entry("1:1", "yrd", head)], [f"1\n{head}; 1.4:VIII:7, 1.5:V:14 (DUL 978)"])
    documents = lexicon(lexeme("ULR-00001", "/y-r-d/", "verb", "1"))
    link_articles(documents, {}, articles, dulat(_1={"pages": (978, 979), "citations": {("1.4", "VIII", 7)}}))
    assert linked(documents, "halayqa") == {("ULR-00001", "1:1"): "auto"}


def test_a_page_alone_or_another_part_of_speech_is_for_review(tmp_path):
    heads = ["krʿ: Ug kr n.m. “knuckle”", "m(w)ṭ: Ug mṭ v. G “to stagger”; 1.4:II:3"]
    articles = book(tmp_path, "halayqa", [entry("1:1", "krʿ", heads[0]), entry("1:2", "m(w)ṭ", heads[1])],
                    [f"1\n{heads[0]} (DUL 454)\n{heads[1]} (DUL 602)"])
    documents = lexicon(lexeme("ULR-00001", "kr", dulat="1", gloss={"en": "ram"}),
                        lexeme("ULR-00002", "mṭ", dulat="2", gloss={"en": "staff, rod"}))
    link_articles(documents, {}, articles, dulat(_1={"pages": (454, 454)},
                                                 _2={"pages": (602, 602), "citations": {("1.4", "II", 3)}}))
    assert linked(documents, "halayqa") == {("ULR-00001", "1:1"): "review", ("ULR-00002", "1:2"): "review"}


def test_a_second_homonym_that_fits_the_same_lexeme_worse_is_for_review(tmp_path):
    articles = book(tmp_path, "kwu", [entry("1:1", "aṯt₁"), entry("1:2", "aṯt₂")],
                    ["1\naṯt₁\n\n›Frau‹ 1.4:II:3\n\naṯt₂\n\n›Lederriemen‹ 4.1:5"])
    documents = lexicon(lexeme("ULR-00001", "ảṯt", dulat="1", gloss={"de": "Frau"}))
    link_articles(documents, {}, articles, dulat(_1={"citations": {("1.4", "II", 3), ("4.1", "", 5)}}))
    assert linked(documents) == {("ULR-00001", "1:1"): "auto", ("ULR-00001", "1:2"): "review"}
    assert documents["ULR-00001"]["sources"][-1]["evidence"] == "1 KTU line in common with DULAT; kwu 1:1 fits better"


def test_a_root_is_a_verb_and_the_other_articles_are_not(tmp_path):
    articles = book(tmp_path, "kwu", [entry("1:1", "√akl"), entry("1:2", "akl")],
                    ["1\n√akl\n\n›essen‹\n\nakl\n\n›Nahrung‹"])
    documents = lexicon(lexeme("ULR-00001", "/ʔ-k-l/", "verb", "1", {"de": "essen"}),
                        lexeme("ULR-00002", "ảkl", "noun", "2", {"de": "Nahrung, Speise"}))
    link_articles(documents, {}, articles, dulat(_1={}, _2={}))
    assert linked(documents) == {("ULR-00001", "1:1"): "auto", ("ULR-00002", "1:2"): "auto"}


def test_the_vowel_of_an_aleph_tells_words_apart(tmp_path):
    articles = book(tmp_path, "kwu", [entry("1:1", "ib₁")], ["1\nib₁\n\n›Feind‹"])
    documents = lexicon(lexeme("ULR-00001", "ảb", dulat="1", gloss={"de": "Vater"}),
                        lexeme("ULR-00002", "ỉb", dulat="2", gloss={"de": "Feind"}))
    link_articles(documents, {}, articles, dulat(_1={}, _2={}))
    assert linked(documents) == {("ULR-00002", "1:1"): "auto"}


def test_a_damaged_spelling_is_mended_by_the_citations_for_review_only(tmp_path):
    articles = book(tmp_path, "kwu", [entry("1:1", "ḫrẓʿ"), entry("1:2", "xxx")],
                    ["1\nḫrẓʿ\n\n›Sohle‹ 1.4:II:29, 1.5:I:3\n\nxxx\n\n1.4:II:29, 1.5:I:3"])
    documents = lexicon(lexeme("ULR-00001", "ḫrẓp", dulat="1"))
    result = link_articles(documents, {}, articles, dulat(_1={"citations": {("1.4", "II", 29), ("1.5", "I", 3)}}))
    assert linked(documents) == {("ULR-00001", "1:1"): "review"}
    assert documents["ULR-00001"]["sources"][-1]["evidence"] == "spelled ḫrẓp in DULAT; 2 KTU lines in common with DULAT"
    assert [(item["key"], item["decision"]) for item in result.unlinked] == [("1:2", "no-lexeme")]


def test_both_parts_of_a_split_dulat_article_are_linked_unless_the_gloss_tells_them_apart(tmp_path):
    articles = book(tmp_path, "kwu", [entry("1:1", "lsm"), entry("1:2", "bʿl₁")],
                    ["1\nlsm\n\n4.1:1, 4.1:2\n\nbʿl₁\n\n›Herr‹ 1.1:IV:6, 1.1:IV:8"])
    documents = lexicon(lexeme("ULR-00001", "lsm", "noun", "1"), lexeme("ULR-00002", "lsm", "adjective", "1"),
                        lexeme("ULR-00003", "bʕl", "noun", "2", {"de": "Herr, Besitzer"}),
                        lexeme("ULR-00004", "bʕl", "proper_name", "2", {"de": "Baal"}))
    link_articles(documents, {}, articles, dulat(_1={"citations": {("4.1", "", 1), ("4.1", "", 2)}},
                                                 _2={"citations": {("1.1", "IV", 6), ("1.1", "IV", 8)}}))
    assert linked(documents) == {("ULR-00001", "1:1"): "auto", ("ULR-00002", "1:1"): "auto",
                                 ("ULR-00003", "1:2"): "auto"}


def test_a_lexeme_without_a_dulat_article_is_a_merge_candidate_of_the_one_that_has_it(tmp_path):
    articles = book(tmp_path, "kwu", [entry("1:1", "√mlʾ")], ["1\n√mlʾ\n\n›voll sein‹"])
    documents = lexicon(lexeme("ULR-00001", "/m-l-ʔ/", "verb", "1", {"de": "voll sein"}),
                        lexeme("ULR-00002", "mlʔ", "verb", gloss={"de": "voll sein, füllen"}))
    result = link_articles(documents, {}, articles, dulat(_1={}))
    assert linked(documents) == {("ULR-00001", "1:1"): "auto"}
    assert result.merge_candidates == [("ULR-00002", "ULR-00001", "kwu 1:1")]


def test_a_lexeme_is_also_known_by_the_headwords_of_its_other_dictionaries(tmp_path):
    articles = book(tmp_path, "kwu", [entry("1:1", "√rwẓ"), entry("1:2", "√sbb")],
                    ["1\n√rwẓ\n\n›laufen‹\n\n√sbb\n\n›sich wenden‹"])
    documents = lexicon(lexeme("ULR-00001", "/r-ẓ/", "verb", "1", {"de": "laufen"}),
                        lexeme("ULR-00002", "/s:ś-b-b/", "verb", "2", {"de": "sich wenden"}))
    documents["ULR-00001"]["sources"].append({"source": "lupt", "key": "rwẓ-II", "decided": "review"})
    link_articles(documents, {}, articles, dulat(_1={}, _2={}))
    assert linked(documents) == {("ULR-00001", "1:1"): "auto", ("ULR-00002", "1:2"): "auto"}


def test_the_headword_of_another_dictionary_gives_way_to_a_lemma(tmp_path):
    articles = book(tmp_path, "kwu", [entry("1:1", "√pky")], ["1\n√pky\n\nx"])
    documents = lexicon(lexeme("ULR-00001", "/p-k-y/", "verb", "1"), lexeme("ULR-00002", "/b-k-y/", "verb", "2"))
    documents["ULR-00002"]["sources"].append({"source": "lupt", "key": "pky", "decided": "auto"})
    link_articles(documents, {}, articles, dulat(_1={}, _2={}))
    assert linked(documents) == {("ULR-00001", "1:1"): "review"}


def test_a_lexeme_with_two_dulat_articles_does_not_compete_with_itself(tmp_path):
    articles = book(tmp_path, "kwu", [entry("1:1", "ky")], ["1\nky\n\n›dass‹"])
    documents = lexicon(lexeme("ULR-00001", "ky", "functor", "1", {"de": "dass"}))
    documents["ULR-00001"]["sources"].append({"source": "dulat", "key": "2", "decided": "auto"})
    link_articles(documents, {}, articles, dulat(_1={}, _2={}))
    assert linked(documents) == {("ULR-00001", "1:1"): "auto"}


def test_homonyms_variants_and_other_categories_are_no_merge_candidates(tmp_path):
    articles = book(tmp_path, "kwu", [entry("1:1", "šnt₁")], ["1\nšnt₁\n\n›Jahr‹"])
    year = {"de": "Jahr"}
    documents = lexicon(lexeme("ULR-00001", "šnt", dulat="1", gloss=year, homonym="I", variants=["ULR-00003"]),
                        lexeme("ULR-00002", "šnt", gloss=year, homonym="III"),
                        lexeme("ULR-00003", "š-nt", gloss=year, variants=["ULR-00001"]),
                        lexeme("ULR-00004", "šn-t", "adjective", gloss=year))
    result = link_articles(documents, {}, articles, dulat(_1={}))
    assert linked(documents) == {("ULR-00001", "1:1"): "auto"}
    assert result.merge_candidates == []


def test_a_second_run_changes_nothing_and_keeps_what_a_person_decided(tmp_path):
    articles = book(tmp_path, "kwu", [entry("1:1", "ky"), entry("1:2", "lḥ₂"), entry("1:3", "bd"), entry("1:4", "gt")],
                    ["1\nky\n\nx\n\nlḥ₂\n\nx\n\nbd\n\nx\n\ngt\n\nx"])
    person = {"source": "kwu", "key": "1:2", "decided": "reviewed", "by": "somebody"}
    documents = lexicon(lexeme("ULR-00001", "ky", "functor", "1"), lexeme("ULR-00002", "other", dulat="2"),
                        lexeme("ULR-00003", "lḥ", dulat="3"), lexeme("ULR-00004", "bd", dulat="4"),
                        lexeme("ULR-00005", "gt", dulat="5",
                               checked=[{"source": "kwu", "result": "absent", "decided": "reviewed", "by": "somebody"}]))
    documents["ULR-00002"]["sources"].append(person)
    refused = {"source": "kwu", "key": "1:3", "decision": "not-a-lexeme", "by": "somebody"}
    entries = dulat(_1={}, _2={}, _3={}, _4={}, _5={})
    first = link_articles(documents, {"entries": [refused]}, articles, entries)
    assert linked(documents) == {("ULR-00001", "1:1"): "review", ("ULR-00002", "1:2"): "reviewed"}
    assert [(item["key"], item["by"]) for item in first.unlinked] == [("1:3", "somebody"), ("1:4", "link-books")]
    before = json.dumps(documents, sort_keys=True)
    second = link_articles(documents, {"entries": first.unlinked}, articles, entries)
    assert json.dumps(documents, sort_keys=True) == before
    assert second.unlinked == first.unlinked


def cache(path):
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE entries (entry_id INTEGER, lemma TEXT, page_from TEXT, page_to TEXT, data TEXT)")
        connection.execute("CREATE TABLE attestations (entry_id INTEGER, citation TEXT)")
        connection.execute("CREATE TABLE forms (entry_id INTEGER, text TEXT)")
        connection.execute("CREATE TABLE translations (entry_id INTEGER, text TEXT)")
        connection.execute("INSERT INTO entries VALUES (7, 'lḥ', 'p.490', 'p.491', ?)",
                           (json.dumps({"text": "<b>lḥ</b>, 2.34:5"}),))
        connection.execute("INSERT INTO attestations VALUES (7, 'KTU 1.2 I:26')")
        connection.execute("INSERT INTO forms VALUES (7, 'lḥt')")
        connection.execute("INSERT INTO translations VALUES (7, 'missive, message')")
    return path


def test_the_dulat_cache_gives_pages_citations_forms_and_glosses(tmp_path):
    assert read_dulat_entries(cache(tmp_path / "dulat.sqlite")) == {"7": Dulat(
        lemma="lḥ", pages=(490, 491), citations={("2.34", "", 5), ("1.2", "I", 26)}, forms=("lḥt",),
        glosses=("missive, message",))}


def test_the_command_links_a_lexicon_in_place_and_writes_a_report(tmp_path):
    directory = tmp_path / "lexicon"
    directory.mkdir()
    (directory / "ULR-00001.json").write_text(format_lexeme(lexeme("ULR-00001", "lḥ", dulat="7")), encoding="utf-8")
    (directory / "unlinked-entries.json").write_text(format_lexeme({"entries": []}), encoding="utf-8")
    book(tmp_path, "kwu", [entry("1:1", "lḥ₂"), entry("1:2", "lḥ₁")], [KWU_PAGE])
    command = [sys.executable, "-m", "agent.lexicon", "link-books", str(directory),
               "--dulat-cache", str(cache(tmp_path / "dulat.sqlite")),
               "--kwu", str(tmp_path / "kwu.index.json"), str(tmp_path / "kwu.txt"), "--report", str(tmp_path / "r.md")]
    done = subprocess.run(command, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert check_lexicon(directory) == []
    document = json.loads((directory / "ULR-00001.json").read_text(encoding="utf-8"))
    assert [(link["key"], link["decided"]) for link in document["sources"] if link["source"] == "kwu"] == [
        ("1:1", "auto"), ("1:2", "review")]
    assert "| kwu | 1 | 1 | 0 | 0 |" in (tmp_path / "r.md").read_text(encoding="utf-8")


def test_only_ugaritic_lexemes_take_an_article_of_these_ugaritic_dictionaries(tmp_path):
    articles = book(tmp_path, "kwu", [entry("1:1", "sp"), entry("1:2", "td")], ["1\nsp\n\nSchale\n\ntd\n\nunklar"])
    documents = lexicon(lexeme("ULR-00001", "sp", dulat="1"), lexeme("ULR-00002", "sp", "verb", language="hurrian"),
                        lexeme("ULR-00003", "td", "verb"), lexeme("ULR-00004", "td", "verb", language="hurrian"))
    result = link_articles(documents, {}, articles, dulat(_1={}))
    assert linked(documents) == {("ULR-00001", "1:1"): "review", ("ULR-00003", "1:2"): "review"}
    assert result.unlinked == []


def test_links_made_again_take_the_place_of_the_earlier_ones(tmp_path):
    articles = book(tmp_path, "kwu", [entry("1:1", "mšmʿt")], ["1\nmšmʿt\n\nx"])
    earlier = {"source": "kwu", "key": "1:1", "label": "mšmʿt", "page": "1", "decided": "auto", "by": "link-books",
               "evidence": "the only lexeme spelled so"}
    later = {"source": "richter", "key": "512-1", "decided": "auto"}
    documents = lexicon(lexeme("ULR-00001", "mšmʕt", dulat="1"))
    documents["ULR-00001"]["sources"] += [earlier, later]
    link_articles(documents, {}, articles, dulat(_1={}))
    assert [link["source"] for link in documents["ULR-00001"]["sources"]] == ["dulat", "kwu", "richter"]
