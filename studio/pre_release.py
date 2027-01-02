"""Run by Private Investigator on the copy of the studio that is released.

Puts the text of every file into the component and clears what belongs to this
project. Private Investigator may run it twice, so it removes itself at the end.
"""

studio = parent()
for dat in studio.findChildren(type=DAT, maxDepth=1):
	if hasattr(dat.par, 'file') and dat.par.file.eval():
		dat.par.syncfile = False
		dat.par.file = ''
studio.par.Active = False
studio.par.Family = ''
studio.par.Releasehooks = ''
for key in ('token', 'address'):
	studio.unstore(key)
registry = studio.op('menubar/FNS_MainMenuRegistry')      # added again where the studio runs
if registry:
	registry.destroy()
me.destroy()
