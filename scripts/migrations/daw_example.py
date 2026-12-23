"""Migration: build the DAW example family (examples/daw) in this project.

Run in the main opfam-create_dev.toe (TD 2023), with the checkout on the branch that holds
this file, from TouchDesigner's textport:

	exec(open(project.folder + '/scripts/migrations/daw_example.py', encoding='utf-8').read())

wait for the line "ready", then save the project. Set DRY_RUN = True below to only print what
would change.

What it does:
 1. Takes the family code of this project: a detached copy of the development family, the COMP
    whose OpFamExt DAT reads install_scripts/OpFamExt.py. A project without one uses
    modules/release/TDXFam_create.tox. In a COMP that does not cook, sets up the package DAW,
    builds the master operators and copies the result to PARENT. The family registers itself
    and installs.

    The package is one Base COMP with all of the family inside, the shape that New Family of
    the studio makes:
        DAW_FAM         the family
        operators       the masters, which do not cook
        TDXFam_Info     family_info, settings and the three tables
        daw_callbacks   the callbacks, from examples/daw/family_callbacks.py
        daw_plugins     the list of VST3 plugins, from examples/daw/src/plugins.py
        attachables     plain COMPs for the demo session
 2. Imports examples/daw/family_config.json and deploys the manifests.
 3. In TD 2023 only: saves the file-based operator metronome to
    examples/daw/operators/Utility/metronome_1.0.0.tox. Other builds skip this step, because a
    .tox saved there does not load in TD 2023.

Safe to run again. What exists is kept, and the code DATs are refreshed from examples/daw/src,
so after editing one of those files run this again. A detached copy also picks up installer
and menu changes if its own copies are unedited.
Set REBUILD = True to also build every
master again, after a change to the networks or parameters below or to a manifest. Operators
that are already placed in the project are never touched: update them through the family.

DAW_FAM keeps the family code it was made with. After a change to the family itself, set
FRESH_FAMILY = True: the package is made again from the current family code, in the same place.
The script stops before that if a master was changed or added in the project, because a new
family would lose it. Put the names into OVERWRITE to drop them.

A project from before the package has DAW_FAM alone in PARENT, with everything inside it. The
script makes the package in its place, as with FRESH_FAMILY and with the same stop.

A master that was changed in the project, for example with Promote in the studio, is kept as it
is: no new code, no rebuild. So is a master that was added by hand. To drop such changes, put the
names into OVERWRITE: those masters are built again from this script. The script notices a change
by a digest of each master, which it stores on the COMP that holds them.

The networks below are data: OPERATORS holds each master with its parameters and operators.

Keep this file ASCII. It must run in TD 2023.
"""
import hashlib
import json

DRY_RUN = False
REBUILD = False
FRESH_FAMILY = False
OVERWRITE = ()      # for example ('synth', 'track')
PARENT = '/'

TOPIC = 'daw_example'
PACKAGE = 'DAW'                      # the Base COMP in PARENT that holds everything below
NAME = 'DAW_FAM'                     # the family
FOLDER = project.folder + '/examples/daw'
FAMILY_TOX = project.folder + '/modules/release/TDXFam_create.tox'
RELEASE_BUILD = '2023.'                            # the only build that may save the .tox
METRONOME = FOLDER + '/operators/Utility/metronome_1.0.0'
VERSION = '1.0.0'
DIGESTS = 'daw_example_digests_2'    # storage key on the COMP that holds the masters
OLD_DIGESTS = 'daw_example_digests'  # changed with every save and reopen: full digits, and the audio devices found
SOURCE = 'daw_example_source'        # storage key beside the digests: 'template' or 'release'
ENGINE = 'parent.Daw.par.Engine.eval()'

FAMILY_PARS = {
	'Family': 'DAW', 'Version': VERSION, 'Colorr': 0.13, 'Colorg': 0.30, 'Colorb': 0.36,
	'Compatibletypes': 'CHOP', 'Opcomp': 'operators', 'Callbackdat': 'daw_callbacks',      # beside the family
	'Opfolder': 'examples/daw/operators', 'Namingconvention': r'(.+)_(\d+\.\d+\.\d+)\.tox$',
	'Index': -1, 'Install': True,
}

# Parameters: (name, style, label, default, extra attributes, help)
# A default that starts with '=' is an expression, with '@' a bind.

ENGINE_PAR = ('Engine', 'COMP', 'Engine', "=getattr(op, 'DAW', None)", {},
              'The DAW engine this operator is subscribed to. It gives the clock and a strip in the mixer. '
              'By default an expression that finds the engine of the project, even when it is placed later. '
              'Clear it to unsubscribe; Reset to Default subscribes again.')
VOLUME = {'min': 0, 'clampMin': True, 'normMin': 0, 'normMax': 1}
UNIT = {'min': 0, 'max': 1, 'clampMin': True, 'clampMax': True, 'normMin': 0, 'normMax': 1}
SECONDS = {'min': 0.001, 'clampMin': True, 'normMin': 0.001, 'normMax': 2}
BREAK = {'startSection': True}
READ_ONLY = {'readOnly': True}
RECORD_LENGTH = ('Recordlength', 'Str', 'Record Length',
                 "=me.par.Engine.eval().ext.DawOp.recordText(me) if me.par.Engine.eval() and me.par.Engine.eval().op('clock') else 'No engine'", READ_ONLY,
                 'How long the next recording gets: one pass of the loop of the engine. Counts up while it records.')


def menu(*pairs):
	return {'menuNames': [name for name, label in pairs], 'menuLabels': [label for name, label in pairs]}


def device_pars(source, buffer):
	"""Which audio device an operator inside uses. The list of devices is the one of that operator."""
	return [
		('Driver', 'Menu', 'Driver', 'default', dict(menu(('default', 'Default'), ('asio', 'ASIO')), **BREAK),
		 'ASIO gives a shorter delay and more channels, when the audio interface supports it.'),
		('Device', 'Menu', 'Device', 'default', {'menuSource': "op('./%s').par.device" % source},
		 'The audio device. Default is the one chosen in the operating system.'),
		('Buffer', 'Float', 'Buffer', buffer, {'min': 0.005, 'clampMin': True, 'normMin': 0.005, 'normMax': 0.3},
		 'Length of the audio buffer in seconds. Shorter has less delay, but clicks when a frame comes late.'),
	]


DEVICE = {'driver': '=%s.par.Driver', 'device': '=%s.par.Device', 'bufferlength': '=%s.par.Buffer'}


def device(shortcut, **pars):
	return dict({name: value % shortcut for name, value in DEVICE.items()}, **pars)


# Operators: (name, type, column, row, parameters, inputs, text file, operators inside)
# A parameter value that starts with '=' is an expression. Inputs are names in the same network.

def shared(events=None, script=True):
	"""The DATs that every operator with an Engine parameter holds, below its network."""
	rows = [
		('client', executeDAT, 0, 4, {'start': True, 'create': True}, (), 'src/shared_client.py'),
		('parexec', parameterexecuteDAT, 1, 4,
		 {'op': '..', 'pars': '*', 'custom': True, 'builtin': False, 'valuechange': True, 'onpulse': True},
		 (), 'src/shared_parexec.py'),
	]
	if script:
		rows.append(('cook', textDAT, 2, 4, {'language': 'python'}, (), 'src/shared_cook.py'))
	if events:
		rows.append(('events', chopexecuteDAT, 3, 4, events, (), 'src/shared_events.py'))
	return rows


def extension(filename):
	return (filename.replace('.py', ''), textDAT, 4, 4, {'language': 'python'}, (), 'src/' + filename)


def level(source, column, row):
	"""The level of an audio output, for the meter in the mixer."""
	return [
		('analyze_level', analyzeCHOP, column, row, {'function': 'rmspower'}, (source,), None),
		('view', nullCHOP, column + 1, row, {}, ('analyze_level',), None),
	]


def notes_out():
	"""From the script that makes the notes to the output."""
	return [
		('view', nullCHOP, 2, 0, {}, ('script_notes',), None),
		('out1', outCHOP, 3, 0, {}, ('view',), None),
	]


NOTE_EVENTS = {'chop': 'in1', 'valuechange': False, 'offtoon': True, 'ontooff': True}
# Empty without an engine, and while the engine is a stub
CLOCK = {'chops': "=str(%s and %s.op('clock') or '')" % (ENGINE, ENGINE)}
STEREO = {'renamefrom': '*', 'renameto': 'left right'}

ENVELOPE_PARS = [
	('Attack', 'Float', 'Attack', 0.005, SECONDS, 'Time to full level, in seconds.'),
	('Decay', 'Float', 'Decay', 0.2, SECONDS, 'Time from full level to Sustain, in seconds.'),
	('Sustain', 'Float', 'Sustain', 0.5, UNIT, 'Level while a note is held.'),
	('Release', 'Float', 'Release', 0.3, SECONDS, 'Time to silence after a note ends, in seconds.'),
]


def voices():
	"""From the incoming notes to 8 voices: pitch, velocity and an envelope each."""
	return [
		('in1', inCHOP, 0, 0, {'connectorder': 0, 'label': 'Notes'}, (), None),
		('script_voices', scriptCHOP, 1, 0, {'callbacks': 'cook'}, ('in1',), None),
		('select_pitch', selectCHOP, 2, 0, {'channames': 'pitch*'}, ('script_voices',), None),
		('select_gate', selectCHOP, 2, 1, {'channames': 'gate*'}, ('script_voices',), None),
		('select_velocity', selectCHOP, 2, 2, {'channames': 'velocity*'}, ('script_voices',), None),
		('trigger_envelope', triggerCHOP, 3, 1, {
			'threshup': 0.5, 'threshdown': 0.5, 'specifyrate': True, 'rate': 44100, 'peaklen': 0,
			'attack': '=parent.Daw.par.Attack', 'decay': '=parent.Daw.par.Decay', 'sustain': '=parent.Daw.par.Sustain',
			'release': '=parent.Daw.par.Release'}, ('select_gate',), None),
	]


# Hosts: the second output sends to an operator outside, the second input takes the result back.
# Outside that looks like a loop. It is none, because in here the send does not depend on the return.

def attached_stereo(source, column, row):
	"""Left and right from whatever comes back: one channel goes to both, of more the first and the last."""
	def side(name, index):
		channel = "=op('%s')[%d].name if op('%s').numChans else ''" % (source, index, source)
		return [
			('select_' + name, selectCHOP, column, row + (index != 0), {'channames': channel}, (source,), None),
			('rename_' + name, renameCHOP, column + 1, row + (index != 0), {'renamefrom': '*', 'renameto': name},
			 ('select_' + name,), None),
		]
	return side('left', 0) + side('right', -1) + [
		('merge_stereo', mergeCHOP, column + 2, row, {}, ('rename_left', 'rename_right'), None)]


