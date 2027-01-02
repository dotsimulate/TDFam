"""Exercise the same five DATs through callback, Studio and legacy layouts."""
from copy import deepcopy
from pathlib import Path
import json
import runpy
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

from studio_menu import Op, Pars, par, refused


class Dat:
    def __init__(self, value):
        self.isTable = isinstance(value, list)
        self.data = value
        self.fail_once = False

    def rows(self):
        return [[NS(val=v) for v in row] for row in self.data]

    def clear(self):
        self.data = []

    def appendRow(self, row):
        if self.fail_once:
            self.fail_once = False
            raise ValueError('write interrupted')
        self.data.append(row)

    text = property(lambda self: self.data, lambda self, value: setattr(self, 'data', value))


class Family:
    isCOMP = True

    def __init__(self, api, external=None):
        self.par = {'Infocomp': NS(eval=lambda: external, style='COMP') if external else None}
        self.children = {k: Dat([row]) for k, row in api['HEADERS'].items()}
        self.children['family_info'] = Dat('{}')
        self.children['TDXFamRegistry'] = object()
        self.op = self.children.get


def test_template():
    """Only stock, self-contained DATs in a new 1.0.1 copy receive the compatibility fixes."""
    api = runpy.run_path('studio/FamilySettings.py')
    prepare = api['prepare_template']
    version = '1.0.1'

    class Params:
        def __getitem__(self, key):
            return getattr(self, key, None)

    def script(text, link=''):
        return NS(text=text, isDAT=True, par=NS(file=NS(eval=lambda: link)))

    registry = NS(par=Params())
    registry.par.Version = NS(eval=lambda: version)
    original = script('old code')
    digest = api['_hash'](original)
    prepare.__globals__['STOCK_MANAGERS'] = [('OpManager', digest), ('ShortcutManager', digest)]
    modules = {'TDXFamRegistry': registry, 'TDXFamRegistry/OpManager': original,
               'TDXFamRegistry/ShortcutManager': script('old code\n# custom')}
    staged = NS(op=modules.get)
    studio = NS(op=lambda name: script('fixed ' + name))
    prepare(studio, staged, ValueError)
    assert original.text == 'fixed FamilyOpManager'
    assert modules['TDXFamRegistry/ShortcutManager'].text.endswith('# custom')
    linked = modules['TDXFamRegistry/OpManager'] = script('old code', 'project.py')
    prepare(studio, staged, ValueError)
    assert linked.text == 'old code'
    version = '1.0.2'
    newer = modules['TDXFamRegistry/OpManager'] = script('old code')
    prepare(studio, staged, ValueError)
    assert newer.text == 'old code'
    controls = Mock()
    internal = api['prepare_internal_info']
    internal.__globals__['install_info_controls'] = controls
    modules['config_datexec_dat'] = studio.op('FamilyWatch')
    modules['src/config_system'] = script('custom config')
    internal(studio, staged, ValueError)
    controls.assert_not_called()
    modules['src/config_system'] = studio.op('FamilyConfig')
    internal(studio, staged, ValueError)
    controls.assert_called_once_with(staged, ValueError)


def test_linked_sources():
    """Only reload a known first-batch DAT still synced to its original source."""
    api = runpy.run_path('studio/FamilySettings.py')
    batch = runpy.run_path('scripts/migrations/studio_authoring.py', init_globals={'_STUDIO_AUTHORING_BATCH': True})
    filename = 'install_scripts/src/config_system.py'
    dat = NS(text='old = True', par=NS(syncfile=NS(eval=lambda: synced)))
    family = NS(op={'src/config_system': dat}.get)
    helpers = dict(api, STOCK_CONFIG=api['_hash'](dat))

    def reloads(link=filename, source='updated = True'):
        return list(batch['_stock_reloads'](family, helpers, lambda _: link, lambda _: source))

    synced = True
    assert reloads() == [dat]
    helpers['PRE_PULSE_CONFIG'], helpers['STOCK_CONFIG'] = helpers['STOCK_CONFIG'], 'different'
    assert reloads() == [dat]  # replay the previous version of studio_authoring.py
    assert not reloads(source=dat.text)
    assert not reloads(link='custom.py')
    synced = False
    assert not reloads()
    synced = True
    dat.text += '\n# user modification'
    assert not reloads()


