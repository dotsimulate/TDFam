"""Callbacks of the DAW example family. Every hook of TDXFam_create but onFilterMenu is used here.

This DAT is the Callbackdat of the family. It is beside the family in its package, the Base COMP that also
holds the masters, the settings, the list of plugins and the COMPs of the demo. See docs/callbacks-and-api.md
for the info dicts.
"""
import math
import re

ENGINE = 'engine'
TRACK = 'track'
SYNTH = 'synth'
VST_HOST = 'vst_host'
DEMO = 'demo_session'
INSTRUMENT = 'instrument'
BUILT_IN = 'Synth (built in)'
RESCAN = 'Rescan VST3 Folders'
BACK = '<  Back'
FLAT_LIST = 30         # with more plugins than this, those in a vendor folder go to a list of their own
WAIT_FRAMES = 10       # between two looks at an operator that is still on the mouse
WAIT_LOOKS = 360       # a minute at 60 fps: after that the placement counts as cancelled

lastSolo = -1          # frame of the last solo and of the last plugin menu:
lastChoice = -1        # a shortcut calls once per selected operator


def _engine():
	"""The engine of this project, or None."""
	engine = getattr(op, 'DAW', None)
	return engine if engine is not None and engine.valid else None


def _package():
	"""The Base COMP that holds this DAT, the family and what they need."""
	return me.parent()


def _family():
	"""The family COMP, by its name in the registry."""
	return op.FAMREGISTRY.RegisteredFams['DAW']


def _setting(key: str, default: str) -> str:
	"""A custom setting of the family: Settings > Menu in the studio, or family_config.json."""
	return str(_family().Config['settings'].get(key, default))


def _library():
	"""The module that knows the VST3 plugins of this computer, see src/plugins.py."""
	return _package().op('daw_plugins').module


def _is_recording() -> bool:
	engine = _engine()
	return engine is not None and bool(engine.par.Record.eval())


def _op_info(comp) -> dict:
	info = comp.op('FamManifest/OpInfo') if comp.isCOMP else None
	return info.jsonObject if info is not None else {}


def _op_type(comp) -> str:
	return _op_info(comp).get('op_type', '')


def _role(comp) -> str:
	return _op_info(comp).get('daw', {}).get('role', '')


def _placed(kind: str) -> list:
	"""The operators of one type that are in a network. Not the copy that is being placed."""
	found = op.FAMREGISTRY.FindOps('DAW', type=kind, include_stubs=False)
	return [comp for comp in found if not comp.path.startswith('/sys/')]


def _freeSlot(network, x: float, y: float, step: int = -200) -> tuple:
	"""The place on the grid nearest to (x, y) that no operator covers, looking down or, with a positive step, up."""
	x, y = round(x / 200) * 200, round(y / 200) * 200
	tiles = network.findChildren(maxDepth=1)
	while any(tile.nodeX < x + 170 and x - 40 < tile.nodeX + tile.nodeWidth
	          and tile.nodeY < y + 130 and y - 40 < tile.nodeY + tile.nodeHeight for tile in tiles):
		y += step
	return x, y


# Install

def onPreInstall(info):
	"""Nothing to prepare, but a family could check its requirements here."""
	debug('DAW: installing')


def onPostInstall(info):
	"""Operators that were placed before may have lost their engine."""
	engine = _engine()
	if engine is not None and engine.extensionsReady:
		engine.AdoptClients()


def onPreUninstall(info):
	"""Do not leave a session playing without its family."""
	engine = _engine()
	if engine is not None and engine.par.Timeline.eval():
		engine.par.Timeline = False      # stops the engine, but not the timeline
	elif engine is not None:
		engine.Stop()


def onPostUninstall(info):
	debug('DAW: uninstalled. Placed operators keep working.')


# Menu entries that act on the engine. Each returns what the status bar says.

def _togglePlay(engine) -> str:
	if engine.par.Play.eval():
		engine.Stop()
		return 'stopped'
	engine.Play()
	return 'playing'


def _record(engine) -> str:
	engine.Record()      # says itself when nothing is armed
	return 'recording one pass of the loop' if engine.ext.DawOp.isArmed() else ''


