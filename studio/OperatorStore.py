"""
Reads and writes the operator metadata of one TDFam or TDXFam family.

Holds no state: every call reads the live operators and the files on disk, so the
family stays the only place where the data lives.

An operator can be embedded (a master in the family's operators COMP, metadata in
FamManifest/OpInfo) or in the family's folder (a .tox, metadata in the JSON next to
it or in a manifest.json). A folder file with a higher version than the embedded
master is a patch: the file is what users get, so the file is what is edited.
"""

import contextlib
import hashlib
import json
import os


# page field -> OpInfo key
FIELDS = {
	'label': 'op_label',
	'group': 'op_group',
	'summary': 'summary',
	'words': 'search_words',
	'link': 'doc_url',
}
# Page fields '1' or '0' -> the platforms in OpInfo.os_compatible. Both are on until one is turned
# off, and the key is only kept while one is off.
PLATFORMS = ('windows', 'mac')
OS_KEY = 'os_compatible'
# Clearing these removes the key, which brings the value the registry derives back
DERIVED = ('label', 'group')
# What the author of a new operator is asked for
NEW_FIELDS = ('label', 'group', 'summary', 'words')


class EditRefused(Exception):
	"""An edit that was not written. The message is shown to the user and says what to do.

	`fix` puts it right in one step, as a button with its `label`, or is None. With a `type` it
	is a message of its own, without one it asks for the same again with its values changed,
	like {'label': 'Link anyway', 'force': True}."""

	def __init__(self, text, fix=None):
		super().__init__(text)
		self.fix = fix


def read_text(path):
	with open(path, 'r', encoding='utf-8-sig') as f:
		return f.read()


def parse_manifest(text, where):
	try:
		data = json.loads(text) if text.strip() else {}
	except ValueError as e:
		raise EditRefused('%s is not valid JSON: %s' % (where, e))
	if not isinstance(data, dict):
		raise EditRefused('%s does not hold a JSON object.' % where)
	return data


def shown(field, info):
	"""The value of a field as the page shows it."""
	if field in PLATFORMS:
		flags = info.get(OS_KEY)
		return '0' if isinstance(flags, dict) and flags.get(field, 1) in (0, '0') else '1'
	value = info.get(FIELDS[field])
	if isinstance(value, (list, tuple)):
		return ', '.join(str(v) for v in value)
	return str(value or '')


def set_field(info, field, value):
	if field in PLATFORMS:
		if value not in ('0', '1'):
			raise EditRefused('Use 1 or 0 for %s.' % field)
		flags = dict(info[OS_KEY]) if isinstance(info.get(OS_KEY), dict) else {}
		flags.update({name: int(value if name == field else shown(name, info)) for name in PLATFORMS})
		if all(flags.values()):
			info.pop(OS_KEY, None)
		else:
			info[OS_KEY] = flags
		return
	key = FIELDS[field]
	if not value and (field in DERIVED or key not in info):
		info.pop(key, None)
	elif field == 'words' and not isinstance(info.get(key), str):
		info[key] = [w.strip() for w in value.split(',') if w.strip()]
	else:
		info[key] = value


def expect(live, expected, name):
	if live.strip() != str(expected).strip():
		raise EditRefused('Not saved: %s was changed in TouchDesigner meanwhile. '
		                  'The page now shows the current value.' % name)


def plain_name(row_id):
	return row_id.split(':', 1)[1]


class OperatorStore:

	def __init__(self, family, compare, retain, operator_file, registry, layout):
		"""family: the TDFam or TDXFam COMP. compare, retain, operator_file: the modules
		OperatorCompare, OperatorRetain and OperatorFile."""
		self.family = family
		self.compare = compare
		self.retain = retain
		self.operator_file = operator_file
		self.refused = EditRefused
		self.registry = registry
		self.layout = layout
		self.package = layout.package_of(family)
		self.name = family.Properties['family_name']
		self.files = self.registry.FileManager

	@property
	def ext(self):
		return self.family.ext.OpFamExt

