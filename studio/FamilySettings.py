"""Family data layout for Studio packages."""

from __future__ import annotations

from functools import lru_cache
import hashlib
import json
import os
import re
import symtable
import unicodedata

INFO = 'TDXFam_Info'
INFO_HELP = ('Holds family_info, settings, group_mapping, label_replacements and os_incompatible. '
             'When empty the family uses the DATs inside it.')
INFO_DATS = ('family_info', 'settings', 'group_mapping', 'label_replacements', 'os_incompatible')
# Stock v1.0.1 TDX template. Keep custom code (including its comments) intact.
STOCK_CONFIG = 'f516f16aa1908c8dc2e3b56372527993b08798b691ca7663d9dd2eb5e17c01b0'
# Earlier templates had the Info COMP link without a native pulse.
PRE_PULSE_CONFIG = 'ae0363d45a5c5a7135ec1f0c2f18556121a6c08f2a318cc9e318476381c707dd'
PRE_COLLECTION_CONFIG = 'd6e75388bcab0fcf939298028f0ff0fa18a9ebde064d1e46912250bed9c30261'
STOCK_WATCH = '92e1367300dbb78d34235a3652a5293b95d9e2da740dc645c401d11d4da4a23b'
STOCK_MANAGERS = (
	('OpManager', 'd4b65f082ecbd0a2a551597276c0a35a3be1a3f1b4afdaed7092416ff2bf4232'),
	('ShortcutManager', '10f2877769ce68c7d40be876a484475588e1f12cd6d7a0e98953db391dbb5476'),
)


def _hash(dat: DAT) -> str:
	body = dat.text.split("Info Header End'''")[-1].strip().replace('\r', '')
	return hashlib.sha256(body.encode()).hexdigest()


def prepare_template(studio: COMP, staged: COMP, refused: type) -> None:
	"""Only on a non-cooking template copy, never on a user's family or the active registry."""
	registry = staged.op('TDXFamRegistry')
	if registry.par['Version'] is None or registry.par.Version.eval() != '1.0.1':
		return
	# In 1.0.1 external state rules can fail to serialize and callback objects can be
	# mistaken for parameter names. Carry the fixes into clean receiving projects too.
	sources = [('TDXFamRegistry/' + name, 'Family' + name, stock) for name, stock in STOCK_MANAGERS]
	sources.extend((('src/config_system', 'FamilyConfig', STOCK_CONFIG),
	                ('src/config_system', 'FamilyConfig', PRE_PULSE_CONFIG),
	                ('src/config_system', 'FamilyConfig', PRE_COLLECTION_CONFIG),
	                ('config_datexec_dat', 'FamilyWatch', STOCK_WATCH)))
	for path, name, stock in sources:
		dat = staged.op(path)
		if not dat or not dat.isDAT or _hash(dat) != stock or dat.par.file.eval():
			continue
		module = studio.op(name)
		if not module or not module.text.strip():
			raise refused('Studio is missing ' + name + '. Update Studio and try again.')
		dat.text = module.text


def _info_controls(family: COMP, refused: type) -> tuple:
	par = family.par['Infocomp']
	pulse = family.par['Createinfocomp']
	if pulse is not None and (par is None or pulse.style != 'Pulse' or pulse.label != 'Create Info COMP'):
		raise refused('Resolve the custom Createinfocomp parameter on %s first.' % family.path)
	if par is not None and (par.style != 'COMP' or par.mode != ParMode.CONSTANT):
		raise refused('Keep the Info COMP parameter in constant mode before moving family data.')
	return par, pulse


