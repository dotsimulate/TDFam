"""Run from the root without TouchDesigner. Model only the node APIs used by the rename."""
from contextlib import nullcontext
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import TestCase, main

sys.path.insert(0, 'studio')
import OperatorPromote
import OperatorRename as rename
from OperatorStore import EditRefused

rename.tdu = OperatorPromote.tdu = NS(base=lambda name: name.rstrip('0123456789'))


class Shortcuts(dict):
    def getRaw(self):
        return self


class Node:
    def __init__(self, path, kind='tone', tags=()):
        self.path, self.name, self.id = path, path.split('/')[-1], id(self)
        self.valid = self.isCOMP = True
        self.storage, self.tags = {}, set()
        self.store = self.storage.__setitem__
        self.par = NS(enableexternaltox=NS(eval=lambda: False))
        self.info = NS(text=json.dumps(dict(op_type=kind, op_name=kind, op_label='My Label', custom=42)),
                       valid=True, path=path + '/FamManifest/OpInfo', par=NS())
        self.manifest = NS(tags=set(tags), op={'OpInfo': self.info}.get)
        self.op = {'FamManifest': self.manifest}.get
        self.parent = lambda: NS(children=[self])

    def kind(self):
        return json.loads(self.info.text)['op_type']


class RenameTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        rename.project = NS(folder=self.temp.name)
        self.master = Node('/masters/tone2')
        self.placed = Node('/show/my_synth', tags=['<TYPE:tone>', 'preserve'])
        self.stub = Node('/show/stub', tags=['<STUB>', '<TYPE:tone>'])
        self.stub.storage['op_type'] = 'tone'
        self.legacy = Node('/show/legacy')
        self.legacy.tags = {'Fam', 'toneFam'}
        self.legacy.op = lambda _: None
        self.stub.manifest.name, self.stub.manifest.parent = 'FamManifest', lambda: self.stub
        self.others = [Node('/show/noise', 'noise')]
        rename.op = lambda _: NS(findChildren=lambda **_: [self.stub.manifest])
        self.registry = NS(valid=True, TagManager=None, ShortcutManager=NS(
            shortcutDict=Shortcuts({'alt.t': {('Fam', 'tone'): 'onTap', ('Else', 'tone'): 'onOther'}}),
            _persist=lambda: None))
        self.tables = {
            'group_mapping': NS(id=7, par=NS(), data=[['tone', 'Effects'], ['ToNe', 'noise'], ['', 'toney']]),
            'os_incompatible': NS(id=8, par=NS(), data=[['operator_name', 'mac', 'custom'], ['tone', '0', 'tone']])}
        self.config = NS(data_dat=lambda family, name: self.tables.get(name),
                         contents=lambda dat: dat.data, write=lambda dat, value: setattr(dat, 'data', value),
                         ConfigManager=lambda _: NS(on_table_change=lambda name: None))
        self.promoter = NS(_check_master=lambda _: None, _check_clone=lambda _: None,
                           HasPrevious=lambda _: False, _set_tags=lambda target, tags: setattr(target, 'tags', set(tags)))
        self.ext = NS(FindOps=lambda: [self.placed, self.legacy] + self.others, Properties={'operators_folder': self.temp.name})
        self.store = NS(name='Fam', family=NS(id=1, path='/Fam', valid=True), ext=self.ext, refused=EditRefused,
                        helpers=NS(resolve_op_type=lambda c, *_: (
                            next((t[6:-1] for t in c.tags if t.startswith('<TYPE:')), c.kind()), 'manifest')),
                        registry=self.registry, compare=NS(LINK='linked'), _masters=lambda: [self.master],
                        files=NS(get_operator_source=lambda _, key: self.master if key == self.master.kind() else None),
                        _type_of=lambda m: m.kind(), _folder_entries=lambda: {},
                        _file_name=lambda p: re.split('_v[0-9]', Path(p).stem)[0],
                        operator_file=NS(PREVIOUS='.previous', LoadedFile=lambda *_: nullcontext(
                            NS(isCOMP=True, op=lambda _: None, tags=[], storage={}))),
                        Operators=lambda: [dict(id='embedded:' + self.master.name, type=self.master.kind(),
                                                menu={'key': self.master.kind()})],
                        RefreshFamily=lambda: None)

    def plan(self, new='synth', confirm=False):
        return rename.OperatorRename(self.store, self.promoter, self.config, 'embedded:tone2', 'tone', new, confirm)

    def test_nodes_tables_shortcuts_undo_redo(self):
        self.placed.info.text = '{"op_type":"tone", "op_name":"special"}'
        before = self.master.info.text
        review = self.plan()
        self.assertEqual(self.master.info.text, before)
        self.assertEqual(review.plan['stubs'], ['/show/stub'])
        self.assertEqual(review.plan['copies'], ['/show/legacy', '/show/my_synth'])
        self.assertEqual([review.plan[k] for k in ('groups', 'rules', 'shortcuts')], [1, 1, 1])
        with self.assertRaises(EditRefused):
            review.applyRename(True)
        job = self.plan(confirm=True)
        self.assertEqual(review.plan['stamp'], job.plan['stamp'])
        event = job.applyRename(True)
        self.assertEqual(event['id'], 'embedded:synth2')
        self.assertEqual(self.placed.name, 'my_synth')
        self.assertEqual(self.master.kind(), 'synth')
        self.assertEqual(json.loads(self.master.info.text),
                         dict(op_type='synth', op_name='synth', op_label='My Label', custom=42))
        self.assertEqual(json.loads(self.placed.info.text)['op_name'], 'special')
        self.assertEqual(self.placed.manifest.tags, {'<TYPE:synth>', 'preserve'})
        self.assertEqual(self.legacy.tags, {'Fam', 'synthFam', '<TYPE:synth>'})
        self.assertEqual(self.stub.storage['op_type'], 'synth')
        self.assertEqual(self.tables['group_mapping'].data, [['tone', 'Effects'], ['synth', 'noise'], ['', 'toney']])
        self.assertEqual(self.tables['os_incompatible'].data[1], ['synth', '0', 'tone'])
        self.assertEqual(self.registry.ShortcutManager.shortcutDict['alt.t'],
                         {('Fam', 'synth'): 'onTap', ('Else', 'tone'): 'onOther'})
        self.assertEqual(job.applyRename(False)['id'], 'embedded:tone2')
        self.assertEqual(self.master.info.text, before)
        self.assertEqual(self.stub.storage['op_type'], 'tone')
        self.assertEqual(self.tables['group_mapping'].data[1][0], 'ToNe')
        job.applyRename(True)
        self.placed.info.text = '{}'
        with self.assertRaisesRegex(EditRefused, 'changed'):
            job.applyRename(False)
        self.assertEqual(self.master.kind(), 'synth')
        self.assertEqual(self.placed.info.text, '{}')

    def test_stale_and_conflicting_references(self):
        for invalid in ('Tone', 'synth1', '_new', '../new', 'tone', '', 'noise'):
            with self.subTest(invalid=invalid), self.assertRaises(EditRefused):
                self.plan(invalid)
        stamp = self.plan().plan['stamp']
        self.placed.info.text = '{"op_type":"tone","summary":"Updated by callback"}'
        self.assertNotEqual(stamp, self.plan().plan['stamp'])
        self.tables['group_mapping'].data[1][1] = 'Synth'
        with self.assertRaisesRegex(EditRefused, 'group_mapping'):
            self.plan()
        self.placed.storage['linked'] = True
        with self.assertRaisesRegex(EditRefused, 'Unlink'):
            self.plan()

    def test_undo_refuses_to_strand_new_copies(self):
        job = self.plan(confirm=True)
        job.applyRename(True)
        self.others.append(Node('/show/another', 'synth'))
        with self.assertRaisesRegex(EditRefused, 'Placed copies changed'):
            job.applyRename(False)
        self.assertEqual(self.master.kind(), 'synth')
        self.assertEqual(self.placed.kind(), 'synth')

    def files(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes() for p in self.root.rglob('*') if p.is_file()}

    def sources(self):
        category = self.root / 'Category'
        category.mkdir()
        (category / 'tone_v1.0.0.tox').write_bytes(b'tox-1')
        (category / 'tone_v1.0.0.tox.previous').write_bytes(b'prev')
        (self.root / 'tone_v2.0.0.tox').write_bytes(b'tox-2')
        data = dict(OpInfo=dict(op_type='tone', op_name='tone'), Shortcuts={'alt.t': 'Tap'}, StateRetain={})
        (self.root / 'tone_v2.0.0.json').write_text(json.dumps(data))
        for folder in (self.root, category):
            (folder / 'manifest.json').write_text(json.dumps(dict(tone=data, noise={'custom': True})))
        return self.files()

    def test_external_versions_shared_sidecars_and_undo(self):
        before = self.sources()
        review = self.plan()
        job = self.plan(confirm=True)
        self.assertEqual(self.files(), before)
        self.assertEqual(job.plan, review.plan)
        self.assertEqual(len(review.plan['files']), 6)
        job.applyRename(True)
        after = self.files()
        self.assertEqual(after['Category/synth_v1.0.0.tox.previous'], b'prev')
        self.assertEqual(after['synth_v2.0.0.tox'], b'tox-2')
        self.assertEqual(json.loads(after['synth_v2.0.0.json'])['Shortcuts'], {'alt.t': 'Tap'})
        for name in ('manifest.json', 'Category/manifest.json'):
            shared = json.loads(after[name])
            self.assertEqual(set(shared), {'synth', 'noise'})
            self.assertEqual(shared['synth']['OpInfo']['op_type'], 'synth')
            self.assertTrue(shared['noise']['custom'])
        job.applyRename(False)
        self.assertEqual(self.files(), before)
        job.applyRename(True)
        (self.root / 'synth_v2.0.0.tox').write_bytes(b'external')
        with self.assertRaisesRegex(EditRefused, 'changed'):
            job.applyRename(False)
        self.assertEqual(self.master.kind(), 'synth')
        self.assertEqual(self.files()['synth_v2.0.0.tox'], b'external')

    def test_no_overwrites_or_partial_commit(self):
        before = self.sources()
        target = self.root / 'synth_v2.0.0.json'
        target.write_text('{}')
        with self.assertRaisesRegex(EditRefused, 'existing'):
            self.plan()
        target.unlink()
        job = self.plan(confirm=True)
        calls = []
        def fail_once():
            calls.append(True)
            if len(calls) == 1:
                raise RuntimeError('Refresh failed')
        self.store.RefreshFamily = fail_once
        with self.assertRaisesRegex(EditRefused, 'Refresh failed'):
            job.applyRename(True)
        self.assertEqual(self.files(), before)
        self.assertEqual(self.master.kind(), 'tone')
        self.assertEqual(self.placed.kind(), 'tone')
        self.assertEqual(self.registry.ShortcutManager.shortcutDict['alt.t'][('Fam', 'tone')], 'onTap')
        self.assertEqual(len(calls), 2)

    def test_unrelated_broken_sidecar_and_changed_alias(self):
        source = self.root / 'instrument.tox'
        source.write_bytes(b'unchanged')
        sidecar = source.with_suffix('.json')
        sidecar.write_text('{"OpInfo":{"op_type":"tone"}}')
        (self.root / 'other.tox').write_bytes(b'other')
        (self.root / 'other.json').write_text('{')
        job = self.plan(confirm=True)
        job.applyRename(True)
        self.assertEqual(json.loads(sidecar.read_text())['OpInfo']['op_type'], 'synth')
        self.assertEqual(source.read_bytes(), b'unchanged')
        source.write_bytes(b'updated externally')
        with self.assertRaisesRegex(EditRefused, 'changed'):
            job.applyRename(False)
        self.assertEqual(json.loads(sidecar.read_text())['OpInfo']['op_type'], 'synth')
        self.assertEqual((self.root / 'other.json').read_text(), '{')

    def test_corrupt_target_or_broken_registry_cannot_commit(self):
        self.sources()
        sidecar = self.root / 'tone_v2.0.0.json'
        sidecar.write_text('{')
        with self.assertRaisesRegex(EditRefused, 'tone_v2.0.0.json'):
            self.plan()
        sidecar.write_text('{"OpInfo":{"op_type":"tone"}}')
        before = self.files()
        self.store.files.get_operator_source = lambda *_: None
        with self.assertRaisesRegex(EditRefused, 'resolve'):
            self.plan(confirm=True).applyRename(True)
        self.assertEqual(self.files(), before)
        self.assertEqual(self.master.kind(), 'tone')


if __name__ == '__main__':
    main()
