from __future__ import annotations
from TDStoreTools import DependDict
from GlobalUIInjector import GlobalUIInjector
from TagManager import TagManager
from StubManager import StubManager
from UpdateManager import UpdateManager
from FileManager import FileManager
from OpManager import OpManager
from ShortcutManager import ShortcutManager
from RegistryHelpers import (REGISTRY_NAME, LEGACY_REGISTRY_NAME, STAND_IN_TAG, claim_shortcut, build_stand_in, platform_flags,
	get_op_type_from_manifest, resolve_op_type)

class OpFamRegistryExt:
	def __init__(self, ownerComp):
		self.ownerComp = ownerComp
		self._clear_fam_flags()
		self.RegisteredFams = DependDict({})
		self.InstalledFams = DependDict({})
		self._read_stored_families = True
		if ownerComp.storage.get('RegisteredFams') or ownerComp.storage.get('InstalledFams'):
			self._stageStoredFamilies()
		self.EventEmitter = self.ownerComp.op('eventEmitter')
		self.global_ui_injector = GlobalUIInjector(self.ownerComp, self)
		
		# Initialize Helper Systems
		self.TagManager = TagManager(self.ownerComp, self)
		self.StubManager = StubManager(self.ownerComp, self)
		self.UpdateManager = UpdateManager(self.ownerComp, self)
		self.FileManager = FileManager(self.ownerComp, self)
		self.OpManager = OpManager(self.ownerComp, self)
		self.ShortcutManager = ShortcutManager(self.ownerComp, self)

		self._dev_overwrite_mode = False
		#
		run(lambda: self.postInit(), delayFrames=1, delayRef=op.TDResources)

	def _clear_fam_flags(self):
		# makes sure TDFam has internal dev flags off
		if self.ownerComp.parent() == op('/sys'):
			return
		registry_internal_pars = self.ownerComp.op('internal_pars')
		if (tdfam_internalpars := self.ownerComp.parent().op('internal_pars')) and not registry_internal_pars.par.Dev:
			for _par in tdfam_internalpars.customPars:
				_par.val = 0

	def _stageStoredFamilies(self):
		# Older updaters write storage after the extension is initialized.
		if not self._read_stored_families:
			return
		storage = self.ownerComp.storage
		registered, installed = storage.get('PendingFamilyRestore', ({}, {}))
		registered = {**registered, **storage.get('RegisteredFams', {})}
		installed = {**installed, **storage.get('InstalledFams', {})}
		if registered or installed:
			self.ownerComp.store('PendingFamilyRestore', (registered, installed))
		self._read_stored_families = False

	def GetFamilySnapshot(self):
		"""Include owners awaiting postInit in a second replacement."""
		self._stageStoredFamilies()
		registered, installed = self.ownerComp.storage.get('PendingFamilyRestore', ({}, {}))
		return ({**registered, **self.RegisteredFams}, {**installed, **self.InstalledFams})

	def RestoreFamilies(self, snapshot=None):
		self._stageStoredFamilies()
		registered, installed = self.ownerComp.storage.get('PendingFamilyRestore', ({}, {}))
		if snapshot is not None:
			registered = {**registered, **snapshot[0]}
			installed = {**installed, **snapshot[1]}
			self.ownerComp.store('PendingFamilyRestore', (registered, installed))
		elif 'PendingFamilyRestore' not in self.ownerComp.storage:
			return
		for name, owner in registered.items():
			if not owner or not owner.valid or owner.Properties['family_name'] != name:
				continue
			if name in self.RegisteredFams and not self.ValidateFamilyOwner(name, owner):
				debug(f'Skipping restore of {name}: already registered to another owner')
				continue
			if owner.ext.OpFamExt.fam_registry != self.ownerComp:
				owner.ext.OpFamExt.fam_registry = self.ownerComp
			if name not in self.RegisteredFams:
				self.RegisterFamily(owner)
		for name, owner in installed.items():
			if owner and owner.valid and self.ValidateFamilyOwner(name, owner) and name not in self.InstalledFams:
				self.InstallFamily(owner)
		self.ownerComp.unstore('PendingFamilyRestore')

	def postInit(self):
		if not self.ownerComp.valid or self.ownerComp.path == '/sys/quiet':
			return
		# Two reinits in one frame queue this twice. The superseded instance would
		# restore into its own dicts and use up PendingFamilyRestore.
		if self.ownerComp.ext.OpFamRegistryExt is not self:
			return

		if self.ownerComp == getattr(op, 'FAMREGISTRY', None):
			self._restoreGlobalState()
		elif self.ownerComp.storage.get('post_update'):
			self._reconcile_global_registry()
			self.ownerComp.unstore('post_update')

	def _restoreGlobalState(self):
		self.RestoreFamilies()
		self.ShortcutManager.restore()
		self.ShortcutManager.enableShortcutDat()

	def _reconcile_global_registry(self):
		global_registry = self._find_global_registry()
		if not global_registry or global_registry == self.ownerComp:
			self._become_global_registry()
		elif global_registry.path == '/sys/OpFamRegistry' or not self._check_version_against(global_registry):
			self._replace_global_registry(global_registry)

	def _find_global_registry(self):
		sys_comp = op('/sys')
		by_name = [sys_comp.op(name) for name in (REGISTRY_NAME, LEGACY_REGISTRY_NAME, 'OpFamRegistry')]
		for comp in [getattr(op, 'FAMREGISTRY', None)] + by_name:
			if comp and STAND_IN_TAG not in comp.tags:
				return comp
		return None

	def _become_global_registry(self, snapshot=None, shortcuts=None, old_registry=None):
		"""Transfer state to the global copy before publishing its shortcut."""
		sys_comp = op('/sys')
		existing = sys_comp.op(REGISTRY_NAME)
		if existing and existing not in (self.ownerComp, old_registry):
			raise RuntimeError(f'Another registry occupies {existing.path}')
		if snapshot is None:
			snapshot = self.GetFamilySnapshot()
		if shortcuts is None:
			shortcuts = self.ownerComp.storage.get('ShortcutDict', {})

		legacy = sys_comp.op(LEGACY_REGISTRY_NAME)
		stand_in = None
		if not (legacy and STAND_IN_TAG in legacy.tags):
			if legacy and legacy not in (old_registry, self.ownerComp):
				raise RuntimeError(f'Another registry occupies {legacy.path}')
			stand_in = build_stand_in(self.ownerComp)

		if existing == self.ownerComp:
			new_registry = self.ownerComp
		else:
			new_registry = sys_comp.copy(self.ownerComp, name=REGISTRY_NAME + '_new')
			new_registry.allowCooking = True
			new_registry.op('internal_pars').par.Dev = False
			new_registry.op('internal_pars').par.Force = False
			td_dialogs = sys_comp.op('TDDialogs')
			if td_dialogs:
				new_registry.nodeX = td_dialogs.nodeX
				new_registry.nodeY = td_dialogs.nodeY - 200

			for key in ('post_update', 'RegisteredFams', 'InstalledFams'):
				new_registry.unstore(key)
		new_registry.store('PendingFamilyRestore', snapshot)
		new_registry.store('ShortcutDict', shortcuts)
		if old_registry:
			old_registry.destroy()
		if stand_in:
			if legacy == self.ownerComp:
				self.ownerComp.name = LEGACY_REGISTRY_NAME + '_old'
			stand_in.name = LEGACY_REGISTRY_NAME
		if new_registry != self.ownerComp:
			new_registry.name = REGISTRY_NAME
		claim_shortcut(new_registry)

		if new_registry == self.ownerComp:
			self._restoreGlobalState()
		else:
			run(lambda: self.ownerComp.destroy(), delayFrames=1, delayRef=op.TDResources)
		return new_registry

	def _replace_global_registry(self, old_registry):
		if hasattr(old_registry, 'GetFamilySnapshot'):
			snapshot = old_registry.GetFamilySnapshot()
		else:
			snapshot = (dict(old_registry.RegisteredFams), dict(old_registry.InstalledFams))
		shortcuts = old_registry.storage.get('ShortcutDict', {})
		return self._become_global_registry(snapshot, shortcuts, old_registry)

	def _check_version_against(self, other_registry):
		"""
		Compare our version against another registry.

		Args:
			other_registry: The registry to compare against.

		Returns:
			bool: True if other_registry should be kept (is >= our version),
			      False if we should replace it (we are newer).
		"""
		our_version = self._parse_version(self._get_version(self.ownerComp))
		their_version = self._parse_version(self._get_version(other_registry))

		# If we can't determine versions, keep existing
		if our_version is None:
			return True
		if their_version is None:
			return False  # We have a version, they don't - replace them

		# An older registry never replaces a newer one, so there is nothing to ask.
		if their_version[0] > our_version[0]:
			return True

		# A newer major version replaces the other registry only after the user agrees.
		if our_version[0] != their_version[0]:
			our_str = '.'.join(str(x) for x in our_version)
			their_str = '.'.join(str(x) for x in their_version)
			choice = ui.messageBox(
				'Registry Version Conflict',
				f'Multiple TDFamRegistry versions detected.\n\n'
				f'Existing: v{their_str} at {other_registry.path}\n'
				f'New: v{our_str} at {self.ownerComp.path}\n\n'
				f'Which version should be used?',
				buttons=['Use New', 'Keep Existing']
			)
			return choice != 0  # 0 = Use New (return False), 1 = Keep Existing (return True)

		# Keep existing if their version >= our version
		return their_version >= our_version

	def _get_version(self, comp):
		"""Get version string from a component."""
		if comp and hasattr(comp.par, 'Version'):
			return str(comp.par.Version.eval())
		return None

	def _parse_version(self, ver_string):
		"""
		Parse version string to tuple for comparison.

		Args:
			ver_string: Version string like '1.2.3' or 'v1.2.3'

		Returns:
			tuple: (1, 2, 3) or None if invalid.
		"""
		if not ver_string:
			return None
		try:
			ver_string = ver_string.lstrip('vV').removesuffix('f')
			return tuple(int(x) for x in ver_string.split('.'))
		except:
			return None

