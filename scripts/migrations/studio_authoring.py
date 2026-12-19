"""Second Studio migration, for projects that already ran dev_studio.py.

exec(open(project.folder + '/scripts/migrations/studio_authoring.py', encoding='utf-8').read())

Set DRY_RUN below for a preview. This only touches the source-linked development
template and Studio. It never saves the project, writes suspects, installs a
family or upgrades a distributed TDFam/TDXFam. Safe to run again.
"""

DRY_RUN = False
SEARCH_ROOT = '/'
MODULE_NAMES = ('FamilyLayout', 'FamilyMigrate', 'FamilySettings', 'FamilyConfig', 'FamilyWatch',
                'FamilyOpManager', 'FamilyShortcutManager', 'OperatorRename')
UPDATED_STUDIO = ('FamilySource', 'FamilyRelease', 'ReleaseRules', 'OperatorFile', 'OperatorStore',
                  'OperatorPromote', 'StudioExt', 'page')


def _stock_reloads(family, helpers, file_of, load):
    """A first-batch suspect can still contain the last saved text of a synced DAT."""
    digest = helpers['_hash']
    targets = [
        ('src/config_system', 'src/config_system.py', helpers['STOCK_CONFIG']),
        ('src/config_system', 'src/config_system.py', helpers['PRE_PULSE_CONFIG']),
        ('OpFamExt', 'OpFamExt.py', '2f4c65a3fb4ac99a000bf678c38097fac0ea3e766e18600546243a0764c9b4b3'),
        ('OpFamExt', 'OpFamExt.py', 'c0317de72d6625783fd34d4a75b5a67f509108c0f64b8db46fb902a5ca39e03f'),
        ('pre_release', 'pre_release.py', '202d59b035506cfbf95a4bc6d1c0ad70b9e491e79057ff3a4e94ce5c6e4a0b51'),
        ('TDXFamRegistry/OpFamRegistryExt', 'OpFamRegistry/OpFamRegistryExt.py',
         'a9e4a8c0f77865ae5ba617dc0fcbd1b8639355fa589ffec84d2d2342d5c79bbf'),
        ('TDXFamRegistry/fam_script_callbacks', 'OpFamRegistry/fam_script_callbacks.py',
         '86a79e48529be7697820838fb63a3936105c87f72f13ef5a609437cf1f4675d0'),
    ]
    for name, stock in helpers['STOCK_MANAGERS']:
        targets.append(('TDXFamRegistry/' + name, 'OpFamRegistry/src/' + name + '.py', stock))
    for path, relative, stock in targets:
        dat = family.op(path)
        expected = 'install_scripts/' + relative
        if not dat or file_of(dat) != expected or not dat.par.syncfile.eval() or digest(dat) != stock:
            continue
        source = load(expected)
        compile(source, expected, 'exec')
        if dat.text.strip().replace('\r', '') != source.strip():
            yield dat


