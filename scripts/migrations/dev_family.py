"""Migration: the template becomes the DEV family, with a set of example operators of its own.

Run in the main opfam-create_dev.toe (TD 2023), with the checkout on the branch that holds
this file, from TouchDesigner's textport:

	exec(open(project.folder + '/scripts/migrations/dev_family.py', encoding='utf-8').read())

wait for the line "ready", then save the project. Set DRY_RUN = True below to only print what
would change. Safe to run again: it skips what is already in place.

The template is the family COMP that the release is made from. In the dev project it is
installed under a test name, with whatever operators the last test left in it. This gives it
a fixed name, DEV, and six small operators in the style of the Demo family, so that there is
always something known to place while working on the framework:

	Generators   Spot       a soft round spot in one color
	             Gradient   a blend from one color to another
	Effects      Pixelate   the image in large square pixels
	             Edges      the outlines in the image
	             Shift      the image moved, wrapping around the edges
	             Mask       the first image where the second is bright

Their parameters cover the common styles: Float, Int, Toggle, Menu, RGB and XY.

What it changes, in this order, a few frames apart because the family reacts to each step:
 1. Operator Folder of the family is cleared, and the masters in its Opcomp that are not in
    the list above are deleted. Only with REMOVE_OLD = True. The files in the folder stay.
 2. Family is set to DEV.
 3. A custom_operators COMP is made beside the family when Opcomp points at none, and the six
    masters are built in it.
 4. An Info COMP is made beside the family when Infocomp points at none. The groups and the
    summary of the family are written into it.
 5. Install and Install on Start are turned on.
 6. A note, dev_family_note, is put around the family, its custom_operators and its Info
    COMP, with NOTE_TITLE and NOTE_TEXT below. The three tiles are put in a row first. If
    another operator or annotation stands in the frame of the note, the row is moved along
    the 200 grid to the nearest place where the frame is free. Only tiles move.

Nothing inside the template changes, so the release is the same: its own release script
still resets the name, the Opcomp and the Info COMP. The note is part of the project
network and does not travel with the release.

The note on a later run:
 - Its text is replaced only if it is still one this script wrote (NOTE_TEXT, or an entry of
   OLD_NOTE_TEXTS). A text edited by hand is left alone, with a WARNING.
 - A note that no longer has the three tiles inside it is left alone, with a WARNING. Delete
   the note and run the script again to get a new one.

What exists and differs is left alone, with a WARNING line that says what to do by hand.
Operators that are already placed in the project are never touched; the copies of a deleted
master stay where they are and no longer belong to a family.

Keep this file ASCII. It must run in TD 2023.
"""
import json
import math

DRY_RUN = False
REMOVE_OLD = True        # delete the masters the family had before and unlink its operator folder
SEARCH_ROOT = '/'        # narrow this if the template is found more than once

TOPIC = 'dev_family'
FAMILY = 'DEV'
ANCHOR_FILE = 'install_scripts/OpFamExt.py'      # the extension DAT of the template reads this file
SUMMARY = 'The family used while working on TDXFam: two generators and four effects.'
STEP = 10                # frames between the steps

NOTE = 'dev_family_note'
NOTE_TITLE = 'DEV: the family for working on TDXFam'
NOTE_TEXT = '\n'.join((
	'TDXFam_create is the template: the family COMP that is released as TDXFam_create.tox. '
	'In this project it is installed as the family DEV, so that there is always something known '
	'to place while working on the framework. Its operators are on the DEV tab of OP Create.',
	'',
	'custom_operators holds the masters of its six example operators: Spot, Gradient, Pixelate, '
	'Edges, Shift and Mask.',
	'TDXFam_Info holds its settings: the summary, the groups and labels of OP Create.',
	'',
	'Both stand beside the template, not inside it. A release resets the name of the template and '
	'unlinks both, so none of this is in TDXFam_create.tox.',
	'Set up by scripts/migrations/dev_family.py. More in docs/tdx-integration.md.',
))
OLD_NOTE_TEXTS = ()      # texts of earlier versions of this script, which a run may replace

