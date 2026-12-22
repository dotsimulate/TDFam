"""Exercise both OP Create paths with no TouchDesigner or palette writes."""
import json
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

from family_config import Family
from studio_menu import Op, Pars, par


REGISTRY = Path('install_scripts/OpFamRegistry')


class DependDict(dict):
    setItem = dict.__setitem__

    def getRaw(self):
        return dict(self)


class DependList:
    def __init__(self, values):
        self.values = values

    def getRaw(self):
        return self.values


def family(name):
    owner = Op('/package/' + name, registry='TDXFamRegistry')
    owner.par.Version = par('2.1.0')
    owner.par.Enforceopcolors = par(0)
    owner.tags = set()
    owner.Properties = dict(family_name=name, color=[0.1, 0.2, 0.3], index=-1,
                            compatible_types=['CHOP'], folder_cache={})
    owner.document = {'tables': {'group_mapping': {'Mix': ['tone']},
                                 'label_replacements': {'Fx ': 'FX '},
                                 'os_incompatible': {'tone': {'mac': 0}}},
                      'settings': {'sort_within_group': 'custom'}}
    owner.ExportConfig = lambda: owner.document
    owner.ext.OpFamExt.fam_registry = None
    return owner


def registry(project):
    """Run the actual registry install/restore methods with small TD stand-ins."""
    host = Op('/sys/TDXFamRegistry')
    host.storage = {}
    host.store = host.storage.__setitem__
    host.unstore = lambda key: host.storage.pop(key, None)
    settings = Op(host.path + '/OpFamUI/general_settings')
    settings.par.Winw = NS(mode='bind', enable=1, bindExpr="op('/ui/dialogs/menu_op').par.winh")
    settings.par.Winh = NS(mode='bind', enable=1, bindExpr="op('mine').par.h")
    host.op = {'OpFamUI/general_settings': settings}.get
    dialog = Mock()
    lookups, messages, tasks = [], [], []

    def op(path):
        lookups.append(path)
        if path == '/ui/dialogs/menu_op' and not hasattr(project, 'registerLegacyCOMPCollection'):
            return dialog
        if path != '/ui/dialogs/mainmenu':
            raise AssertionError('Unexpected dialog lookup ' + path)

    op.TDResources, op.FAMREGISTRY = object(), host
    env = dict(op=op, run=lambda cb, **kw: tasks.append(cb), app=NS(build='2025.33070'),
               debug=messages.append, project=project, ParMode=NS(BIND='bind', CONSTANT='constant'))
    modules = dict(TDStoreTools=NS(DependDict=DependDict))
    for name in ('TagManager', 'StubManager', 'UpdateManager', 'FileManager', 'OpManager', 'ShortcutManager'):
        modules[name] = NS(**{name: object})
    with patch.object(sys, 'path', [str(REGISTRY / 'src')] + sys.path), patch.dict(sys.modules, modules):
        injector = runpy.run_path(str(REGISTRY / 'src/GlobalUIInjector.py'), init_globals=env)['GlobalUIInjector']
        sys.modules['GlobalUIInjector'] = NS(GlobalUIInjector=injector)
        cls = runpy.run_path(str(REGISTRY / 'OpFamRegistryExt.py'), init_globals=env)['OpFamRegistryExt']
    reg = cls.__new__(cls)
    reg.ownerComp = host
    reg.RegisteredFams, reg.InstalledFams = DependDict(), DependDict()
    reg._dev_overwrite_mode, reg._read_stored_families = False, True
    reg.EventEmitter, reg.ShortcutManager = Mock(), Mock()
    reg.ShortcutManager.shortcutDict = DependDict()
    reg._refreshFamilyReferences = Mock()
    reg.getFamilyInfo = lambda name: {'summary': name + ' generators and effects'}
    reg.GetMasterOps = lambda name: reg.GetFamilyOwner(name).rows
    reg.OpManager = NS(GetOpInfo=lambda source, owner: json.loads(source.op('FamManifest/OpInfo').text))
    host.ext.OpFamRegistryExt = reg
    host.InstalledFams = reg.InstalledFams
    host.GetMasterOps = lambda name: reg.GetMasterOps(name)
    host.OpManager = NS(GetOpInfo=lambda *args: reg.OpManager.GetOpInfo(*args))
    reg.global_ui_injector = injector(host, reg)
    tasks[0]()
    return reg, lookups, messages, settings, dialog


