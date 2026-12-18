"""Callbacks of the DAW example family. Every hook of TDXFam_create is used here at least once.

This DAT is the Callbackdat of the family. See docs/callbacks-and-api.md for the info dicts.
"""

ENGINE = 'engine'
PLAY_STOP = 'play_stop'
DEMO = 'demo_session'


def _engine():
	"""The engine of this project, or None."""
	engine = getattr(op, 'DAW', None)
	return engine if engine is not None and engine.valid else None


def _is_recording() -> bool:
	engine = _engine()
	return engine is not None and bool(engine.par.Record.eval())


def _op_type(comp) -> str:
	info = comp.op('FamManifest/OpInfo')
	return info.jsonObject.get('op_type', '') if info is not None else ''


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


# Placing

def onPlaceOp(info):
	"""Return True to place, False to cancel and close the menu, None to act and keep the menu open."""
	name = info['lookupName']
	engine = _engine()
	if name == ENGINE and engine is not None:
		engine.OpenMixer()      # only one engine: show the one that exists
		return False
	if name == PLAY_STOP:
		if engine is not None:
			engine.Stop() if engine.par.Play.eval() else engine.Play()
		return None
	if name == DEMO:
		# Later, because this placement has to end before new ones start
		run('args[0](args[1])', buildDemo, ui.panes.current.owner, delayFrames=2)
		return False
	return True


def onPostPlaceOp(info):
	"""Say which engine the new operator follows. Its Engine parameter finds the engine by itself."""
	par = info['clone'].par['Engine']
	if par is None:
		return
	engine = _engine()
	ui.status = ('DAW: subscribed to %s' % engine.path) if engine is not None else \
		'DAW: no engine yet. Place one and this operator subscribes to it.'


def buildDemo(target) -> list:
	"""Place and wire a session in the network `target`, next to what is there."""
	family = op.FAMREGISTRY.InstalledFams['DAW']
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
		comp = target.copy(family.op('attachables/' + name), name=name)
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
	engine = _engine()
	if engine is None:
		ui.status = 'DAW: place an engine first'
	else:
		engine.OpenMixer()


def onStopEngine(info):
	engine = _engine()
	if engine is not None:
		engine.Stop()


def onPlaceDemo(info):
	run('args[0](args[1])', buildDemo, ui.panes.current.owner, delayFrames=2)


def onAboutVst(info):
	ui.viewFile('https://docs.derivative.ca/Audio_VST_CHOP')