# region Properties

	@property
	def NumFamiliesRegistered(self):
		return len(self.RegisteredFams)

	@property
	def NumFamiliesInstalled(self):
		return len(self.InstalledFams)

# endregion Properties

# region Family Housekeeping

	def IsFamilyInstalled(self, fam_name):
		"""Public API to check if a family is installed."""
		return fam_name in self.InstalledFams

	def IsFamilyUIInstalled(self, fam_name):
		"""Public API to check if a family's UI is installed."""
		return self.global_ui_injector.is_family_installed(fam_name)

	def RefreshLegacyCOMPCollection(self, family_owner: COMP) -> None:
		"""Notify a supporting TD build after a family edit, or retry a failed handoff."""
		name = self.GetFamilyName(family_owner)
		if self.InstalledFams.get(name) == family_owner:
			self.global_ui_injector.refresh_collection(name)

	def GetFamilyName(self, family_owner):
		"""
		Get family name by owner.
		Checks installed families first, then registered.
		"""
		return family_owner.Properties['family_name']

	def GetFamilyOwner(self, fam_name):
		"""
		Get family owner by name.
		Checks installed families first, then registered.
		"""
		if fam_name in self.InstalledFams:
			return self.InstalledFams[fam_name]
		if fam_name in self.RegisteredFams:
			return self.RegisteredFams[fam_name]
		else:
			raise ValueError(f'Family {fam_name} not found in Registry')

	def GetFamilyExt(self, fam_name):
		"""
		Get family owner (OpFamExt) by name.
		Checks installed families first, then registered.
		"""
		try:
			family_owner = self.GetFamilyOwner(fam_name)
			if family_owner and hasattr(family_owner, 'ext') and hasattr(family_owner.ext, 'OpFamExt'):
				return family_owner.ext.OpFamExt
		except:
			pass
		return None

	def ValidateFamilyOwner(self, fam_name, family_owner):
		"""
		Strict check: family_owner must be registered under fam_name.
		Returns False if family_owner is None, family isn't registered, or owner mismatches.
		"""
		if family_owner is None:
			return False
		actual_owner = self.RegisteredFams.get(fam_name, None)
		if actual_owner is None:
			return False
		return actual_owner == family_owner

