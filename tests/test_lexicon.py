"""The CUC lexicon: one JSON file per lexeme, and its import from the Ugaritic Lexeme Registry."""

from copy import deepcopy
import json
import sqlite3
import subprocess
import sys

import pytest

from agent.lexicon.model import check_lexicon, format_lexeme, new_lexeme_id
from agent.lexicon.evidence import read_dulat
from agent.lexicon.ulr_import import import_registry


def lexeme(**values):
    return {
        "id": "ULR-01163",
        "language": "ugaritic",
        "lemma": "bʕl",
        "homonym": "II",
        "pos": "noun",
        "senses": [{"id": "ULR-01163-1", "pos": "noun", "gender": ["m"], "gloss": {"en": "lord, owner"},
                    "decided": "auto"}],
        "sources": [{"source": "dulat", "key": "1126", "label": "bʕl (II)", "decided": "auto"}],
        **values,
    }


def SENSE(identifier):
    return {"id": identifier, "decided": "auto"}


def write(directory, *documents, unlinked=None):
    directory.mkdir(exist_ok=True)
    for document in documents:
        (directory / f"{document['id']}.json").write_text(format_lexeme(document), encoding="utf-8")
    if unlinked is not None:
        (directory / "unlinked-entries.json").write_text(format_lexeme(unlinked), encoding="utf-8")
    return directory


def messages(directory):
    return [f"{issue['file']}: {issue['message']}" for issue in check_lexicon(directory)]


def test_a_lexeme_with_senses_and_links_is_valid(tmp_path):
    other = lexeme(id="ULR-05777", lemma="śśw", homonym=None, sources=[], variants=["ULR-01163"], uncertain=["pos"],
                   senses=[{"id": "ULR-05777-1", "pos": "noun", "decided": "auto", "evidence": "EUPT: noun 2",
                            "uncertain": ["pos"]}])
    del other["homonym"]
    reviewed = lexeme(senses=[{"id": "ULR-01163-1", "gloss": {"en": "lord"}, "decided": "reviewed", "by": "tania"}],
                      sources=[{"source": "lupt", "key": "bˁl-II", "decided": "review", "by": "x", "note": "split"}],
                      variants=["ULR-05777"])
    write(tmp_path, reviewed, other, {"id": "ULR-01065", "mergedInto": "ULR-01163"},
          unlinked={"entries": [{"source": "lupt", "key": "mr-III", "decision": "undecidable", "by": "x"}]})
    assert messages(tmp_path) == []


def test_the_file_name_is_the_id_and_the_file_is_canonical(tmp_path):
    write(tmp_path, lexeme())
    (tmp_path / "ULR-01163.json").rename(tmp_path / "ULR-01164.json")
    (tmp_path / "ULR-00001.json").write_text(json.dumps(lexeme(id="ULR-00001", senses=[SENSE("ULR-00001-1")])),
                                             encoding="utf-8")
    assert messages(tmp_path) == [
        "ULR-00001.json: Not in canonical form; run python -m agent.lexicon format",
        "ULR-01164.json: The file name must be the lexeme id: ULR-01163.json",
    ]


@pytest.mark.parametrize("change, message", [
    (lambda item: item["senses"][0]["gloss"].update(en="?"),
     "A question mark is not a value: leave the field out, or record a check (senses/0/gloss/en)"),
    (lambda item: item.update(lemma=" ? "),
     "A question mark is not a value: leave the field out, or record a check (lemma)"),
    (lambda item: item.update(lemma="??"),
     "A question mark is not a value: leave the field out, or record a check (lemma)"),
    (lambda item: item["senses"][0].update(retired=True),
     "A lexeme has at least one sense; a word the sources gloss once has one"),
    (lambda item: item["senses"][0].update(id="ULR-01164-1"),
     "Sense ULR-01164-1 does not belong to ULR-01163"),
    (lambda item: item["senses"].append(SENSE("ULR-01163-1")),
     "Sense ULR-01163-1 is given twice"),
    (lambda item: item["senses"][0].update(pos="divine_name"),
     "Sense ULR-01163-1 is a divine_name, which is not a noun: it belongs to another lexeme"),
    (lambda item: item["sources"][0].update(sense="ULR-01163-7"),
     "The dulat link 1126 names sense ULR-01163-7, which this lexeme does not have"),
    (lambda item: item["sources"].append(dict(item["sources"][0])),
     "The dulat link 1126 is given twice"),
    (lambda item: item.update(variants=["ULR-01163"]),
     "A lexeme is not a variant of itself"),
    (lambda item: item.update(variants=["ULR-09999"]),
     "Variant ULR-09999 does not exist"),
    (lambda item: item.update(senses=[]),
     "A lexeme has at least one sense; a word the sources gloss once has one"),
    (lambda item: item["senses"][0].update(uncertain=["stem"]),
     "Sense ULR-01163-1 is marked uncertain in stem, which it does not give"),
    (lambda item: (item.pop("pos"), item.update(uncertain=["pos"])),
     "The lexeme is marked uncertain in pos, which it does not give"),
    (lambda item: item.update(lemma="baʕlu"),
     "A lemma is written in the signs of the tablets, without vowels and with ả, ỉ, ủ for alef, not baʕlu"),
    (lambda item: item.update(lemma="/b-ʕ-l/"),
     "Only a verb is written as a root between slashes, not /b-ʕ-l/"),
])
def test_the_checks_name_what_is_wrong(tmp_path, change, message):
    document = lexeme()
    change(document)
    write(tmp_path, document)
    assert messages(tmp_path) == [f"ULR-01163.json: {message}"]


