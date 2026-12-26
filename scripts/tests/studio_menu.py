"""Exercise the Studio and FNS integration without loading a .tox or running TD."""
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace as NS
from unittest.mock import Mock


def par(value):
    return NS(eval=lambda: value)


class Pars(NS):
    def __getitem__(self, name):
        return getattr(self, name, None)


class Op:
    valid = isCOMP = True

    def __init__(self, path, parent=None, registry=''):
        self.name, self.path, self.id = path.rsplit('/', 1)[-1], path, id(self)
        self.parent = lambda: parent
        self.children = []
        self.par = Pars()
        self.ext = NS()
        self.op = lambda name: next((c for c in self.children if c.name == name), None)
        if parent:
            parent.children.append(self)
        if registry:
            self.ext.OpFamExt = NS(ownerComp=self)
            self.par = Pars(Family=par(self.name), Install=par(1), Opcomp=par(None), Callbackdat=par(None),
                            Opfolder=par(''))
            Op(path + '/' + registry + '/OpFamRegistryExt', Op(path + '/' + registry, self))

    def findChildren(self, **kw):
        if 'parName' in kw:
            return [c for c in self.children if c.par[kw['parName']] is not None]
        return self.children


def refused(action, message):
    try:
        action()
    except ValueError as exc:
        assert message in str(exc), exc
    else:
        raise AssertionError('Expected refusal mentioning ' + message)


