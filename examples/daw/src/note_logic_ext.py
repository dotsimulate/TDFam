"""Decides which notes pass, and moves them: transpose, scale, chance, loop count, and another operator.

Each note is judged once, when it starts, so a note is never cut in the middle.
"""
import random
import numpy as np

SCALES = {
	'chromatic': range(12),
	'major': (0, 2, 4, 5, 7, 9, 11),
	'minor': (0, 2, 3, 5, 7, 8, 10),
	'pentatonic': (0, 3, 5, 7, 10),
}
SILENCE = 0.001


class NoteLogicExt:

	channelNames = ['n%d' % note for note in range(128)]

	def __init__(self, ownerComp: COMP) -> None:
		self.ownerComp = ownerComp
		self.before = np.zeros(128, dtype=bool)
		self.passing = np.zeros(128, dtype=bool)

	def isOpen(self) -> bool:
		"""True when the loop count and the followed operator let notes through."""
		comp = self.ownerComp
		engine = comp.par.Engine.eval()
		every = comp.par.Every.eval()
		clock = engine.op('clock') if engine is not None else None      # None while the engine is a stub
		if clock is not None and every > 1 and int(clock['pass'].eval()) % every:
			return False
		rule = comp.par.Rule.eval()
		followed = comp.par.Follow.eval()
		view = followed.op('view') if followed is not None else None
		if rule == 'always' or view is None or not view.numChans:
			return True
		sounding = float(np.max(view.numpyArray())) > SILENCE
		return sounding == (rule == 'whileplaying')

	def moved(self, note: int) -> int:
		"""The note after Transpose, moved down to the nearest step of the scale."""
		comp = self.ownerComp
		note += comp.par.Transpose.eval()
		steps = SCALES[comp.par.Scale.eval()]
		while (note - comp.par.Root.menuIndex) % 12 not in steps:
			note -= 1
		return note

	def monitoredNote(self):
		"""The note that is played with the mouse in the clip before this, as it leaves here, or None."""
		note = self._monitoredInput()
		return self.moved(note) if note is not None else None

	def _monitoredInput(self):
		wires = self.ownerComp.inputConnectors[0].connections
		source = getattr(wires[0].owner.ext, 'DawOp', None) if wires and wires[0].owner.isCOMP else None
		return source.monitoredNote() if hasattr(source, 'monitoredNote') else None

	def cookNotes(self, velocity) -> list:
		notes = np.zeros(128)
		on = velocity > 0
		is_open = self.isOpen()
		chance = self.ownerComp.par.Chance.eval()
		for note in np.flatnonzero(on & ~self.before):
			self.passing[note] = is_open and random.random() < chance
		self.before = on
		passing = self.passing.copy()
		monitored = self._monitoredInput()
		if monitored is not None:
			passing[monitored] = True       # what you click is heard, whatever the rules say
		for note in np.flatnonzero(on & passing):
			target = self.moved(int(note))
			if 0 <= target < 128:
				notes[target] = max(notes[target], velocity[note])
		return notes
