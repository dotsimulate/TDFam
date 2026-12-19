'''Info Header Start
Name : pre_release
Author : Dan@DAN-4090
Saveorigin : opfam-create_dev_2025.toe
Saveversion : 2025.33070
Info Header End'''

# The studio is a developer tool and must never ship. Remove it instead of raising an
# error: the release tool catches errors from this script and exports anyway.
for comp in parent().findChildren(type=COMP):
    if comp.valid and comp.op('StudioExt') and comp.op('OperatorStore'):
        print(f'pre_release: {comp.path} is the studio, removed from the release. Move it out of the family.')
        comp.destroy()

internal = op('internal_pars')
for _par in internal.customPars:
    _par.val = False

parent().par.Targettype = ''
parent().par.Targetop = ''
parent().par.Targetcomp = ''
parent().par.Opfolder = ''
parent().par.Opcomp = ''
if parent().par['Infocomp'] is not None:
    parent().par.Infocomp = ''
    for name in ('family_info', 'group_mapping', 'label_replacements', 'os_incompatible', 'settings'):
        parent().op(name).expose = True
parent().par.Compatibletypes = ''
parent().par.Callbackdat = op('default_callbacks')
parent().currentPage = 'Family'
parent().par.Family = 'URFAM'
parent().par.Famuicomp.expr = 'me'
parent().par.Famuicomp.mode = ParMode.EXPRESSION
parent().par.Devmode = True
parent().par.reloadcustom = False
parent().par.Index = -1

parent().customPages[4].destroy()
me.destroy()
