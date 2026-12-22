"""
Operators that ship as a .tox file in the folder of a family.

To compare or change one, its file is loaded into a holder in /sys/quiet that does not cook.
There it stands in for the master an embedded operator has, and it is gone afterwards.

Saving builds the new content there, packs it, loads the packed bytes once more to check them
and only then replaces the file. The file before that stays beside it as <name>.tox.previous,
which the registry does not see as an operator.
"""

import json
import os
import re
import subprocess

from FamilyRelease import as_numbers, raised, stamp, unwire
from OperatorStore import FileChange, read_text, restore

PREVIOUS = '.previous'
HOLDER = 'studio_file'
BUILD = re.compile(r'^build (\S+)', re.M)
_builds = {}      # (path, time, size) -> build


def read_bytes(path):
	with open(path, 'rb') as f:
		return f.read()


def write_bytes(path, data):
	"""All or nothing: a file that is half written never has the final name."""
	temporary = path + '.tmp'
	with open(temporary, 'wb') as f:
		f.write(data)
	os.replace(temporary, path)


def make_paths_relative(new, holder, refused):
	"""
	Absolute paths of the copy to itself were moved to the loaded master, which has no place
	of its own. In a file only a relative path finds its way.
	"""
	own = re.compile(re.escape(holder) + r'(?![\w])')
	for operator in [new] + new.findChildren():
		for par in operator.pars():
			if par.isPulse or par.isMomentary or par.isSequence or par.mode == ParMode.EXPORT:
				continue
			if par.mode == ParMode.CONSTANT:
				text = par.val.path if isinstance(par.val, OP) else par.val if isinstance(par.val, str) else ''
				if not own.search(text):
					continue
				target = new.op(text[len(holder) + 1:]) if text != holder else new
				if par.isOP and target:
					par.val = operator.relativePath(target)
					continue
			elif not own.search(par.expr if par.mode == ParMode.EXPRESSION else par.bindExpr):
				continue
			raise refused('%s of %s uses the full path of this copy, which does not work from a file. '
			                   'Make it relative.' % (par.name, operator.path[len(new.path) + 1:] or 'the operator'))


def versioned_name(store, op_type, version):
	"""The file name of an operator with a version, in the naming of the family, or None if there is none."""
	own = store.ext.Properties.get('naming_convention')
	names = [op_type + between + version + '.tox' for between in ('_v', '_', '-v', '-', '.')]
	# Every family also reads the first two, but a new file is named like the ones it has
	names.sort(key=lambda name: not (own and re.match(own, name)))
	return next((n for n in names if store.files._parse_tox_info(store.ext, n) == (op_type, version)), None)


def add_file(store, new, manifest):
	"""
	Write a new operator into the folder of the family: <name>.tox in the naming the family reads,
	and its JSON beside it with `manifest`. new is the built operator, without a FamManifest.
	Returns the path of the .tox. Raises EditRefused with the reason, and then nothing was written.
	"""
	refused = store.refused
	root = store.ext.Properties.get('operators_folder') or ''
	folder = os.path.abspath(os.path.join(project.folder, root)).replace('\\', '/')
	if not root or not os.path.isdir(folder):
		raise refused('%s has no operator folder. Set Opfolder on %s first.' % (store.name, store.family.path))
	info = manifest['OpInfo']
	op_type, version = str(info['op_type']), str(info.get('op_version') or '')
	name = version and versioned_name(store, op_type, version) or op_type + '.tox'
	if store.files._parse_tox_info(store.ext, name)[0] != op_type:
		raise refused('The file names of %s have no place for %s.' % (store.name, op_type))
	target = folder + '/' + name
	sidecar = target[:-len('.tox')] + '.json'
	for path in (target, sidecar):
		if os.path.exists(path):
			raise refused('%s is already in the folder. Choose another type name, or move that file away.'
			              % os.path.basename(path), {'type': 'locate', 'path': path, 'label': 'Show the file'})
	make_paths_relative(new, new.path, refused)
	# Loaded from bytes it has this off, so the check below compares like with like
	new.par.enableexternaltox = False
	unwire(new)
	data = bytes(new.saveByteArray())
	fingerprint = lambda comp: store.compare.OperatorCompare(comp, comp, store.helpers).ReleaseFingerprint()
	with LoadedFile(data, name, refused) as packed:
		if fingerprint(packed) != fingerprint(new):
			raise refused('What was packed is not what was built, so nothing was written.')
	change = FileChange(sidecar, None, json.dumps(manifest, indent=4))
	change.write(change.after)
	try:
		write_bytes(target, data)
	except Exception:
		restore([change], True)
		raise
	return target