def test_registration():
    calls = []
    reg, lookups, messages, settings, _ = registry(NS(registerLegacyCOMPCollection=calls.append))
    assert settings.par.Winw.mode == 'constant' and settings.par.Winw.enable == 0
    assert settings.par.Winh.mode == 'bind' and settings.par.Winh.enable == 1
    owner = family('Music')
    owner.Properties['compatible_types'] = ['CHOP', 'TOP']
    owner.document['family_info'] = {
        'summary': 'Music generators and effects',
        'doc_url': 'https://example.com/music',
        'support_url': 'https://example.com/music/support',
        'PopMenu': [{'label': 'Open Music Tools', 'callback': 'onOpenMusicTools', 'disabled': False}],
    }
    embedded = Op('/package/masters/osc1')
    sections = {
        'OpInfo': {
            'op_type': 'tone', 'summary': 'Generate a test tone.', 'op_color': [0.2, 0.6, 0.4],
            'compatible_types': ['CHOP'], 'search_words': ['osc'], 'isFilter': False,
            'pop_menu': [{'label': 'Preview Tone', 'callback': 'onPreviewTone', 'disabled': False}],
            'audio': {'instrument': True},
        },
        'ParRetain': {'.': ['!Gain']},
        'StateRetain': {'.': {'storage': ['notes']}},
        'Shortcuts': {'ctrl.shift.m': 'Mute', 'ctrl.shift.r': 'Reset', 'ctrl.a': {'callback': 'onTone'}},
    }
    dats = {'FamManifest/' + k: NS(text=json.dumps(v)) for k, v in sections.items()}
    embedded.op = dats.get
    sidecar = {'OpInfo': {'op_type': 'Delay', 'doc_url': 'https://example.com/delay',
                          'isFilter': True, 'search_words': DependList(['echo'])},
               'Shortcuts': {'ctrl.shift.b': 'Bypass'}}
    owner.Properties['folder_cache']['echo'] = {'manifest': sidecar}
    owner.rows = {
        'tone': dict(op_type='tone', op_name='osc1', op_label='Tone', group='Mix',
                     op_version='1.0.0', source=('embedded', embedded)),
        'echo': dict(op_type='Delay', op_name='delay', op_label='FX Delay', group='FX',
                     op_version='3.0.0', source=('file', 'fx\\echo_v3.0.0.tox')),
        'meter': dict(op_type='meter', op_name='meter', op_label='Meter', source=('file', 'meter.tox'))}
    assert reg.RegisterFamily(owner) and not calls
    assert reg.InstallFamily(owner)
    assert len(calls) == 1, messages
    assert reg.IsFamilyUIInstalled('Music') and owner.color == owner.Properties['color']
    payload, = calls
    assert set(payload) == {'manifest', 'config'} and json.loads(json.dumps(payload)) == payload
    config, manifest = payload['config'], payload['manifest']
    assert payload == json.loads(Path('docs/legacy-comp-collection.json').read_text('utf-8'))

    # A host retaining or mutating its argument must never mutate family data.
    config['tables']['group_mapping']['Mix'].clear()
    config['family_info']['PopMenu'].clear()
    manifest['delay']['OpInfo']['search_words'].clear()
    manifest['delay']['Shortcuts'].clear()
    assert owner.document['tables']['group_mapping']['Mix'] == ['tone']
    assert owner.document['family_info']['PopMenu'][0]['callback'] == 'onOpenMusicTools'
    assert sidecar['OpInfo']['search_words'].values == ['echo'] and 'source' not in sidecar
    assert sidecar['Shortcuts'] == {'ctrl.shift.b': 'Bypass'}
    ui = reg.global_ui_injector
    ui.refresh_after_deploy('Music')
    assert len(calls) == 1
    owner.document['family_info']['summary'] = 'Updated'
    owner.rows['tone']['op_label'] = 'Sine'
    ui.refresh_after_deploy('Music')
    assert calls[-1]['config']['family_info'] == owner.document['family_info']
    assert calls[-1]['manifest']['tone']['OpInfo']['op_label'] == 'Sine'
    owner.Properties.update(color=[0, 0, 1])
    reg.UpdateFamilyColor(owner, [0, 0, 1])
    owner.Properties.update(index=2)
    reg.UpdateFamilyIndexOrder('Music', owner)
    owner.Properties['compatible_types'] = ['CHOP', 'DAT']
    reg.UpdateCompatibleTable('Music', owner)
    assert len(calls) == 5 and calls[-1]['config']['index'] == 2 and owner.color == [0, 0, 1]
    assert calls[-1]['config']['compatible_types'] == ['CHOP', 'DAT']
    assert reg.UpdateFamilyName(owner, 'Sound')
    assert not reg.IsFamilyUIInstalled('Music') and reg.IsFamilyUIInstalled('Sound')
    assert calls[-1]['manifest']['tone']['OpInfo']['op_fam'] == 'Sound'
    assert reg.UninstallFamily(owner) and not reg.IsFamilyUIInstalled('Sound')
    ui.refresh_after_deploy('Sound')
    reg.UpdateCompatibleTable('Sound', owner)
    reg.UpdateFamilyColor(owner, [0, 0, 1])
    assert len(calls) == 6 and reg.InstallFamily(owner) and len(calls) == 7
    assert reg.UnregisterFamily(owner) and not reg.IsFamilyUIInstalled('Sound')
    # A template also has a registry extension, but only the shortcut owner publishes.
    template = Op('/template/TDXFamRegistry')
    template.InstalledFams = {'Sound': owner}
    template.ext.OpFamRegistryExt = reg
    template.GetMasterOps = Mock(return_value=owner.rows)
    template.OpManager = reg.ownerComp.OpManager
    template_ui = type(ui)(template, reg)
    template_ui.refresh_after_deploy('Sound')
    template.GetMasterOps.assert_not_called()
    assert len(calls) == 7
    assert lookups == ['/ui/dialogs/mainmenu']