def test_info_pulse():
    mode, ui = NS(CONSTANT='constant'), Mock()
    env = dict(ParMode=mode, ui=ui, baseCOMP=object, op=NS())
    api = runpy.run_path('install_scripts/src/config_system.py', init_globals=env)
    network = Op('/package')
    occupied = Op('/package/TDXFam_Info', network)
    occupied.OPType, occupied.nodeX, occupied.nodeY = 'baseCOMP', 200, 0
    occupied.nodeWidth, occupied.nodeHeight = 160, 130
    family = Family(api)
    family.path, family.nodeX, family.nodeY = '/package/family', 0, 0
    family.parent = lambda: network
    family.relativePath = lambda target: target.name
    link = NS(mode=mode.CONSTANT, val='', style='COMP', eval=lambda: network.op(link.val))
    family.par = Pars(Infocomp=link, Createinfocomp=NS(isPulse=True, label='Create Info COMP'))
    family.op('settings').appendRow(['user', 'two\twords'])
    for name in api['DATA']:
        dat = family.op(name)
        dat.isDAT, dat.expose, dat.par, dat.tags = True, True, Pars(), {'tracked'}

    def create(kind, name):
        assert network.op(name) is None
        comp = Op('/package/' + name, network)
        comp.destroy = lambda: network.children.remove(comp)
        def copy(source, name):
            dat = deepcopy(source)
            dat.name = name
            comp.children.append(dat)
            if broken and name == 'settings':
                dat.clear()
            return dat
        comp.copy = copy
        return comp

    network.create = create
    installer = NS(ownerComp=family)  # 1.0.1 dispatcher without a built-in handler
    manager = api['ConfigManager'](installer)
    manager.ensure_tables_exist()
    broken = False
    installer.onParCreateinfocomp()
    ui.messageBox.assert_not_called()
    owner = link.eval()
    assert (owner.name, owner.nodeX, owner.nodeY) == ('TDXFam_Info2', 400, 0)
    assert network.op('TDXFam_Info') is occupied and not occupied.children
    assert api['read_document'](family)['settings'] == {'user': 'two\twords'}
    assert all(not family.op(n).expose and owner.op(n).expose and not owner.op(n).tags for n in api['DATA'])
    installer.onParCreateinfocomp()
    assert link.eval() is owner and len(network.children) == 2
    ui.undo.endBlock.assert_called_once()
    owner.destroy()
    broken = True
    refused(lambda: api['create_info_comp'](family), 'lost data')
    assert network.children == [occupied] and link.val == 'TDXFam_Info2'
    broken = False
    installer.onParCreateinfocomp()
    assert link.eval() is not owner and link.eval().name == 'TDXFam_Info2'
    link.val = ''
    link.mode = 'expression'
    refused(lambda: api['create_info_comp'](family), 'constant mode')
    link.mode = mode.CONSTANT
    family.op('settings').path = 'settings'
    family.op('settings').par.file = par('external.tsv')
    refused(lambda: api['create_info_comp'](family), 'Unlink')
    assert len(network.children) == 2