class LoadedFile:
	"""The operator in a .tox, for the length of a `with`."""

	def __init__(self, data, name, refused):
		self.data, self.name, self.refused = data, name, refused
		self.holder = None

	def __enter__(self):
		self.holder = op('/sys/quiet').create(baseCOMP, HOLDER)
		self.holder.allowCooking = False
		try:
			comp = self.holder.loadByteArray(bytearray(self.data))
		except Exception:
			comp = None
		if comp is None:
			self.__exit__()
			raise self.refused('%s could not be loaded.' % self.name)
		return comp

	def __exit__(self, *_):
		if self.holder.valid:
			self.holder.destroy()


class PackedChange:
	"""Track bytes for Undo, including the previous-file slot if one already existed."""

	def __init__(self, path, after):
		self.path, self.after = path, after
		self.before = self.read()

	def read(self):
		return read_bytes(self.path) if os.path.isfile(self.path) else None

	def write(self, data):
		if data is None:
			os.remove(self.path)
		else:
			write_bytes(self.path, data)


class OperatorFile:

	def __init__(self, store, path):
		self.store = store
		self.refused = store.refused
		self.path = os.path.abspath(os.path.join(project.folder, path)).replace('\\', '/')
		self.folder, self.name = os.path.split(self.path)
		self.version = self._parse(self.name)[1] or ''

	def _parse(self, filename):
		"""(operator name, version or None), as the family reads a file name."""
		return self.store.files._parse_tox_info(self.store.ext, filename)

# region Reading

	def Opened(self):
		"""Use it in a `with`: the operator in the file as a COMP."""
		return LoadedFile(read_bytes(self.path), self.name, self.refused)

	def HasPrevious(self):
		return os.path.isfile(self.path + PREVIOUS)

	def Known(self, version):
		"""Earlier states of this file that placed copies can have: the one before the last save
		and the file of their own version."""
		found = [self.path + PREVIOUS] if self.HasPrevious() else []
		same = self._path_for(version) if as_numbers(version) and self.version else None
		if same and same != self.path and os.path.isfile(same):
			found.append(same)
		return [LoadedFile(read_bytes(path), os.path.basename(path), self.refused) for path in found]

	def Describe(self):
		"""What the page needs to offer a save."""
		build = self._build()
		older = bool(build) and build.split('.')[0] < app.build.split('.')[0]
		return {'name': self.name, 'version': self.version, 'suggested': raised(self.version, 2) if self.version else '1.0.0',
		        'warning': 'This file was saved with TouchDesigner %s. Once it is saved from %s, older versions '
		                   'may not open it any more.' % (build, app.build) if older else ''}

	def _build(self):
		"""The TouchDesigner build that saved the file, or '' if that cannot be read."""
		state = os.stat(self.path)
		key = (self.path, state.st_mtime_ns, state.st_size)
		if key not in _builds:
			tool = os.path.join(app.binFolder, 'toeexpand.exe' if os.name == 'nt' else 'toeexpand')
			try:
				shown = subprocess.run([tool, '-b', self.path], capture_output=True, text=True, timeout=3,
				                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).stdout
			except (OSError, subprocess.SubprocessError):
				shown = ''
			found = BUILD.search(shown)
			_builds[key] = found.group(1) if found else ''
		return _builds[key]

# endregion

