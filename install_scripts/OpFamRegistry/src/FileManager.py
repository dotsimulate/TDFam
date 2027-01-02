"""
File-based operator loading for opfam-create.

Handles loading operators from external .tox files, with caching and
version comparison against embedded operators.
"""

import os
import re
import json

from RegistryHelpers import platform_flags


def folder_state(folder):
	"""
	Names, dates and sizes of the files refresh_cache reads: .tox and .json, one category deep.
	Two equal states mean there is nothing new to read. Without a folder it is empty.
	"""
	def scan(path):
		files, folders = [], []
		try:
			with os.scandir(path) as entries:
				for entry in entries:
					if entry.is_dir():
						folders.append(entry.path)
					elif entry.name.endswith(('.tox', '.json')):
						stat = entry.stat()
						files.append((entry.path, stat.st_mtime_ns, stat.st_size))
		except (OSError, ValueError):
			pass	# not there, removed while it was read, or not a path at all
		return files, folders

	if not folder:
		return []
	files, folders = scan(folder)
	for category in folders:
		files += scan(category)[0]
	return sorted(files)


class FileManager:
	"""
	Manages loading operators from external .tox files.

	Supports:
	- Folder scanning and caching
	- Version parsing from filenames
	- Resolution between embedded and file-based operators
	"""

	def __init__(self, ownerComp, registry):
		"""
		Initialize the file manager.

		Args:
			ownerComp: The component that owns this extension
			registry: The OpFamRegistryExt instance
		"""
		self.ownerComp = ownerComp
		self.registry = registry
		self._search_words_cache = {}  # {family_name: {op_type_lower: [words]}}
		self._os_cache = {}  # {family_name: {op_type_lower: platform flags}}, only operators that turn one off
		self._manifest_index_cache = {}  # {family_name: (frame, manifest key, {op_type_lower: [master_op, ...]})}
		self._read_states = {}  # {family_name: (folder, folder_state when refresh_cache last read it)}

	def check_folder(self, family_name):
		"""
		Read the operators folder of a family again if its files changed since the last time.
		Called when the files matter: OP Create opens, or an operator is placed, updated or
		made from a stub. Not from a cook: it cooks fam_create.

		The Folder DAT in a family is not enough: it never notices a folder whose parent was
		missing too, it can list a new folder before the first file is in it, and it does not see
		changes inside a category or to a file that keeps its name.
		"""
		installer = self.registry.GetFamilyExt(family_name)
		if not installer:
			return
		folder = installer.Properties.get('operators_folder')
		if (str(folder or ''), folder_state(folder)) == self._read_states.get(family_name, ('', [])):
			return
		try:
			installer._refresh_folder()
		except Exception as e:
			debug(f'Could not refresh the operators folder of {family_name}: {e}')

	def check_folders(self):
		for family_name in list(self.registry.InstalledFams):
			self.check_folder(family_name)

	def refresh_cache(self, family_name, operators_folder):
		"""
		Scan external folder and build cache of available operators.
		Also loads external manifest data from per-op .json sidecars
		and folder-level manifest.json files.

		Args:
			family_name: The family name
			operators_folder: Path to folder containing .tox files
		"""
		installer = self.registry.GetFamilyExt(family_name)
		if not installer:
			return

		new_cache = {}
		# Before reading, so that a file that arrives in the meantime counts as a change.
		self._read_states[family_name] = (str(operators_folder or ''), folder_state(operators_folder))

		if not operators_folder or not os.path.isdir(operators_folder):
			installer.Properties['folder_cache'] = new_cache
			self.registry.RefreshLegacyCOMPCollection(installer.ownerComp)
			return

		# Load root-level manifest.json (covers all ops as fallback)
		root_manifest = self._load_folder_manifest(operators_folder)

		for item in os.listdir(operators_folder):
			item_path = os.path.join(operators_folder, item)

			if os.path.isdir(item_path):
				# Subfolder = category
				category_name = item
				cat_manifest = self._load_folder_manifest(item_path)
				for f in os.listdir(item_path):
					if f.endswith('.tox'):
						name, version = self._parse_tox_info(installer, f)
						if name:
							key = name.lower()
							sidecar = self._load_sidecar_json(item_path, f)
							manifest_data = sidecar or cat_manifest.get(key) or root_manifest.get(key)
							entry = {
								'path': os.path.join(item_path, f),
								'version': version,
								'category': category_name,
								'manifest': manifest_data
							}
							optype_key = (((manifest_data or {}).get('OpInfo') or {}).get('op_type') or '').lower()
							self._keep_newest(new_cache, optype_key if optype_key else key, entry)

			elif item.endswith('.tox'):
				# Loose file = no category
				name, version = self._parse_tox_info(installer, item)
				if name:
					key = name.lower()
					sidecar = self._load_sidecar_json(operators_folder, item)
					manifest_data = sidecar or root_manifest.get(key)
					entry = {
						'path': os.path.join(operators_folder, item),
						'version': version,
						'category': None,
						'manifest': manifest_data
					}
					optype_key = (((manifest_data or {}).get('OpInfo') or {}).get('op_type') or '').lower()
					self._keep_newest(new_cache, optype_key if optype_key else key, entry)

		installer.Properties['folder_cache'] = new_cache
		self.refresh_search_words_cache(family_name, folder_cache_override=new_cache)
		self.registry.RefreshLegacyCOMPCollection(installer.ownerComp)

	def _keep_newest(self, cache, key, entry):
		"""
		Put a file entry in the cache unless a higher version is already there.
		A folder can hold several versions of one operator, e.g. after a release is
		unpacked over the previous one. Files without a version rank lowest.
		"""
		current = cache.get(key)
		if current:
			current_version = self._parse_version(current['version']) or ()
			if current_version > (self._parse_version(entry['version']) or ()):
				return
		cache[key] = entry

	def refresh_search_words_cache(self, family_name, folder_cache_override=None):
		"""
		Build {op_type_lower: [search_words]} from folder_cache manifests and
		embedded op FamManifest/OpInfo. Stored on self._search_words_cache
		under family_name.

		The same pass keeps the Windows and Mac flags of the operators whose
		OpInfo.os_compatible turns a platform off, for GetOsCompatible.
		"""
		installer = self.registry.GetFamilyExt(family_name)
		if not installer:
			return

		search_words = {}
		os_flags = {}

		def _note_os(op_type, opinfo):
			flags = platform_flags(opinfo.get('os_compatible'))
			if op_type and not all(flags.values()):
				os_flags[op_type.lower()] = flags

		def _merge(op_type, words):
			"""Union-merge preserving order; skips no-ops."""
			if not op_type or not words:
				return
			key = op_type.lower()
			existing = search_words.setdefault(key, [])
			for w in words:
				if w not in existing:
					existing.append(w)

		folder_cache = folder_cache_override if folder_cache_override is not None \
			else installer.Properties.get('folder_cache', {})
		for key, entry in (folder_cache or {}).items():
			opinfo = (entry.get('manifest') or {}).get('OpInfo', {})
			words = self._normalize_search_words(opinfo.get('search_words'))
			_merge(opinfo.get('op_type') or key, words)
			_note_os(opinfo.get('op_type') or key, opinfo)

		custom_ops = installer.operators_comp
		if custom_ops:
			for manifest in custom_ops.findChildren(tags=['<MANIFEST>'], maxDepth=2):
				opinfo_dat = manifest.op('OpInfo')
				if not opinfo_dat:
					continue
				try:
					opinfo = json.loads(opinfo_dat.text)
				except Exception:
					continue
				words = self._normalize_search_words(opinfo.get('search_words'))
				_merge(opinfo.get('op_type') or manifest.parent().name, words)
				_note_os(opinfo.get('op_type') or manifest.parent().name, opinfo)

		self._search_words_cache[family_name] = search_words
		self._os_cache[family_name] = os_flags

	def GetSearchWords(self, family_name):
		"""Return {op_type_lower: [words]} for the family (empty dict if none)."""
		return self._search_words_cache.get(family_name, {})

	def GetOsCompatible(self, family_name):
		"""
		Return the Windows and Mac flags the OP Create menu applies besides the
		os_incompatible table, as (family flags, {op_type_lower: flags}).

		The family's flags are family_info.os_compatible, an operator's are
		OpInfo.os_compatible. Flags are {'windows': 0 or 1, 'mac': 0 or 1}. Only
		operators that turn a platform off are listed, with the family's flags applied.
		"""
		if family_name not in self._os_cache:
			self.refresh_search_words_cache(family_name)
		family = platform_flags(self.registry.getFamilyInfo(family_name).get('os_compatible'))
		own = self._os_cache.get(family_name, {})
		return family, {op_type: platform_flags(family, flags) for op_type, flags in own.items()}

	def _normalize_search_words(self, raw):
		"""Accept list or comma/space-separated string; return lowercased list."""
		if not raw:
			return []
		if isinstance(raw, str):
			parts = re.split(r'[,\s]+', raw)
		elif isinstance(raw, (list, tuple)):
			parts = raw
		else:
			return []
		return [str(p).strip().lower() for p in parts if str(p).strip()]

	def _load_folder_manifest(self, folder_path):
		"""
		Load a manifest.json from a folder. Keys are normalized op names.

		Returns:
			dict: keyed by op name, values are {OpInfo, ParRetain, Shortcuts}
		"""
		manifest_path = os.path.join(folder_path, 'manifest.json')
		if os.path.isfile(manifest_path):
			try:
				with open(manifest_path, 'r') as f:
					return json.load(f)
			except Exception as e:
				print(f"Error loading {manifest_path}: {e}")
		return {}

	def _load_sidecar_json(self, folder_path, tox_filename):
		"""
		Load a per-op sidecar JSON file matching a .tox filename.
		e.g. cook_bar_v0.1.1.tox -> cook_bar_v0.1.1.json

		Returns:
			dict: {OpInfo, ParRetain, Shortcuts} or None
		"""
		json_filename = tox_filename[:-4] + '.json'
		json_path = os.path.join(folder_path, json_filename)
		if os.path.isfile(json_path):
			try:
				with open(json_path, 'r') as f:
					return json.load(f)
			except Exception as e:
				print(f"Error loading sidecar {json_path}: {e}")
		return None

	def _parse_tox_info(self, installer, filename):
		"""
		Parse operator name and version from .tox filename.

		Uses configurable naming_convention regex from Properties.
		Pattern should have two capture groups: (name, version)
		A name it does not match is also read as name_v1.2.0.tox or name_1.2.0.tox, since an
		operator name cannot hold the dots of a version.

		Args:
			installer: The OpFamCreateExt instance
			filename: The .tox filename

		Returns:
			tuple: (name, version) or (None, None) if invalid
		"""
		# Get configurable pattern from Properties
		pattern = installer.Properties.get('naming_convention')

		for candidate in (pattern, r'(.+?)_v?(\d+\.\d+\.\d+)\.tox$'):
			match = re.match(candidate, filename) if candidate else None
			if match:
				return (match.group(1), match.group(2))

		if filename.endswith('.tox'):
			return (filename[:-4], None)

		return (None, None)

	def _parse_version(self, ver_string):
		"""
		Parse version string to tuple for comparison.

		Args:
			ver_string: Version string like "1.2.3"

		Returns:
			tuple: (1, 2, 3) or None if invalid
		"""
		if not ver_string:
			return None
		try:
			return tuple(int(x) for x in ver_string.split('.'))
		except:
			return None

	def _get_manifest_version(self, master):
		"""Return OpInfo.op_version of an embedded master as a tuple, or None if it has none."""
		opinfo_dat = master.op('FamManifest/OpInfo') if master.isCOMP else None
		if not opinfo_dat:
			return None
		try:
			return self._parse_version(json.loads(opinfo_dat.text).get('op_version'))
		except Exception:
			return None

	def _get_manifest_index(self, family_name):
		"""Return {op_type_lower: [master_op, ...]} for the family's embedded masters.

		One pass over operators_comp, cached per family. Replaces the per-lookup deep
		manifest scan in get_operator_source(), which parsed every manifest for every
		lookup and was therefore O(masters^2) in JSON parses per cook.
		"""
		installer = self.registry.GetFamilyExt(family_name)
		custom_ops = installer.operators_comp if installer else None
		frame = absTime.frame
		cached = self._manifest_index_cache.get(family_name)
		# Lookups within one frame (all of GetMasterOps) reuse the index as is.
		if cached is not None and cached[0] == frame:
			return cached[2]
		manifests = custom_ops.findChildren(tags=['<MANIFEST>'], maxDepth=2) if custom_ops else []
		opinfos = [m.op('OpInfo') for m in manifests]
		# Masters added, deleted, replaced or retyped between frames change the key.
		key = tuple((m.id, m.parent().id, tuple(sorted(m.tags)), d.text if d else '')
			for m, d in zip(manifests, opinfos))
		if cached is not None and cached[1] == key:
			self._manifest_index_cache[family_name] = (frame, key, cached[2])
			return cached[2]

		index = {}
		if custom_ops:
			type_regex = re.compile(r'<TYPE:(.*)>')
			for manifest, opinfo_dat in zip(manifests, opinfos):
				master = manifest.parent()
				if not master or master == custom_ops:
					continue
				op_type = None
				if opinfo_dat:
					try:
						op_type = json.loads(opinfo_dat.text).get('op_type')
					except Exception:
						op_type = None
				if op_type:
					op_type = op_type.replace(family_name, '')
				else:
					for tag in manifest.tags:
						if match := type_regex.match(tag):
							op_type = match.group(1)
							break
				if not op_type:
					continue
				index.setdefault(op_type.strip().lower(), []).append(master)

		self._manifest_index_cache[family_name] = (frame, key, index)
		return index

	def invalidate_manifest_index(self, family_name=None):
		"""Drop the cached manifest index for a family (or all families)."""
		if family_name is None:
			self._manifest_index_cache.clear()
		else:
			self._manifest_index_cache.pop(family_name, None)

	def get_operator_source(self, family_name, lookup_name):
		"""
		Get operator source - embedded or file-based.
		Reads operators_folder and dynamic_refresh from the installer internally.

		Args:
			family_name: The family name
			lookup_name: Operator name or op_type to find, in any case

		Returns:
			tuple: ('embedded', op) or ('file', path) or None
		"""
		installer = self.registry.GetFamilyExt(family_name)
		if not installer:
			return None

		operators_folder = getattr(installer, 'operators_folder', None)
		dynamic_refresh = getattr(installer, 'dynamic_refresh', False)

		# Find embedded operator from operators_comp
		custom_ops = installer.operators_comp
		embedded = None
		if custom_ops:
			def _pick_highest(ops):
				"""Return the op with the highest op_version; trailing number breaks ties."""
				def _score(c):
					trailing = int(m.group(1)) if (m := re.search(r'(\d+)$', c.name)) else 0
					return (self._get_manifest_version(c) or (0, 0, 0), trailing)
				return max(ops, key=_score) if ops else None

			# Indexed manifest lookup — built once per family, reused for every lookup
			# in the cook. May return multiple masters with the same op_type; pick highest.
			manifested_ops = self._get_manifest_index(family_name).get(lookup_name.strip().lower(), [])
			manifested = _pick_highest(manifested_ops) if manifested_ops else None

			if not manifested:
				# Name-based fallback — also covers masters named 'foo1' for op_type 'foo'.
				embedded_ops = custom_ops.findChildren(name=lookup_name, maxDepth=1)
				if not embedded_ops:
					embedded_ops = [c for c in custom_ops.findChildren(maxDepth=1)
					                if tdu.base(c.name).lower() == lookup_name.lower()]
				embedded = _pick_highest(embedded_ops) if embedded_ops else None
			else:
				embedded = manifested

		# Find external .tox (file names and cache keys are compared in lowercase)
		external_info = None
		file_key = lookup_name.strip().lower()
		if dynamic_refresh and operators_folder:
			# Live scan
			found = {}
			if os.path.isdir(operators_folder):
				for f in os.listdir(operators_folder):
					if not f.endswith('.tox'):
						continue
					name, version = self._parse_tox_info(installer, f)
					if name and name.lower() == file_key:
						self._keep_newest(found, file_key, {
							'path': os.path.join(operators_folder, f),
							'version': version
						})
			external_info = found.get(file_key)
		else:
			# Use cache from Properties
			folder_cache = installer.Properties['folder_cache']
			if folder_cache:
				external_info = folder_cache.get(file_key)

		# Resolution logic
		if external_info and not embedded:
			return ('file', external_info['path'])

		if embedded and not external_info:
			return ('embedded', embedded)

		if not embedded and not external_info:
			return None

		# Both exist - check versioning
		external_version = external_info.get('version') if external_info else None

		if external_version is None:
			# External has no version -> embedded wins
			return ('embedded', embedded)

		# External has version - compare
		embedded_version = None
		if hasattr(embedded.par, 'Version'):
			embedded_version = self._parse_version(str(embedded.par.Version.eval()))
		if embedded_version is None:
			embedded_version = self._get_manifest_version(embedded)

		external_ver_tuple = self._parse_version(external_version)

		if embedded_version is None:
			# Embedded unversioned, external versioned -> use external
			return ('file', external_info['path'])

		# Both versioned - higher wins, tie goes to embedded
		if external_ver_tuple and external_ver_tuple > embedded_version:
			return ('file', external_info['path'])

		return ('embedded', embedded)
