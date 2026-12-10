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


def test_words_of_every_language_are_analysed_alike(source_export):
    """The language is in TF. A user of the tables decides by it whether a Ugaritic analysis applies."""
    api = Fabric(locations=str(ROOT / 'tf' / VERSION), silent='deep').load('language type', silent='deep')
    words, analysed = {}, {}
    for path in (ROOT / 'auto_parsing' / VERSION).glob('KTU *.tsv'):
        for line in path.read_text(encoding='utf-8').splitlines():
            fields = line.split('\t')
            if not fields[0].isdigit() or api.F.type.v(int(fields[0])) == 'numeric':
                continue
            language = api.F.language.v(int(fields[0]))
            assert 'No Ugaritic analysis' not in fields[6], (path.name, fields[0])
            words.setdefault(language, set()).add(fields[0])
            if fields[2] != '?':
                analysed.setdefault(language, set()).add(fields[0])
    assert words.keys() == analysed.keys() == {'Ugaritic', 'Hurrian', 'Akkadian', None}
    assert not (ROOT / 'auto_parsing' / VERSION / 'held_out_words.json').exists()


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
