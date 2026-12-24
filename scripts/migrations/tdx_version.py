"""One-time migration: set the version of TDXFamRegistry, TDXFam_create and the Studio.

Run ONCE in the main TDXFam_DEV.toe (TD 2023), with the checkout on the
branch that holds this file, from TouchDesigner's textport:

	exec(open(project.folder + '/scripts/migrations/tdx_version.py', encoding='utf-8').read())

Set DRY_RUN = True below to only print what would change. Safe to run again:
a value that is already right is skipped, and a higher one is never lowered.

Why it is needed: the three version numbers are parameter values in the
components, so a change of them does not travel through the files.
 - TDXFamRegistry.Version decides which registry owns /sys (the higher one
   replaces the other) and what the updater offers.
 - TDXFam_create.Packageversion is the TDXFam version a family was made with.
 - TDXFam_studio.Version is what the Studio update check compares with a release.

What it does:
 1. Finds TDXFam_create: the parent of the DAT whose file is
    install_scripts/OpFamExt.py (exactly one, else it stops).
 2. Sets Version on its TDXFamRegistry, and on the copy of it in /sys.
    /sys/TDFamRegistry (the stand-in for old families) is left alone.
 3. Sets Packageversion on TDXFam_create.
 4. Finds the Studio: the parent of the DAT whose file is studio/StudioExt.py.
    Sets its Version to VERSION in studio/StudioUpdate.py, which is where the
    Studio version is written down. That file is read, not this script.

For the next version change VERSION below and in studio/StudioUpdate.py, and
run this again in both projects.

The Demo family holds its own copy of the template and the registry, with its
own two numbers. scripts/migrations/demo_template.py brings that copy and its
numbers up to date; run it after this one.

In TD 2023 save the three suspects with Private Investigator afterwards, then
the project. Keep this file ASCII. It must run in TD 2023.
"""
import re

DRY_RUN = False
SEARCH_ROOT = '/'        # narrow this if an anchor is found more than once

VERSION = '2.0.0'        # TDXFamRegistry and TDXFam_create

TOPIC = 'tdx_version'
FAMILY_FILE = 'install_scripts/OpFamExt.py'
REGISTRY_FILE = 'install_scripts/OpFamRegistry/OpFamRegistryExt.py'
STUDIO_FILE = 'studio/StudioExt.py'
STUDIO_VERSION_FILE = 'studio/StudioUpdate.py'
REGISTRY = 'TDXFamRegistry'


def _log(msg):
	print('[%s migration] %s' % (TOPIC, msg))


def _file_of(dat):
	return str(dat.par.file.eval()).replace('\\', '/') if hasattr(dat.par, 'file') else ''


def _parents_of(filename, root=None):
	return [d.parent() for d in op(root or SEARCH_ROOT).findChildren(type=DAT) if _file_of(d) == filename]


def _numbers(version):
	"""'1.2.3' as (1, 2, 3). None when it is not three numbers. A leading v and a trailing f are allowed."""
	match = re.match(r'^[vV]?(\d+)\.(\d+)\.(\d+)f?$', str(version).strip())
	return tuple(int(n) for n in match.groups()) if match else None


def _studio_version():
	"""VERSION as studio/StudioUpdate.py states it."""
	with open(project.folder + '/' + STUDIO_VERSION_FILE, encoding='utf-8-sig') as source:
		match = re.search(r"^VERSION = '(\d+\.\d+\.\d+)'", source.read(), re.M)
	if not match:
		raise RuntimeError('No VERSION in ' + STUDIO_VERSION_FILE)
	return match.group(1)


def _set_version(comp, name, wanted, default=False):
	"""Set comp.par[name] to wanted. Returns what was done: 'set', 'skip' or 'warning'."""
	par = comp.par[name]
	if par is None:
		_log('WARNING %s has no %s parameter: left alone' % (comp.path, name))
		return 'warning'
	if par.mode != ParMode.CONSTANT:
		_log('WARNING %s.%s is not a constant (%s): left alone' % (comp.path, name, par.mode))
		return 'warning'
	current = str(par.eval())
	have, want = _numbers(current), _numbers(wanted)
	if have is not None and have > want:
		_log('WARNING %s.%s is %s, which is higher than %s: left alone' % (comp.path, name, current, wanted))
		return 'warning'
	if current == wanted and (not default or par.default == wanted):
		_log('%s.%s is %s: skip' % (comp.path, name, wanted))
		return 'skip'
	_log('%s%s.%s: %s -> %s' % ('DRY RUN: would set ' if DRY_RUN else 'set ', comp.path, name, current or '(empty)', wanted))
	if not DRY_RUN:
		if default:
			par.default = wanted
		par.val = wanted
	return 'set'


def migrate():
	if _numbers(VERSION) is None:
		_log('STOP: VERSION %r is not three numbers' % VERSION)
		return
	_log(('DRY RUN: ' if DRY_RUN else '') + 'searching %s for %s' % (SEARCH_ROOT, FAMILY_FILE))
	families = _parents_of(FAMILY_FILE)
	if len(families) != 1:
		_log('STOP: expected exactly one DAT whose file is %s, found it in %s. '
		     'Set SEARCH_ROOT and run again.' % (FAMILY_FILE, [c.path for c in families]))
		return
	family = families[0]
	template = family.op(REGISTRY)
	if template is None or template not in _parents_of(REGISTRY_FILE, family):
		_log('STOP: %s has no %s that reads %s' % (family.path, REGISTRY, REGISTRY_FILE))
		return
	_log('family component is %s' % family.path)

	done = []
	done.append(_set_version(template, 'Version', VERSION))
	live = op('/sys').op(REGISTRY)
	if live is None:
		_log('no /sys/%s yet: the family installs its registry when it starts' % REGISTRY)
	elif live not in _parents_of(REGISTRY_FILE, live):
		_log('/sys/%s is not a copy of the development registry: left alone' % REGISTRY)
	else:
		done.append(_set_version(live, 'Version', VERSION))
	done.append(_set_version(family, 'Packageversion', VERSION))

	studios = _parents_of(STUDIO_FILE)
	if len(studios) != 1:
		_log('WARNING expected one Studio that reads %s, found %s: Studio version not set'
		     % (STUDIO_FILE, [c.path for c in studios]))
		done.append('warning')
	else:
		studio = studios[0]
		wanted = _studio_version()
		if studio.par['Version'] is None:
			_log('WARNING %s has no Version parameter. Run scripts/migrations/studio_about.py first, '
			     'then this again' % studio.path)
			done.append('warning')
		else:
			done.append(_set_version(studio, 'Version', wanted, default=True))
			module = studio.op('StudioUpdate')
			loaded = getattr(module.module, 'VERSION', None) if module is not None else None
			if loaded != wanted:
				_log('WARNING %s/StudioUpdate holds VERSION %s, the file says %s: reload that DAT'
				     % (studio.path, loaded, wanted))
				done.append('warning')

	_log('done: %d %s, %d already right, %d warnings'
	     % (done.count('set'), 'would change' if DRY_RUN else 'changed', done.count('skip'), done.count('warning')))
	if done.count('set') and not DRY_RUN and app.build.startswith('2023.'):
		_log('Save TDXFam_create, TDXFamRegistry and TDXFam_studio with Private Investigator, then save the project.')


migrate()