# The engine

def click(clock, gain, column, row):
	"""A click on each beat, higher on the first of a bar. Ends in math_click."""
	return [
		('constant_click', constantCHOP, column, row, {
			'const0name': 'left',
			'const0value': "=op('%s')['playing'] * (op('%s')['beat'] %% 1 < 0.15) if op('%s').numChans else 0" % (clock, clock, clock),
			'const1name': 'right', 'const1value': '=me.par.const0value'}, (), None),
		('constant_pitch', constantCHOP, column, row + 1, {
			'const0name': 'left',
			'const0value': "=1 if op('%s').numChans and op('%s')['beat'] %% 4 < 1 else 0.5" % (clock, clock),
			'const1name': 'right', 'const1value': '=me.par.const0value'}, (), None),
		('trigger_click', triggerCHOP, column + 1, row, {
			'threshup': 0.5, 'threshdown': 0.5, 'specifyrate': True, 'rate': 44100, 'attack': 0.001, 'peaklen': 0,
			'decay': 0.04, 'sustain': 0, 'release': 0.01}, ('constant_click',), None),
		('oscillator_click', audiooscillatorCHOP, column + 1, row + 1, {'wavetype': 'sin', 'frequency': 880},
		 ('constant_pitch',), None),
		('math_click', mathCHOP, column + 2, row, {'chopop': 'mul', 'gain': gain}, ('oscillator_click', 'trigger_click'), None),
	]


def grey(value):
	return {'bgcolorr': value * 0.88, 'bgcolorg': value * 0.95, 'bgcolorb': value * 1.1, 'bgalpha': 1}


CONTROL_CALL = 'parent.Engine.ext.DawOp.%s(parent.Strip.digits, parent.Control.digits)'
HOT = CONTROL_CALL % 'isControlHot'

# One control of a strip: a bar that fills, with the text on top
CONTROL = [
	('fill', containerCOMP, 0, 0, {
		'h': '=parent.Control.height', 'w': '=max(0, parent.Control.width * %s)' % (CONTROL_CALL % 'controlFill'),
		'bgcolorr': '=0.62 if %s else 0.10' % HOT, 'bgcolorg': '=0.16 if %s else 0.36' % HOT,
		'bgcolorb': '=0.16 if %s else 0.44' % HOT, 'bgalpha': 1, 'clickthrough': True}, (), None),
	('label', textCOMP, 1, 0, {
		'text': '=' + CONTROL_CALL % 'controlText', 'hmode': 'fill', 'vmode': 'fill', 'fontsize': 11,
		'bold': '=' + CONTROL_CALL % 'isHeading', 'alignx': 'left', 'textpaddingl': 8, 'layer': 1, 'bgalpha': 0, 'clickthrough': True,
		'fontcolorr': 0.88, 'fontcolorg': 0.90, 'fontcolorb': 0.92}, (), None),
	('presses', panelexecuteDAT, 2, 0, {
		'panels': '..', 'panelvalue': 'lselect u', 'offtoon': True, 'valuechange': True},
	 (), 'src/engine_control.py'),
]


HEADING = CONTROL_CALL.replace('parent.Control.digits', 'me.digits') % 'isHeading'


def control(name, column, row, **pars):
	return (name, containerCOMP, column, row, dict(
		{key: '=%.3f if %s else %.3f' % (value, HEADING, grey(0.145)[key]) for key, value in grey(0.23).items()},
		parentshortcut='Control', **pars), (), None, CONTROL)


def replicate(master, prefix, count):
	"""One copy of a hidden master for each number up to count, an expression."""
	return [
		('replicator', replicatorCOMP, 1, 0, {
			'method': 'bynum', 'numreplicants': count, 'opprefix': prefix, 'master': master, 'layout': 'grid',
			'layoutorigin1': 0, 'layoutorigin2': -400, 'callbacks': 'replicate'}, (), None),
		('replicate', textDAT, 2, 0, {'language': 'python'}, (), 'src/engine_replicate.py'),
	]


STRIP_W, STRIP_H, ROW_H = 168, 256, 24

# The strip of the operator that the mixer was opened for has a coloured name
FOCUSED = 'parent.Engine.ext.DawOp.isFocused(parent.Strip.digits)'
ACCENT = {'bgcolorr': 0.10, 'bgcolorg': 0.36, 'bgcolorb': 0.44}

STRIP = [
	('name', textCOMP, 0, 0, dict(
		grey(0.23), text='=parent.Engine.ext.DawOp.stripName(parent.Strip.digits)', hmode='fill', h=ROW_H + 4,
		fontsize=12, bold=True, alignorder=0,
		**{key: '=%.3f if %s else %.3f' % (value, FOCUSED, grey(0.23)[key]) for key, value in ACCENT.items()}), (), None),
	('display', containerCOMP, 1, 0, {
		'top': './glsl_view', 'topfill': 'best', 'hmode': 'fill', 'h': 56, 'alignorder': 1, 'bgalpha': 1}, (), None, [
			('select_view', selectCHOP, 0, 0, {'chops': '=parent.Engine.ext.DawOp.stripView(parent.Strip.digits)'}, (), None),
			('chopto_view', choptoTOP, 1, 0, {'chop': 'select_view', 'dataformat': 'r', 'format': 'r32float'}, (), None),
			('glsl_view', glslTOP, 2, 0, {
				'outputresolution': 'custom', 'resolutionw': STRIP_W * 2, 'resolutionh': 112, 'format': 'rgba8fixed'},
			 ('chopto_view',), 'src/strip_view.frag'),
		]),
	('presses', panelexecuteDAT, 2, 0, {'panels': 'name', 'panelvalue': 'lselect', 'offtoon': True},
	 (), 'src/engine_strip.py'),
	# Scrolls when the rows do not fit
	('controls', containerCOMP, 3, 0, {
		'hmode': 'fill', 'vmode': 'fill', 'align': 'verttb', 'spacing': 2, 'alignorder': 2, 'bgalpha': 0,
		'pvscrollbar': 'auto'}, (), None, [
			control('control_master', 0, 0, hmode='fill', h=ROW_H, display=False),
		] + replicate('control_master', 'control', '=parent.Engine.ext.DawOp.stripSize(parent.Strip.digits)')),
]

ENGINE_OPS = click('clock', '=parent.Engine.par.Click * parent.Engine.par.Metronome', 4, -1) + [
	('constant_rate', constantCHOP, 0, 0,
	 {'const0name': 'count', 'const0value': '=parent.Engine.par.Bpm / 60 * parent.Engine.par.Play'}, (), None),
	('speed_count', speedCHOP, 1, 0, {'resetonstart': True}, ('constant_rate',), None),
	('constant_clock', constantCHOP, 2, 0, {
		'const0name': 'beat',
		'const0value': "=(me.time.frame - me.time.rangeStart) / me.time.rate * parent.Engine.par.Bpm / 60 if parent.Engine.par.Timeline else op('speed_count')[0].eval() % (parent.Engine.par.Bars * 4)",
		'const1name': 'pass',
		'const1value': "=parent.Engine.ext.DawOp.Passes.val if parent.Engine.par.Timeline else op('speed_count')[0].eval() // (parent.Engine.par.Bars * 4)",
		'const2name': 'playing', 'const2value': '=parent.Engine.par.Play',
		'const3name': 'recording', 'const3value': '=parent.Engine.par.Record and parent.Engine.par.Play',
		'const4name': 'loop', 'const4value': '=parent.Engine.ext.DawOp.loopBeats()',
		'const5name': 'bpm', 'const5value': '=parent.Engine.par.Bpm'}, (), None),
	('clock', nullCHOP, 3, 0, {}, ('constant_clock',), None),
	('constant_zero', constantCHOP, 0, 1, {'const0name': 'left', 'const1name': 'right'}, (), None),
	('silence', audiooscillatorCHOP, 1, 1, {'amp': 0}, ('constant_zero',), None),
	('select_left', selectCHOP, 2, 1, {'chops': '=parent.Engine.ext.DawOp.trackOuts()', 'channames': '*left*'}, (), None),
	('select_right', selectCHOP, 2, 2, {'chops': '=parent.Engine.ext.DawOp.trackOuts()', 'channames': '*right*'}, (), None),
	('math_left', mathCHOP, 3, 1, {'chanop': 'add', 'gain': '=parent.Engine.par.Volume'}, ('select_left',), None),
	('math_right', mathCHOP, 3, 2, {'chanop': 'add', 'gain': '=parent.Engine.par.Volume'}, ('select_right',), None),
	('rename_left', renameCHOP, 4, 1, {'renamefrom': '*', 'renameto': 'left'}, ('math_left',), None),
	('rename_right', renameCHOP, 4, 2, {'renamefrom': '*', 'renameto': 'right'}, ('math_right',), None),
	('merge_mix', mergeCHOP, 5, 1, {}, ('rename_left', 'rename_right'), None),
	('audiodynamics_limit', audiodynamicsCHOP, 6, 1, {'enablelimiter': True, 'thresholdlimiter': -0.5}, ('merge_mix',), None),
	# The click is only on the device, not in the mix that leaves the engine
	('math_device', mathCHOP, 7, 1, {'chopop': 'add', 'match': 'index'}, ('audiodynamics_limit', 'math_click'), None),
	('audiodeviceout_master', audiodeviceoutCHOP, 8, 1, device('parent.Engine', active='=parent.Engine.par.Audio'), ('math_device',), None),
	('out1', outCHOP, 7, 2, {}, ('audiodynamics_limit',), None),
	('engine_ext', textDAT, 0, 4, {'language': 'python'}, (), 'src/engine_ext.py'),
	('frame', executeDAT, 1, 4, {'framestart': True}, (), 'src/engine_frame.py'),
	('parexec', parameterexecuteDAT, 2, 4,
	 {'op': '..', 'pars': '*', 'custom': True, 'builtin': False, 'valuechange': True, 'onpulse': True},
	 (), 'src/shared_parexec.py'),
	('events', chopexecuteDAT, 3, 4, {'chop': 'clock', 'valuechange': True}, (), 'src/shared_events.py'),
	('window', windowCOMP, 4, 4, {'winop': '..', 'title': 'DAW mixer', 'justifyh': 'center', 'justifyv': 'center',
	                             'closeescape': True}, (), None),
	# The transport bar is strip 0: the engine draws its own parameters like those of a client
	('strip0', containerCOMP, 5, 4, {
		'parentshortcut': 'Strip', 'hmode': 'fill', 'h': 40, 'align': 'horizlr', 'spacing': 4, 'alignorder': 0,
		'marginl': 4, 'marginr': 4, 'marginb': 6, 'margint': 6}, (), None, [
			('position', textCOMP, 0, 0, dict(
				grey(0.06), text="=parent.Engine.ext.DawOp.Hint.val or '%d.%d  of  %d' % (op('../clock')['beat'] // 4 + 1, op('../clock')['beat'] % 4 + 1, parent.Engine.par.Bars)",
				w=104, vmode='fill', fontsize=15, alignorder=1, fontcolorr=0.35, fontcolorg=0.85, fontcolorb=0.95), (), None),
		] + [control('control%d' % (i + 1), i, 1, w=100, vmode='fill', alignorder=i + 2) for i in range(9)]),
	('strips', containerCOMP, 6, 4, {
		'hmode': 'fill', 'vmode': 'fill', 'align': 'horizlr', 'spacing': 4, 'alignorder': 1,
		'marginl': 4, 'marginr': 4, 'marginb': 4, 'margint': 14, 'phscrollbar': 'auto'}, (), None, [
			('strip_master', containerCOMP, 0, 0, dict(
				grey(0.105), parentshortcut='Strip', w=STRIP_W, h=STRIP_H, align='verttb', spacing=2, display=False),
			 (), None, STRIP),
		] + replicate('strip_master', 'strip', '=len(parent.Engine.ext.DawOp.Clients.val)')),
]

