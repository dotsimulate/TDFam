"""Panel Execute DAT in one control: a press toggles, pulses or steps a menu, a drag sets a number.

A press on the name of an attached COMP opens its parameters."""


def onOffToOn(panelValue) -> None:
	if panelValue.name == 'lselect':
		parent.Engine.ext.DawOp.pressControl(parent.Strip.digits, parent.Control.digits)


def onValueChange(panelValue, prev) -> None:
	control = parent.Control
	if panelValue.name == 'u' and control.panel.lselect:
		parent.Engine.ext.DawOp.dragControl(parent.Strip.digits, control.digits, panelValue.val)
