"""Release scripts of the template and the registry: no file links are left, and Studio knows both scripts."""

import json
from pathlib import Path
import runpy
from types import SimpleNamespace as NS

from studio_menu import Pars, par


FAMILY = Path('install_scripts/pre_release.py')
REGISTRY = Path('install_scripts/OpFamRegistry/pre_release.py')
LAYOUT = runpy.run_path('studio/FamilyLayout.py')


def dat(file, sync=True):
    return NS(par=Pars(file=par(file), syncfile=par(sync)))


def run_registry_reset(dats):
    """The registry's script as a whole. It touches little enough to run without TouchDesigner."""
    pages = [NS(destroy=lambda: None), NS(destroy=lambda: None)]
    registry = NS(findChildren=lambda type: dats, customPages=pages)
    code = compile(REGISTRY.read_text(encoding='utf-8-sig'), str(REGISTRY), 'exec')
    exec(code, dict(parent=lambda: registry, DAT='DAT', op=lambda name: NS(customPars=[]), me=NS(destroy=lambda: None)))


def test_links_are_dropped():
    linked, plain, other = dat('install_scripts/installer.py'), dat('', False), NS(par=Pars())
    run_registry_reset([linked, plain, other])
    for one in (linked, plain):
        assert one.par.file == '' and one.par.syncfile is False


def test_family_uses_the_same_step():
    def step(path):
        text = path.read_text(encoding='utf-8-sig')
        start = text.index('for dat in parent().findChildren(type=DAT):')
        return text[start:text.index("internal = op('internal_pars')")]
    assert step(FAMILY) == step(REGISTRY)


def test_family_data_is_cleared():
    config = NS(**runpy.run_path('install_scripts/src/config_system.py',
                                 init_globals=dict.fromkeys(('COMP', 'DAT'), object)))
    written = {}
    config.write = lambda dat, data: written.__setitem__(dat, data)
    text = FAMILY.read_text(encoding='utf-8-sig')
    step = text[text.index("config = op('src/config_system').module"):text.index("parent().par.Compatibletypes = ''")]
    exec(step, dict(op=lambda path: NS(module=config), parent=lambda: NS(op=lambda name: name)))
    assert set(written) == set(config.INFO_POSITIONS)
    info = json.loads(written.pop('family_info'))
    assert info == config.DEFAULT_INFO and not any(info.values())
    assert written == {name: [header] for name, header in config.HEADERS.items()}


def test_studio_knows_the_scripts():
    """A stock script Studio does not know would be carried into families as if a developer wrote it."""
    assert LAYOUT['factory_reset'](NS(text=FAMILY.read_text(encoding='utf-8-sig')))
    destroyed = []
    def script(path, name):
        return NS(text=path.read_text(encoding='utf-8-sig'), destroy=lambda: destroyed.append(name))
    registry = NS(op={'pre_release': script(REGISTRY, 'registry')}.get, customPages=[])
    family = NS(op={'pre_release': script(FAMILY, 'family'), 'TDXFamRegistry': registry}.get, customPages=[])
    LAYOUT['detach_template'].__globals__['registry_name'] = lambda comp: 'TDXFamRegistry'
    assert LAYOUT['detach_template'](family) and destroyed == ['family', 'registry']


if __name__ == '__main__':
    test_links_are_dropped()
    test_family_uses_the_same_step()
    test_family_data_is_cleared()
    test_studio_knows_the_scripts()
    print('Passed the release scripts: file links dropped, family data cleared, and both scripts known to Studio')
