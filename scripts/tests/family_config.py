"""Exercise the same five DATs through callback, Studio and legacy layouts."""
from pathlib import Path
import json
import runpy
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS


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
    assert not reloads(source=dat.text)
    assert not reloads(link='custom.py')
    synced = False
    assert not reloads()
    synced = True
    dat.text += '\n# user modification'
    assert not reloads()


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


if __name__ == '__main__':
    test_template()
    test_linked_sources()
    test_config()
    print('Passed stock template guards, internal and sibling config, callback edits, JSON, legacy tables and rollback')