def check_info(family: COMP, config: DAT, watch: DAT, refused: type) -> COMP | None:
	"""The only existing sibling we can use is one the family explicitly owns."""
	par, _ = _info_controls(family, refused)
	linked = par.eval() if par is not None else None
	if linked is None and par is not None and par.val:
		raise refused('The Info COMP on %s is missing. Restore the link before moving data.' % family.path)
	if linked is not None and (linked == family or linked.parent() != family.parent()):
		raise refused('The Info COMP must be a sibling of %s.' % family.path)
	if linked is None and family.parent().op(INFO) is not None:
		raise refused('%s is occupied. No family data was replaced.' % family.parent().op(INFO).path)
	for path, module, stock in (('src/config_system', config, (STOCK_CONFIG, PRE_PULSE_CONFIG, PRE_COLLECTION_CONFIG)),
	                            ('config_datexec_dat', watch, (STOCK_WATCH,))):
		dat = family.op(path)
		if dat is None or not dat.isDAT:
			raise refused('The template is missing %s.' % path)
		if _hash(dat) != _hash(module) and _hash(dat) not in stock:
			raise refused('%s has custom code. Use a stock TDXFam_create template to keep those edits safe.' % dat.path)
		if _hash(dat) != _hash(module) and dat.par['file'] is not None and dat.par.file.eval():
			raise refused('Reload the linked file on %s before moving family data.' % dat.path)
	for name in INFO_DATS:
		for owner in (family, linked) if linked else (family,):
			dat = owner.op(name)
			if not dat or not dat.isDAT or (name != 'family_info' and not dat.isTable):
				raise refused('Missing or incompatible %s in %s.' % (name, owner.path))
			if owner == family and dat.par['file'] is not None and dat.par.file.eval():
				raise refused('The %s DAT has a file link. Keep it inside the family or unlink it first.' % name)
	return linked


def prepare_internal_info(studio: COMP, family: COMP, refused: type) -> None:
	"""An unwrapped migration can use internal data even with an older or custom runtime."""
	for path, module in (('src/config_system', 'FamilyConfig'), ('config_datexec_dat', 'FamilyWatch')):
		dat, current = family.op(path), studio.op(module)
		if not dat or not current or _hash(dat) != _hash(current):
			return
	install_info_controls(family, refused)


def install_info_controls(family: COMP, refused: type) -> None:
	"""The same Family page and live DAT targets work with or without a sibling."""
	par, pulse = _info_controls(family, refused)
	if par is None:
		par = family.par.Opcomp.page.appendCOMP('Infocomp', label='Info COMP', replace=False)[0]
		par.order = family.par.Opcomp.order - 0.5
		par.help = INFO_HELP
	if pulse is None:
		par.startSection = True
		pulse = par.page.appendPulse('Createinfocomp', label='Create Info COMP', replace=False)[0]
		pulse.order = par.order + 0.25
		pulse.help = ('Copy the five internal family DATs to a new sibling and link it here. '
		              'Clear Info COMP first to make another copy. Existing COMPs stay unchanged.')
	enable = 'me.par.Infocomp.mode == ParMode.CONSTANT and me.par.Infocomp.eval() is None'
	if pulse.enableExpr != enable:
		pulse.enableExpr = enable
	watcher = family.op('config_datexec_dat')
	expr = ("' '.join((parent().par.Infocomp.eval() or parent()).path + '/' + n for n in %r)"
	        % (INFO_DATS,))
	if watcher.par.dat.expr != expr:
		watcher.par.dat.expr = expr
	watcher.par.dat.mode = ParMode.EXPRESSION


def attach_info(studio: COMP, family: COMP, spot: tuple, refused: type) -> COMP:
	"""Create from the original values once. Replaying only updates wiring and stock code."""
	config, watch = studio.op('FamilyConfig'), studio.op('FamilyWatch')
	if config is None or watch is None or not hasattr(config.module, 'create_info_comp'):
		raise refused('Update Studio to enable the family editor.')
	linked = check_info(family, config, watch, refused)
	install_info_controls(family, refused)
	for path, module in (('src/config_system', config), ('config_datexec_dat', watch)):
		dat = family.op(path)
		if _hash(dat) != _hash(module):
			dat.text = module.text
	if linked:
		for name in INFO_DATS:
			family.op(name).expose = False
		return linked
	try:
		return config.module.create_info_comp(family, spot)
	except Exception as exc:
		raise refused('Could not create the Info COMP. %s' % exc) from exc


# The authoring controls a developer can change after the creation wizard.
FIELDS = ('Family', 'Version', 'Colorr', 'Colorg', 'Colorb', 'Index', 'Compatibletypes',
          'Opcomp', 'Opfolder', 'Installonstart', 'Colorfileops', 'Enforceopcolors')
COLORS = ('Colorr', 'Colorg', 'Colorb')
TOGGLES = ('Installonstart', 'Colorfileops', 'Enforceopcolors')


def _stamp(value: object) -> str:
	# Order matters for group columns and replacement rules.
	return hashlib.sha256(json.dumps(value, ensure_ascii=False).encode()).hexdigest()


