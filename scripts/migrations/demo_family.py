"""Migration: three more entries for the Demo example family.

Run in the main opfam-create_dev.toe (TD 2023), with the checkout on the branch that holds
this file, from TouchDesigner's textport:

	exec(open(project.folder + '/scripts/migrations/demo_family.py', encoding='utf-8').read())

wait for the line "ready", then save the project. Set DRY_RUN = True below to only print what
would change. Safe to run again: it skips what is already in place.

Demo was made by hand in the studio: one generator, Drift, and two effects, Glow and Tint.
That shows the package, and nothing of what a family can do besides. Each addition here shows
one more thing:

 1. Trail, an effect with a feedback loop. Its manifest has a shortcut, ctrl.shift.r, that
    pulses its Reset parameter.
 2. Blend, an effect with two inputs and a menu parameter.
 3. <Demo Chain>, a menu entry that places nothing itself. onPlaceOp in the callbacks DAT
    places two Drifts, Blend, Tint, Glow and Trail instead, already wired.
 4. The right-click menu of the family gets "Place Demo Chain", in family_info.
 5. Drift keeps the seed of the Noise TOP inside it through an update: a ParRetain rule for
    a child.

What it changes, all inside the package of the family:
 - three new masters in the COMP that the Opcomp parameter of the family points at
 - the group_mapping table and family_info
 - the callbacks DAT: onPlaceOp, when it is still the one of the template, and two new
   functions at the end
 - the ParRetain DAT of the Drift master, when it is still empty

What exists and differs is left alone, with a WARNING line that says what to do by hand.
Operators that are already placed in the project are never touched.

Keep this file ASCII. It must run in TD 2023.
"""
import ast
import json

DRY_RUN = False
SEARCH_ROOT = '/'        # narrow this if the family is found more than once

TOPIC = 'demo_family'
FAMILY = 'Demo'
CHAIN = 'demo_chain'
MARKER = "'%s'" % CHAIN      # in the callbacks DAT once onPlaceOp knows the entry

UNIT = {'min': 0, 'max': 1, 'clampMin': True, 'clampMax': True, 'normMin': 0, 'normMax': 1}
MODES = (('add', 'Add'), ('multiply', 'Multiply'), ('screen', 'Screen'), ('difference', 'Difference'),
         ('maximum', 'Maximum'))

RESET_CODE = '''# Clears the trail when the Reset parameter of the operator is pulsed.

def onPulse(par):
	op('feedback1').par.resetpulse.pulse()
'''

# One entry per master.
# Parameters: (name, style, label, default, attributes, help)
# Operators: (name, type, x, y, parameters, inputs, text). A value that starts with '=' is an expression.

MASTERS = {
	'trail': {
		'label': 'Trail', 'group': 'Effects',
		'summary': 'Blends each frame with the ones before it, so that movement leaves a trail.',
		'search_words': ['feedback', 'echo', 'motion'],
		'shortcuts': {'ctrl.shift.r': 'Reset'},
		'parameters': [
			('Length', 'Float', 'Length', 0.9,
			 {'min': 0, 'max': 0.98, 'clampMin': True, 'clampMax': True, 'normMin': 0, 'normMax': 0.98},
			 'How long the trail lasts. 0 is no trail. Close to the end the image changes very slowly.'),
			('Reset', 'Pulse', 'Reset', None, {},
			 'Clears the trail. The shortcut ctrl.shift.r does the same for the selected Trail operators.'),
		],
		'operators': [
			('in1', inTOP, 0, 0, {}, (), None),
			# The loop: the output of cross1 comes back one frame later. Length is below 1, so it fades
			('feedback1', feedbackTOP, 200, -150, {'top': 'cross1'}, ('in1',), None),
			('cross1', crossTOP, 400, 0, {'cross': '=parent().par.Length', 'size': 'input1'}, ('in1', 'feedback1'), None),
			('out1', outTOP, 600, 0, {}, ('cross1',), None),
			('reset1', parameterexecuteDAT, 0, -150,
			 {'op': '..', 'pars': 'Reset', 'custom': True, 'builtin': False, 'valuechange': False, 'onpulse': True},
			 (), RESET_CODE),
		],
	},
	'blend': {
		'label': 'Blend', 'group': 'Effects',
		'summary': 'Combines two images: added, multiplied, screened, their difference or the brighter of the two.',
		'search_words': ['mix', 'composite', 'combine'],
		'shortcuts': {},
		'parameters': [
			('Mode', 'Menu', 'Mode', 'screen',
			 {'menuNames': [name for name, label in MODES], 'menuLabels': [label for name, label in MODES]},
			 'How the second image is combined with the first.'),
			('Mix', 'Float', 'Mix', 1.0, UNIT, 'Blend between the first image at 0 and the combined image at 1.'),
		],
		'operators': [
			('in1', inTOP, 0, 0, {'connectorder': 0}, (), None),
			('in2', inTOP, 0, -150, {'connectorder': 1}, (), None),
			# eval() gives the name of the mode. The parameter itself would count as its position in the menu
			('comp1', compositeTOP, 200, -150, {'operand': '=parent().par.Mode.eval()', 'size': 'input1'}, ('in1', 'in2'), None),
			('cross1', crossTOP, 400, 0, {'cross': '=parent().par.Mix', 'size': 'input1'}, ('in1', 'comp1'), None),
			('out1', outTOP, 600, 0, {}, ('cross1',), None),
		],
	},
	CHAIN: {
		'label': '<Demo Chain>', 'group': 'Examples',
		'summary': 'Places two Drifts, Blend, Tint, Glow and Trail, already wired.',
		'search_words': ['example', 'start', 'template'],
		'shortcuts': {},
		'parameters': [],
		'operators': [],
	},
}

