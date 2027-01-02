"""New and changed operator files are found when they matter: late folders, categories, files that keep their name."""

from pathlib import Path
import re
import runpy
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest.mock import patch


SRC = Path('install_scripts/OpFamRegistry/src')


def setup(**families):
    """The real FileManager with one installed family per keyword. reads counts how often each was read again."""
    with patch.object(sys, 'path', [str(SRC)] + sys.path):
        module = runpy.run_path(str(SRC / 'FileManager.py'), init_globals=dict(debug=lambda text: None))
    registry = NS(InstalledFams={}, RefreshLegacyCOMPCollection=lambda owner: None)
    registry.GetFamilyExt = lambda name: registry.InstalledFams[name].ext if name in registry.InstalledFams else None
    files = module['FileManager'](NS(), registry)
    files.refresh_search_words_cache = lambda *args, **kwargs: None
    reads = {}

    def add(name, folder):
        owner = NS(Properties=dict(operators_folder=str(folder), folder_cache={}, naming_convention=''))
        def refresh():
            reads[name] = reads.get(name, 0) + 1
            files.refresh_cache(name, owner.Properties['operators_folder'])
        owner.ext = NS(ownerComp=owner, Properties=owner.Properties, _refresh_folder=refresh)
        registry.InstalledFams[name] = owner
        files.refresh_cache(name, str(folder))
        return owner

    return NS(files=files, owners=NS(**{name: add(name, folder) for name, folder in families.items()}),
              reads=reads, menu=files.check_folders)


def write(path, data=b'tox'):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def cache(owner):
    return {name: entry['version'] for name, entry in owner.Properties['folder_cache'].items()}


def test_folder_that_appears_late():
    with TemporaryDirectory() as root:
        folder = Path(root, 'operators', 'Wave')        # neither level is there, as in a new project
        t = setup(Wave=folder)
        t.menu()
        assert not t.reads
        write(folder / 'tone_1.0.0.tox')
        t.menu()
        assert cache(t.owners.Wave) == {'tone': '1.0.0'} and t.reads == {'Wave': 1}
        t.menu()
        assert t.reads == {'Wave': 1}                   # nothing changed, nothing read


def test_every_kind_of_change():
    with TemporaryDirectory() as root:
        folder = Path(root)
        write(folder / 'mix' / 'tone_1.0.0.tox')
        write(folder / 'tone.json', b'{}')
        t = setup(Wave=folder, Other=folder / 'none')
        t.menu()
        assert not t.reads                              # the family read it when it registered
        steps = [lambda: write(folder / 'mix' / 'echo_1.0.0.tox'),
                 lambda: write(folder / 'mix' / 'tone_1.0.0.tox', b'a new build with the same name'),
                 lambda: write(folder / 'mix' / 'tone_1.0.0.json', b'{"OpInfo": {"op_label": "Tone"}}'),
                 lambda: write(folder / 'manifest.json', b'{}'),
                 lambda: (folder / 'mix' / 'echo_1.0.0.tox').unlink()]
        for count, step in enumerate(steps, 1):
            step()
            t.menu()
            assert t.reads == {'Wave': count}, (count, t.reads)
        assert cache(t.owners.Wave) == {'tone': '1.0.0'}
        write(folder / 'readme.txt')
        t.menu()
        assert t.reads == {'Wave': len(steps)}


def test_read_by_someone_else():
    with TemporaryDirectory() as root:
        t = setup(Wave=Path(root))
        write(Path(root, 'tone_1.0.0.tox'))
        t.files.refresh_cache('Wave', root)             # the Folder DAT, Studio or an updater was first
        t.menu()
        assert not t.reads and cache(t.owners.Wave) == {'tone': '1.0.0'}


def test_files_written_one_by_one():
    with TemporaryDirectory() as root:
        t = setup(Wave=Path(root))
        for count, name in enumerate(('tone', 'echo', 'drift'), 1):
            write(Path(root, name + '_1.0.0.tox'))      # a script that writes and places in one go
            t.files.check_folder('Wave')
            assert name in cache(t.owners.Wave) and t.reads == {'Wave': count}
        t.files.check_folder('Unknown')


def test_older_registries():
    # Studio copies OpManager into a 1.0.1 template, next to the FileManager of 1.0.1
    text = (SRC / 'OpManager.py').read_text(encoding='utf-8-sig')
    known = {'get_operator_source', 'refresh_cache', 'refresh_search_words_cache', '_parse_tox_info', '_parse_version'}
    assert set(re.findall(r'FileManager\.(\w+)', text)) <= known


def test_a_failing_family():
    with TemporaryDirectory() as root:
        t = setup(Broken=Path(root, 'a'), Wave=Path(root, 'b'))
        def fail():
            raise RuntimeError('broken')
        t.owners.Broken.ext._refresh_folder = fail
        write(Path(root, 'a', 'tone_1.0.0.tox'))
        write(Path(root, 'b', 'tone_1.0.0.tox'))
        t.menu()                                        # the menu still opens, with the other family up to date
        assert t.reads == {'Wave': 1}


if __name__ == '__main__':
    test_folder_that_appears_late()
    test_every_kind_of_change()
    test_read_by_someone_else()
    test_files_written_one_by_one()
    test_older_registries()
    test_a_failing_family()
    print('Passed the folder check: late folders, every kind of change, files written one by one, older registries and failures')
