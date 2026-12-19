"""
Brings a placed operator (the copy) back into the family as its new master.

The copy gives its insides, definitions and extensions. The master keeps its starting
values, retained content, manifest and help. Single differences can be decided the other
way. No version is raised, a release does that.

The new master is built beside the old one and compared with both sides before anything is
replaced. The old one is kept, so RestorePrevious() can bring it back.
"""

import contextlib
import copy as copying
import fnmatch
import hashlib
import json
import os
import re


TEMPORARY = 'studio_new_master'
KEPT = 'studio_kept'      # storage key on a kept master: what it needs to become a master again
OPSHORTCUT = 'parameter::opshortcut'
ROOT_FLAGS = ('allowCooking', 'bypass', 'viewer', 'display', 'render', 'cloneImmune', 'color',
              'nodeWidth', 'nodeHeight', 'nodeX', 'nodeY', 'comment')
EMBODY_TAGS = ('tox', 'tdxn', 'tdn')


def is_type_name(name):
	"""Lowercase letters, numbers and _, starting with a letter and not ending with a number."""
	return bool(re.fullmatch(r'[a-z][a-z0-9_]*', name)) and tdu.base(name) == name


def set_default(par):
	if par.defaultMode == ParMode.EXPRESSION:
		par.expr = par.defaultExpr
	elif par.defaultMode == ParMode.BIND:
		par.bindExpr = par.defaultBindExpr
	else:
		par.val = par.default
	par.mode = par.defaultMode


class OperatorPromote:

	def __init__(self, store, shelf):
		"""shelf: a function that returns the COMP for kept masters. It creates it if called with True."""
		self.store = store
		self.compare = store.compare
		self.refused = store.refused
		self.shelf = shelf

	def MarkBase(self, copy, master):
		"""Remember on a copy which state of the master it was taken from."""
		copy.store(self.compare.BASE, {'fingerprint': self.store.Fingerprint(master), 'build': app.build,
		                               'format': self.compare.FINGERPRINT})

	def _copy_into(self, network, comp, name):
		"""A copy without wires. TouchDesigner connects a copy to operators with the same names as before."""
		new = network.copy(comp, name=name)
		self.store.operator_file.unwire(new)
		return new

