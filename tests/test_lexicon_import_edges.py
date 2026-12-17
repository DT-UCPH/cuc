"""Edge cases of the registry import that today's registry does not have."""
import json
from pathlib import Path
import tempfile

import pytest
from agent.lexicon.ulr_import import import_registry
from agent.lexicon.model import check_lexicon

HEAD = {
    "lexemes.tsv": "uli\tlemma\tdiscriminator\tcoarse_pos\tstatus\tsuperseded_by",
    "lexeme_sources.tsv": "uli\tsource_code\tsource_key\tconfidence\treview\tevidence",
    "lexeme_senses.tsv": "sense_id\tuli\tn\tpos\tgender\tstem\tgloss_en\tgloss_ru\tgloss_uk\tgloss_he\tgloss_de",
    "lexeme_mapping.tsv": "source_code\tsource_key\tuli\tdecided_by\tnote",
    "lexeme_merges.tsv": "duplicate_uli\tcanonical_uli\tnote",
    "lexeme_variants.tsv": "uli_a\tuli_b\tnote",
}


def registry(tmp_path, **tables):
    d = tmp_path / "reg"
    d.mkdir()
    for name, head in HEAD.items():
        rows = tables.get(name.replace(".tsv", ""), [])
        (d / name).write_text("\n".join([head, *rows]) + "\n", encoding="utf-8")
    return d


def run(tmp_path, d, **kw):
    files, report = import_registry(d, **kw)
    out = Path(tempfile.mkdtemp(dir=tmp_path))
    for n, t in files.items():
        (out / n).write_text(t, encoding="utf-8")
    return files, report, [f"{i['file']}: {i['message']}" for i in check_lexicon(out)]


def art(lemma, pos, text="", homonym=""):
    return {"lemma": lemma, "homonym": homonym, "pos": pos, "text": text, "page": ""}


# 1. notALexeme deletes a lexeme still listed in by_dulat -> KeyError in final propagate()
def test_not_a_lexeme_then_dulat_reference_crashes(tmp_path):
    d = registry(tmp_path,
                 lexemes=["ULR-00001\tfoo\t\t\tactive\t", "ULR-00002\tbar\t\t\tactive\t"],
                 lexeme_sources=["ULR-00001\tDULAT\t1\t1.000\tauto\t", "ULR-00002\tDULAT\t2\t1.000\tauto\t"])
    dulat = {"1": art("foo", ""), "2": art("bar", "", "see <i>foo</i>")}
    run(tmp_path, d, dulat=dulat, decisions={"lexemes": {"ULR-00001": {"notALexeme": "x"}}})


# 2. preliminary merge into a lexeme that a later decision merges/removes -> chain/dangling redirect
@pytest.mark.parametrize("second", [{"mergeInto": "ULR-00003", "note": "n"}, {"notALexeme": "x"}])
def test_merge_target_later_merged_or_removed(tmp_path, second):
    d = registry(tmp_path,
                 lexemes=[f"ULR-0000{i}\tw{i}\t\tN\tactive\t" for i in (1, 2, 3)],
                 lexeme_sources=[f"ULR-0000{i}\tDULAT\t{i}\t1.000\tauto\t" for i in (1, 2, 3)])
    files, report, issues = run(tmp_path, d, decisions={"lexemes": {
        "ULR-00001": {"mergeInto": "ULR-00002", "note": "n"}, "ULR-00002": second}})
    assert issues == []


# 2b. registry redirect into a lexeme the preliminary pass merges/removes
@pytest.mark.parametrize("decision", [{"mergeInto": "ULR-00003", "note": "n"}, {"notALexeme": "x"}])
def test_registry_redirect_target_merged_by_preliminary(tmp_path, decision):
    d = registry(tmp_path,
                 lexemes=["ULR-00001\tw1\t\tN\tsuperseded\tULR-00002",
                          "ULR-00002\tw2\t\tN\tactive\t", "ULR-00003\tw3\t\tN\tactive\t"],
                 lexeme_sources=[f"ULR-0000{i}\tDULAT\t{i}\t1.000\tauto\t" for i in (2, 3)])
    files, report, issues = run(tmp_path, d, decisions={"lexemes": {"ULR-00002": decision}})
    assert issues == []


