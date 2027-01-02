from __future__ import annotations

import json

from RegistryHelpers import enforces_op_colors, read_op_color


class _ProjectCollections:
	"""Publish one plain-data snapshot per installed family through TD's project API."""

	def __init__(self, registry: COMP) -> None:
		self.registry = registry
		self.published: dict[str, str] = {}

	def _manifest_entry(self, family: COMP, key: str, row: dict) -> dict:
		"""Use the same winning source as OP Create, without loading a .tox or writing a DAT."""
		kind, source = row['source']
		if kind == 'embedded':
			path = source.path
			entry = {'OpInfo': self.registry.OpManager.GetOpInfo(source, family)}
			if source.isCOMP:
				for name in ('ParRetain', 'StateRetain', 'Shortcuts'):
					dat = source.op('FamManifest/' + name)
					if dat and dat.text.strip():
						try:
							entry[name] = json.loads(dat.text)
						except ValueError as exc:
							debug(f'Ignoring invalid JSON in {dat.path}: {exc}')
		else:
			path = str(source).replace('\\', '/')
			cache = family.Properties.get('folder_cache', {})
			file_info = cache.get(key, {})
			entry = dict(file_info.get('manifest') or {})

		# Old masters and files without a sidecar still have a usable menu row.
		info = dict(entry.get('OpInfo') or {})
		for field in ('op_type', 'op_name', 'op_label', 'op_version'):
			if row.get(field) is not None:
				info[field] = row[field]
		if row.get('group') is not None:
			info['op_group'] = row['group']
		info['op_fam'] = family.Properties['family_name']
		info['fam_version'] = str(family.par.Version.eval())
		entry['OpInfo'] = info
		entry['source'] = {'kind': kind, 'path': path}
		return entry

	def _snapshot(self, name: str, family: COMP) -> dict:
		config = dict(family.ExportConfig())
		if 'family_info' not in config:  # Older TDFam exports only include tables and settings.
			config['family_info'] = self.registry.ext.OpFamRegistryExt.getFamilyInfo(name)
		config.update(family_name=name, family_path=family.path, fam_version=str(family.par.Version.eval()),
		              color=list(family.Properties['color']), index=family.Properties['index'],
		              compatible_types=list(family.Properties.get('compatible_types', [])))
		masters = self.registry.GetMasterOps(name)
		manifest = {}
		for key in sorted(masters):
			row = masters[key]
			manifest[row['op_type'].lower()] = self._manifest_entry(family, key, row)
		return {'manifest': manifest, 'config': config}

	def publish(self, name: str | None = None) -> None:
		# Bundled templates and release staging copies run this DAT too.
		if not self.registry.valid or self.registry != getattr(op, 'FAMREGISTRY', None):
			return
		installed = self.registry.InstalledFams
		for key in (list(installed) if name is None else [name]):
			family = installed.get(key)
			if not family or not family.valid:
				continue
			try:
				# Detach TD dependency wrappers and nested data. Preserve group and
				# replacement order, which are both meaningful in family config.
				data = json.dumps(self._snapshot(key, family), default=lambda v: v.getRaw(), allow_nan=False)
				if self.published.get(key) == data:
					continue
				if project.registerLegacyCOMPCollection(json.loads(data)) is False:
					raise RuntimeError('registration was rejected')
				self.published[key] = data
			except Exception as exc:
				# Installation, shortcuts and programmatic placement remain usable.
				# Never try the removed OP Create dialog as an error fallback.
				self.published.pop(key, None)
				debug(f'project.registerLegacyCOMPCollection failed for {key} at {family.path}: {exc}')