def verb(lemma, **values):
    return lexeme(lemma=lemma, pos="verb", senses=[{"id": "ULR-01163-1", "pos": "root", "decided": "auto"}], **values)


@pytest.mark.parametrize("lemma", [
    "/y-t-n/", "/q-m/", "*/n-ḏ-r/", "/m-ḥ(-w:y)/", "/m-r(-r)/", "/l-ʔ-y/w/", "/m-s-s(/ś)/", "/ḥ-w/y-y/", "*/ṣ/ḍ-b-ṭ/",
])
def test_every_verb_is_written_as_a_root(tmp_path, lemma):
    write(tmp_path, verb(lemma))
    assert messages(tmp_path) == []


@pytest.mark.parametrize("lemma", ["ytn", "y-t-n", "/ytn/", "√ytn", "/y-t-a/", "m-r(-r)/"])
def test_a_verb_written_as_in_another_dictionary_is_refused(tmp_path, lemma):
    write(tmp_path, verb(lemma))
    assert messages(tmp_path) == [
        f"ULR-01163.json: The lemma of a verb is its root, written like /q-r-ʔ/, not {lemma}; "
        "where the root is unknown, mark the lemma uncertain"]
    write(tmp_path, verb(lemma, uncertain=["lemma"]))
    assert messages(tmp_path) == []


def test_a_word_of_another_language_keeps_the_spelling_of_its_dictionary(tmp_path):
    write(tmp_path, verb("tn", language="hurrian"))
    assert messages(tmp_path) == []


def test_variants_name_each_other_and_a_redirect_leads_to_a_lexeme(tmp_path):
    write(tmp_path, lexeme(variants=["ULR-05777"]), lexeme(id="ULR-05777", senses=[SENSE("ULR-05777-1")], sources=[]),
          {"id": "ULR-00002", "mergedInto": "ULR-00003"}, {"id": "ULR-00003", "mergedInto": "ULR-01163"},
          {"id": "ULR-00004", "mergedInto": "ULR-09999"})
    assert messages(tmp_path) == [
        "ULR-00002.json: ULR-00003 is itself merged; point to ULR-01163",
        "ULR-00004.json: ULR-09999 does not exist",
        "ULR-05777.json: ULR-01163 names this lexeme as a variant; name it back",
    ]


def test_a_variant_is_a_lexeme_not_a_redirect_and_redirects_do_not_go_round(tmp_path):
    write(tmp_path, lexeme(variants=["ULR-00002"]), {"id": "ULR-00002", "mergedInto": "ULR-00003"},
          {"id": "ULR-00003", "mergedInto": "ULR-00002"})
    assert messages(tmp_path) == [
        "ULR-00002.json: The redirects from ULR-00002 go round in a circle",
        "ULR-00003.json: The redirects from ULR-00003 go round in a circle",
        "ULR-01163.json: Variant ULR-00002 is merged into another lexeme; name the lexeme it leads to",
    ]


def test_a_file_that_cannot_be_read_is_reported_not_raised(tmp_path):
    write(tmp_path, lexeme())
    (tmp_path / "ULR-00001.json").write_bytes(b'{"id": "ULR-00001"\xff}')
    (tmp_path / "ULR-00002.json").write_text('{"id": "ULR-00002", "mergedInto": "ULR-01163", "x": NaN}',
                                             encoding="utf-8")
    found = messages(tmp_path)
    assert [line.split(":")[0] for line in found] == ["ULR-00001.json", "ULR-00002.json"]
    assert all("Not JSON" in line for line in found)