def test_studio():
    root = Op('/')
    workspace = Op('/work', root)
    package = Op('/work/OldTools', workspace)
    legacy = Op(package.path + '/Inside', package, 'TDFamRegistry')
    current = Op('/work/Modern', workspace, 'TDXFamRegistry')
    standalone = Op('/work/Single', workspace, 'TDFamRegistry')
    standalone.par.Callbackdat = par(Op(standalone.path + '/callbacks', standalone))
    standalone.par.Opcomp = par(Op(standalone.path + '/masters', standalone))
    legacy.par.Callbackdat = par(Op(package.path + '/callbacks', package))
    legacy.par.Opcomp = par(Op(package.path + '/masters', package))
    registry = NS(path='/sys/TDXFamRegistry', tags=set(), valid=True,
                  RegisteredFams={'old': legacy, 'new': current, 'single': standalone},
                  InstalledFams={'old': legacy, 'new': current})
    lookup = Mock(return_value=None)
    lookup.FAMREGISTRY = registry
    env = dict(op=lookup, COMP=object)
    layout = NS(**runpy.run_path('studio/FamilyLayout.py', init_globals=env))
    studio_type = runpy.run_path('studio/StudioExt.py', init_globals=env)['StudioExt']
    studio = studio_type.__new__(studio_type)
    owner = Op('/studio', root)
    owner.op = lambda name: NS(module=layout if name == 'FamilyLayout' else NS(EditRefused=ValueError))
    studio.ownerComp = owner
    assert studio._families() == {'new': current, 'old': legacy}
    assert not layout.catalog()[standalone.path]['installed']
    assert layout.is_legacy(standalone) and not layout.is_legacy(current)
    assert layout.package_of(standalone) is standalone
    assert layout.resolve(workspace, ValueError) is workspace
    # A legacy author's custom Infocomp must not change which network ships.
    custom = Op('/work/Custom', workspace)
    standalone.par.Infocomp = NS(style='COMP', eval=lambda: custom)
    assert layout.package_of(standalone) is standalone
    current.par.Infocomp = NS(style='Str', eval=lambda: 'custom')
    assert layout.package_of(current) is current
    current.par.Infocomp = NS(style='COMP', eval=lambda: custom)
    assert layout.package_of(current) is workspace
    del current.par.Infocomp, standalone.par.Infocomp
    assert studio._familyFor(legacy) is legacy and studio._familyFor(package) is legacy
    assert layout.package_of(legacy) is package
    # The same files work on the old registry and through a modern registry.
    registry.path = '/sys/TDFamRegistry'
    assert studio._families()['old'] is legacy
    legacy.par.Opcomp = par(None)
    standalone.par.Opcomp = par(None)
    for f in (standalone, legacy):
        f.par.Opfolder = par('operators/' + f.name)
    assert layout.package_of(standalone) is standalone
    assert layout.package_of(legacy) is package
    assert layout.resolve(package, ValueError, {}) is legacy  # even before registration
    layout.workspace(workspace, owner, ValueError)
    refused(lambda: layout.workspace(package, owner, ValueError), 'inside')
    refused(lambda: layout.workspace(legacy, owner, ValueError), 'inside')
    # A missing pointer alone never turns the root into a package.
    direct = Op('/Direct', root, 'TDFamRegistry')
    direct.par.Opcomp = par(Op('/masters', root))
    assert layout.package_of(direct) is direct
    # The explicit ancestor wins even if references point at siblings.
    modern = Op(package.path + '/Another', package, 'TDXFamRegistry')
    modern.par.Packagecomp = par(package)
    refused(lambda: layout.resolve(package, ValueError), 'several families')
    assert layout.resolve(legacy, ValueError) is legacy
    nested = Op(legacy.path + '/Nested', legacy, 'TDFamRegistry')
    nested.ext = legacy.ext
    assert not layout.is_family(nested)
    rules = runpy.run_path('studio/ReleaseRules.py', init_globals=dict(tdu=NS(validName=str)))
    for kind in ('TDXFamRegistry', 'TDFamRegistry', 'OpFamRegistry'):
        assert rules['is_registry_part']('/demo/%s/OpFamUI' % kind)
    assert rules['operator_folder'](legacy) == 'operators/Inside'
    for folder in ('D:/private/ops', '/Users/me/ops', '../ops', 'ops/../../escape'):
        legacy.par.Opfolder = par(folder)
        assert rules['operator_folder'](legacy) == 'operators/Inside'

    # A renamed legacy .tox must never cook in a new family or migration.
    holder = Mock()
    holder.loadTox.return_value = legacy
    env.update(opex=lambda path: NS(create=lambda *a: holder), baseCOMP=object)
    source = runpy.run_path('studio/FamilySource.py', init_globals=env)['FamilySource'](owner, {}, ValueError, None)
    def inspect_template():
        with source.Template('renamed.tox'):
            raise AssertionError('Accepted a template without TDXFamRegistry')
    refused(inspect_template, 'TDXFamRegistry')
    assert not holder.allowCooking
    holder.destroy.assert_called_once()

    # A TDXFam_create saved from the source project brings an empty registry. Say which file to use.
    shell = Op('/work/Shell', None, 'TDXFamRegistry')
    for name in ('OpFamExt', 'default_callbacks'):
        Op(shell.path + '/' + name, shell)
    shell.par.Version = par('')
    assert layout.registry_problem(shell) == ''
    shell.op('TDXFamRegistry').children.clear()
    holder.reset_mock()
    holder.loadTox.return_value = shell
    refused(inspect_template, 'is empty')
    refused(inspect_template, 'TDXFam_create.tox of a release')
    assert layout.registry_problem(legacy) == 'It has no TDXFamRegistry inside.'

    # Previews bind the actual template bytes, destination identity, and answers.
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as folder:
        source.Downloaded = lambda: {}
        file = Path(folder, 'TDXFam_create.tox')
        file.write_bytes(b'first')
        source.Check.__globals__['project'] = NS(folder=folder)
        def plan(folder='operators/test'):
            return source.Check('Test', str(file), workspace, 'folder', folder)
        before = plan()
        source.Confirm(plan(), before['stamp'])
        # A new family can't reuse a name in another case, or another family's operator folder
        refused(lambda: source.Check('New', str(file), workspace, 'folder', 'operators/x'), 'already has a family new')
        current.par.Opfolder = par('operators/shared')
        refused(lambda: plan('operators/shared'), 'belongs to new')
        refused(lambda: plan('Operators/Shared/'), 'belongs to new')
        current.par.Opfolder = par('')
        assert plan('operators/shared')['folder'] == 'operators/shared'
        for bad in ('', '../elsewhere', '/outside', 'foo/../../escape', 'C:/anywhere'):
            refused(lambda: plan(bad), 'inside the project')
        workspace.id += 1
        refused(lambda: source.Confirm(plan(), before['stamp']), 'changed')
        workspace.id -= 1
        file.write_bytes(b'other')
        refused(lambda: source.Confirm(plan(), before['stamp']), 'changed')
        assert not Path(folder, 'operators').exists()


