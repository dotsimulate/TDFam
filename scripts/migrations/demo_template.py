"""Migration: the Demo example family gets the current TDXFam template.

Run in the main TDXFam_DEV.toe (TD 2023), with the checkout on the branch that holds
this file, from TouchDesigner's textport:

	exec(open(project.folder + '/scripts/migrations/demo_template.py', encoding='utf-8').read())

then save the project. Set DRY_RUN = True below to only print what would change. Safe to
run again: what is already the same is skipped.

Why it is needed: Demo is a family as a user has one. It holds its own copy of
TDXFam_create and of TDXFamRegistry, and that copy is not linked to the files in
install_scripts. It was made with 1.0.1 and stayed there while the development family
moved on. Two things followed:
 - Demo ran older code than the development family beside it.
 - With 2.0.0 the two had a different major version, so every start of the project asked
   which registry to keep.
A version number alone would be wrong: it would call the old code 2.0.0.

Run it again after a change to install_scripts, before a release. check.py says TO DO
when the copy in Demo is behind.

What it does:
 1. Finds the development family: the parent of the DAT whose file is
    install_scripts/OpFamExt.py (exactly one, else it stops). Finds the Demo family.
 2. Compares the operators inside the two. When the template has an operator that Demo
    does not have, it stops: that needs more than this script. pre_release DATs are only
    in the development family and are ignored.
 3. Copies the text of every text, table and execute DAT of the template that differs to
    the same DAT in Demo. The Info Header of Private Investigator is not compared.
    Left alone:
     - the data of the family: family_info, group_mapping, label_replacements,
       os_incompatible, settings
     - vc_data, which belongs to Private Investigator
     - default_callbacks when it was edited (the Studio knows the unedited ones)
 4. When nothing differs any more: sets Version of the TDXFamRegistry in Demo and
    Packageversion of Demo to the values of the development family.

Run scripts/migrations/tdx_version.py first, so that the development family has its number.

Keep this file ASCII. It must run in TD 2023.
"""
import re

DRY_RUN = False
SEARCH_ROOT = '/'        # narrow this if an anchor is found more than once

TOPIC = 'demo_template'
FAMILY = 'Demo'
FAMILY_FILE = 'install_scripts/OpFamExt.py'
STUDIO_FILE = 'studio/StudioExt.py'
REGISTRY = 'TDXFamRegistry'

# Directly inside the family: what the developer of the family wrote
FAMILY_DATA = ('family_info', 'group_mapping', 'label_replacements', 'os_incompatible', 'settings')
# Anywhere: not part of the template
NOT_TEMPLATE = ('vc_data',)
# Only in the development family, removed from a release
DEV_ONLY = ('pre_release',)
CALLBACKS = 'default_callbacks'
HEADER = re.compile(r"'''Info Header Start.*?Info Header End'''\n?", re.S)


def _log(msg):
	print('[%s migration] %s' % (TOPIC, msg))


def _file_of(dat):
	return str(dat.par.file.eval()).replace('\\', '/') if hasattr(dat.par, 'file') else ''


def _parents_of(filename):
	return [d.parent() for d in op(SEARCH_ROOT).findChildren(type=DAT) if _file_of(d) == filename]


def _find_demo(template):
	"""The family COMP of Demo: the registered one, else the only COMP with that Family parameter."""
	registry = getattr(op, 'FAMREGISTRY', None)
	owner = registry.RegisteredFams.get(FAMILY) if registry is not None else None
	if owner is not None and owner.valid and owner != template:
		return owner
	found = [c for c in op(SEARCH_ROOT).findChildren(type=COMP)
	         if c != template and c.par['Family'] is not None and c.par['Opcomp'] is not None
	         and c.op(REGISTRY) is not None and str(c.par.Family.eval()) == FAMILY]
	if len(found) == 1:
		return found[0]
	_log('STOP: expected exactly one family %s, found %s. Set SEARCH_ROOT and run again.'
	     % (FAMILY, [c.path for c in found]))
	return None


def _holds_code(dat):
	# Other DATs get their text from somewhere else. Reading it makes them cook, and the
	# Evaluate DAT of the updater then asks GitHub.
	return dat.OPType in ('textDAT', 'tableDAT') or dat.OPType.endswith('executeDAT')


def _body(text):
	"""The text without line endings of Windows, a byte order mark and the Info Header."""
	return HEADER.sub('', str(text).replace('\r\n', '\n').replace('\r', '\n').lstrip('\ufeff'), 1)