def test_a_missing_directory_is_an_error(tmp_path):
    assert messages(tmp_path / "nothing") == ["nothing: There is no such directory"]


def test_an_id_is_given_by_one_file_only_and_format_rewrites_each_file_in_place(tmp_path):
    write(tmp_path, lexeme())
    copy = lexeme(lemma="bʕly")
    (tmp_path / "ULR-00009.json").write_text(json.dumps(copy), encoding="utf-8")
    (tmp_path / "unlinked-entries.json").write_text('{"entries": []}', encoding="utf-8")
    subprocess.run([sys.executable, "-m", "agent.lexicon", "format", str(tmp_path)], capture_output=True)
    assert json.loads((tmp_path / "ULR-01163.json").read_text(encoding="utf-8"))["lemma"] == "bʕl"
    assert (tmp_path / "ULR-00009.json").read_text(encoding="utf-8") == format_lexeme(copy)
    assert (tmp_path / "unlinked-entries.json").read_text(encoding="utf-8") == format_lexeme({"entries": []})
    assert messages(tmp_path) == [
        "ULR-00009.json: The file name must be the lexeme id: ULR-01163.json",
        "ULR-00009.json: ULR-01163 is also given in ULR-01163.json",
    ]


def test_every_dictionary_of_the_reviewer_can_be_cited(tmp_path):
    cited = lexeme(sources=[{"source": source, "key": "634:1", "label": "mlk₃", "page": "634", "decided": "reviewed"}
                            for source in ("dnwsi", "kwu", "halayqa")] + [
                                {"source": "ddd", "key": "MALIK", "decided": "reviewed"},
                                {"source": "eda", "key": "P0129", "label": "beʾālu", "page": "86", "decided": "review"},
                                {"source": "huehnergard-syllabic", "key": "147:1", "label": "mlk", "page": "147", "decided": "review"}])
    write(tmp_path, cited, unlinked={"entries": [
        {"source": "dnwsi", "key": "1:1", "label": "ʾb₁", "page": "1", "decision": "no-lexeme", "by": "link-books"}]})
    assert messages(tmp_path) == []


def test_the_schema_is_checked(tmp_path):
    write(tmp_path, lexeme(pos="DN", senses=[{"id": "ULR-01163-1", "gloss": {"en": ""}}]))
    assert len(messages(tmp_path)) == 3  # the category, the empty gloss, and the sense says nothing of who decided it


def test_a_new_id_is_random_and_unused():
    taken = {"ULR-00001"}
    first, second = new_lexeme_id(taken), new_lexeme_id(taken)
    assert first != second
    assert len(first) == len("ULR-") + 6 and not first[4:].isdigit()
    assert set(first[4:]) <= set("0123456789abcdefghjkmnpqrstvwxyz")


# The import. A small registry in the layout of the Ugaritic Lexeme Registry.

