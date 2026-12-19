"""Operators and parameters dropped on the studio panel or on its button in the main menu bar.

The web page fills the panel and uses these callbacks too. The button is shown in the bar by a
copy that also uses them, so `comp` can be outside the studio.
"""


def onHoverStartGetAccept(comp, info):
	return any(isinstance(item, (OP, Par, ParGroup)) for item in info['dragItems'])


def onHoverEnd(comp, info):
	return


def onDropGetResults(comp, info):
	studio = parent()
	if comp != studio and not comp.path.startswith(studio.path + '/webBrowser'):
		studio.Open()
	studio.ext.StudioExt.receiveDrop(info['dragItems'])
	return {}
