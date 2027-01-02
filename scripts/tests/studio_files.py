"""File lamps and release history. Run from the project root without TouchDesigner."""
import hashlib
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS


def test_files():
    api = runpy.run_path('studio/FamilyRelease.py', init_globals={'app': NS(build='2025')})
    release = api['FamilyRelease'].__new__(api['FamilyRelease'])
    release.refused = ValueError
    release.findings = []
    release.rules = NS(finding=lambda *args: args)
    records, manifest, cache, first = [], {}, {}, {}
    release.Records = lambda: records
    with TemporaryDirectory() as folder:
        path = Path(folder, 'simple.tox')
        path.write_bytes(b'original')
        row = dict(id='folder:simple', type='simple', source='folder')
        release.store = NS(family=NS(id=3), _existing_entry=lambda _: {'path': str(path)},
                           _folder_target=lambda _: NS(load=lambda: manifest))

        def lamp():
            release.FileStatus([row], cache, first)
            return row['fileStatus']['state']

        assert lamp() == 'unknown'
        assert lamp() == 'same'
        path.write_bytes(b'outside edit')
        assert lamp() == 'changed' and '.tox changed' in row['fileStatus']['text']
        assert lamp() == 'changed'  # a refresh must not acknowledge the edit
        path.write_bytes(b'original')
        assert lamp() == 'same'
        manifest['OpInfo'] = {'op_version': '1.0.0', 'fam_version': '0.9.9'}
        manifest['Shortcuts'] = {'ctrl.g': 'Go'}
        assert lamp() == 'changed' and 'Manifest changed' in row['fileStatus']['text']
        snapshot = api['source_hashes'](hashlib.sha256(b'original').hexdigest(), manifest)
        entry = dict(source='folder', version='1.0.0', source_hashes=snapshot, inputs=0, outputs=0,
                     fingerprint='cleaned', parameters={})
        record = dict(version='1.0.0', state='written', td_build='2025', operators={'simple': entry})
        records.append(record)
        assert lamp() == 'changed'
        record['state'] = 'released'
        assert lamp() == 'same'
        first.clear()
        assert lamp() == 'same'  # a new session still has the published baseline
        manifest['OpInfo']['fam_version'] = '1.0.0'
        assert lamp() == 'same' and manifest['OpInfo']['fam_version'] == '1.0.0'
        manifest['OpInfo']['op_version'] = '1.0.1'
        assert lamp() == 'changed'
        manifest['OpInfo']['op_version'] = '1.0.0'
        assert lamp() == 'same'
        manifest['Shortcuts']['ctrl.g'] = 'Stop'
        assert lamp() == 'changed'
        manifest.clear()
        assert lamp() == 'changed'
        now = dict(entry, source_hashes=api['source_hashes'](snapshot['tox'], manifest))
        stage = NS(describe=lambda name: now, staged={'simple': {'row_id': row['id']}})
        release.first_seen = first
        assert release._compare('simple', stage, None)['fileStatus']['state'] == 'changed'
        result = release._compare('simple', stage, record)
        assert result['change'] == 'changed' and release.findings[-1][0] == 'warning'
        del entry['source_hashes']  # older release records still use their fingerprints
        assert release._compare('simple', stage, record)['change'] == 'same'
        row['source'] = 'patched'
        record['operators']['simple (file)'] = now
        assert lamp() == 'same'
        path.unlink()
        assert lamp() == 'error'


if __name__ == '__main__':
    test_files()
    print('Studio external file checks passed')
