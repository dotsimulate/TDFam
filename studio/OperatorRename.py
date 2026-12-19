"""A reviewed change of type ID. Keep old and new values together for rollback and TD undo."""
import hashlib
import json
import os
from pathlib import Path
import tempfile

from OperatorPromote import KEPT, is_type_name
from OperatorStore import DatChange, ShortcutChange, parse_manifest


def _key(value):
	return str(value).strip().lower().replace(' ', '_')


def _digest(data):
	return hashlib.sha256(data).hexdigest()


class _Change:
	def __init__(self, read, write, after):
		self.read, self.write = read, write
		self.before, self.after = read(), after


class _File:
	"""Only keep the bytes for files that must be rewritten. Moves keep timestamps and permissions."""

	def __init__(self, source, target, original, replacement):
		self.source, self.target = source, target
		self.before = (source.as_posix(), _digest(original))
		self.after = (target.as_posix(), self.before[1] if replacement is None else _digest(replacement))
		self.data = {} if replacement is None else {self.before: original, self.after: replacement}

	def read(self):
		paths = [p for p in {self.source, self.target} if p.is_file() and not p.is_symlink()]
		if len(paths) == 1:
			return (paths[0].as_posix(), _digest(paths[0].read_bytes()))
		return None

	def write(self, state):
		origin, target = (self.source, self.target) if state == self.after else (self.target, self.source)
		if origin != target:
			if os.path.lexists(target):
				raise FileExistsError('%s already exists.' % target)
			origin.rename(target)
		if not self.data:
			return
		try:
			with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as stream:
				tmp = Path(stream.name)
				stream.write(self.data[state])
			tmp.chmod(target.stat().st_mode)
			tmp.replace(target)
		except Exception:
			if origin != target:
				target.rename(origin)
			raise
		finally:
			if 'tmp' in locals():
				tmp.unlink(missing_ok=True)


