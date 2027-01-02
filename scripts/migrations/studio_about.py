"""Add About and independent Studio updates to an existing source-linked Studio.

exec(open(project.folder + '/scripts/migrations/studio_about.py', encoding='utf-8').read())

Only the development Studio is changed. No downloads, saves or family edits.
"""

DRY_RUN = False
SEARCH_ROOT = '/'


def migrate_studio_about(dry_run=DRY_RUN):
    setup = dict(globals(), _DEV_STUDIO_BATCH=True)
    file = project.folder + '/scripts/migrations/family_studio.py'
    with open(file, encoding='utf-8-sig') as source:
        exec(compile(source.read(), file, 'exec'), setup)
    setup.update(DRY_RUN=dry_run, SEARCH_ROOT=SEARCH_ROOT)
    studios = setup['_parents_of'](setup['STUDIO_FILE'])
    if len(studios) != 1:
        raise RuntimeError('Expected one linked development Studio. Check SEARCH_ROOT.')
    studio = studios[0]
    required = ('parexec', 'webclient', 'client_callbacks', 'FamilySource', 'OperatorRename')
    if not all(studio.op(name) for name in required) or studio.par['Repository'] is None:
        raise RuntimeError('Run scripts/migrations/studio_authoring.py first.')
    pending = setup['_pending_modules'](studio, setup['ABOUT_MODULES'])
    plan = dict(studio=studio.path, add=[m[0] for m in pending if not studio.op(m[0])],
                reload=[m[0] for m in pending if studio.op(m[0])], about=setup['_about_plan'](studio))
    print('[Studio About] %s%s' % ('Preview ' if dry_run else '', plan))
    if dry_run:
        return plan

    setup['_refresh_modules'](studio, pending)
    setup['_add_about'](studio)
    if setup['_about_plan'](studio) or not studio.par.Updatestatus.eval():
        raise RuntimeError('Check the About parameters and Studio extension before saving.')
    print('[Studio About] Ready on %s. Studio %s.' % (studio.path, studio.par.Version.eval()))
    if app.build.startswith('2023.'):
        print('[Studio About] Save the Studio suspect with Private Investigator, then save the project.')
    return plan


if not globals().get('_STUDIO_ABOUT_BATCH'):
    migrate_studio_about()
