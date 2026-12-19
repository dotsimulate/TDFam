"""
Compares a placed operator (the copy) with its embedded master. Only reads.

Every difference is a plain dict:
	id       part:path:name, stays the same as long as the difference exists
	part     operator, wires, definition, parameter, text, flags, storage, manifest, help
	path     operator inside the copy, '' for the operator itself
	name     parameter, DAT or storage key, or ''
	master   what the master has, as text
	copy     what the copy has, as text
	keep     which side should win when the copy becomes the new master:
	         'copy'    the work: insides, definitions, extensions
	         'master'  starting values, retained content, manifest, help
	         'ask'     cannot be told apart from leftovers
	fixed    True if the other side cannot be chosen for this one alone
	warning  a reference that leaves the operator, or ''

Left out because they are no work of the developer: positions, comments, viewers,
read-only parameters, greyed out built-in ones (TouchDesigner derives them), children of
clones and replicators, text made by other operators.
"""

import difflib
import hashlib
import json
import re


NONE = '(none)'
MANIFEST, LICENSE = 'FamManifest', 'License'
# OpInfo keys the registry fills in on placed operators
FILLED_IN = ('fam_version', 'op_version', 'op_fam', 'op_type', 'op_name', 'op_label')
DEFINITION = ('label', 'page', 'style', 'order', 'default', 'defaultExpr', 'defaultBindExpr', 'defaultMode',
              'min', 'max', 'clampMin', 'clampMax', 'normMin', 'normMax', 'menuNames', 'menuLabels', 'menuSource',
              'readOnly', 'enable', 'enableExpr', 'startSection', 'password')
FLAGS = ('bypass', 'lock', 'display', 'render', 'allowCooking', 'cloneImmune')
SOURCE_SEQUENCES = ('ext', 'iop')
SHORTCUTS = ('opshortcut', 'parentshortcut')
# Which parameter page is open
IGNORED_PARS = ('pageindex',)
# Storage key: which master a copy was taken from
BASE = 'studio_base'
# Raise it when Fingerprint() changes. Marks with another number say nothing about changes
FINGERPRINT = 2
# Storage key on a copy that follows another one, see CopyLink
LINK = 'studio_link'
ABSOLUTE = re.compile(r"""\bop(?:ex)?\(\s*['"](/[^'"]*)['"]""")


def short(value):
	text = str(value)
	return text if len(text) <= 200 else text[:200] + '...'


