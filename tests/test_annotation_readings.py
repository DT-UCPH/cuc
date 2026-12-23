"""Words that TF joins or divides differently from an analysis, and letters that an analysis restores."""

from copy import deepcopy
import json
from pathlib import Path

from agent.annotations.editing import annotations_of, edit_place, editor_fields, save_place, tokens_of_reading
from agent.annotations.linguistics import lint_morphology
from agent.annotations.readings import (
    analyses_of_word, letters, normalized, packed, reading_of, source_reading, unpacked)
from agent.annotations.source import TabletSource
from agent.annotations.upgrade import upgrade_document
from agent.annotations.validation import format_document, validate_document

import pytest


ROOT = Path(__file__).resolve().parents[1]
RAW = (
    "#---------------------------- KTU 1.1 II:13\n"
    "9\tšb\tšb\t[     ]šb   \n"
    "#---------------------------- KTU 1.1 II:14\n"
    "10\tin\tin\t[   ]in { } \n"
    "11\tbb\tbb\tbb . \n"
    "12\tdkym\tdkym\tdkym . \n"
    "13\tw\tw\tw . \n"
    "14\tmkrn\tmkrn\tmkrn . \n"
    "15\tiṭʿnk\tiṭʿnk\tiṭʿnk\n"
    "#---------------------------- KTU 1.1 II:15\n"
    "16\typ\typ\typ\n"
    "#---------------------------- KTU 1.1 II:16\n"
    "17\tʿr\tʿr\t[ʿr  ] \n"
)
SOURCE = TabletSource("KTU 1.1", "0.4.0", RAW)
ALEX = {"reviewer": "Alex", "updated": "2026-01-01T00:00:00+00:00"}


def note(text, **values):
    return {**values, "content": [{"kind": "text", "text": text}]}


def form(analysis="", pos="", gloss="", reading=None, comments=()):
    return {"analysis": analysis, "dulat": "", "glos": "", "pos": pos, "gloss": gloss, "parallels": "",
            "comments": list(comments), "links": {}, **({"reading": reading} if reading is not None else {})}


def save(tokens, originals, forms, ids=None, **options):
    places = edit_place(SOURCE, tokens, originals, forms, ids or [None] * len(forms), ALEX, **options)
    assert validate_document(document(*places), SOURCE) == []
    return places


def document(*annotations):
    return {"schemaVersion": 4, "tablet": "KTU 1.1", "corpus": SOURCE.corpus,
            "annotations": sorted(annotations, key=SOURCE.sort_key)}


def shown(place):
    return [(reading_of(place, row), packed(row)["analysis"]) for row in place["alternatives"]]


def test_a_reading_is_written_as_an_edition_prints_it():
    assert normalized("  [n]šb  ʿr ") == "[n]šb ˤr"
    # Each word can be read by itself, so a bracket does not span words.
    assert normalized("[k bn]") == "[k] [bn]"
    assert normalized("a[b c]d") == "a[b] [c]d"
    assert letters("kr{k}[t] <n>[[x]]") == "krtn"
    words = [SOURCE.words[token].reference() for token in (9, 10, 11, 17)]
    assert source_reading(words) == "šb in bb [ˤr]"


def test_a_typed_reading_finds_the_words_it_covers():
    def covered(tokens, reading):
        return tokens_of_reading(SOURCE, tokens, reading)
    assert covered([10], "inbb") == covered([11], "inbb") == [10, 11]
    assert covered([10], "in bb") == [10, 11]
    # A word can go on in the next line, with letters that are restored there.
    assert covered([16], "yp[ʿr]") == [16, 17]
    # Restored letters and a corrected one are not the neighbour's.
    assert covered([9], "[n]šb") == [9]
    assert covered([12], "d k ym") == [12]
    assert covered([13], "tmkrn") == [13, 14]
    assert covered([14], "tmkrn") == [14]
    # The words of a place can also be given back.
    assert covered([10, 11], "in bb") == [10, 11]
    assert covered([10], "") == [10]


