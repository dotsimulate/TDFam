"""Check migration preflight, ownership and recovery without TouchDesigner."""
from contextlib import contextmanager
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest.mock import Mock, create_autospec

from studio_menu import Op, Pars, refused

MODE = NS(CONSTANT='constant', EXPRESSION='expression', BIND='bind', EXPORT='export')


def par(name, value, page='Family', mode=MODE.CONSTANT, target=None, style='Str'):
    p = NS(name=name, tupletName=name, style=style, val=value, expr=value, bindExpr=value, mode=mode,
           page=NS(name=page), isPulse=style == 'Pulse', readOnly=name == 'Version', sequence=None,
           default='', help='', isOP=style in ('DAT', 'COMP'), eval=lambda: target if target else p.val)
    return p


def family(parent, legacy):
    family = Op(parent.path + '/OLD_FAM', parent, 'TDFamRegistry' if legacy else 'TDXFamRegistry')
    family.nodeX, family.nodeY, family.nodeWidth, family.nodeHeight = 0, 0, 160, 130
    family.allowCooking, family.dock, family.docked = True, None, []
    family.inputConnectors = family.outputConnectors = []
    family.color, family.comment, family.tags = (.1, .2, .3), 'keep', {'mine'}
    for name in ('default_callbacks', 'settings'):
        dat = Op(family.path + '/' + name, family)
        dat.isDAT = True
        dat.isCOMP = False
        dat.text = Path('install_scripts/callback_template.py').read_text(encoding='utf-8') if name == 'default_callbacks' else 'key\tval\n'
    family.customPars = [
        par('Family', 'OLD' if legacy else 'URFAM'), par('Version', '2.0.0' if legacy else '1.0.0'),
        par('Install', True, style='Toggle'), par('Opfolder', 'operators/live'),
        par('Famuicomp', 'me', mode=MODE.EXPRESSION, target=family, style='COMP'),
        par('Callbackdat', './default_callbacks', page='Callbacks', target=family.op('default_callbacks'), style='DAT'),
        par('Newop', 0, style='Pulse'), par('Packageversion', '1.0.1', page='About'),
    ]
    family.par = Pars(**{p.name: p for p in family.customPars}, externaltox=par('externaltox', ''),
                      opshortcut=par('opshortcut', ''))
    family.par.externaltox.copy = Mock()
    family.saveByteArray = Mock(return_value=b'original family')
    def destroy():
        family.valid = False
    family.destroy = Mock(side_effect=destroy)
    return family