REGISTRY = {
    "lexemes.tsv": [
        ("uli", "lemma", "discriminator", "coarse_pos", "status", "superseded_by"),
        ("ULR-01163", "bʕl", "II", "N;PROP", "active", ""),
        ("ULR-00349", "/y-t-n/", "", "V", "active", ""),
        ("ULR-03070", "s:śs/św", "", "N", "active", ""),
        ("ULR-05777", "śśw", "", "", "active", ""),
        ("ULR-01065", "bm", "", "", "superseded", "ULR-00349"),
        ("ULR-02000", "ảdn", "", "ADJ;N", "active", ""),
        ("ULR-05860", "; D", "", "", "superseded", ""),
        ("ULR-00461", "/ʕ-g-d/", "", "V", "active", ""),
        ("ULR-05539", "/b-r-r/", "", "", "superseded", "ULR-00461"),
        ("ULR-03001", "ảpk", "", "", "active", ""),
        ("ULR-03002", "ảpq", "", "", "active", ""),
        ("ULR-03003", "lsm", "", "", "active", ""),
        ("ULR-03004", "mnủ", "", "", "active", ""),
        ("ULR-03005", "tpky", "", "", "active", ""),
        ("ULR-03006", "ysr", "", "", "active", ""),
        ("ULR-03007", "*/q-l-l/", "", "", "active", ""),
        ("ULR-03008", "ảštn", "", "", "active", ""),
        ("ULR-03009", "Asyndeton", "", "", "active", ""),
        ("ULR-03010", "bʕlm", "", "N", "active", ""),
        ("ULR-03011", "bʕx", "", "N", "active", ""),
    ],
    "lexeme_senses.tsv": [
        ("sense_id", "uli", "n", "pos", "gender", "stem", "gloss_en", "gloss_ru", "gloss_uk", "gloss_he", "gloss_de"),
        ("ULR-01163-1", "ULR-01163", "1", "noun", "m", "", "lord, owner", "господин", "", "", "Herr"),
        ("ULR-01163-2", "ULR-01163", "2", "divine_name", "", "", "Baʕlu, the storm god", "", "", "", ""),
        ("ULR-01163-3", "ULR-01163", "3", "noun", "m|f", "", "husband", "", "", "", ""),
        ("ULR-00349-1", "ULR-00349", "1", "root", "", "G", "to give", "", "", "", ""),
        ("ULR-00349-2", "ULR-00349", "2", "root", "", "Š", "to deliver", "", "", "", ""),
        ("ULR-00461-1", "ULR-00461", "1", "personal_name", "", "", "a personal name", "", "", "", ""),
        ("ULR-00461-2", "ULR-00461", "2", "verb", "", "", "unidentified verb", "", "", "", ""),
    ],
    "lexeme_sources.tsv": [
        ("uli", "source_code", "source_key", "confidence", "review", "evidence"),
        ("ULR-01163", "DULAT", "1126", "1.000", "auto", "anchor source"),
        ("ULR-01163", "CUC_LEX", "bʕl (II)", "1.000", "auto", "states bʕl (II)"),
        ("ULR-01163", "UA", "bʕl", "1.000", "auto", "states bʕl"),
        ("ULR-01163", "WIKT", "https://en.wiktionary.org/wiki/b#Noun", "1.000", "auto", "states bʕl"),
        ("ULR-01163", "GLOS", "1:|b-ʕ-l| (2)#3", "0.800", "auto", "scored 0.8"),
        ("ULR-01163", "HUEH", "bʿl", "1.000", "reviewed", "reviewed"),
        ("ULR-01163-2", "LUPT", "bˁl-IV", "1.000", "reviewed", "reviewed"),
        ("ULR-00349", "DULAT", "2380", "1.000", "auto", "anchor source"),
        ("ULR-00349", "GLOS", "2:|n/w/y-D-n|#3", "1.000", "reviewed", "reviewed"),
        ("ULR-01065", "LUPT", "bm-I", "0.500", "review", "tie"),
        ("ULR-03070", "DULAT", "1500", "1.000", "auto", "anchor source"),
        ("ULR-05777", "HUEH", "śśw", "1.000", "auto", "only candidate"),
        ("ULR-02000", "DULAT", "400", "1.000", "auto", "anchor source"),
        ("ULR-02000", "HUEH", "ʾdn", "1.000", "reviewed", "reviewed"),
        ("ULR-03001", "DULAT", "501", "1.000", "auto", "anchor source"),
        ("ULR-03002", "DULAT", "502", "1.000", "auto", "anchor source"),
        ("ULR-03003", "DULAT", "503", "1.000", "auto", "anchor source"),
        ("ULR-03004", "DULAT", "504", "1.000", "auto", "anchor source"),
        ("ULR-03005", "LUPT", "tpky", "1.000", "auto", "only candidate"),
        ("ULR-03006", "LUPT", "ysr", "1.000", "auto", "only candidate"),
        ("ULR-03008", "LUPT", "ảštn", "1.000", "auto", "only candidate"),
        ("ULR-03009", "LUPT", "Asyndeton", "1.000", "auto", "only candidate"),
    ],
    "lexeme_mapping.tsv": [
        ("source_code", "source_key", "uli", "decided_by", "note"),
        ("HUEH", "bʿl", "ULR-01163", "codex-audit", "Huehnergard 'lord'"),
        ("HUEH", "ʾdn", "ULR-02000", "codex-audit", "the adjective"),
        ("LUPT", "bˁl-IV", "ULR-01163-2", "codex-audit", "the deity"),
        ("GLOS", "2:|n/w/y-D-n|#3", "ULR-00349", "claude-review", "the verb, not the name"),
        ("WIKT", "https://en.wiktionary.org/wiki/x#Letter", "-", "codex-audit", "a letter of the alphabet"),
        ("LUPT", "mr-III", "??", "claude-review", "meaning disputed"),
    ],
    "lexeme_variants.tsv": [("uli_a", "uli_b", "note"), ("ULR-03070", "ULR-05777", "same word"),
                            ("ULR-00461", "ULR-05539", "a spelling")],
    "lexeme_merges.tsv": [("duplicate_uli", "canonical_uli", "note"), ("ULR-01065", "ULR-00349", "a spelling of ytn")],
}