# endregion Family Housekeeping

# region Family Management

	def RegisterFamily(self, family_owner : OpFamCreateExt):
		return self._registerFamily(family_owner)

	def _registerFamily(self, family_owner, previous_name=None):
		self._stageStoredFamilies()
		fam_name = family_owner.Properties['family_name']
		if fam_name in self.RegisteredFams and not self._is_overwrite(fam_name, family_owner):
			debug(f'Family {fam_name} already registered. Skipping registration.')
			return False
		# Owners waiting for postInit keep their names against duplicates.
		pending = self.ownerComp.storage.get('PendingFamilyRestore', ({}, {}))[0].get(fam_name)
		if (pending is not None and pending.valid and pending != family_owner
				and pending.Properties['family_name'] == fam_name):
			debug(f'Family {fam_name} is reserved for {pending.path} until the registry restores it.')
			return False
		self._add_fam_tag(family_owner)
		self._setFamilyDict(self.RegisteredFams, fam_name, family_owner)
		if previous_name is None:
			self._refreshFamilyReferences(family_owner, fam_name, fam_name)
		else:
			self._refreshFamilyReferences(family_owner, previous_name, fam_name, masters_only=True)
		debug(f'Registered family: {fam_name}')
		self.EventEmitter.Emit('FamilyRegistered', fam_name, family_owner)
		return True

	def UnregisterFamily(self, family_owner):
		"""Unregister a family. Requires the registered owner comp."""
		fam_name = family_owner.Properties['family_name']
		if not self.ValidateFamilyOwner(fam_name, family_owner):
			debug(f'UnregisterFamily ignored: owner mismatch for {fam_name}')
			return False
		return self._unregisterByName(fam_name)

	def _unregisterByName(self, fam_name):
		"""Internal: unregister by name. Used when the owner comp is already destroyed."""
		if fam_name not in self.RegisteredFams:
			return False
		owner = self.RegisteredFams.get(fam_name)
		self._deleteItemFromFamilyDict(self.RegisteredFams, fam_name)
		debug(f'Unregistered family: {fam_name}')
		self.EventEmitter.Emit('FamilyUnregistered', fam_name)
		if fam_name in self.InstalledFams:
			debug(f'Also uninstalling family {fam_name} as part of unregistration.')
			self._uninstallByName(fam_name)
		return True

	def InstallFamily(self, family_owner):
		"""Install a family. Requires the registered owner comp."""
		fam_name = family_owner.Properties['family_name']
		if not self.ValidateFamilyOwner(fam_name, family_owner):
			debug(f'InstallFamily ignored: owner mismatch for {fam_name}')
			return False

		self._PreInstall(fam_name)

		self._setFamilyDict(self.InstalledFams, fam_name, family_owner)
		self._refreshFamilyReferences(family_owner, fam_name, fam_name)
		debug(f'Installed family: {fam_name}')
		self.global_ui_injector.install(fam_name, family_owner)
		self.EventEmitter.Emit('FamilyInstalled', fam_name, family_owner)

		self._PostInstall(fam_name)
		return True

	def UninstallFamily(self, family_owner):
		"""Uninstall a family. Requires the registered owner comp."""
		fam_name = family_owner.Properties['family_name']
		if not self.ValidateFamilyOwner(fam_name, family_owner):
			debug(f'UninstallFamily ignored: owner mismatch for {fam_name}')
			return False
		return self._uninstallByName(fam_name)

	def _uninstallByName(self, fam_name):
		"""Internal: uninstall by name. Used by unregistration cleanup."""
		if fam_name not in self.InstalledFams:
			return False
		self._PreUninstall(fam_name)
		self._deleteItemFromFamilyDict(self.InstalledFams, fam_name)
		debug(f'Uninstalled family: {fam_name}')
		self.global_ui_injector.uninstall(fam_name)
		self.ShortcutManager.unregisterOpShortcutsForFamily(fam_name)
		self.EventEmitter.Emit('FamilyUninstalled', fam_name)
		self._PostUninstall(fam_name)
		return True

	def UpdateFamilyName(self, family_owner, new_name):
		"""
		Rename a family. Uniquely among registry ops, this is allowed for
		unregistered owners so they can rename to a free name and then register.
		"""
		old_name = family_owner.Properties['family_name']

		if old_name == new_name:
			return True

		is_registered = self.ValidateFamilyOwner(old_name, family_owner)
		if new_name and new_name in self.RegisteredFams and not self.ValidateFamilyOwner(new_name, family_owner):
			debug(f'UpdateFamilyName ignored: {new_name} already registered to another owner')
			return False

		if is_registered and not self.ShortcutManager.shortcutDict:
			self.ShortcutManager.restore()

		if not new_name:
			if is_registered:
				if old_name not in self.InstalledFams:
					self.ShortcutManager.unregisterOpShortcutsForFamily(old_name)
				self._unregisterByName(old_name)
			family_owner.Properties['family_name'] = new_name
			return True

		family_owner.Properties['family_name'] = new_name
		if not is_registered:
			return self._registerFamily(family_owner, previous_name=old_name)

		was_installed = old_name in self.InstalledFams
		for fam_dict in (self.RegisteredFams, self.InstalledFams):
			if old_name in fam_dict:
				self._deleteItemFromFamilyDict(fam_dict, old_name)
				self._setFamilyDict(fam_dict, new_name, family_owner)

		self._renameFamilyShortcuts(old_name, new_name)
		self._refreshFamilyReferences(family_owner, old_name, new_name)
		if was_installed:
			self.global_ui_injector.update_family_name(old_name, new_name)

		self.EventEmitter.Emit('FamilyRenamed', old_name, new_name, family_owner)
		debug(f'Family renamed: {old_name} -> {new_name}')
		return True

	def _renameFamilyShortcuts(self, old_name, new_name):
		manager = self.ShortcutManager
		shortcuts = manager.shortcutDict.getRaw()
		for mappings in shortcuts.values():
			for family, op_type in list(mappings):
				if family == old_name:
					mappings[new_name, op_type] = mappings.pop((family, op_type))
		manager.shortcutDict = DependDict(shortcuts)
		manager._persist()

	def _refreshFamilyReferences(self, family_owner, old_name, new_name, masters_only=False):
		to_update = set()
		opcomp = family_owner.par.Opcomp.eval() if hasattr(family_owner.par, 'Opcomp') else None
		if opcomp:
			shared = any(
				owner.Properties.get('operators_comp') == opcomp
				for owner in self.RegisteredFams.values() if owner and owner.valid and owner != family_owner
			)
			if not shared:
				to_update.update(opcomp.findChildren(type=COMP, maxDepth=1))

		if old_name and not masters_only:
			to_update.update(self._placedFamilyReferences(family_owner, old_name))

		for o in to_update:
			self._rewriteOpFamilyRef(family_owner, o, old_name, new_name)

		if not masters_only:
			self.OpManager.deployManifestsToDisk(family_owner)

	def _placedFamilyReferences(self, family_owner, old_name):
		# Placed instances with manifests tagged for the old name
		root = op('/')
		for manifest in root.findChildren(type=COMP, tags=[f'<FAM:{old_name}>', '<MANIFEST>'], allTags=True):
			parent = manifest.parent()
			if parent and parent != family_owner:
				yield parent

		# Placed legacy-tagged instances (plain old_name + {type}{old_name})
		for o in root.findChildren(type=COMP, tags=[old_name]):
			if o == family_owner:
				continue
			if any(t.endswith(old_name) and t != old_name for t in o.tags):
				yield o

	def _rewriteOpFamilyRef(self, family_owner, _op, old_name, new_name):
		"""Update a single op's manifest (if any) + legacy tags to use new_name."""
		manifest = _op.op('FamManifest')
		if manifest:
			# _validate_OpInfo always overwrites op_fam from family_owner.Properties['family_name'],
			# and _tag_op strips stale <FAM:> / <TYPE:> tags before re-applying.
			OpInfo, _, _ = self.OpManager._validate_manifest(family_owner, _op, display_name=_op.name)
			self.OpManager._tag_op(family_owner, _op, OpInfo)

		if not old_name or old_name == new_name:
			return
		for tag in list(_op.tags):
			if tag.endswith(old_name):
				_op.tags.remove(tag)
				_op.tags.add(tag.removesuffix(old_name) + new_name)

	def UpdateFamilyColor(self, family_owner, new_color, old_color=None):
		"""Update family color in UI elements."""
		fam_name = family_owner.Properties['family_name']

		if not self.ValidateFamilyOwner(fam_name, family_owner):
			debug(f'UpdateFamilyColor ignored: owner mismatch for {fam_name}')
			return False

		if fam_name in self.RegisteredFams:
			self.global_ui_injector.update_family_color(fam_name, new_color, old_color=old_color)
		return True

	def UpdateFamilyIndexOrder(self, family_name, family_owner):
		if not self.ValidateFamilyOwner(family_name, family_owner):
			debug(f'UpdateFamilyIndexOrder ignored: owner mismatch for {family_name}')
			return False
		self.global_ui_injector.update_family_evals(family_name)
		return True
	
	def UpdateFamilyOpComp(self, family_name, family_owner):
		if not self.ValidateFamilyOwner(family_name, family_owner):
			debug(f'UpdateFamilyOpComp ignored: owner mismatch for {family_name}')
			return False
		self.DeployManifests(family_name, family_owner)
		return True

	def UpdateCompatibleTable(self, family_name, family_owner):
		if not self.ValidateFamilyOwner(family_name, family_owner):
			debug(f'updateCompatibleTable ignored: owner mismatch for {family_name}')
			return False
		self.global_ui_injector.update_compatible_table(family_name, family_owner)
		return True

	def onRegistryChangeCallback(self, cells, prev):
		"""This checks deletion of family owners for deregistration."""
		for idx, _cell in enumerate(cells):
			_val = _cell.val
			if _val != prev[idx] and _val == 'None':
				self._unregisterByName(prev[idx])

	def RefreshCache(self, family_name, family_owner, operators_folder):
		if not self.ValidateFamilyOwner(family_name, family_owner):
			debug(f'RefreshCache ignored: owner mismatch for {family_name}')
			return False
		self.FileManager.refresh_cache(family_name, operators_folder)

