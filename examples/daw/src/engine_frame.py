"""Execute DAT in the engine: keeps the list of clients honest, and follows the timeline."""


def onFrameStart(frame: int) -> None:
	if parent().extensionsReady:
		parent().ext.DawOp.pruneClients()
		parent().ext.DawOp.followTimeline()