# region Reading

	def Operators(self):
		"""Every operator of the family as a plain dict, sorted by type."""
		entries = self._folder_entries()
		versions = self._count_files()
		groups = self._group_index()
		rows = {}
		matched = set()
		for master in self._masters():
			key = self._type_of(master).lower()
			entry = entries.get(key)
			kind, winner = self.files.get_operator_source(self.name, key) or ('embedded', master)
			if entry:
				matched.add(key)
			if entry and kind == 'file':
				row = self._folder_row(key, entry, groups, versions, master)
			else:
				row = self._embedded_row(master, groups)
				if entry:
					row['problems'].append(('warning', 'Folder file not used'))
				elif winner != master:
					row['problems'].append(('warning', '%s is used instead' % winner.name))
			rows[row['id']] = row
		for key, entry in entries.items():
			if key not in matched:
				rows['folder:' + key] = self._folder_row(key, entry, groups, versions)
		return sorted(rows.values(), key=lambda r: r['type'].lower())

	def Groups(self, rows):
		"""Group names to suggest, in menu order."""
		names = [str(g) for g in self.ext.Config.get('group_mapping') or {}]
		for row in rows:
			name = row['group'] or row['derivedGroup']
			if name and name not in names:
				names.append(name)
		return names

	def Parameters(self, row_id, also=()):
		"""
		The parameters of an embedded master, or None for any other operator.

		Returns {'custom': [...], 'others': [...], 'rules': [...], 'problem': str}. Others are
		built-in parameters and parameters of operators inside, if they have a ParRetain rule or
		are in `also`, a list of (path inside the master, name). Rules are the ones for a page or
		a pattern.
		"""
		master = self._master(row_id)
		if master is None or not master.isCOMP:
			return None
		problem, rules = '', {}
		try:
			rules = self._rules(master).load()
		except EditRefused as e:
			problem = str(e)
		retain = self._retain(master, rules)
		custom = [('', p.tupletName) for p in self._documented_pars(master)]
		others = [key for key in dict.fromkeys(retain.Exact() + list(also))
		          if key not in custom and self._find_par(master, *key) is not None]
		return {'custom': [self._describe_par(master, retain, *key) for key in custom],
		        'others': [self._describe_par(master, retain, *key) for key in others],
		        'rules': retain.Others(), 'problem': problem}

	def _describe_par(self, master, retain, child, name):
		par = self._find_par(master, child, name)
		return {'child': child, 'name': name, 'label': par.label, 'style': par.style,
		        'page': par.page.name if par.page else '', 'help': par.help or '',
		        'kept': retain.Kept(child, name), 'fixed': retain.Reason(child, name)}

	def _find_par(self, master, child, name):
		owner = master.op(child) if child else master
		return next((p for p in owner.pars() if p.tupletName == name), None) if owner else None

	def FindPar(self, par, operator):
		"""(row id, path inside the master, name) for a parameter in a master or a placed copy of it."""
		master = operator if operator in self._masters() else self.MasterOf(operator)
		child, name = par.owner.path[len(operator.path) + 1:], par.tupletName
		if self._find_par(master, child, name) is None:
			raise EditRefused('The master has no parameter %s. Promote the copy first if it is new.'
			                  % (child + '/' + name if child else name))
		return 'embedded:' + master.name, child, name

	def NewParameters(self, comp, rules):
		"""The custom parameters of a COMP that is not an operator yet, described as Parameters()
		does. rules: the ParRetain it would get."""
		retain = self._retain(comp, rules)
		return [self._describe_par(comp, retain, '', p.tupletName) for p in self._documented_pars(comp)]

	def WithAnswers(self, comp, info, rules, answers):
		"""
		OpInfo and ParRetain of a new operator with what its author answered: {'label', 'group',
		'summary', 'words', 'kept': {parameter: a key of OperatorRetain.KEPT}}, all optional.
		Returns new ones and raises if a choice cannot be made.
		"""
		info, rules = dict(info), json.loads(json.dumps(rules))
		for field in NEW_FIELDS:
			if field in answers:
				set_field(info, field, ' '.join(str(answers[field]).split()))
		retain = self._retain(comp, rules)
		for name, kept in (answers.get('kept') or {}).items():
			if retain.Kept('', name) != kept:
				retain.Set('', name, kept)
		return info, rules

	def Copies(self, row_id):
		"""Paths of the placed copies of an operator, or None if it is not a COMP."""
		if row_id.startswith('folder:'):
			op_type = plain_name(row_id)
		else:
			master = self._master(row_id)
			if master is None or not master.isCOMP:
				return None
			op_type = self._type_of(master).lower()
		placed = self.ext.FindOps(include_stubs=False)
		return sorted(c.path for c in placed if c.isCOMP and self._type_of(c).lower() == op_type)

	def Compare(self, comp):
		"""
		How a placed operator differs from its master, or from its file. Only reads.

		Returns {'copy': path, 'master': path, 'differences': [...], 'notes': [...],
		'masterChanged': 'yes', 'no' or 'unknown', 'stamp': str, 'file': None or what
		OperatorFile.Describe returns}. OperatorCompare describes the differences.
		masterChanged is about the time since the copy was taken. The stamp changes when the
		work in the copy or the master changes. Raises EditRefused if there is nothing to
		compare with.
		"""
		kind, source = self.SourceOf(self.TypeOfCopy(comp))
		sidecar = self._folder_target({'path': source.path, 'version': source.version}).load() if kind == 'file' else None
		with self.Opened(kind, source) as master:
			differences, notes = self.compare.OperatorCompare(master, comp, self.helpers, sidecar).Run()
			fingerprint = self.Fingerprint(master)
		base = comp.storage.get(self.compare.BASE) or {}
		changed = 'unknown'
		if (base.get('build'), base.get('format')) == (app.build, self.compare.FINGERPRINT):      # another build can have other default parameters
			changed = 'no' if base['fingerprint'] == fingerprint else 'yes'
		work = [d for d in differences if d['keep'] != 'master']
		return {'copy': comp.path, 'master': source.path, 'differences': differences, 'notes': notes,
		        'masterChanged': changed, 'file': source.Describe() if kind == 'file' else None,
		        'stamp': hashlib.sha1(json.dumps([fingerprint, work]).encode()).hexdigest()}

	@property
	def helpers(self):
		return self.registry.op('RegistryHelpers').module

	def Fingerprint(self, master):
		return self.compare.OperatorCompare(master, master, self.helpers).Fingerprint()

	def TypeOfCopy(self, comp):
		"""The type of a placed operator. Raises EditRefused with the reason if it is none."""
		if comp is None or not comp.isCOMP:
			raise EditRefused('Only a COMP can be compared with its master.')
		manifest = comp.op('FamManifest')
		if manifest is None or '<FAM:%s>' % self.name not in manifest.tags:
			raise EditRefused('%s is not a placed operator of %s, so it has no master.' % (comp.path, self.name))
		if '<STUB>' in manifest.tags:
			raise EditRefused('%s is a stub. Replace it with the operator first.' % comp.path)
		if comp in self._masters():
			op_type = self._type_of(comp)
			raise EditRefused('%s is a master. Work on a placed copy of it instead.' % comp.path,
			                  {'type': 'editcopy', 'name': op_type, 'id': self.RowOf(op_type), 'label': 'Place a copy'})
		return self._type_of(comp)

	def SourceOf(self, op_type):
		"""What users get for a type: ('embedded', master) or ('file', OperatorFile). Raises
		EditRefused if there is nothing."""
		kind, source = self.files.get_operator_source(self.name, op_type.lower()) or (None, None)
		if kind is None:
			raise EditRefused('%s has no operator %s.' % (self.name, op_type))
		if kind == 'file':
			return kind, self.operator_file.OperatorFile(self, source)
		if not source.isCOMP:
			raise EditRefused('The master of %s is not a COMP.' % op_type)
		return kind, source

	def Opened(self, kind, source):
		"""Use it in a `with`, for what SourceOf returned: the operator as a COMP. One from a file
		is loaded for that long."""
		return source.Opened() if kind == 'file' else contextlib.nullcontext(source)

	def RowOf(self, op_type):
		"""Row id of the operator users get for a type."""
		kind, source = self.SourceOf(op_type)
		return 'folder:' + op_type.lower() if kind == 'file' else 'embedded:' + source.name

	def MasterOf(self, comp):
		"""The embedded master of a placed operator. Raises EditRefused with the reason if there is none."""
		return self.MasterOfType(self.TypeOfCopy(comp))

	def MasterOfType(self, op_type):
		"""The embedded master users get for a type. Raises EditRefused if there is none."""
		kind, source = self.SourceOf(op_type)
		if kind == 'file':
			raise EditRefused('%s comes from a file in the folder. This only works for embedded operators.' % op_type)
		return source

	def Types(self):
		"""Every operator type of the family in lowercase."""
		return {self._type_of(m).lower() for m in self._masters()} | {str(k).lower() for k in self._folder_entries()}

	def _embedded_row(self, master, groups):
		op_type = self._type_of(master)
		info, locked, pars, paths, broken = {}, '', [], [], False
		if master.isCOMP:
			pars = self._documented_pars(master)
			paths = self._machine_paths(master)
			dat = master.op('FamManifest/OpInfo')
			try:
				info = parse_manifest(dat.text, 'The manifest') if dat else {}
			except EditRefused as e:
				locked, broken = str(e), True
		else:
			locked = 'This is a single %s, not a COMP, so it cannot hold a manifest.' % master.OPType
		row = self._row('embedded:' + master.name, op_type, info, locked)
		resolved = self.registry.OpManager.GetOpInfo(master, self.family)
		row.update({
			'source': 'embedded',
			# Group membership uses the type. The OP Create DAT sorts by op_name.
			'menu': {'key': op_type, 'name': str(resolved.get('op_name') or master.name),
			         'label': str(resolved.get('op_label') or self._derived_label(master.name)), 'category': ''},
			'derivedLabel': self._derived_label(master.name),
			'derivedGroup': groups.get(op_type.lower()) or groups.get(master.name.lower()) or '',
			'version': str(resolved.get('op_version') or ''),
			'storedIn': 'in the FamManifest inside the operator',
			'help': {'written': sum(1 for p in pars if p.help), 'total': len(pars)},
			'details': paths,
		})
		if paths:
			row['problems'].append(('error', 'Path on this computer'))
		self._add_metadata_problems(row, broken)
		return row

	def _folder_row(self, key, entry, groups, versions, master=None):
		name = self._file_name(entry['path'])
		target = self._folder_target(entry)
		info, locked = {}, ''
		try:
			info = target.load().get('OpInfo') or {}
		except EditRefused as e:
			locked = str(e)
		op_type = str(info.get('op_type') or (self._type_of(master) if master else name))
		row = self._row('folder:' + key, op_type, info, locked)
		row.update({
			'source': 'patched' if master else 'folder',
			# Keep the raw category even while a saved mapping currently overrides it.
			'menu': {'key': op_type if op_type.lower() == key.lower() else key,
			         'name': str(info.get('op_name') or key),
			         'label': self.registry.OpManager._sanitize_label(row['label']) if row['label'] else self._derived_label(key),
			         'category': entry.get('category') or ''},
			'derivedLabel': self._derived_label(name),
			'derivedGroup': groups.get(key) or entry.get('category') or '',
			'version': str(info.get('op_version') or entry.get('version') or ''),
			'storedIn': target.describe(),
			'file': entry['path'].replace('\\', '/'),
		})
		if versions.get(name.lower(), 1) > 1:
			row['problems'].append(('warning', '%d versions in the folder' % versions[name.lower()]))
		self._add_metadata_problems(row, bool(locked))
		return row

	def _row(self, row_id, op_type, info, locked):
		row = {'id': row_id, 'type': op_type, 'locked': locked, 'file': '', 'help': None,
		       'problems': [], 'details': []}
		row.update({field: shown(field, info) for field in (*FIELDS, *PLATFORMS)})
		return row

	def _add_metadata_problems(self, row, broken):
		if broken:
			row['problems'].append(('error', 'Manifest is not valid JSON'))
		elif not row['locked']:
			if not row['summary']:
				row['problems'].append(('warning', 'No summary'))
			if not row['words']:
				row['problems'].append(('warning', 'No search words'))
			if row['help'] and row['help']['written'] < row['help']['total']:
				row['problems'].append(
					('warning', '%d without help' % (row['help']['total'] - row['help']['written'])))

	def _machine_paths(self, master):
		"""Parameters inside a master that point at a file with an absolute path."""
		found = []
		for child in master.findChildren():
			for par_name in ('file', 'externaltox'):
				par = getattr(child.par, par_name, None)
				if par is None or par.mode != ParMode.CONSTANT or not par.val:
					continue
				value = str(par.val).replace('\\', '/')
				if value.startswith('/') or value[1:3] == ':/':
					found.append('%s: %s' % (child.path[len(master.path) + 1:], value))
		return found