# 3. decision naming a derived (split) id -> KeyError on labels[]
def test_decision_on_derived_id(tmp_path):
    d = registry(tmp_path, lexemes=["ULR-00001\tw\t\tN;ADJ\tactive\t"],
                 lexeme_sources=["ULR-00001\tDULAT\t1\t1.000\tauto\t"])
    files, _, _ = run(tmp_path, d)
    derived = next(n[:-5] for n in files if n.startswith("ULR-") and n != "ULR-00001.json")
    run(tmp_path, d,
        decisions={"lexemes": {derived: {"notALexeme": "x"}}})


# 4. superseded_by a retired lexeme (or an unknown uli) -> dangling redirect
def test_redirect_to_retired(tmp_path):
    d = registry(tmp_path, lexemes=["ULR-00001\tw1\t\tN\tsuperseded\tULR-00002",
                                    "ULR-00002\tw2\t\tN\tsuperseded\t"])
    files, report, issues = run(tmp_path, d)
    assert issues == []


# 5. link to a merged lexeme whose target is split by senses: dulat link reaches only the first part
def test_merged_link_to_split_target(tmp_path):
    d = registry(tmp_path,
                 lexemes=["ULR-00001\tw1\t\tN\tsuperseded\tULR-00002", "ULR-00002\tbʕl\tII\tN\tactive\t"],
                 lexeme_senses=["ULR-00002-1\tULR-00002\t1\tnoun\t\t\tlord\t\t\t\t",
                                "ULR-00002-2\tULR-00002\t2\tdivine_name\t\t\tBaal\t\t\t\t"],
                 lexeme_sources=["ULR-00001\tDULAT\t9\t1.000\tauto\t", "ULR-00002\tDULAT\t1\t1.000\tauto\t"])
    files, report, issues = run(tmp_path, d)
    docs = {n: json.loads(t) for n, t in files.items() if n.startswith("ULR-000") is False and n.startswith("ULR-")}
    docs.update({n: json.loads(t) for n, t in files.items() if n.startswith("ULR-")})
    have = {n: sorted(l["key"] for l in v.get("sources", [])) for n, v in docs.items()}
    assert all("9" in keys for n, keys in have.items() if n != "ULR-00001.json"), have


# 6. empty list of parts in decisions -> lexeme without senses
def test_empty_parts(tmp_path):
    d = registry(tmp_path, lexemes=["ULR-00001\tw\t\t\tactive\t"])
    files, report, issues = run(tmp_path, d, decisions={"lexemes": {"ULR-00001": []}})
    assert issues == [], issues


# 7. by_dulat stale: preliminary split parts not indexed -> reference inherits a single category
def test_reference_to_preliminary_split(tmp_path):
    d = registry(tmp_path,
                 lexemes=["ULR-00001\tfoo\t\t\tactive\t", "ULR-00002\tbar\t\t\tactive\t"],
                 lexeme_sources=["ULR-00001\tDULAT\t1\t1.000\tauto\t", "ULR-00002\tDULAT\t2\t1.000\tauto\t"])
    dulat = {"1": art("foo", ""), "2": art("bar", "", "see <i>foo</i>")}
    files, report, issues = run(tmp_path, d, dulat=dulat, decisions={"lexemes": {"ULR-00001": [
        {"pos": "noun", "sense": {"pos": "noun"}}, {"pos": "verb", "sense": {"pos": "verb"}}]}})
    bar = json.loads(files["ULR-00002.json"])
    assert "pos" not in bar, "inherited one category although foo is noun and verb"
