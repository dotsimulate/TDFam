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
        self.op = self.children.get


def test_config():
    api = runpy.run_path('install_scripts/src/config_system.py')
    for sibling in (None, Family(api)):
        family = Family(api, sibling)
        active = sibling or family
        installer = NS(ownerComp=family, Config={})
        manager = api['ConfigManager'](installer)
        manager.sync_tables_to_config()
        data = {
            'family_info': {'summary': 'Skál', 'PopMenu': [{'label': 'Open', 'callback': 'onOpen'}], 'custom': 3},
            'tables': {'group_mapping': {'Motion': ['one', 'two'], 'Empty': []},
                       'os_incompatible': {'one': {'windows': 1, 'mac': 0, 'exclude': 0}},
                       'label_replacements': {'_': ' ', 'td': ''}},
            'settings': {'show_ungrouped': '0', 'ungrouped_label': 'Other', 'developer': 'custom'},
        }
        assert manager.import_config(json.dumps(data))[0]
        assert manager.export_config() == data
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
        active.children['family_info'] = Dat([['key', 'value'], ['summary', 'legacy'], ['PopMenu', '[]']])
        assert manager.export_config()['family_info']['summary'] == 'legacy'
        info = {'summary': 'updated', 'PopMenu': [{'label': 'Hello'}]}
        assert manager.import_config({'family_info': info})[0]
        assert manager.export_config()['family_info'] == info


if __name__ == '__main__':
    test_config()
    print('Passed internal and sibling config, callback edits, JSON, legacy tables and rollback')
