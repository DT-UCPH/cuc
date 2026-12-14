"""The CUC lexicon: one JSON file per lexeme, and its import from the Ugaritic Lexeme Registry."""

from copy import deepcopy
import json
import subprocess
import sys

import pytest

from agent.lexicon.model import check_lexicon, format_lexeme, new_lexeme_id
from agent.lexicon.ulr_import import import_registry


def lexeme(**values):
    return {
        "id": "ULR-01163",
        "language": "ugaritic",
        "lemma": "bʕl",
        "homonym": "II",
        "pos": "noun",
        "senses": [{"id": "ULR-01163-1", "pos": "noun", "gender": ["m"], "gloss": {"en": "lord, owner"}}],
        "sources": [{"source": "dulat", "key": "1126", "label": "bʕl (II)", "decided": "auto"}],
        **values,
    }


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
    other = lexeme(id="ULR-05777", lemma="śśw", homonym=None, senses=[], sources=[], variants=["ULR-01163"])
    del other["homonym"]
    write(tmp_path, lexeme(variants=["ULR-05777"]), other, {"id": "ULR-01065", "mergedInto": "ULR-01163"},
          unlinked={"entries": [{"source": "lupt", "key": "mr-III", "decision": "undecidable", "by": "x"}]})
    assert messages(tmp_path) == []


def test_the_file_name_is_the_id_and_the_file_is_canonical(tmp_path):
    write(tmp_path, lexeme())
    (tmp_path / "ULR-01163.json").rename(tmp_path / "ULR-01164.json")
    (tmp_path / "ULR-00001.json").write_text(json.dumps(lexeme(id="ULR-00001", senses=[])), encoding="utf-8")
    assert messages(tmp_path) == [
        "ULR-00001.json: Not in canonical form; run python -m agent.lexicon format",
        "ULR-01164.json: The file name must be the lexeme id: ULR-01163.json",
    ]


@pytest.mark.parametrize("change, message", [
    (lambda item: item["senses"][0]["gloss"].update(en="?"),
     "A question mark is not a value: leave the field out, or record a check (senses/0/gloss/en)"),
    (lambda item: item.update(lemma=" ? "),
     "A question mark is not a value: leave the field out, or record a check (lemma)"),
    (lambda item: item["senses"][0].update(id="ULR-01164-1"),
     "Sense ULR-01164-1 does not belong to ULR-01163"),
    (lambda item: item["senses"].append({"id": "ULR-01163-1", "gloss": {}}),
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
])
def test_the_checks_name_what_is_wrong(tmp_path, change, message):
    document = lexeme()
    change(document)
    write(tmp_path, document)
    assert messages(tmp_path) == [f"ULR-01163.json: {message}"]


def test_variants_name_each_other_and_a_redirect_leads_to_a_lexeme(tmp_path):
    write(tmp_path, lexeme(variants=["ULR-05777"]), lexeme(id="ULR-05777", senses=[], sources=[]),
          {"id": "ULR-00002", "mergedInto": "ULR-00003"}, {"id": "ULR-00003", "mergedInto": "ULR-01163"},
          {"id": "ULR-00004", "mergedInto": "ULR-09999"})
    assert messages(tmp_path) == [
        "ULR-00002.json: ULR-00003 is itself merged; point to ULR-01163",
        "ULR-00004.json: ULR-09999 does not exist",
        "ULR-05777.json: ULR-01163 names this lexeme as a variant; name it back",
    ]


def test_the_schema_is_checked(tmp_path):
    write(tmp_path, lexeme(pos="DN", senses=[{"id": "ULR-01163-1", "gloss": {"en": ""}}]))
    assert len(messages(tmp_path)) == 2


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
        ("ULR-01163", "GLOS", "1:|b-ʕ-l| (2)#3", "0.800", "auto", "scored 0.8"),
        ("ULR-01163", "HUEH", "bʿl", "1.000", "reviewed", "reviewed"),
        ("ULR-01163-2", "LUPT", "bˁl-IV", "1.000", "reviewed", "reviewed"),
        ("ULR-00349", "DULAT", "2380", "1.000", "auto", "anchor source"),
        ("ULR-00349", "GLOS", "2:|n/w/y-D-n|#3", "1.000", "reviewed", "reviewed"),
        ("ULR-01065", "LUPT", "bm-I", "0.500", "review", "tie"),
        ("ULR-03070", "DULAT", "1500", "1.000", "auto", "anchor source"),
        ("ULR-05777", "HUEH", "śśw", "1.000", "auto", "only candidate"),
    ],
    "lexeme_mapping.tsv": [
        ("source_code", "source_key", "uli", "decided_by", "note"),
        ("HUEH", "bʿl", "ULR-01163", "codex-audit", "Huehnergard 'lord'"),
        ("LUPT", "bˁl-IV", "ULR-01163-2", "codex-audit", "the deity"),
        ("GLOS", "2:|n/w/y-D-n|#3", "ULR-00349", "claude-review", "the verb, not the name"),
        ("WIKT", "https://en.wiktionary.org/wiki/x#Letter", "-", "codex-audit", "a letter of the alphabet"),
        ("LUPT", "mr-III", "??", "claude-review", "meaning disputed"),
    ],
    "lexeme_variants.tsv": [("uli_a", "uli_b", "note"), ("ULR-03070", "ULR-05777", "same word"),
                            ("ULR-00461", "ULR-05539", "a spelling")],
    "lexeme_merges.tsv": [("duplicate_uli", "canonical_uli", "note"), ("ULR-01065", "ULR-00349", "a spelling of ytn")],
}


