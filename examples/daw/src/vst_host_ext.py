"""Hosts a VST3 instrument and plays the incoming notes on it."""


class VstHostExt:

	def __init__(self, ownerComp: COMP) -> None:
		self.ownerComp = ownerComp

	def _vst(self):
		return self.ownerComp.op('plugin/audiovst')

	def noteOn(self, note: int, velocity: float) -> None:
		self._vst().sendNoteOn(1, note, int(tdu.clamp(velocity, 0, 1) * 127))

	def noteOff(self, note: int) -> None:
		self._vst().sendNoteOff(1, note, 0)

	def Panic(self) -> None:
		"""Stop every note that hangs."""
		self._vst().panic()

	# The whole plugin COMP is the state: the sound set in the plugin window lives in the VST operator

	def SaveState(self) -> bytes:
		return bytes(self.ownerComp.op('plugin').saveByteArray())

	def LoadState(self, state: bytes) -> None:
		old = self.ownerComp.op('plugin')
		x, y = old.nodeX, old.nodeY
		old.destroy()
		new = self.ownerComp.loadByteArray(state)
		new.name = 'plugin'
		new.nodeX, new.nodeY = x, y
		self.ownerComp.op('math_volume').inputConnectors[0].connect(new.outputConnectors[0])

	def _onOpenPulse(self, par) -> None:
		self._vst().par.displaygui = True

	def _onPanicPulse(self, par) -> None:
		self.Panic()