def test_config():
    api = runpy.run_path('install_scripts/src/config_system.py')
    legacy = Family(api, Family(api))
    legacy.children['TDFamRegistry'] = legacy.children.pop('TDXFamRegistry')
    assert api['info_comp'](legacy) is legacy  # existing custom parameter with the same name
    for sibling in (None, Family(api)):
        family = Family(api, sibling)
        active = sibling or family
        installer = NS(ownerComp=family, Config={})
        manager = api['ConfigManager'](installer)
        manager.sync_tables_to_config()
        summaries = []
        def refresh():
            summaries.append(json.loads(family.op('family_info').text).get('summary'))
        installer.fam_registry = NS(valid=True, ext=NS(OpFamRegistryExt=NS(rebuildSummaries=refresh)))
        data = {
            'family_info': {'summary': 'Skál', 'PopMenu': [{'label': 'Open', 'callback': 'onOpen'}], 'custom': 3},
            'tables': {'group_mapping': {'Motion': ['one', 'two'], 'Empty': []},
                       'os_incompatible': {'one': {'windows': 1, 'mac': 0, 'exclude': 0}},
                       'label_replacements': {'_': ' ', 'td': ''}},
            'settings': {'show_ungrouped': '0', 'ungrouped_label': 'Other', 'developer': 'custom'},
        }
        assert manager.import_config(json.dumps(data))[0]
        assert manager.export_config() == data
        assert summaries == ['Skál']
        active.op('family_info').text = '{"summary":"edited directly"}'
        manager.on_table_change('family_info')
        assert summaries[-1] == 'edited directly'
        assert manager.import_config({'family_info': data['family_info']})[0]
        assert summaries[-1] == 'Skál'
        assert active.op('settings').data == family.op('settings').data
        assert active.op('family_info').text == family.op('family_info').text
        assert manager.import_config({'tables': {'replace_index': {'_': '-'}}})[0]
        data['tables']['label_replacements'] = {'_': '-'}
        assert manager.export_config() == data
        assert manager.import_config({'tables': {'label_replacements': {}, 'replace_index': {'x': 'y'}}})[0]
        data['tables']['label_replacements'] = {}
        assert manager.export_config() == data
        active.op('settings').data.append(['new', 'edited in TD'])
        manager.on_table_change('settings')
        assert manager.get_setting('new') == 'edited in TD'
        assert family.op('settings').data == active.op('settings').data
        manager.set_setting('new', 'from a callback')
        data['settings']['new'] = 'from a callback'
        assert manager.export_config() == data
        assert not manager.import_config({'tables': {'group_mapping': {'Bad': 'one'}}})[0]
        assert not manager.import_config({'tables': {'os_incompatible': {'bad': {'mac': 2}}}})[0]
        assert not manager.import_config({'settings': {}, 'family_info': {'PopMenu': 'broken'}})[0]
        assert not manager.import_config('{')[0]
        assert manager.export_config() == data
        active.op('settings').fail_once = True
        assert not manager.import_config({'tables': {'group_mapping': {}}, 'settings': {'new': 'lost'}})[0]
        assert manager.export_config() == data and installer.Config['group_mapping'] == data['tables']['group_mapping']
        # New operator puts its group here, in the order it was added, and out of any other group
        add = runpy.run_path('studio/FamilySettings.py')['add_to_group']
        family.valid = True
        store = NS(family=family, ext=installer, refused=ValueError, RefreshFamily=Mock())
        before = deepcopy(data['tables']['group_mapping'])
        config = NS(**api)
        groups = lambda: list(manager.export_config()['tables']['group_mapping'].items())
        first = add(store, config, ['three'], 'Motion')
        assert groups() == [('Motion', ['one', 'two', 'three']), ('Empty', [])]
        # Set group takes several. Those that are there keep their place, and one undo takes it all back.
        assert add(store, config, ['Two', 'one'], 'Motion') == [] and store.RefreshFamily.call_count == 1
        second = add(store, config, ['two', 'one', 'four'], 'Fresh')
        assert groups() == [('Motion', ['three']), ('Empty', []), ('Fresh', ['two', 'one', 'four'])]
        restore = runpy.run_path('studio/OperatorStore.py')['restore']
        assert restore(second, True) == 0 and groups() == [('Motion', ['one', 'two', 'three']), ('Empty', [])]
        assert restore(second, False) == 0 and groups()[2] == ('Fresh', ['two', 'one', 'four'])
        # Undo of an older change leaves newer groups alone
        assert restore(first, True) == 1 and groups()[2] == ('Fresh', ['two', 'one', 'four'])
        with patch.object(api['ConfigManager'], 'import_config', lambda self, source: (False, 'linked')):
            refused(lambda: add(store, config, ['one'], 'Other'), 'linked')
        assert manager.import_config({'tables': {'group_mapping': before}})[0] and manager.export_config() == data
        with TemporaryDirectory() as folder:
            path = Path(folder, 'config.json')
            assert manager.export_config(str(path))[0]
            assert manager.import_config({'settings': {}})[0]
            assert manager.import_config(str(path))[0]
            assert manager.export_config() == data
        installer.fam_registry = NS(valid=True, ext=NS())  # no summary cache on old registries
        active.children['family_info'] = Dat([['key', 'value'], ['summary', 'legacy'], ['PopMenu', '[]']])
        assert manager.export_config()['family_info']['summary'] == 'legacy'
        info = {'summary': 'updated', 'PopMenu': [{'label': 'Hello'}]}
        assert manager.import_config({'family_info': info})[0]
        assert manager.export_config()['family_info'] == info
        # Invalid family_info JSON: exports keep the rest, Studio's strict read still reports it
        active.children['family_info'] = Dat('{"summary": "trailing comma",}')
        exported = manager.export_config()
        assert 'family_info' not in exported and exported['settings'] == data['settings']
        with TemporaryDirectory() as folder:
            ok, message = manager.export_config(str(Path(folder, 'config.json')))
            assert ok and 'without family_info' in message, message
        try:
            api['read_document'](family)
        except ValueError:
            pass
        else:
            raise AssertionError('read_document must stay strict for Studio')


if __name__ == '__main__':
    test_template()
    test_linked_sources()
    test_info_pulse()
    test_config()
    print('Passed stock template guards, Create Info COMP, sibling config, callback edits, JSON, legacy tables and rollback')
