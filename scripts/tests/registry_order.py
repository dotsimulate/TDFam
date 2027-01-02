"""Run released registry selection against a simulated TDX-first /sys.
Run from the repo root with release tags. No live TD or palette access.
"""
import ast
from pathlib import Path
import subprocess
from types import SimpleNamespace as NS


def par(value):
    return NS(eval=lambda: value)


def stand_in_version(source):
    builder = next(n for n in ast.parse(source).body
                   if isinstance(n, ast.FunctionDef) and n.name == 'build_stand_in')
    return next(ast.literal_eval(n.value) for n in ast.walk(builder)
                if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Attribute)
                and n.targets[0].attr == 'Version')


def check(version, files=(), force=False, update=False, live='1.0.1'):
    source = subprocess.check_output(['git', 'show', 'v' + version + ':install_scripts/installer.py'])
    methods = [n for n in ast.walk(ast.parse(source.decode('utf-8-sig')))
               if isinstance(n, ast.FunctionDef) and n.name in
               ('_get_or_create_fam_registry', '_check_version', '_check_version_filesystem')]
    prompts = []
    calls = []
    real = NS(valid=True, tags=set(), par=NS(Version=par(live)), RegisteredFams={}, InstalledFams={},
              RegisterFamily=lambda family: calls.append(family))

    def remove_real():
        assert not stand.valid
        real.valid = False
        del op.FAMREGISTRY

    def make_legacy(*args, **kwargs):
        assert not stand.valid
        return NS(par=NS(reinitnet=NS(pulse=lambda: None)), valid=True)

    real.destroy = remove_real
    sys = NS(copy=make_legacy, create=make_legacy, op=lambda _: NS(nodeX=0, nodeY=0))

    def op(path):
        return {'/sys': sys, '/sys/TDFamRegistry': stand}.get(path)

    op.FAMREGISTRY = real
    ns = dict(op=op, baseCOMP=object, app=NS(userPaletteFolder='palette'), os=NS(listdir=lambda path: files),
              ui=NS(messageBox=lambda *a, **k: prompts.append(a[0]) or int(not update)),
              tdu=NS(FileInfo=lambda path: NS(exists=True)))
    helpers = Path('install_scripts/OpFamRegistry/src/RegistryHelpers.py').read_text('utf-8-sig')
    exec(helpers, ns)
    stand = ns['LegacyStandInExt'](NS(tags=set(), par=NS(opshortcut=par(''))))
    stand.par = NS(Version=par(stand_in_version(helpers)))
    stand.valid = True
    stand.destroy = lambda: setattr(stand, 'valid', False)
    template = NS(par=NS(Version=par(version)))
    family = NS(name='legacy', op=lambda name: template if name == 'TDFamRegistry' else None)
    exec(compile(ast.Module(methods, []), version, 'exec'), ns)
    installer = type('Installer', (), {m.name: ns[m.name] for m in methods})()
    installer.ownerComp = family
    family.ext = NS(OpFamExt=installer)
    installer.fam_registry = installer._get_or_create_fam_registry(force)
    if not stand.valid:
        assert installer.fam_registry.par.opshortcut == 'FAMREGISTRY'
        return ('split' if real.valid else 'takeover'), bool(prompts)
    assert installer.fam_registry is stand and real.valid
    installer.fam_registry.RegisterFamily(family)
    assert installer.fam_registry is real and calls == [family]
    return 'forward', bool(prompts)


if __name__ == '__main__':
    cache = ['TDFamRegistry.tox', 'TDFamRegistry_1.0.1.tox']
    for version in ('1.0.0', '1.0.1'):
        assert check(version, cache) == ('forward', False)
        assert check(version, cache, force=True) == ('takeover', False)
        assert check(version, ['TDFamRegistry_1.0.2.tox']) == ('takeover', False)
        assert check(version, ['TDFamRegistry_1.2.0.tox'], live='1.1.0') == ('takeover', False)
        assert check(version, ['TDFam_create_9.0.0.tox']) == ('takeover', False)
        assert check(version, cache, live='1.1.0') == ('forward', False)
    for i in range(7):
        version = '0.9.' + str(i)
        assert check(version, cache) == ('forward', True)
        expected = 'split' if i < 4 else 'takeover'
        assert check(version, cache, update=True) == (expected, True)
        if i >= 2:
            assert check(version, ['TDFamRegistry_1.2.0.tox']) == (expected, True)
    print('Passed TDX-first checks for 0.9.0-0.9.6 and 1.0.0-1.0.1')
