"""An explicit, reversible upgrade from TDFam_create to TDXFam_create.

Build and check the replacement in /sys/quiet before touching the original.
Keep the original alive until the new COMP has the same connections, layout,
callback targets and registry ownership. Direct editing never enters this code.
"""

from contextlib import contextmanager
import hashlib
import json
import os
import posixpath
import re


# What TDFam_create itself puts inside a family. Anything else was added by the developer and is carried.
STOCK = ('LICENSE', 'OP_fam', 'OpFamExt', 'annotate1', 'config_datexec_dat', 'datexec1', 'default_callbacks',
         'execute1', 'extensionParExec', 'fam_create', 'fam_create_callback', 'family_info', 'folder1',
         'folder1_callbacks', 'group_mapping', 'installer', 'internal_pars', 'label_replacements', 'os_incompatible',
         'out1', 'parexec1', 'parexec2', 'parexec3', 'pre_release', 'settings', 'src', 'vc_data')
# DATs inside the family that hold what the developer wrote
USER_DATS = ('group_mapping', 'label_replacements', 'os_incompatible', 'settings', 'family_info')
# Parameter pages about TDFam_create itself, not about the family
OWN_PAGES = ('About', 'Version Ctrl')
# Preserve external file and shortcut settings only on the replacement in the live network.
BUILT_IN = ('externaltox', 'enableexternaltox', 'reloadtoxonstart', 'parentshortcut')
BACKUP_FOLDER = 'Backup'
# sha256 of default_callbacks as every TDFam_create from 0.9.0 to 1.0.1 ships it, and as
# TDXFam_create had and has it, after normalized(). A default_callbacks that matches was never edited.
STOCK_CALLBACKS = ('8914fa5f9a42f81ecf9c2a01e09adaceaf190c0f7caf2b678c5436d2729aaf8e',
                   'c1e3514a2a1aa931d5990c35d2a1b7b09d3ee2599422baf07c23550ba29ac099',
                   '68c301a7a1953cec9d0ec50aac0aec687251ff68bcd6f2169213ce8d3be6d8a0')


def normalized(text):
	"""sha256 of a DAT's text without its line endings and the spaces at the ends of its lines."""
	lines = [line.rstrip() for line in str(text).replace('\r\n', '\n').replace('\r', '\n').split('\n')]
	return hashlib.sha256('\n'.join(lines).strip('\n').encode('utf-8')).hexdigest()