class OperatorCompare:

	def __init__(self, master, copy, helpers, file_manifest=None):
		"""helpers: the RegistryHelpers module, which knows the retain rules."""
		self.master = master
		self.copy = copy
		self.helpers = helpers
		self.file_manifest = file_manifest
		self.differences = []
		self.notes = []
		# More paths an operator counts as its own, while a new master is being built
		self.aliases = {}
		# Describe also what belongs to the master and not to the work of a developer
		self.everything = False

	def Run(self):
		"""Return (differences, notes)."""
		self._read_retain_rules()
		self._compare_pair(self.master, self.copy, '')
		self._compare_children(self.master, self.copy, '')
		self._compare_manifest()
		return self.differences, self.notes

	def Fingerprint(self):
		"""
		Hash of everything in the master that a copy brings back when it is promoted: insides,
		definitions and extensions, without starting values, retained content, manifest and help.
		"""
		self._read_retain_rules()
		lines = []
		self._describe(self.master, '', lines)
		return hashlib.sha1('\n'.join(lines).encode('utf-8', 'replace')).hexdigest()

	def ReleaseFingerprint(self):
		"""
		Hash of everything users get, so also starting values, retained content, manifest and
		help. Versions are left out, because a release changes them itself, and annotations.
		"""
		self.everything = True
		self.retained_pars, self.retained_dats, self.retained_storage = {}, set(), set()
		lines = []
		self._describe(self.master, '', lines)
		manifest = self.master.op(MANIFEST) if self.master.isCOMP else None
		for dat in sorted(manifest.findChildren(type=DAT, maxDepth=1), key=lambda d: d.name) if manifest else ():
			values = self._manifest(self.master, dat.name) if not dat.isTable else None
			if isinstance(values, dict):
				values = {k: v for k, v in values.items() if dat.name != 'OpInfo' or not k.endswith('_version')}
			lines.append('manifest %s %s' % (dat.name, self._text(dat) if values is None else json.dumps(values, sort_keys=True)))
		return hashlib.sha1('\n'.join(lines).encode('utf-8', 'replace')).hexdigest()

	def _describe(self, operator, path, lines):
		if self.everything and operator.OPType == 'annotateCOMP':      # changes when it is saved and loaded
			return
		lines.append('operator %s %s' % (path, operator.OPType))
		for par in operator.pars():
			if par.isCustom and self._block(par) in (None, 0):
				lines.append('definition %s %s' % (par.name, [self._attribute(par, key) for key in DEFINITION]))
				if self.everything:
					lines.append('help %s' % (par.help or ''))
			if par.isPulse or par.isMomentary or par.readOnly or par.name in IGNORED_PARS or self._is_left_alone(par) \
					or (not par.isCustom and not par.enable):
				continue
			if (par.name == 'Version' and not path) if self.everything else self._value_owner(par, path) != 'copy':
				continue
			lines.append('parameter %s %s' % (par.name, self._stored(par, self.master)))
		if path:
			lines.append('wires %s' % self._wires(operator, self.master))
			lines.append('flags %s' % [getattr(operator, flag, None) for flag in FLAGS])
		if operator.isDAT and operator.isEditable and path not in self.retained_dats:
			lines.append(self._text(operator))
		if operator.isCOMP and operator.OPType != 'annotateCOMP' and (not path or not self._is_clone(operator)):
			children = self._children(self.master, path)
			for name in sorted(set(children) - self._replicated(children)):
				self._describe(children[name], '%s/%s' % (path, name) if path else name, lines)

	def _add(self, part, path, name, master, copy, keep, warning='', fixed=False):
		self.differences.append({'id': '%s:%s:%s' % (part, path, name), 'part': part, 'path': path, 'name': name,
		                         'master': short(master), 'copy': short(copy), 'keep': keep, 'warning': warning,
		                         'fixed': fixed or part in ('operator', 'wires', 'definition')})

# region Retain rules

	def _manifest(self, side, name):
		dat = side.op('%s/%s' % (MANIFEST, name))
		try:
			values = (json.loads(dat.text) or {}) if dat and dat.text.strip() else {}
			if side == self.master and self.file_manifest and isinstance(values, dict):
				# Match OpManager. A manifest inside the .tox wins over JSON defaults.
				defaults = self.file_manifest.get(name)
				if isinstance(defaults, dict):
					return {**defaults, **values}
			return values
		except ValueError:
			return None      # shown as a difference of the text

	def _read_retain_rules(self):
		"""What an update takes from the placed operator is what its user owns, not the developer."""
		rules = {}
		state = {}
		for side in (self.copy, self.master):      # the master wins, as in an update
			rules.update(self._manifest(side, 'ParRetain') or {})
			state.update(self._manifest(side, 'StateRetain') or {})
		self.retained_pars = {}
		for key in rules:
			if key in ('.', ''):
				continue
			for side in (self.copy, self.master):
				for child in side.ops(key):
					names = self.helpers.get_params_to_retain(key, 'update', rules, comp=child)
					self.retained_pars.setdefault(self._relative(child, side), set()).update(names)
		self.retained_dats, self.retained_storage = set(), set()
		for side in (self.copy, self.master):
			for path, entry in self.helpers.capture_state_retain(side, state, 'update').items():
				path = '' if path in ('.', '') else path
				for name in entry.get('dats', {}):
					self.retained_dats.add('%s/%s' % (path, name) if path else name)
				for name in list(entry.get('storage', {})) + list(entry.get('extensions', {})):
					self.retained_storage.add((path, name))