# region Promote

	def _check_master(self, master):
		if master.par.externaltox.eval() and master.par.enableexternaltox.eval():
			raise self.refused('The master of %s is loaded from %s. Its file would bring the old version back. '
			                   'Turn off Enable External .tox on %s first.'
			                   % (master.name, master.par.externaltox.eval(), master.path))
		if set(master.tags) & set(EMBODY_TAGS):
			raise self.refused('The master of %s is externalized by Embody. That is not supported yet. '
			                   'Remove its externalization in Embody first.' % master.name)
		self._check_clone(master)
		if any(c.connections for c in master.inputConnectors + master.outputConnectors):
			raise self.refused('The master of %s is wired, and a master has to stand alone.' % master.name,
			                   {'type': 'unwire', 'path': master.path, 'label': 'Remove its wires'})

	def _check_clone(self, comp):
		if comp.par.enablecloning.eval() and comp.par.clone.eval() not in (None, comp):
			raise self.refused('%s is a clone of %s, so its insides are not its own. Clear its Clone parameter first.'
			                   % (comp.path, comp.par.clone.eval().path))

	def Promote(self, master, copy, differences, take, leave):
		"""
		Replace `master` with a new one made from `copy`. take and leave are ids of
		differences to decide against their `keep`. Returns notes.
		"""
		self._check_master(master)
		new, notes, shortcut = self.Build(master, copy, differences, take, leave)
		try:
			self._keep(master)
		except Exception:
			new.destroy()
			raise
		self._replace(master, new, shortcut)
		self.MarkBase(copy, new)
		return notes + self.Linked(new)

	def Build(self, master, copy, differences, take, leave, in_file=False):
		"""
		Make the new master beside `master`, which stays. in_file: `master` was loaded from a
		.tox and the new one is saved as such. Returns (new master, notes, its opshortcut),
		which is not set yet, because the old master or the copy still has it.
		"""
		self._check_clone(copy)
		if self.compare.LINK in copy.storage:
			op_type = self.store.TypeOfCopy(copy)
			raise self.refused('%s followed a live copy that is gone. Unlink the copies first.' % copy.path,
			                   {'type': 'unlink', 'name': op_type, 'id': self.store.RowOf(op_type), 'label': 'Unlink the copies'})
		known = {d['id']: d for d in differences}
		for wanted in list(take) + list(leave):
			if wanted not in known:
				raise self.refused('There is no difference %s.' % wanted)
			if known[wanted]['fixed']:
				raise self.refused('%s cannot be decided on its own.' % wanted)
		taken = {key for key, d in known.items() if key in take or (d['keep'] == 'copy' and key not in leave)}
		if not taken:
			raise self.refused('Nothing in %s would change the %s.' % (copy.path, 'file' if in_file else 'master'))
		shortcut = (copy if OPSHORTCUT in taken else master).par.opshortcut.eval()
		new = self._copy_into(master.parent(), copy, TEMPORARY)
		try:
			notes = self._build(new, master, copy, known, taken, in_file)
			self._verify(new, master, copy, known, taken, notes)
		except Exception:
			new.destroy()
			raise
		return new, list(notes.values()), shortcut

	def _build(self, new, master, copy, known, taken, in_file):
		"""Turn a plain copy into the new master. Returns {difference id: note} for what did not work."""
		# The old master holds it until it is gone
		new.par.opshortcut = ''
		self._remove_replicants(new, master, copy, '')
		self._move_own_paths(new, copy, master)
		self._restore_manifest(new, master, known, taken, in_file)
		if new.op(self.compare.LICENSE) and not master.op(self.compare.LICENSE):
			new.op(self.compare.LICENSE).destroy()
		for key, difference in known.items():
			if key not in taken and difference['path']:
				self._keep_from_master(difference, new, master)
		return self._restore_root(new, master, known, taken)

	def _keep_from_master(self, difference, new, master):
		part, path, name = difference['part'], difference['path'], difference['name']
		target, source = new.op(path), master.op(path)
		if part == 'parameter':
			self._copy_par(target.par[name], source.par[name], new, master)
		elif part == 'flags':
			setattr(target, name, getattr(source, name))
		elif part == 'text':
			if source.isTable and target.isTable:
				target.clear()
				for row in source.rows():
					target.appendRow([c.val for c in row])
			else:
				target.text = source.text
		elif part == 'storage':
			self._restore_storage(target, source, name)

	def _copy_par(self, target, source, new, master):
		"""Give a parameter the value, expression or bind of the one in the master."""
		if source.mode == ParMode.EXPRESSION:
			target.expr = source.expr
			target.mode = ParMode.EXPRESSION
		elif source.mode == ParMode.BIND:
			target.bindExpr = source.bindExpr
			target.mode = ParMode.BIND
		elif source.mode == ParMode.CONSTANT:
			value = source.val
			if isinstance(value, OP):
				if value == master:
					value = new
				elif value.path.startswith(master.path + '/'):
					value = new.op(value.path[len(master.path) + 1:])
			target.val = value

	def _restore_storage(self, target, source, name):
		for key in [k for k in target.storage if str(k) == name]:
			del target.storage[key]
		for key in [k for k in source.storage if str(k) == name]:
			value = source.storage[key]
			value = value.getRaw() if hasattr(value, 'getRaw') else value
			try:
				value = copying.deepcopy(value)
			except Exception:      # holds an operator
				pass
			target.store(key, value)

	def _restore_root(self, new, master, known, taken):
		"""Starting values, help, storage, flags and tags of the operator itself."""
		notes = {}
		compare = self._comparer(master, new, master)
		taken_pars = {known[key]['name'] for key in taken if known[key]['part'] == 'parameter' and not known[key]['path']}
		sizes = {p.sequence.name: p.sequence.numBlocks for p in master.customPars if compare._sequence(p)}
		for sequence in {p.sequence.name: p.sequence for p in new.customPars if compare._sequence(p)}.values():
			if sequence.name in sizes and sequence.name not in taken_pars and sequence.numBlocks != sizes[sequence.name]:
				sequence.numBlocks = sizes[sequence.name]
		for par in new.pars():
			if par.isPulse or par.isMomentary or par.isSequence or par.name == 'opshortcut' \
					or {par.name, compare._sequence(par)} & (taken_pars | set(self.compare.SOURCE_SEQUENCES)):
				continue
			source = master.par[par.name]
			try:
				if source is None:
					if not compare._is_at_default(par):
						set_default(par)
					continue
				wanted = compare._stored(source, master)
				if wanted != compare._stored(par, new):
					self._copy_par(par, source, new, master)
			except Exception as e:
				notes['parameter::' + par.name] = '%s could not keep its value: %s.' % (par.name, e)
				continue
			if wanted != compare._stored(par, new):
				notes['parameter::' + par.name] = '%s was %s in the master and is now %s.' % (
					par.name, wanted, compare._stored(par, new))
		for key, difference in known.items():
			if key in taken or difference['path']:
				continue
			if difference['part'] == 'help':
				new.par[difference['name']].help = master.par[difference['name']].help
			elif difference['part'] == 'storage':
				self._restore_storage(new, master, difference['name'])
		new.storage.pop(self.compare.BASE, None)
		for flag in ROOT_FLAGS:
			if hasattr(master, flag):
				setattr(new, flag, getattr(master, flag))
		self._set_tags(new, master.tags)
		return notes

	def _set_tags(self, target, tags):
		for tag in list(target.tags):
			target.tags.remove(tag)
		for tag in tags:
			target.tags.add(tag)

	def _restore_manifest(self, new, master, known, taken, in_file):
		name = self.compare.MANIFEST
		source, worked_on = master.op(name), new.op(name)
		if source is None and not in_file:
			return
		entries = []
		for key in taken:
			if known[key]['part'] == 'manifest':
				dat_name, entry = known[key]['name'].split(' ', 1)
				dat = worked_on.op(dat_name)
				entries.append((dat_name, entry, json.loads(dat.text or '{}') if dat else {}))
		if source is not None:
			worked_on.destroy()
			manifest = new.copy(source, name=name)
			manifest.nodeX, manifest.nodeY = source.nodeX, source.nodeY
		elif entries:
			manifest = worked_on
			self._set_tags(manifest, [])
			for dat in manifest.findChildren(type=DAT, maxDepth=1):
				dat.text = '{}'
		else:      # it has its manifest from placing it, the file has it in a JSON or nowhere
			worked_on.destroy()
		for dat_name, entry, values in entries:
			dat = manifest.op(dat_name) or manifest.create(textDAT, dat_name)
			data = json.loads(dat.text or '{}')
			if entry in values:
				data[entry] = values[entry]
			else:
				data.pop(entry, None)
			dat.text = json.dumps(data, indent=4)

	def _remove_replicants(self, new, master, copy, path):
		"""Remove what a replicator made during the session, beyond what the master has."""
		compare = self._comparer(master, copy)
		copies, masters = compare._children(copy, path), compare._children(master, path)
		replicated = compare._replicated(copies)
		if any(c.OPType == 'replicatorCOMP' for c in masters.values()):
			for name in replicated - set(masters):
				new.op('%s/%s' % (path, name) if path else name).destroy()
		for name in (set(copies) & set(masters)) - replicated:
			if copies[name].isCOMP and masters[name].isCOMP and copies[name].OPType != 'annotateCOMP' \
					and not compare._is_clone(copies[name]):
				self._remove_replicants(new, master, copy, '%s/%s' % (path, name) if path else name)

	def _move_own_paths(self, new, copy, master):
		"""Absolute paths to the copy itself would keep pointing into the open network."""
		own = re.compile(re.escape(copy.path) + r'(?![\w])')
		for operator in [new] + new.findChildren():
			for par in operator.pars():
				if par.isPulse or par.isMomentary or par.isSequence:
					continue
				if par.mode == ParMode.EXPRESSION:
					if own.search(par.expr):
						par.expr = own.sub(master.path, par.expr)
				elif par.mode == ParMode.BIND:
					if own.search(par.bindExpr):
						par.bindExpr = own.sub(master.path, par.bindExpr)
				elif isinstance(par.val, str) and par.val.startswith('/') and own.search(par.val):
					par.val = own.sub(master.path, par.val)

	def _comparer(self, old, side, master=None):
		compare = self.compare.OperatorCompare(old, side, self.store.helpers)
		if master is not None:
			compare.aliases = {(old if old != master else side).path: [master.path]}
		return compare

	def _verify(self, new, master, copy, known, taken, notes):
		"""What was taken must be as in the copy, everything else as in the master."""
		excused = set(notes) | {OPSHORTCUT}
		for old, side, allowed in ((master, new, taken), (new, copy, set(known) - taken)):
			found = self._comparer(old, side, master).Run()[0]
			wrong = [d['id'] for d in found if d['id'] not in allowed | excused]
			if wrong:
				raise self.refused('The result did not come out as expected, so nothing was replaced. '
				                   'Different: %s' % ', '.join(wrong[:8]))

	def Linked(self, new):
		linked = [c for c in new.findChildren(type=COMP) if c.par.externaltox.eval() and c.par.enableexternaltox.eval()]
		return ['%s is loaded from %s. Save that file too if you changed it.' % (
			c.path[len(new.path) + 1:], c.par.externaltox.eval()) for c in linked[:5]]

