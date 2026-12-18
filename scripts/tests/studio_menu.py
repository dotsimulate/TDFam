"""Exercise the Studio and FNS integration without loading a .tox or running TD."""
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace as NS
from unittest.mock import Mock


def par(value):
    return NS(eval=lambda: value)


def test_studio():
    current = NS(valid=True, op={'TDXFamRegistry': object()}.get)
    legacy = NS(valid=True, op={'TDFamRegistry': object()}.get)
    registry = NS(path='/sys/TDXFamRegistry', InstalledFams={'old': legacy, 'new': current})
    env = dict(op=NS(FAMREGISTRY=registry))
    studio_type = runpy.run_path('studio/StudioExt.py', init_globals=env)['StudioExt']
    studio = studio_type.__new__(studio_type)
    assert studio._families() == {'new': current}
    assert len(registry.InstalledFams) == 2
    registry.path = '/sys/TDFamRegistry'
    assert not studio._families()

    rules = runpy.run_path('studio/ReleaseRules.py')
    assert rules['is_registry_part']('/demo/TDXFamRegistry/OpFamUI')
    assert not rules['is_registry_part']('/demo/TDFamRegistry/OpFamUI')

    # A renamed file can still contain the wrong template. Check it before
    # it is allowed to cook in the destination network.
    holder, network = Mock(), Mock()
    holder.loadTox.return_value = NS(par={'Family': par('Example'), 'Install': par(1)},
                                     op={'OpFamExt': object(), 'TDFamRegistry': object()}.get)
    env.update(opex=lambda path: NS(create=lambda *a: holder), baseCOMP=object)
    source = runpy.run_path('studio/FamilySource.py', init_globals=env)['FamilySource'](None, {}, ValueError, None)
    source.Check = lambda *a: {'tox': 'renamed.tox', 'comp': 'Example_FAM'}
    try:
        source.Load('Example', 'renamed.tox', network)
    except ValueError as exc:
        assert 'TDXFamRegistry' in str(exc)
    else:
        raise AssertionError('Accepted a template without TDXFamRegistry')
    assert not holder.allowCooking
    holder.destroy.assert_called_once()
    network.copy.assert_not_called()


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

    # TD 2023 invokes neither onInitTD nor onPostInit. Both builds should
    # schedule the same single setup call and skip a deleted target.
    for name, cls_name, setup in (('engine', 'DawEngineExt', 'claimSingleton'),
                                  ('track', 'TrackExt', 'hideEmptyTake')):
        schedule = Mock()
        env = dict(COMP=object, tdu=NS(Dependency=lambda value: value), run=schedule)
        cls = runpy.run_path('examples/daw/src/' + name + '_ext.py', init_globals=env)[cls_name]
        owner = NS(name=name, valid=True, op=lambda path: None, ext=NS(DawOp=Mock()))
        instance = cls(owner)
        if hasattr(instance, 'onInitTD'):
            instance.onInitTD()
        schedule.assert_called_once()
        script, target = schedule.call_args.args
        assert target is owner and schedule.call_args.kwargs == {'delayFrames': 3}
        exec(script, dict(args=[target]))
        target.valid = False
        exec(script, dict(args=[target]))
        getattr(owner.ext.DawOp, setup).assert_called_once_with()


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


if __name__ == '__main__':
    test_studio()
    test_extension_lifecycle()
    test_menu()
    print('Passed TDX-only Studio, template validation, extension lifecycle, FNS bootstrap and menu adoption')
