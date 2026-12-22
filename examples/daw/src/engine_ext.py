"""The engine: transport clock, master mix and the UI that operators subscribe to.

A client is any COMP with an `Engine` parameter and a "daw" block in its FamManifest OpInfo:

	"daw": {"role": "track", "strip": ["Volume", "Pan", "Mute"]}

role   track operators are mixed into the master, unless their `Master` parameter is off. Every
       other role is only a label.
strip  parameter names the engine draws as controls, also as patterns like "Fx*". A read-only
       parameter is drawn as text when it is named in full. The engine
       knows nothing else about a client, so a new operator gets a mixer strip without any UI code.

A host can also say `"attached": 1`: the number of the input that takes the sound of an operator
outside back. Every COMP between the host and that input follows in the strip, under its own name.

An optional CHOP named `view` in the client feeds the display of the strip: 128 channels are
drawn as a keyboard, 1 or 2 channels as a level meter.
"""
import json

SHORTCUT = 'DAW'
MORE = '  ...'         # marks a name that opens the parameter window
MAX_ATTACHED = 8       # operators outside a host that are followed
ROLE_ORDER = ('input', 'notes', 'logic', 'instrument', 'effect', 'track', 'output')


def dawBlock(comp) -> dict:
	"""The "daw" block from the manifest of an operator, or an empty dict."""
	info = comp.op('FamManifest/OpInfo')
	if info is None:
		return {}
	try:
		return json.loads(info.text).get('daw', {})
	except ValueError:
		debug('DAW: the OpInfo of %s is not valid JSON' % comp.path)
		return {}


def isControl(par) -> bool:
	"""True for a parameter that can be drawn as a control."""
	return not par.readOnly and (par.isNumber or par.isToggle or par.isMenu or par.isPulse)


def attachedComps(host, connector: int) -> list:
	"""The COMPs outside a host, from its send to the input that takes the sound back."""
	found, source = [], host
	while source is not None and len(found) < MAX_ATTACHED:
		if connector >= len(source.inputConnectors):
			break
		wires = source.inputConnectors[connector].connections
		source = wires[0].owner if wires else None
		if source is None or source == host:
			break
		found.append(source)
		connector = 0
	return [source for source in reversed(found) if source.isCOMP]


def stripRows(comp, block: dict) -> list:
	"""The rows of a strip: (COMP, parameter name), or (COMP, None) for the name of an attached COMP."""
	rows = []
	for name in block.get('strip', []):
		rows += [(comp, par.name) for par in comp.pars(name) if isControl(par) or (par.readOnly and par.name == name)]
	if 'attached' in block:
		for source in attachedComps(comp, block['attached']):
			rows.append((source, None))
			rows += [(source, par.name) for par in source.customPars if isControl(par)]
	return rows


def canChange(block: dict) -> bool:
	"""True if the rows can change after subscribing, so they are looked at each frame."""
	return 'attached' in block or any('*' in name for name in block.get('strip', []))


def isPlaced(comp) -> bool:
	"""False for a master in the family, which is in a COMP that does not cook, and for a copy that is still being placed."""
	if comp.path.startswith('/sys/'):
		return False
	while comp is not None:
		if not comp.allowCooking:
			return False
		comp = comp.parent()
	return True