# endregion

# region Kept masters

	def _slot(self, op_type):
		return tdu.validName('%s_%s' % (self.store.name, op_type))

	def HasPrevious(self, op_type):
		shelf = self.shelf(False)
		return shelf is not None and shelf.op(self._slot(op_type)) is not None

	def Previous(self, op_type):
		"""The kept master, as a list of things to use in a `with`."""
		return [contextlib.nullcontext(self.shelf(False).op(self._slot(op_type)))] if self.HasPrevious(op_type) else []

	def _keep(self, master):
		"""Put a copy of a master on the shelf, without the tags and shortcut that make it findable."""
		shelf = self.shelf(True)
		slot = self._slot(self.store._type_of(master))
		kept = self._copy_into(shelf, master, slot + '_new')
		manifest = kept.op(self.compare.MANIFEST)
		kept.store(KEPT, {'tags': list(master.tags), 'manifest': list(manifest.tags) if manifest else [],
		                  'opshortcut': master.par.opshortcut.eval()})
		kept.par.opshortcut = ''
		self._set_tags(kept, [])
		if manifest:
			self._set_tags(manifest, [])
		if shelf.op(slot):
			shelf.op(slot).destroy()
		kept.name = slot
		for index, child in enumerate(sorted(shelf.children, key=lambda c: c.name)):
			child.nodeX, child.nodeY = index % 8 * 200, -(index // 8) * 200

	def _replace(self, master, new, shortcut):
		name = master.name
		master.destroy()
		new.name = name
		new.par.opshortcut = shortcut
		self.store.RefreshFamily()

	def RestorePrevious(self, op_type):
		"""Swap the master with the kept one. Doing it twice changes nothing."""
		if not self.HasPrevious(op_type):
			raise self.refused('No previous master of %s is kept.' % op_type)
		master = self.store.MasterOfType(op_type)
		self._check_master(master)
		new = self._copy_into(master.parent(), self.shelf(False).op(self._slot(op_type)), TEMPORARY)
		try:
			state = new.storage.pop(KEPT)
			self._set_tags(new, state['tags'])
			if new.op(self.compare.MANIFEST):
				self._set_tags(new.op(self.compare.MANIFEST), state['manifest'])
			new.nodeX, new.nodeY = master.nodeX, master.nodeY
			self._keep(master)
		except Exception:
			new.destroy()
			raise
		self._replace(master, new, state['opshortcut'])

# endregion

# region New operators

	def CheckNew(self, comp, origin=None):
		"""Raise if a COMP cannot become a new operator. Returns a type name to suggest."""
		if comp is None or not comp.isCOMP:
			raise self.refused('Select a COMP in the network editor first.')
		folder = self.store.ext.Properties.get('operators_folder')
		if self.store.ext.operators_comp is None and not (folder and os.path.isdir(os.path.join(project.folder, folder))):
			raise self.refused('Set a valid operator folder or create a masters COMP on %s first.' % self.store.family.path)
		foreign_master = origin is not None and comp in origin._masters()
		if origin is not None and (origin.family == self.store.family or self.compare.LINK in comp.storage):
			raise self.refused('Adopt an independent operator from a different family.')
		for owner in self.store.layout.protected():
			if self.store.layout.contains(owner, comp) and not foreign_master:
				raise self.refused('%s is part of a family. Choose a COMP in your own network.' % comp.path)
			if self.store.layout.contains(comp, owner):
				raise self.refused('%s contains the family COMP %s.' % (comp.path, owner.path))
		adopted = self.Adoptable(comp, origin) if comp.op(self.compare.MANIFEST) else None
		if origin is not None and adopted is None:
			raise self.refused('The original family or manifest changed, or this is a stub. Drop the full operator again.')
		if comp.op(self.compare.MANIFEST) and adopted is None:
			raise self.refused('%s is already a placed operator. Drop it on the studio to compare it with its master.' % comp.path)
		self._check_clone(comp)
		if adopted and is_type_name(adopted['type']):
			return adopted['type']
		return re.sub(r'[^a-z0-9_]', '_', tdu.base(comp.name).lower()).strip('_') or 'operator'

	def Adoptable(self, comp, origin=None):
		"""
		For an explicitly selected foreign operator or a placed copy that is no longer in this family (removed, or its file
		gone): what of its FamManifest still applies, as {'type', 'OpInfo', 'ParRetain', 'Shortcuts',
		'StateRetain', 'dropped'}. Retain rules for operators that are not inside it any more and
		shortcuts to parameters it does not have are left out and named in 'dropped'. None for any
		other COMP.
		"""
		manifest = comp.op(self.compare.MANIFEST) if comp is not None and comp.isCOMP else None
		if manifest is None or '<FAM:%s>' % (origin or self.store).name not in manifest.tags or '<STUB>' in manifest.tags:
			return None
		read = {}
		for name in ('OpInfo', 'ParRetain', 'Shortcuts', 'StateRetain'):
			dat = manifest.op(name)
			try:
				value = json.loads(dat.text) if dat is not None and dat.text.strip() else {}
			except ValueError:
				raise self.refused('Check the JSON in %s/%s before adopting it.' % (manifest.path, name))
			if not isinstance(value, dict):
				raise self.refused('%s/%s must hold a JSON object.' % (manifest.path, name))
			read[name] = value
		op_type = str(read['OpInfo'].get('op_type') or self.store._type_of(comp))
		if origin is None and (self._taken(op_type) or self._taken(op_type.lower())):
			return None
		inside = [c.path[len(comp.path) + 1:] for c in comp.findChildren() if c != manifest
		          and not c.path.startswith(manifest.path + '/')]
		dropped = []
		for key in list(read['ParRetain']):
			if key != '.' and not any(fnmatch.fnmatchcase(path, key) for path in inside):
				dropped.append('the retain rule for %s, nothing inside matches it' % key)
				del read['ParRetain'][key]
		for keys, target in list(read['Shortcuts'].items()):
			if isinstance(target, dict) and target.get('callback'):
				continue
			if comp.par[str(target)] is None:
				dropped.append('the shortcut %s, %s has no parameter %s' % (keys, comp.name, target))
				del read['Shortcuts'][keys]
		for key in ('fam_version', 'op_fam'):      # always the family's own
			read['OpInfo'].pop(key, None)
		return dict(read, type=op_type, dropped=dropped)

	def Origin(self, origin, comp):
		key = [origin.family.id, origin.name, self.store.family.id, self.store.name, self._signature(comp)]
		return dict(name=origin.name, family=origin.family.path,
		            stamp=hashlib.sha256(json.dumps(key, sort_keys=True, default=str).encode()).hexdigest())

	def _adopt_manifest(self, new, adopted, op_type):
		"""Writes what Adoptable kept into the copied FamManifest of the new master, as `op_type`."""
		info = dict(adopted['OpInfo'])
		old = adopted['type']
		if op_type != old:
			if info.get('op_name') in (None, old):
				info.pop('op_name', None)
			if info.get('op_label') == ' '.join(w.capitalize() for w in old.split('_')):
				info.pop('op_label', None)      # the label made from the old type
		info['op_type'] = op_type
		info.setdefault('op_name', op_type)
		manifest = new.op(self.compare.MANIFEST)
		for name in ('OpInfo', 'ParRetain', 'Shortcuts', 'StateRetain'):
			dat = manifest.op(name)
			if dat is not None:
				dat.text = json.dumps(info if name == 'OpInfo' else adopted[name], indent=4)

	def _help_answers(self, comp, helps):
		"""[(parameter, its help now, the new help)] for {parameter: text}. Raises for a parameter that is gone."""
		pars = {p.tupletName: p for p in self.store._documented_pars(comp)}
		gone = [name for name in helps if name not in pars]
		if gone:
			raise self.refused('%s has no parameter %s any more.' % (comp.path, ', '.join(gone)))
		return [(pars[name], pars[name].help or '', str(text).strip()) for name, text in helps.items()]

	def _write_answers(self, new, info, answers):
		"""Puts the answers into the manifest of the new master. Returns what _validate_manifest would now."""
		op_info, rules = self.store.WithAnswers(new, info[0], info[1], answers)
		manifest = new.op(self.compare.MANIFEST)
		manifest.op('OpInfo').text = json.dumps(op_info, indent=4)
		manifest.op('ParRetain').text = json.dumps(rules, indent=4)
		return (op_info, rules) + tuple(info[2:])

	def _taken(self, op_type):
		masters = self.store.ext.operators_comp
		return op_type in self.store.Types() or bool(masters and masters.op(op_type))

	def _signature(self, comp):
		manifest = comp.op(self.compare.MANIFEST)
		dats = [(c.name, c.text) for c in manifest.children if c.isDAT] if manifest else []
		version = comp.par['Version']
		return [comp.id, comp.path, self._comparer(comp, comp).ReleaseFingerprint(), dats,
		        str(version.eval()) if version is not None else '', sorted(comp.tags), comp.par.opshortcut.eval(),
		        comp.par.externaltox.eval(), sorted(manifest.tags) if manifest else []]

	def Replacement(self, comp, op_type):
		"""Identify both sides of an overwrite. This review never mutates the selected COMP."""
		if not is_type_name(op_type) or not self._taken(op_type):
			raise self.refused('That operator no longer exists. Check the family and type again.')
		if self.compare.LINK in comp.storage:
			raise self.refused('Unlink the live copy before using it as a new master.')
		kind, target = self.store.SourceOf(op_type)
		if kind == 'file':
			path = target.path
			digest = hashlib.sha256(self.store.operator_file.read_bytes(path)).hexdigest()
			manifest = self.store._folder_target(self.store._existing_entry('folder:' + op_type))
			current = [path, digest, manifest.path, manifest.key, manifest.load()]
			warning = target.Describe()['warning']
			previous = target.HasPrevious()
		else:
			self._check_master(target)
			if target == comp or self.store.layout.contains(comp, target) or self.store.layout.contains(target, comp):
				raise self.refused('Choose a separate COMP for the replacement.')
			path, current = target.path, self._signature(target)
			warning, previous = '', self.HasPrevious(self.store._type_of(target))
		if self.store.layout.contains(comp, self.store.family):
			raise self.refused('A family cannot be its own operator.')
		outside = self._comparer(comp, comp)._outside_references(comp)
		key = [self.store.family.id, self.store.name, op_type, self._signature(comp), kind, current]
		stamp = hashlib.sha256(json.dumps(key, sort_keys=True, default=str).encode()).hexdigest()
		return dict(name=op_type, path=comp.path, family=self.store.family.path, target=path,
		            file=kind == 'file', previous=previous, warning=warning, outside=outside or '', stamp=stamp)

	def _replacement(self, master, comp):
		"""Take content and starting values, keep the destination's identity and entire FamManifest."""
		new = self._copy_into(master.parent(), comp, TEMPORARY)
		try:
			new.par.opshortcut = ''
			new.par.externaltox = ''
			new.par.enableexternaltox = 0
			new.storage.pop(self.compare.BASE, None)
			self._set_tags(new, master.tags)
			for flag in ROOT_FLAGS:
				if hasattr(master, flag) and hasattr(new, flag):
					setattr(new, flag, getattr(master, flag))
			self._move_own_paths(new, comp, master)
			old = new.op(self.compare.MANIFEST)
			if old:
				old.destroy()
			metadata = master.op(self.compare.MANIFEST)
			if metadata:
				dat = new.copy(metadata, name=self.compare.MANIFEST)
				dat.nodeX, dat.nodeY = metadata.nodeX, metadata.nodeY
				tiles = [c for c in new.children if c != dat]
				if any(c.nodeX < dat.nodeX + dat.nodeWidth and dat.nodeX < c.nodeX + c.nodeWidth
				       and c.nodeY < dat.nodeY + dat.nodeHeight and dat.nodeY < c.nodeY + c.nodeHeight for c in tiles):
					dat.nodeX = (max(c.nodeX + c.nodeWidth for c in tiles) // 200 + 1) * 200
			return new
		except Exception:
			new.destroy()
			raise

	def Overwrite(self, comp, op_type, expected):
		"""An explicit replacement has a separate entry point. AddOperator can never overwrite."""
		plan = self.Replacement(comp, op_type)
		if not expected or expected != plan['stamp']:
			raise self.refused('The incoming COMP or master changed. Review the overwrite again.')
		kind, master = self.store.SourceOf(op_type)
		if kind == 'file':
			master.Overwrite(self, comp, plan)
		else:
			new = self._replacement(master, comp)
			try:
				self._keep(master)
			except Exception:
				new.destroy()
				raise
			self._replace(master, new, master.par.opshortcut.eval())
		return plan

	def AddOperator(self, comp, op_type, as_file=False, answers=None, origin=None):
		"""
		Make a COMP the master of a new operator: embedded in the family, or with as_file a .tox
		in the folder of the family. Its values become the starting values, and the COMP stays
		where it is as a placed copy. answers: what OperatorStore.WithAnswers takes, and 'help',
		{parameter: text}. With origin, only the new master is changed. Returns notes.
		"""
		self.CheckNew(comp, origin)
		adopted = self.Adoptable(comp, origin)
		answers = answers or {}
		masters, family, registry = self.store.ext.operators_comp, self.store.family, self.store.registry
		if not as_file and masters is None:
			raise self.refused('Choose a file in the operator folder or create a masters COMP on %s.' % family.path)
		if not is_type_name(op_type):
			valid = re.sub(r'[^a-z0-9_]', '_', op_type.lower()).strip('_').rstrip('0123456789_')
			fix = {'name': valid, 'label': 'Use %s' % valid} if is_type_name(valid) and not self._taken(valid) else None
			raise self.refused('Use lowercase letters, numbers and _ for the type. Start with a letter and do not end with a number.', fix)
		if self._taken(op_type):
			free = next((op_type + '_' + c for c in 'abcdefgh' if not self._taken(op_type + '_' + c)), '')
			raise self.refused('%s already has an operator %s. Choose another type name.' % (self.store.name, op_type),
			                   {'name': free, 'label': 'Use %s' % free} if free else None)
		# Refuses a wrong answer before anything is written
		self.store.WithAnswers(comp, {}, adopted['ParRetain'] if adopted else {}, answers)
		helps = self._help_answers(comp, answers.get('help') or {})
		outside = self._comparer(comp, comp)._outside_references(comp)
		notes = [outside + ', which is outside of it.'] if outside else []
		if adopted:
			notes += ['Its earlier FamManifest is kept, without %s.' % '; '.join(adopted['dropped'])] if adopted['dropped'] else []
		tiles = masters.findChildren(maxDepth=1) if not as_file else []
		holder = None
		if as_file:
			holder = op('/sys/quiet').create(baseCOMP, 'studio_new')
			holder.allowCooking = False
		new = placed = None
		earlier = comp.op(self.compare.MANIFEST) if adopted and origin is None else None
		try:
			new = self._copy_into(holder or masters, comp, op_type)
			new.storage.pop(self.compare.BASE, None)
			for par, _, text in helps:
				new.par[par.name].help = text
				if origin is None:
					par.help = text
			if adopted:
				self._adopt_manifest(new, adopted, op_type)
			if earlier:
				earlier.name = self.compare.MANIFEST + '_earlier'      # the copy gets the new one
			for name in ('opshortcut', 'externaltox'):
				if new.par[name].eval():
					notes.append('The new operator has no %s, this COMP has %s.' % (name, new.par[name].eval()))
					new.par[name] = ''
			self._move_own_paths(new, comp, new)
			self._set_tags(new, [])
			new.allowCooking, new.bypass = True, False
			if not as_file:
				new.nodeX = min([c.nodeX for c in tiles], default=0)
				new.nodeY = (min([c.nodeY for c in tiles], default=200) - new.nodeHeight - 60) // 200 * 200
			info = registry.OpManager._validate_manifest(family, new, display_name=op_type)
			if answers:
				info = self._write_answers(new, info, answers)
			registry.OpManager._tag_op(family, new, info[0])
			registry.OpManager._clean_manifest_examples(new.op(self.compare.MANIFEST))
			registry.CallHook(self.store.name, '_DeployManifest', new, *info)
			if origin is None:
				# A foreign master or placed copy must stay with its original family.
				right = max([c.nodeX + c.nodeWidth for c in comp.children], default=-200)
				placed = comp.copy(new.op(self.compare.MANIFEST), name=self.compare.MANIFEST)
				placed.nodeX, placed.nodeY = (right // 200 + 2) * 200, 0
			if as_file:
				# A file has its metadata in the JSON beside it, placing it adds the FamManifest
				state = new.op(self.compare.MANIFEST + '/StateRetain')
				retained = json.loads(state.text or '{}') if state is not None else {}
				new.op(self.compare.MANIFEST).destroy()
				manifest = {'OpInfo': info[0]}
				if retained:
					manifest['StateRetain'] = retained
				manifest.update({key: value for key, value in (('ParRetain', info[1]), ('Shortcuts', info[2])) if value})
				self.store.operator_file.add_file(self.store, new, manifest)
			if origin is None:
				self.MarkBase(comp, new)
			if earlier:
				earlier.destroy()
		except Exception:
			if not as_file and new is not None:
				new.destroy()
			if placed:
				placed.destroy()
			if earlier and earlier.valid:
				earlier.name = self.compare.MANIFEST
			if origin is None:
				for par, before, _ in helps:
					par.help = before
			raise
		finally:
			if holder:
				holder.destroy()
		self.store.RefreshFamily()
		return notes

# endregion