PAD = 70                 # left, right and below the tiles
TEXT_ROOM = 260          # above the tiles: the title (30) and the text (about 190 at this width in TD 2025.33070)
GAP = 30                 # kept free between the frame and other operators
NOTE_GAP = 400           # kept free between the frame and other annotations
REACH = 8                # how many grid steps away a free place is looked for

UNIT = {'min': 0, 'max': 1, 'clampMin': True, 'clampMax': True, 'normMin': 0, 'normMax': 1}
DIRECTIONS = (('horizontal', 'Horizontal'), ('vertical', 'Vertical'), ('radial', 'Radial'), ('circular', 'Circular'))

# One entry per master.
# Parameters: (name, style, label, default, attributes, help). A tuple as default is one value per component.
# Operators: (name, type, x, y, parameters, inputs). A value that starts with '=' is an expression.

MASTERS = {
	'spot': {
		'label': 'Spot', 'group': 'Generators',
		'summary': 'A soft round spot in one color, on black.',
		'search_words': ['circle', 'dot', 'light'],
		'parameters': [
			('Radius', 'Float', 'Radius', 0.25,
			 {'min': 0, 'max': 1, 'clampMin': True, 'normMin': 0, 'normMax': 1},
			 'Radius of the spot, as a fraction of the width of the image.'),
			('Softness', 'Float', 'Softness', 0.2, UNIT,
			 'How far the edge fades out, as a fraction of the width of the image. 0 is a hard edge.'),
			('Color', 'RGB', 'Color', (1.0, 0.85, 0.55), {}, 'Color of the spot.'),
		],
		'operators': [
			('circle1', circleTOP, 0, 0,
			 {'radiusx': '=parent().par.Radius', 'radiusy': '=parent().par.Radius',
			  'softness': '=parent().par.Softness',
			  'fillcolorr': '=parent().par.Colorr', 'fillcolorg': '=parent().par.Colorg',
			  'fillcolorb': '=parent().par.Colorb', 'bgalpha': 1}, ()),
			('out1', outTOP, 200, 0, {}, ('circle1',)),
		],
	},
	'gradient': {
		'label': 'Gradient', 'group': 'Generators',
		'summary': 'Blends from one color to another across the image.',
		'search_words': ['ramp', 'fade', 'background'],
		'parameters': [
			('Colora', 'RGB', 'Color A', (0.05, 0.1, 0.3), {}, 'Color where the gradient starts.'),
			('Colorb', 'RGB', 'Color B', (1.0, 0.55, 0.2), {}, 'Color where the gradient ends.'),
			('Direction', 'Menu', 'Direction', 'vertical',
			 {'menuNames': [name for name, label in DIRECTIONS], 'menuLabels': [label for name, label in DIRECTIONS]},
			 'Horizontal runs from left to right, Vertical from bottom to top, Radial around the '
			 'centre and Circular from the centre outwards.'),
		],
		'operators': [
			('color1', constantTOP, 0, 0,
			 {'colorr': '=parent().par.Colorar', 'colorg': '=parent().par.Colorag', 'colorb': '=parent().par.Colorab'}, ()),
			('color2', constantTOP, 0, -150,
			 {'colorr': '=parent().par.Colorbr', 'colorg': '=parent().par.Colorbg', 'colorb': '=parent().par.Colorbb'}, ()),
			# Black to white. eval() gives the name of the direction, the parameter itself its position in the menu
			('ramp1', rampTOP, 0, -300, {'type': '=parent().par.Direction.eval()'}, ()),
			# The ramp picks between the two colors: the first where it is white, the second where it is black
			('matte1', matteTOP, 200, 0, {'mattechannel': 'luminance'}, ('color2', 'color1', 'ramp1')),
			('out1', outTOP, 400, 0, {}, ('matte1',)),
		],
	},
	'pixelate': {
		'label': 'Pixelate', 'group': 'Effects',
		'summary': 'Shows the image in large square pixels.',
		'search_words': ['mosaic', 'blocks', 'lowres'],
		'parameters': [
			('Size', 'Int', 'Size', 16,
			 {'min': 1, 'clampMin': True, 'normMin': 1, 'normMax': 64},
			 'Width and height of one block, in pixels of the image. 1 leaves the image as it is.'),
		],
		'operators': [
			('in1', inTOP, 0, 0, {}, ()),
			('small1', resolutionTOP, 200, 0,
			 {'outputresolution': 'custom', 'inputfiltertype': 'nearest',
			  'resolutionw': "=max(1, int(op('in1').width / parent().par.Size))",
			  'resolutionh': "=max(1, int(op('in1').height / parent().par.Size))"}, ('in1',)),
			('large1', resolutionTOP, 400, 0,
			 {'outputresolution': 'custom', 'inputfiltertype': 'nearest',
			  'resolutionw': "=op('in1').width", 'resolutionh': "=op('in1').height"}, ('small1',)),
			('out1', outTOP, 600, 0, {}, ('large1',)),
		],
	},
	'edges': {
		'label': 'Edges', 'group': 'Effects',
		'summary': 'Draws the outlines in the image, alone or over the image.',
		'search_words': ['outline', 'contour', 'lines'],
		'parameters': [
			('Strength', 'Float', 'Strength', 2.0,
			 {'min': 0, 'clampMin': True, 'normMin': 0, 'normMax': 10},
			 'Brightness of the outlines. Weak edges only show at higher values.'),
			('Mix', 'Float', 'Mix', 1.0, UNIT, 'Blend between the image at 0 and its outlines at 1.'),
		],
		'operators': [
			('in1', inTOP, 0, 0, {}, ()),
			('edge1', edgeTOP, 200, -150, {'strength': '=parent().par.Strength', 'alphaoutputmenu': 'one'}, ('in1',)),
			('cross1', crossTOP, 400, 0, {'cross': '=parent().par.Mix', 'size': 'input1'}, ('in1', 'edge1')),
			('out1', outTOP, 600, 0, {}, ('cross1',)),
		],
	},
	'shift': {
		'label': 'Shift', 'group': 'Effects',
		'summary': 'Moves the image. What leaves on one side comes back on the other.',
		'search_words': ['offset', 'scroll', 'wrap'],
		'parameters': [
			('Offset', 'XY', 'Offset', (0.25, 0.0), {'normMin': -1, 'normMax': 1},
			 'How far the image moves, as a fraction of its width and of its height.'),
		],
		'operators': [
			('in1', inTOP, 0, 0, {}, ()),
			('transform1', transformTOP, 200, 0,
			 {'tx': '=parent().par.Offsetx', 'ty': '=parent().par.Offsety', 'extend': 'repeat'}, ('in1',)),
			('out1', outTOP, 400, 0, {}, ('transform1',)),
		],
	},
	'mask': {
		'label': 'Mask', 'group': 'Effects',
		'summary': 'Shows the first image where the second image is bright.',
		'search_words': ['matte', 'cutout', 'stencil'],
		'parameters': [
			('Invert', 'Toggle', 'Invert', False, {}, 'Shows the first image where the second is dark instead.'),
		],
		'operators': [
			('in1', inTOP, 0, 0, {'connectorder': 0}, ()),
			('in2', inTOP, 0, -150, {'connectorder': 1}, ()),
			('mono1', monochromeTOP, 200, -150, {}, ('in2',)),
			('level1', levelTOP, 400, -150, {'invert': '=parent().par.Invert'}, ('mono1',)),
			('comp1', compositeTOP, 600, 0, {'operand': 'multiply', 'size': 'input1'}, ('in1', 'level1')),
			('out1', outTOP, 800, 0, {}, ('comp1',)),
		],
	},
}