# What the sources say about the lexemes the registry gives no category.
DULAT = {
    "400": {"lemma": "ảdn", "homonym": "", "pos": "n. m.", "text": "<b>ảdn</b> n. m.", "page": "20–21"},
    "501": {"lemma": "ảpk", "homonym": "", "pos": "→", "text": "<b>ảpk</b>, 3.33:7; see <i>ảpq</i>."},
    "502": {"lemma": "ảpq", "homonym": "", "pos": "n. m.", "text": "<b>ảpq</b> n. m."},
    "503": {"lemma": "lsm", "homonym": "", "pos": "subst., adj. m.", "text": "<b>lsm</b>"},
    "504": {"lemma": "mnủ", "homonym": "", "pos": "?", "text": "<b>mnủ</b>"},
}
EUPT = {"tpky": {"Gen.m.Sg.": 3, "Adj. Gen.m.Sg.": 1}, "ysr": {"G-PKK": 2}, "bˁl-IV": {"GN Nom.m.Sg.": 9}}
DECISIONS = {
    "by": "claude-preliminary",
    "lexemes": {
        "ULR-03004": [{"pos": "noun", "uncertain": ["pos"], "evidence": "a measure in an administrative list",
                       "sense": {"pos": "noun", "gloss": {"en": "a measure", "ru": "мера"}, "uncertain": ["gloss"]}}],
        "ULR-03002": [{"pos": "adjective", "sense": {"pos": "adjective"}}],
        "ULR-03008": {"mergeInto": "ULR-00349", "note": "LUPT lists this form under the root ytn"},
        "ULR-03009": {"notALexeme": "a grammatical term, not a word"},
        "ULR-03010": {"mergeInto": "ULR-01163", "note": "a plural of bʕl"},
        "ULR-03011": {"notALexeme": "a misspelling no dictionary records"},
    },
    "senses": {
        "ULR-03070-1": {"gender": ["m"], "uncertain": ["gloss"], "evidence": "DULAT and KWU",
                        "gloss": {"en": "a garment", "ru": "одеяние", "uk": "одяг", "he": "בגד", "de": "ein Gewand"}},
        "ULR-01163-1": {"gloss": {"en": "master"}, "evidence": "DULAT"},
        "ULR-09999-1": {"gloss": {"en": "nothing"}, "evidence": "none"},
    },
}


@pytest.fixture
def registry(tmp_path):
    directory = tmp_path / "registry"
    directory.mkdir()
    for name, rows in REGISTRY.items():
        (directory / name).write_text("".join("\t".join(row) + "\n" for row in rows), encoding="utf-8")
    return directory


def imported(registry, **sources):
    files, report = import_registry(registry, **sources)
    return {name: json.loads(text) for name, text in files.items()}, files, report


def everything(registry):
    return imported(registry, dulat=DULAT, eupt=EUPT, decisions=DECISIONS)


def others(documents, lemma, keep):
    return [item for item in documents.values() if item.get("lemma") == lemma and item["id"] != keep]


def test_the_import_keeps_ids_senses_glosses_and_decisions(registry):
    documents, files, _ = imported(registry)
    verb = documents["ULR-00349.json"]
    assert (verb["language"], verb["lemma"], verb["pos"]) == ("ugaritic", "/y-t-n/", "verb")
    assert verb["senses"] == [
        {"id": "ULR-00349-1", "pos": "root", "stem": "G", "gloss": {"en": "to give"}, "decided": "auto"},
        {"id": "ULR-00349-2", "pos": "root", "stem": "Š", "gloss": {"en": "to deliver"}, "decided": "auto"}]
    assert verb["sources"][:2] == [
        {"source": "dulat", "key": "2380", "label": "/y-t-n/", "decided": "auto", "confidence": 1.0,
         "evidence": "anchor source"},
        {"source": "glos", "key": "2:|n/w/y-D-n|#3", "decided": "reviewed", "by": "claude-review",
         "note": "the verb, not the name"},
    ]
    assert documents["ULR-01065.json"] == {"id": "ULR-01065", "mergedInto": "ULR-00349", "note": "a spelling of ytn"}
    assert documents["unlinked-entries.json"]["entries"] == [
        {"source": "lupt", "key": "mr-III", "decision": "undecidable", "by": "claude-review", "note": "meaning disputed"},
    ]
    assert documents["ULR-03070.json"]["variants"] == ["ULR-05777"]
    assert documents["ULR-05777.json"]["variants"] == ["ULR-03070"]