def test_two_words_become_one_and_two_again():
    first, = save([10], [], [form("in/", "n. m.", "none", comments=[{"new": True, "text": "On in."}])])
    second, = save([11], [], [form("bb/", "n. m.", "gate"), form("b+b", "prep.", "in", comments=[{"new": True, "text": "On bb."}])])
    whole = document(first, second)
    joined, = save([10, 11], annotations_of(whole, [10, 11]), [form("inbb/", "TN", "Inbb", "inbb")])
    assert [word["tokenId"] for word in joined["words"]] == [10, 11]
    assert joined["target"]["exact"].split() == ["[", "]in", "{", "}", "bb", "."]
    assert shown(joined) == [("inbb", "inbb/")]
    assert [issue for issue in lint_morphology(document(joined)) if issue["severity"] == "error"] == []

    # Read apart in every analysis, they are two annotations with their own identifiers again.
    apart = save([10, 11], [joined], [form("in/ bb/", "n. m. | n. m.", "none | gate", "in bb")])
    assert [(place["id"], shown(place)) for place in apart] == [
        (first["id"], [("in", "in/")]), (second["id"], [("bb", "bb/")])]


def test_another_reading_stands_beside_the_words_and_keeps_their_remarks():
    first, = save([10], [], [form("in/", "n. m.", "none", comments=[{"new": True, "text": "On in."}])])
    second, = save([11], [], [form("bb/", "n. m.", "gate"), form("b+b", "prep.", "in", comments=[{"new": True, "text": "On bb."}])])
    from agent.annotations.editing import place_of
    place = place_of(SOURCE, [10, 11], [first, second])
    assert shown(place) == [("in bb", "in/ bb/"), ("in bb", "in/ b+b")]
    forms = [{**editor_fields(row), "reading": row["reading"]} for row in place["alternatives"]]
    ids = [row["id"] for row in place["alternatives"]]
    both, = save([10, 11], [first, second], [*forms, form("inbb/", "TN", "Inbb", "inbb")], [*ids, None])
    assert [reading for reading, _ in shown(both)] == ["in bb", "in bb", "inbb"]
    # One TF word belongs to one annotation, and each TF word gets the analyses that concern it.
    assert [row["analysis"] for row in analyses_of_word(both, 1)] == ["bb/", "b+b", "inbb/"]
    again, = save([10, 11], [both], [*forms, form("inbb/", "TN", "Inbb", "inbb")], [row["id"] for row in both["alternatives"]])
    assert again == both

    # Without the joined reading the words are apart, and each has its own analyses and remarks.
    left, right = save([10, 11], [first, second], forms, ids)
    assert [len(left["alternatives"]), len(right["alternatives"])] == [1, 2]
    assert [comment["content"][0]["text"] for row in left["alternatives"] for comment in row["comments"]] == ["On in."]
    assert [comment["content"][0]["text"] for row in right["alternatives"] for comment in row["comments"]] == ["On bb."]


def test_one_word_is_read_as_several_with_an_analysis_for_each():
    place, = save([12], [], [form("d k(I) ym(II)/", "det. | prep. | n. m.", "of | like | sea", "d k ym"),
                             form("dkym/", "n. m.", "?")])
    several, one = place["alternatives"]
    assert [part["analysis"] for part in several["parts"]] == ["d", "k(I)", "ym(II)/"]
    assert "reading" not in one and one["gloss"] == ""
    assert unpacked(packed(several)) == several
    issues = [issue for issue in lint_morphology(document(place)) if "reconstruct" in issue["message"]]
    assert issues == []
    several["parts"][2]["analysis"] = "ḥr/"
    wrong, = [issue for issue in lint_morphology(document(place)) if "reconstruct" in issue["message"]]
    assert (wrong["alternative"], wrong["part"]) == (several["id"], 2)


def test_a_restored_letter_is_part_of_the_analysis():
    place, = save([9], [], [form("šb/", "n. m.", "old man"), form("nšb/", "n. m.", "portion", "[n]šb")])
    assert shown(place) == [("šb", "šb/"), ("[n]šb", "nšb/")]
    assert [issue for issue in lint_morphology(document(place)) if issue["severity"] == "error"] == []


@pytest.mark.parametrize("tokens, fields, message", [
    ([12], form("dk ym/", "n. | n.", "a | b", "d k ym"), "“d k ym” is 3 words. Give the analysis of each word"),
    ([12], form("d k ym/", "n.", "a | b | c", "d k ym"), "Give the POS of each word"),
    ([12], form("dkym/", "n.", "a", "dkym]…"), "use letters"),
    ([12], form("dkym/", "n.", "a", "dkym {x}"), "each word needs a letter|is 2 words"),
    ([10, 11], form("in/", "n.", "a", "in"), "leaves out a word"),
])
def test_a_reading_that_does_not_fit_its_analysis_is_refused(tokens, fields, message):
    with pytest.raises(ValueError, match=message):
        edit_place(SOURCE, tokens, [], [fields], [None], ALEX)


