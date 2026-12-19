"""Verify the callbacks actions without launching a user's editor."""
import runpy
from types import SimpleNamespace as NS
from unittest.mock import Mock

from studio_menu import Pars, par, refused

operators = NS(**runpy.run_path('studio/OperatorStore.py'))
StudioExt = runpy.run_path('studio/StudioExt.py')['StudioExt']


def setup():
    settings = NS(**runpy.run_path('studio/FamilySettings.py'))
    dat = NS(id=91, path='/Wave/callbacks', OPType='textDAT', isEditable=True, valid=True, editingFile=None,
             text='# Preserved\n', par=Pars(edit=NS(enable=True, pulse=Mock()), file=par(''), language=par('python')))
    family = NS(id=2, path='/Wave/Fam', par=Pars(Callbackdat=par(dat)))
    store = NS(family=family, refused=ValueError)
    return settings, store, dat


def request(settings, store, name='onWave'):
    state = settings.callbacks(store.family)
    return dict(path=store.family.path, name=name, target=state['target'], stamp=state['stamp'], copy=state['manual'])


def studio_for(settings, store):
    studio = StudioExt.__new__(StudioExt)
    studio.ownerComp = NS(op={'FamilySettings': NS(module=settings), 'OperatorStore': NS(module=operators)}.get)
    studio._store = lambda: store
    studio._recordEdits = Mock()
    studio._send = Mock()
    return studio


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


def test_preview_and_undo():
    settings, store, dat = setup()
    studio = studio_for(settings, store)
    before = dat.text = '# 留める\r\nraise Exception("Do not execute me")'
    message = request(settings, store)
    studio._onDefinecallbackMessage('page', message)
    dat.par.edit.pulse.assert_called_once_with()
    studio._recordEdits.assert_called_once()
    changes, = studio._recordEdits.call_args.args
    assert studio._send.call_args.args[1]['undo']
    assert dat.text == before + '\r\n\r\n\r\ndef onWave(info):\r\n    pass\r\n'
    assert settings.callbacks(store.family)['names'] == ('onWave',)
    refused(lambda: studio._onDefinecallbackMessage('page', message), 'already in')
    assert operators.restore(changes, True) == 0 and dat.text == before
    assert operators.restore(changes, False) == 0
    later = dat.text = dat.text.replace('pass', 'return info')
    assert operators.restore(changes, True) == 1 and dat.text == later
    dat.par.edit.pulse.assert_called_once_with()


def test_existing_names_and_invalid_source():
    settings, store, dat = setup()
    studio = studio_for(settings, store)
    source = dat.text = ('from somewhere import other as onImported\n'
                         'def onExisting(info): pass\n'
                         'onAssigned = onExisting\n'
                         'class MyClass:\n    def onNested(self): pass\n')
    assert set(settings.callbacks(store.family)['names']) == {'onImported', 'onExisting', 'onAssigned'}
    for name in ('onImported', 'onExisting', 'onAssigned'):
        refused(lambda: studio._onDefinecallbackMessage('page', request(settings, store, name)), 'already in')
    for name in ('onWave(info):\n    return 0\n#', 'on space', 'click', 'onＡ', 'on', '', None):
        refused(lambda: studio._onDefinecallbackMessage('page', request(settings, store, name)), 'Python name')
    assert dat.text == source
    broken = dat.text = 'def onOops(:'
    message = request(settings, store)
    assert 'line 1' in settings.callbacks(store.family)['issue']
    refused(lambda: studio._onDefinecallbackMessage('page', message), 'line 1')
    studio._onEditcallbacksMessage('page', message)
    assert dat.text == broken
    dat.par.edit.pulse.assert_called_once_with()
    studio._recordEdits.assert_not_called()


def test_review_targets():
    settings, store, dat = setup()
    studio = studio_for(settings, store)
    message = request(settings, store)
    for handler in (studio._onDefinecallbackMessage, studio._onEditcallbacksMessage):
        try:
            handler('page', dict(message, path='/Other'))
        except operators.EditRefused as exc:
            assert 'selected family' in str(exc)
        else:
            raise AssertionError('The selected family changed')
    dat.text += '# Later\n'
    refused(lambda: studio._onDefinecallbackMessage('page', message), 'script changed')
    message = request(settings, store)
    dat.id += 1
    refused(lambda: studio._onDefinecallbackMessage('page', message), 'different Callback DAT')
    assert dat.text == '# Preserved\n# Later\n'
    studio._recordEdits.assert_not_called()
    dat.par.edit.pulse.assert_not_called()


def test_editor_unavailable():
    settings, store, dat = setup()
    studio = studio_for(settings, store)
    dat.par.edit.pulse.side_effect = RuntimeError('No editor')
    del dat.editingFile
    message = request(settings, store)
    refused(lambda: studio._onEditcallbacksMessage('page', message), 'Could not open')
    studio._onDefinecallbackMessage('page', message)
    response = studio._send.call_args.args[1]
    assert response['undo'] and 'Added onWave' in response['text'] and 'Could not open' in response['text']
    assert dat.text.count('def onWave(') == 1


def test_copy_only():
    for editing in (False, True):
        settings, store, dat = setup()
        studio = studio_for(settings, store)
        ui = NS(clipboard='previous clipboard')
        settings.define_callback.__globals__['ui'] = ui
        old = request(settings, store)
        if editing:
            dat.editingFile = 'open_in_editor.py'
        else:
            dat.par.file = par('linked.py')
        message = request(settings, store)
        assert message['copy'] is True
        for stale in (old, dict(message, copy=False)):
            refused(lambda: studio._onDefinecallbackMessage('page', stale), 'script changed')
        assert ui.clipboard == 'previous clipboard'
        studio._onDefinecallbackMessage('page', message)
        assert ui.clipboard == 'def onWave(info):\n    pass\n'
        assert not studio._send.call_args.args[1]['undo']
        dat.par.edit.pulse.assert_called_once_with()
        studio._recordEdits.assert_not_called()
        assert dat.text == '# Preserved\n'


if __name__ == '__main__':
    test_open()
    test_preview_and_undo()
    test_existing_names_and_invalid_source()
    test_review_targets()
    test_editor_unavailable()
    test_copy_only()
    print('Passed editor targeting, definition checks, stale review, undo and linked-file clipboard tests')