# One slot of the effect chain. All effects are there, only the chosen one cooks.

SLOT_PAR = 'parent.Daw.seq.Fx[(parent.Slot.digits or 1) - 1].par.%s'
AMOUNT = SLOT_PAR % 'Amount'

FX_SLOT = [
	('select_in', selectCHOP, 0, 0,
	 {'chops': "='../in1' if (parent.Slot.digits or 1) == 1 else '../fx%d/out1' % (parent.Slot.digits - 1)"}, (), None),
	('filter_lowpass', audiofilterCHOP, 1, 1,
	 {'filter': 'lowpass', 'units': 'frequency', 'cutofffrequency': '=16000 * 0.01 ** %s' % AMOUNT, 'resonance': 0.25},
	 ('select_in',), None),
	('filter_highpass', audiofilterCHOP, 1, 2,
	 {'filter': 'highpass', 'units': 'frequency', 'cutofffrequency': '=20 * 200 ** %s' % AMOUNT, 'resonance': 0.25},
	 ('select_in',), None),
	('math_drive', mathCHOP, 1, 3, {'gain': '=1 + 20 * %s' % AMOUNT}, ('select_in',), None),
	('function_drive', functionCHOP, 2, 3, {'func': 'tanh'}, ('math_drive',), None),
	# Two repeats, three sixteenth notes apart
	('delay_first', delayCHOP, 1, 4, {'delay': "=45 / op.DAW.par.Bpm if hasattr(op, 'DAW') else 0.375"}, ('select_in',), None),
	('delay_second', delayCHOP, 2, 4, {'delay': "=op('delay_first').par.delay"}, ('delay_first',), None),
	('math_second', mathCHOP, 3, 4, {'gain': 0.5}, ('delay_second',), None),
	('math_echoes', mathCHOP, 4, 4, {'chopop': 'add', 'gain': '=0.7 * %s' % AMOUNT}, ('delay_first', 'math_second'), None),
	('math_echo', mathCHOP, 5, 4, {'chopop': 'add'}, ('select_in', 'math_echoes'), None),
	('dynamics_squash', audiodynamicsCHOP, 1, 5,
	 {'enablecompressor': True, 'thresholdcompressor': '=-36 * %s' % AMOUNT, 'gaincompressor': '=12 * %s' % AMOUNT},
	 ('select_in',), None),
	('switch_kind', switchCHOP, 6, 0,
	 {'index': '=%s.menuIndex + 1 if %s else 0' % (SLOT_PAR % 'Kind', SLOT_PAR % 'On')},
	 ('select_in', 'filter_lowpass', 'filter_highpass', 'function_drive', 'math_echo', 'dynamics_squash'), None),
	('out1', outCHOP, 7, 0, {}, ('switch_kind',), None),
]

# One entry per master: type, extension DAT, class, parameters, operators

