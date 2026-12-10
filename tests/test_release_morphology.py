"""Check that published morphology points into the released Text-Fabric corpus."""

import json
from pathlib import Path
import subprocess
import sys

import pytest
from tf.fabric import Fabric

from agent.annotations.source import SourceExport, normalized_surface


ROOT = Path(__file__).resolve().parents[1]
VERSION = '0.4.0'


@pytest.fixture(scope='module')
def source_export(tmp_path_factory):
    directory = tmp_path_factory.mktemp('tf-morphology')
    subprocess.run(
        [sys.executable, str(ROOT / 'agent/scripts/export_text_fabric_tablet_sources.py'),
         '--tf-version', VERSION, '--out-dir', str(directory)],
        check=True,
    )
    return SourceExport(directory, VERSION)


def test_automatic_tables_cover_the_released_tokens(source_export):
    paths = sorted((ROOT / 'auto_parsing' / VERSION).glob('KTU *.tsv'))
    assert {path.name for path in paths} == {
        path.name for path in source_export.directory.glob('KTU *.tsv')
    }
    for path in paths:
        source = source_export.tablet(path.stem)
        seen = set()
        for line in path.read_text(encoding='utf-8').splitlines():
            fields = line.split('\t')
            if fields[0].isdigit():
                token = int(fields[0])
                assert token in source.words, (path.name, token)
                assert normalized_surface(fields[1]) == normalized_surface(source.words[token].surface), (
                    path.name, token
                )
                seen.add(token)
        assert seen == source.words.keys(), path.name


def test_other_or_unassigned_languages_keep_their_words_without_ugaritic_analysis(source_export):
    api = Fabric(locations=str(ROOT / 'tf' / VERSION), silent='deep').load('language type', silent='deep')
    covered_languages = set()
    for path in sorted((ROOT / 'auto_parsing' / VERSION).glob('KTU *.tsv')):
        source = source_export.tablet(path.stem)
        seen = set()
        reference = None
        for line in path.read_text(encoding='utf-8').splitlines():
            fields = line.split('\t')
            if line.startswith('# '):
                reference = fields[0][2:]
            if not fields[0].isdigit():
                continue
            token = int(fields[0])
            language = api.F.language.v(token)
            if language == 'Ugaritic' or api.F.type.v(token) == 'numeric':
                continue
            assert token not in seen, (path.name, token)
            seen.add(token)
            assert source.words[token].line == reference, (path.name, token)
            assert normalized_surface(fields[1]) == normalized_surface(source.words[token].surface), (
                path.name, token
            )
            assert fields[2:6] == ['?'] * 4, (path.name, token)
            assert fields[6] == '', (path.name, token)  # The language is in TF, not in a comment.
            covered_languages.add(language)
    assert covered_languages == {'Hurrian', 'Akkadian', None}


def test_annotations_point_to_words_in_the_released_text(source_export):
    for path in sorted((ROOT / 'annotations').glob('KTU *.json')):
        document = json.loads(path.read_text(encoding='utf-8'))
        if document['corpus']['tfVersion'] != VERSION:
            continue
        source = source_export.tablet(document['tablet'])
        for annotation in document['annotations']:
            for reference in annotation.get('words', []):
                token = reference['tokenId']
                assert token in source.words, (path.name, token)
                word = source.words[token]
                assert normalized_surface(reference['surface']) == normalized_surface(word.surface), (
                    path.name, token
                )
                assert reference['signSpan'] == word.sign_span, (path.name, token)


def test_held_out_words_have_proposals_outside_the_automatic_tables(source_export):
    path = ROOT / 'auto_parsing' / VERSION / 'held_out_words.json'
    api = Fabric(locations=str(ROOT / 'tf' / VERSION), silent='deep').load('language type', silent='deep')
    words = {}
    for tablet in source_export.directory.glob('KTU *.tsv'):
        words.update(source_export.tablet(tablet.stem).words)
    proposals = json.loads(path.read_text(encoding='utf-8'))
    assert proposals
    for token, rows in proposals.items():
        assert api.F.language.v(int(token)) != 'Ugaritic' and api.F.type.v(int(token)) != 'numeric', token
        for surface, analysis, *rest in rows:
            assert len(rest) == 4, token
            assert normalized_surface(surface) == normalized_surface(words[int(token)].surface), token
            assert analysis not in ('', '?'), token