# The Drift master keeps the seed of its Noise TOP: (master, child, ParRetain rules)
RETAIN = ('drift', 'noise1', {'noise1': ['seed']})

POP_MENU = {'label': 'Place Demo Chain', 'callback': 'onPlaceChain'}
OLD_SUMMARY = 'A small example family: one generator and two effects.'
NEW_SUMMARY = 'A small example family: one generator, four effects and an entry that places them wired.'

ON_PLACE = '''def onPlaceOp(info):
	"""
	Called before placing an operator from the TAB menu.

	info keys:
		lookupName (str) - operator name, MODIFIABLE to swap operator
		panelValue (int) - click position

	Return: True = place, False = cancel+close, None = ActionOp (keep menu)
	"""
	if info['lookupName'] == 'demo_chain':
		# <Demo Chain> places nothing itself. Later, because this placement has to end before new ones start
		run('args[0](args[1])', placeChain, ui.panes.current.owner, delayFrames=2)
		return False
	return True

'''

CHAIN_CODE = '''

def placeChain(target):
	"""Place two Drifts, Blend, Tint, Glow and Trail in the network `target`, wired in that order. Returns them."""
	family = op.FAMREGISTRY.GetFamilyOwner('Demo')
	tiles = target.findChildren(maxDepth=1)
	left = (int(max([c.nodeX + c.nodeWidth for c in tiles], default=0)) // 200 + 2) * 200

	def place(kind, column, row, *sources, **pars):
		comp = family.PlaceOp(target, kind, x=left + column * 200, y=-row * 200)
		for index, source in enumerate(sources):
			comp.inputConnectors[index].connect(source.outputConnectors[0])
		for name, value in pars.items():
			comp.par[name] = value
		return comp

	warm = place('drift', 0, 0)
	cold = place('drift', 0, 1, Size=3.0, Speed=0.1, Tintr=0.2, Tintg=0.5, Tintb=1.0)
	blend = place('blend', 1, 0, warm, cold, Mix=0.6)
	tint = place('tint', 2, 0, blend)
	glow = place('glow', 3, 0, tint, Amount=0.3)
	trail = place('trail', 4, 0, glow)
	return [warm, cold, blend, tint, glow, trail]

def onPlaceChain(info):
	"""Right-click menu of the family: the same as the entry <Demo Chain>."""
	run('args[0](args[1])', placeChain, ui.panes.current.owner, delayFrames=2)
'''


def _log(message):
	print('[%s migration] %s' % (TOPIC, message))


def _par(owner, name):
	return getattr(owner.par, name, None)


def _find_family():
	"""The family COMP of Demo: the registered one, else the only COMP with that Family parameter."""
	registry = getattr(op, 'FAMREGISTRY', None)
	owner = registry.RegisteredFams.get(FAMILY) if registry is not None else None
	if owner is not None:
		return owner
	found = [c for c in op(SEARCH_ROOT).findChildren(type=COMP)
	         if _par(c, 'Family') is not None and _par(c, 'Opcomp') is not None and c.par.Family.eval() == FAMILY]
	if len(found) == 1:
		return found[0]
	_log('STOP: expected exactly one family %s, found %s. Set SEARCH_ROOT and run again.'
	     % (FAMILY, [c.path for c in found]))
	return None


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
	for name, kind, x, y, pars, inputs, text in rows:
		new = network.create(kind, name)
		new.nodeX, new.nodeY = x, y
		new.viewer = False
	for name, kind, x, y, pars, inputs, text in rows:
		new = network.op(name)
		for par, value in pars.items():
			_set(new, par, value)
		for index, source in enumerate(inputs):
			new.inputConnectors[index].connect(network.op(source))
		if text:
			new.text = text