@lru_cache(maxsize=1)
def _callback_names(text: str) -> tuple:
	"""Inspect module bindings without importing or executing an author's script."""
	try:
		symbols = symtable.symtable(text, '<callbacks>', 'exec').get_symbols()
	except SyntaxError as exc:
		return (), 'Fix the Python syntax on line %s before adding definitions.' % (exc.lineno or '?')
	except (ValueError, RecursionError, OverflowError):
		return (), 'Check the callback script in the editor before adding definitions.'
	# Imports, classes and assignments also reserve names. A nested def does not.
	return tuple(s.get_name() for s in symbols if s.get_name().startswith('on')
	             and (s.is_assigned() or s.is_imported())), ''


def _callback_template(family: str, *hints: str) -> str:
	"""Share the preview, clipboard and DAT source. The example stays inert until edited."""
	return '\n'.join([
		'def {name}(info):',
		*('    # ' + hint for hint in hints),
		'    #',
		'    # Example using a saved family setting',
		'    # family = ' + family,
		"    # folder = family.Config['settings'].get('output_folder')",
		'    pass',
	])


_CALLBACK_TEMPLATES = {
	# OP Create forwards the popup's original ownerComp through the family hook.
	'menu': _callback_template(
		"op.FAMREGISTRY.GetFamilyOwner(info['family'])",
		"info['item'] is the clicked menu label.",
		"info['opType'] is the operator type in OP Create.",
		"info['opLabel'] is the operator's display name.",
		"info['menuEntry'] holds the original menu entry.",
	),
	'shortcut': _callback_template(
		"info['ownerComp']",
		"Runs once per matching selected operator.",
		"info['op'] is the selected operator.",
		"info['shortcut'] is the key combination, e.g. 'ctrl.r'.",
		"info['opType'] is the operator type.",
	),
}


def _callback_target(family: COMP) -> tuple:
	"""Resolve the parameter once. Callback edits have a separate stamp from the settings draft."""
	par = family.par['Callbackdat']
	dat = par.eval() if par is not None else None
	if dat is None:
		return None, {'problem': 'Choose a Callback DAT on the family or pulse Create Callbacks.'}
	if dat.OPType != 'textDAT' or not dat.isEditable or dat.par['edit'] is None or not dat.par.edit.enable:
		return None, {'problem': 'The Callback DAT at %s is not an editable Text DAT.' % dat.path}
	text = dat.text
	names, issue = _callback_names(text)
	target = _stamp([family.id, dat.id, dat.path])
	# A linked DAT or a temporary edit file can have independent unsaved edits.
	# Offer a clipboard snippet instead of overwriting either side.
	file = dat.par.file.eval() or getattr(dat, 'editingFile', None) or ''
	return dat, dict(path=dat.path, target=target, names=names, issue=issue, manual=bool(file),
	                 templates=_CALLBACK_TEMPLATES, stamp=_stamp([target, text, str(file), _CALLBACK_TEMPLATES]))


def callbacks(family: COMP) -> dict:
	return _callback_target(family)[1]


def _checked_callbacks(store, target: str) -> tuple:
	dat, current = _callback_target(store.family)
	if 'problem' in current:
		raise store.refused(current['problem'])
	if current['target'] != target:
		raise store.refused('The family now uses a different Callback DAT. Check the path and try again.')
	return dat, current


def edit_callbacks(store, target: str) -> None:
	dat, _ = _checked_callbacks(store, target)
	try:
		dat.par.edit.pulse()
	except Exception as exc:
		raise store.refused('Could not open %s. Check the text editor in TouchDesigner preferences. %s' %
		                    (dat.path, exc)) from exc