class DawEngineExt:

	def __init__(self, ownerComp: COMP) -> None:
		self.ownerComp = ownerComp
		# [{'op': COMP, 'name': str, 'role': str, 'block': dict, 'rows': see stripRows}], read by the UI and the mix
		self.Clients = tdu.Dependency([])
		self.Hint = tdu.Dependency('')      # shown in the transport bar instead of the position
		self.Passes = tdu.Dependency(0)     # how often the timeline went round, while locked to it
		self.Focus = tdu.Dependency(None)   # the client whose strip comes first and is marked, see OpenMixer
		self.taps = []                      # times of the last calls of TapTempo
		self.lastFrame = 0
		self.recording = False              # True from the start of a recording, which is after Record turns on
		self.fitted = None                  # (Bars, Bpm) that the range of the timeline was made for
		self.transport = stripRows(ownerComp, dawBlock(ownerComp))

		# TD 2023 has no onInitTD. Wait for an update to remove the old engine.
		run('args[0].ext.DawOp.claimSingleton() if args[0].valid else None', ownerComp, delayFrames=3)

	# Only one engine

	def isLive(self) -> bool:
		"""False for the master in the family and for a copy that is still being placed."""
		return isPlaced(self.ownerComp)

	def claimSingleton(self) -> None:
		if not self.isLive():
			return
		owner = self.ownerComp
		other = getattr(op, SHORTCUT, None)
		if other is not None and other != owner:
			debug('DAW: %s already runs. %s is switched off.' % (other.path, owner.path))
			owner.color = (0.6, 0.1, 0.1)
			owner.comment = 'Only one DAW engine can run.\nDelete this one, or delete the other and turn cooking on here.'
			owner.par.Play.mode = ParMode.CONSTANT      # or it would pause the timeline
			owner.par.Play = False
			owner.allowCooking = False
			return
		owner.par.opshortcut = SHORTCUT
		owner.comment = ''
		self._bindTempo()
		if owner.par.Timeline.eval():
			self._bindPlay()
		self.AdoptClients()

	# Subscriptions

	def Subscribe(self, comp: COMP) -> bool:
		"""Give an operator a strip in the mixer, if its Engine parameter names this engine."""
		block = dawBlock(comp)
		if not block or comp == self.ownerComp or comp.par['Engine'] is None or not isPlaced(comp):
			return False
		if comp.par.Engine.eval() != self.ownerComp:
			return False
		# Compare with ==, not `is`: TouchDesigner can hand out two Python objects for one operator
		clients = [c for c in self.Clients.peekVal if c['op'] != comp]
		clients.append({'op': comp, 'name': comp.name, 'role': block.get('role', ''),
		                'block': block, 'rows': stripRows(comp, block)})
		self._publish(clients)
		return True

	def Unsubscribe(self, comp: COMP) -> None:
		"""Remove an operator from the mixer by clearing its Engine parameter."""
		comp.par.Engine = ''
		self.pruneClients()

	def AdoptClients(self) -> int:
		"""Subscribe every placed operator whose Engine parameter names this engine."""
		registry = getattr(op, 'FAMREGISTRY', None)
		if registry is None:
			return len(self.Clients.peekVal)
		# The registry knows the placed operators of the family by their manifests, masters excluded
		for comp in registry.FindOps('DAW', include_stubs=False):
			self.Subscribe(comp)
		return len(self.Clients.peekVal)

	def pruneClients(self) -> None:
		"""Each frame: drop deleted, stubbed and unsubscribed operators, follow renames and changed rows."""
		kept = []
		for client in self.Clients.peekVal:
			comp, block = client['op'], client['block']
			if comp.valid and comp.allowCooking and comp.par.Engine.eval() == self.ownerComp:
				# New dicts: the Dependency tells nobody when the new list equals the old one
				rows = stripRows(comp, block) if canChange(block) else client['rows']
				kept.append(dict(client, name=comp.name, rows=rows))
		if kept != self.Clients.peekVal:
			self._publish(kept)

	def _publish(self, clients: list) -> None:
		focus = self.Focus.peekVal
		if focus is not None and not focus.valid:
			focus = None

		def order(client):
			role = client['role']
			return (focus is None or client['op'] != focus,
			        ROLE_ORDER.index(role) if role in ROLE_ORDER else len(ROLE_ORDER), client['name'])
		self.Clients.val = sorted(clients, key=order)

	# Transport

	def Play(self) -> None:
		self.ownerComp.par.Play = True

	def Stop(self) -> None:
		"""Stop and go back to the start."""
		self.ownerComp.par.Play = False
		self.ownerComp.par.Record = False
		self._goToStart()

	def _goToStart(self) -> None:
		if self.ownerComp.par.Timeline.eval():
			time = self.ownerComp.time
			time.frame = self.lastFrame = time.rangeStart
			self.Passes.val = 0
		else:
			self.ownerComp.op('speed_count').par.resetpulse.pulse()

	def Record(self) -> None:
		"""Go to the start, play, and record one pass of the loop into everything that is armed."""
		self.ownerComp.par.Record = True

	def OpenMixer(self, focus=None) -> None:
		"""Open the mixer. With a subscribed operator as `focus`, its strip comes first and is marked."""
		self.Focus.val = focus
		self._publish(list(self.Clients.peekVal))
		self.ownerComp.op('window').par.winopen.pulse()

	def TapTempo(self) -> float:
		"""Call on each beat. From the second call on, sets the tempo to the pace of the last calls and returns it."""
		now = absTime.seconds
		if self.taps and now - self.taps[-1] > 2:
			self.taps = []
		self.taps = (self.taps + [now])[-5:]
		if len(self.taps) < 2:
			return 0.0
		bpm = round(tdu.clamp(60 * (len(self.taps) - 1) / (self.taps[-1] - self.taps[0]), 20, 300), 1)
		par = self.ownerComp.par.Bpm
		if par.mode == ParMode.BIND:
			self.ownerComp.time.par.tempo = bpm      # what Bpm is bound to
		else:
			par.val = bpm
		return bpm

	# Mutes of the tracks

	def _tracks(self) -> list:
		return [client['op'] for client in self.Clients.peekVal
		        if client['role'] == 'track' and client['op'].valid and client['op'].par['Mute'] is not None]

	def _mute(self, track, mute: bool) -> None:
		par = track.par.Mute
		if par.mode in (ParMode.CONSTANT, ParMode.BIND):      # an expression is left alone
			par.val = mute

	def MuteAll(self, mute: bool = True) -> int:
		"""Mute or unmute every track. Returns how many tracks there are."""
		tracks = self._tracks()
		for track in tracks:
			self._mute(track, mute)
		return len(tracks)

	def Solo(self, comps: list) -> bool:
		"""Mute every track that is not in `comps`. Called again with the same tracks, unmutes all.

		Returns True if the tracks are now alone, False if all play again or none of `comps` is a track.
		"""
		tracks = self._tracks()
		chosen = [track for track in tracks if track in comps]
		if not chosen:
			return False
		alone = len(chosen) < len(tracks) and all(bool(track.par.Mute.eval()) != (track in chosen) for track in tracks)
		for track in tracks:
			self._mute(track, not alone and track not in chosen)
		return not alone

	def Panic(self) -> int:
		"""Stop the notes that hang, on every subscribed operator that can. Returns how many were asked."""
		hosts = [client['op'] for client in self.Clients.peekVal
		         if client['op'].valid and callable(getattr(client['op'], 'Panic', None))]
		for host in hosts:
			host.Panic()
		return len(hosts)

	def _onStopPulse(self, par) -> None:
		self.Stop()

	def _onMixerPulse(self, par) -> None:
		self.OpenMixer()

	def isArmed(self) -> bool:
		"""True if any subscribed operator would record."""
		return any(c['op'].valid and c['op'].par['Arm'] is not None and c['op'].par.Arm.eval()
		           for c in self.Clients.peekVal)

	def _showHint(self, text: str) -> None:
		self.Hint.val = text
		run('args[0].Hint.val = ""', self, delayMilliSeconds=3000)

	def _onRecordValueChange(self, par, prev) -> None:
		if par.eval() and not self.isArmed():
			par.val = False
			self._showHint('Nothing armed')
			ui.status = 'DAW: nothing to record. Press Record on a track or a clip, or arm one first.'
		elif par.eval():
			self._goToStart()
			self.ownerComp.par.Play = True
			self.recording = True
		else:
			self.recording = False

	def _onPlayValueChange(self, par, prev) -> None:
		# TouchDesigner can report that Play went off much later, when a new recording is about to start
		if not par.eval() and self.recording:
			self.ownerComp.par.Record = False

	def clockChanged(self, name: str, val: float, prev: float) -> None:
		if name == 'pass' and val > prev and self.ownerComp.par.Record.eval():
			self.ownerComp.par.Record = False

	# The timeline of TouchDesigner. Bpm is bound to its tempo, always. The rest only while locked to it.

	def _bindTempo(self) -> None:
		"""An engine from before the bind, or one that was unbound by hand, gives its tempo to the timeline."""
		par = self.ownerComp.par.Bpm
		if par.mode == ParMode.CONSTANT:
			self.ownerComp.time.par.tempo = par.eval()
			par.bindExpr = 'me.time.par.tempo'
			par.mode = ParMode.BIND

	def _bindPlay(self) -> None:
		self.ownerComp.par.Play.bindExpr = 'me.time.par.play'
		self.ownerComp.par.Play.mode = ParMode.BIND

	def _onTimelineValueChange(self, par, prev) -> None:
		self.ownerComp.par.Record = False
		self.fitted = None
		if par.eval():
			self._bindPlay()
			self.followTimeline()
		else:
			self.ownerComp.par.Play.mode = ParMode.CONSTANT     # first, so the timeline keeps running
			self.ownerComp.par.Play = False
			self._goToStart()

	def _onBarsValueChange(self, par, prev) -> None:
		self.followTimeline()

	def _onBpmValueChange(self, par, prev) -> None:
		self.followTimeline()

	def followTimeline(self) -> None:
		"""Each frame: count the passes, and keep Bars and the range of the timeline the same.

		New Bars or a new tempo change the range. A new range changes Bars, to the nearest whole number.
		"""
		comp = self.ownerComp
		if not comp.par.Timeline.eval():
			return
		time = comp.time
		if time.frame < self.lastFrame:
			self.Passes.val += 1
		self.lastFrame = time.frame
		if self.fitted is not None and self.fitted != (comp.par.Bars.eval(), comp.par.Bpm.eval()):
			frames = max(1, round(comp.par.Bars.eval() * 240 / comp.par.Bpm.eval() * time.rate))
			last = time.par.rangestart.eval() + frames - 1
			time.par.end = max(time.par.end.eval(), last)
			time.par.rangeend = last
		bars = max(1, round(self.loopBeats() / 4))
		self.fitted = (bars, comp.par.Bpm.eval())
		if comp.par.Bars.eval() != bars:
			comp.par.Bars = bars

	# Lengths, as text for the mixer and for the parameters of the clients

	def loopBeats(self) -> float:
		comp = self.ownerComp
		if not comp.par.Timeline.eval():
			return comp.par.Bars.eval() * 4
		time = comp.time
		frames = time.par.rangeend.eval() - time.par.rangestart.eval() + 1
		return frames / time.par.rate.eval() * comp.par.Bpm.eval() / 60

	def lengthText(self, seconds: float) -> str:
		"""For example "2 bars, 4.0 s"."""
		bars = round(seconds * self.ownerComp.par.Bpm.eval() / 240, 1)
		return '%g %s, %.1f s' % (bars, 'bar' if bars == 1 else 'bars', seconds)

	def _seconds(self, beats: float) -> float:
		return beats * 60 / self.ownerComp.par.Bpm.eval()

	def isRecording(self, comp) -> bool:
		"""True if the engine records, and into `comp` if that is a client."""
		return bool(self.ownerComp.par.Record.eval()) and (comp == self.ownerComp or bool(comp.par.Arm.eval()))

	def recordText(self, comp) -> str:
		"""The length of the next recording, or how far the current one is."""
		seconds = self._seconds(self.loopBeats())
		if self.isRecording(comp):
			return '%.1f of %.1f s' % (self._seconds(self.ownerComp.op('clock')['beat'].eval()), seconds)
		return self.lengthText(seconds)

	# Master mix, read by a parameter expression

	def trackOuts(self) -> str:
		outs = []
		for client in self.Clients.val:
			comp = client['op']
			if client['role'] == 'track' and comp.valid and (comp.par['Master'] is None or comp.par.Master.eval()):
				outs.append(comp.path + '/out1')
		return ' '.join(['silence'] + outs)

	# UI, read by parameter expressions. Strip 0 is the engine itself: the transport bar.

	def stripTarget(self, strip: int):
		if strip is None:
			return None         # the hidden master of the strips
		if strip == 0:
			return self.ownerComp
		clients = self.Clients.val
		target = clients[strip - 1]['op'] if strip <= len(clients) else None
		return target if target is not None and target.valid else None

	def stripName(self, strip: int) -> str:
		clients = self.Clients.val
		return clients[strip - 1]['name'] + MORE if strip and strip <= len(clients) else ''

	def isFocused(self, strip: int) -> bool:
		"""True for the strip of the operator that the mixer was opened for."""
		focus = self.Focus.val
		return bool(strip) and focus is not None and focus.valid and self.stripTarget(strip) == focus

	def stripView(self, strip: int) -> str:
		target = self.stripTarget(strip)
		view = target.op('view') if target is not None else None
		return view.path if view is not None else ''

	def stripSize(self, strip: int) -> int:
		"""How many rows a strip has below its display."""
		return len(self._rows(strip))

	def _rows(self, strip: int) -> list:
		if self.stripTarget(strip) is None:
			return []
		return self.Clients.val[strip - 1]['rows'] if strip else self.transport

	def _row(self, strip: int, control: int) -> tuple:
		rows = self._rows(strip)
		comp, name = rows[control - 1] if control and control <= len(rows) else (None, None)
		return (comp, name) if comp is not None and comp.valid else (None, None)

	def controlPar(self, strip: int, control: int):
		comp, name = self._row(strip, control)
		return comp.par[name] if name else None

	def isHeading(self, strip: int, control: int) -> bool:
		"""True for the row with the name of an attached COMP."""
		comp, name = self._row(strip, control)
		return comp is not None and name is None

	def controlText(self, strip: int, control: int) -> str:
		if self.isHeading(strip, control):
			return self._row(strip, control)[0].name + MORE
		par = self.controlPar(strip, control)
		if par is None:
			return ''
		if par.name == 'Record':
			text = self.recordText(par.owner)
			if strip:
				return '%s  %s' % (par.label, text)
			# Less room in the transport bar
			return text if self.isRecording(par.owner) else '%s  %s' % (par.label, text.split(', ')[-1])
		if par.isPulse or par.isToggle:
			return par.label
		if par.isMenu:
			value = par.menuLabels[par.menuIndex]
		elif par.isFloat:
			value = ('%.0f' if par.normMax > 10 else '%.2f') % par.eval()
		else:
			value = par.eval()
		return '%s  %s' % (par.label, value)

	def controlFill(self, strip: int, control: int) -> float:
		"""How much of the control is filled, 0 to 1."""
		par = self.controlPar(strip, control)
		if par is not None and par.name == 'Record' and self.isRecording(par.owner):
			return tdu.clamp(self.ownerComp.op('clock')['beat'].eval() / self.loopBeats(), 0, 1)
		if par is None or par.isPulse:
			return 0
		if par.isToggle:
			return 1 if par.eval() else 0
		if par.isNumber:
			return tdu.clamp(par.normVal, 0, 1)
		return 0

	def isControlHot(self, strip: int, control: int) -> bool:
		"""True for what records, which is drawn in red."""
		par = self.controlPar(strip, control)
		return par is not None and par.name in ('Record', 'Arm')

	def pressControl(self, strip: int, control: int) -> None:
		if self.isHeading(strip, control):
			self._row(strip, control)[0].openParameters()
			return
		par = self.controlPar(strip, control)
		if par is None:
			return
		if par.isPulse:
			par.pulse()
		elif par.isToggle:
			par.val = not par.eval()
		elif par.isMenu:
			par.menuIndex = (par.menuIndex + 1) % len(par.menuNames)

	def dragControl(self, strip: int, control: int, u: float) -> None:
		par = self.controlPar(strip, control)
		if par is not None and par.isNumber and not par.isToggle:
			par.normVal = tdu.clamp(u, 0, 1)