# endregion Family Management

# region Operator Management

	def manageOpClone(self, fam_name, opType, display_name):
		"""
		Modify the placed operator before it is added to the scene.
		"""
		family_owner = self.GetFamilyOwner(fam_name)
		self.FileManager.check_folder(fam_name)	# not in OpManager: Studio puts that one into older registries
		clone = self.OpManager.manageOpClone(family_owner, opType, display_name)
		return clone

	def FindOps(self, family_name,
			   type=None, name=None, path=None,
			   depth=None, maxDepth=None,
			   tags=[], allTags=False,
			   parValue=None, parExpr=None, parName=None,
			   key=None,
			   include_stubs=True, network=None):
		"""
		Find placed operators of a family. Mirrors TD's findChildren API.

		Phase 1a: Find all FamManifest COMPs tagged <FAM:name> + <MANIFEST>.
		Phase 1b: Find legacy-tagged ops (family_name + <FAM>) without manifests.
		Phase 2: Post-filter parent operators with findChildren-style params.

		Args:
			family_name: The family name to search for
			type: Filter by op_type string (e.g. 'suspect'). Resolved via
				manifest OpInfo / <TYPE:> tag / legacy {name}{family_name} tag.
			name: Filter by name pattern (fnmatch, e.g. 'agent*')
			path: Filter by path pattern (fnmatch)
			depth: Exact depth relative to network root
			maxDepth: Maximum depth relative to network root
			tags: Additional tag filters (checked on operator AND manifest)
			allTags: If True, require all tags to match
			parValue: Filter ops with a parameter matching this value
			parExpr: Filter ops with a parameter matching this expression
			parName: Parameter name to check for parValue/parExpr filters
			key: Custom filter function — key(op) must return True to include
			include_stubs: If True, include stubbed operators in results
			network: Root component to search from (defaults to /)

		Returns:
			list: Matching placed family operators
		"""
		import fnmatch as _fnmatch

		installer = self.GetFamilyExt(family_name)
		if not installer:
			return []

		search_root = network or op('/')

		def _excluded(o):
			if o == installer.ownerComp:
				return True
			if installer.ownerComp.path in o.path:
				return True
			if installer.operators_comp and installer.operators_comp.path in o.path:
				return True
			return False

		# Phase 1a: Find all manifested ops for this family
		manifests = search_root.findChildren(
			type=COMP,
			tags=[f'<FAM:{family_name}>', '<MANIFEST>'],
			allTags=True,
		)

		operators = []
		seen = set()
		for m in manifests:
			parent_op = m.parent()
			if not parent_op or parent_op in seen:
				continue
			if not include_stubs and '<STUB>' in m.tags:
				continue
			if _excluded(parent_op):
				continue
			seen.add(parent_op)
			operators.append((parent_op, m))

		# Phase 1b: Find legacy tag-based ops (no manifest deployed).
		# Legacy signature: plain `family_name` tag + `{type}{family_name}` tag on the comp.
		# If type was specified, require the exact type tag; otherwise require any
		# {X}{family_name} tag (excluding the plain family_name tag itself).
		legacy_tag_filter = [family_name, f'{type}{family_name}'] if type is not None else [family_name]
		legacy_ops = search_root.findChildren(
			type=COMP,
			tags=legacy_tag_filter,
			allTags=True,
		)
		for o in legacy_ops:
			if o in seen:
				continue
			if _excluded(o):
				continue
			if type is None:
				# Confirm a {type}{family_name} tag exists (distinct from plain family_name)
				if not any(t.endswith(family_name) and t != family_name for t in o.tags):
					continue
			seen.add(o)
			operators.append((o, None))

		# Phase 2: Apply findChildren-style filters
		results = []
		root_depth = search_root.path.rstrip('/').count('/')

		for o, manifest in operators:
			if type is not None:
				resolved_type, _ = resolve_op_type(o, family_name, self.TagManager)
				if resolved_type != type:
					continue

			if name is not None and not _fnmatch.fnmatch(o.name, name):
				continue

			if path is not None and not _fnmatch.fnmatch(o.path, path):
				continue

			if depth is not None or maxDepth is not None:
				op_depth = o.path.rstrip('/').count('/') - root_depth
				if depth is not None and op_depth != depth:
					continue
				if maxDepth is not None and op_depth > maxDepth:
					continue

			if tags:
				combined_tags = set(o.tags)
				if manifest is not None:
					combined_tags |= set(manifest.tags)
				if allTags:
					if not all(t in combined_tags for t in tags):
						continue
				else:
					if not any(t in combined_tags for t in tags):
						continue

			if parName is not None:
				if not hasattr(o.par, parName):
					continue
				if parValue is not None and getattr(o.par, parName).eval() != parValue:
					continue
				if parExpr is not None and getattr(o.par, parName).expr != parExpr:
					continue

			if key is not None and not key(o):
				continue

			results.append(o)

		return results

	def GetMasterOps(self, family_name):
		"""
		Get all available operators in a family with full metadata.

		Enumerates embedded operators (from operators_comp) and file-based
		operators (from folder_cache), reads OpInfo manifests, and merges
		with Config data (groups, OS compat, label replacements).

		Args:
			family_name: The family name to query

		Returns:
			dict: Keyed by op_type. Each value contains:
				op_type, op_name, op_label, op_version, fam_version,
				op_fam, group, source, os_compatible

			os_compatible is {'windows', 'mac', 'exclude'}. A platform is 0 when the
			family (family_info.os_compatible), the operator (OpInfo.os_compatible)
			or its row in os_incompatible turns it off.
		"""
		# Manifest index is scoped to this call: rebuilt once here, reused by every
		# get_operator_source() lookup below, dropped on exit. No staleness surface.
		self.FileManager.invalidate_manifest_index(family_name)

		installer = self.GetFamilyExt(family_name)
		if not installer:
			return {}

		# Config data
		config = installer.Config
		group_mapping = config.get('group_mapping', {})
		label_replacements = config.get('label_replacements', {})
		os_incompatible = config.get('os_incompatible', {})
		# Build lookup indexes from config
		group_index = {}
		for group_name, operators in group_mapping.items():
			for op_name in operators:
				group_index[op_name.lower().replace(' ', '_')] = group_name

		os_index = {}
		for op_name, os_data in os_incompatible.items():
			normalized = op_name.lower().replace(' ', '_')
			os_index[normalized] = {
				'windows': os_data.get('windows', 1),
				'mac': os_data.get('mac', 1),
				'exclude': os_data.get('exclude', 0),
			}

		family_os = self._familyInfoOf(installer.ownerComp).get('os_compatible')

		def os_compatible(normalized, own):
			rule = os_index.get(normalized, {})
			return dict(platform_flags(family_os, own, rule), exclude=rule.get('exclude', 0))

		# fam_version for file-based ops (no TD operator to read from)
		fam_version = None
		if hasattr(installer.ownerComp.par, 'Version'):
			fam_version = str(installer.ownerComp.par.Version.eval())

		result = {}

		# Collect all operator types from both sources. Use resolve_op_type() which
		# tries (in order): manifest OpInfo JSON -> manifest <TYPE:> tag ->
		# comp's own <TYPE:> tag -> legacy {name}{family_name} suffix tag -> comp.name.
		all_op_names = set()
		custom_ops = installer.operators_comp
		if custom_ops:
			for _op in custom_ops.findChildren(maxDepth=1):
				if hasattr(_op, 'par') and hasattr(_op.par, 'parentshortcut') and _op.par.parentshortcut.eval() == 'Annotate':
					continue
				# Primary: full resolver chain (manifest JSON -> TYPE tag -> legacy tags)
				resolved_type, _ = resolve_op_type(_op, family_name, self.TagManager)
				if resolved_type:
					all_op_names.add(resolved_type.lower())
				# Fallback: op instance name
				all_op_names.add(_op.name.lower())


		folder_cache = installer.Properties.get('folder_cache', {})
		if folder_cache:
			for name, file_info in folder_cache.items():
				# Primary: op_type from external manifest's OpInfo
				ext_opinfo = (file_info.get('manifest') or {}).get('OpInfo', {})
				if ext_opinfo.get('op_type'):
					all_op_names.add(ext_opinfo['op_type'].lower())
				# Fallback: folder_cache key (parsed from tox filename)
				all_op_names.add(name.lower())

		# Resolve once per key. A fallback instance name (tone1) must not
		# overwrite the winner for its canonical type (tone) in arbitrary set order.
		sources = {name: self.FileManager.get_operator_source(family_name, name) for name in all_op_names}
		for lookup_name, source in sources.items():
			if not source:
				continue

			normalized = lookup_name.replace(' ', '_')

			if source[0] == 'embedded':
				_op = source[1]
				op_info = self.OpManager.GetOpInfo(_op, installer.ownerComp)
				op_type = op_info.get('op_type', lookup_name)
				if op_type.lower() != lookup_name and sources.get(op_type.lower()):
					continue

				op_label = op_info.get('op_label', _op.name)
				for old, new in label_replacements.items():
					op_label = op_label.replace(old, new)

				result[op_type] = {
					'op_type': op_type,
					'op_name': op_info.get('op_name', _op.name),
					'op_label': op_label,
					'op_version': op_info.get('op_version'),
					'fam_version': op_info.get('fam_version'),
					'op_fam': op_info.get('op_fam', family_name),
					'group': op_info.get('op_group') or group_index.get(normalized) or None,
					'source': source,
					'os_compatible': os_compatible(normalized, op_info.get('os_compatible')),
					'isFilter': op_info.get('isFilter'),
				}

			elif source[0] == 'file':
				file_info = folder_cache.get(lookup_name, {})
				ext_manifest = file_info.get('manifest') or {}
				ext_opinfo = ext_manifest.get('OpInfo', {})

				op_label = ext_opinfo.get('op_label') or ' '.join(w.capitalize() for w in lookup_name.split('_'))
				op_label = self.OpManager._sanitize_label(op_label)
				for old, new in label_replacements.items():
					op_label = op_label.replace(old, new)

				group = ext_opinfo.get('op_group') or group_index.get(normalized)
				if group is None and file_info.get('category'):
					group = file_info['category']

				result[lookup_name] = {
					'op_type': ext_opinfo.get('op_type') or lookup_name,
					'op_name': ext_opinfo.get('op_name') or lookup_name,
					'op_label': op_label,
					'op_version': ext_opinfo.get('op_version') or file_info.get('version'),
					'fam_version': fam_version,
					'op_fam': family_name,
					'group': group,
					'source': source,
					'os_compatible': os_compatible(normalized, ext_opinfo.get('os_compatible')),
					'compatible_types': ext_opinfo.get('compatible_types', []),
					'isFilter': ext_opinfo.get('isFilter'),
				}

		return result

	def PlaceOp(self, family_name, target, op_type, name=None, x=None, y=None):
		"""
		Programmatically place an operator into a target COMP.
		Runs the full manifest + callback chain identical to the OP Create Dialog path.

		Args:
			family_name: The family name.
			target: The COMP to place into (OP or path string).
			op_type: Operator type name (as shown in OP Create menu).
			name: (Optional) Custom name for the placed operator.

		Returns:
			OP: The placed operator, or None if cancelled/failed.
		"""
		if isinstance(target, str):
			target = op(target)
		if not target or not target.isCOMP:
			debug(f'PlaceOp: target must be a COMP, got {target}')
			return None

		if family_name not in self.InstalledFams:
			debug(f'PlaceOp: family {family_name} is not installed')
			return None

		# Normalize lookup name
		lookup_name = op_type.lower().replace(' ', '_')
		display_name = op_type

		# 1. Run onPlaceOp callback
		result = self._PlaceOp(family_name, None, lookup_name)
		if isinstance(result, dict):
			should_place = result.get('returnValue', True)
			swapped = result.get('lookupName', lookup_name)
			if swapped != lookup_name:
				# onPlaceOp chose another operator. Its name is also what a master without a manifest is stamped with
				lookup_name = display_name = swapped
		else:
			should_place = True

		if should_place is False or should_place is None:
			return None

		# 2. Create clone in staging area via manageOpClone
		clone = self.manageOpClone(family_name, lookup_name, display_name)
		if not clone:
			debug(f'PlaceOp: failed to create clone for {op_type}')
			return None

		# 3. Copy clone into target COMP
		placed = target.copy(clone, name=name)

		# 3b. Set position if provided
		if x is not None:
			placed.nodeX = x
		if y is not None:
			placed.nodeY = y

		# 4. Clean up staging
		clone.destroy()

		# 5. Run onPostPlaceOp callback
		self._PostPlaceOp(family_name, placed)

		return placed
	
	def DeployManifests(self, family_name, family_owner):
		"""
		Deploy or redeploy manifests for a family. This is called automatically when
		"""
		#validate owner
		if not self.ValidateFamilyOwner(family_name, family_owner):
			debug(f'DeployManifests: owner mismatch for {family_name}')
			return False
		family_owner = self.GetFamilyOwner(family_name)
		if not family_owner:
			debug(f'DeployManifests: family {family_name} not found')
			return False

		return self.OpManager.deployManifests(family_owner)