OPERATORS = {
	'engine': (containerCOMP, 'engine_ext', 'DawEngineExt', [
		('Play', 'Toggle', 'Play', False, {}, 'Runs the clock. Off pauses it where it is.'),
		('Stop', 'Pulse', 'Stop', None, {}, 'Stops and goes back to the start.'),
		('Record', 'Toggle', 'Record', False, {},
		 'Goes to the start, plays, and records one pass of the loop into every armed clip and track. Turns itself off.'),
		('Bpm', 'Float', 'BPM', '@me.time.par.tempo',
		 {'min': 20, 'max': 300, 'clampMin': True, 'clampMax': True, 'normMin': 60, 'normMax': 180, 'default': 120,
		  'startSection': True},
		 'Tempo in beats per minute. This is the tempo of the TouchDesigner timeline: change it here or there. '
		 'Audio takes do not follow a change of tempo.'),
		('Bars', 'Int', 'Bars', 2, {'min': 1, 'clampMin': True, 'normMin': 1, 'normMax': 16},
		 'Length of the loop, in bars of 4 beats. With Lock to Timeline it sets the range of the timeline.'),
		('Looplength', 'Str', 'Loop Length', '=me.ext.DawOp.recordText(me)', READ_ONLY,
		 'Length of the loop, and so of a recording. Counts up while the engine records.'),
		('Timeline', 'Toggle', 'Lock to Timeline', False, {},
		 'Off: the engine has its own clock. On: play, position and loop are those of the TouchDesigner timeline, and its '
		 'range is the loop. Play and Stop then also start and pause the timeline. '
		 'A recording asked for while it is paused starts when you press Play.'),
		('Metronome', 'Toggle', 'Metronome', False, BREAK,
		 'Clicks on each beat, higher on the first of a bar. Only on the audio device, not in the output of the engine.'),
		('Click', 'Float', 'Click Volume', 0.3, VOLUME, 'Level of the metronome.'),
		('Volume', 'Float', 'Volume', 0.8, dict(VOLUME, **BREAK), 'Master volume. A limiter follows it.'),
		('Audio', 'Toggle', 'Audio Out', True, {}, 'Sends the master mix to the audio device below.'),
		('Mixer', 'Pulse', 'Open Mixer', None, BREAK, 'Opens the mixer in its own window.'),
	] + device_pars('audiodeviceout_master', 0.15), ENGINE_OPS),

	'notes_in': (baseCOMP, 'notes_in_ext', 'NotesInExt', [
		ENGINE_PAR,
		('Midi', 'Toggle', 'MIDI', False, BREAK, 'Listens to a MIDI device.'),
		('Device', 'Int', 'MIDI Device', 1, {'min': 1, 'clampMin': True, 'normMin': 1, 'normMax': 8},
		 'Number of the device in Dialogs > MIDI Device Mapper.'),
		('Keys', 'Toggle', 'Computer Keys', False, {},
		 'Plays with the keys A W S E D F T G Y H U J K, one octave from C. Off by default, because it also hears you type.'),
		('Octave', 'Int', 'Octave', 4, {'min': 0, 'max': 8, 'clampMin': True, 'clampMax': True, 'normMin': 0, 'normMax': 8},
		 'Octave of the computer keyboard and of Play Note. 4 starts at middle C.'),
		('Velocity', 'Float', 'Velocity', 0.8, UNIT, 'Loudness of notes from the computer keyboard and of Play Note.'),
		('Playnote', 'Pulse', 'Play Note', None, {}, 'Plays one C, to test what follows.'),
	], [
		('midiin_device', midiinCHOP, 0, 0, {'active': '=parent.Daw.par.Midi', 'id': '=parent.Daw.par.Device'}, (), None),
		('keyboardin_keys', keyboardinCHOP, 0, 1, {
			'active': "='on' if parent.Daw.par.Keys else 'off'", 'keys': 'a w s e d f t g y h u j k'}, (), None),
		('script_notes', scriptCHOP, 1, 0, {'callbacks': 'cook'}, (), None),
	] + notes_out() + [extension('notes_in_ext.py')] + shared()),

	'note_clip': (containerCOMP, 'note_clip_ext', 'NoteClipExt', [
		ENGINE_PAR,
		('Edit', 'Pulse', 'Edit Notes', None, BREAK,
		 'Opens the piano roll in its own window. It is also the panel of this operator. Click adds a note, drag moves it, '
		 'drag its end to change the length, right-click deletes. The wheel scrolls, or sets the velocity over a note.'),
		('Record', 'Pulse', 'Record', None, {}, 'Records one pass of the loop into this clip: arms it and starts the engine.'),
		RECORD_LENGTH,
		('Arm', 'Toggle', 'Arm', False, {}, 'Adds the played notes to the clip the next time the engine records. Then turns off.'),
		('Mute', 'Toggle', 'Mute', False, {}, 'Silences the clip. Played notes still pass.'),
		('Length', 'Int', 'Length (Beats)', 8, {'min': 1, 'clampMin': True, 'normMin': 1, 'normMax': 32},
		 'Length of the clip in beats. It repeats on its own, so it can differ from the loop of the engine.'),
		('Quantize', 'Menu', 'Quantize', '0.25',
		 menu(('0', 'Off'), ('0.125', '1/32'), ('0.25', '1/16'), ('0.5', '1/8'), ('1', '1/4')),
		 'Moves recorded and edited notes to the nearest step.'),
		('Monitor', 'Toggle', 'Monitor', True, {},
		 'Plays the keys you click in the piano roll, and the notes you place or move. Also a button in the roll.'),
		('Clear', 'Pulse', 'Clear', None, {}, 'Deletes all notes of the clip.'),
	], [
		('in1', inCHOP, 0, 0, {}, (), None),
		('script_notes', scriptCHOP, 1, 0, {'callbacks': 'cook'}, ('in1',), None),
		('notes', tableDAT, 0, 2, {}, (), 'src/note_clip_default.tsv'),
		# The panel: one line of text above the piano roll
		('header', containerCOMP, 1, 2, dict(grey(0.23), hmode='fill', h=24, alignorder=0, align='horizlr'), (), None, [
			('info', textCOMP, 0, 0, dict(
				grey(0.23), hmode='fill', vmode='fill', alignorder=0, fontsize=11, alignx='left', textpaddingl=8,
				text="=parent.Daw.ext.DawOp.rollText(op('../roll').panel.rollu.val, op('../roll').panel.rollv.val, op('../roll').panel.inside.val)"),
			 (), None),
			('monitor', textCOMP, 1, 0, {
				'w': 76, 'vmode': 'fill', 'alignorder': 1, 'fontsize': 11, 'text': 'Monitor', 'bgalpha': 1,
				'bgcolorr': '=0.10 if parent.Daw.par.Monitor else 0.13', 'bgcolorg': '=0.36 if parent.Daw.par.Monitor else 0.14',
				'bgcolorb': '=0.44 if parent.Daw.par.Monitor else 0.16'}, (), None),
		]),
		('roll', containerCOMP, 2, 2, {
			'top': './glsl_roll', 'topfill': 'fill', 'hmode': 'fill', 'vmode': 'fill', 'alignorder': 1, 'bgalpha': 1}, (), None, [
				('script_roll', scriptCHOP, 0, 0, {'callbacks': 'roll_cook'}, (), None),
				('roll_cook', textDAT, 0, 1, {'language': 'python'}, (), 'src/note_clip_roll.py'),
				('chopto_roll', choptoTOP, 1, 0, {'chop': 'script_roll', 'dataformat': 'rgba', 'format': 'rgba32float'}, (), None),
				('glsl_roll', glslTOP, 2, 0, {
					'outputresolution': 'custom', 'resolutionw': '=parent().width', 'resolutionh': '=parent().height'},
				 ('chopto_roll',), 'src/note_clip_roll.frag'),
			]),
		('mouse', panelexecuteDAT, 3, 2, {
			'panels': 'roll header/monitor', 'panelvalue': 'lselect rselect u v wheel', 'offtoon': True, 'ontooff': True, 'valuechange': True},
		 (), 'src/note_clip_panel.py'),
		('window', windowCOMP, 3, 3, {'winop': '..', 'title': '=parent.Daw.name', 'justifyh': 'center', 'justifyv': 'center',
		                             'closeescape': True}, (), None),
	] + notes_out() + [extension('note_clip_ext.py')] + shared(events=NOTE_EVENTS)),

	'note_logic': (baseCOMP, 'note_logic_ext', 'NoteLogicExt', [
		ENGINE_PAR,
		('Transpose', 'Int', 'Transpose', 0, dict(BREAK, normMin=-24, normMax=24), 'Moves the notes, in semitones.'),
		('Scale', 'Menu', 'Scale', 'chromatic',
		 menu(('chromatic', 'Off'), ('major', 'Major'), ('minor', 'Minor'), ('pentatonic', 'Pentatonic')),
		 'Moves notes down to the nearest step of a scale.'),
		('Root', 'Menu', 'Root', 'c',
		 menu(('c', 'C'), ('cs', 'C#'), ('d', 'D'), ('ds', 'D#'), ('e', 'E'), ('f', 'F'), ('fs', 'F#'), ('g', 'G'),
		      ('gs', 'G#'), ('a', 'A'), ('as', 'A#'), ('b', 'B')), 'First note of the scale.'),
		('Chance', 'Float', 'Chance', 1, dict(UNIT, **BREAK), 'How likely a note passes: 0 never, 1 always.'),
		('Every', 'Int', 'Every N Loops', 1, {'min': 1, 'clampMin': True, 'normMin': 1, 'normMax': 8},
		 'Notes pass only in every Nth loop of the engine, starting with the first.'),
		('Follow', 'COMP', 'Follow', '', BREAK,
		 'Another DAW operator that Rule listens to. Not one that comes after this operator, that would be a loop.'),
		('Rule', 'Menu', 'Rule', 'always',
		 menu(('always', 'Always'), ('whileplaying', 'While Follow Plays'), ('whilesilent', 'While Follow Is Silent')),
		 'When notes pass, judged by what the Follow operator does.'),
	], [
		('in1', inCHOP, 0, 0, {}, (), None),
		('script_notes', scriptCHOP, 1, 0, {'callbacks': 'cook'}, ('in1',), None),
	] + notes_out() + [extension('note_logic_ext.py')] + shared()),

	'synth': (baseCOMP, 'synth_ext', 'SynthExt', [
		ENGINE_PAR,
		('Wave', 'Menu', 'Wave', 'ramp',
		 dict(menu(('sin', 'Sine'), ('tri', 'Triangle'), ('ramp', 'Saw'), ('square', 'Square')), **BREAK),
		 'Waveform of the oscillator.'),
	] + ENVELOPE_PARS + [
		('Cutoff', 'Float', 'Cutoff', 3000,
		 {'min': 40, 'max': 16000, 'clampMin': True, 'clampMax': True, 'normMin': 100, 'normMax': 8000, 'startSection': True},
		 'Low-pass filter frequency in Hz.'),
		('Resonance', 'Float', 'Resonance', 0.3, UNIT, 'Emphasis at the filter frequency.'),
		('Volume', 'Float', 'Volume', 0.5, dict(VOLUME, **BREAK), 'Output level.'),
	], voices() + [
		('oscillator_voices', audiooscillatorCHOP, 3, 0,
		 {'wavetype': '=parent.Daw.par.Wave', 'frequency': 261.6256}, ('select_pitch',), None),
		('math_voices', mathCHOP, 4, 0, {'chopop': 'mul', 'match': 'index'},
		 ('oscillator_voices', 'trigger_envelope', 'select_velocity'), None),
		('math_sum', mathCHOP, 5, 0, {'chanop': 'add', 'gain': '=parent.Daw.par.Volume * 0.4'}, ('math_voices',), None),
		('filter_cutoff', audiofilterCHOP, 6, 0, {
			'filter': 'lowpass', 'units': 'frequency', 'cutofffrequency': '=parent.Daw.par.Cutoff',
			'resonance': '=parent.Daw.par.Resonance'}, ('math_sum',), None),
		('rename_left', renameCHOP, 7, 0, {'renamefrom': '*', 'renameto': 'left'}, ('filter_cutoff',), None),
		('rename_right', renameCHOP, 7, 1, {'renamefrom': '*', 'renameto': 'right'}, ('filter_cutoff',), None),
		('merge_stereo', mergeCHOP, 8, 0, {}, ('rename_left', 'rename_right'), None),
		('out1', outCHOP, 9, 0, {}, ('merge_stereo',), None),
	] + level('merge_stereo', 9, 1) + [extension('synth_ext.py')] + shared()),

	'vst_host': (baseCOMP, 'vst_host_ext', 'VstHostExt', [
		ENGINE_PAR,
		('Plugin', 'File', 'Plugin', "=app.samplesFolder + '/VST3/HY-POLY free(x64).vst3'", BREAK,
		 'The VST3 instrument. Starts with one that comes with TouchDesigner.'),
		('Open', 'Pulse', 'Open Plugin', None, {}, 'Opens the window of the plugin. Its sound is kept by stubs and updates.'),
		('Panic', 'Pulse', 'Panic', None, {}, 'Stops every note that hangs.'),
		('Volume', 'Float', 'Volume', 0.7, dict(VOLUME, **BREAK), 'Output level.'),
	], [
		('in1', inCHOP, 0, 0, {}, (), None),
		('plugin', baseCOMP, 1, 0, {}, (), None, [
			('audiovst', audiovstCHOP, 0, 0, {
				'file': '=parent.Daw.par.Plugin', 'regularparms': False,
				'tempo': "=op.DAW.par.Bpm if hasattr(op, 'DAW') else 120"}, (), None),
			('out1', outCHOP, 1, 0, {}, ('audiovst',), None),
		]),
		('math_volume', mathCHOP, 2, 0, {'gain': '=parent.Daw.par.Volume'}, ('plugin',), None),
		('rename_stereo', renameCHOP, 3, 0, STEREO, ('math_volume',), None),
		('out1', outCHOP, 4, 0, {}, ('rename_stereo',), None),
	] + level('rename_stereo', 4, 1) + [extension('vst_host_ext.py')] + shared(events=NOTE_EVENTS, script=False)),

	'fx_chain': (baseCOMP, None, None, [
		ENGINE_PAR,
		('Mix', 'Float', 'Mix', 1, dict(UNIT, **BREAK), '0 is the dry input, 1 the effects.'),
		('Fx', 'Sequence', 'Effects', None, {}, 'The effects, from first to last.'),
		('Kind', 'Menu', 'Kind', 'lowpass',
		 menu(('lowpass', 'Low-Pass'), ('highpass', 'High-Pass'), ('drive', 'Drive'), ('echo', 'Echo'), ('squash', 'Squash')),
		 'Which effect this is.'),
		('Amount', 'Float', 'Amount', 0.5, UNIT, 'Strength of the effect. 0 is close to nothing.'),
		('On', 'Toggle', 'On', True, {}, 'Off passes the sound through unchanged.'),
	], [
		('in1', inCHOP, 0, 0, {}, (), None),
		('fx_master', baseCOMP, 1, 1, {'parentshortcut': 'Slot'}, (), None, FX_SLOT),
		('replicator', replicatorCOMP, 2, 1, {
			'method': 'bynum', 'numreplicants': '=parent.Daw.seq.Fx.numBlocks', 'opprefix': 'fx', 'master': 'fx_master',
			'layout': 'horizontal', 'layoutorigin1': 200, 'layoutorigin2': -400, 'callbacks': ''}, (), None),
		('select_last', selectCHOP, 1, 0, {
			'chops': "='fx%d/out1' % parent.Daw.seq.Fx.numBlocks if parent.Daw.seq.Fx.numBlocks else 'in1'"}, (), None),
		('cross_mix', crossCHOP, 2, 0, {'cross': '=parent.Daw.par.Mix'}, ('in1', 'select_last'), None),
		('out1', outCHOP, 3, 0, {}, ('cross_mix',), None),
	] + level('cross_mix', 3, 1) + shared(script=False)),

	'track': (baseCOMP, 'track_ext', 'TrackExt', [
		ENGINE_PAR,
		('Volume', 'Float', 'Volume', 0.8, dict(VOLUME, **BREAK), 'Level in the mix.'),
		('Pan', 'Float', 'Pan', 0, {'min': -1, 'max': 1, 'clampMin': True, 'clampMax': True, 'normMin': -1, 'normMax': 1},
		 'Place between the speakers: -1 left, 1 right.'),
		('Mute', 'Toggle', 'Mute', False, {}, 'Silences the track.'),
		('Master', 'Toggle', 'To Master', True, {},
		 'Sends the track to the master mix of the engine. Off leaves only what is wired to its output, such as an Audio Out.'),
		('Record', 'Pulse', 'Record', None, BREAK, 'Records one pass of the loop into this track: arms it and starts the engine.'),
		RECORD_LENGTH,
		('Arm', 'Toggle', 'Arm', False, {},
		 'Records the input to a new file the next time the engine records. Then plays it and turns off.'),
		('Source', 'Menu', 'Source', 'input', menu(('input', 'Input'), ('take', 'Take'), ('both', 'Both')),
		 'What the track plays: its input, the recorded take, or both.'),
		('Take', 'File', 'Take', '', {}, 'The audio file that plays. Set by a recording, or choose any stereo file.'),
		('Takelength', 'Str', 'Take Length', '=me.ext.DawOp.takeText()', READ_ONLY,
		 'Length of the take, in bars at the current tempo and in seconds.'),
		('Offset', 'Float', 'Take Offset', 0, {'normMin': 0, 'normMax': 0.5},
		 'Plays the take earlier, in seconds. Corrects the delay of the audio devices when you played along to the loop.'),
		('Folder', 'Folder', 'Takes Folder', 'daw_takes', {}, 'Where recordings are saved, relative to the project.'),
	], [
		('in1', inCHOP, 0, 0, {}, (), None),
		# Silence is added to both sources. Without it an empty input would pass the fader as a constant
		('constant_zero', constantCHOP, -1, 1, {'const0name': 'left', 'const1name': 'right'}, (), None),
		('silence', audiooscillatorCHOP, 0, 1, {'amp': 0}, ('constant_zero',), None),
		('math_input', mathCHOP, 1, 0, {'chopop': 'add', 'match': 'index'}, ('silence', 'in1'), None),
		('select_clock', selectCHOP, 0, 3, CLOCK, (), None),
		('audiofilein_take', audiofileinCHOP, 0, 2, {
			'file': '=parent.Daw.par.Take', 'repeat': 'off', 'playmode': 'specify', 'indexunit': 'seconds',
			# The clock is the position in the file. One frame later, because a slice ends at the index
			'index': "=op('select_clock')['beat'] * 60 / op('select_clock')['bpm'] + 1 / me.time.rate + parent.Daw.par.Offset if op('select_clock').numChans else 0"},
		 (), None),
		('info_take', infoCHOP, 1, 3, {'op': 'audiofilein_take'}, (), None),
		('rename_take', renameCHOP, 1, 2, STEREO, ('audiofilein_take',), None),
		('math_take', mathCHOP, 2, 1, {'chopop': 'add', 'match': 'index', 'gain': "=op('select_clock')['playing'] if op('select_clock').numChans else 0"},
		 ('silence', 'rename_take'), None),
		('math_both', mathCHOP, 3, 1, {'chopop': 'add'}, ('math_input', 'math_take'), None),
		('switch_source', switchCHOP, 4, 0, {'index': '=parent.Daw.par.Source.menuIndex'},
		 ('math_input', 'math_take', 'math_both'), None),
		('constant_gain', constantCHOP, 4, 1, {
			'const0name': 'left',
			'const0value': '=parent.Daw.par.Volume * (not parent.Daw.par.Mute) * min(1, 1 - parent.Daw.par.Pan)',
			'const1name': 'right',
			'const1value': '=parent.Daw.par.Volume * (not parent.Daw.par.Mute) * min(1, 1 + parent.Daw.par.Pan)'},
		 (), None),
		('math_fader', mathCHOP, 5, 0, {'chopop': 'mul', 'match': 'index'}, ('switch_source', 'constant_gain'), None),
		('out1', outCHOP, 6, 0, {}, ('math_fader',), None),
		('audiofileout_tape', audiofileoutCHOP, 2, 3, {
			'file': '=parent.Daw.ext.DawOp.takePath()',
			'record': "=parent.Daw.par.Arm and op('select_clock')['recording'] if op('select_clock').numChans else 0"},
		 ('math_input',), None),
	] + level('math_fader', 6, 1) + [extension('track_ext.py')]
	 + shared(events={'chop': 'select_clock', 'valuechange': True}, script=False)),

	# Menu entries that act instead of placing something, see onPlaceOp in family_callbacks.py
	'play_stop': (baseCOMP, None, None, [], []),
	'demo_session': (baseCOMP, None, None, [], []),

	'synth_host': (baseCOMP, 'synth_ext', 'SynthExt', [
		ENGINE_PAR,
		('Send', 'Menu', 'Send', 'pitch',
		 dict(menu(('pitch', 'Pitch'), ('voices', 'Pitch, Gate, Velocity'), ('notes', 'Notes')), **BREAK),
		 'What the second output gives to the attached operator. Pitch: 8 voices in octaves from middle C, the input of an '
		 'Audio Oscillator. Notes: the 128 note channels.'),
		('Envelope', 'Toggle', 'Envelope', True, {},
		 'Shapes the sound that comes back, so plain oscillators can be played. Turn it off when the attached operator '
		 'has its own envelope.'),
	] + ENVELOPE_PARS + [
		('Volume', 'Float', 'Volume', 0.5, dict(VOLUME, **BREAK), 'Output level.'),
	], voices() + [
		('switch_send', switchCHOP, 3, 3, {'index': '=parent.Daw.par.Send.menuIndex'},
		 ('select_pitch', 'script_voices', 'in1'), None),
		('out2', outCHOP, 10, 3, {'connectorder': 1, 'label': 'Send to attached'}, ('switch_send',), None),
		('in2', inCHOP, 3, 0, {'connectorder': 1, 'label': 'Return from attached'}, (), None),
		# One channel per voice: each gets its own envelope, then they are added up
		('math_levels', mathCHOP, 4, 1, {'chopop': 'mul', 'match': 'index'}, ('trigger_envelope', 'select_velocity'), None),
		('math_voices', mathCHOP, 5, 1, {'chopop': 'mul', 'match': 'index'}, ('in2', 'math_levels'), None),
		('switch_voices', switchCHOP, 6, 1, {'index': '=parent.Daw.par.Envelope'}, ('in2', 'math_voices'), None),
		('math_sum', mathCHOP, 7, 1, {'chanop': 'add', 'gain': 0.4}, ('switch_voices',), None),
		('switch_return', switchCHOP, 8, 0, {'index': "=op('in2').numChans == op('select_pitch').numChans"},
		 ('in2', 'math_sum'), None),
		# Already mixed by the attached operator: the loudest voice shapes all of it
		('math_loudest', mathCHOP, 5, 2, {'chanop': 'max'}, ('math_levels',), None),
		('merge_loudest', mergeCHOP, 6, 2, {}, ('math_loudest', 'math_loudest'), None),
	] + attached_stereo('switch_return', 9, 0) + [
		('math_shaped', mathCHOP, 12, 1, {'chopop': 'mul', 'match': 'index'}, ('merge_stereo', 'merge_loudest'), None),
		# Not when nothing comes back, or the envelope itself would be heard
		('switch_shape', switchCHOP, 13, 0, {
			'index': "=parent.Daw.par.Envelope and op('in2').numChans not in (0, op('select_pitch').numChans)"},
		 ('merge_stereo', 'math_shaped'), None),
		('math_volume', mathCHOP, 14, 0, {'gain': '=parent.Daw.par.Volume'}, ('switch_shape',), None),
		('out1', outCHOP, 15, 0, {'connectorder': 0, 'label': 'Audio'}, ('math_volume',), None),
	] + level('math_volume', 15, 1) + [extension('synth_ext.py')] + shared()),

	'fx_host': (baseCOMP, None, None, [
		ENGINE_PAR,
		('Mix', 'Float', 'Mix', 1, dict(UNIT, **BREAK),
		 '0 is the dry input, 1 the attached effect. Without an attached effect the input passes.'),
		('Volume', 'Float', 'Volume', 1, VOLUME, 'Output level.'),
	], [
		('in1', inCHOP, 0, 0, {'connectorder': 0, 'label': 'Audio'}, (), None),
		('out2', outCHOP, 1, 1, {'connectorder': 1, 'label': 'Send to attached'}, ('in1',), None),
		('in2', inCHOP, 0, 2, {'connectorder': 1, 'label': 'Return from attached'}, (), None),
	] + attached_stereo('in2', 1, 2) + [
		('switch_attached', switchCHOP, 4, 1, {'index': "=op('in2').numChans > 0"}, ('in1', 'merge_stereo'), None),
		('cross_mix', crossCHOP, 5, 0, {'cross': '=parent.Daw.par.Mix'}, ('in1', 'switch_attached'), None),
		('math_volume', mathCHOP, 6, 0, {'gain': '=parent.Daw.par.Volume'}, ('cross_mix',), None),
		('out1', outCHOP, 7, 0, {'connectorder': 0, 'label': 'Audio'}, ('math_volume',), None),
	] + level('math_volume', 7, 1) + shared(script=False)),

	'audio_in': (baseCOMP, None, None, [
		ENGINE_PAR,
		('Active', 'Toggle', 'Active', False, BREAK,
		 'Listens to the audio device. Off by default: a microphone that is played on speakers nearby makes feedback.'),
		('Volume', 'Float', 'Volume', 1, VOLUME, 'Level of the input. A recording has this level too.'),
	] + device_pars('audiodevicein_device', 0.1) + [
		('Format', 'Menu', 'Format', 'stereo',
		 menu(('mono', 'Mono'), ('stereo', 'Stereo'), ('multichannel', 'Multi-Channel')),
		 'How many channels to open. Mono goes to both sides. Multi-Channel is for interfaces with more inputs.'),
		('Inputs', 'Str', 'Inputs', '*', {},
		 'Which channels of the device to use, by name or pattern. The first goes left and the last right.'),
	], [
		('audiodevicein_device', audiodeviceinCHOP, 0, 0, device(
			'parent.Daw', active='=parent.Daw.par.Active', format='=parent.Daw.par.Format',
			inputselect='byname', inputnames='=parent.Daw.par.Inputs'), (), None),
	] + attached_stereo('audiodevicein_device', 1, 0) + [
		('math_volume', mathCHOP, 4, 0, {'gain': '=parent.Daw.par.Volume'}, ('merge_stereo',), None),
		('out1', outCHOP, 5, 0, {}, ('math_volume',), None),
	] + level('math_volume', 5, 1) + shared(script=False)),

	'audio_out': (baseCOMP, None, None, [
		ENGINE_PAR,
		('Active', 'Toggle', 'Active', True, BREAK, 'Plays the input on the audio device.'),
		('Volume', 'Float', 'Volume', 1, VOLUME, 'Output level.'),
	] + device_pars('audiodeviceout_device', 0.15) + [
		('Outputs', 'Str', 'Outputs', '*', {},
		 'Which channels of the device to play on, by name or pattern. For ASIO interfaces with more outputs.'),
	], [
		('in1', inCHOP, 0, 0, {}, (), None),
		('math_volume', mathCHOP, 1, 0, {'gain': '=parent.Daw.par.Volume'}, ('in1',), None),
		('audiodeviceout_device', audiodeviceoutCHOP, 2, 2, device(
			'parent.Daw', active="=parent.Daw.par.Active and op('in1').numChans > 0", outputs='=parent.Daw.par.Outputs'),
		 ('math_volume',), None),
		('out1', outCHOP, 2, 0, {}, ('math_volume',), None),
	] + level('math_volume', 2, 1) + shared(script=False)),

	# More menu entries that act. New masters go to the end: a master has its place by its position in this table
	'record': (baseCOMP, None, None, [], []),
	'metronome_toggle': (baseCOMP, None, None, [], []),
	'tap_tempo': (baseCOMP, None, None, [], []),
	'mute_all': (baseCOMP, None, None, [], []),
	'unmute_all': (baseCOMP, None, None, [], []),
	'panic': (baseCOMP, None, None, [], []),
	'instrument': (baseCOMP, None, None, [], []),
}