# endregion

# region Writing

	def Apply(self, edits):
		"""
		Write a list of edits: {id, field, value, expected} or, for one parameter,
		{id, field: 'help' or 'kept', parameter, value, expected}. Kept can have `child`, the
		path of an operator inside the master. Its values are the keys of OperatorRetain.KEPT.

		Everything is checked before anything is written, so a list is written as a
		whole or not at all. `expected` is the value the page showed. If the live value
		is different, someone else changed it and the edit is refused.

		Returns the changes as a list restore() can undo.
		"""
		targets, manifests, helps = {}, {}, []      # ParRetain has the key (row id, 'kept')
		for edit in edits:
			row_id, field = edit['id'], edit['field']
			value = ' '.join(str(edit['value']).split())
			if field == 'help':
				par = self._parameter(row_id, edit['parameter'])
				expect(par.help or '', edit['expected'], edit['parameter'])
				helps.append((par, str(edit['value']).strip()))
				continue
			if field == 'kept':
				master, key = self._existing_master(row_id), (row_id, 'kept')
				if key not in targets:
					self._target(row_id)      # creates the manifest if there is none
					targets[key] = self._rules(master)
					manifests[key] = targets[key].load()
				retain, child = self._retain(master, manifests[key]), edit.get('child', '')
				expect(retain.Kept(child, edit['parameter']), edit['expected'], edit['parameter'])
				retain.Set(child, edit['parameter'], value)
				continue
			if field not in FIELDS and field not in PLATFORMS:
				raise EditRefused('Unknown field %s.' % field)
			if row_id not in targets:
				targets[row_id] = self._target(row_id)
				manifests[row_id] = targets[row_id].load()
			info = manifests[row_id].setdefault('OpInfo', {})
			expect(shown(field, info), edit['expected'], plain_name(row_id))
			set_field(info, field, value)

		changes = []
		try:
			for row_id, target in targets.items():
				target.save(manifests[row_id], changes)
			for par, value in helps:
				if (par.help or '') != value:
					changes.append(HelpChange(par.owner, par.name, par.help or '', value))
					changes[-1].write(value)
		except Exception as e:
			restore(changes, True)
			raise EditRefused('Nothing was saved: %s' % e)
		return changes

	def RefreshFamily(self):
		"""Make the registry, the operator menu and its search pick up changed metadata."""
		folder = self.ext.Properties.get('operators_folder')
		# TDFam registries predate the manifest index.
		if hasattr(self.files, 'invalidate_manifest_index'):
			self.files.invalidate_manifest_index(self.name)
		if folder and os.path.isdir(folder):
			self.files.refresh_cache(self.name, folder)
		else:
			self.files.refresh_search_words_cache(self.name)
		menu = self.family.op('fam_create')
		if menu:
			menu.cook(force=True)
		self.registry.ext.OpFamRegistryExt.global_ui_injector.refresh_after_deploy(self.name)
		self.registry.ext.OpFamRegistryExt.rebuildSummaries()