def test_a_lexeme_the_registry_gives_no_sense_gets_one(registry):
    documents, _, report = imported(registry)
    assert documents["ULR-03070.json"]["senses"] == [
        {"id": "ULR-03070-1", "pos": "noun", "decided": "auto", "evidence": "ULR: N"}]
    assert documents["ULR-05777.json"]["senses"] == [
        {"id": "ULR-05777-1", "pos": "noun", "decided": "auto", "evidence": "variant of ULR-03070"}]
    unknown = documents["ULR-03004.json"]
    assert "pos" not in unknown
    assert unknown["senses"] == [{"id": "ULR-03004-1", "decided": "auto"}]
    assert "- ULR-03004 mnủ" in report


def test_a_name_and_a_common_noun_become_two_lexemes_linked_to_the_same_dulat_entry(registry):
    documents, _, report = imported(registry)
    noun = documents["ULR-01163.json"]
    (name,) = others(documents, "bʕl", "ULR-01163")
    assert (noun["pos"], name["pos"]) == ("noun", "proper_name")
    assert [sense["id"] for sense in noun["senses"]] == ["ULR-01163-1", "ULR-01163-3"]
    assert noun["senses"][1]["gender"] == ["m", "f"]
    assert [(sense["id"], sense["pos"], sense["gloss"]) for sense in name["senses"]] == [
        (name["id"] + "-1", "divine_name", {"en": "Baʕlu, the storm god"})]
    assert name["homonym"] == "II"

    def links(document):
        return [(link["source"], link["key"], link.get("sense"), link["decided"]) for link in document["sources"]]

    # The parser's tagging list is made from DULAT and adds nothing: the lexicon does not link to it.
    assert links(noun) == [("dulat", "1126", None, "auto"), ("glos", "1:|b-ʕ-l| (2)#3", None, "auto"),
                           ("huehnergard", "bʿl", None, "review")]
    assert links(name) == [("dulat", "1126", None, "auto"), ("glos", "1:|b-ʕ-l| (2)#3", None, "auto"),
                           ("lupt", "bˁl-IV", name["id"] + "-1", "reviewed")]
    assert f"ULR-01163 bʕl (II): proper_name → {name['id']}" in report
    assert "ULR-01163: the reviewed huehnergard link bʿl stays with the noun, marked for review" in report


def test_the_id_stays_with_the_category_the_registry_names_first(registry):
    documents, _, report = imported(registry)
    assert documents["ULR-00461.json"]["pos"] == "verb"
    (name,) = others(documents, "ʕgd", "ULR-00461")
    assert name["pos"] == "proper_name"
    assert [sense["id"] for sense in documents["ULR-00461.json"]["senses"]] == ["ULR-00461-2"]
    assert "ULR-00461 and ULR-05539 are one lexeme after a merge; the variant pair is left out" in report


def test_two_categories_without_senses_become_two_lexemes(registry):
    documents, _, report = imported(registry)
    adjective = documents["ULR-02000.json"]
    (noun,) = others(documents, "ảdn", "ULR-02000")
    assert (adjective["pos"], noun["pos"]) == ("adjective", "noun")
    assert adjective["senses"] == [{"id": "ULR-02000-1", "pos": "adjective", "decided": "auto", "evidence": "ULR: ADJ;N"}]
    assert noun["senses"] == [{"id": noun["id"] + "-1", "pos": "noun", "decided": "auto", "evidence": "ULR: ADJ;N"}]
    assert [link["key"] for link in noun["sources"]] == ["400"]
    assert [(link["key"], link["decided"]) for link in adjective["sources"]] == [("400", "auto"), ("ʾdn", "review")]
    assert f"ULR-02000 ảdn: noun → {noun['id']}" in report


def test_a_link_to_a_merged_lexeme_moves_to_the_lexeme_and_is_reported(registry):
    documents, _, report = imported(registry)
    assert {"source": "lupt", "key": "bm-I", "decided": "auto", "confidence": 0.5, "evidence": "tie"} in \
        documents["ULR-00349.json"]["sources"]
    assert "ULR-01065 is merged into ULR-00349: its lupt link bm-I moves there" in report
    assert "ULR-01065: the lupt link bm-I was waiting for review" in report


def test_a_lexeme_the_registry_retired_without_a_successor_is_not_imported(registry):
    documents, _, report = imported(registry)
    assert "ULR-05860.json" not in documents
    assert "ULR-05860 ; D: retired with nothing to merge into; not imported" in report


def test_wiktionary_and_the_ukrainian_glossary_are_hints_not_linked_sources(registry):
    documents, _, report = imported(registry)
    sources = {link["source"] for document in documents.values() for link in document.get("sources", [])}
    assert sources.isdisjoint({"wiktionary", "ukrainian"})
    assert all(entry["source"] not in ("wiktionary", "ukrainian")
               for entry in documents["unlinked-entries.json"]["entries"])
    assert "3 links of Wiktionary, the Ukrainian glossary and the parser's tagging list left out" in report


