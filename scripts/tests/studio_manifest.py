"""Run from the root without TouchDesigner. Verify the registry's per-key precedence and undo."""
from collections import UserDict, UserList
from contextlib import nullcontext
import json
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest.mock import patch


def test_manifest():
    api = runpy.run_path('studio/OperatorStore.py')
    Manifest, Refused, restore = (api[key] for key in ('Manifest', 'EditRefused', 'restore'))
    dats = {'FamManifest/' + name: NS(text='{}', valid=True) for name in api['RULES']}
    master = NS(id=33, name='simple', path='/masters/simple', isCOMP=True, op=dats.get)
    store = NS(name='Family', family=NS(id=42), registry=NS(), refused=Refused, _type_of=lambda _: 'simple',
               _existing_master=lambda _: master, _target=lambda _: None)
    dats['FamManifest'] = NS(op=lambda name: dats['FamManifest/' + name])
    doc = {'Shortcuts': {'ctrl.r': 'Render', 'alt.e': {'callback': 'onEdit'}},
           'StateRetain': {'.': {'storage': ['*', '!temp'], 'extensions': {'Test': ['enabled:stub']}}}}

    def refused(fn, expected):
        try:
            fn()
        except Refused as exc:
            assert expected in str(exc), exc
        else:
            raise AssertionError('Expected refusal')

    m = Manifest(store, 'embedded:simple')
    refused(lambda: m.save(dict(doc, StateRetain={'.': {'storage': 'one'}}), m.stamp), 'list')
    assert all(dat.text == '{}' for key, dat in dats.items() if '/' in key)
    changes = m.save(doc, m.stamp)
    latest = Manifest(store, 'embedded:simple')
    assert latest.document == doc
    refused(lambda: latest.save(doc, m.stamp), 'changed')
    assert restore(changes, True) == 0
    assert Manifest(store, 'embedded:simple').document == m.document
    assert restore(changes, False) == 0
    with TemporaryDirectory() as folder:
        sidecar = Path(folder, 'simple.json')
        shared = Path(folder, 'manifest.json')
        file = NS(path='simple.tox', name='simple.tox', Describe=lambda: {'warning': 'older'})
        store.operator_file = NS(OperatorFile=lambda *_: file, read_bytes=lambda _: b'fake',
                                 LoadedFile=lambda *_: nullcontext(master))
        store._existing_entry = lambda _: {'path': file.path}
        store._file_name = lambda _: 'simple'
        target = api['FileTarget'](str(sidecar), starter={'op_type': 'simple'})
        assert target.parse('  \n') == {}
        refused(lambda: target.parse('{"OpInfo":[]}'), 'JSON object')
        store._folder_target = lambda _: target
        key = 'folder:simple'
        restore(changes, True)
        m = Manifest(store, key)
        created = m.save(doc, m.stamp)
        assert target.load() == dict(doc, OpInfo={'op_type': 'simple'})
        assert restore(created, True) == 0 and not sidecar.exists()

        target = api['FileTarget'](str(shared), key='simple')
        sibling = {'OpInfo': {'op_type': 'untouched'}}
        shared.write_text(json.dumps({'other': sibling, 'simple': dict(doc, other=42)}))
        dats['FamManifest/Shortcuts'].text = '{"ctrl.r": "Play"}'
        m = Manifest(store, key)
        assert m.document['Shortcuts']['ctrl.r'] == 'Play'
        refused(lambda: m.save(doc, m.stamp), 'Confirm')
        edited = dict(m.document, StateRetain={})
        changes = m.save(edited, m.stamp)
        assert target.load()['Shortcuts']['ctrl.r'] == 'Render'  # preserve shadowed JSON
        assert target.load()['other'] == 42 and not target.load()['StateRetain']
        assert json.loads(shared.read_text())['other'] == sibling
        assert restore(changes, True) == 0
        assert Manifest(store, key).document == m.document


def test_registry():
    # TD wraps nested sidecar data in dependency objects, including shortcut callbacks.
    helpers = dict.fromkeys(('REGISTRY_NAME', 'LEGACY_REGISTRY_NAME', 'sanitize_name',
                             'ensure_manifest_tags', 'apply_family_color', 'resolve_op_type'))
    modules = dict(RegistryHelpers=NS(**helpers), TDStoreTools=NS(DependDict=UserDict, DependSet=set))
    with patch.dict(sys.modules, modules):
        manager = runpy.run_path('install_scripts/OpFamRegistry/src/OpManager.py')['OpManager'](None, None)
        shortcut = runpy.run_path('install_scripts/OpFamRegistry/src/ShortcutManager.py')['ShortcutManager']
    dats = {key: NS(text='{}') for key in ('StateRetain', 'Shortcuts', 'ParRetain')}
    manifest = NS(op=dats.get)
    state = UserDict({'.': UserDict({'storage': UserList(['config'])})})
    action = UserDict({'callback': 'onTest'})
    assert manager._validate_StateRetain(None, None, manifest, state) == {'.': {'storage': ['config']}}
    assert json.loads(dats['StateRetain'].text) == {'.': {'storage': ['config']}}
    assert manager._validate_Shortcuts(None, None, manifest, UserDict({'ctrl.r': action})) == {'ctrl.r': {'callback': 'onTest'}}
    events = []
    probe = NS(shortcutDict={'ctrl.r': {('Wave', 'test'): action}}, currentOps=['copy'],
               _getFamOpType=lambda _: ('Wave', 'test'), _execCallback=lambda *args: events.append(args))
    shortcut.onShortcut(probe, 'ctrl.r')
    assert events == [('copy', action, 'ctrl.r', 'Wave', 'test')]


if __name__ == '__main__':
    test_manifest()
    test_registry()
    print('Passed embedded, sidecar and shared manifest editing, override precedence, stale saves and undo')
