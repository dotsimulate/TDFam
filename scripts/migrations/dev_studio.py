"""Install Studio on the already-renamed dev branch in TD 2023 or the 2025 copy.

Paste in the textport with the integration checkout active:
exec(open(project.folder + '/scripts/migrations/dev_studio.py', encoding='utf-8').read())

Set DRY_RUN below to preview. Safe to repeat. This adds the two Family parameters,
moves the stock updater path to the TDXFam palette folder and installs Studio.
The registry carries its own main menu library for projects without Studio.
It updates Studio's stock Family File to TDXFam_create.tox. Custom settings
and the files in both palette folders are left alone.
In 2023 wait for the Private Investigator message before saving the changed
suspects and project. The DAW example is optional and has a separate migration.
"""

DRY_RUN = False
SEARCH_ROOT = '/'


def _log(message):
    print('[dev_studio migration] ' + message)


def _bundle_menu(registry, assets):
    """Keep the 2025 library as bytes so the 2023 build never loads it."""
    for name, data in assets.items():
        existing = next((f for f in registry.vfs if f.name == name), None)
        if existing is not None and bytes(existing.byteArray) == data:
            continue
        _log(('[dry run] would bundle ' if DRY_RUN else 'bundling ') + name + ' in ' + registry.path)
        if not DRY_RUN:
            if existing is not None:
                existing.destroy()
            registry.vfs.addByteArray(bytearray(data), name)


def migrate_dev_studio():
    # Keep each script's functions and deferred callbacks in its own namespace.
    steps = []
    for name in ('enforce_op_colors', 'package_comp', 'family_studio'):
        path = project.folder + '/scripts/migrations/' + name + '.py'
        scope = dict(globals(), _DEV_STUDIO_BATCH=True)
        with open(path, encoding='utf-8') as source:
            exec(compile(source.read(), path, 'exec'), scope)
        scope.update(DRY_RUN=DRY_RUN, SEARCH_ROOT=SEARCH_ROOT)
        steps.append(scope)

    studio = steps[-1]
    families = studio['_parents_of'](studio['FAMILY_FILE'])
    if len(families) != 1:
        raise RuntimeError('Expected one development family, found %s. Check SEARCH_ROOT.' % families)
    family = families[0]
    template = family.op('TDXFamRegistry')
    if template is None or template.op('UPDATER') is None:
        raise RuntimeError('Expected the renamed TDXFamRegistry/UPDATER in ' + family.path)
    for step, style in zip(steps, ('Toggle', 'COMP')):
        parameter = family.par[step['PAR']]
        if parameter is None:
            if family.par[step['AFTER']] is None or not any(p.name == step['PAGE'] for p in family.customPages):
                raise RuntimeError('Missing Family page or ' + step['AFTER'] + ' on ' + family.path)
        elif parameter.style != style or parameter.page.name != step['PAGE']:
            raise RuntimeError('Check the existing %s.%s before migrating.' % (family.path, step['PAR']))
    studio['_preflight'](family)
    menu_file = studio['REGISTRY_FILE']
    assets = {}
    for path in (menu_file, menu_file[:-4] + '_LICENSE.txt'):
        with open(project.folder + '/' + path, 'rb') as source:
            assets[path.rsplit('/', 1)[1]] = source.read()

    # The global copy is rebuilt on startup. Change it too for the current session.
    old = "f'{app.userPaletteFolder}/TDFam/'"
    new = "f'{app.userPaletteFolder}/TDXFam/'"
    for registry in (template, getattr(op, 'FAMREGISTRY', None)):
        if not registry or registry.name != 'TDXFamRegistry' or not registry.op('UPDATER'):
            continue
        _bundle_menu(registry, assets)
        location = registry.op('UPDATER').par.Location
        if location.mode == ParMode.EXPRESSION and location.expr == old:
            _log(('[dry run] would change ' if DRY_RUN else 'changing ') + registry.path + '/UPDATER to TDXFam/')
            if not DRY_RUN:
                location.expr = new
        elif location.mode == ParMode.EXPRESSION and location.expr == new:
            _log(registry.path + '/UPDATER already uses TDXFam/, skip')
        else:
            _log('keeping custom location on ' + registry.path + '/UPDATER: ' + str(location.eval()))

    for step in steps:
        step['migrate']()
    if DRY_RUN:
        _log('dry run complete, nothing changed')
        return
    if not all(family.par[s['PAR']] is not None for s in steps[:2]):
        raise RuntimeError('Missing Family parameter after migration')
    studios = studio['_parents_of'](studio['STUDIO_FILE'])
    if len(studios) != 1 or not studios[0].op('webBrowser'):
        raise RuntimeError('Studio setup incomplete. Check the migration log.')
    active = getattr(op, 'FAMREGISTRY', None)
    if active and active.name == 'TDXFamRegistry' and app.build.startswith('2025.'):
        # Also apply to a project already open when the files were updated.
        active.ext.OpFamRegistryExt.global_ui_injector.post_init()
    _log('done: %s and %s. Allow 30 frames for startup.' % (family.path, studios[0].path))


migrate_dev_studio()