# Plain COMPs to attach to the hosts in the demo. They are no family operators and know nothing of the DAW:
# a CHOP network with an input, an output and a few parameters.
# Name: (title, text, parameters, operators)

ATTACHABLES = {
	'detuned_pair': ('Detuned pair', 'Two oscillators per voice. Pitch comes in, one audio channel per voice goes out.', [
		('Wave', 'Menu', 'Wave', 'square',
		 menu(('sin', 'Sine'), ('tri', 'Triangle'), ('ramp', 'Saw'), ('square', 'Square')), 'Waveform of both oscillators.'),
		('Detune', 'Float', 'Detune', 0.12, {'min': 0, 'clampMin': True, 'normMin': 0, 'normMax': 1},
		 'Distance between the oscillators, in semitones.'),
		('Blend', 'Float', 'Blend', 0.5, UNIT, '0 is only the first oscillator, 1 only the second.'),
	], [
		('in1', inCHOP, 0, 0, {}, (), None),
		('math_detune', mathCHOP, 1, 1, {'postoff': '=parent.Device.par.Detune / 12'}, ('in1',), None),
		('oscillator_first', audiooscillatorCHOP, 2, 0,
		 {'wavetype': '=parent.Device.par.Wave', 'frequency': 261.6256}, ('in1',), None),
		('oscillator_second', audiooscillatorCHOP, 2, 1,
		 {'wavetype': '=parent.Device.par.Wave', 'frequency': 261.6256}, ('math_detune',), None),
		('cross_blend', crossCHOP, 3, 0, {'cross': '=parent.Device.par.Blend'}, ('oscillator_first', 'oscillator_second'), None),
		('out1', outCHOP, 4, 0, {}, ('cross_blend',), None),
	]),
	'ring_mod': ('Ring modulator', 'Multiplies the sound with a sine wave. Audio in, audio out.', [
		('Frequency', 'Float', 'Frequency', 6.0, {'min': 0, 'clampMin': True, 'normMin': 0, 'normMax': 1000},
		 'Frequency of the sine in Hz. Slow is a tremolo, fast makes metallic tones.'),
		('Depth', 'Float', 'Depth', 0.6, UNIT, 'How much of the sound is modulated.'),
	], [
		('in1', inCHOP, 0, 0, {}, (), None),
		('constant_zero', constantCHOP, 0, 1, {'const0name': 'left', 'const1name': 'right'}, (), None),
		('oscillator_ring', audiooscillatorCHOP, 1, 1,
		 {'wavetype': 'sin', 'frequency': '=parent.Device.par.Frequency'}, ('constant_zero',), None),
		('math_ring', mathCHOP, 2, 1, {'chopop': 'mul', 'match': 'index'}, ('in1', 'oscillator_ring'), None),
		('cross_depth', crossCHOP, 3, 0, {'cross': '=parent.Device.par.Depth'}, ('in1', 'math_ring'), None),
		('out1', outCHOP, 4, 0, {}, ('cross_depth',), None),
	]),
}