# endregion

# region Operators

	def _relative(self, target, side):
		"""Path of `target` seen from the operator, absolute if it is outside."""
		if target == side:
			return '.'
		prefix = side.path + '/'
		return target.path[len(prefix):] if target.path.startswith(prefix) else target.path

	def _same_place(self, text, side):
		"""Text with the absolute path of the operator itself taken out."""
		text = str(text)
		for path in [side.path] + self.aliases.get(side.path, []):
			text = re.sub(re.escape(path) + r'(?![\w])', '.', text)
		return text

	def _children(self, side, path):
		comp = side.op(path) if path else side
		found = {}
		for child in comp.findChildren(maxDepth=1, includeUtility=True):
			if not path and child.name in (MANIFEST, LICENSE):
				continue
			found[child.name] = child
		return found

	def _replicated(self, children):
		"""
		Names of the operators a replicator in this network makes. OP.replicator alone is not
		enough: a copy that has not cooked has lost it.
		"""
		names = {name for name, c in children.items() if c.replicator is not None}
		for replicator in [c for c in children.values() if c.OPType == 'replicatorCOMP']:
			template, prefix = replicator.par.master.eval(), replicator.par.opprefix.eval()
			if template is None or replicator.par.destination.eval() not in (None, replicator.parent()):
				continue
			table = replicator.par.template.eval()
			listed = {c.val for row in table.rows() for c in row} if table is not None and table.isTable else set()
			for name, child in children.items():
				rest = name[len(prefix):]
				if name.startswith(prefix) and child != template and child.OPType == template.OPType \
						and (rest.isdigit() or rest in listed):
					names.add(name)
		return names

	def _compare_children(self, master, copy, path):
		masters, copies = self._children(self.master, path), self._children(self.copy, path)
		replicated = self._replicated(masters) | self._replicated(copies)
		if replicated:
			self.notes.append('%s%s made by a replicator and not compared.' % (
				'In %s: ' % path if path else '', '%d operators are' % len(replicated) if len(replicated) > 1
				else '%s is' % next(iter(replicated))))
		for name in sorted((set(masters) | set(copies)) - replicated):
			child_path = '%s/%s' % (path, name) if path else name
			old, new = masters.get(name), copies.get(name)
			if old is None or new is None:
				warning = self._outside_references(new) if new else ''
				self._add('operator', child_path, '', old.OPType if old else NONE,
				          new.OPType if new else NONE, 'copy', warning)
				continue
			if old.OPType != new.OPType:
				self._add('operator', child_path, '', old.OPType, new.OPType, 'copy',
				          self._outside_references(new))
				continue
			self._compare_pair(old, new, child_path)
			if old.isCOMP and old.OPType != 'annotateCOMP' and not (self._is_clone(old) and self._is_clone(new)):
				self._compare_children(old, new, child_path)

	def _is_clone(self, comp):
		source = comp.par.clone.eval() if comp.par.enablecloning.eval() else None
		return source is not None and source != comp

	def _compare_pair(self, old, new, path):
		self._compare_parameters(old, new, path)
		self._compare_storage(old, new, path)
		if path:
			self._compare_flags(old, new, path)
			self._compare_wires(old, new, path)
		if new.isDAT:
			self._compare_text(old, new, path)
		elif new.lock and old.lock:
			self.notes.append('%s is locked. Its data was not compared.' % path)
		elif new.OPType == 'audiovstCHOP':
			self.notes.append('%s holds the state of a plugin, which cannot be compared.' % path)

	def _compare_flags(self, old, new, path):
		linked = self.copy.storage.get(LINK) or {}
		for flag in FLAGS:
			if flag == 'cloneImmune' and path in linked.get('immune', ()):
				continue
			before, after = getattr(old, flag, None), getattr(new, flag, None)
			if before != after:
				self._add('flags', path, flag, 'on' if before else 'off', 'on' if after else 'off', 'copy')

	def _compare_wires(self, old, new, path):
		before, after = self._wires(old, self.master), self._wires(new, self.copy)
		if before != after:
			self._add('wires', path, '', before or NONE, after or NONE, 'copy')

	def _wires(self, operator, side):
		found = []
		kinds = [('', operator.inputConnectors)]
		if operator.isCOMP:
			kinds.append(('top ', operator.inputCOMPConnectors))
		for kind, connectors in kinds:
			for connector in connectors:
				for source in connector.connections:
					found.append('%s%d from %s' % (kind, connector.index, self._relative(source.owner, side))
					             + (' output %d' % source.index if source.index else ''))
		return ', '.join(found)