def migrate_studio_authoring(dry_run: bool = DRY_RUN) -> dict:
    from types import SimpleNamespace

    def load(relative):
        with open(project.folder + '/' + relative, encoding='utf-8-sig') as source:
            return source.read()

    def script(relative):
        scope = dict(globals(), _DEV_STUDIO_BATCH=True)
        exec(compile(load(relative), relative, 'exec'), scope)
        scope.update(DRY_RUN=dry_run, SEARCH_ROOT=SEARCH_ROOT)
        return scope

    setup = script('scripts/migrations/family_studio.py')
    helpers = script('studio/FamilySettings.py')
    families = setup['_parents_of'](setup['FAMILY_FILE'])
    studios = setup['_parents_of'](setup['STUDIO_FILE'])
    if len(families) != 1 or len(studios) != 1:
        raise RuntimeError('Expected one linked development family and Studio. Check SEARCH_ROOT and the first migration.')
    family, studio = families[0], studios[0]
    registry = family.op('TDXFamRegistry')
    if not registry or family.par['Packagecomp'] is None:
        raise RuntimeError('Expected the renamed development template after dev_studio.py.')
    setup['_preflight'](family)
    entries = {m[0]: m for m in setup['MODULES']}
    if not set(MODULE_NAMES + UPDATED_STUDIO).issubset(entries):
        raise RuntimeError('Check that studio_authoring.py and family_studio.py are from the same checkout.')
    # Also refresh existing synced Studio sources, including the built page, if the
    # saved suspect predates this checkout. Do not recreate the window or the server.
    modules = []
    for name in MODULE_NAMES + UPDATED_STUDIO:
        _, _, filename, _, x, y = entries[name]
        existing = studio.op(name)
        link = setup['_file_of'](existing) if existing else ''
        source = load(filename)
        if not existing:
            for other in studio.children:
                if (x < other.nodeX + other.nodeWidth and x + 130 > other.nodeX
                        and y < other.nodeY + other.nodeHeight and y + 90 > other.nodeY):
                    raise RuntimeError('The position for %s is occupied by %s. Move it before migrating.' % (name, other.path))
        else:
            same = existing.text.strip().replace('\r', '') == source.strip()
            unsynced = filename.startswith('studio/') and not existing.par.syncfile.eval()
            if (not link or unsynced) and existing.text.strip() and not same:
                raise RuntimeError('Keep the custom DAT at %s safe. Resolve the name conflict first.' % existing.path)
            if same and link == filename and existing.par.syncfile.eval() == filename.startswith('studio/'):
                continue
        if filename.endswith('.py'):
            compile(source, filename, 'exec')
        modules.append(entries[name])

    def stock_reloads():
        return _stock_reloads(family, helpers, setup['_file_of'], load)

    def reload_stock():
        # Look up each DAT as we go. TouchDesigner can replace the external
        # registry placeholder when a family extension initializes.
        for dat in stock_reloads():
            filename = setup['_file_of'](dat)
            dat.par.loadonstartpulse.pulse()
            if dat.text.strip().replace('\r', '') != load(filename).strip():
                raise RuntimeError('Could not reload ' + dat.path + '. Check its file link and rerun this script.')

    refresh = list(stock_reloads())
    config = SimpleNamespace(text=load('install_scripts/src/config_system.py'))
    watch = SimpleNamespace(text=load('install_scripts/config_datexec.py'))
    reader = family.op('src/config_system')
    current = helpers['check_info'](family, reader if reader in refresh else config, watch, RuntimeError)
    spot = (current.nodeX, current.nodeY) if current else setup['_free_spot'](family.parent(), family, 160, 130)
    if spot is None:
        raise RuntimeError('Make space beside ' + family.path + ' for TDXFam_Info.')
    plan = dict(family=family.path, studio=studio.path, add=[m[0] for m in modules if not studio.op(m[0])],
                reload=[dat.path for dat in refresh] + [studio.op(m[0]).path for m in modules if studio.op(m[0])],
                info=current.path if current else family.parent().path.rstrip('/') + '/' + helpers['INFO'],
                create=current is None, position=spot, addPulse=family.par['Createinfocomp'] is None)
    if not registry.children:
        plan['checkOnLoad'] = registry.path
    print('[Studio authoring] %s%s' % ('Preview ' if dry_run else '', plan))
    if dry_run:
        return plan

    reload_stock()
    setup['_add_modules'](studio, modules)
    if any(not studio.op(m[0]) or studio.op(m[0]).text.strip().replace('\r', '') != load(m[2]).strip() for m in modules):
        raise RuntimeError('A Studio source DAT did not load. Check its file link and rerun this script.')
    info = helpers['attach_info'](studio, family, spot, RuntimeError)
    if 'checkOnLoad' in plan or family.op('TDXFamRegistry') != registry:
        loaded = family.op('TDXFamRegistry')
        if not loaded or not loaded.children:
            raise RuntimeError('Wait for the development registry to load, then rerun the script before saving.')
        reload_stock()
    family.ext.OpFamExt.config.sync_tables_to_config()
    if family.par['Createinfocomp'] is None or not hasattr(family.ext.OpFamExt, 'onParCreateinfocomp'):
        raise RuntimeError('Create Info COMP is not wired. Check the linked family sources before saving.')
    if family.par.Infocomp.eval() != info or family.ExportConfig() != studio.op('FamilyConfig').module.read_document(family):
        raise RuntimeError('Config verification failed. Check the linked config_system DAT before saving.')
    print('[Studio authoring] Ready. The family now reads ' + info.path + '.')
    if app.build.startswith('2023.'):
        print('[Studio authoring] Save the changed family, registry and Studio suspects, then save the project.')
    else:
        print('[Studio authoring] No suspects or project files saved in this build.')
    return plan


if not globals().get('_STUDIO_AUTHORING_BATCH'):
    migrate_studio_authoring()
