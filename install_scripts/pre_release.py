'''Info Header Start
Name : pre_release
Author : Dan@DAN-4090
Saveorigin : opfam-create_dev.66.toe
Saveversion : 2023.12370
Info Header End'''

# The studio is a developer tool and must never ship. Remove it instead of raising an
# error: the release tool catches errors from this script and exports anyway.
for comp in parent().findChildren(type=COMP):
    if comp.valid and comp.op('StudioExt') and comp.op('OperatorStore'):
        print(f'pre_release: {comp.path} is the studio, removed from the release. Move it out of the family.')
        comp.destroy()

# The text of every file is saved in the component. A link that stays makes TouchDesigner look
# for that file in the project of the user, and read it if there happens to be one.
for dat in parent().findChildren(type=DAT):
    if dat.par['file'] is not None and dat.par['syncfile'] is not None:
        dat.par.syncfile = False
        dat.par.file = ''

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

config = op('src/config_system').module
for name in config.DATA:
    config.write(parent().op(name), [config.HEADERS[name]] if name in config.HEADERS
                 else config.json.dumps(config.DEFAULT_INFO, indent=4))
parent().par.Compatibletypes = ''
parent().par.Callbackdat = op('default_callbacks')
parent().currentPage = 'Family'
parent().par.Family = 'URFAM'
parent().par.Famuicomp.expr = 'me'
parent().par.Famuicomp.mode = ParMode.EXPRESSION
parent().par.reloadcustom = False
parent().par.Index = -1

parent().customPages[4].destroy()
me.destroy()