def test_release_layout():
    """Keep a portable wrapper reference, even if sibling inference could hide its loss."""
    env = dict(COMP=object, ParMode=NS(CONSTANT='constant'), tdu=NS(validName=str))
    layout = NS(**runpy.run_path('studio/FamilyLayout.py', init_globals=env))
    rules = NS(**runpy.run_path('studio/ReleaseRules.py', init_globals=env))
    release_type = runpy.run_path('studio/FamilyRelease.py', init_globals=env)['FamilyRelease']
    # Isolate package cleanup from the per-operator DAT, clone and file cleanup.
    rules.clean.__globals__['own_operators'] = lambda top: []

    def build(path, registry):
        wrapper = Op(path)
        family = Op(path + '/Wave', wrapper, registry)
        family.customPars = []
        family.relativePath = lambda target: '..' if target is wrapper else ''
        family.par.Callbackdat = par(Op(path + '/callbacks', wrapper))
        family.par.Opcomp = par(Op(path + '/masters', wrapper))
        folder = NS(mode='constant', val='C:/author/ops')
        folder.eval = lambda: folder.val
        family.par.Opfolder = folder
        if registry == 'TDXFamRegistry':
            ref = NS(mode='constant', val='/author/Pack', help=layout._OLD_PACKAGE_HELP)
            ref.eval = lambda: wrapper if ref.val in (path, '..') else None
            family.par.Packagecomp = ref
            info = Op(path + '/TDXFam_Info', wrapper)
            for name in ('family_info', 'settings', 'group_mapping', 'label_replacements', 'os_incompatible'):
                Op(info.path + '/' + name, info).text = 'original'
            family.par.Infocomp = NS(style='COMP', eval=lambda: info)
        else:
            family.par.Infocomp = NS(style='Str', eval=lambda: 'keep')
        return wrapper, family

    for registry in ('TDXFamRegistry', 'TDFamRegistry'):
        live, original = build('/author/Pack', registry)
        top, packed = build('/recipient/Pack', registry)
        store = NS(name='Wave', package=live, family=original, layout=layout, refused=ValueError)
        release = release_type(store, rules, 'releases', None)
        rules.clean(top, [], live.path, None, family=packed)
        assert packed.par.Opfolder.eval() == 'operators/Wave'
        assert original.par.Opfolder.eval() == 'C:/author/ops'
        release._verify_layout(top, packed)
        assert not release.findings
        if registry == 'TDXFamRegistry':
            assert original.par.Packagecomp.val == live.path and packed.par.Packagecomp.val == '..'
            parts, packed.op(registry).children = packed.op(registry).children, []
            release._verify_layout(top, packed)
            assert any('is empty' in f['text'] for f in release.findings)
            packed.op(registry).children = parts
            release.findings.clear()
            packed.par.Infocomp.eval().op('settings').text = 'changed'
            release._verify_layout(top, packed)
            assert any('settings' in f['text'] for f in release.findings)
            packed.par.Infocomp.eval().op('settings').text = 'original'
            layout.update_package_help(packed.par.Packagecomp)
            assert packed.par.Packagecomp.help == layout.PACKAGE_HELP
            assert original.par.Packagecomp.help == layout._OLD_PACKAGE_HELP
            packed.par.Packagecomp.help = 'Keep this project-specific note.'
            layout.update_package_help(packed.par.Packagecomp)
            assert packed.par.Packagecomp.help == 'Keep this project-specific note.'
            packed.par.Packagecomp.val = ''
            assert layout.package_of(packed) is top  # siblings still resolve
            release._verify_layout(top, packed)
            assert any('relative path' in f['text'] for f in release.findings)
        else:
            assert packed.par['Packagecomp'] is None
            packed.par.Callbackdat = original.par.Callbackdat
            release._verify_layout(top, packed)
            assert any('Callbackdat' in f['text'] for f in release.findings)


def test_callbacks():
    class Base:
        def __init__(self):
            pass
    modules = NS(op=lambda name: NS(module=NS(CallbacksExt=Base)))
    cls = runpy.run_path('install_scripts/src/chained_callbacks.py', init_globals=dict(op=NS(TDModules=modules)))['ChainedCallbacksExt']
    first = NS(id=1, text='same', module=NS(onTest=lambda info: 'old'))
    second = NS(id=2, text='same', module=NS(onTest=lambda info: 'new'))
    owner = NS(par=NS(Callbackdat=par(first)))
    ext = cls(owner)
    assert ext.DoCallback('onTest')['returnValue'] == 'old'
    owner.par.Callbackdat = par(second)
    assert ext.DoCallback('onTest')['returnValue'] == 'new'
    owner.par.Callbackdat = par(None)
    assert ext.DoCallback('onTest') is None


