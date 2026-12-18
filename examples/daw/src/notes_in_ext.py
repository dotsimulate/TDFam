"""Live notes from a MIDI device, the computer keyboard and Play Note."""
import re

KEYS = 'awsedftgyhujk'      # one octave from C, laid out like a piano
MIDI_NOTE = re.compile(r'ch\d+n(\d+)$')


class NotesInExt:

	channelNames = ['n%d' % note for note in range(128)]

	def __init__(self, ownerComp: COMP) -> None:
		self.ownerComp = ownerComp
		self.Auditioned = tdu.Dependency(-1)

	def cookNotes(self, notes) -> list:
		comp = self.ownerComp
		if comp.par.Midi.eval():
			for channel in comp.op('midiin_device').chans():
				match = MIDI_NOTE.match(channel.name)
				if match and int(match.group(1)) < 128:
					number = int(match.group(1))
					notes[number] = max(notes[number], channel.eval())
		velocity = comp.par.Velocity.eval()
		if comp.par.Keys.eval():
			root = 12 * (comp.par.Octave.eval() + 1)
			for channel in comp.op('keyboardin_keys').chans():
				step = KEYS.find(channel.name[-1])
				if channel.eval() and step >= 0 and root + step < 128:
					notes[root + step] = velocity
		if self.Auditioned.val >= 0:
			notes[self.Auditioned.val] = velocity
		return notes

	def Audition(self, note: int = None, seconds: float = 0.4) -> None:
		"""Play one note without a keyboard. The default is the C of the Octave parameter."""
		self.Auditioned.val = 12 * (self.ownerComp.par.Octave.eval() + 1) if note is None else int(note)
		run('args[0].endAudition(args[1])', self, self.Auditioned.val, delayMilliSeconds=int(seconds * 1000))

	def endAudition(self, note: int) -> None:
		if self.Auditioned.peekVal == note:
			self.Auditioned.val = -1

	def _onPlaynotePulse(self, par) -> None:
		self.Audition()