def test_migrate():
    with TemporaryDirectory() as folder:
        wrapper = Op('/work')
        old = family(wrapper, True)
        studio = Op('/studio')
        template = Path(folder, 'TDXFam_create.tox')
        template.write_bytes(b'TDX')
        registry = NS(path='/sys/TDXFamRegistry', RegisteredFams={'OLD': old}, InstalledFams={'OLD': old},
                      valid=True, tags=set(), storage={}, store=Mock(), ShortcutManager=NS(restore=Mock(),
                      shortcutDict=NS(getRaw=lambda: {'ctrl.b': {('OLD', 'box'): 'Bypass', ('OTHER', 'box'): 'Bypass'}})))
        def unregister(owner):
            if registry.RegisteredFams.get('OLD') is not owner:
                return False
            del registry.RegisteredFams['OLD']
            registry.InstalledFams.pop('OLD', None)
            return True
        registry.UnregisterFamily = Mock(side_effect=unregister)
        registry.RegisterFamily = Mock(side_effect=lambda owner: registry.RegisteredFams.update(OLD=owner))
        registry.InstallFamily = Mock(side_effect=lambda owner: registry.InstalledFams.update(OLD=owner))
        lookup = Mock(return_value=None)
        lookup.FAMREGISTRY = registry
        env = dict(op=lookup, ParMode=MODE, project=NS(folder=folder), tdu=NS(validName=lambda name: name))
        layout = NS(**runpy.run_path('studio/FamilyLayout.py', init_globals=env))
        annotate = create_autospec(runpy.run_path('install_scripts/src/config_system.py')['annotate'])
        settings = NS(INFO='TDXFam_Info', annotate=annotate, prepare_internal_info=Mock(),
                      attach_info=Mock(return_value=NS(name='TDXFam_Info')))
        studio.op = lambda name: NS(module=settings if name in ('FamilySettings', 'FamilyConfig') else layout)
        source = runpy.run_path('studio/FamilySource.py', init_globals=env)['FamilySource'](studio, {}, ValueError, lambda *a: (200, 200))
        source.Downloaded = lambda: {}
        @contextmanager
        def stage(_):
            new = family(Op('/work'), False)
            new.relativePath = lambda other: '..'
            new.par.Packagecomp = par('Packagecomp', '', style='COMP')
            new.par.Packagecomp.eval = lambda: None
            yield new
        source.Template = stage
        module = runpy.run_path('studio/FamilyMigrate.py', init_globals=env)
        migrator = module['FamilyMigrate'](source, ValueError, studio)
        def preview():
            return migrator.Check(old, str(template))
        state = migrator._read(old)
        names = [name for name, _, _ in state['pars']]
        assert 'Version' in names and 'Newop' not in names and 'Packageversion' not in names
        assert 'default_callbacks' not in state['tables'] and state['tables']['settings'] == 'key\tval\n'
        assert migrator._shortcuts(registry, 'OLD') == {'ctrl.b': {('OLD', 'box'): 'Bypass'}}
        old.op('default_callbacks').text += '\n# edited by the author'
        plan = preview()
        settings.prepare_internal_info.assert_called_once()
        assert 'default_callbacks' in plan['tables'] and plan['callbacks'].endswith('/default_callbacks')
        assert plan['installed'] and plan['package'] == old.path and plan['folder'] == 'operators/live'
        assert not Path(plan['backup']).exists()
        # folder1 belongs to the runtime. An edited root folder is not carried, so the review names it.
        assert not any('folder1' in note for note in plan['notes'])
        stock, guarded = 'parent().par.Opfolder', "parent().par.Opfolder if parent().par.Ready else ''"
        roots = {'old': stock, 'new': stock}
        def folder_dat(which):
            return NS(par=Pars(rootfolder=par('rootfolder', roots[which], mode=MODE.EXPRESSION)))
        reads = {'old': old.op, 'new': None}
        old.op = lambda name: folder_dat('old') if name == 'folder1' else reads['old'](name)
        plain_stage = source.Template
        @contextmanager
        def stage_with_folder(tox):
            with plain_stage(tox) as new:
                inner = new.op
                new.op = lambda name: folder_dat('new') if name == 'folder1' else inner(name)
                yield new
        source.Template = stage_with_folder
        assert not any('folder1' in note for note in preview()['notes'])
        roots['old'] = guarded
        notes = [note for note in preview()['notes'] if 'folder1' in note]
        assert len(notes) == 1 and stock in notes[0] and 'backup' in notes[0], notes
        old.op, source.Template = reads['old'], plain_stage
        # A wrapper is optional and its changed paths are part of the review, even on a legacy project.
        wrapped = migrator.Check(old, str(template), wrap=True)
        assert annotate.call_args.args[1:3] == ('family_package', 'Family package')
        assert wrapped['package'] == '/work/OLD' and wrapped['destination'] == '/work/OLD/OLD_FAM'
        assert wrapped['info'] == '/work/OLD/TDXFam_Info'
        assert wrapped['callbacks'] == '/work/OLD/OLD_FAM/default_callbacks'
        assert wrapped['stamp'] != plan['stamp'] and not plan['wrap']
        refused(lambda: migrator.Replace(old, str(template), plan['stamp'], wrap=True), 'changed')
        old.docked.append(Op('/work/note'))
        refused(lambda: migrator.Check(old, str(template), wrap=True), 'docked')
        old.docked.clear()
        carried = migrator._read(old)
        carried['targets'].update(Opcomp='/work/OLD_FAM/custom_operators', Targetop='/work/sibling')
        carried['pars'].extend([('Opcomp', MODE.CONSTANT, './custom_operators'),
                                ('Targetop', MODE.CONSTANT, 'sibling')])
        migrator._wrap(old, carried)
        assert carried['pars'][-2:] == [('Opcomp', MODE.CONSTANT, './custom_operators'),
                                        ('Targetop', MODE.CONSTANT, '../sibling')]
        assert carried['targets']['Opcomp'] == wrapped['destination'] + '/custom_operators'
        assert carried['targets']['Targetop'] == '/work/sibling'
        registry.RegisteredFams['OLD'] = Op('/conflict')
        refused(preview, 'belongs to /conflict')
        registry.RegisteredFams['OLD'] = old
        old.par.Version.mode = MODE.EXPORT
        refused(preview, 'export')
        old.par.Version.mode = MODE.CONSTANT
        old.par.Version.val = '2.0.1'
        refused(lambda: migrator.Replace(old, str(template), plan['stamp']), 'changed')
        old.saveByteArray.assert_not_called()
        registry.UnregisterFamily.assert_not_called()
        plan = preview()

        # A failed copy after unregistration restores the original and never overwrites a backup.
        wrapper.copy = Mock(side_effect=RuntimeError('copy failed'))
        refused(lambda: migrator.Replace(old, str(template), plan['stamp']), 'original family was restored')
        assert registry.InstalledFams['OLD'] is old and registry.RegisteredFams['OLD'] is old
        assert Path(plan['backup']).read_bytes() == b'original family'
        assert preview()['backup'] != plan['backup']
        old.destroy.assert_not_called()

        # An incomplete package copy must also be removed if the new family cannot be found.
        partial = NS(valid=True, op=lambda _: None, destroy=Mock())
        wrapper.copy = Mock(return_value=partial)
        refused(lambda: migrator.Replace(old, str(template), wrap=True), 'original family was restored')
        partial.destroy.assert_called_once()
        assert registry.InstalledFams['OLD'] is old and not old.destroy.called

        # A deferred failure after the new COMP takes ownership must remove it before restoring the old one.
        wrapper.copy = lambda staged, name: staged
        new, carried = migrator.Replace(old, str(template))
        assert old.valid and new.par.Version.eval() == '2.0.1'
        assert new.op('default_callbacks').text == old.op('default_callbacks').text
        registry.RegisteredFams['OLD'] = registry.InstalledFams['OLD'] = new
        new.par.Opfolder.val = 'wrong'
        refused(lambda: migrator.Finish(new, carried), 'Opfolder')
        result = migrator.Rollback(new, carried, RuntimeError('validation failed'))
        assert 'original family was restored' in str(result) and old.valid and not new.valid
        assert registry.InstalledFams['OLD'] is old and registry.RegisteredFams['OLD'] is old

        # No successful handoff until both registration and install state agree.
        new, carried = migrator.Replace(old, str(template))
        registry.RegisteredFams['OLD'] = new
        refused(lambda: migrator.Finish(new, carried), 'registering')
        old.destroy.assert_not_called()
        registry.InstalledFams['OLD'] = new
        migrator.Finish(new, carried)
        old.destroy.assert_called_once()
        assert new.valid and registry.InstalledFams['OLD'] is new


if __name__ == '__main__':
    test_migrate()
    print('Passed migration preflight, package paths, edited callbacks, backup, rollback and verified handoff')