def test_extension_lifecycle():
    # A legacy cleanup must never delete a second Studio's plain button.
    button, other = object(), object()
    plain = Mock()
    bar = {'/ui/dialogs/mainmenu/TDXFamStudio_button': plain}
    plain.destroy.side_effect = bar.clear
    menu = runpy.run_path('studio/MenuButton.py', init_globals=dict(op=bar.get))
    owner = NS(valid=True, op={'menubar/button': button, 'MenuButton': NS(module=NS(**menu))}.get)
    cls = runpy.run_path('studio/StudioExt.py', init_globals=dict(run=Mock()))['StudioExt']
    studio = cls(owner)
    for callback in (studio.__delTD__, studio.onDestroyTD):
        bar['/ui/dialogs/mainmenu/TDXFamStudio_button'] = plain
        plain.destroy.reset_mock()
        plain.par.selectpanel.eval.return_value = other
        callback()
        plain.destroy.assert_not_called()
        plain.par.selectpanel.eval.return_value = button
        callback()
        callback()
        plain.destroy.assert_called_once()
    owner.valid = False
    studio.__delTD__()


def test_menu():
    src = Path('install_scripts/OpFamRegistry/src')
    sys.path.insert(0, str(src.resolve()))
    app = NS(build='2025.33070')
    bar = Mock()
    panel = NS(par=NS(w=par(45), h=par(19)))
    item = NS(id=5, OPType='selectCOMP', par=NS(selectpanel=par(panel)),
              inputCOMPConnectors=[NS(connections=[object()])])
    bar.op.side_effect = {'OpFamUI': item}.get
    menus = NS(Widgets={}, AdoptBarWidget=Mock())
    owner = NS(valid=True, children=[NS(nodeX=200, nodeWidth=160)], op={'OpFamUI': panel}.get,
               vfs=[NS(name='FNS_MainMenuRegistry.tox', byteArray=b'library')])
    op = Mock(spec=[], return_value=bar)
    op.FAMREGISTRY = owner

    def bootstrap(data):
        assert data == b'library'
        op.FNS_MAINMENUREGISTRY = menus
        return NS()

    owner.loadByteArray = Mock(side_effect=bootstrap)
    cls = runpy.run_path(str(src / 'GlobalUIInjector.py'), init_globals=dict(op=op, app=app))['GlobalUIInjector']
    injector = cls.__new__(cls)
    injector.ownerComp = owner
    assert injector.get_or_create_famui_manager() is panel
    menus.AdoptBarWidget.assert_called_once_with(item, 'OpFamUI', side='right', order=None, display=True)
    menus.Widgets['OpFamUI'] = dict(adopted='1', panel_id=item.id, side='left', menu_order=3, display='0')
    injector.get_or_create_famui_manager(force=True)
    assert menus.AdoptBarWidget.call_count == 1
    item.id = 6
    injector.get_or_create_famui_manager()
    menus.AdoptBarWidget.assert_called_with(item, 'OpFamUI', side='left', order=3, display=False)
    bar.create.assert_not_called()
    op.FAMREGISTRY = object()
    assert injector.get_or_create_famui_manager() is None
    del op.FNS_MAINMENUREGISTRY
    app.build = '2023.12370'
    assert injector._menu_registry() is None
    owner.loadByteArray.assert_called_once()


def test_starts_with_project():
    # Without Initialize Extensions on Start both buttons are gone after reopening a project.
    # A file saved in 2023 comes without the setting, because it is new in 2025.
    def setting(value):
        found = NS(val=value)
        found.eval = lambda: found.val
        return found

    host = NS(par=Pars(**{name: setting(None) for name in (
        'Promotepars', 'Comp', 'Canonicalname', 'Align', 'Displayed', 'Autoregister')}, initextonstart=setting(False)))
    menubar = NS(op={'FNS_MainMenuRegistry': host}.get)
    menu = runpy.run_path('studio/MenuButton.py')
    menu['_ensureHost'](NS(op={'menubar': menubar}.get), True)
    assert host.par.initextonstart.val is True

    class Installer:
        def __init__(self, **kw):
            self.Properties, self.config, self.operators_folder = {}, Mock(), None

    class Callbacks:
        def __init__(self, ownerComp):
            pass

    modules = dict(mod=lambda name: NS(OpFamCreateExt=Installer, ChainedCallbacksExt=Callbacks))
    family = runpy.run_path('install_scripts/OpFamExt.py', init_globals=modules)['OpFamExt']
    owner = NS(par=Pars(Family=setting('Demo'), initextonstart=setting(False)), parent=lambda: None)
    family(owner)
    assert owner.par.initextonstart.val is True
    family(NS(par=Pars(Family=setting('Demo')), parent=lambda: None))      # 2023 does not have it


if __name__ == '__main__':
    test_studio()
    test_release_layout()
    test_callbacks()
    test_extension_lifecycle()
    test_menu()
    test_starts_with_project()
    print('Passed family layouts, release references, previews, callbacks, extension lifecycle, FNS bootstrap, menu adoption and starting with the project')