class GlobalUIInjector:
	"""Global UI injector for OpFamRegistry."""
	FAMILY_TABLE_COLS = 9
	SWITCH_NAME = 'opfam_switch'
	OPEN_CHECK_NAME = 'opfam_open_execute'
	def __init__(self, ownerComp, owner : OpFamRegistryExt):
		self.ownerComp = ownerComp
		self.owner = owner
		
		# A build advertising the project API owns OP Create, even if a legacy
		# dialog happens to still be present. The FAM main-menu button is separate.
		self._collections = _ProjectCollections(ownerComp) if hasattr(project, 'registerLegacyCOMPCollection') else None
		self.menu_op = None if self._collections else op('/ui/dialogs/menu_op')
		self.nodeTable = self.menu_op.op('nodetable') if self.menu_op else None
		if self._collections:
			self._disable_dialog_size()
		
		run(lambda: self.post_init(), endFrame=True, delayRef=op.TDResources)

	def _disable_dialog_size(self) -> None:
		"""Old bundled settings bind these two controls directly to the removed window."""
		settings = self.ownerComp.op('OpFamUI/general_settings')
		if settings:
			for name in ('Winw', 'Winh'):
				par = settings.par[name]
				if par is not None and par.mode == ParMode.BIND and par.bindExpr in (
					"op('/ui/dialogs/menu_op').par.winw", "op('/ui/dialogs/menu_op').par.winh"):
					par.mode = ParMode.CONSTANT
					par.enable = 0

	def post_init(self):
		# The family template, a release staging copy and the active registry
		# all run this DAT. Only the shortcut owner may publish the menu.
		if not self.ownerComp.valid or self.ownerComp != getattr(op, 'FAMREGISTRY', None):
			return
		self.famui_manager = self.get_or_create_famui_manager()
		if int(app.build.split('.')[0]) >= 2025 and not hasattr(op, 'FNS_MAINMENUREGISTRY'):
			# A linked development suspect may predate the bundled VFS file.
			# Give a co-installed Studio time to initialize its own provider.
			run(self._adopt_after_startup, delayFrames=15, delayRef=op.TDResources)

	def install(self, family_name, family_owner):
		"""Install all required UI injections for a new family"""
		try:
			if self._collections:
				self._collections.publish(family_name)
				self._set_owner_colors(family_owner)
				return

			# 1. Per-family (Incremental)
			self.update_compatible_table(family_name, family_owner)
			self._update_colors_table(family_name, family_owner)
			self._set_owner_colors(family_owner)

			# 2. Global (Rebuild/Refresh)
			self._setup_global_inject_script()
			self._setup_family_switch()
			self._setup_global_panel_execute()
			self._setup_open_check()
			self.update_family_evals()
			self._update_family_table_size()
			self._setup_last_node_type()
			self._modify_launch_menu()
			self._modify_create_node()
			self._modify_search_exec()
			self._setup_popmenu_callbacks()
			self._setup_helptext_chain()
			self._setup_keyboard_nav()

		except Exception as e:
			debug(f'Error installing UI for family {family_name}: {e}')
			import traceback
			debug(traceback.format_exc())

	def uninstall(self, family_name):
		"""Uninstall UI injections for a specific family"""
		if self._collections:
			# TD has proposed registration only. Forget the snapshot so reinstall
			# publishes again, without inventing a native removal message.
			self._collections.published.pop(family_name, None)
			return
		try:
			menuOp = self.menu_op
			nodeTable = self.nodeTable

			# 1. Per-family cleanup
			if not self.owner.InstalledFams:
				self._cleanup_family_switch()
				if nodeTable.op('inject_opfam_registry'):
					nodeTable.op('inject_opfam_registry').destroy()
				if menuOp.op('opfam_panel_execute'):
					menuOp.op('opfam_panel_execute').destroy()
				if menuOp.op(self.OPEN_CHECK_NAME):
					menuOp.op(self.OPEN_CHECK_NAME).destroy()
				self._cleanup_popmenu_callbacks()
				self._cleanup_helptext_chain()

			families_op = nodeTable.op('families')
			if families_op:
				menuOp.op('families/family').click(0,0)
				families_op.bypass = False

			if menuOp.op(f'{family_name}_panel_execute'):
				menuOp.op(f'{family_name}_panel_execute').destroy()
			
			# Remove from colors table
			colors_table = menuOp.op('colors')
			if colors_table:
				for i in range(colors_table.numRows):
					if colors_table[i, 0].val == f"'{family_name}'":
						colors_table.deleteRow(i)
						break

			# Remove from compatible table
			compatibleTable = menuOp.op('compatible')
			if compatibleTable:
				if compatibleTable.rows(family_name):
					compatibleTable.deleteRow(family_name)
				if compatibleTable.cols(family_name):
					compatibleTable.deleteCol(family_name)

			# 2. Global Refresh (rebuilds scripts without this family)
			if self.owner.InstalledFams:
				self._setup_family_switch()
			self.update_family_evals()
			self._update_colors_table()
			self._update_family_table_size()

			# Update and cleanup global scripts
			self._modify_launch_menu()
			self._modify_create_node()
			self._modify_search_exec()

			# Check if any custom families remain for specific cleanup
			if not self.owner.InstalledFams:
				if menuOp.op('set_last_node_type'):
					menuOp.op('set_last_node_type').destroy()
				self._cleanup_keyboard_nav()
			else:
				# If families remain, just update the script
				self._setup_last_node_type()

		except Exception as e:
			debug(f'Error uninstalling UI for family {family_name}: {e}')

	# ==================== Global Rebuild Methods ====================
	
	def is_family_installed(self, family_name):
		"""
		Check if installation is actually needed by verifying if family-specific components are already in place.
		"""
		if self._collections:
			return family_name in self.owner.InstalledFams and family_name in self._collections.published
		try:
			# 1. Check if inject operation exists for this family
			# TODO: this could be illegitimate check when updating to new version?
			nodeTable = self.nodeTable
			if nodeTable:
				inject_op_name = f'inject_{family_name}_fam'
				if nodeTable.op(inject_op_name):
					return True
			
			# 2. Check if this family is in the eval4 expression
			if nodeTable:
				eval4 = nodeTable.op('eval4')
				if eval4:
					current_expr = eval4.par.expr.eval()
					if current_expr and family_name in current_expr:
						return True
			
			# 3. Check if bookmark bar toggle exists
			toggle_path = f"/ui/dialogs/bookmark_bar/{family_name}_toggle"
			if op(toggle_path):
				return True

			return False
			
		except Exception as e:
			debug(f"Error checking if family {family_name} is installed: {e}")
			return False

	def update_family_evals(self, family_name: str | None = None) -> None:
		if self._collections:
			self._collections.publish(family_name)
			return
		self._update_family_eval(self.menu_op.op('eval2'))
		self._update_family_eval(self.nodeTable.op('eval4'))

	def refresh_collection(self, family_name: str) -> None:
		"""Only the project API needs snapshots when live family data changes."""
		if self._collections:
			self._collections.publish(family_name)

	def refresh_after_deploy(self, family_name=None):
		"""
		Rebuild UI state that reflects manifest contents (op labels, search words,
		compatible table, family evals). Call after deployManifests so the
		op-create dialog, search, etc. pick up fresh OpInfo values.
		"""
		if self._collections:
			self._collections.publish(family_name)
			return
		try:
			# Refresh family eval DATs (drives op-create families list)
			self.update_family_evals()

			# Force-cook the central inject script so its output reflects fresh labels
			inject_op = self.nodeTable.op('inject_opfam_registry')
			if inject_op:
				inject_op.cook(force=True)
			# Cook through the switch: it only cooks TD's families DAT on TD tabs.
			switch = self.nodeTable.op(self.SWITCH_NAME)
			if switch:
				switch.cook(force=True)

			# Per-family refresh
			if family_name and family_name in self.owner.InstalledFams:
				family_owner = self.owner.InstalledFams[family_name]
				self.update_compatible_table(family_name, family_owner)
				self._update_colors_table(family_name, family_owner)
		except Exception as e:
			debug(f'refresh_after_deploy error: {e}')

	def _update_family_eval(self, op_to_update):
		"""Update eval expression to include all installed families.

		Index is absolute: a custom family with idx=3 sorts at position 3 in the
		full list, allowing insertion between built-ins. idx=-1 families are
		wildcards that fill slots starting after the last built-in, alphabetically,
		skipping any slots already claimed by explicit-index families.
		"""
		if not op_to_update:
			return

		import td
		n_builtins = len(td.families)

		custom_entries = []
		if self.owner.InstalledFams:
			explicit = {}   # requested_idx -> [fam_name, ...]
			wildcards = []  # idx == -1

			for fam_name, fam_owner in self.owner.InstalledFams.items():
				idx = fam_owner.Properties['index']
				if idx == -1:
					wildcards.append(fam_name)
				else:
					explicit.setdefault(idx, []).append(fam_name)

			import re
			wildcards.sort(key=lambda s: [int(c) if c.isdigit() else c.lower() for c in re.split(r'(\d+)', s)])

			# All families sharing the same explicit idx get that position.
			# The (sort_idx, is_builtin, name) key groups them before the
			# built-in at that position, ordered by name.
			positions = {}
			claimed_set = set()
			for idx, names in explicit.items():
				for name in names:
					positions[name] = idx
				claimed_set.add(idx)

			# Wildcards fill slots starting after all built-ins,
			# skipping any slot claimed by an explicit family.
			available = []
			pos = n_builtins
			while len(available) < len(wildcards):
				if pos not in claimed_set:
					available.append(pos)
				pos += 1

			for i, name in enumerate(wildcards):
				positions[name] = available[i]

			for fam_name in self.owner.InstalledFams:
				custom_entries.append((positions[fam_name], fam_name))

		_expr = "[n for _, n, _ in sorted([(i, k, True) for i, k in enumerate(families.keys())]"
		if custom_entries:
			_expr += " + ["
			for sort_idx, fam_name in custom_entries:
				_expr += f"({sort_idx}, '{fam_name}', False), "
			_expr += "]"
		_expr += ", key=lambda x: (x[0], x[2], x[1]))]"

		op_to_update.par.expr = _expr

	def _update_colors_table(self, family_name=None, family_owner=None):
		"""
		Update colors table with family color.
		Ensures family-specific colors are updated or appended without clearing the table.
		"""
		colors_table = self.menu_op.op('colors')
		if not colors_table:
			return

		# If arguments provided, update/add that specific family
		if family_name and family_owner:
			color = family_owner.Properties['color']
			family_exists = False
			for i in range(colors_table.numRows):
				if colors_table[i, 0].val == f"'{family_name}'":
					for j in range(min(len(color), colors_table.numCols - 1)):
						colors_table[i, j + 1] = color[j]
					family_exists = True
					break
			if not family_exists:
				new_row = [f"'{family_name}'"] + list(color)
				colors_table.appendRow(new_row)
		else:
			# If no arguments, ensure all currently installed families are present/updated
			for fam_name, fam_owner in self.owner.InstalledFams.items():
				color = fam_owner.Properties['color']
				family_exists = False
				for i in range(colors_table.numRows):
					if colors_table[i, 0].val == f"'{fam_name}'":
						for j in range(min(len(color), colors_table.numCols - 1)):
							colors_table[i, j + 1] = color[j]
						family_exists = True
						break
				if not family_exists:
					new_row = [f"'{fam_name}'"] + list(color)
					colors_table.appendRow(new_row)

	def _setup_last_node_type(self):
		"""Create/update set_last_node_type script for all families."""
		setLastNodeType = self.menu_op.op('set_last_node_type')
		if not setLastNodeType:
			setLastNodeType = self.menu_op.create(textDAT, 'set_last_node_type')
			launch_menu = self.menu_op.op('launch_menu_op')
			if launch_menu:
				setLastNodeType.nodeX = launch_menu.nodeX - 200
				setLastNodeType.nodeY = launch_menu.nodeY

		if not self.owner.InstalledFams:
			setLastNodeType.text = ""
			return

		# Collect all compatible types and build checks (manifest-based detection)
		fam_checks = []
		all_compatible_types = set()
		for fam_name, fam_owner in self.owner.InstalledFams.items():
			fam_checks.append(f"if manifest and '<MANIFEST>' in manifest.tags and '<FAM:{fam_name}>' in manifest.tags:\n\t\ttype = '{fam_name}'")
			for t in fam_owner.Properties.get('compatible_types', []):
				all_compatible_types.add(t)

		compatible_check = ' or '.join([f"menu_type=='{t}'" for t in all_compatible_types]) or "False"

		# Build per-family mouse pos checks (manifest-based detection)
		mouse_checks = []
		for fam_name in self.owner.InstalledFams.keys():
			mouse_checks.append(f"if child_manifest and '<MANIFEST>' in child_manifest.tags and '<FAM:{fam_name}>' in child_manifest.tags:\n\t\t\t\ttype = '{fam_name}'")

		fam_check_str = "\n\tel".join(fam_checks)
		mouse_check_str = "\n\t\t\tel".join(mouse_checks)

		script = f'''import json
varTable = op('local/set_variables')
lastnode = op(varTable['nodepath',1])
source = varTable['source',1].val
menu_type = varTable['menu_type',1].val
varTable['lasttype',1] = menu_type
if(lastnode and source == 'output'):
	type = lastnode.family
	pane_owner = ui.panes.current.owner
	parent_comp = lastnode.parent() if lastnode else None
	manifest = parent_comp.op('FamManifest') if (parent_comp and parent_comp != pane_owner) else None
	{fam_check_str}
	if manifest:
		_opinfo_dat = manifest.op('OpInfo')
		if _opinfo_dat:
			try:
				_opinfo = json.loads(_opinfo_dat.text)
				_compat = _opinfo.get('compatible_types', [])
				if isinstance(_compat, str):
					_compat = [t.strip() for t in (_compat.split(',') if ',' in _compat else _compat.split()) if t.strip()]
				if _compat:
					_ctable = op('compatible')
					if _ctable and _ctable.row(type):
						for _ci in range(1, _ctable.numCols):
							_col_type = _ctable[0, _ci].val
							if _col_type in _compat or _col_type == type or _col_type == 'COMP':
								_ctable[type, _ci] = 'x'
							else:
								_ctable[type, _ci] = ''
				if _compat and menu_type not in _compat:
					type = menu_type
			except:
				pass
	varTable['lasttype',1] = type
elif(source == 'input' and ({compatible_check})):
	pane = ui.panes.current
	zoom = pane.zoom
	currentParent = pane.owner
	mousePos = [varTable['xpos',1],varTable['ypos',1]]
	type = menu_type
	for child in currentParent.findChildren(maxDepth=1):
		if (-5<(mousePos[0]-child.nodeX)*zoom<15 and child.nodeY+child.nodeHeight>mousePos[1] and mousePos[1]>child.nodeY):
			child_manifest = child.op('FamManifest')
			{mouse_check_str}
			# Per-operator compatible_types override from manifest OpInfo
			if type != menu_type and child_manifest:
				_opinfo_dat = child_manifest.op('OpInfo')
				if _opinfo_dat:
					try:
						_opinfo = json.loads(_opinfo_dat.text)
						_compat = _opinfo.get('compatible_types', [])
						if _compat and menu_type not in _compat:
							type = menu_type
					except:
						pass
			if type != menu_type:
				varTable['lastnode',1] = child.name
				varTable['nodepath',1] = child.path
				break
	varTable['lasttype',1] = type'''

		setLastNodeType.text = script

	def _modify_launch_menu(self):
		"""Modify launch_menu_op script to use set_last_node_type."""
		launch_menu_op = self.menu_op.op('launch_menu_op')
		if not launch_menu_op:
			return

		code = launch_menu_op.text
		key = 'if($type != "none")'
		
		# 1. Clean up marker block if exists
		import re
		if '# OPFAM_START' in code and '# OPFAM_END' in code:
			# Remove the block AND the preceding newline we likely added
			# The injection adds: \n\t# OPFAM_START...
			pattern = r"\n\s*# OPFAM_START\n.*?\n\s*# OPFAM_END"
			code = re.sub(pattern, "", code, flags=re.DOTALL)

		# 2. Inject if we have families
		if self.owner.InstalledFams:
			if key in code and '# OPFAM_START' not in code:
				replacement = f"{key}\n\t# OPFAM_START\n\tcvar menu_type=$type\n\trun set_last_node_type\n\tset type = $lasttype\n\t# OPFAM_END"
				code = code.replace(key, replacement)
		
		launch_menu_op.text = code

	def _modify_create_node(self):
		"""Modify create_node script to skip creation for custom families (handled by inject scripts)."""
		createNode = self.menu_op.op('create_node')
		if not createNode:
			return

		text = createNode.text
		
		# 1. Clean up legacy injections (regex)
		import re
		text = re.sub(r"if\(\$type=='[^']+'\)\s+exit\s+endif\n?", "", text)

		# 2. Handle Marker-based injection
		insertion_key = 'set type = `tab("current",0,0)`\n'
		start_marker = "# OPFAM_START\n"
		end_marker = "# OPFAM_END\n"

		# Remove existing marker block
		if start_marker in text and end_marker in text:
			pattern = re.escape(start_marker) + r".*?" + re.escape(end_marker)
			# Here we might need similar logic, but let's check validation first.
			# Previous logic: re.sub(pattern, "", text)
			# If pattern includes newline at end, and we replace with "", we effectively remove the block.
			# But if we want to be safe:
			text = re.sub(pattern, "", text, flags=re.DOTALL)

		# Build new block
		new_block = ""
		if self.owner.InstalledFams:
			new_block = start_marker
			for fam_name in self.owner.InstalledFams.keys():
				new_block += f"if($type=='{fam_name}')\n\texit\nendif\n"
			new_block += end_marker

		# Insert new block
		if new_block:
			if insertion_key in text:
				index = text.index(insertion_key)
				createNode.text = (
					text[:index + len(insertion_key)]
					+ new_block
					+ text[index + len(insertion_key):]
				)
		else:
			createNode.text = text


	def _modify_search_exec(self):
		"""Modify search panel exec to handle custom families."""
		searchExec = self.menu_op.op('search/panelexec1')
		if not searchExec:
			return

		text = searchExec.text
		import re

		# 1. Clean up legacy injections (regex)
		pattern_legacy = r"\t\t\tif\(op\('/ui/dialogs/menu_op/current'\)\[0,0\]\.val=='[^']+'\):\n\t\t\t\tparent\.OPCREATE\.op\('nodetable'\)\.clickID\(-?\d+\)\n\t\t\t\treturn\n"
		text = re.sub(pattern_legacy, "", text)

		# 2. Handle Marker-based injection
		key = "if parent.OPCREATE.op('nodetable/destil').numRows > 1:\n"
		start_marker = "\t\t\t# OPFAM_START\n"
		end_marker = "\t\t\t# OPFAM_END\n"

		# Remove existing marker block
		if "# OPFAM_START" in text and "# OPFAM_END" in text:
			# Use flexible regex for marker removal to account for indentation
			pattern_marker = r"\s*# OPFAM_START\n.*?\s*# OPFAM_END\n"
			# Replace with a single newline to preserve spacing logic?
			# Actually if we used \s* it might have eaten the newline before the block.
			# Let's replace with empty string but be careful about the regex.
			# If we use \s+ it eats the preceding newline.
			# If we look at the result 'AB' from 'A\n\tB', it means we lost the newline.
			# So we should probably replace with nothing BUT ensure regex only matches from start of line?
			# Or easier: replace with "\n" if we consumed the newline.
			text = re.sub(pattern_marker, "\n", text, flags=re.DOTALL)

		# Build new block
		new_block = ""
		if self.owner.InstalledFams:
			fam_names = list(self.owner.InstalledFams.keys())
			fam_list_str = str(fam_names)
			
			new_block = (
				f"{start_marker}"
				f"\t\t\tif(op('{self.menu_op.path}/current')[0,0].val in {fam_list_str}):\n"
				f"\t\t\t\tparent.OPCREATE.op('nodetable').clickID(-8358)\n"
				f"\t\t\t\treturn\n"
				f"{end_marker}"
			)

		# Insert new block
		# Insert new block
		if new_block:
			# More robust regex search for the key line
			# matches "if parent...numRows > 1:" with any whitespace
			match = re.search(r"if\s+parent\.OPCREATE\.op\('nodetable/destil'\)\.numRows\s*>\s*1:", text)
			
			if match:
				end_idx = match.end()
				# Check if there is a newline after match, if not, careful
				if end_idx < len(text) and text[end_idx] == '\n':
					end_idx += 1 # Include the newline
				elif end_idx < len(text) and text[end_idx] == '\r': # Handle CRLF potentially
					if end_idx+1 < len(text) and text[end_idx+1] == '\n':
						end_idx += 2
					else:
						end_idx += 1
				
				searchExec.text = (
					text[:end_idx]
					+ new_block
					+ text[end_idx:]
				)
		else:
			# If no new block (no families), just save the cleaned text
			searchExec.text = text

	def _setup_global_inject_script(self):
		"""Create/Update the central inject script in nodetable."""
		nodeTable = self.nodeTable
		inject_op_name = 'inject_opfam_registry'
		families_op = nodeTable.op('families')

		if not families_op:
			return

		inject_op = nodeTable.op(inject_op_name)
		if not inject_op:
			original_input = families_op.inputs[0] if families_op.inputs else None
			inject_op = nodeTable.copy(families_op, name=inject_op_name, includeDocked=True)
			
			if original_input:
				# Insert into chain: input -> inject_op -> families_op
				original_input.outputConnectors[0].disconnect()
				original_input.outputConnectors[0].connect(inject_op)
				inject_op.outputConnectors[0].connect(families_op)
		
		# Always ensure central registry callbacks are pointed to
		inject_op.par.callbacks.expr = "op.FAMREGISTRY.op('fam_script_callbacks')"
		
		inject_op.nodeX = families_op.nodeX - 150
		inject_op.nodeY = families_op.nodeY

		inject_op.cook(force=True)

	def _setup_family_switch(self):
		"""Pick TD's builder or ours with a Switch DAT keyed on the current family.

		TD's families DAT can't build a TDFam family (it raises KeyError on names
		it doesn't know), so on our tabs opfam_switch selects
		inject_opfam_registry instead. The choice follows the current family
		directly and a Switch DAT only cooks the selected input, so no cook has
		to toggle families' bypass, and families stays live on TD's tabs.
		Everything that read families reads the switch.
		"""
		nodeTable = self.nodeTable
		families_op = nodeTable.op('families') if nodeTable else None
		inject_op = nodeTable.op('inject_opfam_registry') if nodeTable else None
		if not families_op or not inject_op:
			return

		# Older registries bypassed families from a cook; clear any leftover.
		families_op.bypass = False

		switch = nodeTable.op(self.SWITCH_NAME)
		if not switch:
			switch = nodeTable.create(switchDAT, self.SWITCH_NAME)
			for conn in list(families_op.outputConnectors[0].connections):
				conn.disconnect()
				conn.connect(switch)
			switch.inputConnectors[0].connect(families_op)
			switch.inputConnectors[1].connect(inject_op)
			switch.nodeX = families_op.nodeX + 150
			switch.nodeY = families_op.nodeY

		fam_list_str = str(list(self.owner.InstalledFams.keys()))
		switch.par.index.expr = f"1 if str(op('in1')[0,0]) in {fam_list_str} else 0"
		switch.cook(force=True)

	def _cleanup_family_switch(self):
		"""Remove opfam_switch and give its readers back to TD's families DAT."""
		nodeTable = self.nodeTable
		switch = nodeTable.op(self.SWITCH_NAME) if nodeTable else None
		if not switch:
			return
		families_op = nodeTable.op('families')
		if families_op:
			for conn in list(switch.outputConnectors[0].connections):
				conn.disconnect()
				conn.connect(families_op)
		switch.destroy()

	def _setup_global_panel_execute(self, force=True):
		"""Deploy single opfam_panel_execute to menu_op."""
		panel_execute_path = 'opfam_panel_execute'
		existing = self.menu_op.op(panel_execute_path)
		if existing and not force:
			# Already exists
			return

		if existing and force:
			existing.destroy()

		source = self.ownerComp.op('fam_panel_execute')
		if not source:
			return
 
		panel_execute = self.menu_op.copy(source, name=panel_execute_path)
		panel_execute.nodeX = self.menu_op.op('node_script').nodeX
		panel_execute.nodeY = self.menu_op.op('node_script').nodeY + 100
		panel_execute.par.syncfile = ''
		panel_execute.par.file = ''
		
		# Ensure it listens to the correct panel (likely /ui/dialogs/menu_op)
		# Usually it watches its parent.

	def _setup_open_check(self):
		"""Look for new operator files each time OP Create opens. TD's info1 follows the window of the dialog."""
		check = self.menu_op.op(self.OPEN_CHECK_NAME) or self.menu_op.create(chopexecuteDAT, self.OPEN_CHECK_NAME)
		check.text = (
			"def onOffToOn(channel, sampleIndex, val, prev):\n"
			"\tregistry = getattr(op, 'FAMREGISTRY', None)\n"
			"\tif registry:\n"
			"\t\tregistry.ext.OpFamRegistryExt.FileManager.check_folders()\n"
		)
		check.par.chop = 'info1'
		check.par.channel = 'winopen'
		check.par.offtoon = True
		check.par.valuechange = False
		check.nodeX = self.menu_op.op('node_script').nodeX
		check.nodeY = self.menu_op.op('node_script').nodeY + 200

	def _setup_popmenu_callbacks(self):
		"""Deploy opfam_popMenuCallbacks to nodetable and set expression on popMenu.par.Callbackdat."""
		nodeTable = self.nodeTable
		if not nodeTable:
			return

		cb_name = 'opfam_popMenuCallbacks'
		existing = nodeTable.op(cb_name)

		# Create the callback DAT if it doesn't exist
		if not existing:
			source = self.ownerComp.op(cb_name)
			if source:
				existing = nodeTable.copy(source, name=cb_name)
			if not existing:
				# something went very wrong if we can't find the source or create the op
				debug("Error: Could not find source for popMenuCallbacks or create the op.")
				return

			# Position next to inject_opfam_registry
			inject_op = nodeTable.op('inject_opfam_registry')
			if inject_op:
				existing.nodeX = inject_op.nodeX
				existing.nodeY = inject_op.nodeY - 120
			else:
				existing.nodeX = nodeTable.op('popMenuCallbacks').nodeX + 200 if nodeTable.op('popMenuCallbacks') else 0
				existing.nodeY = nodeTable.op('popMenuCallbacks').nodeY if nodeTable.op('popMenuCallbacks') else 0

		# Set expression on popMenu.par.Callbackdat to auto-swap
		popMenu = nodeTable.op('popMenu')
		if popMenu:
			fam_names = list(self.owner.InstalledFams.keys())
			fam_list_str = str(fam_names)
			popMenu.par.Callbackdat.expr = (
				f"tdu.tryExcept(lambda: op.FAMREGISTRY.op('opfam_popMenuCallbacks'), op('popMenuCallbacks'))"
				f"if op('/ui/dialogs/menu_op/current')[0,0].val in {fam_list_str} "
				f"else op('popMenuCallbacks')"
			)

		self._inject_panelexec3()

	def _inject_panelexec3(self):
		"""Inject OPFAM markers into panelexec3 to set custom Items for custom families."""
		nodeTable = self.nodeTable
		if not nodeTable:
			return

		pe3 = nodeTable.op('panelexec3')
		if not pe3:
			return

		text = pe3.text
		import re

		# Remove existing marker block
		if '# OPFAM_POPMENU_START' in text and '# OPFAM_POPMENU_END' in text:
			pattern = r"\n?\t\t\t# OPFAM_POPMENU_START\n.*?\t\t\t# OPFAM_POPMENU_END\n"
			text = re.sub(pattern, "\n", text, flags=re.DOTALL)
		text = self._remove_panelexec3_detail_block(text)

		# Build injection block
		if self.owner.InstalledFams:
			fam_names = list(self.owner.InstalledFams.keys())
			fam_list_str = str(fam_names)

			# On our tabs, read the row details from node_detail (the table the
			# node table draws) instead of TD's families DAT.
			detail_key = "detailOp = op('families')"
			if detail_key in text:
				nl = text.index('\n', text.index(detail_key))
				detail_block = (
					f"\t\t# OPFAM_DETAIL_START\n"
					f"\t\tif str(op('in1')[0,0]) in {fam_list_str}:\n"
					f"\t\t\tdetailOp = op('node_detail')\n"
					f"\t\t# OPFAM_DETAIL_END\n"
				)
				text = text[:nl + 1] + detail_block + text[nl + 1:]

			injection = (
				f"\t\t\t# OPFAM_POPMENU_START\n"
				f"\t\t\tif family in {fam_list_str}:\n"
				f"\t\t\t\tselectedOp = op('selectedOp')\n"
				f"\t\t\t\t_registry = getattr(op, 'FAMREGISTRY', None)\n"
				f"\t\t\t\t_items = ['Documentation']\n"
				f"\t\t\t\t_disabled = []\n"
				f"\t\t\t\t_dividers = []\n"
				f"\t\t\t\tif _registry:\n"
				f"\t\t\t\t\t_installer = _registry.InstalledFams.get(family)\n"
				f"\t\t\t\t\tif _installer:\n"
				f"\t\t\t\t\t\t_family_items = _registry.ext.OpFamRegistryExt.getFamilyPopMenuItems(family)\n"
				f"\t\t\t\t\t\t_support_url = _registry.ext.OpFamRegistryExt.getSupportUrl(family)\n"
				f"\t\t\t\t\t\tif _support_url:\n"
				f"\t\t\t\t\t\t\t_items.append('Support')\n"
				f"\t\t\t\t\t\tif _family_items:\n"
				f"\t\t\t\t\t\t\t_dividers.append(_items[-1])\n"
				f"\t\t\t\t\t\t\tfor _fi in _family_items:\n"
				f"\t\t\t\t\t\t\t\t_items.append(_fi.get('label', ''))\n"
				f"\t\t\t\t\t\t\t\tif _fi.get('disabled', False):\n"
				f"\t\t\t\t\t\t\t\t\t_disabled.append(_fi.get('label', ''))\n"
				f"\t\t\t\t\t\t_manifest_items = _registry.ext.OpFamRegistryExt.getPopMenuItems(family, opType)\n"
				f"\t\t\t\t\t\tif _manifest_items:\n"
				f"\t\t\t\t\t\t\t_dividers.append(_items[-1])\n"
				f"\t\t\t\t\t\t\tfor _mi in _manifest_items:\n"
				f"\t\t\t\t\t\t\t\t_items.append(_mi.get('label', ''))\n"
				f"\t\t\t\t\t\t\t\tif _mi.get('disabled', False):\n"
				f"\t\t\t\t\t\t\t\t\t_disabled.append(_mi.get('label', ''))\n"
				f"\t\t\t\t\t\t_doc_url = _registry.ext.OpFamRegistryExt.getDocUrl(family, opType)\n"
				f"\t\t\t\t\t\tif not _doc_url:\n"
				f"\t\t\t\t\t\t\t_disabled.append('Documentation')\n"
				f"\t\t\t\tpopMenu.par.Items = str(_items)\n"
				f"\t\t\t\tpopMenu.par.Disableditems = str(_disabled)\n"
				f"\t\t\t\tpopMenu.par.Dividersafteritems = str(_dividers)\n"
				f"\t\t\t\tselectedOp['help',1] = label\n"
				f"\t\t\t\tselectedOp['pythonHelp',1] = opType\n"
				f"\t\t\t\tpanel = panelValue.owner\n"
				f"\t\t\t\tmouseLoc = panel.locateMouse()\n"
				f"\t\t\t\tpopMenu.par.x = min(mouseLoc[0]-5, panel.width-popMenu.width)\n"
				f"\t\t\t\tif mouseLoc[1] - popMenu.height + 5 < 0:\n"
				f"\t\t\t\t\tpopMenu.par.y = mouseLoc[1]\n"
				f"\t\t\t\telse:\n"
				f"\t\t\t\t\tpopMenu.par.y = mouseLoc[1] - popMenu.height + 5\n"
				f"\t\t\t\trun('args[0].par.display = True', popMenu, delayFrames=1, delayRef=op.TDResources)\n"
				f"\t\t\t\treturn\n"
				f"\t\t\telse:\n"
				f"\t\t\t\tpopMenu.par.Items = str(['Help', 'Python Help', 'Operator Snippets', 'Edit Templates...'])\n"
				f"\t\t\t\tpopMenu.par.Dividersafteritems = str([])\n"
				f"\t\t\t# OPFAM_POPMENU_END\n"
			)

			# Insert after: family = detailOp[panelValue+1,'family'].val
			insert_key = "family = detailOp[panelValue+1,'family'].val"
			if insert_key in text:
				idx = text.index(insert_key) + len(insert_key)
				# Find end of that line
				nl = text.index('\n', idx)
				text = text[:nl + 1] + injection + text[nl + 1:]

		pe3.text = text

	def _cleanup_panelexec3(self):
		"""Remove OPFAM markers from panelexec3."""
		nodeTable = self.nodeTable
		if not nodeTable:
			return

		pe3 = nodeTable.op('panelexec3')
		if not pe3:
			return

		text = pe3.text
		import re
		if '# OPFAM_POPMENU_START' in text and '# OPFAM_POPMENU_END' in text:
			pattern = r"\n?\t\t\t# OPFAM_POPMENU_START\n.*?\t\t\t# OPFAM_POPMENU_END\n"
			text = re.sub(pattern, "\n", text, flags=re.DOTALL)
		text = self._remove_panelexec3_detail_block(text)
		if text != pe3.text:
			pe3.text = text

	def _remove_panelexec3_detail_block(self, text):
		"""Strip the OPFAM_DETAIL block from panelexec3 text."""
		import re
		return re.sub(r"\t\t# OPFAM_DETAIL_START\n.*?\t\t# OPFAM_DETAIL_END\n", "", text, flags=re.DOTALL)

	def _cleanup_popmenu_callbacks(self):
		"""Remove opfam_popMenuCallbacks, restore original Callbackdat, clean panelexec3."""
		nodeTable = self.nodeTable
		if not nodeTable:
			return

		# Restore Callbackdat to original constant value
		popMenu = nodeTable.op('popMenu')
		if popMenu:
			original_cb = nodeTable.op('popMenuCallbacks')
			popMenu.par.Callbackdat.expr = ''
			popMenu.par.Callbackdat.val = original_cb if original_cb else ''

			# Restore original Items
			popMenu.par.Items = str(['Help', 'Python Help', 'Operator Snippets', 'Edit Templates...'])
			popMenu.par.Disableditems = str([])
			popMenu.par.Dividersafteritems = str([])

		# Remove our callback DAT
		cb = nodeTable.op('opfam_popMenuCallbacks')
		if cb:
			cb.destroy()

		# Clean panelexec3
		self._cleanup_panelexec3()

	def _setup_helptext_chain(self):
		"""Wire the helptext merge chain in menu_op so custom family summaries appear."""
		menuOp = self.menu_op
		if not menuOp:
			return

		summaries_null = menuOp.op('summaries')
		if not summaries_null:
			return

		# Ensure summaries tableDAT exists in registry
		if not self.ownerComp.op('summaries'):
			self.ownerComp.create(tableDAT, 'summaries')

		# Rebuild summaries from manifests
		self.owner.rebuildSummaries()

		merge_name = 'merge_opfam_summaries'
		select_src_name = 'select_sumFromParGrabber'
		select_opfam_name = 'select_opfam_help'

		# If chain already exists, just rebuild summaries data
		if menuOp.op(merge_name):
			return

		# Find original input to summaries (the parGrabber null_summaries)
		original_input = summaries_null.inputs[0] if summaries_null.inputs else None
		if not original_input:
			return

		# Create select for original summaries source
		select_src = menuOp.create(selectDAT, select_src_name)
		select_src.par.dat.mode = ParMode.EXPRESSION
		select_src.par.dat.expr = f"op('{original_input.path}')"

		# Create select for opfam summaries
		select_opfam = menuOp.create(selectDAT, select_opfam_name)
		select_opfam.par.dat.mode = ParMode.EXPRESSION
		select_opfam.par.dat.expr = "op.FAMREGISTRY.op('summaries')"

		# Create merge
		merge = menuOp.create(mergeDAT, merge_name)

		# Wire: select_src + select_opfam -> merge -> summaries
		select_src.outputConnectors[0].connect(merge)
		select_opfam.outputConnectors[0].connect(merge)

		# Disconnect original input from summaries, wire merge instead
		original_input.outputConnectors[0].disconnect()
		merge.outputConnectors[0].connect(summaries_null)

		# Position near summaries
		select_src.nodeX = summaries_null.nodeX - 300
		select_src.nodeY = summaries_null.nodeY + 80
		select_opfam.nodeX = summaries_null.nodeX - 300
		select_opfam.nodeY = summaries_null.nodeY - 80
		merge.nodeX = summaries_null.nodeX - 150
		merge.nodeY = summaries_null.nodeY

	def _cleanup_helptext_chain(self):
		"""Remove the helptext merge chain and restore original wiring."""
		menuOp = self.menu_op
		if not menuOp:
			return

		merge = menuOp.op('merge_opfam_summaries')
		select_src = menuOp.op('select_sumFromParGrabber')
		select_opfam = menuOp.op('select_opfam_help')
		summaries_null = menuOp.op('summaries')

		if merge and summaries_null:
			# Find the original source (what select_src points to)
			original_path = None
			if select_src:
				try:
					original_path = select_src.par.dat.eval().path if select_src.par.dat.eval() else None
				except:
					pass

			# Disconnect merge from summaries
			merge.outputConnectors[0].disconnect()

			# Reconnect original source to summaries
			if original_path:
				original_op = op(original_path)
				if original_op:
					original_op.outputConnectors[0].connect(summaries_null)

		# Destroy our ops
		for o in [merge, select_src, select_opfam]:
			if o:
				o.destroy()

		# Clear registry summaries
		reg_summ = self.ownerComp.op('summaries')
		if reg_summ:
			reg_summ.clear()

	def _update_family_table_size(self):
		"""Resize families/family grid to fit all families (built-in + installed), 9 columns per row."""
		if not self.menu_op:
			return
		family_table = self.menu_op.op('families/family')
		if not family_table:
			return
		import td
		n = len(td.families) + len(self.owner.InstalledFams) + 1
		cols = min(n, self.FAMILY_TABLE_COLS)
		rows = (n + self.FAMILY_TABLE_COLS - 1) // self.FAMILY_TABLE_COLS
		
		family_table.par.tablecols = cols
		if rows > 1:
			family_table.par.tablerows = rows

			families_op = self.menu_op.op('families')
			if families_op:
				families_op.par.h = 22*rows
			familypanel = self.menu_op.op('familypanel')
			if familypanel:
				familypanel.par.h = 22*rows-2

			
			self.menu_op.par.winh.val = 633+22*(rows-1)
			_expr = 'par(opparent(".",0)+"/panelh")-107-(par("familypanel/paneldisplay")*20)'
			if rows > 1 and self.menu_op.op('nodepanel').par.h.mode == ParMode.EXPRESSION:
				self.menu_op.op('nodepanel').par.h.expr = _expr+f"-{22*(rows-1)}"

	def _setup_keyboard_nav(self):
		"""Wire keyboardin1 to our nav callbacks and ensure arrow keys are in shortcuts."""
		keyboardin = op('/ui/dialogs/menu_op/keyboardin1')
		if not keyboardin:
			return

		keyboardin.par.callbacks.mode = ParMode.EXPRESSION
		keyboardin.par.callbacks.expr = "op.FAMREGISTRY.op('fam_table_nav_callbacks')"

		nav_keys = ['down', 'up', 'left', 'right']
		current = str(keyboardin.par.shortcuts.eval()).split()

		added = False
		for key in nav_keys:
			if key not in current:
				current.append(key)
				added = True

		if added:
			keyboardin.par.shortcuts = ' '.join(current)

	def _cleanup_keyboard_nav(self):
		"""Restore keyboardin1 callbacks and remove our arrow key shortcuts."""
		keyboardin = op('/ui/dialogs/menu_op/keyboardin1')
		if not keyboardin:
			return

		original_script = op('/ui/dialogs/menu_op/keyboardin1_script')
		keyboardin.par.callbacks.expr = ''
		keyboardin.par.callbacks.val = original_script if original_script else ''

		nav_keys = {'down', 'up', 'left', 'right'}
		current = str(keyboardin.par.shortcuts.eval()).split()

		remaining = [s for s in current if s not in nav_keys]
		if len(remaining) != len(current):
			keyboardin.par.shortcuts = ' '.join(remaining)

	def update_compatible_table(self, family_name, family_owner):
		"""Update compatible table with family entries."""
		if self._collections:
			self._collections.publish(family_name)
			return
		compatibleTable = self.menu_op.op('compatible')
		if not compatibleTable:
			return

		connection_map = family_owner.connection_map if hasattr(family_owner, 'connection_map') else {}
		compatible_types = family_owner.Properties.get('compatible_types', [])

		# Build row entry
		row_entry = [family_name]
		for index in range(1, compatibleTable.numCols):
			col_type = compatibleTable[0, index].val
			connection_key = (family_name, col_type)
			if connection_key in connection_map:
				row_entry.append(connection_map[connection_key])
			elif col_type in compatible_types:
				row_entry.append('x')
			elif col_type == 'COMP':
				row_entry.append('x')
			else:
				row_entry.append('')

		# Build col entry
		col_entry = [family_name]
		for row in compatibleTable.rows()[1:]:
			row_type = row[0].val
			connection_key = (row_type, family_name)
			if connection_key in connection_map:
				col_entry.append(connection_map[connection_key])
			elif row_type in compatible_types:
				col_entry.append('x')
			else:
				col_entry.append('')

		# Add or update row
		existing_rows = compatibleTable.rows(family_name)
		if existing_rows:
			row_idx = existing_rows[0][0].row
			for col_idx, val in enumerate(row_entry):
				compatibleTable[row_idx, col_idx] = val
		else:
			compatibleTable.appendRow(row_entry)

		# Add or update column
		existing_cols = compatibleTable.cols(family_name)
		if existing_cols:
			col_idx = existing_cols[0][0].col
			for row_idx, val in enumerate(col_entry):
				compatibleTable[row_idx, col_idx] = val
		else:
			compatibleTable.appendCol(col_entry)

		# Set self-compatibility
		try:
			row_cells = compatibleTable.findCells(family_name, cols=[0])
			col_cells = compatibleTable.findCells(family_name, rows=[0])
			if row_cells and col_cells:
				compatibleTable[row_cells[0].row, col_cells[0].col] = 'x'
		except Exception as e:
			debug(f"Error setting self-compatibility: {e}")

	def _set_owner_colors(self, family_owner, old_color=None):
		"""
		Set the family color on the family COMP, its Opcomp and its operators.
		Operators (masters and placed) are left alone when Enforceopcolors is off.
		"""
		color = family_owner.Properties.get('color', [0.5, 0.5, 0.5])
		color_val = list(color)
		if len(color_val) < 4:
			color_val = color_val + [1.0] * (4 - len(color_val))

		rgb_color = color_val[:3]
		old_rgb = tuple(old_color[:3]) if old_color and len(old_color) >= 3 else None

		try:
			family_owner.color = rgb_color
		except:
			pass

		enforce = enforces_op_colors(family_owner)

		# Update Opcomp (custom operators container) if it exists
		if hasattr(family_owner.par, 'Opcomp'):
			custom_ops = family_owner.par.Opcomp.eval()
			if custom_ops:
				try:
					custom_ops.color = rgb_color
					# Update children of custom_ops (excluding annotate); a master's own op_color wins
					if enforce:
						for comp in custom_ops.findChildren(type=COMP, maxDepth=1):
							if comp.OPType != 'annotateCOMP':
								comp.color = read_op_color(comp) or rgb_color
				except:
					pass

		if not enforce:
			return

		# Find all placed operators via their manifest tags and update color
		family_name = family_owner.Properties.get('family_name')
		for manifest in root.findChildren(type=COMP, tags=[f'<FAM:{family_name}>', '<MANIFEST>'], allTags=True):
			parent_op = manifest.parent()
			if parent_op:
				op_color = read_op_color(parent_op)
				expected = tuple(op_color) if op_color else tuple(rgb_color)
				current = tuple(parent_op.color[:3])
				is_default = all(abs(c - 0.545) < 0.002 for c in current)
				is_family = all(abs(current[i] - rgb_color[i]) < 0.002 for i in range(3))
				is_expected = all(abs(current[i] - expected[i]) < 0.002 for i in range(3))
				is_old = old_rgb is not None and all(abs(current[i] - old_rgb[i]) < 0.002 for i in range(3))
				if not is_default and not is_family and not is_expected and not is_old:
					continue
				parent_op.color = expected


	def update_family_name(self, old_name, new_name):
		"""
		Update family name in UI elements.
		Rebuilds global scripts and renames per-family elements.
		"""
		if self._collections:
			self.uninstall(old_name)
			self._collections.publish(new_name)
			return
		try:
			menuOp = self.menu_op
			nodeTable = self.nodeTable

			# 1. Rename per-family elements
			# (Inject script is now global, no renaming needed)
			# (Panel execute is now global, no renaming needed)

			# 2. Update compatible table
			compatibleTable = menuOp.op('compatible')
			if compatibleTable:
				# Update row header
				for i in range(compatibleTable.numRows):
					if compatibleTable[i, 0].val == old_name:
						compatibleTable[i, 0] = new_name
						break
				# Update column header
				for i in range(compatibleTable.numCols):
					if compatibleTable[0, i].val == old_name:
						compatibleTable[0, i] = new_name
						break

			# 3. Global Refresh (rebuilds scripts with new name)
			self._setup_family_switch()
			self.update_family_evals()
			self._update_colors_table()
			self._setup_last_node_type()
			self._modify_create_node()
			self._modify_search_exec()
			self._setup_popmenu_callbacks()

		except Exception as e:
			debug(f'Error updating UI for family name change: {e}')

	def update_family_color(self, family_name, new_color, old_color=None):
		"""
		Update family color in UI elements.
		Updates the colors table and family owner children.
		"""
		try:
			family_owner = self.owner.RegisteredFams.get(family_name)
			#debug(f'Updating UI color for family {family_name} to {new_color} (old={old_color})')
			# 1. Update colors table (global rebuild is easiest to keep in sync)
			if self._collections:
				self._collections.publish(family_name)
			else:
				self._update_colors_table()

			# 2. Update owner colors
			if family_owner:
				self._set_owner_colors(family_owner, old_color=old_color)
				
		except Exception as e:
			debug(f'Error updating UI color for family {family_name}: {e}')

