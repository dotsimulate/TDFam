"""Second Studio migration, for projects that already ran dev_studio.py.

exec(open(project.folder + '/scripts/migrations/studio_authoring.py', encoding='utf-8').read())

Set DRY_RUN below for a preview. This only touches the source-linked development
template and Studio. It never saves the project, writes suspects, installs a
family or upgrades a distributed TDFam/TDXFam. Safe to run again.
"""

DRY_RUN = False
SEARCH_ROOT = '/'
MODULE_NAMES = ('FamilyLayout', 'FamilyMigrate', 'FamilySettings', 'FamilyConfig', 'FamilyWatch',
                'FamilyOpManager', 'FamilyShortcutManager')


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
    if not family.op('TDXFamRegistry') or family.par['Packagecomp'] is None:
        raise RuntimeError('Expected the renamed development template after dev_studio.py.')
    setup['_preflight'](family)
    modules = [m for m in setup['MODULES'] if m[0] in MODULE_NAMES]
    if len(modules) != len(MODULE_NAMES):
        raise RuntimeError('Check that studio_authoring.py and family_studio.py are from the same checkout.')
    for name, _, filename, _, x, y in modules:
        if not studio.op(name):
            for other in studio.children:
                if x < other.nodeX + other.nodeWidth and x + 130 > other.nodeX and y < other.nodeY + other.nodeHeight and y + 90 > other.nodeY:
                    raise RuntimeError('The position for %s is occupied by %s. Move it before migrating.' % (name, other.path))
        if filename.endswith('.py'):
            compile(load(filename), filename, 'exec')
    config = SimpleNamespace(text=load('install_scripts/src/config_system.py'))
    watch = SimpleNamespace(text=load('install_scripts/config_datexec.py'))
    current = helpers['check_info'](family, config, watch, RuntimeError)
    spot = (current.nodeX, current.nodeY) if current else setup['_free_spot'](family.parent(), family, 160, 130)
    if spot is None:
        raise RuntimeError('Make space beside ' + family.path + ' for TDXFam_Info.')
    plan = dict(family=family.path, studio=studio.path, add=[m[0] for m in modules if not studio.op(m[0])],
                info=current.path if current else family.parent().path.rstrip('/') + '/' + helpers['INFO'],
                create=current is None, position=spot)
    print('[Studio authoring] %s%s' % ('Preview ' if dry_run else '', plan))
    if dry_run:
        return plan

    setup['_add_modules'](studio, modules)
    if any(not studio.op(m[0]) or not studio.op(m[0]).text.strip() for m in modules):
        raise RuntimeError('A Studio source DAT did not load. Check its file link and rerun this script.')
    info = helpers['attach_info'](studio, family, spot, RuntimeError)
    family.ext.OpFamExt.config.sync_tables_to_config()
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