def version_3(*items):
    def alternative(index, analysis, pos="n.", gloss="x", comments=()):
        return {"id": f"00000000-0000-4000-8000-0000000001{index:02}", "language": "ugaritic", "writingSystem": "alphabetic",
                "analysis": analysis, "pos": pos, "gloss": gloss, "comments": list(comments), "parallels": []}
    annotations = []
    count = 0
    for index, (role, start, end, rows, extra) in enumerate(items):
        first, last = SOURCE.words[start[0]], SOURCE.words[end[0]]
        alternatives = []
        for row in rows:
            alternatives.append(alternative(count, *row))
            count += 1
        annotations.append({
            "id": f"00000000-0000-4000-8000-0000000000{index:02}", "role": role, "alternatives": alternatives,
            "target": SOURCE.target(first.point(start[1]), last.point(end[1] or len(last.text))), **extra})
    return {**document(*annotations), "schemaVersion": 3}


def words(*tokens):
    return {"words": [SOURCE.words[token].reference() for token in tokens]}


def test_joined_and_divided_words_of_version_3_are_converted():
    old = version_3(
        ("primary", (10, 0), (11, 0), [("inbb/",)], words(10, 11)),
        ("primary", (12, 0), (12, 0), [("d k(I) ym(II)/", "det. | prep. | n.", "of | like, as | sea"), ("dk ym/", "n.; n.", "a; b"), ("dkym/",)], words(12)),
        ("primary", (13, 0), (13, 0), [("w", "conj.", "and", [note("On w.")])], words(13)),
        ("primary", (14, 0), (14, 0), [("mkr/~n",)], words(14)),
        ("secondary", (13, 0), (14, 0), [("!t!mkr[n", "vb", "sell", [note("Or this.")])], {"editedSurface": "tmkrn", **ALEXS}),
        ("primary", (15, 0), (15, 0), [("iṭˤnk/",)], words(15)),
        ("secondary", (15, 1), (15, 4), [("ṭˤn/",)], {"editedSurface": "ṭˤn"}),
        ("primary", (16, 0), (17, 0), [("ypˤr[",)], {**words(16, 17), "reconstruction": "legacy-combined-surface"}),
    )
    new = upgrade_document(deepcopy(old))
    assert validate_document(new, SOURCE) == []
    assert [shown(place) for place in new["annotations"]] == [
        [("inbb", "inbb/")],
        [("d k ym", "d k(I) ym(II)/"), ("dk ym", "dk ym/"), ("dkym", "dkym/")],
        [("w mkrn", "w mkr/~n"), ("tmkrn", "!t!mkr[n")],
        [("iṭˤnk", "iṭˤnk/"), ("i ṭˤn k", "? ṭˤn/ ?")],
        [("yp[ˤr]", "ypˤr[")],
    ]
    divided, = new["annotations"][1]["alternatives"][1:2]
    assert [(part["pos"], part["gloss"]) for part in divided["parts"]] == [("n.", "a"), ("n.", "b")]
    joined = new["annotations"][2]
    assert joined["attribution"] == ALEXS["attribution"]
    assert [[comment["content"][0]["text"] for comment in row["comments"]] for row in joined["alternatives"]] == [
        ["On w."], ["Or this."]]
    # A file that was converted, or merged from both versions, is converted only where it is old.
    assert format_document(upgrade_document(deepcopy(new))) == format_document(new)
    mixed = {**new, "annotations": [*new["annotations"][1:], old["annotations"][0]]}
    assert format_document(upgrade_document(mixed)) == format_document(new)


ALEXS = {"attribution": {"reviewer": "Alex"}}


def test_two_ranges_beside_each_other_are_one_reading():
    old = version_3(
        ("primary", (13, 0), (14, 0), [("wmkrn/",)], words(13, 14)),
        ("secondary", (13, 0), (13, 0), [("w",)], words(13)),
        ("secondary", (14, 0), (14, 0), [("mkrn/",)], words(14)),
    )
    place, = upgrade_document(old)["annotations"]
    assert shown(place) == [("wmkrn", "wmkrn/"), ("w mkrn", "w mkrn/")]