# region famui_manager

	def _menu_registry(self):
		"""Use the shared main menu service, bootstrapping it from the shipped file if needed."""
		if int(app.build.split('.')[0]) < 2025:
			return None
		menus = getattr(op, 'FNS_MAINMENUREGISTRY', None)
		if not menus:
			name = 'FNS_MainMenuRegistry'
			asset = next((f for f in self.ownerComp.vfs if f.name == name + '.tox'), None)
			if asset is not None and not self.ownerComp.op(name):
				host = self.ownerComp.loadByteArray(asset.byteArray)
				host.name = name
				right = max(c.nodeX + c.nodeWidth for c in self.ownerComp.children if c != host)
				host.nodeX, host.nodeY = (int(right) // 200 + 2) * 200, 400
				if not hasattr(op, 'FNS_MAINMENUREGISTRY'):
					host.par.reinitextensions.pulse()
			menus = getattr(op, 'FNS_MAINMENUREGISTRY', None)
		return menus if menus and hasattr(menus, 'AdoptBarWidget') else None

	def _adopt_after_startup(self):
		if self.ownerComp.valid and self.ownerComp == getattr(op, 'FAMREGISTRY', None):
			if getattr(op, 'FNS_MAINMENUREGISTRY', None):
				self.famui_manager = self.get_or_create_famui_manager()

	def _adopt_famui(self, menus, bar, panel):
		"""Let FNS own order and visibility at the path released installers look for."""
		name = 'OpFamUI'
		item = bar.op(name)
		if item and item.OPType != 'selectCOMP':
			# A released family could have copied its whole manager into the bar.
			if not (item.op('OpFamUIExt') and item.op('fam_toggle')):
				raise RuntimeError('Unexpected main menu item at ' + item.path)
			item.destroy()
			item = None
		if not item:
			item = bar.create(selectCOMP, name)
			left = min(c.nodeX for c in bar.children if c != item)
			item.nodeX, item.nodeY = (int(left) // 200 - 2) * 200, -400
		if item.par.selectpanel.eval() != panel:
			item.par.selectpanel = panel
		item.par.enable = 1
		item.par.w, item.par.h = panel.par.w.eval(), panel.par.h.eval()
		if not item.inputCOMPConnectors[0].connections and bar.op('emptypanel'):
			item.inputCOMPConnectors[0].connect(bar.op('emptypanel'))
		# Host auto-registration skips /sys. Adopting the existing bar item
		# also avoids publishing a second mirror beside the legacy path.
		previous = menus.Widgets.get(name, {})
		if previous.get('adopted') != '1' or previous.get('panel_id') != item.id:
			menus.AdoptBarWidget(item, name, side=previous.get('side', 'right'),
			                     order=previous.get('menu_order'), display=previous.get('display', '1') == '1')
		return panel

	def get_or_create_famui_manager(self, force=False):
		"""Get or create the central OpFamUI manager."""
		if not self.ownerComp.valid or self.ownerComp != getattr(op, 'FAMREGISTRY', None):
			return None
		bar = op('/ui/dialogs/mainmenu')
		panel = self.ownerComp.op('OpFamUI')
		if not bar or not panel:
			return None
		menus = self._menu_registry()
		if menus:
			return self._adopt_famui(menus, bar, panel)

		# TD 2023 cannot load the 2025 library. Keep its original menu path.
		# Check if already installed at global location
		ui_manager_path = '/ui/dialogs/mainmenu/OpFamUI'
		ui_manager = op(ui_manager_path)
		
		internal = self.ownerComp.op('internal_pars')
		if internal:
			force = force or internal.par.Force.eval() # callers force takes precedence
			local_dev = internal.par.Dev.eval()
		else:
			local_dev = False

		if (force or local_dev) and ui_manager:
			ui_manager.destroy()
			ui_manager = None

		if not ui_manager:
			# Copy from our template
			template = self.ownerComp.op('OpFamUI')
			
			if local_dev:
				template = self.ownerComp.op('OpFamUI/OpFamUI')

			if template:
				mainmenu = op('/ui/dialogs/mainmenu')
				if mainmenu:
					ui_manager = mainmenu.copy(template, name='OpFamUI')
					ui_manager.allowCooking = True

					# Wire up to emptypanel in mainmenu
					emptypanel = mainmenu.op('emptypanel')
					if emptypanel and ui_manager.inputCOMPConnectors:
						ui_manager.inputCOMPConnectors[0].connect(emptypanel)

					if local_dev:
						ui_manager.par.enable = True
						ui_manager.par.display = True
						ui_manager.par.selectpanel = self.ownerComp.op('OpFamUI')

		return ui_manager if not local_dev else self.ownerComp.op('OpFamUI')

# endregion
