"""
What has to be true for a family that is released, and what is put right on the way.

check_live() reads the family in the project. clean() changes a copy of it. check_export()
reads what was packed, after it was loaded again, so nothing that runs in between can get
something past it. None of them touches the family in the project.

A finding is a plain dict:
	level   'error' stops the release, 'warning' has to be accepted, 'fixed' was put right in the
	        copy, 'note' is only shown
	where   operator or path inside the family, or ''
	text    what is wrong and what to do, as sentences
	fix     only if there is one: a message for the page's button, with its `label`. Only
	        check_live() gives them, the operators of a copy are gone when the page shows it
"""

import json
import os
import re

# An absolute path on a disk or network share
DISK = re.compile(r"""(?:^|['"(=\s])(?:[A-Za-z]:[\\/](?![\\/])|\\\\\w|/Users/\w|/home/\w)""")
ABSOLUTE = re.compile(r"""\bop(?:ex)?\(\s*['"](/[^'"]*)['"]""")
# TouchDesigner's own networks exist in every project
SHARED = ('/sys', '/ui', '/local')
STAGE = '/sys/quiet'      # where a release is put together
REGISTRIES = ('TDXFamRegistry', 'TDFamRegistry', 'OpFamRegistry')
TOOL_TAGS = ('pi_suspect', 'tox', 'tdxn', 'tdn')
TOOL_STORAGE = ('studio_base', 'studio_kept', 'studio_link')


def finding(level, where, text, fix=None):
	found = {'level': level, 'where': where, 'text': text}
	if fix:
		found['fix'] = fix
	return found


def show(target, label='Show'):
	"""A fix that shows an operator in the network editor, or a file in its folder."""
	return {'type': 'locate', 'path': target if isinstance(target, str) else target.path, 'label': label}


def is_inside(path, parent):
	return path == parent or path.startswith(parent.rstrip('/') + '/')


def is_shared(path):
	return path == '/' or any(is_inside(path, shared) for shared in SHARED) and not is_inside(path, STAGE)


def clone_source(comp):
	try:
		return comp.par.clone.eval()
	except Exception:      # a broken expression has no source
		return None


def own_operators(top):
	"""`top` and everything in it, without the insides of what TouchDesigner clones from its own toolkit."""
	found, waiting = [], [top]
	while waiting:
		operator = waiting.pop()
		found.append(operator)
		if operator.isCOMP:
			source = clone_source(operator) if operator.par.enablecloning.eval() else None
			if operator == top or source is None or not is_shared(source.path):
				waiting.extend(operator.findChildren(maxDepth=1, includeUtility=True))
	return found


def is_registry_part(path):
	"""Inside a bundled registry of either generation."""
	return any('/' + name + '/' in path + '/' for name in REGISTRIES)


def is_studio(comp):
	return comp.isCOMP and bool(comp.op('StudioExt') and comp.op('OperatorStore'))


class Place:
	"""Says where something is: the operator of the family it is in, and the path inside that."""

	def __init__(self, family, operators, name=''):
		"""name: of the operator, if `family` is a single operator from the folder."""
		self.family, self.operators, self.name = family, operators, name

	def Of(self, operator):
		path = operator.path
		if self.name:
			return self.name + path[len(self.family.path):]
		if self.operators and path.startswith(self.operators.path + '/'):
			return path[len(self.operators.path) + 1:]
		return path[len(self.family.path) + 1:] if path.startswith(self.family.path + '/') else ''


# region The family in the project

def operator_folder(family):
	"""Keep portable project-relative paths. Never write an author's absolute path into a release."""
	value = str(family.par.Opfolder.eval() or '').strip().replace('\\', '/')
	if not value:
		return ''
	path = os.path.normpath(value).replace('\\', '/')
	if (path in ('.', '..') or path.startswith(('/', '../')) or ':' in path
			or any(c in path for c in '*?"<>|')):
		return 'operators/' + tdu.validName(str(family.par.Family.eval()))
	return path


