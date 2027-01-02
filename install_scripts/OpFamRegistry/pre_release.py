'''Info Header Start
Name : pre_release
Author : Dan@DAN-4090
Saveorigin : opfam-create_dev.66.toe
Saveversion : 2023.12370
Info Header End'''
# The text of every file is saved in the component. A link that stays makes TouchDesigner look
# for that file in the project of the user, and read it if there happens to be one.
for dat in parent().findChildren(type=DAT):
    if dat.par['file'] is not None and dat.par['syncfile'] is not None:
        dat.par.syncfile = False
        dat.par.file = ''

internal = op('internal_pars')
for _par in internal.customPars:
    _par.val = False
parent().customPages[1].destroy()
me.destroy()