def test_a_preliminary_merge_applies_even_where_the_registry_gives_a_category(registry):
    documents, _, report = everything(registry)
    assert documents["ULR-03010.json"] == {"id": "ULR-03010", "mergedInto": "ULR-01163", "note": "a plural of bʕl"}
    assert "ULR-03011.json" not in documents
    assert "ULR-03011 bʕx: not a lexeme" in report


def test_a_dulat_link_names_the_page_of_its_article(registry):
    documents, _, _ = imported(registry, dulat=DULAT)
    link = next(item for item in documents["ULR-02000.json"]["sources"] if item["source"] == "dulat")
    assert (link["key"], link["page"]) == ("400", "20–21")
    other = next(item for item in documents["ULR-03001.json"]["sources"] if item["source"] == "dulat")
    assert "page" not in other


def test_the_dulat_page_is_read_from_the_cache(tmp_path):
    cache = tmp_path / "dulat.sqlite"
    with sqlite3.connect(cache) as connection:
        connection.execute("CREATE TABLE entries (entry_id INTEGER, data TEXT, page_from TEXT, page_to TEXT)")
        connection.executemany("INSERT INTO entries VALUES (?, ?, ?, ?)", [
            (1, json.dumps({"lemma": "ủ"}), "p.3", "p.4"), (2, json.dumps({"lemma": "ỉ"}), "p.3", "p.3"),
            (3, json.dumps({"lemma": "x"}), "", "")])
    entries = read_dulat(cache)
    assert [entries[key]["page"] for key in ("1", "2", "3")] == ["3–4", "3", ""]


def test_dulat_gives_the_category_of_a_lexeme_the_registry_does_not(registry):
    documents, _, report = everything(registry)
    assert documents["ULR-03002.json"]["pos"] == "noun"
    assert documents["ULR-03002.json"]["senses"] == [
        {"id": "ULR-03002-1", "pos": "noun", "gender": ["m"], "decided": "auto", "evidence": "DULAT: n. m."}]
    assert "ULR-03002: the preliminary decision is not used; the sources give the category" in report


def test_a_dulat_cross_reference_is_a_variant_with_the_category_of_its_target(registry):
    documents, _, _ = everything(registry)
    spelling = documents["ULR-03001.json"]
    assert spelling["pos"] == "noun"
    assert spelling["senses"] == [{"id": "ULR-03001-1", "pos": "noun", "decided": "auto",
                                   "evidence": "DULAT refers to ảpq: ULR-03002"}]
    assert spelling["variants"] == ["ULR-03002"] and documents["ULR-03002.json"]["variants"] == ["ULR-03001"]


def test_two_categories_in_dulat_become_two_lexemes_linked_to_the_entry(registry):
    documents, _, report = everything(registry)
    noun = documents["ULR-03003.json"]
    (adjective,) = others(documents, "lsm", "ULR-03003")
    assert (noun["pos"], adjective["pos"]) == ("noun", "adjective")
    assert adjective["senses"] == [{"id": adjective["id"] + "-1", "pos": "adjective", "gender": ["m"],
                                    "decided": "auto", "evidence": "DULAT: subst., adj. m."}]
    assert [link["key"] for link in adjective["sources"]] == ["503"]
    assert f"ULR-03003 lsm: adjective → {adjective['id']}" in report


def test_eupt_gives_a_category_through_lupt_and_says_when_it_is_not_unanimous(registry):
    documents, _, _ = everything(registry)
    mixed = documents["ULR-03005.json"]
    assert (mixed["pos"], mixed["uncertain"]) == ("noun", ["pos"])
    assert mixed["senses"] == [{"id": "ULR-03005-1", "pos": "noun", "gender": ["m"], "decided": "auto",
                                "evidence": "EUPT (LUPT tpky): noun 3, adjective 1", "uncertain": ["pos"]}]
    verb = documents["ULR-03006.json"]
    assert (verb["pos"], verb["uncertain"]) == ("verb", ["lemma"])
    assert verb["senses"][0]["evidence"] == "EUPT (LUPT ysr): verb 2"


def test_a_lemma_that_is_a_root_is_a_verb(registry):
    documents, _, _ = imported(registry)
    assert documents["ULR-03007.json"]["pos"] == "verb"
    assert documents["ULR-03007.json"]["senses"] == [
        {"id": "ULR-03007-1", "pos": "root", "decided": "auto", "evidence": "the lemma is a verbal root"}]