# endregion Operator Management

# region Internal Helpers

	def _add_fam_tag(self, family_owner):
		if '<FAM>' not in family_owner.tags:
			family_owner.tags.add('<FAM>')

	def _is_overwrite(self, fam_name, family_owner = None):
		"""
		Check if new family can be overwritten.
		# TODO: for the future we should compare version numbers and warn if lower
		"""
		is_reinit = (fam_name in self.RegisteredFams and self.RegisteredFams[fam_name] == family_owner)
		return self._dev_overwrite_mode or is_reinit
	
	def _setFamilyDict(self, _dict, fam_name, family_owner):
		_dict.setItem(fam_name, family_owner)
		self.ownerComp.store('RegisteredFams' if _dict is self.RegisteredFams else 'InstalledFams', dict(_dict))

	def _deleteItemFromFamilyDict(self, _dict, fam_name):
		if fam_name in _dict:
			del _dict[fam_name]
			self.ownerComp.store('RegisteredFams' if _dict is self.RegisteredFams else 'InstalledFams', dict(_dict))

# endregion Internal Helpers

# region Hook Integration

	def CallHook(self, fam_name, hook_name, *args):
		"""
		Public entry point to call a specific family hook.
		Maps the external hook name (e.g. '_PlaceOp') to the internal registry helper.
		"""
		# We check if the registry has an internal helper method for this hook
		method = getattr(self, hook_name, None)
		if method and callable(method):
			return method(fam_name, *args)
		return 'nohook'

	def _dispatch_hook(self, fam_name, hook_name, info):
		"""
		Internal dispatcher for all family hooks.
		"""
		installer = self.GetFamilyExt(fam_name)
		if not installer or not hasattr(installer, 'DoCallback'):
			return None

		return installer.DoCallback(hook_name, info)

	def _get_op_type(self, comp):
		"""Read op_type from a comp's FamManifest, or return None."""
		if comp:
			manifest = comp.op('FamManifest')
			if manifest:
				return get_op_type_from_manifest(manifest)
		return None

	def _PreInstall(self, fam_name):
		info = {'about': 'Called before installation'}
		return self._dispatch_hook(fam_name, 'onPreInstall', info)

	def _PostInstall(self, fam_name):
		info = {'about': 'Called after installation'}
		return self._dispatch_hook(fam_name, 'onPostInstall', info)

	def _PreUninstall(self, fam_name):
		info = {'about': 'Called before uninstallation'}
		return self._dispatch_hook(fam_name, 'onPreUninstall', info)

	def _PostUninstall(self, fam_name):
		info = {'about': 'Called after uninstallation'}
		return self._dispatch_hook(fam_name, 'onPostUninstall', info)

	def _FilterMenu(self, fam_name, source, connect_to, dragged, op_types):
		"""What onFilterMenu returns for the wire being dragged. None lets every operator through."""
		info = {
			'source': source,
			'connectTo': connect_to,
			'op': dragged,
			'opTypes': op_types,
			'about': 'Return the operator types that fit the wire, or None for all'
		}
		result = self._dispatch_hook(fam_name, 'onFilterMenu', info)
		return result.get('returnValue') if result else None

	def _PlaceOp(self, fam_name, panelValue, lookup_name):
		info = {
			'panelValue': panelValue,
			'lookupName': lookup_name,
			'about': 'Return True to place, False to cancel+close, None for ActionOp'
		}
		result = self._dispatch_hook(fam_name, 'onPlaceOp', info)
		if result:
			result.setdefault('returnValue', True)
			return result
		return {'returnValue': True, 'panelValue': panelValue, 'lookupName': lookup_name}

	def _PostPlaceOp(self, fam_name, clone):
		info = {'clone': clone, 'about': 'Customize the placed operator'}
		return self._dispatch_hook(fam_name, 'onPostPlaceOp', info)

	def _PopMenuAction(self, fam_name, callback_name, info):
		"""Dispatch a manifest pop_menu action to the owning family's callback DAT."""
		if not callback_name:
			return None
		if info is None:
			info = {}
		info.setdefault('about', 'Called when a manifest pop_menu item is clicked')
		return self._dispatch_hook(fam_name, callback_name, info)

	def _ShortcutAction(self, fam_name, callback_name, info):
		"""Dispatch a shortcut callback to the owning family's callback DAT."""
		if not callback_name:
			return None
		if info is None:
			info = {}
		info.setdefault('about', 'Called when a shortcut with callback is triggered')
		return self._dispatch_hook(fam_name, callback_name, info)

	def rebuildSummaries(self):
		"""Rebuild the summaries table from all installed families' manifest OpInfo."""
		import json
		summ_dat = self.ownerComp.op('summaries')
		if not summ_dat:
			return

		summ_dat.clear()
		for fam_name, installer in self.InstalledFams.items():
			family_summary = self.getFamilyInfo(fam_name).get('summary', '')
			if family_summary:
				summ_dat.appendRow([fam_name, family_summary])

			fam_ext = self.GetFamilyExt(fam_name)
			if not fam_ext:
				continue

			# In-TD ops: read from embedded FamManifest/OpInfo DATs
			op_comp = fam_ext.operators_comp
			if op_comp:
				for child in op_comp.findChildren(maxDepth=1):
					manifest = child.op('FamManifest')
					if manifest and manifest.op('OpInfo'):
						try:
							opinfo = json.loads(manifest.op('OpInfo').text)
							op_label = opinfo.get('op_label', child.name)
							summary = opinfo.get('summary', '')
							if summary:
								summ_dat.appendRow([f"{fam_name} {op_label}", summary])
						except:
							pass

			# Disk-based ops: read from folder_cache (populated by FileManager.refresh_cache)
			folder_cache = installer.Properties.get('folder_cache', {})
			for key, entry in (folder_cache or {}).items():
				opinfo = (entry.get('manifest') or {}).get('OpInfo', {})
				summary = opinfo.get('summary', '')
				if summary:
					op_label = opinfo.get('op_label', key)
					summ_dat.appendRow([f"{fam_name} {op_label}", summary])

	def getFamilyInfo(self, fam_name):
		"""Read the optional family_info DAT of an installed family."""
		return self._familyInfoOf(self.InstalledFams.get(fam_name))

	def _familyInfoOf(self, installer):
		"""Read the optional family_info DAT from a family owner."""
		import json
		if not installer:
			return {}

		info = installer.par['Infocomp']
		owner = info.eval() if info is not None and info.style == 'COMP' and installer.op('TDXFamRegistry') else None
		info_dat = (owner.op('family_info') if owner else None) or installer.op('family_info')
		if not info_dat:
			return {}

		# Preferred: text DAT containing a JSON object.
		try:
			data = json.loads(info_dat.text)
			return data if isinstance(data, dict) else {}
		except:
			pass

		# Fallback: two-column table DAT: key, value. PopMenu value may be JSON.
		if getattr(info_dat, 'isTable', False):
			data = {}
			for r in range(info_dat.numRows):
				key = info_dat[r, 0].val if info_dat.numCols > 0 else ''
				if not key or key.lower() in ('key', 'name'):
					continue
				value = info_dat[r, 1].val if info_dat.numCols > 1 else ''
				if key == 'PopMenu':
					try:
						value = json.loads(value)
					except:
						value = []
				data[key] = value
			return data

		return {}

	def getFamilyPopMenuItems(self, fam_name):
		"""Get family-level PopMenu items from family_info."""
		items = self.getFamilyInfo(fam_name).get('PopMenu', [])
		return items if isinstance(items, list) else []

	def getSupportUrl(self, fam_name):
		"""Get family-level support_url from family_info."""
		return self.getFamilyInfo(fam_name).get('support_url')

	def getPopMenuItems(self, fam_name, op_type):
		"""Get pop_menu items from manifest OpInfo for an operator."""
		installer = self.InstalledFams.get(fam_name)
		if not installer:
			return []
		op_comp = installer.par.Opcomp.eval() if hasattr(installer.par, 'Opcomp') else None
		if not op_comp:
			return []
		op_name = op_type.replace(fam_name, '')
		for child in op_comp.findChildren(maxDepth=1):
			manifest = child.op('FamManifest')
			if manifest and manifest.op('OpInfo'):
				try:
					import json
					opinfo = json.loads(manifest.op('OpInfo').text)
					if opinfo.get('op_type', '') == op_name or child.name == op_name:
						return opinfo.get('pop_menu', [])
				except:
					pass
		return []

	def getDocUrl(self, fam_name, op_type):
		"""Get doc_url from manifest OpInfo for an operator, then family_info."""
		installer = self.InstalledFams.get(fam_name)
		if not installer:
			return None
		op_comp = installer.par.Opcomp.eval() if hasattr(installer.par, 'Opcomp') else None
		if op_comp:
			op_name = op_type.replace(fam_name, '')
			for child in op_comp.findChildren(maxDepth=1):
				manifest = child.op('FamManifest')
				if manifest and manifest.op('OpInfo'):
					try:
						import json
						opinfo = json.loads(manifest.op('OpInfo').text)
						if opinfo.get('op_type', '') == op_name or child.name == op_name:
							doc_url = opinfo.get('doc_url')
							if doc_url:
								return doc_url
					except:
						pass
		return self.getFamilyInfo(fam_name).get('doc_url')

	def _PreStub(self, fam_name, comp):
		info = {'comp': comp, 'opType': self._get_op_type(comp), 'about': 'Return False to skip stubbing this operator'}
		result = self._dispatch_hook(fam_name, 'onPreStub', info)
		if result:
			result.setdefault('returnValue', True)
			return result
		return {'returnValue': True, 'comp': comp}

	def _PostStub(self, fam_name, stub, original):
		info = {'stub': stub, 'original': original, 'opType': self._get_op_type(stub)}
		return self._dispatch_hook(fam_name, 'onPostStub', info)

	def _PreReplace(self, fam_name, stub):
		info = {'stub': stub, 'opType': self._get_op_type(stub), 'about': 'Return False to skip replacing this stub'}
		result = self._dispatch_hook(fam_name, 'onPreReplace', info)
		if result:
			result.setdefault('returnValue', True)
			return result
		return {'returnValue': True, 'stub': stub}

	def _PostReplace(self, fam_name, new_comp, stub, extra_info):
		info = {'newComp': new_comp, 'stub': stub, 'extraInfo': extra_info, 'opType': self._get_op_type(new_comp)}
		return self._dispatch_hook(fam_name, 'onPostReplace', info)

	def _CaptureExtraInfo(self, fam_name, comp, scenario):
		info = {'comp': comp, 'scenario': scenario, 'opType': self._get_op_type(comp), 'about': 'Return a dict of arbitrary data to preserve across stub/update'}
		result = self._dispatch_hook(fam_name, 'onCaptureExtraInfo', info)
		if result and result.get('returnValue') is not None:
			return result
		return {'returnValue': {}}

	def _PreUpdate(self, fam_name, old_comp, master):
		info = {'oldComp': old_comp, 'master': master, 'opType': self._get_op_type(old_comp), 'about': 'Return False to skip updating this operator'}
		result = self._dispatch_hook(fam_name, 'onPreUpdate', info)
		if result:
			result.setdefault('returnValue', True)
			return result
		return {'returnValue': True, 'oldComp': old_comp, 'master': master}

	def _PostUpdate(self, fam_name, new_comp, extra_info):
		info = {'newComp': new_comp, 'extraInfo': extra_info, 'opType': self._get_op_type(new_comp)}
		return self._dispatch_hook(fam_name, 'onPostUpdate', info)

	def _PreserveSpecialParams(self, fam_name, new_comp, source):
		info = {'newComp': new_comp, 'source': source, 'opType': self._get_op_type(new_comp)}
		return self._dispatch_hook(fam_name, 'onPreserveSpecialParams', info)

	def _CaptureChildrenParams(self, fam_name, comp, children_data):
		info = {'comp': comp, 'children_data': children_data, 'opType': self._get_op_type(comp), 'about': 'Modify children_data in place'}
		return self._dispatch_hook(fam_name, 'onCaptureChildrenParams', info)

	def _DeployManifest(self, fam_name, comp, OpInfo, ParRetain, Shortcuts):
		info = {'comp': comp, 'opType': OpInfo.get('op_type'), 'OpInfo': OpInfo, 'ParRetain': ParRetain, 'Shortcuts': Shortcuts}
		return self._dispatch_hook(fam_name, 'onDeployManifest', info)

# endregion Hook Integration
