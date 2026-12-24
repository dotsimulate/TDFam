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
        # Older linked suspects can still contain the pre-registration runtime.
        # Reload the UI adapter before its callers, then the family callbacks.
        ('TDXFamRegistry/GlobalUIInjector', 'OpFamRegistry/src/GlobalUIInjector.py',
         '0bd0563b24ea343caf77a9d6f5b6d8fcbec307cd79efcb79179616ed1fde9c3d'),
        ('TDXFamRegistry/OpFamRegistryExt', 'OpFamRegistry/OpFamRegistryExt.py',
         'f1d3fd1258ff62294750a2dca0027a4cd194cb91bec8eb005d15da1d24290fa0'),
        ('TDXFamRegistry/OpFamRegistryExt', 'OpFamRegistry/OpFamRegistryExt.py',
         'a9e4a8c0f77865ae5ba617dc0fcbd1b8639355fa589ffec84d2d2342d5c79bbf'),
        ('TDXFamRegistry/FileManager', 'OpFamRegistry/src/FileManager.py',
         '6d8a8385a78c9601c5be73ea376f5ea15e57662a8bbe8ccda7152b8067c774e7'),
        ('src/config_system', 'src/config_system.py', helpers['STOCK_CONFIG']),
        ('src/config_system', 'src/config_system.py', helpers['PRE_PULSE_CONFIG']),
        ('src/config_system', 'src/config_system.py', helpers['PRE_COLLECTION_CONFIG']),
        ('OpFamExt', 'OpFamExt.py', '62b8f495c66552963165181abc3c039e94ae9eb84e83a2dd04f3f0dc8b4b16f6'),
        ('OpFamExt', 'OpFamExt.py', '2f4c65a3fb4ac99a000bf678c38097fac0ea3e766e18600546243a0764c9b4b3'),
        ('OpFamExt', 'OpFamExt.py', 'c0317de72d6625783fd34d4a75b5a67f509108c0f64b8db46fb902a5ca39e03f'),
        ('pre_release', 'pre_release.py', '202d59b035506cfbf95a4bc6d1c0ad70b9e491e79057ff3a4e94ce5c6e4a0b51'),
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
    names = tuple(dict.fromkeys(MODULE_NAMES + UPDATED_STUDIO + setup['ABOUT_MODULES']))
    modules = setup['_pending_modules'](studio, names)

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
    plan['about'] = setup['_about_plan'](studio)
    if not registry.children:
        plan['checkOnLoad'] = registry.path
    print('[Studio authoring] %s%s' % ('Preview ' if dry_run else '', plan))
    if dry_run:
        return plan

    reload_stock()
    setup['_refresh_modules'](studio, modules)
    setup['_add_about'](studio)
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
