"""Execute DAT in every DAW operator: subscribes it to the engine when it appears."""


def onCreate() -> None:
	run(subscribe, delayFrames=2)


def onStart() -> None:
	run(subscribe, delayFrames=2)


def subscribe() -> None:
	comp = parent()
	# A copy waiting in the registry's staging area is not placed yet
	if comp is None or comp.path.startswith('/sys/'):
		return
	engine = comp.par.Engine.eval()      # by default an expression that finds the engine
	if engine is not None:
		engine.Subscribe(comp)