def _toggleMetronome(engine) -> str:
	engine.par.Metronome = not engine.par.Metronome.eval()
	return 'metronome on' if engine.par.Metronome.eval() else 'metronome off'


def _tapTempo(engine) -> str:
	bpm = engine.TapTempo()
	return '%g BPM' % bpm if bpm else 'tap again, on the beat'


def _muteAll(engine) -> str:
	return 'muted %d tracks' % engine.MuteAll(True)


def _unmuteAll(engine) -> str:
	return 'all %d tracks play' % engine.MuteAll(False)


def _panic(engine) -> str:
	count = engine.Panic()
	return 'stopped the notes of %d VST Host%s' % (count, '' if count == 1 else 's') if count else 'no VST Host to stop'


# {operator type: action}. These entries place nothing and keep the menu open, so it works as a small transport.
TRANSPORT = {'play_stop': _togglePlay, 'record': _record, 'metronome_toggle': _toggleMetronome, 'tap_tempo': _tapTempo,
             'mute_all': _muteAll, 'unmute_all': _unmuteAll, 'panic': _panic}


# Placing

def onPlaceOp(info):
	"""Return True to place, False to cancel and close the menu, None to act and keep the menu open."""
	name = info['lookupName']
	engine = _engine()
	if name == ENGINE and engine is not None:
		engine.OpenMixer()      # only one engine: show the one that exists
		return False
	if name in TRANSPORT:
		if engine is None:
			text = 'place an engine first'
		elif not callable(getattr(engine, 'TapTempo', None)):
			text = 'this engine is older than the family. Update it to use this entry'
		else:
			text = TRANSPORT[name](engine)
		if text:
			ui.status = 'DAW: ' + text
		return None
	if name == DEMO:
		# Later, because this placement has to end before new ones start
		run('args[0](args[1])', buildDemo, ui.panes.current.owner, delayFrames=2)
		return False
	if name == INSTRUMENT:
		# Later, when this menu has closed. The list places the choice itself
		run('args[0](args[1])', chooseInstrument, ui.panes.current, delayFrames=2)
		return False
	return True


def onPostPlaceOp(info):
	"""Finish the placement once the operator is in a network: give it an engine, and a track its name.

	From the OP Create dialog this hook runs while the operator is still on the mouse, so the rest waits.
	"""
	clone = info['clone']
	if clone.par['Engine'] is None:
		return
	engine = _engine()
	if engine is not None:
		ui.status = 'DAW: subscribed to %s' % engine.path
	kind = _op_type(clone)
	known = {comp.id for comp in _placed(kind)}
	# Not at once: a script that places an operator wires it after this hook, and a new engine needs a moment to start
	run('args[0](*args[1:])', _afterPlaced, clone, kind, known, WAIT_LOOKS, delayFrames=5)


def _afterPlaced(clone, kind: str, known: set, looks: int) -> None:
	if clone.valid and clone.path.startswith('/sys/'):
		if looks:
			run('args[0](*args[1:])', _afterPlaced, clone, kind, known, looks - 1, delayFrames=WAIT_FRAMES)
		return
	# TouchDesigner either moved the operator into the network, or left a new one there
	placed = clone if clone.valid else next((comp for comp in _placed(kind) if comp.id not in known), None)
	if placed is None:
		return      # the placement was cancelled
	_ensureEngine(placed)
	_nameTrack(placed)


def _ensureEngine(placed) -> None:
	"""The first DAW operator of a project brings its engine along, unless the setting auto_engine is 0."""
	if _engine() is not None:
		return
	if _setting('auto_engine', '1') != '1':
		ui.status = 'DAW: no engine yet. Place one and %s subscribes to it.' % placed.name
		return
	if _placed(ENGINE):
		return      # there is one, switched off or not started yet
	network = placed.parent()
	x, y = _freeSlot(network, placed.nodeX, placed.nodeY + 200, 200)
	if _family().PlaceOp(network, ENGINE, name=ENGINE, x=x, y=y) is not None:
		ui.status = 'DAW: placed an engine for %s' % placed.name


