"""One-time migration: add the "Package COMP" parameter to TDXFam_create.

Run ONCE in the main opfam-create_dev.toe (TD 2023), with the checkout on the
branch that holds this file, from TouchDesigner's textport:

	exec(open(project.folder + '/scripts/migrations/package_comp.py', encoding='utf-8').read())

then save and release TDXFam_create as usual. Set DRY_RUN = True below to only
print what would change. Safe to run again: it skips what is already in place.

Why it is needed: the studio's release (studio/FamilyRelease.py) reads the custom
parameter Packagecomp on the family COMP. It names the COMP that is released as one
.tox: empty means the family itself, which is how releases always worked; a COMP the
family is inside of releases that COMP, with whatever else the developer put beside
the family, and only references outside of it are problems. Families made from an
older TDXFam_create do not have the parameter and release themselves.

What it does:
 1. Finds TDXFam_create: the parent of the DAT whose file is
    install_scripts/OpFamExt.py (exactly one, else it stops).
 2. Adds the COMP parameter Packagecomp (empty) to the Family page, right below
    Famuicomp, as its own section.

Keep this file ASCII. It must run in TD 2023.
"""

DRY_RUN = False
SEARCH_ROOT = '/'        # narrow this if the anchor is found more than once

TOPIC = 'package_comp'
ANCHOR_FILE = 'install_scripts/OpFamExt.py'
PAGE = 'Family'
PAR = 'Packagecomp'
LABEL = 'Package COMP'
AFTER = 'Famuicomp'      # the new parameter goes right below this one
HELP = ('The COMP the studio releases as one .tox. Empty: the family itself. Point it at a COMP the '
        'family is inside of to release that COMP, with your other tools or families beside the '
        'family; then only references outside of it are problems. It is cleared in the release.')


def _log(msg):
	print('[%s migration] %s' % (TOPIC, msg))


def _points_at_anchor(dat):
	if not hasattr(dat.par, 'file'):
		return False
	return str(dat.par.file.eval()).replace('\\', '/') == ANCHOR_FILE


def migrate():
	_log(('DRY RUN: ' if DRY_RUN else '') + 'searching %s for %s' % (SEARCH_ROOT, ANCHOR_FILE))
	anchors = [d for d in op(SEARCH_ROOT).findChildren(type=DAT) if _points_at_anchor(d)]
	if len(anchors) != 1:
		_log('STOP: expected exactly one DAT whose file is %s, found %s. '
		     'Set SEARCH_ROOT and run again.' % (ANCHOR_FILE, [d.path for d in anchors]))
		return
	fam = anchors[0].parent()
	_log('family component is %s' % fam.path)

	existing = fam.par[PAR]
	if existing is not None:
		if existing.style == 'COMP' and existing.page.name == PAGE:
			_log('%s.%s already exists: skip' % (fam.path, PAR))
		else:
			_log('WARNING %s.%s exists as %s on page %s: left untouched, check it'
			     % (fam.path, PAR, existing.style, existing.page.name))
		return

	page = next((p for p in fam.customPages if p.name == PAGE), None)
	after = fam.par[AFTER]
	if page is None or after is None:
		_log('STOP: %s has no %s page with a %s parameter' % (fam.path, PAGE, AFTER))
		return
	if DRY_RUN:
		_log('would add COMP parameter %s to page %s below %s' % (PAR, PAGE, AFTER))
		return

	par = page.appendCOMP(PAR, label=LABEL)[0]
	par.help = HELP
	par.startSection = True
	par.order = after.order + 0.5
	_log('added %s.%s (empty: the family is released). Save and release %s now.' % (fam.path, PAR, fam.name))


if not globals().get('_DEV_STUDIO_BATCH'):
	migrate()
	_log('done')
