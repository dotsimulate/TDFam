"""Parameter Execute DAT: hands each change to _on<Par>ValueChange / _on<Par>Pulse on the extension."""


def _call(name: str, *args) -> None:
	comp = parent()
	extension = getattr(comp.ext, 'DawOp', None) if comp.extensionsReady else None
	handler = getattr(extension, name, None)
	if handler is not None:
		handler(*args)


def onValueChange(par, prev) -> None:
	if par.name == 'Engine' and par.eval() is not None:
		par.eval().Subscribe(parent())
	_call('_on%sValueChange' % par.name, par, prev)


def onPulse(par) -> None:
	_call('_on%sPulse' % par.name, par)