def test_a_preliminary_decision_fills_what_no_source_gives(registry):
    documents, _, report = everything(registry)
    word = documents["ULR-03004.json"]
    assert (word["pos"], word["uncertain"]) == ("noun", ["pos"])
    assert word["senses"] == [{"id": "ULR-03004-1", "pos": "noun", "gloss": {"en": "a measure", "ru": "мера"},
                               "uncertain": ["gloss", "pos"], "decided": "auto", "by": "claude-preliminary",
                               "evidence": "a measure in an administrative list"}]
    assert "- ULR-03004" not in report


def test_a_preliminary_decision_can_merge_a_form_into_its_lexeme(registry):
    documents, _, report = everything(registry)
    assert documents["ULR-03008.json"] == {"id": "ULR-03008", "mergedInto": "ULR-00349",
                                           "note": "LUPT lists this form under the root ytn"}
    (link,) = [link for link in documents["ULR-00349.json"]["sources"] if link["key"] == "ảštn"]
    assert (link["decided"], link["by"], link["note"]) == (
        "review", "claude-preliminary", "LUPT lists this form under the root ytn")
    assert "ULR-03008 ảštn: merged into ULR-00349 by the preliminary pass; its links are marked for review" in report


def test_a_preliminary_decision_can_say_an_entry_is_not_a_word(registry):
    documents, _, report = everything(registry)
    assert "ULR-03009.json" not in documents
    assert {"source": "lupt", "key": "Asyndeton", "decision": "not-a-lexeme", "by": "claude-preliminary",
            "note": "a grammatical term, not a word"} in documents["unlinked-entries.json"]["entries"]
    assert "ULR-03009 Asyndeton: not a lexeme; its links are listed as entries that name no lexeme" in report


def test_a_preliminary_gloss_fills_a_sense_that_has_none(registry):
    documents, _, report = everything(registry)
    assert documents["ULR-03070.json"]["senses"] == [
        {"id": "ULR-03070-1", "pos": "noun", "gender": ["m"], "decided": "auto", "by": "claude-preliminary",
         "uncertain": ["gloss"], "evidence": "ULR: N; gloss: DULAT and KWU",
         "gloss": {"en": "a garment", "ru": "одеяние", "uk": "одяг", "he": "בגד", "de": "ein Gewand"}}]
    assert documents["ULR-01163.json"]["senses"][0]["gloss"]["en"] == "lord, owner"
    assert "ULR-01163-1: the sense has a gloss already; the preliminary gloss is not used" in report
    assert "ULR-09999-1: the preliminary gloss names no sense here; not used" in report


def test_the_import_is_repeatable_and_its_output_passes_the_checks(registry, tmp_path):
    for sources in ({}, {"dulat": DULAT, "eupt": EUPT, "decisions": DECISIONS}):
        files, _ = import_registry(registry, **sources)
        assert files == import_registry(registry, **sources)[0]
        output = tmp_path / f"lexicon-{len(sources)}"
        output.mkdir()
        for name, text in files.items():
            (output / name).write_text(text, encoding="utf-8")
        # Until the decisions say that it is not a word, the check finds the grammatical term among the lemmas.
        assert [message for message in messages(output) if sources or not message.endswith("not Asyndeton")] == []


def test_the_command_line_imports_into_a_new_directory_and_checks_it(registry, tmp_path):
    output, report, decisions = tmp_path / "lexicon", tmp_path / "report.md", tmp_path / "decisions.json"
    decisions.write_text(json.dumps(DECISIONS), encoding="utf-8")
    command = [sys.executable, "-m", "agent.lexicon"]
    subprocess.run([*command, "import-ulr", str(registry), "--out-dir", str(output), "--report", str(report),
                    "--decisions", str(decisions)], check=True)
    assert json.loads((output / "ULR-03004.json").read_text(encoding="utf-8"))["pos"] == "noun"
    assert "ADJ;N" in report.read_text(encoding="utf-8")
    assert subprocess.run([*command, "check", str(output)], capture_output=True, text=True).returncode == 0
    again = subprocess.run([*command, "import-ulr", str(registry), "--out-dir", str(output)], capture_output=True, text=True)
    assert again.returncode != 0 and "new output directory" in again.stderr
    document = json.loads((output / "ULR-00349.json").read_text(encoding="utf-8"))
    broken = deepcopy(document)
    broken["senses"][0]["gloss"]["en"] = "?"
    (output / "ULR-00349.json").write_text(format_lexeme(broken), encoding="utf-8")
    failed = subprocess.run([*command, "check", str(output)], capture_output=True, text=True)
    assert failed.returncode == 1 and "ULR-00349.json: A question mark" in failed.stdout