def _log(message):
	print('[%s migration] %s' % (TOPIC, message))


def _par(owner, name):
	return getattr(owner.par, name, None)


def _does(verb):
	"""'removing' for a real run, 'would remove' for a dry run."""
	if not DRY_RUN:
		return verb
	return 'would ' + {'removing': 'remove', 'clearing': 'clear', 'setting': 'set', 'making': 'make',
	                   'building': 'build', 'turning on': 'turn on', 'moving': 'move', 'adding': 'add',
	                   'replacing': 'replace'}[verb]


def _find_family():
	"""The template: the parent of the only DAT that reads the family extension from its file."""
	found = []
	for dat in op(SEARCH_ROOT).findChildren(type=DAT):
		par = _par(dat, 'file')
		if par is None:
			continue
		for value in (par.val, par.expr):
			if value and str(value).replace('\\', '/').rstrip('\'" )').endswith(ANCHOR_FILE):
				found.append(dat.parent())
				break
	if len(found) == 1 and _par(found[0], 'Family') is not None and _par(found[0], 'Opcomp') is not None:
		return found[0]
	_log('STOP: expected exactly one family COMP with a DAT that reads %s, found %s. Set SEARCH_ROOT and run again.'
	     % (ANCHOR_FILE, [c.path for c in found]))
	return None