# endregion

# region Looking things up

	def Locate(self, row_id):
		"""The master of an embedded operator, or the absolute path of a folder file."""
		if row_id.startswith('embedded:'):
			return self._existing_master(row_id)
		return os.path.abspath(self._existing_entry(row_id)['path'])

	def _masters(self):
		comp = self.ext.operators_comp
		return [c for c in comp.findChildren(maxDepth=1) if c.OPType != 'annotateCOMP'] if comp else []

	def _master(self, row_id):
		if not row_id.startswith('embedded:'):
			return None
		return next((m for m in self._masters() if m.name == plain_name(row_id)), None)

	def _existing_master(self, row_id):
		master = self._master(row_id)
		if master is None:
			raise EditRefused('%s is no longer embedded in the family.' % plain_name(row_id))
		return master

	def _existing_entry(self, row_id):
		entry = self._folder_entries().get(plain_name(row_id))
		if entry is None:
			raise EditRefused('%s is no longer in the folder.' % plain_name(row_id))
		return entry

	def _parameter(self, row_id, name):
		for par in self._documented_pars(self._existing_master(row_id)):
			if par.tupletName == name:
				return par
		raise EditRefused('%s has no parameter %s any more.' % (plain_name(row_id), name))

	def _target(self, row_id):
		if row_id.startswith('folder:'):
			return self._folder_target(self._existing_entry(row_id))
		master = self._existing_master(row_id)
		if not master.isCOMP:
			raise EditRefused('%s is not a COMP, so it cannot hold a manifest.' % master.name)
		if not (master.op('FamManifest/OpInfo') and master.op('FamManifest/ParRetain')):
			self.registry.OpManager._validate_manifest(self.family, master, display_name=master.name)
		return DatTarget(master.op('FamManifest/OpInfo'), master.name)

	def _rules(self, master):
		return RulesTarget(master.op('FamManifest/ParRetain'), master.name)

	def _retain(self, master, rules):
		return self.retain.OperatorRetain(master, rules, self.helpers, EditRefused)

	def _folder_target(self, entry):
		"""The JSON that holds the metadata of a folder file, in the order the registry looks."""
		tox = entry['path']
		name = self._file_name(tox)
		sidecar = tox[:-len('.tox')] + '.json'
		if not os.path.isfile(sidecar):
			root = self.ext.Properties.get('operators_folder') or ''
			for folder in (os.path.dirname(tox), root):
				shared = os.path.join(folder, 'manifest.json')
				if os.path.isfile(shared):
					try:
						known = parse_manifest(read_text(shared), shared)
					except EditRefused:
						continue
					if name.lower() in known:
						return FileTarget(shared, key=name.lower())
		# A new file starts with what the registry would otherwise make up from the file
		# name in lowercase, so that the type keeps its capitals
		starter = {'fam_version': str(self.family.par.Version.eval())}
		if entry.get('version'):
			starter['op_version'] = entry['version']
		starter.update({'op_fam': self.name, 'op_type': name, 'op_name': tdu.base(name),
		                'op_label': self._derived_label(name)})
		return FileTarget(sidecar, starter=starter)

	def _folder_entries(self):
		return dict(self.ext.Properties.get('folder_cache') or {})

	def _file_name(self, path):
		filename = os.path.basename(path)
		return self.files._parse_tox_info(self.ext, filename)[0] or filename[:-len('.tox')]

	def _count_files(self):
		"""{operator name in lowercase: number of .tox files}"""
		counts = {}
		root = self.ext.Properties.get('operators_folder')
		if not root or not os.path.isdir(root):
			return counts
		for folder in [root] + [e.path for e in os.scandir(root) if e.is_dir()]:
			for filename in os.listdir(folder):
				if filename.endswith('.tox'):
					name = self._file_name(filename).lower()
					counts[name] = counts.get(name, 0) + 1
		return counts

	def _type_of(self, master):
		dat = master.op('FamManifest/OpInfo') if master.isCOMP else None
		if dat:
			try:
				op_type = parse_manifest(dat.text, master.name).get('op_type')
			except EditRefused:
				op_type = None
			if op_type:
				return str(op_type)
		return tdu.base(master.name) if master.isCOMP else master.name

	def _documented_pars(self, comp):
		"""One parameter per tuplet, and only the first block of a sequence: they share their help."""
		pars, seen = [], set()
		for par in comp.customPars:
			block = getattr(par, 'sequenceBlock', None)
			if par.style == 'Header' or par.tupletName in seen or (block is not None and block.index > 0):
				continue
			seen.add(par.tupletName)
			pars.append(par)
		return pars

	def _derived_label(self, name):
		label = ' '.join(w.capitalize() for w in name.split('_'))
		return self.registry.OpManager._sanitize_label(label)

	def _group_index(self):
		index = {}
		for group, operators in (self.ext.Config.get('group_mapping') or {}).items():
			for name in operators:
				index[str(name).lower().replace(' ', '_')] = str(group)
		return index