def _edited_callbacks(demo):
	"""Why default_callbacks of Demo is not replaced, or '' when it is the one a template ships."""
	studios = _parents_of(STUDIO_FILE)
	migrate = studios[0].op('FamilyMigrate') if len(studios) == 1 else None
	if migrate is None:
		return 'the Studio that knows the unedited ones was not found'
	module = migrate.module
	if module.normalized(demo.op(CALLBACKS).text) in module.STOCK_CALLBACKS:
		return ''
	return 'it was edited'


def _differences(template, demo):
	"""(missing in Demo, [(DAT of the template, DAT of Demo)] that differ, notes)."""
	missing, differ, notes = [], [], []
	for source in template.findChildren():
		path = template.relativePath(source)
		target = demo.op(path)
		if target is None or target.OPType != source.OPType:
			if source.name not in DEV_ONLY and not any(('/' + name + '/') in path for name in DEV_ONLY):
				missing.append(path)
			continue
		if not source.isDAT or not _holds_code(source) or source.name in NOT_TEMPLATE:
			continue
		if source.parent() == template and source.name in FAMILY_DATA:
			continue
		if _body(source.text) == _body(target.text):
			continue
		if source.parent() == template and source.name == CALLBACKS:
			reason = _edited_callbacks(demo)
			if reason:
				notes.append('WARNING %s differs from the template and is left alone: %s' % (target.path, reason))
				continue
		differ.append((source, target))
	return missing, differ, notes


def _custom_names(comp):
	return set(p.name for p in comp.customPars if not p.name.startswith('Vc'))


def _set(par, wanted):
	if str(par.eval()) == wanted:
		_log('%s.%s is %s: skip' % (par.owner.path, par.name, wanted))
		return 0
	_log('%s%s.%s: %s -> %s' % ('DRY RUN: would set ' if DRY_RUN else 'set ', par.owner.path, par.name,
	                              par.eval(), wanted))
	if not DRY_RUN:
		par.val = wanted
	return 1


def migrate():
	templates = _parents_of(FAMILY_FILE)
	if len(templates) != 1:
		_log('STOP: expected exactly one DAT whose file is %s, found it in %s. '
		     'Set SEARCH_ROOT and run again.' % (FAMILY_FILE, [c.path for c in templates]))
		return
	template = templates[0]
	demo = _find_demo(template)
	if demo is None:
		return
	if template.op(REGISTRY) is None or demo.op(REGISTRY) is None:
		_log('STOP: %s and %s must both hold a %s' % (template.path, demo.path, REGISTRY))
		return
	_log(('DRY RUN: ' if DRY_RUN else '') + 'template is %s, Demo is %s' % (template.path, demo.path))

	missing, differ, notes = _differences(template, demo)
	if missing:
		_log('STOP: the template has operators that %s does not have: %s%s. Text alone does not '
		     'bring Demo up to date. Nothing was changed.'
		     % (demo.path, missing[:8], ' and %d more' % (len(missing) - 8) if len(missing) > 8 else ''))
		return
	for pair in ((template, demo), (template.op(REGISTRY), demo.op(REGISTRY))):
		ours, theirs = _custom_names(pair[0]), _custom_names(pair[1])
		if ours != theirs:
			notes.append('WARNING the parameters of %s and %s differ: only in the template %s, only in Demo %s. '
			             'Left alone.' % (pair[0].path, pair[1].path, sorted(ours - theirs), sorted(theirs - ours)))
	for note in notes:
		_log(note)

	for source, target in differ:
		_log('%s%s takes the text of %s' % ('DRY RUN: would change: ' if DRY_RUN else '', target.path, source.path))
		if not DRY_RUN:
			target.text = source.text
	if not differ:
		_log('the code in %s is the code of the template: skip' % demo.path)

	changed = len(differ)
	left = [target.path for source, target in differ if _body(source.text) != _body(target.text)]
	if left and not DRY_RUN:
		_log('WARNING these did not take the text: %s. The versions are left alone.' % left)
	elif any(note.startswith('WARNING') for note in notes):
		_log('WARNING the versions of Demo are left alone until the lines above are sorted out')
	else:
		changed += _set(demo.op(REGISTRY).par.Version, str(template.op(REGISTRY).par.Version.eval()))
		changed += _set(demo.par.Packageversion, str(template.par.Packageversion.eval()))

	_log('done: %d %s, %d warnings' % (changed, 'would change' if DRY_RUN else 'changed',
	                                    len([n for n in notes if n.startswith('WARNING')])))
	if changed and not DRY_RUN:
		_log('Demo starts again with the new code. Save the project.')


migrate()
