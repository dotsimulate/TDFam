"""Replicator callbacks of the strips and their controls: the master stays hidden, its copies are shown."""


def onReplicate(comp, allOps, newOps, template, master) -> None:
	for new in newOps:
		new.par.display = True
		new.par.alignorder = new.digits
