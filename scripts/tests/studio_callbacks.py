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
    message = dict(request(settings, store), kind='menu')
    preview = settings.callbacks(store.family)['templates']['menu'].format(name='onWave')
    studio._onDefinecallbackMessage('page', message)
    dat.par.edit.pulse.assert_called_once_with()
    studio._recordEdits.assert_called_once()
    changes, = studio._recordEdits.call_args.args
    assert studio._send.call_args.args[1]['undo']
    assert dat.text == before + '\r\n\r\n\r\n' + preview.replace('\n', '\r\n') + '\r\n'
    assert settings.callbacks(store.family)['names'] == ('onWave',)
    refused(lambda: studio._onDefinecallbackMessage('page', message), 'already in')
    assert operators.restore(changes, True) == 0 and dat.text == before
    assert operators.restore(changes, False) == 0
    later = dat.text = dat.text.replace('pass', 'return info')
    assert operators.restore(changes, True) == 1 and dat.text == later
    dat.par.edit.pulse.assert_called_once_with()


def test_commented_templates():
    for kind, fields, other in (
        ('menu', ('item', 'opType', 'opLabel', 'menuEntry'), 'shortcut'),
        ('shortcut', ('shortcut', 'op', 'opType'), 'item'),
    ):
        for copy in (False, True):
            settings, store, dat = setup()
            ui = NS(clipboard='unchanged')
            settings.define_callback.__globals__['ui'] = ui
            dat.text = ''
            if copy:
                dat.par.file = par('linked.py')
            preview = settings.callbacks(store.family)['templates'][kind].format(name='onWave')
            assert preview.startswith('def onWave(info):\n') and preview.endswith('\n    pass')
            assert all(line.startswith('    #') for line in preview.splitlines()[1:-1])
            assert all("info['%s']" % key in preview for key in fields)
            assert "info['%s']" % other not in preview
            assert "family.Config['settings'].get('output_folder')" in preview
            message = dict(request(settings, store), kind=kind, template='raise Exception("untrusted")')
            studio_for(settings, store)._onDefinecallbackMessage('page', message)
            assert dat.text == ('' if copy else preview + '\n')
            assert ui.clipboard == (preview + '\n' if copy else 'unchanged')
            # A generated callback is a no-op, even with no settings or selection.
            scope = {}
            exec(compile(preview, '<preview>', 'exec'), scope)
            assert scope['onWave']({}) is None
            # Try the two commented assignments with the actual owner distinction.
            # Right-click actions can retain TouchDesigner's popup as ownerComp.
            family = NS(Config={'settings': {'output_folder': 'renders'}})
            popup = NS(path='/ui/dialogs/menu_op/nodetable/popMenu')
            info = {'family': 'Wave', 'ownerComp': popup} if kind == 'menu' else {'ownerComp': family}
            environment = dict(info=info, op=NS(FAMREGISTRY=NS(GetFamilyOwner={'Wave': family}.__getitem__)))
            example = '\n'.join(line.removeprefix('    # ') for line in preview.splitlines()[-3:-1])
            exec(compile(example, '<setting example>', 'exec'), environment)
            assert environment['family'] is family and environment['folder'] == 'renders'


def test_invalid_kind_and_updated_template():
    settings, store, dat = setup()
    studio = studio_for(settings, store)
    message = request(settings, store)
    for kind in (None, '', ['menu'], 'arbitrary'):
        refused(lambda: studio._onDefinecallbackMessage('page', dict(message, kind=kind)), 'menu or shortcut')
    settings._CALLBACK_TEMPLATES['menu'] += '\n    # Changed after review'
    refused(lambda: studio._onDefinecallbackMessage('page', dict(message, kind='menu')), 'script changed')
    assert dat.text == '# Preserved\n'
    dat.par.edit.pulse.assert_not_called()
    studio._recordEdits.assert_not_called()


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


def test_set_group():
    """Set group clears the groups on the operators and writes the Groups page, in one undo step, or does neither."""
    settings, store, _ = setup()
    studio = studio_for(settings, store)
    own = operators.DatChange(NS(text='after', valid=True), 'before', 'after')
    moved, added = object(), []
    store.Apply = lambda edits: [own] if edits else []
    settings.add_to_group = lambda store, config, types, group: added.append((types, group)) or [moved]
    studio.ownerComp.op = {'FamilySettings': NS(module=settings), 'FamilyConfig': NS(module=None), 'OperatorStore': NS(module=operators)}.get
    message = dict(edits=[dict(id='embedded:a', field='group', value='', expected='Old')],
                   arrange=dict(group='New', ids=['embedded:a', 'folder:b']))
    studio._onEditMessage('page', message)
    assert added == [(['a', 'b'], 'New')] and studio._recordEdits.call_args.args[0] == [own, moved]
    answer = studio._send.call_args.args[1]
    assert answer['undo'] and answer['text'] == 'Saved 2 operators.'

    def fails(*args):
        raise ValueError('linked')
    settings.add_to_group = fails
    studio._recordEdits.reset_mock()
    refused(lambda: studio._onEditMessage('page', message), 'linked')
    studio._recordEdits.assert_not_called()
    assert own.dat.text == 'before'


if __name__ == '__main__':
    test_open()
    test_preview_and_undo()
    test_commented_templates()
    test_invalid_kind_and_updated_template()
    test_existing_names_and_invalid_source()
    test_review_targets()
    test_editor_unavailable()
    test_copy_only()
    test_set_group()
    print('Passed menu and shortcut comments, preview parity, editor targeting, stale review, undo, clipboard and Set group tests')