# endregion

# region Content

	def _compare_text(self, old, new, path):
		if not new.isEditable or not old.isEditable:
			return
		before, after = self._text(old), self._text(new)
		if before == after:
			return
		keep = 'copy'
		if path in self.retained_dats:
			# Putting the master's table back would undo a change of its layout
			changed = new.isTable and old.isTable and old.numCols != new.numCols
			keep = 'ask' if changed else 'master'
		# The text of a linked DAT is in its file, a master that does not cook can be behind
		linked = bool(new.par.file.eval() and new.par.syncfile.eval()) if hasattr(new.par, 'syncfile') else False
		self._add('text', path, '', self._size(old, before), self._size(new, after), 'copy' if linked else keep,
		          self._absolute_paths(after, before), linked)
		self.differences[-1]['lines'] = self._changed_lines(before, after)

	def _text(self, dat):
		if dat.isTable:
			return '\n'.join('\t'.join(c.val for c in row) for row in dat.rows())
		return dat.text.replace('\r\n', '\n')

	def _size(self, dat, text):
		if dat.isTable:
			return '%d x %d cells' % (dat.numRows, dat.numCols)
		lines = len(text.splitlines())
		return '%d line%s' % (lines, '' if lines == 1 else 's')

	def _changed_lines(self, before, after):
		"""The first changed lines, as in a diff."""
		lines = [line for line in difflib.unified_diff(before.splitlines(), after.splitlines(), lineterm='', n=0)
		         if not line.startswith(('---', '+++', '@@'))]
		shown = [line[0] + '  ' + short(line[1:]) for line in lines[:20]]
		if len(lines) > 20:
			shown.append('%d more' % (len(lines) - 20))
		return shown

	def _compare_storage(self, old, new, path):
		for key in sorted((set(old.storage) | set(new.storage)) - {BASE, LINK}, key=str):
			before, after = old.storage.get(key, NONE), new.storage.get(key, NONE)
			before, after = (v.getRaw() if hasattr(v, 'getRaw') else v for v in (before, after))
			texts = self._same_place(before, self.master), self._same_place(after, self.copy)
			if texts[0] != texts[1]:
				self._add('storage', path, str(key), texts[0], texts[1],
				          'master' if (path, key) in self.retained_storage else 'ask')

# endregion