def _nameTrack(track) -> None:
	"""A new track takes the name of what plays into it: synth_bass gives track_bass."""
	if _op_type(track) != TRACK or not re.fullmatch(r'track\d*', track.name):
		return
	wires = track.inputConnectors[0].connections
	if not wires:
		return
	source = wires[0].owner
	first, _, rest = source.name.partition('_')
	kind = _op_type(source)
	# clip_bass and synth_bass give bass. A name that says nothing, like fx_chain1, is taken whole
	plain = bool(kind) and re.fullmatch(re.escape(kind) + r'\d*', source.name)
	name = 'track_' + (rest if rest and not plain and first in kind.split('_') else source.name)
	if track.parent().op(name) is None:
		track.name = name


def buildDemo(target) -> list:
	"""Place and wire a session in the network `target`, next to what is there."""
	family = _family()
	tiles = target.findChildren(maxDepth=1)
	left = (int(max([c.nodeX + c.nodeWidth for c in tiles], default=0)) // 200 + 3) * 200
	top = 0
	placed = []

	def place(kind, column, row, *sources, name=None, **pars):
		comp = family.PlaceOp(target, kind, name=name or kind, x=left + column * 200, y=top - row * 200)
		for index, source in enumerate(sources):
			comp.inputConnectors[index].connect(source.outputConnectors[0])
		for par, value in pars.items():
			comp.par[par] = value
		placed.append(comp)
		return comp

	def attach(name, host, column, row):
		"""Wire a plain COMP between the second output and the second input of a host."""
		comp = target.copy(_package().op('attachables/' + name), name=name)
		comp.nodeX, comp.nodeY = left + column * 200, top - row * 200
		comp.inputConnectors[0].connect(host.outputConnectors[1])
		host.inputConnectors[1].connect(comp.outputConnectors[0])
		placed.append(comp)

	if _engine() is None:
		place('engine', 0, 0, name='engine')
	keys = place('notes_in', 0, 1)
	lead = place('note_clip', 1, 1, keys, name='clip_lead')
	logic = place('note_logic', 2, 1, lead, Transpose=12, Scale='pentatonic', Root='a', Chance=0.8)
	synth = place('synth', 3, 1, logic, Wave='tri', Release=0.5)
	chain = place('fx_chain', 4, 1, synth)
	place('track', 5, 1, chain, name='track_lead', Volume=0.6)
	bass = place('note_clip', 1, 2, name='clip_bass')
	low = place('synth', 3, 2, bass, name='synth_bass', Wave='square', Cutoff=500.0, Release=0.15)
	place('track', 5, 2, low, name='track_bass', Volume=0.7)

	pad = place('note_clip', 1, 3, name='clip_pad')
	second = place('note_logic', 2, 3, pad, name='logic_pad', Every=2)
	plugin = place('vst_host', 3, 3, second)
	place('track', 5, 3, plugin, name='track_pad', Volume=0.5)

	arp = place('note_clip', 1, 4, name='clip_arp', Length=4)
	voice = place('synth_host', 3, 4, arp, Release=0.4)
	attach('detuned_pair', voice, 3, 5)
	effect = place('fx_host', 4, 4, voice)
	attach('ring_mod', effect, 4, 5)
	place('track', 5, 4, effect, name='track_arp', Volume=0.7)

	# Source Take: the input is recorded, but not heard, so a microphone makes no feedback
	voice_in = place('audio_in', 3, 6)
	place('track', 5, 6, voice_in, name='track_voice', Source='take')

	bass.Clear()
	for beat, note in ((0, 33), (1.5, 33), (2.5, 36), (4, 29), (5.5, 29), (6.5, 31)):
		bass.AddNote(beat, 0.75, note, 0.9)
	pad.Clear()
	for beat, chord in ((0, (57, 60, 64)), (4, (53, 57, 60))):
		for note in chord:
			pad.AddNote(beat, 3.5, note, 0.6)
	arp.Clear()
	for step, note in enumerate((69, 72, 76, 79, 76, 72, 69, 64)):
		arp.AddNote(step * 0.5, 0.25, note, 0.7)

	frame = target.copy(op.TDAnnotate.op('annotate'), name='daw_demo')
	frame.utility = True
	frame.par.Titletext = 'DAW demo session'
	frame.par.Bodytext = 'Press Play on the engine, or open its mixer with ctrl.shift.o.'
	frame.nodeX, frame.nodeY = left - 80, top - 1280
	frame.nodeWidth, frame.nodeHeight = 1320, 1600
	return placed


# The <Instrument...> entry and the shortcut on a VST Host: a list of the plugins of this computer

def _labelled(plugins: list, taken: set) -> list:
	"""(label, path) of each plugin. A name that is there twice also says its folder."""
	rows = []
	names = [plugin['name'] for plugin in plugins]
	for plugin in plugins:
		label = plugin['name']
		if names.count(label) > 1 or label in taken:
			outer = plugin['path'].split('.vst3/Contents/')[0]
			label = '%s  (%s)' % (label, outer.rsplit('/', 2)[-2])
		while label in taken:
			label += ' '
		taken.add(label)
		rows.append((label, plugin['path']))
	return rows


def _scanText(data: dict) -> str:
	return 'DAW: found %d VST3 plugins in %d folders, in %d ms%s' % (
		len(data['plugins']), len(data['folders']), data['seconds'] * 1000,
		'. Stopped early, there may be more' if data['partial'] else '')


def _pluginMenu(data: dict, builtIn: bool, group=None) -> tuple:
	"""What the menu shows: (items, the items with a line below, {item: file}, {item: vendor folder it opens}).

	Every plugin that does not say it is an effect is listed, the last chosen ones first. With many plugins,
	those in a vendor folder are in a list of their own, which is `group`.
	"""
	found = [plugin for plugin in data['plugins'] if plugin['kind'] != 'effect']
	taken = {BUILT_IN, RESCAN, BACK}
	if group is not None:
		rows = _labelled([plugin for plugin in found if plugin['group'] == group], taken)
		return [BACK] + [label for label, path in rows], [BACK], dict(rows), {}
	recent = [plugin for path in data.get('recent', []) for plugin in found if plugin['path'] == path]
	rest = [plugin for plugin in found if plugin not in recent]
	groups = sorted({plugin['group'] for plugin in rest if plugin['group']}, key=str.lower) if len(found) > FLAT_LIST else []
	opens = [('%s  >' % name, name) for name in groups]
	taken.update(label for label, name in opens)
	first = _labelled(recent, taken)
	last = _labelled([plugin for plugin in rest if not groups or not plugin['group']], taken)
	sections = [[BUILT_IN] if builtIn else [], [label for label, path in first], [label for label, name in opens],
	            [label for label, path in last], [RESCAN]]
	sections = [section for section in sections if section]
	return ([item for section in sections for item in section], [section[-1] for section in sections[:-1]],
	        dict(first + last), dict(opens))


def _openPluginMenu(done, builtIn: bool, group=None) -> None:
	"""Show the instruments in a menu at the mouse. `done(path)` gets the chosen file, or '' for the built-in synth."""
	library, extra = _library(), _setting('vst3_folders', '')
	items, lines, paths, groups = _pluginMenu(library.load(extra), builtIn, group)

	def again(group=None):
		run('args[0](*args[1:])', _openPluginMenu, done, builtIn, group, delayFrames=2)

	def picked(info):
		item = info['item']
		if item == RESCAN:
			ui.status = _scanText(library.scan(extra))
			again()
		elif item == BACK:
			again()
		elif item in groups:
			again(groups[item])
		else:
			done(paths.get(item, ''))

	op.TDResources.op('popMenu').Open(items=items, callback=picked, dividersAfterItems=lines)


def chooseInstrument(pane) -> None:
	"""List the built-in synth and the VST3 instruments, then place the one that is chosen."""
	if pane is not None and pane.type == PaneType.NETWORKEDITOR:
		_openPluginMenu(lambda path: _placeInstrument(pane, path), True)


def _placeInstrument(pane, path: str) -> None:
	"""Place a VST Host with the plugin, or the synth for no path.

	After the selected operator and wired to it, if exactly one that makes notes is selected. Else in the middle of the view.
	"""
	network = pane.owner
	sources = [comp for comp in network.selectedChildren if _role(comp) in ('notes', 'logic')]
	source = sources[0] if len(sources) == 1 else None
	if source is not None:
		x, y = math.ceil((source.nodeX + source.nodeWidth + 40) / 200) * 200, source.nodeY
	else:
		x, y = pane.x, pane.y
	x, y = _freeSlot(network, x, y)
	comp = _family().PlaceOp(network, VST_HOST if path else SYNTH, x=x, y=y)
	if comp is None:
		return
	if path:
		comp.par.Plugin = path
		_library().remember(path)
	if source is not None:
		comp.inputConnectors[0].connect(source.outputConnectors[0])
	for other in network.selectedChildren:
		other.selected = False
	comp.selected = True


# Stubs

def onPreStub(info):
	"""A stub destroys the inside of the operator, so never during a recording."""
	if _is_recording():
		debug('DAW: %s is not stubbed while the engine records' % info['comp'].path)
		return False
	return True


def onPostStub(info):
	"""The engine sees on its next frame that the operator does not cook any more."""
	debug('DAW: stubbed %s' % info['stub'].path)


def onCaptureChildrenParams(info):
	"""Leave out what is rebuilt anyway: the effect slots and the parameters of the plugin."""
	children = info['children_data']
	for path in list(children):
		if path.startswith(('fx', 'plugin')):
			del children[path]


def onCaptureExtraInfo(info):
	"""The sound of a plugin is no parameter. Take it along as bytes.

	Return the dict. Setting info['returnValue'] does nothing: what the hook returns replaces it.
	"""
	comp = info['comp']
	if _op_type(comp) == 'vst_host' and comp.op('plugin') is not None:
		return {'plugin': comp.SaveState()}
	return None


def onPreReplace(info):
	return not _is_recording()


def onPostReplace(info):
	_restorePlugin(info)


# Updates

def onPreUpdate(info):
	return not _is_recording()


def onPostUpdate(info):
	_restorePlugin(info)


def onPreserveSpecialParams(info):
	"""Point a restored operator at the engine of this project when its own is gone."""
	comp = info['newComp']
	par = comp.par['Engine']
	if par is not None and par.eval() is None and _engine() is not None:
		par.reset()      # the default is an expression that finds the engine


def _restorePlugin(info):
	state = (info.get('extraInfo') or {}).get('plugin')
	if state:
		info['newComp'].LoadState(state)


# Manifests

def onDeployManifest(info):
	"""Every operator with an Engine parameter needs a "daw" block, or the engine ignores it."""
	comp = info['comp']
	block = info['OpInfo'].get('daw')
	if comp.par['Engine'] is None:
		return
	if not block:
		debug('DAW: %s has no "daw" block in its OpInfo' % comp.path)
		return
	for name in block.get('strip', []):
		if comp.par[name] is None:
			debug('DAW: the strip of %s names the missing parameter %s' % (comp.path, name))


# Right-click menu and shortcuts

def onShowMixer(info):
	"""From a shortcut, the strip of the selected operator comes first in the mixer and is marked."""
	engine = _engine()
	if engine is None:
		ui.status = 'DAW: place an engine first'
	else:
		engine.OpenMixer(info.get('op'))


def onSolo(info):
	"""Shortcut on a track: only the selected tracks stay unmuted. Pressed again, all play."""
	global lastSolo
	engine = _engine()
	if engine is None or lastSolo == absTime.frame:
		return
	lastSolo = absTime.frame
	tracks = [comp for comp in info['op'].parent().selectedChildren if _op_type(comp) == TRACK]
	if engine.Solo(tracks):
		ui.status = 'DAW: solo %s' % ', '.join(track.name for track in tracks)
	else:
		ui.status = 'DAW: all tracks play'


def onChoosePlugin(info):
	"""Shortcut on a VST Host: choose another plugin for the selected hosts."""
	global lastChoice
	if lastChoice == absTime.frame:
		return
	lastChoice = absTime.frame
	hosts = [comp for comp in info['op'].parent().selectedChildren if _op_type(comp) == VST_HOST]

	def use(path):
		for host in hosts:
			if host.valid:
				host.par.Plugin = path
		_library().remember(path)

	_openPluginMenu(use, False)


def onRescanPlugins(info):
	ui.status = _scanText(_library().scan(_setting('vst3_folders', '')))


def onStopEngine(info):
	engine = _engine()
	if engine is not None:
		engine.Stop()


def onPlaceDemo(info):
	run('args[0](args[1])', buildDemo, ui.panes.current.owner, delayFrames=2)


def onAboutVst(info):
	ui.viewFile('https://docs.derivative.ca/Audio_VST_CHOP')
