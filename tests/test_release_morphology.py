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


def automatic_tables():
    return {path.stem: json.loads(path.read_text(encoding='utf-8'))
            for path in sorted((ROOT / 'auto_parsing' / VERSION).iterdir())}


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
    tables = automatic_tables()
    assert tables.keys() == {path.stem for path in source_export.directory.glob('KTU *.tsv')}
    for tablet, table in tables.items():
        assert (table['tablet'], table['tfVersion']) == (tablet, VERSION)
        source = source_export.tablet(tablet)
        words = [word for line in table['lines'] for word in line['words']]
        assert [word['tokenId'] for word in words] == list(source.words), tablet
        for word in words:
            assert normalized_surface(word['surface']) == normalized_surface(
                source.words[word['tokenId']].surface), (tablet, word['tokenId'])


def test_tables_record_the_language_of_every_word_and_analyse_all_alike():
    """A user of the tables decides by the language whether a Ugaritic analysis applies."""
    api = Fabric(locations=str(ROOT / 'tf' / VERSION), silent='deep').load('language type', silent='deep')
    analysed = set()
    for tablet, table in automatic_tables().items():
        for word in (word for line in table['lines'] for word in line['words']):
            token = word['tokenId']
            assert word['language'] == (api.F.language.v(token) or 'unassigned').lower(), (tablet, token)
            assert word['writingSystem'] == 'alphabetic', (tablet, token)
            assert not any('No Ugaritic analysis' in item['comment'] for item in word['alternatives']), (tablet, token)
            if api.F.type.v(token) != 'numeric' and any(item['analysis'] != '?' for item in word['alternatives']):
                analysed.add(word['language'])
    assert analysed == {'ugaritic', 'hurrian', 'akkadian', 'unassigned'}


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
