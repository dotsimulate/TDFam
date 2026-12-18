"""Script CHOP callbacks of every operator that makes notes.

Notes travel between DAW operators as 128 channels n0..n127, one per MIDI note. The value is the
velocity, 0 to 1, and 0 means the note is off. The extension gets the velocities of the input
and returns a value for each of its `channelNames`.
"""
import numpy as np


def onCook(scriptOp) -> None:
	extension = parent().ext.DawOp
	played = scriptOp.inputs[0] if scriptOp.inputs else None
	velocities = np.zeros(128)
	if played is not None and played.numChans == 128:
		velocities = played.numpyArray()[:, -1].copy()
	values = extension.cookNotes(velocities)
	scriptOp.clear()
	scriptOp.numSamples = 1
	scriptOp.rate = me.time.rate
	for name, value in zip(extension.channelNames, values):
		scriptOp.appendChan(name)[0] = value