def test_restore_and_failure():
    def register(payload):
        name = payload['config']['family_name']
        # Older exports omit family_info, so restore must get it from the registry.
        assert payload['config']['family_info'] == {'summary': name + ' generators and effects'}
        if name == 'Broken':
            raise ValueError('host unavailable')
        sent.append(name)

    sent = []
    project = NS(registerLegacyCOMPCollection=register)
    reg, lookups, messages, _, _ = registry(project)
    owners = {name: family(name) for name in ('Broken', 'Empty', 'Disabled')}
    for owner in owners.values():
        owner.rows = {}
    reg.ownerComp.storage.update(RegisteredFams=owners, InstalledFams={k: owners[k] for k in ('Broken', 'Empty')})
    reg.RestoreFamilies()
    assert sent == ['Empty'] and reg.IsFamilyUIInstalled('Empty')
    assert reg.IsFamilyInstalled('Broken') and not reg.IsFamilyUIInstalled('Broken')
    assert not reg.IsFamilyInstalled('Disabled')
    assert any('Broken' in m and 'host unavailable' in m for m in messages)
    project.registerLegacyCOMPCollection = lambda payload: False
    reg.RefreshLegacyCOMPCollection(owners['Broken'])
    assert not reg.IsFamilyUIInstalled('Broken')
    project.registerLegacyCOMPCollection = lambda payload: sent.append(payload['config']['family_name'])
    reg.RefreshLegacyCOMPCollection(owners['Broken'])
    assert reg.IsFamilyUIInstalled('Broken') and sent == ['Empty', 'Broken']
    assert lookups == ['/ui/dialogs/mainmenu']


