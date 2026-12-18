"""Panel Execute DAT of the piano roll: the mouse becomes calls on the extension."""


def _point() -> tuple:
	values = parent().op('roll').panel
	return values.u.val, values.v.val


def onOffToOn(panelValue) -> None:
	clip = parent().ext.DawOp
	if panelValue.owner.name == 'monitor':
		if panelValue.name == 'lselect':
			clip.toggleMonitor()
	elif panelValue.name == 'lselect':
		clip.pressRoll(*_point())
	elif panelValue.name == 'rselect':
		clip.deleteAt(*_point())


def onOnToOff(panelValue) -> None:
	if panelValue.name == 'lselect' and panelValue.owner.name == 'roll':
		parent().ext.DawOp.releaseRoll()


def onValueChange(panelValue, prev) -> None:
	if panelValue.owner.name != 'roll':
		return
	clip = parent().ext.DawOp
	if panelValue.name == 'wheel':
		values = parent().op('roll').panel
		clip.wheelRoll(values.rollu.val, values.rollv.val, panelValue.val)      # goes back to 0 by itself
	elif panelValue.name in ('u', 'v') and parent().op('roll').panel.lselect:
		clip.dragRoll(*_point())