# endregion


RULES = ('Shortcuts', 'StateRetain')


def validate_rules(document):
	"""Validate the shape the registry consumes, leaving extra per-action and per-path data intact."""
	def mapping(value, title):
		if not isinstance(value, dict) or any(not isinstance(k, str) or not k.strip() for k in value):
			raise EditRefused('%s needs an object with nonempty names.' % title)
		return value

	def patterns(value, title):
		if not isinstance(value, list) or not all(isinstance(s, str) and s.strip() for s in value):
			raise EditRefused('%s needs a list of names or patterns.' % title)

	if not isinstance(document, dict) or set(document) != set(RULES):
		raise EditRefused('Include both Shortcuts and StateRetain.')
	for key, action in mapping(document['Shortcuts'], 'Shortcuts').items():
		target = action.get('callback') if isinstance(action, dict) else action
		if not isinstance(target, str) or not target.strip():
			raise EditRefused('Give %s a parameter or callback.' % key)
	for path, entry in mapping(document['StateRetain'], 'StateRetain').items():
		mapping(entry, path)
		for kind in ('storage', 'dats'):
			if kind in entry:
				patterns(entry[kind], '%s %s' % (path, kind))
		for name, rules in mapping(entry.get('extensions', {}), '%s extensions' % path).items():
			patterns(rules, name)


