"""Verify the callbacks actions without launching a user's editor."""
import runpy
from types import SimpleNamespace as NS
from unittest.mock import Mock

from studio_menu import Pars, par, refused


def setup():
    settings = NS(**runpy.run_path('studio/FamilySettings.py'))
    dat = NS(id=91, path='/Wave/callbacks', OPType='textDAT', isEditable=True, valid=True, editingFile=None,
             text='# Preserved\n', par=Pars(edit=NS(enable=True, pulse=Mock()), file=par(''), language=par('python')))
    family = NS(id=2, path='/Wave/Fam', par=Pars(Callbackdat=par(dat)))
    store = NS(family=family, refused=ValueError)
    return settings, store, dat


def test_open():
    settings, store, dat = setup()
    family = store.family
    state = settings.callbacks(family)
    assert state['path'] == dat.path
    before = dat.text
    settings.edit_callbacks(store, state['target'])
    dat.par.edit.pulse.assert_called_once_with()
    assert dat.text == before
    # Replacing a DAT at the same path or swapping the selected family invalidates the target.
    dat.id += 1
    refused(lambda: settings.edit_callbacks(store, state['target']), 'different Callback DAT')
    dat.id -= 1
    family.id += 1
    refused(lambda: settings.edit_callbacks(store, state['target']), 'different Callback DAT')
    dat.isEditable = False
    assert 'problem' in settings.callbacks(family)
    dat.isEditable = True
    dat.OPType = 'tableDAT'
    assert 'problem' in settings.callbacks(family)
    family.par.Callbackdat = par(None)
    refused(lambda: settings.edit_callbacks(store, state['target']), 'Choose a Callback DAT')
    dat.par.edit.pulse.assert_called_once_with()


if __name__ == '__main__':
    test_open()
    print('Passed editor targeting, missing callbacks and stale family/DAT checks')
