"""One track: records its input to a file, and plays the take in time with the loop.

The position in the take is an expression that reads the clock, so nothing here has to start it.
"""
import os
import time


class TrackExt:

	def __init__(self, ownerComp: COMP) -> None:
		self.ownerComp = ownerComp
		# Named before the recording starts, so the first sample of the loop is in the file
		self.NextTake = tdu.Dependency(self._nameTake())

	def onInitTD(self) -> None:
		# Later, because placing and updating set the flags of a new copy again
		run('args[0].hideEmptyTake() if args[0].ownerComp.valid else None', self, delayFrames=3)

	def hideEmptyTake(self) -> None:
		self._onTakeValueChange(self.ownerComp.par.Take, None)

	def Record(self) -> None:
		"""Arm the track and start a recording."""
		engine = self.ownerComp.par.Engine.eval()
		if engine is None:
			ui.status = 'DAW: %s has no engine, so there is no clock to record with' % self.ownerComp.name
			return
		self.ownerComp.par.Arm = True
		# After the take has its name. Not in frames: those stand still while the timeline is paused
		run('args[0].Record()', engine, delayMilliSeconds=50)

	def _onRecordPulse(self, par) -> None:
		self.Record()

	def _nameTake(self) -> str:
		return '%s_%s.wav' % (self.ownerComp.name, time.strftime('%Y%m%d_%H%M%S'))

	def takePath(self) -> str:
		return '%s/%s' % (self.ownerComp.par.Folder.eval(), self.NextTake.val)

	def takeText(self) -> str:
		"""The length of the take, for example "2 bars, 4.0 s"."""
		info = self.ownerComp.op('info_take')
		if not self.ownerComp.par.Take.eval() or info['sample_rate'] is None or not info['sample_rate']:
			return 'No take'
		seconds = info['file_length'].eval() / info['sample_rate'].eval()
		engine = self.ownerComp.par.Engine.eval()
		return engine.ext.DawOp.lengthText(seconds) if engine is not None and engine.op('clock') else '%.1f s' % seconds

	def clockChanged(self, name: str, val: float, prev: float) -> None:
		if name == 'recording' and not val:
			self._finishTake()

	def _onTakeValueChange(self, par, prev) -> None:
		# An Audio File In without a file shows a warning
		self.ownerComp.op('audiofilein_take').bypass = not par.eval()

	def _onArmValueChange(self, par, prev) -> None:
		if par.eval():
			folder = os.path.join(project.folder, self.ownerComp.par.Folder.eval())
			os.makedirs(folder, exist_ok=True)
			self.NextTake.val = self._nameTake()

	def _finishTake(self) -> None:
		if self.ownerComp.par.Arm.eval():
			# Later, when the file is closed
			run('args[0].useTake(args[1])', self, self.takePath(), delayFrames=5)

	def useTake(self, path: str) -> None:
		if not os.path.isfile(os.path.join(project.folder, path)):
			debug('DAW: no take was written to %s' % path)
			return
		self.ownerComp.par.Take = path
		self.ownerComp.par.Source = 'take'
		self.ownerComp.par.Arm = False
