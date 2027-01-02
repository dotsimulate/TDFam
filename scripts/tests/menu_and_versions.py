"""Check the wire filter of OP Create and the version of operators that have none, without TouchDesigner."""
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace as NS
from unittest.mock import MagicMock, patch

REGISTRY = Path('install_scripts/OpFamRegistry')


class Table:
    """A table DAT, as far as the menu reads one."""

    def __init__(self, *rows):
        self.data = [[str(v) for v in row] for row in rows]
        self.numRows = len(rows)

    def __getitem__(self, key):
        row, col = key
        if isinstance(row, str):
            row = next((i for i, r in enumerate(self.data) if r[0] == row), None)
        if isinstance(col, str):
            col = self.data[0].index(col) if col in self.data[0] else None
        if row is None or col is None:
            return None
        value = self.data[row][col]
        return type('Cell', (), {'val': value, '__str__': lambda self: self.val})()


def test_wire_filter():
    menu = [('name', 'opType'), ('', ''), ('glow', 'glowFX'), ('tint_op', 'tintFX')]
    dragged = NS(path='/project1/noise1')
    wires = runpy.run_path(str(REGISTRY / 'fam_script_callbacks.py'),
                           init_globals=dict(op={'/project1/noise1': dragged}.get))['wire_filter']
    seen = []

    def fitting(answer, *variables):
        table = Table(*variables)
        dialog = NS(op=lambda path: table)
        registry = NS(CallHook=lambda *args: seen.append(args) or answer)
        return wires(NS(parent=lambda depth: dialog), registry, 'FX', Table(*menu), 'TOP')

    wire = ('source', 'output'), ('nodepath', '/project1/noise1')
    assert fitting(['Tint Op', 'GLOW'], *wire) == {'tint_op', 'glow'}
    assert seen.pop() == ('FX', '_FilterMenu', 'output', 'TOP', dragged, ['glow', 'tint'])
    assert fitting([], *wire) == set()
    # A hook that returns nothing, True or a string, or a registry without the hook, filters nothing
    for answer in (None, True, 'nohook'):
        assert fitting(answer, *wire) is None
    assert fitting([], ('source', 'input'), ('nodepath', '/gone')) == set() and seen[-1][4] is None
    assert fitting([], ('source', 'input')) == set() and seen[-1][4] is None
    seen.clear()
    for source in ('menu', 'doubleclick', 'key', ''):
        assert fitting([], ('source', source), wire[1]) is None
    assert fitting([]) is None and not seen


def test_enter():
    """Enter in the search field places the best match, and nothing when the best match fits neither search nor wire."""
    drawn = Table(('name', 'family'), ('', ''), ('glow', 'FX'))

    def enter(score):
        tables = dict(node_detail=drawn, destil=Table(('name', 'family', 'score'), ('glow', 'FX', score)))
        opcreate = NS(op=lambda name: NS(op=tables.get))
        resolve = runpy.run_path(str(REGISTRY / 'fam_panel_execute.py'),
                                 init_globals=dict(parent=NS(OPCREATE=opcreate)))['_resolve_row']
        return resolve(-8358)[1]

    assert enter('4.5') == 2 and enter('0') == -1


def test_swap():
    """onPlaceOp can name another operator of the family in lookupName, and OP Create places that one."""
    drawn = Table(('name', 'label', 'family', 'opType'), ('', '', '', ''), ('instrument', 'Instrument', 'FX', 'instrumentFX'))

    def click(result, known=('instrument', 'instrumentFX', 'vst_host')):
        made, placed, events = [], [], []
        clone = object()

        def hook(family, name, *args):
            events.append(name)
            return result if name == '_PlaceOp' else None

        def manage(family, op_type, display_name):
            made.append((family, op_type, display_name))
            return clone if op_type in known else None

        registry = NS(InstalledFams={'FX': NS()}, CallHook=hook, ext=NS(OpFamRegistryExt=NS(manageOpClone=manage)))
        nodetable = NS(op={'node_detail': drawn}.get, panel=NS(rselect=0))
        opcreate = NS(op={'nodetable': nodetable}.get, par=NS(winclose=NS(pulse=lambda: events.append('close'))))
        pane = NS(placeOPs=lambda ops, **wires: placed.append(ops == [clone]))
        env = dict(parent=NS(OPCREATE=opcreate), op=NS(FAMREGISTRY=registry), ui=NS(panes=NS(current=pane)))
        runpy.run_path(str(REGISTRY / 'fam_panel_execute.py'), init_globals=env)['onValueChange'](1, -1)
        return made, placed, events

    same = [('FX', 'instrumentFX', 'instrument')], [True], ['_PlaceOp', 'close', '_PostPlaceOp']
    assert click({'returnValue': True, 'lookupName': 'instrument'}) == same
    assert click({'returnValue': True}) == same and click('nohook') == same and click(True) == same
    assert click({'returnValue': True, 'lookupName': 'vst_host'}) == ([('FX', 'vst_host', 'vst_host')],) + same[1:]
    # A name that the family does not have places nothing and closes the menu
    assert click({'returnValue': True, 'lookupName': 'typo'}) == ([('FX', 'typo', 'typo')], [], ['_PlaceOp', 'close'])
    # The other answers of the hook win over a changed name
    assert click({'returnValue': None, 'lookupName': 'vst_host'}) == ([], [], ['_PlaceOp'])
    assert click({'returnValue': False, 'lookupName': 'vst_host'}) == ([], [], ['_PlaceOp', 'close'])