@pytest.fixture
def registry(tmp_path):
    directory = tmp_path / "registry"
    directory.mkdir()
    for name, rows in REGISTRY.items():
        (directory / name).write_text("".join("\t".join(row) + "\n" for row in rows), encoding="utf-8")
    return directory


def imported(registry):
    files, report = import_registry(registry)
    return {name: json.loads(text) for name, text in files.items()}, files, report


def test_the_import_keeps_ids_senses_glosses_and_decisions(registry):
    documents, files, _ = imported(registry)
    verb = documents["ULR-00349.json"]
    assert (verb["language"], verb["lemma"], verb["pos"]) == ("ugaritic", "/y-t-n/", "verb")
    assert [(sense["id"], sense["pos"], sense["stem"], sense["gloss"]) for sense in verb["senses"]] == [
        ("ULR-00349-1", "root", "G", {"en": "to give"}), ("ULR-00349-2", "root", "Š", {"en": "to deliver"})]
    assert verb["sources"][:2] == [
        {"source": "dulat", "key": "2380", "label": "/y-t-n/", "decided": "auto", "confidence": 1.0,
         "evidence": "anchor source"},
        {"source": "glos", "key": "2:|n/w/y-D-n|#3", "decided": "reviewed", "by": "claude-review",
         "note": "the verb, not the name"},
    ]
    assert documents["ULR-01065.json"] == {"id": "ULR-01065", "mergedInto": "ULR-00349", "note": "a spelling of ytn"}
    assert documents["unlinked-entries.json"]["entries"] == [
        {"source": "wiktionary", "key": "https://en.wiktionary.org/wiki/x#Letter", "decision": "not-a-lexeme",
         "by": "codex-audit", "note": "a letter of the alphabet"},
        {"source": "lupt", "key": "mr-III", "decision": "undecidable", "by": "claude-review", "note": "meaning disputed"},
    ]
    assert documents["ULR-03070.json"]["variants"] == ["ULR-05777"]
    assert documents["ULR-05777.json"]["variants"] == ["ULR-03070"]
    assert "pos" not in documents["ULR-05777.json"]