# Notes inside an operator: (operator, network, title, text)
NOTES = [
	('engine', 'strips', 'Mixer strips',
	 'The replicator makes one strip per subscribed operator from strip_master. A strip asks the engine what to show.'),
	('fx_chain', 'fx_master', 'One effect slot',
	 'Every effect is here, and only the chosen one cooks. The replicator makes one slot per block of the Effects sequence.'),
]

# The file-based operator, saved as a .tox
METRONOME_OPERATOR = (baseCOMP, None, None, [
	ENGINE_PAR,
	('Volume', 'Float', 'Volume', 0.3, dict(VOLUME, **BREAK), 'Level of the click.'),
	('Mute', 'Toggle', 'Mute', False, {}, 'Silences the click.'),
], [
	('select_clock', selectCHOP, 0, 0, CLOCK, (), None),
] + click('select_clock', '=parent.Daw.par.Volume * (not parent.Daw.par.Mute)', 1, 0) + [
	('out1', outCHOP, 4, 0, {}, ('math_click',), None),
] + level('math_click', 4, 1) + shared(script=False))


def _log(message):
	print('[%s migration] %s' % (TOPIC, message))


def _read(filename):
	with open(FOLDER + '/' + filename, encoding='utf-8') as f:
		return f.read()


def _home(family):
	"""The COMP that holds the masters, the callbacks and the rest: the package.
	A family from before the package holds them itself."""
	return family if family.op('operators') is not None else family.parent()


def _part(family, path):
	return _home(family).op(path)


def _info_dat(family):
	"""The family_info that the family reads: the one in its Info COMP, else its own."""
	par = family.par['Infocomp']
	owner = par.eval() if par is not None and par.style == 'COMP' else None
	return (owner.op('family_info') if owner is not None else None) or family.op('family_info')


def _set(target, name, value):
	"""Set a parameter. An expression starts with '='."""
	par = getattr(target.par, name, None)
	if par is None:
		_log('WARNING %s has no parameter %s in this build' % (target.path, name))
	elif isinstance(value, str) and value.startswith('='):
		par.expr = value[1:]
	else:
		par.val = value


def _fill(dat, filename):
	"""Put the text of a file into a DAT. Returns True if it was different."""
	text = _read(filename)
	if filename.endswith('.tsv'):
		rows = [line.split('\t') for line in text.splitlines()]
		if [[cell.val for cell in row] for row in dat.rows()] == rows:
			return False
		dat.clear()
		dat.appendRows(rows)
		return True
	if dat.text.replace('\r', '') == text:
		return False
	dat.text = text
	return True


def _text_target(network, row):
	"""The DAT that holds the file of a row: the operator, or the shader of a GLSL TOP."""
	return network.op(row[0] + '_pixel') if row[1] is glslTOP else network.op(row[0])


def _build(network, rows):
	"""Create the operators of one network, then their parameters, wires and contents."""
	for name, kind, column, line in [row[:4] for row in rows]:
		new = network.create(kind, name)
		new.nodeX, new.nodeY = column * 200, -line * 200
		new.viewer = False
		for docked in list(new.docked):
			if docked.name == name + '_pixel':
				docked.nodeX, docked.nodeY = new.nodeX, new.nodeY - docked.nodeHeight - 30
			else:
				for par in new.pars():
					if par.isOP and par.val == docked.name:
						par.val = ''
				docked.destroy()
		if kind is containerCOMP or kind is baseCOMP:
			new.nodeWidth, new.nodeHeight = 130, 90
	for row in rows:
		new = network.op(row[0])
		for name, value in row[4].items():
			if name.startswith('const') and name[5:6].isdigit():
				new.seq.const.numBlocks = max(new.seq.const.numBlocks, int(name[5:6]) + 1)
			_set(new, name, value)
		for index, source in enumerate(row[5]):
			source = network.op(source)
			if source.isCOMP:
				continue      # its output appears with its operators, below
			new.inputConnectors[index].connect(source)
		if row[6]:
			_fill(_text_target(network, row), row[6])
		if len(row) > 7:
			_build(new, row[7])
	for row in rows:
		for index, source in enumerate(row[5]):
			if network.op(source).isCOMP:
				network.op(row[0]).inputConnectors[index].connect(network.op(source).outputConnectors[0])


def _add_parameters(comp, rows, page='DAW'):
	page = comp.appendCustomPage(page)
	sequence = None
	for index, (name, style, label, default, attributes, help_text) in enumerate(rows):
		par = getattr(page, 'append' + style)(name, label=label)[0]
		par.help = help_text
		for attribute, value in attributes.items():
			setattr(par, attribute, value)
		if style == 'Sequence':
			sequence, block_size = name, len(rows) - index - 1
		elif isinstance(default, str) and default.startswith('='):
			par.expr = default[1:]
			if hasattr(par, 'defaultExpr'):          # so Reset to Default brings the expression back
				par.defaultMode = ParMode.EXPRESSION
				par.defaultExpr = default[1:]
		elif isinstance(default, str) and default.startswith('@'):
			par.bindExpr = default[1:]
			par.mode = ParMode.BIND
		elif default is not None:
			par.default = default
			par.val = default
	if sequence:
		# Every parameter after the sequence is part of its blocks
		blocks = comp.seq[sequence]
		blocks.blockSize = block_size
		blocks.numBlocks = 2
		for block, (kind, amount) in zip(blocks, (('lowpass', 0.2), ('echo', 0.45))):
			block.par.Kind, block.par.Amount, block.par.On = kind, amount, True


def _add_manifest(comp, family, manifest):
	target = comp.copy(family.op('TDXFamRegistry/FamManifest'), name='FamManifest')
	for section in ('OpInfo', 'ParRetain', 'StateRetain', 'Shortcuts'):
		dat = target.op(section) or target.create(textDAT, section)
		dat.par.syncfile = False
		dat.par.file = ''
		dat.text = json.dumps(manifest.get(section, {}), indent=4)
	return target


def _frame_all(network, title, body, name='about'):
	"""One annotation around everything in a network."""
	tiles = [c for c in network.children if c.OPType != 'annotateCOMP']
	if not tiles:
		return
	left, bottom = min(c.nodeX for c in tiles), min(c.nodeY for c in tiles)
	right, top = max(c.nodeX + c.nodeWidth for c in tiles), max(c.nodeY + c.nodeHeight for c in tiles)
	frame = network.copy(op.TDAnnotate.op('annotate'), name=name)
	frame.utility = True
	frame.par.Titletext = title
	frame.par.Bodytext = body
	frame.nodeX, frame.nodeY = left - 70, bottom - 70
	frame.nodeWidth, frame.nodeHeight = right - left + 140, top - bottom + 240


