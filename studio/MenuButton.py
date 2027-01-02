"""
The button of the studio in TouchDesigner's main menu bar: menubar/button, shown there by
FNS_MainMenuRegistry, which shares the bar with other tools.

The registry is made for TouchDesigner 2025. Its .tox is saved in 2023, because a 2025 build
asks before it opens a file from a newer one. The studio carries it as a virtual file and adds
it to `menubar` when it runs in 2025 or newer. In 2023 a Select COMP in the bar shows the button instead.
"""

REGISTRY = 'FNS_MainMenuRegistry'
REGISTRY_FILE = REGISTRY + '.tox'
REGISTRY_YEAR = 2025
NAME = 'TDXFamStudio'
PLAIN = NAME + '_button'
BAR = '/ui/dialogs/mainmenu'


def ensure(studio):
	"""Show or hide the button as the Menubutton parameter says."""
	if studio.path.startswith(('/sys/', '/ui/')):
		return
	shown = bool(studio.par.Menubutton.eval())
	if int(app.build.split('.')[0]) >= REGISTRY_YEAR and REGISTRY_FILE in [f.name for f in studio.vfs]:
		removePlain(studio)
		_ensureHost(studio, shown)
	else:
		_ensurePlain(studio, shown)


def _ensureHost(studio, shown):
	menubar = studio.op('menubar')
	host = menubar.op(REGISTRY)
	added = host is None
	if added:
		host = menubar.loadByteArray(studio.vfs[REGISTRY_FILE].byteArray)
		host.name = REGISTRY
		host.nodeX, host.nodeY = 200, 0
	for name, value in (('Promotepars', False), ('Comp', 'button'), ('Canonicalname', NAME),
	                    ('Align', 'right'), ('Displayed', shown), ('Autoregister', True),
	                    ('initextonstart', True)):      # new in 2025, so the .tox saved in 2023 lost it
		par = host.par[name]
		if par.val != value:
			par.val = value
	if added:
		host.par.reinitextensions.pulse()      # it registers the button when it starts


def _ensurePlain(studio, shown):
	bar, button = op(BAR), studio.op('menubar/button')
	if bar is None:
		return
	plain = bar.op(PLAIN)
	if plain is None:
		plain = bar.create(selectCOMP, PLAIN)
		plain.nodeX, plain.nodeY = 500, -900
		plain.inputCOMPConnectors[0].connect(bar.op('emptypanel'))
	plain.par.selectpanel = button.path
	plain.par.w, plain.par.h = button.par.w.eval(), button.par.h.eval()
	plain.par.alignorder = 4.8      # left of the FAM button
	plain.par.drop = 'usecallbacks'
	plain.par.dragdropcallbacks = studio.op('drop_callbacks').path
	plain.par.display = shown


def removePlain(studio):
	plain = op(BAR + '/' + PLAIN)
	button = studio.op('menubar/button')
	if plain is not None and button is not None and plain.par.selectpanel.eval() == button:
		plain.destroy()