def _registry():
	return getattr(op, 'FAMREGISTRY', None)


def _name_is_free(family):
	"""Whether the family can take the name: nobody else registered it."""
	registry = _registry()
	owner = registry.RegisteredFams.get(FAMILY) if registry is not None else None
	return owner is None or owner == family


def _beside(family, taken):
	"""A free spot on the row of the family, to its right."""
	tiles = [c for c in family.parent().children if c.OPType != 'annotateCOMP'] + taken
	y = family.nodeY
	for column in range(1, 20):
		x = (int(family.nodeX) // 200 + column) * 200
		if not any(x < c.nodeX + c.nodeWidth + 20 and x + 180 > c.nodeX and
		           y < c.nodeY + c.nodeHeight + 20 and y + 150 > c.nodeY for c in tiles):
			return x, y
	return (int(family.nodeX) // 200 + 20) * 200, y


def _data_dat(family, name):
	"""A DAT with the settings of the family: in its Info COMP, else its own."""
	par = _par(family, 'Infocomp')
	owner = par.eval() if par is not None and par.style == 'COMP' else None
	return (owner.op(name) if owner is not None else None) or family.op(name)


def _set(target, name, value):
	par = _par(target, name)
	if par is None:
		_log('WARNING %s has no parameter %s in this build' % (target.path, name))
	elif isinstance(value, str) and value.startswith('='):
		par.expr = value[1:]
	else:
		par.val = value


def _build(network, rows):
	for name, kind, x, y, pars, inputs in rows:
		new = network.create(kind, name)
		new.nodeX, new.nodeY = x, y
		new.viewer = False
		# A Ramp TOP comes with a DAT for its colors. Keep it right below the Ramp
		for index, docked in enumerate(new.docked):
			docked.nodeX = x + index * (docked.nodeWidth + 20)
			docked.nodeY = y - docked.nodeHeight - 30
			docked.viewer = False
	for name, kind, x, y, pars, inputs in rows:
		new = network.op(name)
		for par, value in pars.items():
			_set(new, par, value)
		for index, source in enumerate(inputs):
			new.inputConnectors[index].connect(network.op(source))


def _add_parameters(comp, label, rows):
	page = comp.appendCustomPage(label)
	for name, style, label, default, attributes, help_text in rows:
		pars = getattr(page, 'append' + style)(name, label=label)
		defaults = default if isinstance(default, tuple) else (default,) * len(pars)
		for par, value in zip(pars, defaults):
			par.help = help_text
			for attribute, setting in attributes.items():
				setattr(par, attribute, setting)
			if value is not None:
				par.default = value
				par.val = value


def _add_manifest(comp, family, masters, name, definition):
	"""The FamManifest of a new master: a copy of the one of another master, with its own contents."""
	sibling = next((m.op('FamManifest') for m in masters.children if m is not comp and m.isCOMP and m.op('FamManifest')), None)
	manifest = comp.copy(sibling or family.op('TDXFamRegistry/FamManifest'), name='FamManifest')
	right = max(c.nodeX + c.nodeWidth for c in comp.children if c is not manifest)
	manifest.nodeX, manifest.nodeY = (int(right) // 200 + 1) * 200, -200
	version = family.par.Version.eval()
	sections = {
		'OpInfo': {'fam_version': version, 'op_version': version, 'op_fam': FAMILY, 'op_type': name, 'op_name': name,
		           'op_label': definition['label'], 'op_group': definition['group'], 'summary': definition['summary'],
		           'search_words': definition['search_words']},
		'ParRetain': {}, 'StateRetain': {}, 'Shortcuts': {},
	}
	for section, data in sections.items():
		dat = manifest.op(section) or manifest.create(textDAT, section)
		if _par(dat, 'file') is not None and dat.par.file.eval():
			dat.par.syncfile = False
			dat.par.file = ''
		dat.text = json.dumps(data, indent=4)


def _free_spot(masters):
	"""Below the lowest master, in its column."""
	tiles = [c for c in masters.children if c.OPType != 'annotateCOMP']
	if not tiles:
		return 0, 0
	lowest = min(tiles, key=lambda c: c.nodeY)
	return lowest.nodeX, (int(lowest.nodeY) // 200 - 1) * 200


# --- step 1 -----------------------------------------------------------------

def _remove_old(family):
	"""Unlink the operator folder and delete the masters that are not part of the new set."""
	changed = False
	folder = _par(family, 'Opfolder')
	if folder is not None and folder.eval():
		_log('%s Operator Folder, was %s. Its files stay' % (_does('clearing'), folder.eval()))
		changed = True
		if not DRY_RUN:
			folder.val = ''
	masters = family.par.Opcomp.eval()
	old = [c for c in masters.children if c.isCOMP and c.OPType != 'annotateCOMP' and c.name not in MASTERS] \
		if masters is not None and masters.isCOMP else []
	for comp in old:
		_log('%s the master %s' % (_does('removing'), comp.path))
		changed = True
		if not DRY_RUN:
			comp.destroy()
	if not changed:
		_log('skip: no operator folder and no other masters')
	return changed


# --- step 2 -----------------------------------------------------------------

def _name_family(family):
	current = family.par.Family.eval()
	if current == FAMILY:
		_log('skip: the family is called %s' % FAMILY)
		return False
	_log('%s Family to %s, was %s' % (_does('setting'), FAMILY, current))
	if not DRY_RUN:
		family.par.Family = FAMILY
	return True


# --- step 3 -----------------------------------------------------------------

def _masters_comp(family):
	"""The COMP that holds the masters. Made beside the family when Opcomp points at none."""
	masters = family.par.Opcomp.eval()
	if masters is not None and masters.isCOMP:
		return masters
	_log('%s a custom_operators COMP beside %s' % (_does('making'), family.path))
	if DRY_RUN:
		return None
	parent_comp = family.parent()
	name, number = 'custom_operators', 1
	while parent_comp.op(name):
		number += 1
		name = 'custom_operators%d' % number
	masters = parent_comp.create(baseCOMP, name)
	masters.nodeX, masters.nodeY = _beside(family, [masters])
	masters.viewer = False
	masters.allowCooking = False
	family.par.Opcomp = masters
	return masters


def _add_masters(family, masters):
	"""Build the masters that are not there. Returns their names."""
	built = []
	for name, definition in MASTERS.items():
		if masters is not None and masters.op(name) is not None:
			_log('skip: the master %s exists' % name)
			continue
		_log('%s the master %s' % (_does('building'), name))
		built.append(name)
		if DRY_RUN:
			continue
		spot = _free_spot(masters)
		comp = masters.create(baseCOMP, name)
		comp.nodeX, comp.nodeY = spot
		comp.viewer = False
		comp.color = (family.par.Colorr.eval(), family.par.Colorg.eval(), family.par.Colorb.eval())
		_add_parameters(comp, definition['label'], definition['parameters'])
		_build(comp, definition['operators'])
		_add_manifest(comp, family, masters, name, definition)
	if built and not DRY_RUN:
		# What is made inside a COMP that does not cook still cooks, until the flag is set again.
		# Seen in TD 2025.33070
		cooking = masters.allowCooking
		masters.allowCooking = not cooking
		masters.allowCooking = cooking
	return built


# --- step 4 -----------------------------------------------------------------

def _info_comp(family):
	"""Make the Info COMP beside the family when Infocomp points at none. The template can do that itself."""
	par = _par(family, 'Infocomp')
	if par is None or par.style != 'COMP':
		_log('skip: this template keeps its settings in its own DATs')
		return False
	if par.eval() is not None:
		_log('skip: the Info COMP is %s' % par.eval().path)
		return False
	module = family.op('src/config_system')
	make = getattr(module.module, 'create_info_comp', None) if module is not None else None
	if make is None:
		_log('WARNING this template cannot make an Info COMP. Its settings stay in its own DATs')
		return False
	_log('%s an Info COMP beside %s' % (_does('making'), family.path))
	if not DRY_RUN:
		make(family, _beside(family, []))
	return True


def _set_groups(family):
	"""Write the groups of the new masters into group_mapping: one column per group, the names below it."""
	dat = _data_dat(family, 'group_mapping')
	if dat is None or not dat.isTable:
		_log('WARNING %s has no group_mapping table: the groups come from the manifests alone' % family.path)
		return False
	rows = [[cell.val for cell in row] for row in dat.rows()]
	header = rows[0] if rows else []
	columns = [[row[i] for row in rows[1:] if i < len(row) and row[i]] for i in range(len(header))]
	if REMOVE_OLD:
		# Groups that only held operators which are gone would stay in the menu as empty columns
		kept = [(group, [name for name in names if name in MASTERS]) for group, names in zip(header, columns)]
		kept = [(group, names) for group, names in kept if names]
		header, columns = [group for group, names in kept], [names for group, names in kept]
	known = set(sum(columns, []))
	for name, definition in MASTERS.items():
		if name in known:
			continue
		if definition['group'] not in header:
			header.append(definition['group'])
			columns.append([])
		columns[header.index(definition['group'])].append(name)
	height = max([len(names) for names in columns] or [0])
	table = [header] + [[names[i] if i < len(names) else '' for names in columns] for i in range(height)]
	if table == rows:
		_log('skip: the groups hold the masters')
		return False
	_log('%s the groups: %s' % (_does('setting'),
	                           ', '.join('%s (%s)' % (group, ' '.join(names)) for group, names in zip(header, columns))))
	if not DRY_RUN:
		dat.clear()
		dat.appendRows(table)
	return True


def _set_summary(family):
	dat = _data_dat(family, 'family_info')
	try:
		info = json.loads(dat.text.strip() or '{}') if dat is not None and not dat.isTable else None
	except ValueError:
		info = None
	if not isinstance(info, dict):
		_log('WARNING family_info of %s is not a JSON object: its summary was not set' % family.path)
		return False
	if info.get('summary') == SUMMARY:
		_log('skip: family_info has the summary')
		return False
	if info.get('summary'):
		_log('WARNING family_info has a summary of its own. Left alone: %s' % info['summary'])
		return False
	_log('%s the summary in family_info' % _does('setting'))
	if not DRY_RUN:
		info['summary'] = SUMMARY
		dat.text = json.dumps(info, indent=4)
	return True


def _warn_leftovers(family):
	"""Rules for operators that are gone do nothing, and are worth a look."""
	for table in ('label_replacements', 'os_incompatible'):
		dat = _data_dat(family, table)
		if dat is not None and dat.isTable and dat.numRows > 1:
			_log('WARNING %s has %d rows from before. Left alone: check them in the studio' % (dat.path, dat.numRows - 1))


# --- step 5 -----------------------------------------------------------------

def _install(family):
	changed = False
	for name in ('Installonstart', 'Install'):
		par = _par(family, name)
		if par is not None and not par.eval():
			_log('%s %s' % (_does('turning on'), name))
			changed = True
			if not DRY_RUN:
				par.val = True
	if not changed:
		_log('skip: the family is installed')
	return changed


def _refresh_help():
	"""OP Create finds the help of an entry by its label, and keeps a copy that a new label would miss."""
	registry = _registry()
	extension = getattr(registry.ext, 'OpFamRegistryExt', None) if registry is not None else None
	if hasattr(extension, 'rebuildSummaries'):
		extension.rebuildSummaries()


# --- step 6: the note ----------------------------------------------------------

def _group(family):
	"""The family and, when they stand in the same network, its masters COMP and its Info COMP."""
	group = [family]
	for name in ('Opcomp', 'Infocomp'):
		par = _par(family, name)
		comp = par.eval() if par is not None else None
		if isinstance(comp, str):
			comp = family.parent().op(comp) if comp else None
		if comp is not None and comp not in group and comp.parent() == family.parent():
			group.append(comp)
	return group


def _row(group, dx=0, dy=0):
	"""Where each tile goes: (tile, x, y), in a row from the place of the family moved by dx, dy.
	What is docked to a tile keeps its place under it."""
	spots = []
	x, y = group[0].nodeX + dx, group[0].nodeY + dy
	for comp in group:
		spots.append((comp, x, y))
		spots += [(dock, dock.nodeX + x - comp.nodeX, dock.nodeY + y - comp.nodeY) for dock in comp.docked]
		x += int(math.ceil((comp.nodeWidth + 40) / 200.0)) * 200
	return spots


def _frame(spots):
	"""Left, bottom, width and height of the note around tiles at these places."""
	left, bottom = min(x for _, x, _ in spots), min(y for _, _, y in spots)
	right = max(x + tile.nodeWidth for tile, x, _ in spots)
	top = max(y + tile.nodeHeight for tile, _, y in spots)
	return left - PAD, bottom - PAD, right - left + 2 * PAD, top - bottom + PAD + TEXT_ROOM


def _notes(network):
	"""The annotations of a network, or None in a build that cannot list them."""
	try:
		found = network.findChildren(maxDepth=1, includeUtility=True)
	except TypeError:
		return None
	return [c for c in found if c.OPType == 'annotateCOMP' and not c.name.startswith('envoy_bot_')]


def _in_the_way(network, spots, frame):
	"""Operators and annotations, other than these tiles, that stand in the frame."""
	x, y, width, height = frame
	own = [tile for tile, _, _ in spots]
	others = [(c, GAP) for c in network.children if c not in own and c.OPType != 'annotateCOMP']
	others += [(c, NOTE_GAP) for c in _notes(network) or () if c.name != NOTE]
	return [c for c, gap in others
	        if x < c.nodeX + c.nodeWidth + gap and c.nodeX < x + width + gap
	        and y < c.nodeY + c.nodeHeight + gap and c.nodeY < y + height + gap]


def _free_row(network, group):
	"""The row nearest to where the family stands whose frame is free, or None.
	At the same distance: down before up, right before left."""
	steps = [(column, row) for column in range(-REACH, REACH + 1) for row in range(-REACH, REACH + 1)]
	steps.sort(key=lambda step: (abs(step[0]) + abs(step[1]), step[1] > 0, step[0] < 0, abs(step[0])))
	for column, row in steps:
		spots = _row(group, column * 200, row * 200)
		if not _in_the_way(network, spots, _frame(spots)):
			return spots
	return None


def _outside(note, group):
	"""The tiles of the group, and what is docked to them, that are not inside the note."""
	tiles = [tile for tile, _, _ in _row(group)]
	return [c for c in tiles
	        if not (note.nodeX <= c.nodeX and c.nodeX + c.nodeWidth <= note.nodeX + note.nodeWidth
	                and note.nodeY <= c.nodeY and c.nodeY + c.nodeHeight <= note.nodeY + note.nodeHeight)]


def _place(comp):
	return '%s at (%d, %d), %d by %d' % (comp.name, comp.nodeX, comp.nodeY, comp.nodeWidth, comp.nodeHeight)


def _check_note(note, group):
	"""A note that is there: bring its text up to date if this script wrote it."""
	outside = _outside(note, group)
	if outside:
		_log('WARNING not inside the note %s: %s. Left alone. Delete the note and run again for a new one.'
		     % (_place(note), '; '.join(_place(c) for c in outside)))
	title, text = note.par.Titletext.eval(), note.par.Bodytext.eval()
	if (title, text) == (NOTE_TITLE, NOTE_TEXT):
		_log('skip: the note %s is up to date' % note.path)
	elif text == NOTE_TEXT or text in OLD_NOTE_TEXTS:
		_log('%s the text of %s' % (_does('replacing'), note.path))
		if not DRY_RUN:
			note.par.Titletext, note.par.Bodytext = NOTE_TITLE, NOTE_TEXT
	else:
		_log('WARNING the text of %s was edited by hand: left alone' % note.path)


def _add_note(network, group):
	master = getattr(op, 'TDAnnotate', None)
	if master is None or master.op('annotate') is None:
		_log('WARNING no note: this build has no annotation to copy (op.TDAnnotate)')
		return
	spots = _free_row(network, group)
	if spots is None:
		here = _row(group)
		_log('WARNING no note: no free place for it within %d grid steps of %s. In the way now: %s'
		     % (REACH, group[0].path, [c.name for c in _in_the_way(network, here, _frame(here))]))
		return
	for tile, x, y in spots:
		if (tile.nodeX, tile.nodeY) != (x, y):
			_log('%s %s from (%d, %d) to (%d, %d), to make room for the note'
			     % (_does('moving'), tile.path, tile.nodeX, tile.nodeY, x, y))
			if not DRY_RUN:
				tile.nodeX, tile.nodeY = x, y
	x, y, width, height = _frame(spots)
	_log('%s the note %s/%s at (%d, %d), %d by %d, around %s'
	     % (_does('adding'), network.path.rstrip('/'), NOTE, x, y, width, height, [c.name for c in group]))
	if DRY_RUN:
		return
	# A copy of the stock annotation: create() would take the keyboard focus for its title
	note = network.copy(master.op('annotate'), name=NOTE)
	note.utility = True
	note.par.Titletext, note.par.Bodytext = NOTE_TITLE, NOTE_TEXT
	note.nodeX, note.nodeY = x, y
	note.nodeWidth, note.nodeHeight = width, height


def _note(family):
	network = family.parent()
	group = _group(family)
	notes = _notes(network)
	if notes is None:
		_log('WARNING no note: this build cannot list annotations, so one that is there would be made twice')
		return
	mine = [c for c in notes if c.name == NOTE]
	if len(mine) > 1:
		_log('WARNING more than one %s in %s: left alone' % (NOTE, network.path))
	elif mine:
		_check_note(mine[0], group)
	else:
		_add_note(network, group)


# --- the steps, a few frames apart ---------------------------------------------

def _step_name(family):
	_name_family(family)
	_later(_step_build, family)


def _step_build(family):
	masters = _masters_comp(family)
	_add_masters(family, masters)
	_later(_step_info, family)


def _step_info(family):
	_info_comp(family)
	_later(_step_tables, family)


def _step_tables(family):
	_set_groups(family)
	_set_summary(family)
	_warn_leftovers(family)
	_install(family)
	_later(_step_finish, family)


def _step_finish(family):
	if not DRY_RUN:
		# After the family has read the new tables: deploy the manifests, so that the menu shows the entries
		family.par.Ensuremanifests.pulse()
		_refresh_help()
	_note(family)
	_log('ready: %s' % family.path)


def _later(step, family):
	"""A dry run changes nothing, so its steps need no time between them."""
	if DRY_RUN:
		step(family)
	else:
		run('args[0](args[1])', step, family, delayFrames=STEP)


def migrate():
	family = _find_family()
	if family is None:
		return
	if not _name_is_free(family):
		_log('STOP: another family is registered as %s, at %s. Rename it and run again.'
		     % (FAMILY, _registry().RegisteredFams.get(FAMILY).path))
		return
	_log(('DRY RUN: ' if DRY_RUN else '') + 'the template is %s, now the family %s' % (family.path, family.par.Family.eval()))
	if REMOVE_OLD:
		_remove_old(family)
	_later(_step_name, family)


migrate()
_log('done' if DRY_RUN else 'started: wait for the line "ready"')
