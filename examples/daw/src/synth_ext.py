"""Turns 128 note channels into 8 voices: pitch in octaves from middle C, gate, and velocity."""
import numpy as np

VOICES = 8


class SynthExt:

	channelNames = ['%s%d' % (kind, voice + 1) for kind in ('pitch', 'gate', 'velocity') for voice in range(VOICES)]

	def __init__(self, ownerComp: COMP) -> None:
		self.ownerComp = ownerComp
		self.playing = [None] * VOICES      # the note each voice holds
		self.pitch = np.zeros(VOICES, dtype=np.float32)
		self.velocity = np.zeros(VOICES, dtype=np.float32)
		self.next = 0

	def cookNotes(self, velocity) -> list:
		sounding = set(int(note) for note in np.flatnonzero(velocity > 0))
		self.playing = [note if note in sounding else None for note in self.playing]
		for note in sorted(sounding.difference(self.playing)):
			# Next free voice in turn, so the release of the last note can ring out
			free = [v % VOICES for v in range(self.next, self.next + VOICES) if self.playing[v % VOICES] is None]
			if not free:
				break
			voice = free[0]
			self.playing[voice] = note
			self.pitch[voice] = (note - 60) / 12
			self.velocity[voice] = velocity[note]
			self.next = voice + 1
		gates = np.array([note is not None for note in self.playing], dtype=np.float32)
		return np.concatenate([self.pitch, gates, self.velocity])