def _add_parameters(comp, label, rows):
	page = comp.appendCustomPage(label)
	for name, style, label, default, attributes, help_text in rows:
		par = getattr(page, 'append' + style)(name, label=label)[0]
		par.help = help_text
		for attribute, value in attributes.items():
			setattr(par, attribute, value)
		if default is not None:
			par.default = default
			par.val = default


def _add_manifest(comp, family, masters, name, definition):
	"""The FamManifest of a new master: a copy of the one of another master, with its own contents."""
	sibling = next((m.op('FamManifest') for m in masters.children if m is not comp and m.isCOMP and m.op('FamManifest')), None)
	manifest = comp.copy(sibling or family.op('TDXFamRegistry/FamManifest'), name='FamManifest')
	manifest.nodeX, manifest.nodeY = 600, -200
	version = family.par.Version.eval()
	sections = {
		'OpInfo': {'fam_version': version, 'op_version': version, 'op_fam': FAMILY, 'op_type': name, 'op_name': name,
		           'op_label': definition['label'], 'op_group': definition['group'], 'summary': definition['summary'],
		           'search_words': definition['search_words']},
		'ParRetain': {}, 'StateRetain': {}, 'Shortcuts': definition['shortcuts'],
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


def _add_masters(family, masters):
	"""Build the masters that are not there. Returns their names."""
	built = []
	for name, definition in MASTERS.items():
		if masters.op(name) is not None:
			_log('skip: the master %s exists' % name)
			continue
		_log('%s the master %s' % ('would build' if DRY_RUN else 'building', name))
		built.append(name)
		if DRY_RUN:
			continue
		spot = _free_spot(masters)
		comp = masters.create(baseCOMP, name)
		comp.nodeX, comp.nodeY = spot
		comp.viewer = False
		comp.color = (family.par.Colorr.eval(), family.par.Colorg.eval(), family.par.Colorb.eval())
		if definition['parameters']:
			_add_parameters(comp, definition['label'], definition['parameters'])
		_build(comp, definition['operators'])
		_add_manifest(comp, family, masters, name, definition)
	return built


def _retain_seed(masters):
	"""Give the Drift master a ParRetain rule for its Noise TOP, unless it has rules of its own."""
	name, child, rules = RETAIN
	master = masters.op(name)
	dat = master.op('FamManifest/ParRetain') if master is not None else None
	if dat is None or master.op(child) is None:
		_log('WARNING no master %s with %s and a FamManifest: its ParRetain rule was not added' % (name, child))
		return False
	try:
		current = json.loads(dat.text.strip() or '{}')
	except ValueError:
		current = None
	if current == rules:
		_log('skip: %s keeps the seed of %s' % (name, child))
		return False
	if current != {}:
		_log('WARNING %s has ParRetain rules of its own. Left alone. To keep the seed add %s'
		     % (dat.path, json.dumps(rules)))
		return False
	_log('%s the ParRetain rule of %s' % ('would add' if DRY_RUN else 'adding', name))
	if not DRY_RUN:
		dat.text = json.dumps(rules, indent=4)
	return True


def _add_groups(family):
	"""Put the new masters into the group_mapping table: one column per group, the names below it."""
	dat = _data_dat(family, 'group_mapping')
	if dat is None or not dat.isTable:
		_log('WARNING %s has no group_mapping table: the groups come from the manifests alone' % family.path)
		return False
	rows = [[cell.val for cell in row] for row in dat.rows()]
	header = rows[0] if rows else []
	columns = [[row[i] for row in rows[1:] if i < len(row) and row[i]] for i in range(len(header))]
	known = set(sum(columns, []))
	changed = False
	for name, definition in MASTERS.items():
		if name in known:
			continue
		if definition['group'] not in header:
			header.append(definition['group'])
			columns.append([])
		columns[header.index(definition['group'])].append(name)
		changed = True
	if not changed:
		_log('skip: the groups hold the new masters')
		return False
	_log('%s the groups: %s' % ('would set' if DRY_RUN else 'setting',
	                           ', '.join('%s (%s)' % (group, ' '.join(names)) for group, names in zip(header, columns))))
	if not DRY_RUN:
		height = max(len(names) for names in columns)
		dat.clear()
		dat.appendRows([header] + [[names[i] if i < len(names) else '' for names in columns] for i in range(height)])
	return True


def _add_menu(family):
	"""Add the right-click entry to family_info, and say in the summary what the family now holds."""
	dat = _data_dat(family, 'family_info')
	try:
		info = json.loads(dat.text.strip() or '{}') if dat is not None and not dat.isTable else None
	except ValueError:
		info = None
	if not isinstance(info, dict):
		_log('WARNING family_info of %s is not a JSON object: the right-click entry was not added' % family.path)
		return False
	entries = info.get('PopMenu')
	changed = False
	if not isinstance(entries, list):
		entries = info['PopMenu'] = []
	if not any(isinstance(entry, dict) and entry.get('callback') == POP_MENU['callback'] for entry in entries):
		entries.append(dict(POP_MENU))
		changed = True
	if info.get('summary') == OLD_SUMMARY:
		info['summary'] = NEW_SUMMARY
		changed = True
	if not changed:
		_log('skip: family_info has the right-click entry')
		return False
	_log('%s family_info' % ('would update' if DRY_RUN else 'updating'))
	if not DRY_RUN:
		dat.text = json.dumps(info, indent=4)
	return True


def _is_stock(function):
	"""Whether a function is the one of the template: a docstring and return True."""
	body = function.body
	if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], 'value', None), ast.Constant):
		body = body[1:]
	return (len(body) == 1 and isinstance(body[0], ast.Return) and isinstance(body[0].value, ast.Constant)
	        and body[0].value.value is True)


