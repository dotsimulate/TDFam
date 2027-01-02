"""
Keeps the placed copies of an operator together while it is being worked on.

One placed copy is the live master. The others become TouchDesigner clones of it, so what is
changed inside the live one appears in all of them at once. The master or file of the operator
is never part of a link: the work reaches it with Promote. Without a link, Update() replaces
the other copies with what is in the master or file now.

A linked copy keeps its own parameter values, and inside it everything the ParRetain and
StateRetain rules protect in an update. Those operators are made clone immune for as long as
the link exists. What has to be put back is in the storage of the copy.
"""

import contextlib
import json


def clone_source(comp):
	"""The COMP this one is an active clone of, or None."""
	if not comp.par.enablecloning.eval():
		return None
	try:
		source = comp.par.clone.eval()
	except Exception:      # a broken expression has no source
		return None
	return source if source != comp else None


class CopyLink:

	def __init__(self, store):
		self.store = store
		self.compare = store.compare
		self.refused = store.refused

	def _copies(self, op_type):
		return [op(path) for path in self.store.Copies(self.store.RowOf(op_type))]

	def _linked(self, op_type):
		return [c for c in self._copies(op_type) if self.compare.LINK in c.storage]

	def Followers(self, live):
		"""The copies that follow this one."""
		return [c for c in self._linked(self.store._type_of(live)) if clone_source(c) == live]

	def Status(self, paths):
		"""
		For the placed copies of a type: {'live': path or '', 'following': [paths],
		'broken': [paths]}. Broken copies lost their live master.
		"""
		linked = [c for c in map(op, paths) if self.compare.LINK in c.storage]
		live = next((source.path for source in map(clone_source, linked) if source), '')
		return {'live': live, 'following': [c.path for c in linked if clone_source(c)],
		        'broken': [c.path for c in linked if not clone_source(c)]}

	def Link(self, live, force=False):
		"""
		Make `live` the live master of every other placed copy of its type. Raises with the
		names of copies whose own work would be lost, unless force is True. Returns notes.
		"""
		op_type = self.store.TypeOfCopy(live)
		others = [c for c in self._copies(op_type) if c != live]
		if not others:
			raise self.refused('%s is the only placed copy, so there is nothing to link.' % live.path)
		for comp in others:
			if comp.path.startswith(live.path + '/') or live.path.startswith(comp.path + '/'):
				raise self.refused('%s and %s are inside each other. Move one of them out first.' % (live.path, comp.path))
		for comp in [live] + others:
			if clone_source(comp) and self.compare.LINK not in comp.storage:
				raise self.refused('%s is already a clone of %s. Clear its Clone parameter first.'
				                   % (comp.path, clone_source(comp).path))
		if not force:
			with self.store.Opened(*self.store.SourceOf(op_type)) as master:
				losing = [c.name for c in others if self._has_own_work(c, (master, live))]
			if losing:
				raise self.refused('These copies have work of their own inside, which linking replaces: %s.'
				                   % ', '.join(losing), {'force': True, 'label': 'Link anyway, replace their work'})
		self.Unlink(op_type)
		protected = set()
		for comp in others:
			protected |= self._follow(comp, live)
		return ['Own to each copy: %s.' % ', '.join(sorted(protected))] if protected else []

	def Unlink(self, op_type):
		"""Turn linked copies back into normal ones. They stay as they are now. Returns how many."""
		linked = self._linked(op_type)
		for comp in linked:
			self._release(comp)
		return len(linked)

	def Update(self, current, previous, mark_base, force=False):
		"""
		Replace the other placed copies with what is in the master or file now, as the operator
		menu does. They keep their values, wires and what the retain rules protect. Copies that
		are up to date are skipped, and so are linked ones. Raises with the names of copies whose
		own work would be lost, unless force is True.

		current   the copy that is being worked on, which stays as it is
		previous  a function: copy -> list of earlier states to open, see OperatorFile.Known
		mark_base a function that remembers on a copy which state of the operator it has

		Returns (number of updated copies, notes).
		"""
		op_type = self.store.TypeOfCopy(current)
		others = [c for c in self._copies(op_type) if c != current and self.compare.LINK not in c.storage]
		old, losing = [], []
		with self.store.Opened(*self.store.SourceOf(op_type)) as master:
			version = self._version(master)
			for comp in others:
				if clone_source(comp) or current.path.startswith(comp.path + '/'):
					continue
				if not self._work(comp, master) and version in ('', self._version(comp)):
					continue
				old.append(comp.path)
				if not force and self._work(comp, master) and self._is_unknown(comp, master, previous(comp)):
					losing.append(comp.name)
		if losing:
			raise self.refused('These copies may have work of their own inside, which an update replaces: %s.' % ', '.join(losing),
			                   {'force': True, 'label': 'Update anyway, replace their work'})
		done, notes = 0, []
		for path in old:
			worked, message = self.store.registry.UpdateManager.update_operator(self.store.name, op(path))
			if worked:
				done += 1
			else:
				notes.append(message)
		if done:
			with self.store.Opened(*self.store.SourceOf(op_type)) as master:
				for path in old:
					if op(path):
						mark_base(op(path), master)
		return done, notes

	def _is_unknown(self, comp, master, previous):
		"""True if a copy has something inside that neither the operator now nor an earlier one has."""
		sides = [master]
		with contextlib.ExitStack() as opened:
			for side in previous:
				sides.append(opened.enter_context(side))
			return self._has_own_work(comp, sides)

	def _version(self, comp):
		dat = comp.op('%s/OpInfo' % self.compare.MANIFEST)
		try:
			return str(json.loads(dat.text).get('op_version') or '') if dat else ''
		except ValueError:
			return ''

	def _work(self, comp, other):
		found = self.compare.OperatorCompare(other, comp, self.store.helpers).Run()[0]
		return {d['id'] for d in found if d['keep'] == 'copy'}

	def _has_own_work(self, comp, sides):
		"""True if something inside was changed here and is in none of the sides."""
		return bool(set.intersection(*[self._work(comp, side) for side in sides]))

	def _follow(self, comp, live):
		"""Link one copy. Returns the paths inside it that do not follow."""
		keep = self._protected(comp)
		immune = [path for path in sorted(keep | {self.compare.MANIFEST, self.compare.LICENSE})
		          if comp.op(path) and not comp.op(path).cloneImmune]
		comp.store(self.compare.LINK, {'immune': immune, 'cloning': bool(comp.par.enablecloning.eval()),
		                  'pars': [p.name for p in comp.customPars]})
		for path in immune:
			comp.op(path).cloneImmune = True
		comp.par.clone = live
		comp.par.enablecloning = True
		return keep

	def _protected(self, comp):
		"""Operators inside a copy that hold what an update would keep."""
		rules = self.compare.OperatorCompare(comp, comp, self.store.helpers)
		rules._read_retain_rules()
		paths = {path for path, names in rules.retained_pars.items() if names} | set(rules.retained_dats)
		return {path for path in paths if path not in ('', '.') and comp.op(path)}

	def _release(self, comp):
		state, live = comp.storage[self.compare.LINK], clone_source(comp)
		# A parameter that was added while linked arrives at 0 instead of the value it was given
		if live:
			for par in comp.customPars:
				source = live.par[par.name]
				if par.name in state['pars'] or source is None or par.isPulse or par.isMomentary or par.isSequence:
					continue
				if source.mode == ParMode.EXPRESSION:
					par.expr = source.expr
				elif source.mode == ParMode.BIND:
					par.bindExpr = source.bindExpr
				elif source.mode == ParMode.CONSTANT:
					par.val = source.val
				if source.mode != ParMode.EXPORT:
					par.mode = source.mode
		comp.par.clone = ''
		comp.par.enablecloning = state['cloning']
		for path in state['immune']:
			if comp.op(path):
				comp.op(path).cloneImmune = False
		comp.unstore(self.compare.LINK)