def define_callback(store, message: dict, change_type) -> tuple:
	"""Only accept a function name and template kind from the page, never Python source."""
	dat, current = _checked_callbacks(store, message.get('target'))
	name = message.get('name')
	if (not isinstance(name, str) or not name.startswith('on') or name == 'on' or not name.isidentifier()
			or unicodedata.normalize('NFKC', name) != name):
		raise store.refused('Use a Python name starting with on, such as onAction.')
	if current['issue']:
		raise store.refused(current['issue'])
	if name in current['names']:
		raise store.refused('%s is already in %s. Use Edit callbacks.' % (name, dat.path))
	if message.get('stamp') != current['stamp'] or message.get('copy') is not current['manual']:
		raise store.refused('The callback script changed. Review the definition again.')
	if 'kind' in message:
		kind = message['kind']
		if not isinstance(kind, str) or kind not in _CALLBACK_TEMPLATES:
			raise store.refused('Choose a menu or shortcut callback.')
		stub = _CALLBACK_TEMPLATES[kind].format(name=name) + '\n'
	else:
		# Older Studio pages previewed a plain definition without a kind.
		stub = 'def %s(info):\n    pass\n' % name
	if current['manual']:
		ui.clipboard = stub
		return dat, None
	before = dat.text
	newline = '\r\n' if '\r\n' in before else '\n'
	separator = (newline * (2 if before.endswith('\n') else 3)) if before else ''
	after = before + separator + stub.replace('\n', newline)
	try:
		compile(after, dat.path, 'exec')
	except (SyntaxError, ValueError, RecursionError, OverflowError) as exc:
		raise store.refused('Fix the Python in %s before adding a function. %s' % (dat.path, exc)) from exc
	change = change_type(dat, before, after)
	change.write(after)
	return dat, change


def _validate_menu(info: dict) -> None:
	entries = info.get('PopMenu', [])
	if (not isinstance(entries, list) or any(not isinstance(item, dict)
			or not isinstance(item.get('label'), str) for item in entries)):
		raise ValueError('family_info.PopMenu needs a list of items with labels.')


def describe(store, config) -> dict:
	"""The comparison stamp covers live DATs, including changes made by callbacks."""
	family = store.family
	values, locked = {}, []
	for name in FIELDS:
		par = family.par[name]
		if par is None:
			continue
		if par.mode != ParMode.CONSTANT:
			locked.append(name)
		value = par.eval()
		values[name] = (value.path if value else '') if par.isOP else value
	owner = config.info_comp(family)
	result = dict(values=values, locked=locked, info=owner.path, config=config.read_document(family))
	if (owner == family and store.package != family and family.op('TDXFamRegistry')
			and (family.par['Infocomp'] is None or family.par.Infocomp.style == 'COMP')
			and store.layout.contains(store.package, family.parent()) and not family.parent().op(INFO)):
		result['moveTo'] = family.parent().path.rstrip('/') + '/' + INFO
	_validate_menu(result['config']['family_info'])
	result['stamp'] = _stamp([family.id, owner.id, store.package.path, result])
	return result


def move_info(store, studio, maker, expected: str) -> COMP:
	"""Opt in an existing TDX package only after reviewing its current values and destination."""
	family = store.family
	config, watch = studio.op('FamilyConfig'), studio.op('FamilyWatch')
	current = describe(store, config.module)
	if current['stamp'] != expected or not current.get('moveTo'):
		raise store.refused('The family data or destination changed. Review Settings again.')
	if family.par.enableexternaltox.eval() and family.par.externaltox.eval():
		raise store.refused('This family reloads an external .tox. Detach that link before moving its data.')
	check_info(family, config, watch, store.refused)
	spot = maker.free_spot(family.parent(), 160, 130, family.nodeX + 400, family.nodeY)
	watcher = family.op('config_datexec_dat')
	target = watcher.par.dat
	if target.mode not in (ParMode.CONSTANT, ParMode.EXPRESSION):
		raise store.refused('The DAT Execute target is driven externally. Keep this family’s current layout.')
	mode, expression, value = target.mode, target.expr, target.val
	had_par = family.par['Infocomp'] is not None
	section = family.par.Infocomp.startSection if had_par else False
	had_pulse = family.par['Createinfocomp'] is not None
	exposed = [(family.op(name), family.op(name).expose) for name in INFO_DATS]
	sources = [(dat, dat.text) for dat in (family.op('src/config_system'), watcher)]
	info = None
	try:
		info = attach_info(studio, family, spot, store.refused)
		if info.path != current['moveTo'] or family.ExportConfig() != current['config']:
			raise store.refused('The moved config could not be verified.')
		store.RefreshFamily()
		return info
	except Exception as exc:
		if family.par['Infocomp'] is not None:
			family.par.Infocomp.val = ''
		target.val = value
		target.expr = expression or ''
		target.mode = mode
		for dat, visible in exposed:
			dat.expose = visible
		for dat, source in sources:
			if dat.text != source:
				dat.text = source
		if not had_pulse and family.par['Createinfocomp'] is not None:
			family.par.Createinfocomp.destroy()
		if had_par:
			family.par.Infocomp.startSection = section
		if not had_par and family.par['Infocomp'] is not None:
			family.par.Infocomp.destroy()
		if info is not None and info.valid:
			info.destroy()
		raise store.refused('Could not move the family data. %s' % exc) from exc