def test_a_name_and_a_common_noun_become_two_lexemes_linked_to_the_same_dulat_entry(registry):
    documents, _, report = imported(registry)
    noun = documents["ULR-01163.json"]
    (name,) = [item for item in documents.values() if item.get("lemma") == "bʕl" and item["id"] != "ULR-01163"]
    assert (noun["pos"], name["pos"]) == ("noun", "proper_name")
    assert [sense["id"] for sense in noun["senses"]] == ["ULR-01163-1", "ULR-01163-3"]
    assert noun["senses"][1]["gender"] == ["m", "f"]
    assert [(sense["id"], sense["pos"], sense["gloss"]) for sense in name["senses"]] == [
        (name["id"] + "-1", "divine_name", {"en": "Baʕlu, the storm god"})]
    assert name["homonym"] == "II"

    def links(document):
        return [(link["source"], link["key"], link.get("sense"), link["decided"]) for link in document["sources"]]

    assert links(noun) == [("dulat", "1126", None, "auto"), ("cuc-lexicon", "bʕl (II)", None, "auto"),
                           ("glos", "1:|b-ʕ-l| (2)#3", None, "auto"), ("huehnergard", "bʿl", None, "reviewed")]
    assert links(name) == [("dulat", "1126", None, "auto"), ("cuc-lexicon", "bʕl (II)", None, "auto"),
                           ("glos", "1:|b-ʕ-l| (2)#3", None, "auto"), ("lupt", "bˁl-IV", name["id"] + "-1", "reviewed")]
    assert f"ULR-01163 bʕl (II): proper_name → {name['id']}" in report
    assert "ULR-01163: the reviewed huehnergard link bʿl stays with the noun; check it" in report


def test_the_id_stays_with_the_category_the_registry_names_first(registry):
    documents, _, report = imported(registry)
    assert documents["ULR-00461.json"]["pos"] == "verb"
    assert [sense["id"] for sense in documents["ULR-00461.json"]["senses"]] == ["ULR-00461-2"]
    assert "ULR-00461 and ULR-05539 are one lexeme after a merge; the variant pair is left out" in report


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


def test_a_category_the_registry_gives_without_senses_is_left_to_decide(registry):
    documents, _, report = imported(registry)
    assert "pos" not in documents["ULR-02000.json"]
    assert "ULR-02000 ảdn: the registry says ADJ;N but has no senses to split; decide the category" in report


def test_the_import_is_repeatable_and_its_output_passes_the_checks(registry, tmp_path):
    files, _ = import_registry(registry)
    assert files == import_registry(registry)[0]
    output = tmp_path / "lexicon"
    output.mkdir()
    for name, text in files.items():
        (output / name).write_text(text, encoding="utf-8")
    assert messages(output) == []


def test_the_command_line_imports_into_a_new_directory_and_checks_it(registry, tmp_path):
    output, report = tmp_path / "lexicon", tmp_path / "report.md"
    command = [sys.executable, "-m", "agent.lexicon"]
    subprocess.run([*command, "import-ulr", str(registry), "--out-dir", str(output), "--report", str(report)], check=True)
    assert (output / "ULR-00349.json").is_file() and "ADJ;N" in report.read_text(encoding="utf-8")
    assert subprocess.run([*command, "check", str(output)], capture_output=True, text=True).returncode == 0
    again = subprocess.run([*command, "import-ulr", str(registry), "--out-dir", str(output)], capture_output=True, text=True)
    assert again.returncode != 0 and "new output directory" in again.stderr
    document = json.loads((output / "ULR-00349.json").read_text(encoding="utf-8"))
    broken = deepcopy(document)
    broken["senses"][0]["gloss"]["en"] = "?"
    (output / "ULR-00349.json").write_text(format_lexeme(broken), encoding="utf-8")
    failed = subprocess.run([*command, "check", str(output)], capture_output=True, text=True)
    assert failed.returncode == 1 and "ULR-00349.json: A question mark" in failed.stdout