def test_source_selection():
    """The master is named tone1, its canonical type is tone and the file is called new."""
    sent = []
    reg, _, messages, _, _ = registry(NS(registerLegacyCOMPCollection=sent.append))
    del reg.GetMasterOps  # use the registry's real enumeration, file cache and version comparison
    env = dict(families={}, absTime=NS(frame=1), tdu=NS(base=lambda name: name.rstrip('0123456789')), OP=Op)
    with patch.object(sys, 'path', [str(REGISTRY / 'src')] + sys.path):
        for module in ('FileManager', 'OpManager'):
            cls = runpy.run_path(str(REGISTRY / 'src' / (module + '.py')), init_globals=env)[module]
            setattr(reg, module, cls(reg.ownerComp, reg))
    owner = family('Source')
    master = Op('/masters/tone1')
    manifest = Op(master.path + '/FamManifest', master)
    manifest.tags = {'<MANIFEST>', '<TYPE:tone>'}
    info = Op(manifest.path + '/OpInfo', manifest)
    info.text = json.dumps({'op_type': 'tone', 'op_label': 'Embedded', 'op_version': '1.0.0'})
    master.op = {'FamManifest': manifest, 'FamManifest/OpInfo': info}.get
    masters = Op('/masters')
    masters.findChildren = lambda **kw: ([manifest] if 'tags' in kw else
                                         [master] if kw.get('name', master.name) == master.name else [])
    owner.ext.OpFamExt = NS(ownerComp=owner, Properties=owner.Properties, operators_comp=masters,
                            Config=owner.document['tables'])
    reg.TagManager = None
    with TemporaryDirectory() as folder:
        file = Path(folder, 'new_v3.0.0.tox')
        file.touch()
        file.with_suffix('.json').write_text(json.dumps({'OpInfo': {'op_type': 'tone', 'op_label': 'Fx Lead',
                                                                    'search_words': ['pluck']}}))
        assert reg.RegisterFamily(owner)
        reg.FileManager.refresh_cache('Source', folder)
        assert not sent
        assert reg.InstallFamily(owner)
        assert len(sent) == 1, messages
        item = sent[0]['manifest']['tone']
        assert item['source'] == {'kind': 'file', 'path': file.as_posix()}, item
        assert item['OpInfo']['op_label'] == 'FX Lead' and item['OpInfo']['search_words'] == ['pluck']
        reg.FileManager.refresh_cache('Source', '')
        assert len(sent) == 2 and list(sent[-1]['manifest']) == ['tone']
        assert sent[-1]['manifest']['tone']['source'] == {'kind': 'embedded', 'path': master.path}
        assert sent[-1]['manifest']['tone']['OpInfo']['op_group'] == 'Mix'


def test_config_edits():
    api = runpy.run_path('install_scripts/src/config_system.py')
    data = Family(api)
    owner = family('Editing')
    owner.op = data.op
    owner.rows = {}
    sent = []
    reg, _, _, _, _ = registry(NS(registerLegacyCOMPCollection=sent.append))
    installer = NS(ownerComp=owner, Config={}, fam_registry=reg)
    reg.valid = True
    reg.ext = NS()
    manager = api['ConfigManager'](installer)
    owner.ExportConfig = manager.export_config
    manager.sync_tables_to_config()
    assert reg.RegisterFamily(owner) and reg.InstallFamily(owner)
    assert len(sent) == 1
    assert manager.import_config({'family_info': {'summary': 'User text'},
                                  'settings': {'show_ungrouped': '0'}})[0]
    assert len(sent) == 2 and sent[-1]['config']['family_info']['summary'] == 'User text'
    assert sent[-1]['config']['settings']['show_ungrouped'] == '0'
    data.op('settings').appendRow(['ungrouped_label', 'Tools'])
    manager.on_table_change('settings')
    assert sent[-1]['config']['settings']['ungrouped_label'] == 'Tools'
    data.op('settings').fail_once = True
    assert not manager.import_config({'family_info': {'summary': 'Partial'}, 'settings': {}})[0]
    assert len(sent) == 3 and manager.export_config()['family_info']['summary'] == 'User text'
    # Invalid family_info JSON must not keep the family out of OP Create: the registry's
    # tolerant getFamilyInfo fills in, and the edited settings still arrive
    data.op('family_info').text = '{"summary": "trailing comma",}'
    assert 'family_info' not in manager.export_config()
    data.op('settings').appendRow(['developer', 'Someone'])
    manager.on_table_change('settings')
    assert len(sent) == 4 and sent[-1]['config']['family_info'] == {'summary': 'Editing generators and effects'}
    assert sent[-1]['config']['settings']['developer'] == 'Someone'


def test_current_dialog():
    reg, lookups, _, settings, dialog = registry(NS())
    ui = reg.global_ui_injector
    assert ui.menu_op is dialog and ui.nodeTable is dialog.op('nodetable')
    assert settings.par.Winw.mode == 'bind' and settings.par.Winw.enable
    assert ui.is_family_installed('Example')
    assert lookups == ['/ui/dialogs/menu_op', '/ui/dialogs/mainmenu']


if __name__ == '__main__':
    test_registration()
    test_restore_and_failure()
    test_source_selection()
    test_config_edits()
    test_current_dialog()
    print('Passed collection registration, lifecycle, restore, failure isolation and current-dialog checks')