def _config_patch(config, original: dict, document: dict) -> dict:
	"""Only write the sections the user edited. Preserve order and unknown fields."""
	data = config.changes(document)
	_validate_menu(data.get('family_info', {}))
	current = config.changes(original)
	tables, patch = {}, {}
	for name, values in data.items():
		if _stamp(values) != _stamp(current.get(name)):
			(tables if name in config.TABLES else patch)[name] = values
	if tables:
		patch['tables'] = tables
	return patch



class GroupsChange:
	"""The groups of the Groups page before and after, for restore() of OperatorStore."""

	def __init__(self, store, config, after: dict):
		self.store, self.config = store, config
		self.before, self.after = self.read(), list(after.items())

	def read(self) -> list | None:
		if not self.store.family.valid:
			return None
		return list(self.config.read_document(self.store.family)['tables']['group_mapping'].items())

	def write(self, groups: list) -> None:
		ok, message = self.config.ConfigManager(self.store.ext).import_config({'tables': {'group_mapping': dict(groups)}})
		if not ok:
			raise self.store.refused(message)


def add_to_group(store, config, op_types: list, group: str) -> list:
	"""Put operators last in a group of the Groups page, and take them out of any other. Operators that
	are in it stay where they are. Returns the changes as a list restore() can undo."""
	def key(name):
		return str(name).lower().replace(' ', '_')
	groups = config.read_document(store.family)['tables']['group_mapping']
	there = {key(name) for name in groups.get(group, ())}
	moved = [name for name in op_types if key(name) not in there]
	taken = {key(name) for name in op_types}
	after = {name: [other for other in types if name == group or key(other) not in taken] for name, types in groups.items()}
	after[group] = after.get(group, []) + moved
	change = GroupsChange(store, config, after)
	if change.before == change.after:
		return []
	change.write(change.after)
	store.RefreshFamily()
	return [change]


def _masters(store, path: str) -> COMP | None:
	if not path or path == '@new':
		return None
	target = op(path)
	if (target is None or not target.isCOMP or target in (store.family, store.package)
			or not store.layout.contains(store.package, target) or store.layout.is_family(target)
			or store.layout.contains(target, store.family)):
		raise store.refused('Choose an operators COMP inside this package, or create one.')
	if target == store.family.par.Opcomp.eval():
		return target
	# Pointing Opcomp at a family runtime or someone else's masters would deploy manifests there.
	for entry in store.layout.catalog().values():
		other = entry['family']
		if other != store.family and (other.par.Opcomp.eval() == target or store.layout.contains(other, target)):
			raise store.refused('That COMP belongs to another family.')
	if target == store.family.op('src') or target == store.family.op('internal_pars') or target.op('OpFamRegistryExt'):
		raise store.refused('Choose a container of operator masters, outside the family runtime.')
	if any(c.OPType != 'annotateCOMP' and not (c.isCOMP and c.op('FamManifest')
			and '<FAM:%s>' % store.name in c.op('FamManifest').tags) for c in target.children):
		raise store.refused('Choose an empty COMP or a container of this family’s masters.')
	return target