def check_live(store, rows, package=None):
	"""package: the COMP that is released, the family or a COMP it is in. Only what refers
	outside of it is a problem."""
	family, masters = store.family, store.ext.operators_comp
	package = package or family
	released = 'the family' if package == family else package.path
	found = []
	for comp in package.findChildren(type=COMP, maxDepth=3):
		if is_studio(comp):
			found.append(finding('error', '', 'The studio is inside %s. Move %s out of it.' % (released, comp.path), show(comp)))
	types = {}
	for row in rows:
		types.setdefault(row['type'].lower(), []).append(row)
		for level, text in row['problems']:
			if text.startswith('Manifest'):
				found.append(finding('error', row['type'], text + '. Repair the JSON in its FamManifest.',
				                     show(store.Locate(row['id']))))
	for name, same in types.items():
		if len(same) > 1:
			found.append(finding('error', name, '%d operators have this type. Rename all but one.' % len(same)))
	for name in ('Opcomp', 'Callbackdat', 'Infocomp'):
		par = family.par[name]
		if par is None:
			continue
		if par.mode == ParMode.CONSTANT and par.val and par.eval() is None:
			found.append(finding('error', '', '%s points at a missing operator. Fix or clear it before release.' % name,
			                     show(family, 'Show family')))
	folder = store.family.par.Opfolder
	if package != family and store.layout.declared(family) is None:
		found.append(finding('warning', '', 'This family uses siblings in %s. The whole COMP will ship, including any '
		                     'other tools inside it.' % package.path, show(package, 'Show package')))
	if folder.eval():
		if not os.path.isdir(os.path.join(project.folder, folder.eval())):
			found.append(finding('error', '', 'Operator folder %s is missing. Restore it or update Opfolder.' % folder.eval(),
			                     show(family, 'Show the family')))
		elif folder.mode != ParMode.CONSTANT:
			found.append(finding('warning', '', 'Opfolder is dynamic. Check that it resolves to %s in the receiving project.'
			                     % operator_folder(family), show(family, 'Show the family')))
		else:
			found.append(finding('note', '', 'Include %s/ in the receiving project folder.' % operator_folder(family)))
	place = Place(package, masters)
	for operator in own_operators(package):
		if not is_registry_part(operator.path):
			if (operator.isCOMP and operator != family and operator != package and operator.op('FamManifest')
					and (not masters or not is_inside(operator.path, masters.path)) and 'studio_base' in operator.storage):
				found.append(finding('warning', place.Of(operator), 'This working copy will ship with the package. '
				                     'Move it out unless it belongs in the release.', show(operator)))
			found.extend(_outside_parameters(operator, package, released, place))
	# Of the family itself only what its developer writes, the rest comes with TDXFam. Of the
	# package around it, everything is the developer's.
	callbacks = family.par.Callbackdat.eval()
	texts = (own_operators(masters) if masters else []) + ([callbacks] if callbacks else [])
	if package != family:
		texts += [o for o in own_operators(package) if not is_inside(o.path, family.path)
		          and not is_registry_part(o.path) and o not in texts]
	for operator in texts:
		found.extend(_outside_text(operator, package, released, place))
	return found


def _outside_parameters(operator, package, released, place):
	found = []
	for par in operator.pars():
		if par.isDefault or par.isPulse or par.isSequence:
			continue
		if par.mode == ParMode.EXPRESSION:
			targets = ABSOLUTE.findall(par.expr)
		elif par.mode == ParMode.CONSTANT and par.isOP and par.name != 'clone':      # clean() handles clones
			try:
				targets = [t.path for t in par.evalOPs() if t is not None]
			except Exception:      # a broken reference has no target
				targets = []
		else:
			continue
		for path in targets:
			if not is_shared(path) and not is_inside(path, package.path):
				found.append(finding('error' if par.mode == ParMode.CONSTANT else 'warning', place.Of(operator),
				                     '%s uses %s, which is not part of %s. Point it at something inside %s.'
				                     % (par.name, path, released, released), show(operator)))
	return found


def _outside_text(operator, package, released, place):
	if not operator.isDAT or not operator.isEditable or operator.isTable:
		return []
	return [finding('warning', place.Of(operator), 'The text uses %s, which is not part of %s. Use a path inside '
	                '%s, a parent shortcut or a global shortcut instead.' % (path, released, released), show(operator))
	        for path in sorted(set(ABSOLUTE.findall(operator.text)))
	        if not is_shared(path) and not is_inside(path, package.path)]

# endregion

# region The copy

def clean(top, masters, live_path, read_file, operators=None, name='', family=None):
	"""
	Take out of a staged copy what belongs to the project it was made in.

	top        the staged package (the family or a COMP it is in), or one staged operator from the folder
	masters    the COMPs in it that are family operators
	live_path  where `top` was copied from, '' for a file
	read_file  function that returns the text of a file named in a DAT, or None
	operators  the COMP in `top` that holds the masters, or None
	name       type of the operator, if `top` is a file from the folder
	family     the staged family inside `top`, None if it is `top`
	"""
	found, place = [], Place(top, operators, name)
	family = family or top
	for comp in [c for c in top.findChildren(type=COMP) if is_studio(c)]:
		if comp.valid:
			comp.destroy()
	for operator in own_operators(top):
		where = place.Of(operator)
		for tag in [t for t in operator.tags if t in TOOL_TAGS]:
			operator.tags.remove(tag)
		for key in [k for k in operator.storage if k in TOOL_STORAGE]:
			operator.unstore(key)
		if operator.isDAT:
			found.extend(_embed_text(operator, where, read_file))
		if operator.isCOMP:
			found.extend(_unlink_file(operator, where))
			found.extend(_strip_clone(operator, where, top, masters))
		if live_path:
			_shorten_paths(operator, top, live_path)
	# Keep the release boundary local to the .tox. Only touch the staged family,
	# never a folder operator that happens to have a parameter with the same name.
	if not name and family.par['Packagecomp'] is not None:
		family.par.Packagecomp.val = family.relativePath(top) if family != top else ''
	if not name and family.par['Opfolder'] is not None:
		folder = family.par.Opfolder
		if folder.mode == ParMode.CONSTANT and folder.eval():
			folder.val = operator_folder(family)
	if 'Devmode' in [p.name for p in family.customPars] and family.par.Devmode.eval():
		family.par.Devmode = False
		found.append(finding('fixed', '', 'Dev mode is turned off.'))
	return found