class FamilyMigrate:

	def __init__(self, source, refused, studio):
		self.source = source
		self.refused = refused
		self.studio = studio

	def Check(self, legacy, template, wrap=False):
		"""Exercise the same copy operations as Replace, without registering anything."""
		with self._prepared(legacy, template, wrap) as (plan, _, __):
			return plan

	def PackageProblem(self, legacy):
		"""Only recommend wrapping where moving one level deeper can keep the live connections."""
		if self.source.layout.package_of(legacy) != legacy:
			return 'This family already has a package.'
		if self._wires(legacy) or legacy.dock is not None or legacy.docked:
			return 'Keep the current path to preserve wires and docked operators.'
		if legacy.par.externaltox.eval() and legacy.par.enableexternaltox.eval():
			return 'This family reloads an external .tox. Keep its path or detach that link first.'
		return ''

	def _wrap(self, legacy, state):
		problem = self.PackageProblem(legacy)
		if problem:
			raise self.refused(problem)
		network = legacy.parent()
		name = tdu.validName(str(legacy.par.Family.eval())) or legacy.name + '_Package'
		if network.op(name) != legacy:
			name = self._free_name(network, name)
		package = network.path.rstrip('/') + '/' + name
		destination = package + '/' + legacy.name
		state['packageName'] = name
		state['destination'] = destination
		before, after = legacy.path, destination
		for key, path in list(state['targets'].items()):
			if key == 'Packagecomp':
				state['targets'][key] = package
			elif path == before or path.startswith(before + '/'):
				state['targets'][key] = after + path[len(before):]
		# Constant OP paths can point at a child, the family itself or a sibling outside the package.
		# Expressions and binds keep their mode and are checked against the actual target after copying.
		for index, (key, mode, value) in enumerate(state['pars']):
			if key not in state['targets'] or key == 'Packagecomp':
				continue
			if mode == ParMode.CONSTANT:
				target = state['targets'][key]
				# TD resolves bare names beside a COMP and ./children inside it.
				if target.startswith(after + '/'):
					value = '.' + target[len(after):]
				elif after.startswith(target.rstrip('/') + '/'):
					value = posixpath.relpath(target, after)
				else:
					value = posixpath.relpath(target, package)
			else:
				value = self._move_reference(value, before, after)
			state['pars'][index] = key, mode, value
		return package

	def _move_reference(self, text, before, after):
		return re.sub(re.escape(before) + r'(?=/|[^\w]|$)', lambda _: after, text)

	def _inside_references(self, legacy, staged, state):
		"""Rebase absolute parameter references inside the developer's copied networks only."""
		for original in state['inside']:
			root = staged.op(original.name)
			for node in [root] + (root.findChildren() if root.isCOMP else []):
				for par in node.pars():
					if par.isPulse or par.isMomentary or par.isSequence or par.mode == ParMode.EXPORT:
						continue
					mode = par.mode
					field = 'expr' if mode == ParMode.EXPRESSION else 'bindExpr' if mode == ParMode.BIND else 'val'
					value = getattr(par, field)
					if isinstance(value, str) and legacy.path in value and (par.isOP or mode != ParMode.CONSTANT):
						moved = self._move_reference(value, legacy.path, state['destination'])
						if moved != value:
							setattr(par, field, moved)
							par.mode = mode

	def _stage_info(self, legacy, staged, state):
		"""Use the same linked Info COMP as the creation wizard. Never claim an existing sibling."""
		settings = self.studio.op('FamilySettings')
		if settings is None:
			raise self.refused('Update Studio to enable the family editor.')
		for key in ('Infocomp', 'Createinfocomp'):
			if legacy.par[key] is not None:
				raise self.refused('The original family has a custom %s parameter. Resolve the name conflict first.' % key)
		name = settings.module.INFO
		if state['wrap']:
			spot = (400, 0)
		else:
			name = self._free_name(legacy.parent(), name)
			spot = self.source.free_spot(legacy.parent(), 160, 130, legacy.nodeX + 400, legacy.nodeY)
		info = settings.module.attach_info(self.studio, staged, spot, self.refused)
		if info.name != name:
			info.name = name
			staged.par.Infocomp.val = staged.relativePath(info)
		if state['wrap']:
			self.studio.op('FamilyConfig').module.annotate(staged.parent(), 'family_package', 'Family package',
			                                              staged.parent().children)
		state['infoName'] = name
		return posixpath.dirname(state['destination']).rstrip('/') + '/' + name

	@contextmanager
	def _prepared(self, legacy, template, wrap=False):
		layout = self.source.layout
		if not layout.is_legacy(legacy):
			raise self.refused('%s is not a TDFam_create family.' % (legacy.path if legacy else 'Nothing'))
		name = str(legacy.par.Family.eval())
		registry = None
		for candidate in layout.registries():
			owner = candidate.RegisteredFams.get(name)
			if owner is not None and owner.valid:
				if owner != legacy:
					raise self.refused('The family name %s belongs to %s. Rename one of them first.' % (name, owner.path))
				if registry is not None:
					raise self.refused('%s is registered twice. Resolve the duplicate registries before migration.' % name)
				registry = candidate
		for other in [item['family'] for item in layout.catalog().values()] + [self.studio]:
			if other != legacy and (layout.contains(other, legacy) or layout.contains(legacy, other)):
				raise self.refused('Separate %s and %s before migration.' % (legacy.path, other.path))
		package = layout.package_of(legacy)
		if not layout.contains(package, legacy) or package.path == '/':
			raise self.refused('The Package COMP must contain %s.' % legacy.path)
		tox = self.source.Tox(template)
		state = self._read(legacy)
		state.update(wrap=wrap, destination=legacy.path, infoName='', createdPackage=None, createdInfo=None)
		package_path = self._wrap(legacy, state) if wrap else package.path
		installed = registry.InstalledFams.get(name) == legacy if registry is not None else bool(legacy.par.Install.eval())
		if legacy.par.opshortcut.mode != ParMode.CONSTANT:
			raise self.refused('Set the global OP shortcut to a constant before migration so it can be restored safely.')
		if legacy.par.Install.eval() != installed:
			raise self.refused('Install and the registry disagree. Wait for installation to finish or fix it before migration.')
		with self.source.Template(tox) as staged:
			added = self._copy_parameters(legacy, staged, state)
			self._copy_inside(legacy, staged, state['inside'])
			self._copy_dats(staged, state['tables'])
			if wrap:
				staged.name = legacy.name
				staged.nodeX, staged.nodeY = 0, 0
				self._inside_references(legacy, staged, state)
			self.source.SetPackage(staged, staged.parent() if wrap else staged)
			if package != legacy:
				staged.par.Packagecomp.val = legacy.relativePath(package)
			if staged.par.Family.eval() != name:
				raise self.refused('The family name does not resolve in the template. Use a constant name before migrating.')
			info_path = self._stage_info(legacy, staged, state) if wrap or package != legacy else ''
			# In-place migrations keep the internal DATs. The author can choose a sibling later.
			if not info_path and legacy.par['Infocomp'] is None and legacy.par['Createinfocomp'] is None:
				self.studio.op('FamilySettings').module.prepare_internal_info(self.studio, staged, self.refused)
			notes = []
			if wrap:
				notes.append('The family path changes. Check scripts and expressions outside the package that use the old path.')
			if str(legacy.par.externaltox.eval()).strip():
				notes.append('The family links to %s. Save the migrated COMP there before reopening the project.'
				             % legacy.par.externaltox.eval())
			if 'default_callbacks' in state['tables']:
				notes.append('Your edited default_callbacks DAT stays inside the family.')
			folder = self._folder_note(legacy, staged)
			if folder:
				notes.append(folder)
			if added:
				notes.append('Custom parameters copied from this family include %s.' % ', '.join(added))
			for child, stock in self._stock_wires(state['inside'], legacy):
				notes.append('%s will connect to the new %s.' % (child, stock))
			version = legacy.par['Packageversion']
			plan = {'name': name, 'path': legacy.path, 'package': package_path, 'version': str(legacy.par.Version.eval()),
			        'wrap': wrap, 'destination': state['destination'], 'info': info_path,
			        'from': str(version.eval()) if version is not None else '', 'source': template, 'tox': tox,
			        'backup': self._backup_path(legacy), 'installed': installed,
			        'operators': state['targets'].get('Opcomp', ''), 'folder': str(legacy.par.Opfolder.eval()),
			        'callbacks': state['targets'].get('Callbackdat', ''), 'parameters': [p[0] for p in state['pars']],
			        'references': state['targets'], 'tables': sorted(state['tables']),
			        'inside': [c.name for c in state['inside']], 'notes': notes}
			plan['stamp'] = self.source.Stamp(plan, legacy.id, package.id, state['pars'], state['tables'],
			                                  [c.id for c in state['inside']])
			state.update(legacy=legacy, registry=registry, package=package)
			yield plan, staged, state

	def _folder_note(self, legacy, staged):
		"""folder1 is part of the runtime, so an edited Root Folder is replaced. Say so before it happens."""
		roots = []
		for comp in (legacy, staged):
			dat = comp.op('folder1')
			if dat is None or dat.par['rootfolder'] is None:
				return ''
			par = dat.par['rootfolder']
			roots.append(par.expr if par.mode == ParMode.EXPRESSION else par.val)
		if roots[0] == roots[1]:
			return ''
		return ('The Root Folder of folder1 was edited in this family and is not carried over. '
		        'The new family uses %s. The old setting stays in the backup.' % (roots[1] or 'an empty one'))

	def _backup_path(self, legacy):
		"""An exact path to show at review time. Never overwrite another migration's backup."""
		base = '%s/%s/%s_before_TDX' % (project.folder.replace('\\', '/'), BACKUP_FOLDER, legacy.name)
		found, number = base, 1
		while os.path.exists(found + '.tox'):
			number += 1
			found = '%s_%d' % (base, number)
		return found + '.tox'

	def _read(self, legacy):
		pars, targets = [], {}
		for par in legacy.customPars:
			if par.page.name in OWN_PAGES:
				continue
			if par.sequence is not None or par.mode == ParMode.EXPORT:
				raise self.refused('%s uses a sequence or export. Studio cannot migrate it safely. '
				                   'You can keep editing this family on TDFam.' % par.name)
			if par.isPulse:
				continue
			if par.isOP:
				target = par.eval()
				if target is not None:
					targets[par.name] = target.path
				elif par.name in ('Callbackdat', 'Opcomp', 'Packagecomp') and par.mode == ParMode.CONSTANT and par.val:
					raise self.refused('Fix the missing target of %s before migration.' % par.name)
			# Preserve authored OP paths, including ./children and sibling references.
			value = par.expr if par.mode == ParMode.EXPRESSION else par.bindExpr if par.mode == ParMode.BIND else par.val
			pars.append((par.name, par.mode, value))
		tables = {}
		for name in USER_DATS:
			dat = legacy.op(name)
			if dat is None or not dat.isDAT:
				continue
			if getattr(dat, 'isTable', False):
				config = self.studio.op('FamilyConfig').module
				tables[name] = (json.dumps(config.read_info(dat), indent=4, ensure_ascii=False)
				                if name == 'family_info' else config.contents(dat))
			else:
				tables[name] = dat.text
		default = legacy.op('default_callbacks')
		if default is not None and normalized(default.text) not in STOCK_CALLBACKS:
			tables['default_callbacks'] = default.text
		inside = [c for c in legacy.children if c.name not in self.source.layout.REGISTRIES and c.name not in STOCK]
		hook = legacy.op('pre_release')
		if hook is not None and not self.source.layout.factory_reset(hook):
			inside.append(hook)
		return dict(pars=pars, targets=targets, tables=tables, inside=inside)

	def _copy_parameters(self, legacy, staged, state):
		"""Clone missing custom parameter groups and preserve modes, including read-only Version."""
		added = []
		for par in legacy.customPars:
			if par.page.name in OWN_PAGES:
				continue
			if staged.par[par.name] is None:
				page = next((p for p in staged.customPages if p.name == par.page.name), None)
				if page is None:
					page = staged.appendCustomPage(par.page.name)
				try:
					if hasattr(page, 'appendParGroup') and hasattr(par, 'parGroup'):
						page.appendParGroup(par.tupletName, parGroup=par.parGroup, replace=False)
					else:
						page.appendPar(par.tupletName, par=par, replace=False)
				except Exception as exc:
					raise self.refused('Cannot copy the custom parameter %s. %s' % (par.name, exc))
				added.append(par.tupletName)
			match = staged.par[par.name]
			if match is None or match.style != par.style or match.tupletName != par.tupletName:
				raise self.refused('The template has an incompatible parameter for %s.' % par.name)
		for name, mode, value in state['pars']:
			par = staged.par[name]
			if mode == ParMode.CONSTANT:
				par.val = value
			elif mode == ParMode.EXPRESSION:
				par.expr = value
				par.mode = mode
			elif mode == ParMode.BIND:
				par.bindExpr = value
				par.mode = mode
			else:
				raise self.refused('Cannot copy %s in %s mode.' % (name, mode))
		return added

	def _copy_dats(self, staged, tables):
		for name, text in tables.items():
			dat = staged.op(name)
			if dat is None or not dat.isDAT:
				raise self.refused('The template is missing the %s DAT.' % name)
			if dat.par['file'] is not None and dat.par.file.eval():
				raise self.refused('The template links %s to a file. Choose a self-contained template.' % name)
			if isinstance(text, list):
				if not dat.isTable:
					raise self.refused('The template needs a table for %s.' % name)
				self.studio.op('FamilyConfig').module.write(dat, text)
			elif dat.text != text:
				dat.text = text

	def _copy_inside(self, legacy, staged, inside):
		"""copyOPs keeps the internal wires. Reconnect any that cross into the new machinery."""
		names = {c.name for c in inside}
		for child in inside:
			if staged.op(child.name) is not None:
				raise self.refused('The template also contains %s. Rename your operator before migrating.' % child.name)
		if inside:
			staged.copyOPs(inside)
		for child in inside:
			copy = staged.op(child.name)
			if copy is None:
				raise self.refused('Cannot copy %s.' % child.path)
			for side, index, other, other_index in self._wires(child):
				if other.parent() == legacy and other.name not in names:
					self._rewire(copy, [(side, index, staged.op(other.name), other_index)])

	def _stock_wires(self, inside, legacy):
		"""[(added operator, operator of TDFam_create)] for the wires between them."""
		added, found = {c.name for c in inside}, []
		for child in inside:
			for connector in list(child.inputConnectors) + list(child.outputConnectors):
				for other in connector.connections:
					owner = other.owner
					if owner.parent() == legacy and owner.name not in added:
						found.append((child.name, owner.name))
		return found

	def Replace(self, legacy, template, expected=None, wrap=False):
		"""Park the old COMP, then copy the complete replacement into its original location."""
		with self._prepared(legacy, template, wrap) as (plan, staged, state):
			self.source.Confirm(plan, expected)
			network, name, registry = legacy.parent(), plan['name'], state['registry']
			state.update(name=name, path=legacy.path, comp=legacy.name, backup=plan['backup'],
			             installed=plan['installed'], shortcuts=self._shortcuts(registry, name),
			             wires=self._wires(legacy), docked=list(legacy.docked), dock=legacy.dock,
			             position=(legacy.nodeX, legacy.nodeY), shortcut=legacy.par.opshortcut.eval(),
			             cooking=legacy.allowCooking, swapped=False)
			data = legacy.saveByteArray()
			os.makedirs(os.path.dirname(plan['backup']), exist_ok=True)
			with open(plan['backup'], 'xb') as f:
				f.write(data)
			family = None
			try:
				if registry is not None and (registry.UnregisterFamily(legacy) is False or registry.RegisteredFams.get(name) == legacy):
					raise self.refused('%s did not release %s.' % (registry.path, name))
				legacy.allowCooking = 0
				legacy.name = self._free_name(network, state['comp'] + '_before_TDX')
				legacy.nodeX, legacy.nodeY = self.source.free_spot(network, legacy.nodeWidth, legacy.nodeHeight,
				                                                legacy.nodeX, legacy.nodeY - 200)
				if state['shortcut']:
					legacy.par.opshortcut = ''
				if wrap:
					container = network.copy(staged.parent(), name=state['packageName'])
					state['createdPackage'] = container
					container.nodeX, container.nodeY = state['position']
					family = container.op(state['comp'])
				else:
					if state['infoName']:
						info = staged.parent().op(state['infoName'])
						state['createdInfo'] = network.copy(info, name=state['infoName'])
						state['createdInfo'].nodeX, state['createdInfo'].nodeY = info.nodeX, info.nodeY
					family = network.copy(staged, name=state['comp'])
					family.nodeX, family.nodeY = state['position']
				if family is None or family.path != state['destination']:
					raise self.refused('The planned family path is no longer available.')
				family.color, family.comment = legacy.color, legacy.comment
				for tag in legacy.tags:
					if tag != '<FAM>':
						family.tags.add(tag)
				for key in BUILT_IN:
					if legacy.par[key] is not None:
						family.par[key].copy(legacy.par[key])
				if state['shortcut']:
					family.par.opshortcut = state['shortcut']
				state['swapped'] = True
				family.dock = state['dock']
				for dat in state['docked']:
					dat.dock = family
				self._rewire(family, state['wires'])
				self._verify(family, state)
				if wrap:
					container.allowCooking = 1
			except Exception as exc:
				raise self.Rollback(family, state, exc) from exc
		return family, state

	def _verify(self, family, state):
		if not family.valid or family.path != state['destination'] or family.par.Family.eval() != state['name']:
			raise self.refused('The replacement lost its name or path.')
		package = state['createdPackage'] or (family if state['package'] == state['legacy'] else state['package'])
		if self.source.layout.package_of(family) != package:
			raise self.refused('The replacement lost its package.')
		info = family
		if state['infoName']:
			info = state['createdInfo'] or package.op(state['infoName'])
			if info is None or family.par.Infocomp.eval() != info:
				raise self.refused('The replacement lost its Info COMP.')
		for key, path in state['targets'].items():
			target = family.par[key].eval()
			if target is None or target.path != path:
				raise self.refused('%s no longer points at %s.' % (key, path))
		for name, mode, value in state['pars']:
			if name == 'Packagecomp':
				continue
			par = family.par[name]
			actual = par.expr if mode == ParMode.EXPRESSION else par.bindExpr if mode == ParMode.BIND else par.val
			if par.mode != mode or (actual != value and not (par.isOP and name in state['targets'])):
				raise self.refused('The replacement changed %s.' % name)
		for name, text in state['tables'].items():
			dat = (info if name in USER_DATS else family).op(name)
			if isinstance(text, list):
				same = self.studio.op('FamilyConfig').module.contents(dat) == text
			else:
				same = normalized(dat.text) == normalized(text)
			if not same:
				raise self.refused('The replacement changed the %s DAT.' % name)

	def Finish(self, family, state):
		"""Everything that can fail must happen before the old family is destroyed."""
		self._verify(family, state)
		if not self.source.Registered(family, state['name'], state['installed']):
			raise self.refused('The replacement did not finish registering and installing.')
		self.source.layout.sync_callbacks(family)
		self._restore_shortcuts(op.FAMREGISTRY, state['shortcuts'])
		state['legacy'].destroy()

	def Rollback(self, family, state, error):
		"""Release only the candidate we created, then restore the original owner in place."""
		legacy, name = state['legacy'], state['name']
		problems = []
		try:
			if family is not None and family.valid:
				for registry in self.source.layout.registries():
					if registry.RegisteredFams.get(name) == family:
						registry.UnregisterFamily(family)
				for dat in state['docked']:
					if dat.valid and dat.dock == family:
						dat.dock = legacy
				if state['createdPackage'] is None:
					family.destroy()
			for created in (state['createdPackage'], state['createdInfo']):
				if created is not None and created.valid:
					created.destroy()
		except Exception as exc:
			problems.append('removing the replacement failed (%s)' % exc)
		try:
			legacy.name = state['comp']
			legacy.nodeX, legacy.nodeY = state['position']
			if legacy.path != state['path']:
				raise self.refused('could not restore the original path')
			if state['shortcut'] and legacy.par.opshortcut.eval() != state['shortcut']:
				legacy.par.opshortcut = state['shortcut']
			if state['swapped']:
				for dat in state['docked']:
					if dat.valid:
						dat.dock = legacy
				self._rewire(legacy, state['wires'])
			legacy.allowCooking = state['cooking']
		except Exception as exc:
			problems.append('restoring the original COMP failed (%s)' % exc)
		try:
			registry = state['registry']
			if registry is not None:
				if not registry.valid:
					registry = op.FAMREGISTRY
				if registry.RegisteredFams.get(name) is None:
					legacy.ext.OpFamExt.fam_registry = registry
					registry.RegisterFamily(legacy)
				if registry.RegisteredFams.get(name) != legacy:
					raise self.refused('the name is no longer available')
				if state['installed'] and registry.InstalledFams.get(name) != legacy:
					registry.InstallFamily(legacy)
				if (registry.InstalledFams.get(name) == legacy) != state['installed']:
					raise self.refused('the install state changed')
				self._restore_shortcuts(registry, state['shortcuts'])
		except Exception as exc:
			problems.append('restoring the registration failed (%s)' % exc)
		message = 'Recovery needs attention. ' + '. '.join(problems) if problems else 'The original family was restored.'
		return self.refused('Migration failed. %s %s Backup saved at %s.' % (error, message, state['backup']))

	def _restore_shortcuts(self, registry, shortcuts):
		if not shortcuts:
			return
		stored = dict(registry.storage.get('ShortcutDict') or {})
		for key, mappings in shortcuts.items():
			stored.setdefault(key, {}).update(mappings)
		registry.store('ShortcutDict', stored)
		if getattr(registry, 'ShortcutManager', None) is not None:
			registry.ShortcutManager.restore()

	def _shortcuts(self, registry, name):
		"""The keyboard shortcuts of the family, which unregistering it removes."""
		manager = getattr(registry, 'ShortcutManager', None) if registry is not None else None
		if manager is None:
			return {}
		kept = {}
		for key, mappings in manager.shortcutDict.getRaw().items():
			mine = {k: v for k, v in mappings.items() if k[0] == name}
			if mine:
				kept[key] = mine
		return kept

	def _wires(self, comp):
		"""[(input or output, index, other operator, its index)] of the wires of `comp`."""
		wires = []
		for index, connector in enumerate(comp.inputConnectors):
			for other in connector.connections:
				wires.append(('in', index, other.owner, other.index))
		for index, connector in enumerate(comp.outputConnectors):
			for other in connector.connections:
				wires.append(('out', index, other.owner, other.index))
		return wires

	def _rewire(self, family, wires):
		for side, index, other, other_index in wires:
			if other is None or not other.valid:
				raise self.refused('A wire on %s has lost its other end.' % family.path)
			if side == 'in':
				source, target = other.outputConnectors[other_index], family.inputConnectors[index]
			else:
				source, target = family.outputConnectors[index], other.inputConnectors[other_index]
			if source not in target.connections:
				source.connect(target)

	def _free_name(self, network, name):
		found, number = name, 1
		while network.op(found):
			number += 1
			found = '%s%d' % (name, number)
		return found
