"""One-time migration: add the "Enforce Op Colors" toggle to TDXFam_create.

Run ONCE in the main opfam-create_dev.toe (TD 2023), with the checkout on the
branch that holds this file, from TouchDesigner's textport:

	exec(open(project.folder + '/scripts/migrations/enforce_op_colors.py', encoding='utf-8').read())

then save and release TDXFam_create as usual. Set DRY_RUN = True below to only
print what would change. Safe to run again: it skips what is already in place.

Why it is needed: RegistryHelpers.enforces_op_colors() reads the custom parameter
Enforceopcolors on the family COMP. Without the parameter the code behaves as if
it were on, which is how TDFam always worked, so the option cannot be turned off.

What it does:
 1. Finds TDXFam_create: the parent of the DAT whose file is
    install_scripts/OpFamExt.py (exactly one, else it stops).
 2. Adds the toggle Enforceopcolors (default on) to the Family page, right below
    the family color.

Keep this file ASCII. It must run in TD 2023.
"""

DRY_RUN = False
SEARCH_ROOT = '/'        # narrow this if the anchor is found more than once

TOPIC = 'enforce_op_colors'
ANCHOR_FILE = 'install_scripts/OpFamExt.py'
PAGE = 'Family'
PAR = 'Enforceopcolors'
LABEL = 'Enforce Op Colors'
AFTER = 'Colorb'         # the new toggle goes right below this parameter
HELP = ('On: installing the family or changing its color recolors its operators, and stub '
        'replacement and updates reset the operator color. Colors changed by hand on placed '
        'operators survive install and family color changes only. '
        'Off: operators that already exist always keep their color.')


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
		if existing.style == 'Toggle' and existing.page.name == PAGE:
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
		_log('would add toggle %s to page %s below %s' % (PAR, PAGE, AFTER))
		return

	par = page.appendToggle(PAR, label=LABEL)[0]
	par.default = True
	par.val = True
	par.help = HELP
	par.order = after.order + 0.5
	_log('added %s.%s (default on). Save and release %s now.' % (fam.path, PAR, fam.name))


if not globals().get('_DEV_STUDIO_BATCH'):
	migrate()
	_log('done')
