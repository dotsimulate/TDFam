"""Script CHOP callbacks: what the piano roll draws, for the shader note_clip_roll.frag.

The first sample holds the view: clip length, lowest note, position, grid. Every other sample is
one note: start, length, note, velocity.
"""


def onCook(scriptOp) -> None:
	samples = parent.Daw.ext.DawOp.rollSamples()
	scriptOp.clear()
	scriptOp.numSamples = len(samples)
	for index, name in enumerate(('start', 'length', 'note', 'velocity')):
		scriptOp.appendChan(name).vals = [sample[index] for sample in samples]
