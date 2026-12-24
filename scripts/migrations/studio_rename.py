"""Incremental migration for Studios already updated by studio_authoring.py.

exec(open(project.folder + '/scripts/migrations/studio_rename.py', encoding='utf-8').read())

Only the linked Studio is touched. No family data, projects or suspects are saved.
"""
DRY_RUN = False
SEARCH_ROOT = '/'


def migrate_studio_rename(dry_run=DRY_RUN):
    def load(relative):
        with open(project.folder + '/' + relative, encoding='utf-8-sig') as source:
            return source.read().strip()

    setup = dict(globals(), _DEV_STUDIO_BATCH=True)
    file = 'scripts/migrations/family_studio.py'
    exec(compile(load(file), file, 'exec'), setup)
    setup.update(DRY_RUN=dry_run, SEARCH_ROOT=SEARCH_ROOT)
    studios = setup['_parents_of'](setup['STUDIO_FILE'])
    if len(studios) != 1:
        raise RuntimeError('Expected one linked development Studio. Check SEARCH_ROOT.')
    studio = studios[0]
    if any(not studio.op(name) for name in ('OperatorStore', 'OperatorPromote', 'FamilySettings', 'FamilyConfig')):
        raise RuntimeError('Run scripts/migrations/studio_authoring.py first.')
    modules = {m[0]: m for m in setup['MODULES']}
    pending = []
    for name in ('OperatorRename', 'StudioExt', 'page'):
        _, _, filename, _, x, y = modules[name]
        source = load(filename)
        if filename.endswith('.py'):
            compile(source, filename, 'exec')
        dat = studio.op(name)
        if dat:
            if setup['_file_of'](dat) != filename or not dat.par.syncfile.eval():
                raise RuntimeError('Check the custom DAT at %s before migrating.' % dat.path)
            if dat.text.strip().replace('\r', '') == source:
                continue
        else:
            for other in studio.children:
                if (x < other.nodeX + other.nodeWidth and x + 130 > other.nodeX
                        and y < other.nodeY + other.nodeHeight and y + 90 > other.nodeY):
                    raise RuntimeError('The position for %s is occupied by %s.' % (name, other.path))
        pending.append(modules[name])
    plan = dict(studio=studio.path, add=[m[0] for m in pending if not studio.op(m[0])],
                reload=[m[0] for m in pending if studio.op(m[0])])
    print('[Studio rename]', plan)
    if not dry_run:
        setup['_add_modules'](studio, pending)
        for name, _, filename, *_ in pending:
            if not studio.op(name) or studio.op(name).text.strip().replace('\r', '') != load(filename):
                raise RuntimeError('Check the file link on %s/%s.' % (studio.path, name))
    return plan


if not globals().get('_STUDIO_RENAME_BATCH'):
    migrate_studio_rename()
