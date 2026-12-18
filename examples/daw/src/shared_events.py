"""CHOP Execute DAT: note edges and clock changes become calls on the extension."""


def onOffToOn(channel, sampleIndex, val, prev) -> None:
	parent().ext.DawOp.noteOn(channel.index, val)


def onOnToOff(channel, sampleIndex, val, prev) -> None:
	parent().ext.DawOp.noteOff(channel.index)


def onValueChange(channel, sampleIndex, val, prev) -> None:
	parent().ext.DawOp.clockChanged(channel.name, val, prev)
