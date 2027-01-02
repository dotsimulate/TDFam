"""Sends parameter events to the _on<Name>ValueChange and _on<Name>Pulse methods of StudioExt."""


def _call(name, *args):
	handler = getattr(parent().ext.StudioExt, name, None)
	if handler:
		handler(*args)


def onValueChange(par, prev):
	_call('_on%sValueChange' % par.name, par, prev)


def onPulse(par):
	_call('_on%sPulse' % par.name, par)