def test_unversioned():
    class Pars(dict):
        __getattr__ = dict.__getitem__

        def __getitem__(self, name):
            return self.get(name)

    def operator(name, info, version=None):
        dat = NS(text=json.dumps(info))
        manifest = NS(op={'OpInfo': dat}.get)
        pars = Pars(Version=NS(eval=lambda: version)) if version else Pars()
        return NS(name=name, path='/' + name, par=pars, isCOMP=True, op={'FamManifest': manifest, 'FamManifest/OpInfo': dat}.get), manifest, dat

    helpers = NS(REGISTRY_NAME='TDXFamRegistry', LEGACY_REGISTRY_NAME='TDFamRegistry',
                 sanitize_name=lambda name, base=True: name, ensure_manifest_tags=None, apply_family_color=None, resolve_op_type=None)
    env = dict(tdu=NS(base=lambda name: name), families={}, absTime=NS(frame=1), OP=NS)
    with patch.object(sys, 'path', [str(REGISTRY / 'src')] + sys.path), patch.dict(sys.modules, RegistryHelpers=helpers):
        manager = runpy.run_path(str(REGISTRY / 'src/OpManager.py'), init_globals=env)['OpManager']
    parse = lambda version: tuple(int(n) for n in version.split('.'))
    ops = manager(None, NS(FileManager=NS(_parse_version=parse), RegisteredFams={}))
    ops._unwrap_for_json = lambda value: value
    owner = NS(par=NS(Version=NS(eval=lambda: '2.0.0')), Properties={'family_name': 'FX', 'compatible_types': []})

    def written(info=(), version=None, file=None):
        comp, manifest, dat = operator('glow', dict(info), version)
        ops._validate_OpInfo(owner, comp, manifest, tox_file_version=file)
        result = json.loads(dat.text)
        assert result['fam_version'] == '2.0.0'
        return result['op_version']

    assert written() == '0.0.0'
    assert written(file='1.3.0') == '1.3.0'
    assert written(version='1.1.0') == written(version='1.1.0', file='1.3.0') == '1.1.0'
    assert written({'op_version': '2.0.0'}) == '2.0.0'      # an older stamp could be meant, so it stays
    assert written({'op_version': '0.0.0'}, version='0.4.0') == '0.4.0'
    bare, _, _ = operator('glow', {})
    assert ops.GetOpInfo(bare, owner)['op_version'] == '0.0.0'
    assert not ops.GetOpInfo(bare, None).get('op_version')


def test_file_names():
    """Both forms the docs name are read, whatever form the template asks for. New files follow the family's own."""
    folder = str(REGISTRY / 'src')
    with patch.object(sys, 'path', [folder, 'studio'] + sys.path), patch.dict(sys.modules, RegistryHelpers=MagicMock()):
        parse = runpy.run_path(folder + '/FileManager.py', init_globals=dict(families={}))['FileManager']._parse_tox_info
        with patch.dict(sys.modules, FamilyRelease=MagicMock(), OperatorStore=MagicMock()):
            named = runpy.run_path('studio/OperatorFile.py', init_globals=dict(COMP=NS))['versioned_name']

    def family(convention):
        ext = NS(Properties={'naming_convention': convention} if convention is not None else {})
        return NS(ext=ext, files=NS(_parse_tox_info=lambda ext, name: parse(None, ext, name)))

    template, dashed = r'(.+)_(\d+\.\d+\.\d+)\.tox$', r'(.+)-(\d+\.\d+\.\d+)\.tox$'
    for convention in (None, '', template, dashed):
        read = lambda name: parse(None, family(convention).ext, name)
        assert read('noise_gen_v1.2.0.tox') == read('noise_gen_1.2.0.tox') == ('noise_gen', '1.2.0')
        assert read('my_op.tox') == ('my_op', None) and read('lfo_v2.tox') == ('lfo_v2', None)
        assert read('notes.txt') == (None, None)
    assert parse(None, family(dashed).ext, 'glow-1.0.0.tox') == ('glow', '1.0.0')
    assert [named(family(c), 'glow', '1.0.0') for c in (None, '', template, dashed)] == [
        'glow_v1.0.0.tox', 'glow_v1.0.0.tox', 'glow_1.0.0.tox', 'glow-1.0.0.tox']


if __name__ == '__main__':
    test_wire_filter()
    test_enter()
    test_unversioned()
    test_file_names()
    print('Passed the wire filter, Enter, operator versions and file names')
