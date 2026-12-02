"""Unit tests for bootstrap DULAT lookup behavior."""

import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from project_paths import ProjectPaths
from scripts.bootstrap_tablet_labeling import discover_input_files, load_dulat_forms, process_file


def _init_bootstrap_schema(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.execute("CREATE TABLE translations(entry_id INTEGER, text TEXT)")
    cur.execute(
        "CREATE TABLE entries("
        "entry_id INTEGER PRIMARY KEY, lemma TEXT, homonym TEXT, pos TEXT, text TEXT)"
    )
    cur.execute(
        "CREATE TABLE forms(entry_id INTEGER, text TEXT, morphology TEXT, cert TEXT, notes TEXT)"
    )
    cur.execute(
        "CREATE TABLE attestations("
        "entry_id INTEGER, ug TEXT, translation TEXT, citation TEXT, kind TEXT)"
    )
    conn.commit()


class BootstrapTabletLabelingTest(unittest.TestCase):
    def test_fallback_prefers_ktu1_family_for_homonym_lemmas(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "dulat.sqlite"
            conn = sqlite3.connect(db_path)
            _init_bootstrap_schema(conn)
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO entries(entry_id, lemma, homonym, pos) VALUES (1, 'tnn', 'I', 'DN')"
            )
            cur.execute(
                "INSERT INTO entries(entry_id, lemma, homonym, pos) VALUES (2, 'tnn', 'II', 'PN')"
            )
            cur.execute("INSERT INTO translations(entry_id, text) VALUES (1, 'dragon')")
            cur.execute("INSERT INTO attestations(entry_id, citation) VALUES (1, 'CAT 1.6 VI:51')")
            cur.execute("INSERT INTO attestations(entry_id, citation) VALUES (2, 'CAT 4.35:13')")
            conn.commit()
            conn.close()

            forms_map = load_dulat_forms(db_path)
            self.assertIn("tnn", forms_map)
            ids = {e.entry_id for e in forms_map["tnn"]}
            self.assertEqual(ids, {1})

    def test_fallback_prefers_ktu1_homonyms_for_other_lemmas(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "dulat.sqlite"
            conn = sqlite3.connect(db_path)
            _init_bootstrap_schema(conn)
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO entries(entry_id, lemma, homonym, pos) VALUES (1, 'abc', 'I', 'n. m.')"
            )
            cur.execute(
                "INSERT INTO entries(entry_id, lemma, homonym, pos) VALUES (2, 'abc', 'II', 'PN')"
            )
            cur.execute("INSERT INTO translations(entry_id, text) VALUES (1, 'first')")
            cur.execute("INSERT INTO translations(entry_id, text) VALUES (2, 'second')")
            cur.execute("INSERT INTO attestations(entry_id, citation) VALUES (1, 'CAT 1.1 I:1')")
            cur.execute("INSERT INTO attestations(entry_id, citation) VALUES (2, 'CAT 4.35:13')")
            conn.commit()
            conn.close()

            forms_map = load_dulat_forms(db_path)
            self.assertIn("abc", forms_map)
            ids = {e.entry_id for e in forms_map["abc"]}
            self.assertEqual(ids, {1})

    def test_fallback_keeps_all_when_no_ktu1_family_present(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "dulat.sqlite"
            conn = sqlite3.connect(db_path)
            _init_bootstrap_schema(conn)
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO entries(entry_id, lemma, homonym, pos) VALUES (1, 'xyz', 'I', 'n. m.')"
            )
            cur.execute(
                "INSERT INTO entries(entry_id, lemma, homonym, pos) VALUES (2, 'xyz', 'II', 'PN')"
            )
            cur.execute("INSERT INTO translations(entry_id, text) VALUES (1, 'first')")
            cur.execute("INSERT INTO translations(entry_id, text) VALUES (2, 'second')")
            cur.execute("INSERT INTO attestations(entry_id, citation) VALUES (1, 'CAT 4.1:1')")
            cur.execute("INSERT INTO attestations(entry_id, citation) VALUES (2, 'CAT 4.35:13')")
            conn.commit()
            conn.close()

            forms_map = load_dulat_forms(db_path)
            self.assertIn("xyz", forms_map)
            ids = {e.entry_id for e in forms_map["xyz"]}
            self.assertEqual(ids, {1, 2})

    def test_load_dulat_forms_falls_back_to_lemma_when_form_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "dulat.sqlite"
            conn = sqlite3.connect(db_path)
            _init_bootstrap_schema(conn)
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO entries(entry_id, lemma, homonym, pos) VALUES (1, 'tnn', 'I', 'DN')"
            )
            cur.execute(
                "INSERT INTO entries(entry_id, lemma, homonym, pos) VALUES (2, 'tnn', 'II', 'PN')"
            )
            cur.execute("INSERT INTO translations(entry_id, text) VALUES (1, 'dragon')")
            cur.execute("INSERT INTO attestations(entry_id, citation) VALUES (1, 'CAT 1.6 VI:51')")
            cur.execute("INSERT INTO attestations(entry_id, citation) VALUES (2, 'CAT 1.16 V:31')")
            conn.commit()
            conn.close()

            forms_map = load_dulat_forms(db_path)
            self.assertIn("tnn", forms_map)
            ids = {e.entry_id for e in forms_map["tnn"]}
            self.assertEqual(ids, {1, 2})

    def test_load_dulat_forms_keeps_form_lookup_priority_over_lemma_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "dulat.sqlite"
            conn = sqlite3.connect(db_path)
            _init_bootstrap_schema(conn)
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO entries(entry_id, lemma, homonym, pos) VALUES (1, 'abc', 'I', 'DN')"
            )
            cur.execute(
                "INSERT INTO entries(entry_id, lemma, homonym, pos) VALUES (2, 'abc', 'II', 'PN')"
            )
            cur.execute("INSERT INTO forms(entry_id, text) VALUES (1, 'abc')")
            cur.execute("INSERT INTO translations(entry_id, text) VALUES (1, 'first')")
            cur.execute("INSERT INTO translations(entry_id, text) VALUES (2, 'second')")
            conn.commit()
            conn.close()

            forms_map = load_dulat_forms(db_path)
            self.assertIn("abc", forms_map)
            ids = {e.entry_id for e in forms_map["abc"]}
            self.assertEqual(ids, {1})

    def test_process_file_resolves_token_from_lemma_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "dulat.sqlite"
            in_path = Path(tmp_dir) / "in.tsv"
            out_path = Path(tmp_dir) / "out.tsv"
            conn = sqlite3.connect(db_path)
            _init_bootstrap_schema(conn)
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO entries(entry_id, lemma, homonym, pos) VALUES (1, 'tnn', 'I', 'DN')"
            )
            cur.execute("INSERT INTO translations(entry_id, text) VALUES (1, 'dragon')")
            cur.execute("INSERT INTO attestations(entry_id, citation) VALUES (1, 'CAT 1.6 VI:51')")
            conn.commit()
            conn.close()

            in_path.write_text("1\ttnn\ttnn\t[[t]]nn\n", encoding="utf-8")
            forms_map = load_dulat_forms(db_path)
            process_file(in_path, out_path, forms_map)
            line = out_path.read_text(encoding="utf-8").splitlines()[0]

            self.assertNotIn("DULAT: NOT FOUND", line)
            self.assertNotIn("[[", line)
            self.assertIn("\ttnn(I)/\ttnn (I)\tDN\tdragon\t", line)

    def test_load_dulat_forms_applies_form_text_alias_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "dulat.sqlite"
            conn = sqlite3.connect(db_path)
            _init_bootstrap_schema(conn)
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO entries(entry_id, lemma, homonym, pos) VALUES (1, '/l-s-m/', '', 'vb')"
            )
            cur.execute("INSERT INTO forms(entry_id, text) VALUES (1, 'tslmn')")
            cur.execute("INSERT INTO translations(entry_id, text) VALUES (1, 'to run')")
            conn.commit()
            conn.close()

            forms_map = load_dulat_forms(db_path)
            self.assertIn("tlsmn", forms_map)
            ids = {e.entry_id for e in forms_map["tlsmn"]}
            self.assertEqual(ids, {1})

    def test_load_dulat_forms_generates_weak_final_prefixed_alias(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "dulat.sqlite"
            conn = sqlite3.connect(db_path)
            _init_bootstrap_schema(conn)
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO entries(entry_id, lemma, homonym, pos) VALUES (1, '/ġ-l-y/', '', 'vb')"
            )
            cur.execute("INSERT INTO forms(entry_id, text) VALUES (1, 'tġly')")
            cur.execute("INSERT INTO translations(entry_id, text) VALUES (1, 'to wither')")
            conn.commit()
            conn.close()

            forms_map = load_dulat_forms(db_path)
            self.assertIn("tġl", forms_map)
            ids = {e.entry_id for e in forms_map["tġl"]}
            self.assertEqual(ids, {1})

    def test_load_dulat_forms_uses_forms_block_fallback_from_entry_text(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "dulat.sqlite"
            conn = sqlite3.connect(db_path)
            _init_bootstrap_schema(conn)
            cur = conn.cursor()
            entry_text = (
                "<b>¶ Forms:</b> G suffc. <i>ġly</i>; prefc. <i>yġly</i>; inf. <i>ġly</i>. "
                "D suffc. <i>ġltm</i>; prefc. <i>tġly</i>, <i>tġl</i> (?). <br><b>G</b>."
            )
            cur.execute(
                "INSERT INTO entries(entry_id, lemma, homonym, pos, text) "
                "VALUES (1, '/ġ-l-y/', '', 'vb', ?)",
                (entry_text,),
            )
            cur.executemany(
                "INSERT INTO forms(entry_id, text) VALUES (1, ?)",
                [("ġly",), ("yġly",)],
            )
            cur.execute("INSERT INTO translations(entry_id, text) VALUES (1, 'to wither')")
            conn.commit()
            conn.close()

            forms_map = load_dulat_forms(db_path)
            self.assertIn("tġl", forms_map)
            ids = {e.entry_id for e in forms_map["tġl"]}
            self.assertEqual(ids, {1})

    def test_load_dulat_forms_does_not_index_word_break_suffix_as_standalone_form(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "dulat.sqlite"
            conn = sqlite3.connect(db_path)
            _init_bootstrap_schema(conn)
            cur = conn.cursor()
            entry_text = (
                "<b>¶ Forms:</b> prefc. <i>ytn</i>{.}<i>hm</i>, <i>ytnn</i>, "
                "<i>ytn</i>{.}<i>nn</i>; impv. <i>tn</i>. <br><b>G</b>."
            )
            cur.execute(
                "INSERT INTO entries(entry_id, lemma, homonym, pos, text) "
                "VALUES (1, '/y-t-n/', '', 'vb', ?)",
                (entry_text,),
            )
            cur.execute("INSERT INTO forms(entry_id, text) VALUES (1, 'ytn')")
            cur.execute("INSERT INTO translations(entry_id, text) VALUES (1, 'to give')")
            conn.commit()
            conn.close()

            forms_map = load_dulat_forms(db_path)
            self.assertIn("ytnhm", forms_map)
            self.assertIn("ytnnn", forms_map)
            self.assertNotIn("hm", forms_map)
            self.assertNotIn("nn", forms_map)

    def test_load_dulat_forms_does_not_index_bracketed_tail_as_standalone_form(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "dulat.sqlite"
            conn = sqlite3.connect(db_path)
            _init_bootstrap_schema(conn)
            cur = conn.cursor()
            entry_text = (
                "<b>¶ Forms:</b> G prefc. <i>yqb</i>, suff. <i>yq</i>[<i>bh</i>]. <br><b>G</b>."
            )
            cur.execute(
                "INSERT INTO entries(entry_id, lemma, homonym, pos, text) "
                "VALUES (1, '/n-q-b/', '', 'vb', ?)",
                (entry_text,),
            )
            cur.execute("INSERT INTO forms(entry_id, text) VALUES (1, 'yqb')")
            cur.execute("INSERT INTO translations(entry_id, text) VALUES (1, 'to pierce')")
            conn.commit()
            conn.close()

            forms_map = load_dulat_forms(db_path)
            self.assertIn("yqbh", forms_map)
            self.assertNotIn("bh", forms_map)

    def test_load_dulat_forms_does_not_collapse_non_ascii_form_letters(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "dulat.sqlite"
            conn = sqlite3.connect(db_path)
            _init_bootstrap_schema(conn)
            cur = conn.cursor()
            entry_text = (
                "<b>¶ Forms:</b> sg. <i>śśw</i>; f. <i>śśwt</i>; pl. <i>sswm</i>, <i>śśwm</i>."
            )
            cur.execute(
                "INSERT INTO entries(entry_id, lemma, homonym, pos, text) "
                "VALUES (1, 's:śs/św', '', 'n. m.', ?)",
                (entry_text,),
            )
            cur.execute("INSERT INTO forms(entry_id, text) VALUES (1, 'sswm')")
            cur.execute("INSERT INTO translations(entry_id, text) VALUES (1, 'horse')")
            conn.commit()
            conn.close()

            forms_map = load_dulat_forms(db_path)
            self.assertIn("sswm", forms_map)
            self.assertNotIn("wm", forms_map)

    def test_discover_input_files_uses_source_glob_when_no_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            agent_root = root / "agent"
            (agent_root / "pipeline").mkdir(parents=True)
            (agent_root / "pyproject.toml").write_text("[project]\nname='test'\n", encoding="utf-8")
            source_dir = agent_root / "generated_sources" / "cuc_tablets_tsv" / "0.2.6"
            source_dir.mkdir(parents=True)
            first = source_dir / "KTU 1.1.tsv"
            second = source_dir / "KTU 1.2.tsv"
            first.write_text("", encoding="utf-8")
            second.write_text("", encoding="utf-8")
            paths = ProjectPaths(anchor=agent_root)

            with patch(
                "scripts.bootstrap_tablet_labeling.ensure_generated_cuc_tablet_sources",
                return_value=None,
            ) as refresh:
                files = discover_input_files(
                    paths=paths,
                    inputs=[],
                    source_dir=source_dir,
                    source_glob="KTU 1.*.tsv",
                    skip_source_refresh=False,
                )

            refresh.assert_called_once()
            self.assertEqual(files, [first.resolve(), second.resolve()])

    def test_discover_input_files_resolves_basenames_against_source_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            agent_root = root / "agent"
            (agent_root / "pipeline").mkdir(parents=True)
            (agent_root / "pyproject.toml").write_text("[project]\nname='test'\n", encoding="utf-8")
            source_dir = agent_root / "generated_sources" / "cuc_tablets_tsv" / "0.2.6"
            source_dir.mkdir(parents=True)
            target = source_dir / "KTU 1.3.tsv"
            target.write_text("", encoding="utf-8")
            paths = ProjectPaths(anchor=agent_root)

            with patch(
                "scripts.bootstrap_tablet_labeling.ensure_generated_cuc_tablet_sources",
                return_value=None,
            ):
                files = discover_input_files(
                    paths=paths,
                    inputs=["KTU 1.3.tsv"],
                    source_dir=source_dir,
                    source_glob="KTU *.tsv",
                    skip_source_refresh=False,
                )

            self.assertEqual(files, [target.resolve()])

    def test_process_file_gives_figures_the_numeric_row_without_dulat_lookup(self) -> None:
        # `16` is a synthetic figure token; a DULAT form keyed on it must not leak in.
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            src = root / "KTU 9.1.tsv"
            out = root / "out.tsv"
            src.write_text("# KTU 9.1 1\n300002\t16\t16\t16\n", encoding="utf-8")
            forms_map = {"16": [object()]}

            process_file(src, out, forms_map)

            self.assertEqual(
                out.read_text(encoding="utf-8"),
                "# KTU 9.1 1\n300002\t16\t16\t\tnumeric\t\t\n",
            )


if __name__ == "__main__":
    unittest.main()
