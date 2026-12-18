"""Panel Execute DAT on the name of a strip: a click opens the parameters of the operator."""


def onOffToOn(panelValue) -> None:
	target = parent.Engine.ext.DawOp.stripTarget(parent.Strip.digits)
	if target is not None:
		target.openParameters()