# region Parameters

	def _compare_parameters(self, old, new, path):
		olds, news = {p.name: p for p in old.pars()}, {p.name: p for p in new.pars()}
		resized = set() if path else self._compare_sequences(olds, news)
		for name in list(news) + [n for n in olds if n not in news]:
			before, after = olds.get(name), news.get(name)
			par = after if after is not None else before
			if par.isCustom and self._block(par) in (None, 0):
				self._compare_definition(before, after, path)
			# Loading a .tox from bytes turns off Enable External .tox even when it has no link.
			if (self.file_manifest is not None and not path and name == 'enableexternaltox'
					and not old.par.externaltox.eval() and not new.par.externaltox.eval()):
				continue
			if par.isPulse or par.isMomentary or name in IGNORED_PARS or self._sequence(par) in resized:
				continue
			if before is None or after is None:
				if par.isCustom and self._block(par) in (None, 0):
					if before is None and not self._is_at_default(after):
						self._add('parameter', path, name, NONE, self._stored(after, self.copy), 'ask', self._outside(after))
					continue
				if par.isDefault:
					continue
			elif (self._is_left_alone(before) and self._is_left_alone(after) and not par.isCustom) or (before.readOnly and after.readOnly):
				continue
			elif not par.isCustom and not before.enable and not after.enable:
				continue
			texts = [NONE if p is None else self._stored(p, side) for p, side in ((before, self.master), (after, self.copy))]
			if texts[0] != texts[1] and not self._same_target(before, after):
				keep = self._value_owner(par, path)
				fixed = NONE in texts if path else keep == 'copy'
				self._add('parameter', path, name, texts[0], texts[1], keep,
				          self._outside(after) if after is not None and keep != 'master' else '', fixed)

	def _sequence(self, par):
		"""Name of the sequence a parameter is in, or None."""
		sequence = getattr(par, 'sequence', None)
		return sequence.name if sequence is not None else None

	def _compare_sequences(self, olds, news):
		"""A custom sequence with more or fewer blocks is one difference, not one per parameter."""
		sizes = [{p.sequence.name: p.sequence.numBlocks for p in pars.values() if p.isCustom and self._sequence(p)}
		         for pars in (olds, news)]
		resized = {name for name in sizes[0] if name in sizes[1] and sizes[0][name] != sizes[1][name]}
		for name in sorted(resized):
			self._add('parameter', '', name, '%d blocks' % sizes[0][name], '%d blocks' % sizes[1][name], 'master')
		return resized

	def _value_owner(self, par, path):
		if path:
			return 'master' if par.name in self.retained_pars.get(path, ()) else 'copy'
		if par.name in SHORTCUTS:
			return 'ask'
		sequence = getattr(par, 'sequence', None)
		return 'copy' if sequence is not None and sequence.name in SOURCE_SEQUENCES else 'master'

	def _block(self, par):
		"""Index of the sequence block a parameter is in. Blocks share their definition."""
		block = getattr(par, 'sequenceBlock', None)
		return None if block is None else block.index

	def _same_target(self, before, after):
		"""True for a full and a relative path to the same operator inside."""
		if before is None or after is None or not after.isOP or after.isSequence \
				or before.mode != ParMode.CONSTANT or after.mode != ParMode.CONSTANT:
			return False
		targets = []
		for par, side in ((before, self.master), (after, self.copy)):
			target = par.eval()
			targets.append(self._same_place(target.path, side) if isinstance(target, OP) else '/')
		return targets[0] == targets[1] and targets[0].startswith('.')

	def _is_left_alone(self, par):
		"""isDefault, except for the blocks of built-in sequences, like the vectors of a GLSL TOP:
		TouchDesigner gives their defaults other values when the operator is copied."""
		return par.isDefault and (par.isCustom or self._block(par) is None)

	def _is_at_default(self, par):
		"""isDefault of a custom parameter, also right when the default is an expression."""
		if par.mode != par.defaultMode:
			return False
		if par.mode == ParMode.EXPRESSION:
			return par.expr == par.defaultExpr
		if par.mode == ParMode.BIND:
			return par.bindExpr == par.defaultBindExpr
		return self._plain(par.val) == self._plain(par.default)

	def _stored(self, par, side):
		"""What a parameter holds, not what it evaluates to."""
		if par.mode == ParMode.EXPRESSION:
			return 'expression ' + self._same_place(par.expr, side)
		if par.mode == ParMode.BIND:
			return 'bind ' + self._same_place(par.bindExpr, side)
		if par.mode == ParMode.EXPORT:
			return 'export from ' + (self._relative(par.exportOP, side) if par.exportOP else 'nothing')
		if isinstance(par.val, OP):
			return self._relative(par.val, side)
		return self._same_place(self._plain(par.val), side) or "''"

	def _plain(self, value):
		if isinstance(value, float):
			return '%.6g' % value
		return str(value)

	def _compare_definition(self, before, after, path):
		par = after if after is not None else before
		if before is None or after is None:
			self._add('definition', path, par.name, before.style if before is not None else NONE,
			          after.style if after is not None else NONE, 'copy')
			return
		changed = [(key, self._attribute(before, key), self._attribute(after, key)) for key in DEFINITION]
		changed = [c for c in changed if c[1] != c[2]]
		if changed:
			self._add('definition', path, par.name, ', '.join('%s %s' % (k, v or "''") for k, v, _ in changed),
			          ', '.join('%s %s' % (k, v or "''") for k, _, v in changed), 'copy')
		if (before.help or '') != (after.help or ''):
			self._add('help', path, par.name, before.help or NONE, after.help or NONE, 'copy' if path else 'master', fixed=bool(path))

	def _attribute(self, par, key):
		if key in ('menuNames', 'menuLabels') and (not par.isMenu or par.menuSource):
			return ''
		if key in ('min', 'max', 'clampMin', 'clampMax', 'normMin', 'normMax') and not par.isNumber:
			return ''
		if key == 'enable' and par.enableExpr:
			return ''
		value = getattr(par, key, None)
		if key == 'page':
			value = value.name if value is not None else ''
		return '' if value is None else self._plain(value)