def _validated(store, maker, current: dict, proposed: dict) -> dict:
	old = current['values']
	if not isinstance(proposed, dict) or set(proposed) - set(old):
		raise store.refused('Unknown family setting. Refresh Studio to get the current fields.')
	changed = {key: value for key, value in proposed.items() if old[key] != value}
	for name in changed:
		if name in current['locked']:
			raise store.refused('%s is driven by an expression, bind or export. Edit it in TouchDesigner.' % name)
	if set(changed).intersection(('Family', 'Version', *COLORS)):
		values = dict(old, **changed)
		# Older families can have non-wizard names and versions. Do not validate unchanged values.
		if 'Family' in changed:
			changed['Family'] = maker.Identity(values['Family'], '0.1.0', None, store.family)[0]
		if 'Version' in changed:
			if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', str(values['Version']).strip()):
				raise store.refused('Use a version like 1.2.3.')
			changed['Version'] = str(values['Version']).strip()
		for name in COLORS:
			if name in changed and (not isinstance(changed[name], (int, float)) or not 0 <= changed[name] <= 1):
				raise store.refused('Each color channel must be between 0 and 1.')
	if 'Index' in changed and (not isinstance(changed['Index'], int) or changed['Index'] < -1):
		raise store.refused('Use a whole number for the tab index, or -1 for automatic ordering.')
	if 'Compatibletypes' in changed and not isinstance(changed['Compatibletypes'], str):
		raise store.refused('Compatible types must be a list of names separated by spaces.')
	for name in TOGGLES:
		if name in changed:
			if changed[name] not in (0, 1):
				raise store.refused('Choose on or off for %s.' % name)
			changed[name] = int(changed[name])
	if 'Opfolder' in changed and changed['Opfolder']:
		changed['Opfolder'] = maker.Folder(store.name, changed['Opfolder'])
		path = os.path.normcase(os.path.realpath(os.path.join(project.folder, changed['Opfolder'])))
		for entry in store.layout.catalog().values():
			other = entry['family']
			folder = other.par.Opfolder.eval()
			if other != store.family and folder and os.path.normcase(os.path.realpath(os.path.join(project.folder, folder))) == path:
				raise store.refused('That folder belongs to %s. Choose a separate folder.' % entry['name'])
	if 'Opcomp' in changed:
		target = _masters(store, changed['Opcomp'])
		if target is not None:
			changed['Opcomp'] = store.family.relativePath(target)
	return changed


def apply(store, maker, config, proposed: dict, document: dict, expected: str) -> None:
	"""Validate everything before editing. A stale browser cannot overwrite a callback import."""
	family = store.family
	try:
		current = describe(store, config)
		if current['stamp'] != expected:
			raise store.refused('The family changed in TouchDesigner. Reload its settings before saving.')
		patch = _config_patch(config, current['config'], document)
		changed = _validated(store, maker, current, proposed)
	except (ValueError, TypeError) as exc:
		raise store.refused(str(exc)) from exc

	original = {name: family.par[name].val for name in changed}  # constant-mode authored paths, for rollback
	made, folder = None, None
	manager = config.ConfigManager(store.ext)
	try:
		if changed.get('Opfolder'):
			path = os.path.join(project.folder, changed['Opfolder'])
			if not os.path.isdir(path):
				os.makedirs(path)
				folder = path
		if changed.get('Opcomp') == '@new':
			home = store.package
			spot = maker.free_spot(home, 160, 130, 200, 0)
			made = home.create(baseCOMP, 'custom_operators')
			made.nodeX, made.nodeY = spot
			made.allowCooking = 0
			changed['Opcomp'] = family.relativePath(made)
		if patch:
			ok, message = manager.import_config(patch)
			if not ok:
				raise store.refused(message)
		for name, value in changed.items():
			family.par[name].val = value
		if 'Family' in changed:
			if store.registry.UpdateFamilyName(family, changed['Family']) is False:
				raise store.refused('The registry could not rename this family.')
			store.name = changed['Family']
		# Parameter Execute callbacks may arrive later in this frame.
		if 'Opcomp' in changed:
			store.ext.Properties['operators_comp'] = family.par.Opcomp.eval()
		if 'Opfolder' in changed:
			store.ext.Properties['operators_folder'] = family.par.Opfolder.eval()
			store.files.refresh_cache(store.name, family.par.Opfolder.eval())
		store.RefreshFamily()
	except Exception as exc:
		for name, value in original.items():
			family.par[name].val = value
		if 'Family' in changed and store.name != original['Family']:
			store.registry.UpdateFamilyName(family, original['Family'])
			store.name = original['Family']
		if 'Opcomp' in changed:
			store.ext.Properties['operators_comp'] = family.par.Opcomp.eval()
		if 'Opfolder' in changed:
			store.ext.Properties['operators_folder'] = family.par.Opfolder.eval()
			store.files.refresh_cache(store.name, family.par.Opfolder.eval())
		if made is not None and made.valid:
			made.destroy()
		if folder and not os.listdir(folder):
			os.rmdir(folder)
		if patch:
			ok, reason = manager.import_config(current['config'])
			if not ok:
				raise store.refused('Save failed (%s). Check the original DATs. %s' % (exc, reason)) from exc
		raise store.refused('Could not save family settings. %s' % exc) from exc