class OperatorRename:
	"""Rebuild this plan on confirmation. The stamp identifies inputs, never a client-supplied path."""

	def __init__(self, store, promoter, config, row_id, old, new, confirm=False):
		self.store, self.promoter, self.config = store, promoter, config
		self.refused = store.refused
		self.old, self.new, self.row_id = old, new, row_id
		self.new_id = None
		self.changes, self.tables, self.inputs = [], [], []
		self.plan = {'path': store.family.path, 'id': row_id, 'from': old, 'to': new,
		             'masters': [], 'copies': [], 'stubs': [], 'files': [], 'repack': [],
		             'groups': 0, 'rules': 0, 'shortcuts': 0, 'previous': False}
		if not isinstance(new, str) or not is_type_name(new):
			raise self.refused('Use lowercase letters, digits and underscores. Start with a letter and end with a letter or _.')
		rows = store.Operators()
		row = next((r for r in rows if r['id'] == row_id and r['type'] == old), None)
		if not row:
			raise self.refused('The operator changed. Reopen it before renaming.')
		if _key(old) == new or any(new in (_key(r['type']), _key(r['menu']['key'])) for r in rows):
			raise self.refused('%s already has an operator named %s.' % (store.name, new))
		if any(r['id'] != row_id and _key(r['menu'].get('name', '')) == new for r in rows):
			raise self.refused('Another operator already uses %s as its OP Create name.' % new)
		if any(r['id'] != row_id and _key(r['type']) == _key(old) for r in rows):
			raise self.refused('More than one operator uses this type. Resolve the duplicate first.')
		self._masters()
		self._copies()
		self._tables()
		self._shortcuts()
		try:
			self._folder(confirm)
		except OSError as exc:
			raise self.refused('Cannot inspect the operator folder. %s' % exc) from exc
		if not self.plan['masters'] and not self.plan['files']:
			raise self.refused('No source for %s was found. Refresh the family first.' % old)
		self.confirmed = confirm
		self.plan['stamp'] = _digest(json.dumps([store.family.id, self.plan, self.inputs],
		                                        sort_keys=True, default=str).encode())

	def _add(self, change):
		if change.before != change.after:
			self.changes.append(change)
			self.inputs.append(change.before)

	def _info(self, info, where):
		if not isinstance(info, dict):
			raise self.refused('%s needs an OpInfo object.' % where)
		if info.get('op_type') and _key(info['op_type']) != _key(self.old):
			raise self.refused('%s declares another type, %s. Resolve that conflict first.' % (where, info['op_type']))
		updated = dict(info, op_type=self.new)
		if info.get('op_name') == self.old:
			updated['op_name'] = self.new
		return updated

	def _tags(self, tags):
		legacy = self.old + self.store.name
		return sorted('<TYPE:%s>' % self.new if tag.lower() == '<type:%s>' % self.old.lower()
		              else self.new + self.store.name if tag == legacy else tag for tag in tags)

	def _node_changes(self, comp, placed=False):
		"""Works on real operators and temporary copies loaded from bytes."""
		manifest = comp.op('FamManifest') if comp.isCOMP else None
		dat = manifest.op('OpInfo') if manifest else None
		if dat:
			self._writable(dat)
			info = self._info(parse_manifest(dat.text, dat.path), dat.path)
			yield DatChange(dat, dat.text, json.dumps(info, indent=4, ensure_ascii=False))
		for target in (comp, manifest):
			if target is None:
				continue
			tags = self._tags(target.tags)
			if placed and not dat and target == (manifest or comp) and not any(
					tag.startswith('<TYPE:') for tag in tags):
				tags = sorted(tags + ['<TYPE:%s>' % self.new])
			if tags != sorted(target.tags):
				yield _Change(lambda t=target: sorted(t.tags),
				              lambda value, t=target: self.promoter._set_tags(t, value), tags)
		if '<STUB>' in (manifest or comp).tags and _key(comp.storage.get('op_type', '')) == _key(self.old):
			yield _Change(lambda: comp.storage.get('op_type'), lambda value: comp.store('op_type', value), self.new)

	def _writable(self, dat):
		if getattr(dat.par, 'syncfile', None) is not None and dat.par.syncfile.eval() and dat.par.file.eval():
			raise self.refused('%s is synced to a file. Turn off file sync before renaming.' % dat.path)

	def _edit_node(self, comp, placed=False):
		self.inputs.append([comp.id, comp.path])
		if comp.isCOMP:
			if self.store.compare.LINK in comp.storage:
				raise self.refused('Unlink the Studio copy at %s before renaming.' % comp.path)
			if placed:
				self.promoter._check_clone(comp)
				if comp.par.enableexternaltox.eval() and comp.par.externaltox.eval():
					raise self.refused('%s reloads an external .tox. Disable its external file before renaming.' % comp.path)
			else:
				self.promoter._check_master(comp)
		for change in self._node_changes(comp, placed):
			self._add(change)

	def _name(self, comp, new):
		if comp.name != new:
			if any(c != comp and c.name.lower() == new.lower() for c in comp.parent().children):
				raise self.refused('There is already a node named %s in %s.' % (new, comp.parent().path))
			self._add(_Change(lambda: comp.name, lambda v: setattr(comp, 'name', v), new))

	def _masters(self):
		masters = self.store._masters()
		found = [m for m in masters if _key(self.store._type_of(m)) == _key(self.old)]
		if len(found) > 1:
			raise self.refused('More than one embedded master uses this type. Resolve the duplicate first.')
		for master in masters:
			base = tdu.base(master.name) if master.isCOMP else master.name
			if master not in found:
				if _key(base) == self.new:
					raise self.refused('%s already resolves to a different master.' % self.new)
				if _key(base) == _key(self.old):
					raise self.refused('%s would still resolve to %s. Resolve this name conflict first.' % (self.old, master.path))
				continue
			self._edit_node(master)
			name = master.name
			if _key(base) == _key(self.old):
				name = self.new + name[len(base):]
			elif _key(name) == _key(self.old):
				name = self.new
			self._name(master, name)
			self.plan['masters'].append({'path': master.path, 'name': name})
		if self.promoter.HasPrevious(self.new):
			raise self.refused('Studio already has a previous master for %s.' % self.new)
		if self.promoter.HasPrevious(self.old):
			kept = self.promoter.shelf(False).op(self.promoter._slot(self.old))
			self._edit_node(kept)
			saved = kept.storage.get(KEPT)
			if saved:
				updated = dict(saved, tags=self._tags(saved['tags']), manifest=self._tags(saved['manifest']))
				self._add(_Change(lambda: kept.storage.get(KEPT), lambda v: kept.store(KEPT, v), updated))
			self._name(kept, self.promoter._slot(self.new))
			self.plan['previous'] = True

	def _references(self):
		# FindOps also covers legacy tags. Bare operators and some stubs have no MANIFEST tag.
		candidates = {c.id: c for c in self.store.ext.FindOps()}
		for tagged in op('/').findChildren(tags=['<FAM:%s>' % self.store.name]):
			if tagged.name == 'FamManifest':
				comp = tagged.parent()
			elif not tagged.isCOMP or '<STUB>' in tagged.tags or any(t.startswith('<TYPE:') for t in tagged.tags):
				comp = tagged
			else:
				continue
			candidates[comp.id] = comp
		masters = self.store._masters()
		for comp in sorted(candidates.values(), key=lambda c: c.path):
			if comp in masters or comp.path.startswith('/sys/quiet/'):
				continue
			manifest = comp.op('FamManifest') if comp.isCOMP else None
			stub = '<STUB>' in (manifest or comp).tags
			if comp.isCOMP:
				kind = self.store.helpers.resolve_op_type(comp, self.store.name, self.store.registry.TagManager)[0]
			else:
				kind = next((t[6:-1] for t in comp.tags if t.startswith('<TYPE:')), comp.name)
			if stub:
				kind = comp.storage.get('op_type') or kind
			yield comp, _key(kind), stub

	def _copies(self):
		self.copy_ids = set()
		for comp, kind, stub in self._references():
			if kind == self.new:
				raise self.refused('%s already refers to %s.' % (comp.path, self.new))
			if kind == _key(self.old):
				self.copy_ids.add(comp.id)
				self._edit_node(comp, placed=True)
				self.plan['stubs' if stub else 'copies'].append(comp.path)

	def _tables(self):
		for name, count in (('group_mapping', 'groups'), ('os_incompatible', 'rules')):
			dat = self.config.data_dat(self.store.family, name)
			if not dat:
				continue
			before = self.config.contents(dat)
			after = [list(row) for row in before]
			for row in after[1:]:
				for i, value in enumerate(row if name == 'group_mapping' else row[:1]):
					if _key(value) == self.new:
						raise self.refused('%s already contains %s. Resolve that entry first.' % (name, self.new))
					if _key(value) == _key(self.old):
						row[i] = self.new
						self.plan[count] += 1
			if before != after:
				self._writable(dat)
				self.tables.append(name)
				self.inputs.append(dat.id)
				self._add(_Change(lambda d=dat: self.config.contents(d),
				                  lambda value, d=dat: self.config.write(d, value), after))

	def _shortcuts(self):
		store = self.store
		manager = getattr(store.registry, 'ShortcutManager', None)
		if not hasattr(getattr(manager, 'shortcutDict', None), 'getRaw'):
			return
		old = ShortcutChange(store.registry, (store.name, self.old), {})
		new = ShortcutChange(store.registry, (store.name, self.new), old.before)
		if new.before:
			raise self.refused('%s already has registered shortcuts.' % self.new)
		self.plan['shortcuts'] = len(old.before)
		self._add(old)
		self._add(new)

	def _folder(self, confirm):
		"""Like FileManager.refresh_cache, scan one category deep, including superseded versions."""
		folder = self.store.ext.Properties.get('operators_folder')
		old = _key(self.old)
		cached = self.store._folder_entries().get(old)
		root = Path(project.folder, folder).absolute() if folder else None
		if not root or not root.is_dir():
			if cached or self.row_id.startswith('folder:'):
				raise self.refused('The operator folder is missing. Refresh the family before renaming.')
			return
		documents, unreadable, entries, shared = {}, {}, [], {}

		def document(path):
			if path not in documents and path not in unreadable and path.is_file():
				try:
					raw = path.read_bytes()
					documents[path] = (raw, parse_manifest(raw.decode('utf-8-sig'), path.name))
				except (OSError, UnicodeError, self.refused) as exc:
					# FileManager skips invalid metadata. Only block if it belongs to a source we touch.
					unreadable[path] = str(exc)
			return documents.get(path, (None, {}))[1]

		for directory in [root] + sorted(d for d in root.iterdir() if d.is_dir()):
			for path in sorted(p for p in directory.iterdir() if p.name.endswith('.tox') and p.is_file()):
				base = self.store._file_name(str(path))
				key = base.lower()
				sidecar = path.with_suffix('.json')
				pools = list(dict.fromkeys([directory / 'manifest.json', root / 'manifest.json']))
				data = document(sidecar)
				for pool in pools:
					data = data or document(pool).get(key)
				if data and (not isinstance(data, dict) or not isinstance(data.get('OpInfo', {}), dict)):
					if key in (old, self.new):
						raise self.refused('Check the OpInfo object for %s.' % path.name)
					continue
				info = (data or {}).get('OpInfo') or {}
				kind = _key(info.get('op_type') or key)
				if key == self.new or kind == self.new:
					raise self.refused('%s already resolves to %s.' % (path.name, self.new))
				if kind != old:
					if key == old:
						raise self.refused('%s declares another type. Resolve that conflict first.' % path.name)
					continue
				target = path
				if key == old:
					if not path.name.startswith(base):
						raise self.refused('Check the file naming convention for %s before renaming.' % path.name)
					target = path.with_name(self.new + path.name[len(base):])
					if self.store._file_name(str(target)) != self.new:
						raise self.refused('The naming convention would read %s as a different type.' % target.name)
				elif getattr(self.store.ext, 'dynamic_refresh', False):
					raise self.refused('Dynamic refresh requires the filename to match the type. Check %s.' % path.name)
				if sidecar in pools or target.with_suffix('.json') in pools:
					raise self.refused('The name manifest.tox conflicts with the shared manifest.json in %s.' % directory)
				for pool in pools:
					index = document(pool)
					if self.new in index:
						raise self.refused('%s already has a key for %s.' % (pool, self.new))
					if key in index:
						shared.setdefault(pool, set()).add(key)
				for manifest in [sidecar] + pools:
					if manifest in unreadable:
						raise self.refused('Check %s before renaming. %s' % (manifest, unreadable[manifest]))
				entries.append((path, target))

		if cached and Path(project.folder, cached['path']).absolute() not in {p for p, _ in entries}:
			raise self.refused('The folder and the cached operator disagree. Refresh the family first.')
		if not entries and self.row_id.startswith('folder:'):
			raise self.refused('The file for %s is missing.' % self.old)
		for path, target in entries:
			if path.parent.is_symlink() or path.is_symlink():
				raise self.refused('Resolve the symbolic link at %s before renaming.' % path)
			for suffix in ('', self.store.operator_file.PREVIOUS):
				source, dest = Path(str(path) + suffix), Path(str(target) + suffix)
				self._destination(source, dest)
				if not source.is_file():
					continue
				raw, replacement = source.read_bytes(), None
				# A packed manifest takes precedence over JSON when the file is placed.
				with self.store.operator_file.LoadedFile(raw, source.name, self.refused) as packed:
					edits = list(self._node_changes(packed))
					if edits:
						self.plan['repack'].append(source.as_posix())
						if confirm:
							for edit in edits:
								edit.write(edit.after)
							replacement = bytes(packed.saveByteArray())
							self.store.operator_file.OperatorFile(self.store, str(path))._verify(replacement, packed)
				self._file(source, dest, raw, replacement)
			sidecar, dest = path.with_suffix('.json'), target.with_suffix('.json')
			self._destination(sidecar, dest)
			if sidecar in documents:
				raw, data = documents[sidecar]
				self._file(sidecar, dest, raw, self._json(self._manifest(data, sidecar)))
		for path, keys in shared.items():
			raw, data = documents[path]
			updated = dict(data)
			for key in sorted(keys):
				updated[self.new if key == old else key] = self._manifest(updated.pop(key), path)
			self._file(path, path, raw, self._json(updated))

	def _destination(self, source, target):
		if source.is_symlink() or (source != target and os.path.lexists(target)):
			raise self.refused('Cannot move %s. Check for a link or an existing %s.' % (source, target.name))

	def _file(self, source, target, raw, replacement):
		if source.is_symlink():
			raise self.refused('Cannot rewrite the symbolic link at %s.' % source)
		edit = _File(source, target, raw, replacement)
		self.plan['files'].append({'path': source.as_posix(), 'target': target.as_posix()})
		self.inputs.append(edit.before)
		# An aliased .tox can keep its filename and bytes while its sidecar changes.
		# Include its digest in the undo checks without rewriting the file.
		self.changes.append(edit)

	def _manifest(self, data, path):
		if not isinstance(data, dict):
			raise self.refused('Check the manifest entry in %s.' % path)
		return dict(data, OpInfo=self._info(data.get('OpInfo', {}), path))

	def _json(self, data):
		return json.dumps(data, indent=4, ensure_ascii=False).encode('utf-8')

	def _refresh(self):
		for name in self.tables:
			self.config.ConfigManager(self.store.ext).on_table_change(name)
		self.store.RefreshFamily()

	def applyRename(self, forward):
		"""All targets must still agree. Undo refuses independent edits instead of restoring half a type."""
		if not self.confirmed:
			raise self.refused('Review this rename first.')
		before, after = ('before', 'after') if forward else ('after', 'before')
		old, new = (self.old, self.new) if forward else (self.new, self.old)
		edits = self.changes if forward else list(reversed(self.changes))
		written = []
		try:
			if (not self.store.family.valid or self.store.ext.Properties.get('family_name', self.store.name) != self.store.name
					or any(change.read() != getattr(change, before) for change in edits)):
				raise self.refused('The operator, a file or a reference changed. Review the rename again.')
			if any(_key(r['type']) == _key(new) for r in self.store.Operators()):
				raise self.refused('%s is already in use.' % new)
			# Undo can be requested long after confirmation, including after placing more copies.
			if self.new_id:
				refs = {c.id: kind for c, kind, _ in self._references() if kind in (_key(old), _key(new))}
				if refs != {c: _key(old) for c in self.copy_ids}:
					raise self.refused('Placed copies changed. Review a new rename to include all current copies.')
			for change in edits:
				# A TD setter can fail partway through a table or tag update.
				if not isinstance(change, _File):
					written.append(change)
				change.write(getattr(change, after))
				if isinstance(change, _File):
					written.append(change)
				if change.read() != getattr(change, after):
					raise self.refused('A change to %s could not be verified.' % old)
			self._refresh()
			rows = self.store.Operators()
			matches = [r for r in rows if r['type'] == new]
			if (len(matches) != 1 or any(_key(r['type']) == _key(old) for r in rows)
					or not self.store.files.get_operator_source(self.store.name, new.lower())
					or self.store.files.get_operator_source(self.store.name, old.lower())):
				raise self.refused('The family did not resolve %s correctly after the rename.' % new)
			if forward:
				self.new_id = matches[0]['id']
		except Exception as exc:
			errors = []
			for change in reversed(written):
				try:
					change.write(getattr(change, before))
				except Exception as problem:
					errors.append(str(problem))
			if written:
				try:
					self._refresh()
				except Exception as problem:
					errors.append(str(problem))
			if errors:
				raise self.refused('Rename failed (%s). Check the family after rollback. %s' % (exc, ' '.join(errors))) from exc
			raise self.refused(str(exc)) from exc
		return {'from': old, 'to': new, 'oldId': self.row_id if forward else self.new_id,
		        'id': self.new_id if forward else self.row_id}