# region Saving

	def WriteRules(self, before, rules, changes):
		"""Only called for a confirmed edit of existing keys inside the .tox."""
		with LoadedFile(before, self.name, self.refused) as master:
			for section, values in rules.items():
				dat = master.op('FamManifest/' + section)
				if dat and json.loads(dat.text.strip() or '{}') != values:
					dat.text = json.dumps(values, indent=4, ensure_ascii=False)
			data = bytes(master.saveByteArray())
			self._verify(data, master)
		target = PackedChange(self.path, data)
		if target.before != before:
			raise self.refused('%s changed during this edit. Reload before saving.' % self.name)
		for change in (PackedChange(self.path + PREVIOUS, before), target):
			changes.append(change)
			change.write(change.after)

	def Overwrite(self, promoter, comp, plan):
		"""Replace the active .tox, preserving both its internal manifest and external JSON."""
		before = read_bytes(self.path)
		with LoadedFile(before, self.name, self.refused) as master:
			new = promoter._replacement(master, comp)
			self._make_paths_relative(new, master.path)
			name, shortcut = master.name, master.par.opshortcut.eval()
			master.destroy()
			new.name, new.par.opshortcut = name, shortcut
			data = bytes(new.saveByteArray())
			self._verify(data, new)
		if promoter.Replacement(comp, plan['name'])['stamp'] != plan['stamp'] or read_bytes(self.path) != before:
			raise self.refused('The source or file changed during packing. Review the overwrite again.')
		previous = PackedChange(self.path + PREVIOUS, before)
		previous.write(before)
		try:
			write_bytes(self.path, data)
		except Exception:
			previous.write(previous.before)
			raise
		self.store.RefreshFamily()

	def Save(self, promoter, copy, differences, take, leave, version=''):
		"""
		Put the work of a placed copy into the file. With a version it goes into a new file and
		this one stays, without one it replaces this one. take and leave are as in
		OperatorPromote.Promote. Returns (the file that was written, notes).
		"""
		target = self._target(version)
		before = read_bytes(self.path)
		with LoadedFile(before, self.name, self.refused) as master:
			new, notes, shortcut = promoter.Build(master, copy, differences, take, leave, in_file=True)
			self._make_paths_relative(new, master.path)
			name = master.name
			master.destroy()
			new.name = name
			if version:
				stamp(new, version, str(self.store.family.par.Version.eval()))
			new.par.opshortcut = shortcut
			unwire(new)
			data = bytes(new.saveByteArray())
			new.par.opshortcut = ''
			self._verify(data, new)
			notes += promoter.Linked(new)
		if read_bytes(self.path) != before:
			raise self.refused('%s was changed meanwhile. Compare again.' % self.name)
		if target == self.path:
			write_bytes(self.path + PREVIOUS, before)
			write_bytes(self.path, data)
		else:
			self._write_version(target, data, version)
		self.store.RefreshFamily()
		return OperatorFile(self.store, target), notes

	def RestorePrevious(self):
		"""Swap the file with the one before the last save. Doing it twice changes nothing."""
		if not self.HasPrevious():
			raise self.refused('There is no previous file for %s.' % self.name)
		now, previous = read_bytes(self.path), read_bytes(self.path + PREVIOUS)
		write_bytes(self.path + PREVIOUS, now)
		write_bytes(self.path, previous)
		self.store.RefreshFamily()

	def _target(self, version):
		if not version:
			return self.path
		if as_numbers(version) is None:
			raise self.refused('A version needs three numbers, like 1.2.0.')
		if self.version and as_numbers(version) <= (as_numbers(self.version) or ()):
			raise self.refused('The new version has to be higher than %s.' % self.version, self._next_free(self.version))
		target = self._path_for(version)
		if target is None:
			raise self.refused('The file names of this family have no place for a version.')
		if os.path.exists(target):
			raise self.refused('%s is already there. Choose a higher version.' % os.path.basename(target),
			                   self._next_free(version))
		return target

	def _next_free(self, version):
		"""A fix that saves with the first patch version after `version` that has no file yet."""
		for _ in range(100):
			version = raised(version, 2)
			target = self._path_for(version)
			if target is None:
				return None
			if not os.path.exists(target):
				return {'version': version, 'label': 'Save as %s' % version}
		return None

	def _path_for(self, version):
		"""Path of this operator with another version, or None if the naming rule has none."""
		name = self._parse(self.name)[0]
		if self.version:
			start = self.name.rindex(self.version)
			fitting = self.name[:start] + version + self.name[start + len(self.version):]
			if self._parse(fitting) != (name, version):
				return None
		else:
			fitting = versioned_name(self.store, name, version)
		return '%s/%s' % (self.folder, fitting) if fitting else None

	def _write_version(self, target, data, version):
		"""The new file, and its metadata with the new version."""
		changes = []
		source = self.store._folder_target({'path': self.path, 'version': self.version})
		manifest = source.load()
		if (manifest.get('OpInfo') or {}).get('op_version'):
			manifest['OpInfo']['op_version'] = version
		try:
			if source.key:
				source.save(manifest, changes)
			elif manifest:
				beside = target[:-len('.tox')] + '.json'
				changes.append(FileChange(beside, read_text(beside) if os.path.isfile(beside) else None,
				                          json.dumps(manifest, indent=4)))
				changes[-1].write(changes[-1].after)
			write_bytes(target, data)
		except Exception:
			restore(changes, True)
			raise

	def _verify(self, data, new):
		with LoadedFile(data, self.name, self.refused) as packed:
			if self._fingerprint(packed) != self._fingerprint(new):
				raise self.refused('What was packed is not what was built, so the file stays as it is.')

	def _fingerprint(self, comp):
		return self.store.compare.OperatorCompare(comp, comp, self.store.helpers).ReleaseFingerprint()

	def _make_paths_relative(self, new, holder):
		make_paths_relative(new, holder, self.refused)

# endregion