def manifest_rules(master):
	if not master.isCOMP:
		raise EditRefused('Only a COMP can hold a manifest.')
	result = {}
	for name in RULES:
		dat = master.op('FamManifest/' + name)
		result[name] = parse_manifest(dat.text, name) if dat else {}
	return result


class Manifest:
	"""The two editable rule sets. Resolve .tox overrides only when this tab opens."""

	def __init__(self, store, row_id):
		self.store, self.row_id = store, row_id
		self.file = self.target = self.master = None
		self.external, self.packed = {}, {}
		self.warning = ''
		if row_id.startswith('folder:'):
			entry = store._existing_entry(row_id)
			self.target = store._folder_target(entry)
			self.external = self.target.load()
			self.file = store.operator_file.OperatorFile(store, entry['path'])
			self.binary = store.operator_file.read_bytes(self.file.path)
			with store.operator_file.LoadedFile(self.binary, self.file.name, store.refused) as master:
				self.internal = manifest_rules(master)
				self.op_type = store._type_of(master) if master.op('FamManifest/OpInfo') else ''
			self.op_type = self.op_type or (self.external.get('OpInfo') or {}).get('op_type') or store._file_name(entry['path'])
			self.packed = {name: list(entries) for name, entries in self.internal.items() if entries}
			if self.packed:
				self.warning = self.file.Describe()['warning']
			identity = [self.file.path, hashlib.sha256(self.binary).hexdigest(), self.target.path, self.target.key]
		else:
			self.master = store._existing_master(row_id)
			self.internal = manifest_rules(self.master)
			self.op_type = store._type_of(self.master)
			identity = [self.master.id, self.master.path]
		self.document = {}
		for name in RULES:
			defaults = self.external.get(name, {})
			if not isinstance(defaults, dict):
				raise EditRefused('%s in %s needs a JSON object.' % (name, self.target.path))
			self.document[name] = {**defaults, **self.internal[name]}
		validate_rules(self.document)
		key = [store.family.id, store.name, identity, self.op_type, self.document]
		self.stamp = hashlib.sha256(json.dumps(key, ensure_ascii=False).encode()).hexdigest()

	def describe(self):
		return dict(id=self.row_id, stamp=self.stamp, document=self.document, packed=self.packed,
		            warning=self.warning, location=self.target.describe() if self.target else 'in FamManifest')

	def _file_edits(self, document, confirmed, changes):
		# Keep existing internal keys in the file. New keys live in the JSON.
		manifest = dict(self.external)
		inside = {}
		for name in RULES:
			before, after = self.document[name], document[name]
			inside[name] = {k: after[k] for k in self.internal[name] if k in after}
			if before == after:
				continue
			defaults = dict(self.external.get(name, {}))
			for key in before.keys() - after.keys():
				defaults.pop(key, None)  # deleting an override must not uncover a default
			defaults.update({k: v for k, v in after.items() if k not in inside[name]})
			if defaults or name in manifest:
				manifest[name] = defaults
		if inside != self.internal:
			if not confirmed:
				raise EditRefused('Confirm rewriting the rules stored inside %s.' % self.file.name)
			self.file.WriteRules(self.binary, inside, changes)
		if self.target.load() != self.external:
			raise EditRefused('The JSON changed during this edit. Reload before saving.')
		self.target.save(manifest, changes)

	def _dat_edits(self, document, changes):
		self.store._target(self.row_id)  # legacy masters may still need a FamManifest
		manifest = self.master.op('FamManifest')
		for name, data in document.items():
			if self.document[name] == data:
				continue
			dat = manifest.op(name)
			if not dat:
				dat = manifest.create(textDAT, name)
				dat.nodeX, dat.nodeY = 0, (min((c.nodeY for c in manifest.children if c != dat), default=0) // 200 - 1) * 200
				dat.par.language = 'json'
				dat.text = '{}'
			RulesTarget(dat, self.master.name, name).save(data, changes)

	def save(self, document, expected, confirmed=False):
		if self.stamp != expected:
			raise EditRefused('The manifest changed in TouchDesigner or on disk. Reload before saving.')
		validate_rules(document)
		changes = []
		if document == self.document:
			return changes
		try:
			if self.file:
				self._file_edits(document, confirmed, changes)
			else:
				self._dat_edits(document, changes)
			if self.document['Shortcuts'] != document['Shortcuts']:
				refresh_shortcuts(self.store, self.op_type, document['Shortcuts'], changes)
		except Exception as exc:
			restore(changes, True)
			raise EditRefused('Could not save the manifest. %s' % exc) from exc
		return changes


def refresh_shortcuts(store, op_type, actions, changes):
	"""Registered shortcuts otherwise keep the first binding until the family is reinstalled."""
	manager = getattr(store.registry, 'ShortcutManager', None)
	if not hasattr(getattr(manager, 'shortcutDict', None), 'getRaw'):
		return
	change = ShortcutChange(store.registry, (store.name, op_type), actions)
	if change.before != actions:
		changes.append(change)
		change.write(actions)


class ShortcutChange:
	def __init__(self, registry, key, actions):
		self.registry, self.key, self.after = registry, key, actions
		self.before = self.read()

	def read(self):
		if not self.registry.valid:
			return None
		raw = self.registry.ShortcutManager.shortcutDict.getRaw()
		return {key: values[self.key] for key, values in raw.items() if self.key in values}

	def write(self, actions):
		manager = self.registry.ShortcutManager
		current = manager.shortcutDict
		data = {key: dict(values) for key, values in current.getRaw().items()}
		for values in data.values():
			values.pop(self.key, None)
		for shortcut, action in actions.items():
			data.setdefault(shortcut, {})[self.key] = action
		manager.shortcutDict = type(current)({k: v for k, v in data.items() if v})
		manager._persist()


class DatTarget:
	"""The OpInfo DAT of an embedded master."""

	def __init__(self, dat, name):
		self.dat = dat
		self.name = name

	def load(self):
		return {'OpInfo': parse_manifest(self.dat.text, 'The manifest of %s' % self.name)}

	def save(self, manifest, changes):
		before = self.dat.text
		if parse_manifest(before, self.name) != manifest['OpInfo']:
			changes.append(DatChange(self.dat, before, json.dumps(manifest['OpInfo'], indent=4)))
			changes[-1].write(changes[-1].after)


class RulesTarget:
	"""One JSON rule DAT of an embedded master. Without one there are no rules."""

	def __init__(self, dat, name, section='ParRetain'):
		self.dat = dat
		self.name = name
		self.section = section

	def load(self):
		return parse_manifest(self.dat.text, '%s of %s' % (self.section, self.name)) if self.dat else {}

	def save(self, rules, changes):
		if self.load() != rules:
			changes.append(DatChange(self.dat, self.dat.text, json.dumps(rules, indent=4)))
			changes[-1].write(changes[-1].after)


class FileTarget:
	"""A JSON file next to a .tox, or one entry of a shared manifest.json."""

	def __init__(self, path, key=None, starter=None):
		self.path = path
		self.key = key
		self.starter = starter or {}

	def describe(self):
		name = os.path.basename(self.path)
		return 'in ' + name if os.path.isfile(self.path) else 'in %s, created with the first edit' % name

	def load(self):
		if not os.path.isfile(self.path):
			return {}
		return self.parse(read_text(self.path))

	def parse(self, text):
		data = parse_manifest(text, os.path.basename(self.path))
		entry = (data.get(self.key) or {}) if self.key else data
		if not isinstance(entry, dict) or not isinstance(entry.get('OpInfo', {}), dict):
			raise EditRefused('Check the manifest entry in %s. Expected a JSON object.' % self.path)
		return entry

	def save(self, manifest, changes):
		if self.load() == manifest:
			return
		before = None
		if os.path.isfile(self.path):
			before = read_text(self.path)
			data = manifest
			if self.key:
				data = parse_manifest(before, self.path)
				data[self.key] = manifest
		elif any(manifest.get('OpInfo', {}).values()) or any(manifest.get(name) for name in RULES):
			data = dict(manifest, OpInfo=dict(self.starter, **manifest.get('OpInfo', {})))
		else:
			return
		changes.append(FileChange(self.path, before, json.dumps(data, indent=4)))
		changes[-1].write(changes[-1].after)


class DatChange:

	def __init__(self, dat, before, after):
		self.dat, self.before, self.after = dat, before, after

	def read(self):
		return self.dat.text if self.dat.valid else None

	def write(self, text):
		self.dat.text = text


class HelpChange:

	def __init__(self, owner, par_name, before, after):
		self.owner, self.par_name, self.before, self.after = owner, par_name, before, after

	def read(self):
		par = self.owner.par[self.par_name] if self.owner.valid else None
		return None if par is None else par.help or ''

	def write(self, text):
		self.owner.par[self.par_name].help = text


class FileChange:
	"""`before` is None when the file did not exist."""

	def __init__(self, path, before, after):
		self.path, self.before, self.after = path, before, after

	def read(self):
		return read_text(self.path) if os.path.isfile(self.path) else None

	def write(self, text):
		if text is None:
			os.remove(self.path)
			return
		temporary = self.path + '.tmp'
		with open(temporary, 'w', encoding='utf-8') as f:
			f.write(text)
		os.replace(temporary, self.path)


def restore(changes, is_undo):
	"""
	Undo or redo changes from Apply(). A value that was changed again since then is
	left alone. Returns how many were left alone.
	"""
	skipped = 0
	for change in (reversed(changes) if is_undo else changes):
		current, wanted = (change.after, change.before) if is_undo else (change.before, change.after)
		if change.read() == current:
			change.write(wanted)
		else:
			skipped += 1
	return skipped