# endregion

# region References

	def _outside(self, par):
		"""Operators outside the copy that a parameter refers to."""
		found = []
		if par.isOP and not par.isSequence:
			try:
				targets = par.evalOPs()
			except Exception:      # a broken reference has no target
				targets = []
			found = [t.path for t in targets if t is not None and self._is_outside(t.path)]
		if par.mode == ParMode.EXPRESSION:
			found += [p for p in ABSOLUTE.findall(par.expr) if self._is_outside(p)]
		return self._warn(found)

	def _absolute_paths(self, text, known=''):
		return self._warn([p for p in ABSOLUTE.findall(text) if self._is_outside(p) and p not in known])

	def _is_outside(self, path):
		return path != self.copy.path and not path.startswith((self.copy.path + '/', '/sys/'))

	def _warn(self, paths):
		return 'Uses %s' % ', '.join(sorted(set(paths))) if paths else ''

	def _outside_references(self, added):
		"""The same for a new operator and everything in it."""
		found = set()
		for operator in [added] + (added.findChildren() if added.isCOMP else []):
			for par in operator.pars():
				if not par.isDefault:
					found.add(self._outside(par))
			if operator.isDAT and operator.isEditable:
				found.add(self._absolute_paths(operator.text))
		return ', '.join(sorted(found - {''})).replace(', Uses ', ', ')

# endregion

# region Manifest

	def _compare_manifest(self):
		names = {d.name for side in (self.master, self.copy) if side.op(MANIFEST)
		         for d in side.op(MANIFEST).findChildren(type=DAT, maxDepth=1) if not d.name.endswith('_example')}
		if self.file_manifest:
			names.update(key for key in ('OpInfo', 'Shortcuts', 'StateRetain', 'ParRetain') if key in self.file_manifest)
		for name in sorted(names):
			before, after = self._manifest(self.master, name), self._manifest(self.copy, name)
			if not isinstance(before, dict) or not isinstance(after, dict):
				if before != after:
					self._add('manifest', '', name, 'invalid' if before is None else 'valid',
					          'invalid' if after is None else 'valid', 'master', fixed=True)
				continue
			for key in sorted(set(before) | set(after)):
				if name == 'OpInfo' and key in FILLED_IN and (key not in before or key.endswith('_version')):
					continue
				if before.get(key) != after.get(key):
					self._add('manifest', '', '%s %s' % (name, key), json.dumps(before[key]) if key in before else NONE,
					          json.dumps(after[key]) if key in after else NONE, 'master')

# endregion
