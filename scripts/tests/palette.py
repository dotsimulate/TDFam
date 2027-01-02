"""Exercise the actual installer selection code without loading a .tox or touching the palette.
Run from the repo root in a clone with release tags: python scripts/tests/palette.py
"""
import ast
from pathlib import Path
import re
import runpy
import subprocess
from types import SimpleNamespace as NS

SOURCE = 'install_scripts/installer.py'


def selector(ref, live='1.0.1', bundled='1.0.1'):
    source = (Path(SOURCE).read_bytes() if ref is None else
              subprocess.check_output(['git', 'show', ref + ':' + SOURCE]))
    tree = ast.parse(source.decode('utf-8-sig'))
    methods = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    body = methods['_get_or_create_fam_registry'].body
    start = next(i for i, n in enumerate(body) if isinstance(n, ast.Assign)
                 and n.targets[0].id == 'global_file_registry_folder')
    end = next(i for i in range(start, len(body)) if isinstance(body[i], ast.If))
    constants = [n for n in tree.body if isinstance(n, ast.Assign)
                 and n.targets[0].id in ('REGISTRY_NAME', 'REGISTRY_FOLDER', 'REGISTRY_FILE')]
    ns = dict(re=re, app=NS(userPaletteFolder='palette'),
              tdu=NS(FileInfo=lambda path: NS(exists=True)),
              op=NS(FAMREGISTRY=NS(par=NS(Version=NS(eval=lambda: live)))))
    exec(compile(ast.Module(constants + [methods['_check_version_filesystem']], []), SOURCE, 'exec'), ns)
    ns['self'] = NS(_registry_template=lambda: NS(par=NS(Version=NS(eval=lambda: bundled))),
                    _check_version_filesystem=lambda *args: ns['_check_version_filesystem'](ns['self'], *args))
    scan = compile(ast.Module(body[start:end+1], []), SOURCE, 'exec')

    def select(files):
        ns['os'] = NS(listdir=lambda path: files.get(path, []))
        exec(scan, ns)
        return ns['reg_file_path']
    return select


if __name__ == '__main__':
    old, new = 'palette/TDFam', 'palette/TDXFam'
    registry = 'TDXFamRegistry_1.2.0.tox'
    legacy = 'TDFamRegistry_1.0.2.tox'
    family = 'TDFam_create_9.0.0.tox'
    for ref in ['v0.9.' + str(i) for i in range(2, 7)] + ['v1.0.0', 'v1.0.1']:
        pick = selector(ref)
        assert pick({old: [registry, 'TDFamRegistry_1.0.1.tox']}) is None
        assert pick({new: [registry, family]}) is None
        assert pick({old: [legacy]}) == old + '/' + legacy
        assert pick({old: [family]}) == old + '/' + family
        print(ref, 'ignores renamed registry, accepts higher legacy registry or legacy family')
    pick = selector(None)
    assert pick({old: [registry, legacy, family]}) is None
    assert pick({new: [legacy, family, 'TDXFam_create_9.0.0.tox', 'TDXFamRegistry.tox',
                       'TDXFamRegistry_1.2.0 (1).tox', 'TDXFamRegistry_1.0.1.tox']}) is None
    assert pick({new: [registry]}) == new + '/' + registry
    forced = 'TDXFamRegistry_v2.0.0f.tox'
    assert pick({new: [forced, registry]}) == new + '/' + forced
    # A legacy registry may already hold the shortcut when a newer TDX bundle arrives.
    for live, bundled in [('1.0.1', '1.1.0'), ('1.1.0', '1.0.1'), (None, '1.1.0')]:
        pick = selector(None, live, bundled)
        assert pick({new: ['TDXFamRegistry_1.0.2.tox', 'TDXFamRegistry_1.1.0.tox']}) is None, (live, bundled)
        assert pick({new: [registry]}) == new + '/' + registry
    print('Current installer accepts only versioned registries in TDXFam, including forced updates')

    # A linked registry suspect can restore its stock path after saving the project.
    updater = Path('install_scripts/OpFamRegistry/Updater/ExtUpdater.py')
    guard = next(n for n in ast.parse(updater.read_text('utf-8-sig')).body
                 if isinstance(n, ast.FunctionDef) and n.name == '_use_tdx_palette')
    ns = dict(ParMode=NS(EXPRESSION='expression'))
    exec(compile(ast.Module([guard], []), str(updater), 'exec'), ns)
    previous, current = "f'{app.userPaletteFolder}/TDFam/'", "f'{app.userPaletteFolder}/TDXFam/'"
    for mode, name, expr, expected in [
            ('expression', 'TDXFamRegistry.tox', previous, current),
            ('expression', 'TDFamRegistry.tox', previous, previous),
            ('constant', 'TDXFamRegistry.tox', previous, previous),
            ('expression', 'TDXFamRegistry.tox', 'myFolder', 'myFolder')]:
        location = NS(mode=mode, expr=expr)
        owner = NS(par={'Location': location, 'Filename': NS(eval=lambda: name)})
        ns['_use_tdx_palette'](owner)
        ns['_use_tdx_palette'](owner)
        assert location.expr == expected, (mode, name, expr)
    print('Reopening a linked TDX suspect corrects only the stock legacy expression')

    # Exercise Studio's path checks without writing any files.
    source = runpy.run_path('studio/FamilySource.py', init_globals={'app': NS(userPaletteFolder='palette')})['FamilySource']
    pars = NS(Downloadfolder=NS(eval=lambda: ''), Familyfile=NS(eval=lambda: 'TDXFam_create.tox'))
    studio = source(NS(par=pars), {}, ValueError, None)
    assert studio._download_path('1.2.0') == new + '/TDXFam_create_1.2.0.tox'
    for folder, asset in [(old + '/.', 'TDXFam_create.tox'), (new, 'TDXFamRegistry.tox'), (new, 'TDFam_create.tox')]:
        pars.Downloadfolder = NS(eval=lambda: folder)
        pars.Familyfile = NS(eval=lambda: asset)
        try:
            studio._download_path('1.2.0')
        except ValueError:
            continue
        raise AssertionError((folder, asset))
    print('Studio rejects legacy templates, the legacy palette and registry filename collisions')