def _add_callbacks(family):
	"""Teach onPlaceOp the entry, and add the functions that place the chain."""
	par = _par(family, 'Callbackdat')
	dat = par.eval() if par is not None else None
	if dat is None or not dat.isDAT:
		_log('WARNING %s has no callbacks DAT. Create one in the studio and run this again' % family.path)
		return False
	if _par(dat, 'file') is not None and dat.par.file.eval():
		_log('WARNING %s reads the file %s. Left alone: add the code from this script to that file by hand'
		     % (dat.path, dat.par.file.eval()))
		return False
	text = dat.text.replace('\r', '')
	try:
		functions = {node.name: node for node in ast.parse(text).body if isinstance(node, ast.FunctionDef)}
	except SyntaxError as error:
		_log('WARNING %s does not compile (%s). Left alone' % (dat.path, error))
		return False
	changed = False
	if MARKER in text:
		_log('skip: onPlaceOp knows %s' % CHAIN)
	elif 'onPlaceOp' not in functions:
		text = text.rstrip('\n') + '\n\n' + ON_PLACE
		changed = True
	elif _is_stock(functions['onPlaceOp']):
		lines = text.split('\n')
		node = functions['onPlaceOp']
		following = [other.lineno for other in functions.values() if other.lineno > node.lineno]
		end = min(following) - 1 if following else len(lines)
		text = '\n'.join(lines[:node.lineno - 1] + ON_PLACE.split('\n')[:-1] + lines[end:])
		changed = True
	else:
		_log('WARNING onPlaceOp in %s has code of its own. Left alone. For the entry <Demo Chain> add the '
		     'block "if info[\'lookupName\'] == \'%s\':" from ON_PLACE in this script to it' % (dat.path, CHAIN))
	if 'placeChain' in functions or 'onPlaceChain' in functions:
		_log('skip: the callbacks have placeChain')
	else:
		text = text.rstrip('\n') + '\n' + CHAIN_CODE
		changed = True
	if changed:
		_log('%s %s' % ('would update' if DRY_RUN else 'updating', dat.path))
		if not DRY_RUN:
			dat.text = text
	return changed


def _refresh_help():
	"""OP Create finds the help of an entry by its label, and keeps a copy that a new label would miss."""
	registry = getattr(op, 'FAMREGISTRY', None)
	extension = getattr(registry.ext, 'OpFamRegistryExt', None) if registry is not None else None
	if hasattr(extension, 'rebuildSummaries'):
		extension.rebuildSummaries()


def _finish(family, masters):
	"""After the family has read the new tables: deploy the manifests, so that the menu shows the new entries."""
	family.par.Ensuremanifests.pulse()
	_refresh_help()
	_log('ready: %s' % family.path)


def migrate():
	family = _find_family()
	if family is None:
		return
	masters = family.par.Opcomp.eval()
	if masters is None or not masters.isCOMP:
		_log('STOP: the Opcomp parameter of %s points at no COMP. This script adds embedded masters' % family.path)
		return
	_log(('DRY RUN: ' if DRY_RUN else '') + 'the family is %s, its masters are in %s' % (family.path, masters.path))
	built = _add_masters(family, masters)
	changed = [_retain_seed(masters), _add_groups(family), _add_menu(family), _add_callbacks(family)]
	if DRY_RUN:
		return
	if built:
		# What is made inside a COMP that does not cook still cooks, until the flag is set again.
		# Seen in TD 2025.33070
		cooking = masters.allowCooking
		masters.allowCooking = not cooking
		masters.allowCooking = cooking
	if built or any(changed):
		run(_finish, family, masters, delayFrames=10)
	else:
		_log('ready: nothing to do')


migrate()
_log('done')