def _build_operator(network, family, name, definition, manifest):
	kind, extension_dat, class_name, parameters, rows = definition
	comp = network.create(kind, name)
	comp.viewer = False
	if parameters:
		comp.par.parentshortcut = 'Engine' if name == 'engine' else 'Daw'
		_add_parameters(comp, parameters)
	_build(comp, rows)
	if extension_dat:
		comp.par.ext0object.val = "op('./%s').module.%s(me)" % (extension_dat, class_name)
		comp.par.ext0name.val = 'DawOp'
		comp.par.ext0promote.val = True
	if name == 'engine':
		for par, value in dict(grey(0.05), w='=tdu.clamp(len(me.ext.DawOp.Clients.val) * 172 + 8, 1056, 1900)', h=334, align='verttb').items():
			_set(comp, par, value)
	if name == 'note_clip':
		for par, value in dict(grey(0.05), w=760, h=456, align='verttb').items():
			_set(comp, par, value)
	comp.nodeWidth, comp.nodeHeight = 130, 90
	target = _add_manifest(comp, family, manifest)
	target.nodeX, target.nodeY = (1400 if name == 'engine' else 1000), -800
	_frame_all(comp, manifest['OpInfo']['op_label'], manifest['OpInfo']['summary'])
	for owner, inner, title, body in NOTES:
		if owner == name:
			_frame_all(comp.op(inner), title, body)
	return comp


def _frame_again(network, title, body, name='about'):
	for old in network.findChildren(name=name, maxDepth=1, includeUtility=True):
		old.destroy()
	_frame_all(network, title, body, name)


def _frame_package(family):
	"""The annotation around the package, named as the studio names it. Made again when something is outside it."""
	package = _home(family)
	if package is family:
		return
	tiles = [c for c in package.children if c.OPType != 'annotateCOMP']
	for box in package.findChildren(name='family_package', maxDepth=1, includeUtility=True):
		if all(box.nodeX <= c.nodeX and c.nodeX + c.nodeWidth <= box.nodeX + box.nodeWidth
		       and box.nodeY <= c.nodeY and c.nodeY + c.nodeHeight <= box.nodeY + box.nodeHeight for c in tiles):
			return
	_frame_again(package, 'Family package',
	             'The DAW family and what it needs. Built by scripts/migrations/daw_example.py.', 'family_package')


def _build_attachables(family):
	"""The plain COMPs that the demo attaches to the hosts."""
	home = _home(family)
	network = home.op('attachables')
	if network is None:
		masters = home.op('operators')
		network = home.create(baseCOMP, 'attachables')
		network.nodeX, network.nodeY = masters.nodeX, masters.nodeY - 200
		network.allowCooking = False
	missing = [name for name in ATTACHABLES if network.op(name) is None]
	for name in missing:
		_log('building %s' % name)
		title, body, parameters, rows = ATTACHABLES[name]
		comp = network.create(baseCOMP, name)
		comp.viewer = False
		comp.par.parentshortcut = 'Device'
		comp.nodeX, comp.nodeY = list(ATTACHABLES).index(name) * 200, 0
		comp.nodeWidth, comp.nodeHeight = 130, 90
		_add_parameters(comp, parameters, 'Controls')
		_build(comp, rows)
		_frame_all(comp, title, body)
	if missing:
		_frame_again(network, 'Attachables', 'Plain COMPs for the demo. Any COMP like these can be attached to a host.')