def _embed_text(dat, where, read_file):
	par = getattr(dat.par, 'file', None)
	if par is None or par.mode != ParMode.CONSTANT or not par.val or not hasattr(dat.par, 'syncfile'):
		return []
	found = []
	if dat.par.syncfile.eval() and dat.isText:
		# A master does not cook, so it can be behind its file
		text = read_file(str(par.val))
		if text is not None and text != dat.text.replace('\r\n', '\n'):
			dat.text = text
			found.append(finding('fixed', where, 'Took the newer text of %s.' % par.val))
	dat.par.syncfile = False
	if hasattr(dat.par, 'loadonstart'):
		dat.par.loadonstart = False
	par.val = ''
	return found


def _unlink_file(comp, where):
	par = comp.par.externaltox
	if par.mode != ParMode.CONSTANT or not par.val:
		return []
	comp.par.enableexternaltox = False
	par.val = ''
	return []


def _strip_clone(comp, where, top, masters):
	"""Cut a clone that points at a family operator or out of the family. What it contains stays."""
	par, source = comp.par.clone, clone_source(comp)
	if source is None:
		if par.mode != ParMode.CONSTANT or not par.val:
			return []
		target = str(par.val)
	elif source == comp or is_shared(source.path):
		return []
	else:
		target = source.path
		operator = next((m for m in masters if is_inside(comp.path, m.path)), top)
		if is_inside(target, operator.path) and source not in masters:      # the design of the operator
			return []
	active = comp.par.enablecloning.eval()
	comp.par.enablecloning = False
	par.mode = ParMode.CONSTANT
	par.val = ''
	if not active:
		return []
	return [finding('fixed', where, 'Was a clone of %s. It keeps its contents and stands alone now.'
	                % target.rsplit('/', 1)[-1])]


def _shorten_paths(operator, top, live_path):
	"""The family can be renamed or moved by its user, so paths into itself have to be relative."""
	for par in operator.pars():
		if par.mode != ParMode.CONSTANT or not par.isOP or par.isSequence:
			continue
		value = par.val.path if isinstance(par.val, OP) else str(par.val or '')
		if value.startswith('/') and is_inside(value, live_path):
			target = top.op(value[len(live_path) + 1:]) if value != live_path else top
			if target:
				par.val = operator.relativePath(target)

# endregion

# region What was packed

def check_export(top, masters, operators=None, name='', family=None):
	"""Rules for a packed package or operator after it was loaded again. family: the one
	inside `top`, None if it is `top`."""
	found, place = [], Place(top, operators, name)
	family = family or top
	home = os.path.normpath(project.folder).replace('\\', '/').lower()
	for operator in own_operators(top):
		where = place.Of(operator)
		if is_studio(operator):
			found.append(finding('error', where, 'The studio is in the release. Move it out of the family.'))
		for par in operator.pars():
			if par.isDefault or par.isPulse or par.isSequence or par.readOnly:
				continue
			if par.mode == ParMode.CONSTANT:
				text = str(par.val) if par.isString or par.isOP else ''
			else:
				text = par.expr if par.mode == ParMode.EXPRESSION else ''
			if DISK.search(text):
				found.append(finding('error', where, '%s is a path on this computer: %s. Make it relative to the project, or an expression.' % (par.name, text[:160])))
		if operator.isDAT and operator.isEditable:
			if home in operator.text.replace('\\', '/').lower():
				found.append(finding('warning', where, 'The text contains the folder of this project. Use project.folder or a relative path instead.'))
			if hasattr(operator.par, 'syncfile') and operator.par.syncfile.eval() and operator.par.file.mode == ParMode.CONSTANT \
					and operator.par.file.val:
				found.append(finding('error', where, 'Still reads the file %s. Turn off Sync to File on it, or let pre_release do that.' % operator.par.file.val))
		if operator.isCOMP:
			source = clone_source(operator) if operator.par.enablecloning.eval() else None
			if source in masters and source != operator:
				found.append(finding('error', where, 'Is still a clone of %s. Clear its Clone parameter.' % source.name))
	if any(family.op(registry) for registry in REGISTRIES) and not family.op('LICENSE'):
		found.append(finding('error', '', 'The family LICENSE is missing. Put the LICENSE DAT back into the family.'))
	for master in masters:
		manifest = master.op('FamManifest') if master.isCOMP else None
		for dat in manifest.findChildren(type=DAT, maxDepth=1) if manifest else ():
			try:
				json.loads(dat.text) if dat.text.strip() and dat.name in ('OpInfo', 'ParRetain', 'StateRetain', 'Shortcuts') else None
			except ValueError as e:
				found.append(finding('error', master.name, '%s is not valid JSON: %s. Repair it in its FamManifest.' % (dat.name, e)))
	return found

# endregion
