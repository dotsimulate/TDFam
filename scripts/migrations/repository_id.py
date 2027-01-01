"""The registry and the Studio find their repository by its GitHub ID.

Run in TDXFam_DEV.toe (TD 2023) from the textport, then save the suspects and the project:

	exec(open(project.folder + '/scripts/migrations/repository_id.py', encoding='utf-8').read())

Set DRY_RUN = True to only print. Safe to run again. ASCII only, for TD 2023.
"""

DRY_RUN = False

TOPIC = 'repository_id'
REPOSITORY = '1107317297'
REGISTRY = 'TDXFamRegistry'
STUDIO_FILE = 'studio/StudioExt.py'
PARAMETERS_FILE = '/scripts/migrations/family_studio.py'

OLD_PAGE = 'https://github.com/dotsimulate/TDFam'
OLD_URL = OLD_PAGE + '/releases/latest/download/TDXFamRegistry.tox'
OLD_NAME = 'dotsimulate/TDFam'
OLD_CHECK = "parent().par.Repository+'/releases/latest'"

TEXTS = (
	('UPDATER/github_remote/webclient1_callbacks',
	 "\tif 'location' in headerDict:\n\t\tparent().OnCheckResponse(headerDict['location'])\n\treturn\n",
	 "\tparent().OnCheckResponse(statusCode, data, id)\n\ndef onError(webClientDAT, id, url, error):\n\tparent().OnCheckEnded(id)\n"),
	('UPDATER/github_remote/webclient1_callbacks',
	 "def onDisconnect(webClientDAT, id):\n\treturn\n",
	 "def onDisconnect(webClientDAT, id):\n\tparent().OnCheckEnded(id)\n"),
	('UPDATER/execute1', "parent().Check('Check')", "parent().CheckAtStart()"),
)
NOTE = "parent().op('LICENSE').text"
ABOUT = "\t\tlink = 'https://github.com/dotsimulate/TDXFam'\n\t\tui.viewFile(link)\n"


def _log(msg):
	print('[%s migration] %s' % (TOPIC, msg))


def _file_of(dat):
	return str(dat.par.file.eval()).replace('\\', '/') if hasattr(dat.par, 'file') else ''


def _change(where, old, new):
	_log('%s%s: %s -> %s' % ('DRY RUN: would change ' if DRY_RUN else 'changed ', where, old, new or '(empty)'))
	return 'change'


def _warn(text):
	_log('WARNING %s: left alone' % text)
	return 'warning'


def _set(par, olds, new):
	current = par.expr if par.mode == ParMode.EXPRESSION else str(par.eval())
	if current == new and par.mode == ParMode.CONSTANT:
		return 'skip'
	where = '%s.%s' % (par.owner.path, par.name)
	if current not in olds:
		return _warn('%s is %s' % (where, current or '(empty)'))
	if not DRY_RUN:
		par.val = new
		par.mode = ParMode.CONSTANT
	return _change(where, current, new)


def _replace(dat, path, old, new):
	if dat is None:
		return _warn('there is no %s' % path)
	text = dat.text.replace('\r\n', '\n')
	if new in text and old not in text:
		return 'skip'
	if text.count(old) != 1:
		return _warn('%s has a text this script does not know' % dat.path)
	if not DRY_RUN:
		dat.text = text.replace(old, new)
	return _change(dat.path, old.strip().split('\n')[0].strip(), new.strip().split('\n')[0].strip())


def _registries():
	found = []
	for root in (op('/'), op('/sys')):
		for comp in root.findChildren(name=REGISTRY, type=COMP) if root else []:
			if comp not in found and comp.op('UPDATER/github_remote/webclient1') is not None:
				found.append(comp)
	return found


def _registry(registry):
	updater = registry.op('UPDATER')
	done = [_set(updater.par.Repository, (OLD_PAGE,), REPOSITORY),
	        _set(updater.par.Url, (OLD_URL,), ''),
	        _set(updater.op('github_remote/webclient1').par.url, (OLD_CHECK,), '')]
	for path, old, new in TEXTS:
		done.append(_replace(registry.op(path), registry.path + '/' + path, old, new))
	done.append(_replace(registry.op('parexec2'), registry.path + '/parexec2', ABOUT, "\t\top('UPDATER').OpenPage()\n"))
	return done


def _family(family):
	done = [_replace(family.op('parexec2'), family.path + '/parexec2', ABOUT,
	                 "\t\top('%s/UPDATER').OpenPage()\n" % REGISTRY)]
	info = family.par['Infocomp'].eval() if family.par['Infocomp'] is not None else None
	for owner in (family, info):
		dat = owner.op('family_info') if owner else None
		old = '"doc_url": "%s"' % OLD_PAGE
		if dat is not None and not dat.isTable and old in dat.text:
			done.append(_replace(dat, dat.path, old, '"doc_url": ""'))
	done.append(_note(family))
	return done


def _note(family):
	note = family.op('annotate1')
	body = note.par['Bodytext'] if note is not None else None
	if body is None or note.par.Titletext.eval() != 'TDXFam Notice' or family.op('LICENSE') is None:
		return _warn('%s has no note TDXFam Notice' % family.path)
	if body.mode == ParMode.EXPRESSION and body.expr == NOTE:
		return 'skip'
	if not DRY_RUN:
		body.expr = NOTE
	return _change(body.owner.path + '.Bodytext', 'a copy of NOTICE', NOTE)


def _studio():
	studios = [d.parent() for d in op('/').findChildren(type=DAT) if _file_of(d) == STUDIO_FILE]
	if len(studios) != 1 or studios[0].par['Repository'] is None:
		return [_warn('expected one Studio with a Repository parameter that reads %s, found %s'
		              % (STUDIO_FILE, [c.path for c in studios]))]
	scope = dict(globals(), _DEV_STUDIO_BATCH=True)
	with open(project.folder + PARAMETERS_FILE, encoding='utf-8-sig') as source:
		exec(compile(source.read(), project.folder + PARAMETERS_FILE, 'exec'), scope)
	row = next(row for row in scope['PARAMETERS'] if row[0] == 'Repository')
	par = studios[0].par.Repository
	done = [_set(par, (OLD_NAME,), REPOSITORY)]
	for name, wanted in (('default', row[3]), ('help', row[4])):
		current = str(getattr(par, name))
		if current == wanted:
			done.append('skip')
			continue
		if not DRY_RUN:
			setattr(par, name, wanted)
		done.append(_change('the %s of %s.Repository' % (name, studios[0].path), current, wanted))
	return done


def migrate():
	registries = _registries()
	if not registries:
		_log('STOP: no %s with an UPDATER in this project' % REGISTRY)
		return
	done = []
	for registry in registries:
		_log('registry %s' % registry.path)
		done += _registry(registry)
		if registry.parent().op('parexec2') is not None and registry.parent().par['Family'] is not None:
			done += _family(registry.parent())
	done += _studio()
	_log('done: %d %s, %d already right, %d warnings'
	     % (done.count('change'), 'would change' if DRY_RUN else 'changed', done.count('skip'), done.count('warning')))
	if done.count('change') and not DRY_RUN and app.build.startswith('2023.'):
		_log('Save TDXFam_create, TDXFamRegistry and TDXFam_studio with Private Investigator, then save the project.')


migrate()