def _build_masters(family):
	network = _part(family, 'operators')
	missing = [name for name in OPERATORS if network.op(name) is None]
	for index, (name, definition) in enumerate(OPERATORS.items()):
		if network.op(name) is not None:
			continue
		_log('building %s' % name)
		comp = _build_operator(network, family, name, definition, json.loads(_read('manifests/%s.json' % name)))
		comp.nodeX, comp.nodeY = index % 5 * 200, -(index // 5) * 200
	if missing:
		_frame_again(network, 'DAW operators', 'The masters. Built by scripts/migrations/daw_example.py.')
	_build_attachables(family)


def _plain(value):
	"""A value as it compares after a save. A .toe keeps 6 digits of a number, so 5 are compared."""
	if isinstance(value, float):
		return float('%.5g' % value)
	if isinstance(value, (list, tuple)):
		return [_plain(item) for item in value]
	return value


def _describe(operator, path, lines):
	"""What a developer can change in a master, as lines. Without positions, comments, viewers and annotations."""
	lines.append('%s %s' % (path, operator.OPType))
	plugin = operator.OPType == 'audiovstCHOP'
	for par in operator.pars():
		if plugin and (par.isCustom or par.name == 'mode'):
			continue      # the plugin makes these
		if par.isCustom:
			# A menu with a source lists what that operator finds on this computer, such as audio devices
			names, labels = ([], []) if par.menuSource else (par.menuNames, par.menuLabels)
			lines.append('%s' % _plain([par.name, par.label, par.help, par.style, par.page.name, par.default, par.min, par.max,
			                            par.normMin, par.normMax, names, labels, par.menuSource]))
		# isDefault alone is not reliable: a copied menu can deny it while it has its default value
		default = par.isDefault or (par.mode == par.defaultMode == ParMode.CONSTANT and par.val == par.default)
		if default or par.isPulse or par.isMomentary or par.readOnly or par.name == 'pageindex':
			continue
		value = {'EXPRESSION': par.expr, 'BIND': par.bindExpr}.get(par.mode.name, _plain(par.val))
		lines.append('%s %s %s' % (par.name, par.mode.name, value))
	if path:
		lines.append('%s' % [[(source.owner.name, source.index) for source in connector.connections]
		                     for connector in operator.inputConnectors])
	if operator.isDAT and operator.isEditable:
		lines.append(operator.text.replace('\r', ''))
	if operator.isCOMP:
		# By name, because a copy that has not cooked does not know its replicator
		prefixes = [child.par.opprefix.eval() for child in operator.children if child.OPType == 'replicatorCOMP']
		for child in sorted(operator.children, key=lambda c: c.name):
			made = any(child.name.startswith(prefix) and child.name[len(prefix):].isdigit() for prefix in prefixes)
			if not made and child.name != 'FamManifest' and child.OPType != 'annotateCOMP':
				_describe(child, path + '/' + child.name, lines)


def _digest(master):
	lines = []
	_describe(master, '', lines)
	for section in ('OpInfo', 'ParRetain', 'StateRetain', 'Shortcuts'):
		dat = master.op('FamManifest/' + section)
		data = json.loads(dat.text or '{}') if dat else {}
		for key in ('fam_version', 'op_fam'):      # filled in by the family
			data.pop(key, None)
		lines.append(json.dumps(data, sort_keys=True))
	return hashlib.sha1('\n'.join(lines).encode('utf-8', 'replace')).hexdigest()


def _changed_masters(family):
	"""Names of the masters that were changed or added in the project since this script built them."""
	network = _part(family, 'operators')
	digests = network.fetch(DIGESTS, None, search=False)
	if digests is None:
		_log('no digests yet, from an earlier version of this script: every master counts as unchanged')
		return []
	return [name for name in OPERATORS if name not in OVERWRITE and network.op(name) is not None
	        and digests.get(name) != _digest(network.op(name))]


def _added_masters(family):
	"""Names of the masters that this script does not build."""
	return [child.name for child in _part(family, 'operators').children
	        if child.isCOMP and child.OPType != 'annotateCOMP' and child.name not in OPERATORS and child.name not in OVERWRITE]


def _store_digests(family, changed):
	"""Remember how the masters of this script look, without the changed ones."""
	network = _part(family, 'operators')
	digests = dict(network.fetch(DIGESTS, {}, search=False))
	digests.update({name: _digest(network.op(name)) for name in OPERATORS if name not in changed})
	network.store(DIGESTS, digests)
	if OLD_DIGESTS in network.storage:
		network.unstore(OLD_DIGESTS)


def _ensure_library(family):
	"""The DAT with the code that lists the VST3 plugins, in the row of the callbacks. A package from before gets it here."""
	home = _home(family)
	dat = home.op('daw_plugins')
	if dat is None:
		callbacks = home.op('daw_callbacks')
		dat = home.create(textDAT, 'daw_plugins')
		dat.par.language = 'python'
		x, y = callbacks.nodeX + 400, callbacks.nodeY
		while any(c is not dat and c.nodeX < x + dat.nodeWidth and x < c.nodeX + c.nodeWidth
		          and c.nodeY < y + dat.nodeHeight and y < c.nodeY + c.nodeHeight for c in home.children):
			y -= 200
		dat.nodeX, dat.nodeY = x, y
		_log('created %s' % dat.path)
	return dat


def _refresh_code(family, keep):
	"""Copy changed files from examples/daw into the DATs of the package, except of the masters to keep."""
	home = _home(family)
	_ensure_library(family)
	changed = [filename for dat, filename in ((home.op('daw_callbacks'), 'family_callbacks.py'),
	                                          (_info_dat(family), 'family_info.json'),
	                                          (home.op('daw_plugins'), 'src/plugins.py'))
	           if _fill(dat, filename)]

	def refresh(network, rows):
		for row in rows:
			dat = _text_target(network, row)
			if dat is None:
				_log('WARNING %s/%s is missing: run with REBUILD = True' % (network.path, row[0]))
				continue
			if row[6] and _fill(dat, row[6]):
				changed.append(dat.path)
			if len(row) > 7:
				refresh(dat, row[7])

	for name, definition in OPERATORS.items():
		if name not in keep:
			refresh(home.op('operators/' + name), definition[4])
	_log('refreshed %s' % (', '.join(changed) if changed else 'nothing, all code is current'))


def _dev_template():
	"""Find the same development family as dev_studio.py. Never borrow another installed family."""
	matches = [d.parent() for d in op('/').findChildren(type=textDAT, name='OpFamExt')
	           if str(d.par.file.eval()).replace('\\', '/') == 'install_scripts/OpFamExt.py']
	if len(matches) == 1 and matches[0].op('TDXFamRegistry/FamManifest'):
		return matches[0]
	return None


def _family_source():
	"""Where the family code comes from, and how to call it: the development family, else the release file."""
	template = _dev_template()
	if template is not None:
		return template, 'a detached copy of %s' % template.path
	if tdu.FileInfo(FAMILY_TOX).exists:
		return None, FAMILY_TOX
	return None, None


def _refresh_dev_runtime(family):
	"""Only refresh a detached copy of this template, never a release or an edited DAT."""
	made_from = _part(family, 'operators').fetch(SOURCE, None, search=False)
	if made_from is None:      # made before this script took notes: the release file was used when it was there
		made_from = 'release' if tdu.FileInfo(FAMILY_TOX).exists else 'template'
	if made_from != 'template' or family.par.externaltox.eval():
		return
	source = _dev_template()
	registry = family.op('TDXFamRegistry')
	if not source or not registry:
		return
	template = source.op('TDXFamRegistry')
	if registry.par.Version.eval() != template.par.Version.eval():
		return
	def digest(text):
		return hashlib.sha256(text.replace('\r', '').encode('utf-8')).hexdigest()

	for path in ('installer', 'TDXFamRegistry/GlobalUIInjector'):
		dat = family.op(path)
		if not dat or dat.par.file.eval() or not source.op(path):
			continue
		key = 'daw_' + dat.name + '_digest'
		previous = dat.fetch(key, None, search=False)
		wanted = source.op(path).text
		current, target = digest(dat.text), digest(wanted)
		if current != target:
			if previous != current:
				_log('kept the existing ' + dat.path)
				continue
			dat.text = wanted
			_log('refreshed ' + dat.path)
		if previous != target:
			dat.store(key, target)
	for asset in template.vfs:
		if asset.name in ('FNS_MainMenuRegistry.tox', 'FNS_MainMenuRegistry_LICENSE.txt') and not any(
				f.name == asset.name for f in registry.vfs):
			registry.vfs.addByteArray(asset.byteArray, asset.name)


def _detached_copy(holder, source):
	"""Make a self-contained demo in memory, without running a release or writing a .tox."""
	family = holder.copy(source, name=NAME)
	for docked in list(family.docked):      # the template's callbacks DAT comes along; the demo has its own
		docked.destroy()
	registry = family.op('TDXFamRegistry')
	for child in [family] + family.findChildren():
		if 'pi_suspect' in child.tags:
			child.tags.remove('pi_suspect')
		if child.isDAT and hasattr(child.par, 'syncfile') and child.par.file.eval():
			child.par.syncfile = 0
			child.par.loadonstart = 0
			child.par.file = ''
	# Clear both the family and the nested registry's development links and overrides.
	for comp in (family, registry):
		comp.par.enableexternaltox = 0
		comp.par.externaltox = ''
		for par in comp.op('internal_pars').customPars:
			par.val = 0
		for page in comp.customPages:
			if page.name == 'Version Ctrl':
				page.destroy()
				break
		if comp.op('pre_release'):
			comp.op('pre_release').destroy()
	family.par.Targetop = ''
	family.par.Targetcomp = ''
	family.par.Targettype = ''
	family.par.Famuicomp.expr = 'me'
	if family.par['Packagecomp'] is not None:
		family.par.Packagecomp = ''
	family.par.Devmode = 0
	registry.op('UPDATER').par.Enabled = 0
	return family


def _remove_family(family):
	"""Take a family out of the registry before it goes, so the next one can register under its name.
	Its package goes with it."""
	registry = getattr(op, 'FAMREGISTRY', None)
	if registry is not None and registry.RegisteredFams.get('DAW') == family:
		registry.UnregisterFamily(family)
	_home(family).destroy()


def _create_family(source, old=None):
	"""Set the package up where nothing cooks, so the family registers once and under its own name.
	It takes the place of old, which stays if the new one cannot be built."""
	home = opex(PARENT)
	x = (int(max([c.nodeX + c.nodeWidth for c in home.children], default=0)) // 200 + 2) * 200
	spot = (_home(old).nodeX, _home(old).nodeY) if old else (x, 0)
	holder = home.create(baseCOMP, 'daw_holder')
	holder.allowCooking = False
	holder.nodeX, holder.nodeY = x, -400
	try:
		package = holder.create(baseCOMP, PACKAGE)
		family = _detached_copy(package, source) if source else package.loadTox(FAMILY_TOX)
		family.name = NAME
		family.nodeX, family.nodeY = 0, 0
		_prepare_family(family)
		_part(family, 'operators').store(SOURCE, 'template' if source else 'release')
		if old:
			_remove_family(old)
		placed = home.copy(package, name=PACKAGE)
		placed.nodeX, placed.nodeY = spot
		family = placed.op(NAME)
		for name, target in (('Opcomp', 'operators'), ('Callbackdat', 'daw_callbacks')):
			if family.par[name].eval() != placed.op(target):
				_log('WARNING %s of %s does not find %s/%s' % (name, family.path, placed.path, target))
		return family
	finally:
		holder.destroy()


def _link_package(family):
	"""Tell the family which COMP is its package, so the studio finds all of it."""
	par = family.par['Packagecomp']
	if par is None:
		_log('this TDXFam_create has no Package COMP parameter: the studio finds the package by the masters beside the family')
	else:
		par.val = '..'


def _attach_info(family):
	"""Move family_info, the settings and the tables into TDXFam_Info beside the family, as its Create Info COMP does."""
	config = family.op('src/config_system')
	if family.par['Infocomp'] is None or config is None or not hasattr(config.module, 'create_info_comp'):
		_log('this TDXFam_create has no Info COMP: the settings stay inside %s' % NAME)
		return
	config.module.create_info_comp(family, (400, 0))


def _prepare_family(family):
	"""Fill the package around a new family, in the places that New Family of the studio uses."""
	package = family.parent()
	callbacks = package.create(textDAT, 'daw_callbacks')
	callbacks.par.language = 'python'
	callbacks.text = _read('family_callbacks.py')
	callbacks.nodeX, callbacks.nodeY = 0, -200
	masters = package.create(baseCOMP, 'operators')
	masters.nodeX, masters.nodeY = 200, 0
	masters.allowCooking = False
	info = family.op('family_info')
	if info is None:
		info = family.create(textDAT, 'family_info')
		info.nodeX, info.nodeY = 0, (min(c.nodeY for c in family.children) // 200 - 2) * 200
	info.text = _read('family_info.json')
	for name, value in FAMILY_PARS.items():
		_set(family, name, value)
	_link_package(family)
	_attach_info(family)
	_build_masters(family)
	_ensure_library(family).text = _read('src/plugins.py')
	_frame_package(family)


def _place_info(family):
	"""Without an Info COMP the family shows its own DATs. Separate the two that the template has on top of
	each other, and keep any other arrangement."""
	info, data = family.op('family_info'), family.op('vc_data')
	if (info is None or data is None or not info.expose
			or abs(info.nodeX - data.nodeX) >= info.nodeWidth or abs(info.nodeY - data.nodeY) >= info.nodeHeight):
		return
	x, y = info.nodeX, info.nodeY
	while any(c is not info and c.nodeX < x + info.nodeWidth and x < c.nodeX + c.nodeWidth
	          and c.nodeY < y + info.nodeHeight and y < c.nodeY + c.nodeHeight for c in family.children):
		x += 200
	info.nodeX, info.nodeY = x, y


def _save_metronome(family):
	if not app.build.startswith(RELEASE_BUILD):
		_log('skipped the metronome: TD %s must not save a .tox for TD 2023' % app.build)
		return
	if tdu.FileInfo(METRONOME + '.tox').exists and not REBUILD:
		return
	holder = family.create(baseCOMP, 'metronome_holder')
	holder.allowCooking = False
	with open(METRONOME + '.json', encoding='utf-8') as f:
		comp = _build_operator(holder, family, 'metronome', METRONOME_OPERATOR, json.load(f))
	comp.save(METRONOME + '.tox')
	holder.destroy()
	family.onParOpfolder()      # reads the folder again
	_log('saved %s.tox' % METRONOME)


def _finish(family, changed):
	"""After the family has registered: import the config and deploy the manifests."""
	_store_digests(family, changed)
	for name in ('operators', 'attachables'):
		# What is made inside a COMP that does not cook still cooks, until the flag is set again.
		# Seen in TD 2025.33070: the audio output of a new engine master ran every frame
		_part(family, name).allowCooking = True
		_part(family, name).allowCooking = False
	_log('config: %s' % (family.ImportConfig(FOLDER + '/family_config.json'),))
	_save_metronome(family)
	family.par.Ensuremanifests.pulse()
	_refresh_help()
	_log('ready: %s' % family.path)


def _refresh_help():
	"""OP Create finds the help of an entry by its label, and keeps a copy that a new label would miss."""
	registry = getattr(op, 'FAMREGISTRY', None)
	extension = getattr(registry.ext, 'OpFamRegistryExt', None) if registry is not None else None
	if hasattr(extension, 'rebuildSummaries'):
		extension.rebuildSummaries()


def _is_daw(family):
	"""Whether a COMP is the family that this script made, in a package or from before it."""
	return (family is not None and family.par['Family'] is not None and family.par.Family.eval() == 'DAW'
	        and _part(family, 'operators') is not None and _part(family, 'daw_callbacks') is not None)


def migrate():
	home = opex(PARENT)
	package = home.op(PACKAGE)
	if package is not None and not _is_daw(package.op(NAME)):
		_log('STOP: %s is occupied by a different component' % package.path)
		return
	family = package.op(NAME) if package is not None else home.op(NAME)
	if not _is_daw(family):
		family = None      # another component with that name. The package does not need its place
	standalone = family is not None and package is None
	registry = getattr(op, 'FAMREGISTRY', None)
	owner = registry.RegisteredFams.get('DAW') if registry is not None else None
	if owner is not None and owner != family:
		_log('STOP: the family DAW is already registered by %s' % owner.path)
		return
	target = home.path.rstrip('/') + '/' + PACKAGE
	if standalone:
		_log('%s is from before the package: %s takes its place' % (family.path, target))
	fresh = family is None or FRESH_FAMILY or standalone
	source = None
	if fresh:
		source, origin = _family_source()
		if origin is None:
			_log('STOP: no unique development family was found in this project and %s is missing' % FAMILY_TOX)
			return
		_log('using %s' % origin)
	changed = _changed_masters(family) if family else []
	if family and fresh:
		lost = changed + _added_masters(family)
		if lost:
			_log('STOP: a new family would lose what was changed or added in this project: %s. '
			     'OVERWRITE drops them' % ', '.join(lost))
			return
	elif changed:
		_log('kept, because changed in this project: %s. OVERWRITE builds them again' % ', '.join(changed))
	if DRY_RUN:
		_log('DRY RUN: would %s %s with %s' % ('refresh' if not fresh else 'replace' if family else 'create', target,
		                                       ', '.join(name for name in OPERATORS if name not in changed)))
		return
	if fresh:
		_log('%s %s' % ('replacing' if family else 'creating', target))
		family = _create_family(source, family)
	else:
		_log('%s exists' % family.path)
		for name in OPERATORS if REBUILD else OVERWRITE:
			master = _part(family, 'operators/' + name)
			if master is not None and name not in changed:
				master.destroy()
		for name in ATTACHABLES if REBUILD else ():
			comp = _part(family, 'attachables/' + name)
			if comp is not None:
				comp.destroy()
		_build_masters(family)
		_refresh_code(family, changed)
		_frame_package(family)
	_place_info(family)
	_refresh_dev_runtime(family)
	run(_finish, family, changed, delayFrames=30)


migrate()
_log('done')
