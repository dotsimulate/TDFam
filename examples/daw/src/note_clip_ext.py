"""A looping clip of notes. The table `notes` is the clip: start and length in beats, note, velocity.

The input passes through, so a clip can sit between a keyboard and a synth. While the engine records
and Arm is on, played notes are added to the table.

The panel of the clip is a piano roll that edits the same table.
"""
GAP = 0.06      # beats taken off the end of a note, so a repeated note starts again
KEYS = 0.06     # part of the roll with the keyboard, the same as in note_clip_roll.frag
ROWS = 36       # notes in view, the same as in note_clip_roll.frag
HEARD = 0.3     # seconds a monitored note sounds at least, so a short click can be heard
EDGE = 0.012    # part of the roll at the end of a note that changes its length
NAMES = ('C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B')


class NoteClipExt:

	channelNames = ['n%d' % note for note in range(128)]

	def __init__(self, ownerComp: COMP) -> None:
		self.ownerComp = ownerComp
		self.held = {}      # note: (start beat, velocity) of the notes being recorded
		self.Lowest = tdu.Dependency(None)      # the note at the bottom of the roll, None follows the notes
		self.Preview = tdu.Dependency(None)     # the note that sounds while the mouse is down
		self.heard = None       # the Preview of the last cook
		self.pressed = 0        # time of the last press
		self.recording = False
		self.drag = None    # {'row', 'mode', 'beat', 'note'} while a note is edited
		self.lastLength = 0.5

	def _clock(self):
		engine = self.ownerComp.par.Engine.eval()
		return engine.op('clock') if engine is not None else None

	def cookNotes(self, notes) -> list:
		comp = self.ownerComp
		clock = self._clock()
		self._disarmAfterRecording(clock is not None and bool(clock['recording']))
		if clock is not None and clock['playing'] and not comp.par.Mute.eval():
			length = comp.par.Length.eval()
			position = clock['beat'].eval() % length
			for start, duration, note, velocity in self.Notes():
				if (position - start) % length < max(duration - GAP, 0.1):
					notes[note] = max(notes[note], velocity)
		preview = self.Preview.val
		if preview is not None:
			# A note that sounds already is off for one frame, so it starts again
			again = preview != self.heard and notes[preview] > 0
			notes[preview] = 0 if again else max(notes[preview], 0.8)
		self.heard = preview
		return notes

	def monitoredNote(self):
		"""The note that is played with the mouse, or None. A Note Logic lets it pass."""
		return self.Preview.val

	def _disarmAfterRecording(self, recording: bool) -> None:
		if self.recording and not recording:
			run('args[0].disarm()', self, delayFrames=1)
		self.recording = recording

	def disarm(self) -> None:
		if self.ownerComp.valid:
			self.ownerComp.par.Arm = False

	def Notes(self) -> list:
		"""The clip as a list of (start, length, note, velocity)."""
		notes = []
		for row in self.ownerComp.op('notes').rows()[1:]:
			try:
				notes.append((float(row[0].val), float(row[1].val),
				              int(tdu.clamp(int(row[2].val), 0, 127)), float(row[3].val)))
			except ValueError:
				continue      # a row that is still being typed
		return notes

	def AddNote(self, start: float, length: float, note: int, velocity: float = 0.8) -> None:
		self.ownerComp.op('notes').appendRow([round(start, 3), round(length, 3), int(note), round(velocity, 3)])

	def Clear(self) -> None:
		self.ownerComp.op('notes').setSize(1, 4)

	def noteOn(self, note: int, velocity: float) -> None:
		clock = self._clock()
		if clock is not None and clock['recording'] and self.ownerComp.par.Arm.eval():
			self.held[note] = (clock['beat'].eval(), velocity)

	def noteOff(self, note: int) -> None:
		if note not in self.held or self._clock() is None:
			return
		start, velocity = self.held.pop(note)
		clip = self.ownerComp.par.Length.eval()
		length = max((self._clock()['beat'].eval() - start) % self._clock()['loop'].eval(), 0.1)
		grid = float(self.ownerComp.par.Quantize.eval())
		if grid:
			start = round(start / grid) * grid
			length = max(round(length / grid) * grid, grid)
		self.AddNote(start % clip, min(length, clip), note, velocity)

	def _onClearPulse(self, par) -> None:
		self.Clear()

	# Recording, from the clip itself

	def Record(self) -> None:
		"""Arm the clip and start a recording."""
		engine = self.ownerComp.par.Engine.eval()
		if engine is None:
			ui.status = 'DAW: %s has no engine, so there is no clock to record with' % self.ownerComp.name
			return
		self.ownerComp.par.Arm = True
		# Not in frames: those stand still while the timeline is paused
		run('args[0].Record()', engine, delayMilliSeconds=50)

	def _onRecordPulse(self, par) -> None:
		self.Record()

	# The piano roll. Points are 0 to 1 from the bottom left.

	def OpenEditor(self) -> None:
		self.Lowest.val = None
		self.ownerComp.op('window').par.winopen.pulse()

	def _onEditPulse(self, par) -> None:
		self.OpenEditor()

	def _length(self) -> int:
		return self.ownerComp.par.Length.eval()

	def _grid(self) -> float:
		return float(self.ownerComp.par.Quantize.eval())

	def _snap(self, beat: float) -> float:
		grid = self._grid()
		return round(beat / grid) * grid if grid else beat

	def _beatAndNote(self, u: float, v: float) -> tuple:
		beat = (u - KEYS) / (1 - KEYS) * self._length()
		return beat, int(tdu.clamp(self.lowestNote() + v * ROWS // 1, 0, 127))

	def lowestNote(self) -> int:
		if self.Lowest.val is not None:
			return self.Lowest.val
		pitches = [note[2] for note in self.Notes()] or [60]
		return int(tdu.clamp((min(pitches) + max(pitches) + 1 - ROWS) // 2, 0, 128 - ROWS))

	def _rowAt(self, beat: float, note: int):
		"""The table row of the note at a point, the newest first, or None."""
		table = self.ownerComp.op('notes')
		for row in range(table.numRows - 1, 0, -1):
			try:
				start, length, pitch = (float(table[row, column].val) for column in range(3))
			except ValueError:
				continue
			if int(pitch) == note and (beat - start) % self._length() < length:
				return row
		return None

	def rollSamples(self) -> list:
		"""What the roll draws, see note_clip_roll.py."""
		clock = self._clock()
		position = clock['beat'].eval() % self._length() if clock is not None else -1
		return [(self._length(), self.lowestNote(), position, self._grid())] + self.Notes()

	def rollText(self, u: float, v: float, inside: bool) -> str:
		"""The line above the roll."""
		if not inside:
			return '%s     click: add     drag: move     end: length     right-click: delete     wheel: scroll / velocity' % (
				self.ownerComp.name)
		beat, note = self._beatAndNote(u, v)
		text = '%s%d  (%d)' % (NAMES[note % 12], note // 12 - 1, note)
		if u < KEYS:
			return text
		text += '     beat %.2f' % (beat + 1)
		row = self._rowAt(beat, note)
		if row is not None:
			table = self.ownerComp.op('notes')
			text += '     length %s     velocity %s' % (table[row, 1].val, table[row, 3].val)
		return text

	def pressRoll(self, u: float, v: float) -> None:
		beat, note = self._beatAndNote(u, v)
		self.Lowest.val = self.lowestNote()      # an edit does not move the view
		self.pressed = absTime.seconds
		self._monitor(note)
		if u < KEYS:
			return      # a key only plays
		table = self.ownerComp.op('notes')
		row = self._rowAt(beat, note)
		if row is None:
			grid = self._grid()
			start = beat // grid * grid if grid else beat
			self.AddNote(start, min(max(self.lastLength, grid), self._length()), note)
			self.drag = {'row': table.numRows - 1, 'mode': 'move', 'beat': beat - start, 'note': note}
			return
		start, length = float(table[row, 0].val), float(table[row, 1].val)
		inside = (beat - start) % self._length()
		# The end of a short note keeps at least half of it for moving
		edge = min(EDGE / (1 - KEYS) * self._length(), length / 2)
		mode = 'length' if length - inside < edge else 'move'
		self.drag = {'row': row, 'mode': mode, 'beat': inside, 'note': note}

	def dragRoll(self, u: float, v: float) -> None:
		table = self.ownerComp.op('notes')
		if self.drag is None or self.drag['row'] >= table.numRows:
			return
		beat, note = self._beatAndNote(tdu.clamp(u, KEYS, 1), tdu.clamp(v, 0, 0.999))
		row = self.drag['row']
		if self.drag['mode'] == 'length':
			length = beat - float(table[row, 0].val)
			length = self._snap(length)
			self.lastLength = round(tdu.clamp(length, self._grid() or 0.1, self._length()), 3)
			self._write(row, 1, self.lastLength)
			return
		start = self._snap(beat - self.drag['beat'])
		self._write(row, 0, round(tdu.clamp(start, 0, self._length() - (self._grid() or 0.1)), 3))
		self._write(row, 2, note)
		self._monitor(note)

	def releaseRoll(self) -> None:
		self.drag = None
		left = self.pressed + HEARD - absTime.seconds
		run('args[0].endMonitor(args[1])', self, self.pressed, delayMilliSeconds=max(0, int(left * 1000)))

	def _monitor(self, note: int) -> None:
		if self.ownerComp.par.Monitor.eval() and self.Preview.peekVal != note:
			self.Preview.val = note

	def endMonitor(self, pressed: float) -> None:
		if pressed == self.pressed:     # not when the mouse was pressed again since
			self.Preview.val = None

	def toggleMonitor(self) -> None:
		self.ownerComp.par.Monitor = not self.ownerComp.par.Monitor.eval()

	def _onMonitorValueChange(self, par, prev) -> None:
		if not par.eval():
			self.Preview.val = None

	def deleteAt(self, u: float, v: float) -> None:
		row = self._rowAt(*self._beatAndNote(u, v)) if u >= KEYS else None
		if row is not None and self.drag is None:
			self.ownerComp.op('notes').deleteRow(row)

	def wheelRoll(self, u: float, v: float, amount: float) -> None:
		"""Over a note the wheel sets its velocity, elsewhere it scrolls."""
		if not amount or self.drag is not None:
			return
		step = 1 if amount > 0 else -1
		row = self._rowAt(*self._beatAndNote(u, v)) if u >= KEYS else None
		if row is None:
			self.Lowest.val = int(tdu.clamp(self.lowestNote() + 2 * step, 0, 128 - ROWS))
		else:
			velocity = float(self.ownerComp.op('notes')[row, 3].val)
			self._write(row, 3, round(tdu.clamp(velocity + 0.05 * step, 0.05, 1), 3))

	def _write(self, row: int, column: int, value) -> None:
		cell = self.ownerComp.op('notes')[row, column]
		if cell.val != str(value):
			cell.val = value