def test_a_range_over_words_without_an_analysis_needs_the_text():
    old = version_3(("secondary", (13, 0), (14, 0), [("!t!mkr[n",)], {"editedSurface": "tmkrn"}))
    with pytest.raises(ValueError, match="CUC Reviewer"):
        upgrade_document(deepcopy(old))
    place, = upgrade_document(old, SOURCE)["annotations"]
    assert validate_document(document(place), SOURCE) == []
    assert shown(place) == [("tmkrn", "!t!mkr[n")]


def test_no_analysis_of_the_corpus_holds_several_words_in_one_field():
    for path in sorted((ROOT / "annotations").glob("KTU *.json")):
        for place in json.loads(path.read_text(encoding="utf-8"))["annotations"]:
            for row in place["alternatives"]:
                for part in row.get("parts", [row]):
                    assert " | " not in part["pos"] + part["gloss"] and " " not in part["analysis"], place["target"]


def saved_beside(annotations, tokens, forms, ids=None):
    """All annotations after the editor saved `forms` at the place `tokens`."""
    replaced, new = save_place(SOURCE, document(*annotations), tokens, forms, ids or [None] * len(forms), ALEX)
    result = sorted([*(item for item in annotations if item not in replaced), *new], key=SOURCE.sort_key)
    assert validate_document(document(*result), SOURCE) == []
    return result


def analyses(annotations):
    return [([word["surface"] for word in item["words"]],
             [(reading_of(item, row), editor_fields(row)["analysis"]) for row in item["alternatives"]]) for item in annotations]


def two_words():
    return [*save([10], [], [form("in/", "n. m.", "lack", comments=[{"new": True, "text": "DULAT, p. 1."}])]),
            *save([11], [], [form("bb/", "PN", "Bb", comments=[{"new": True, "text": "DULAT, p. 2."}])])]


def test_a_reading_that_covers_the_next_word_replaces_both():
    first, second = two_words()
    joined, = saved_beside([first, second], [10], [form("inbb/", "TN", "Inbb", "inbb", editor_fields(first["alternatives"][0])["comments"])],
                           [first["alternatives"][0]["id"]])
    assert analyses([joined]) == [(["in", "bb"], [("inbb", "inbb/")])]
    assert joined["alternatives"][0]["id"] == first["alternatives"][0]["id"]
    # Nothing that was said about the other word is lost.
    assert [comment["content"][0]["text"] for comment in joined["alternatives"][0]["comments"]] == [
        "DULAT, p. 1.", "DULAT, p. 2."]


def test_the_two_words_stay_beside_the_joined_one_until_it_is_removed():
    first, second = two_words()
    kept = {**editor_fields(first["alternatives"][0]), "reading": ""}
    place, = saved_beside([first, second], [10], [kept, form("inbb/", "TN", "Inbb", "inbb")],
                          [first["alternatives"][0]["id"], None])
    assert analyses([place]) == [(["in", "bb"], [("in bb", "in/ bb/"), ("inbb", "inbb/")])]
    apart = place["alternatives"][0]
    again = saved_beside([place], [10, 11], [{**editor_fields(apart), "reading": "in bb"}], [apart["id"]])
    assert analyses(again) == [(["in"], [("in", "in/")]), (["bb"], [("bb", "bb/")])]


def test_a_word_that_is_read_with_another_one_is_not_joined_a_second_time():
    first, second = two_words()
    joined = saved_beside([first, second], [10], [form("inbb/", "TN", "Inbb", "inbb")])
    dkym = save([12], [], [form("dkym/", "PN", "Dkym")])
    with pytest.raises(ValueError, match="is read together"):
        save_place(SOURCE, document(*joined, *dkym), [12], [form("bbdkym/", "PN", "x", "bbdkym")], [None], ALEX)


def test_a_join_after_a_break_covers_the_last_sign_even_when_the_gap_is_not_retyped():
    source = TabletSource("KTU 1.5", "0.4.0", (
        "#---------------------------- KTU 1.5 II:26\n"
        "194866\txxxxxxxxxxxtbʿ\txxxxxxxxxxxtbʿ\t[xxxxxxxxxxx]tbʿ  \n"
        "194867\tṯ\tṯ\tṯ\n"
    ))
    for text in ("[xxxxxxxxxxx]⸢t⸣bʿṯ", "⸢t⸣bʿṯ", "[]⸢t⸣bʿ ṯ"):
        assert tokens_of_reading(source, [194866], text) == [194866, 194867]
    for text in ("⸢t⸣bʿ", "bʿṯ", "ṯ"):
        assert tokens_of_reading(source, [194866], text) == [194866]
