"""Studio's native About page and self-update, without touching TD, GitHub or the real palette."""

import hashlib
import json
from pathlib import Path
import re
import runpy
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest.mock import Mock

from studio_menu import Pars, par, refused


SOURCE = NS(**runpy.run_path('studio/FamilySource.py', init_globals={'app': NS(userPaletteFolder='palette')}))
ASSET = 'TDXFam_studio.tox'
PAYLOAD = b'fixture studio'
REPO = 'dotsimulate/TDFam'
ID = '1107317297'
PAGE = 'https://github.com/' + REPO


def release(tag='v1.1.0', asset=ASSET, **overrides):
    metadata = dict(name=asset, size=len(PAYLOAD), digest='sha256:' + hashlib.sha256(PAYLOAD).hexdigest(),
                    browser_download_url=f'https://github.com/{REPO}/releases/download/{tag}/{asset}')
    metadata.update(overrides)
    return json.dumps(dict(tag_name=tag, assets=[dict(name='TDXFamRegistry.tox'), metadata])).encode()


def found(site='', page=PAGE):
    return 200, {}, json.dumps({'html_url': page, 'homepage': site}).encode()


def setup(repository=REPO):
    ui = NS(messageBox=Mock(return_value=1), viewFile=Mock(), status='')
    SOURCE.Website.Open.__globals__['ui'] = ui
    request = Mock(side_effect=range(100, 150))
    deferred = []
    module = runpy.run_path('studio/StudioUpdate.py', init_globals=dict(
        tdu=NS(Dependency=lambda v: NS(val=v)), ui=ui, op=NS(TDResources=object()),
        run=lambda *a, **kw: deferred.append((a, kw))))
    studio = NS(path='/Studio', valid=True, par=Pars(Repository=par(repository), Version=par('1.0.1'),
                Familyfile=par('TDXFam_create.tox'), externaltox=par('')))
    dats = {'FamilySource': NS(module=SOURCE), 'webclient': NS(request=request),
            'StudioUpdate': NS(module=NS(**module), par=Pars(file=par(''))),
            'OperatorStore': NS(module=NS(EditRefused=ValueError)),
            'StudioExt': NS(par=Pars(file=par(''))), 'LICENSE': NS(openViewer=Mock())}
    studio.op = dats.get
    ext_cls = runpy.run_path('studio/StudioExt.py', init_globals={'ui': ui})['StudioExt']
    ext = ext_cls.__new__(ext_cls)
    ext.ownerComp, ext._sourceState, ext._studioUpdate, ext._website, ext._portCheck = studio, None, None, None, None
    ext._broadcast = Mock()
    studio.ext = NS(StudioExt=ext)
    return studio, ui, request, deferred


def test_credits():
    studio, ui, request, _ = setup()
    callbacks = runpy.run_path('studio/parexec.py', init_globals={'parent': lambda: studio})
    for name in ('License', 'Tdxfamcreators0support', 'Tdxfamcreators1support'):
        callbacks['onPulse'](NS(name=name))
    makers = ['https://dotsimulate.com', 'https://www.functionstore.xyz/link-in-bio']
    assert [c.args[0] for c in ui.viewFile.call_args_list] == makers
    studio.op('LICENSE').openViewer.assert_called_once()
    request.assert_not_called()
    callbacks['onPulse'](NS(name='About'))
    code, headers, data = found()
    studio.ext.StudioExt.receiveResponse({'code': code}, headers, data, 100)
    assert ui.viewFile.call_args.args[0] == PAGE


def test_about_page():
    """The page names a link and never an address, so it cannot open anything else."""
    studio, ui, request, _ = setup()
    ext = studio.ext.StudioExt
    assert ext._about() == {'version': '1.0.1', 'creators': ['Lyell Hintz / dotsimulate', 'Dan Molnar / Function Store']}
    for to in (0, 1):
        ext._onVisitMessage('page', {'to': to})
    assert not request.called
    ext._onVisitMessage('page', {'to': 'website'})
    code, headers, data = found('https://example.org/')
    ext.receiveResponse({'code': code}, headers, data, 100)
    for to in ('docs', 'github'):
        ext._onVisitMessage('page', {'to': to})
    links = ['https://dotsimulate.com', 'https://www.functionstore.xyz/link-in-bio',
             'https://example.org/', 'https://example.org/docs/', PAGE]
    assert [c.args[0] for c in ui.viewFile.call_args_list] == links and request.call_count == 1
    for to in ('C:/Windows/notepad.exe', 'https://example.org', 2, -1, None, [], ''):
        refused(lambda: ext._onVisitMessage('page', {'to': to}), 'no link')
    assert ui.viewFile.call_count == len(links)


def test_website():
    def opened(*answers, problem=None, repository=ID):
        studio, ui, request, _ = setup(repository)
        ext = studio.ext.StudioExt
        ext._onListMessage('page', {})
        ext._onListMessage('page', {})
        assert request.call_count == 1 and not ui.viewFile.called
        assert request.call_args.args[0] == 'https://api.github.com/' + ('repositories/' + ID if repository == ID else 'repos/' + REPO)
        for i, (code, headers, data) in enumerate(answers):
            ext.receiveResponse({'code': code}, headers, data, 100 + i)
            ext.endRequest(100 + i)
        if problem:
            ext.endRequest(100, problem)
        assert ui.viewFile.call_count <= 1
        return ui.viewFile.call_args and ui.viewFile.call_args.args[0], ext, ui, request

    form = '/get-listed/studio/'
    url, ext, ui, request = opened(found('https://example.org/tdxfam/'))
    assert url == 'https://example.org/tdxfam' + form
    ext._onListMessage('page', {})
    assert request.call_count == 1 and ui.viewFile.call_count == 2      # asked once
    moved = (301, {'Location': 'https://api.github.com/repositories/1'}, b'')
    url, _, _, request = opened(moved, found('https://example.org'), repository=REPO)
    assert url == 'https://example.org' + form and request.call_args.args[0].endswith('/repositories/1')
    for site in ('', None, 'C:/Windows/notepad.exe', 'http://plain.example', 'https://a b'):
        assert opened(found(site))[0] == PAGE, site
    for answer in ((200, {}, b'[]'), (200, {}, b'not json'), (200, {}, b'{}'), found('https://example.org', 'https://example.org/a/b'),
                   (403, {}, b''), (404, {}, b''), None):
        url, ext, ui, request = opened(answer) if answer else opened(problem='offline')
        assert url is None and 'could not be opened' in ui.status, answer
        message = ext._broadcast.call_args.args[0]
        assert message == {'type': 'result', 'ok': False, 'text': ui.status} and 'file you already have' not in ui.status
        ext._onListMessage('page', {})
        assert request.call_count == 2


def test_latest_follows_rename():
    studio, ui, request, _ = setup()
    state = SOURCE.empty_state()
    client = SOURCE.ReleaseClient(studio, state, ValueError, 'TDXFam_create.tox')
    client.AskLatest()
    client.Received({'code': 301}, {'Location': 'https://api.github.com/repositories/1/releases/latest'}, b'', 100)
    assert state['asked'] == {101: ('latest', '', 1)} and not state['problem']
    client.Received({'code': 200}, {}, release(asset='TDXFam_create.tox'), 101)
    assert state['known'] == 'yes' and state['release']['version'] == 'v1.1.0'


def test_repository_by_id():
    renamed = 'dotsimulate/Renamed'
    def answer(name, asset=None):
        url = f'https://github.com/{asset or name}/releases/download/v2.1.0/{ASSET}'
        return json.dumps(dict(json.loads(release('v2.1.0', browser_download_url=url)),
                               html_url=f'https://github.com/{name}/releases/tag/v2.1.0')).encode()
    studio, ui, request, deferred = setup(ID)
    updater = studio.ext.StudioExt.studioUpdate
    assert updater.client.title == 'Repository ' + ID
    updater.check()
    assert request.call_args.args[0] == f'https://api.github.com/repositories/{ID}/releases/latest'
    updater.received({'code': 200}, {}, answer(renamed), 100)
    assert updater.available.val and updater.client.title == renamed, updater.status.val
    updater.update()
    assert renamed in ui.messageBox.call_args.args[1] and ID not in ui.messageBox.call_args.args[1]
    updater.received({'code': 200}, {}, PAYLOAD, 101)
    assert len(deferred) == 1
    studio, ui, request, deferred = setup(ID)
    updater = studio.ext.StudioExt.studioUpdate
    updater.check()
    updater.received({'code': 200}, {}, answer(renamed, 'dotsimulate/Other'), 100)
    assert 'GitHub release' in updater.status.val and not updater.available.val
    for repository in ('', 'TDXFam', 'a/b/c', '12 34', 'https://github.com/a/b'):
        studio, _, request, _ = setup(repository)
        client = SOURCE.ReleaseClient(studio, SOURCE.empty_state(), ValueError, ASSET)
        refused(client.AskLatest, 'not a repository')
        assert not request.called


def test_no_typed_address():
    for folder in ('install_scripts', 'studio'):
        for file in Path(folder).rglob('*.py'):
            text = file.read_text(encoding='utf-8-sig').lower()
            found = re.search(r'github\.com/dotsimulate|dotsimulate/td|https?://(www\.)?tdxfam', text)
            assert not found, '%s holds %s' % (file, found.group())


def test_manual_update():
    studio, ui, request, deferred = setup()
    updater = studio.ext.StudioExt.studioUpdate
    updater.update()
    request.assert_not_called()
    studio.ext.StudioExt._onCheckPulse(None)
    updater.check()
    assert request.call_count == 1 and updater.busy.val and not updater.available.val
    assert request.call_args.args == (f'https://api.github.com/repos/{REPO}/releases/latest', 'GET')
    assert not updater.received({'code': 200}, {}, b'family response', 1)
    studio.ext.StudioExt.receiveResponse({'code': 200}, {}, release(), 100)
    assert updater.available.val and not updater.busy.val
    ui.messageBox.return_value = 0
    studio.ext.StudioExt._onUpdatePulse(None)
    assert request.call_count == 1 and updater.available.val
    ui.messageBox.return_value = 1
    updater.update()
    updater.update()
    assert request.call_count == 2 and request.call_args.args[0].endswith('/' + ASSET)
    assert updater.busy.val and not updater.available.val
    studio.ext.StudioExt.receiveResponse({'code': 302}, {'Location': 'https://release-assets.githubusercontent.com/file'}, b'', 101)
    studio.ext.StudioExt.endRequest(101)
    assert request.call_count == 3 and updater.busy.val
    studio.ext.StudioExt.receiveResponse({'code': 200}, {}, PAYLOAD, 102)
    assert len(deferred) == 1 and deferred[0][0][1] == PAYLOAD and deferred[0][1]['delayFrames'] == 1
    assert studio.ext.StudioExt._sourceState is None
    studio.par.Repository = par('another/repo')
    deferred[0][0][0](PAYLOAD)
    assert 'again' in updater.status.val and not updater.busy.val


def test_update_after_rename():
    """GitHub sends the old name on to the repository's number, and the answer names the new one."""
    renamed = 'dotsimulate/Renamed'
    page = f'https://github.com/{renamed}/releases/tag/v2.1.0'
    asset = f'https://github.com/{renamed}/releases/download/v2.1.0/{ASSET}'
    def answer(page=page, asset=asset):
        body = json.loads(release('v2.1.0', browser_download_url=asset))
        return json.dumps(dict(body, html_url=page)).encode()
    moved = {'Location': 'https://api.github.com/repositories/1/releases/latest'}
    studio, ui, request, deferred = setup()
    updater = studio.ext.StudioExt.studioUpdate
    updater.check()
    updater.received({'code': 301}, moved, b'', 100)
    updater.received({'code': 200}, {}, answer(), 101)
    assert updater.available.val, updater.status.val
    updater.update()
    assert renamed in ui.messageBox.call_args.args[1]       # the question names where the file comes from
    assert request.call_args.args[0] == asset
    updater.received({'code': 200}, {}, PAYLOAD, 102)
    assert len(deferred) == 1
    # Without GitHub's redirect another name is not ours, and neither is a file of a third repository or release
    other = asset.replace('Renamed', 'Other')
    for hop, body in ((None, answer()), (moved, answer(asset=other)), (moved, answer(asset=asset.replace('v2.1.0', 'v2.0.9')))):
        studio, ui, request, deferred = setup()
        updater = studio.ext.StudioExt.studioUpdate
        updater.check()
        if hop:
            updater.received({'code': 301}, hop, b'', 100)
        updater.received({'code': 200}, {}, body, 101 if hop else 100)
        assert 'GitHub release' in updater.status.val and not updater.available.val, updater.status.val
    studio, ui, request, deferred = setup()
    updater = studio.ext.StudioExt.studioUpdate
    updater.check()
    updater.received({'code': 301}, {'Location': 'https://unrelated.invalid/latest'}, b'', 100)
    assert request.call_count == 1 and 'redirect' in updater.status.val and not updater.busy.val


def test_refusals():
    for body, message in ((release('v1.0.1'), 'up to date'), (release('v0.9.4'), 'up to date'),
                          (release('unstable'), 'version'), (release(asset='TDXFam_create.tox'), ASSET),
                          (b'{}', 'could not be read'), (release(size=0), 'size'),
                          (release(browser_download_url='https://example.org/studio.tox'), 'GitHub release'),
                          (release(digest='sha256:bad'), 'checksum')):
        studio, ui, request, deferred = setup()
        updater = studio.ext.StudioExt.studioUpdate
        updater.check()
        updater.received({'code': 200}, {}, body, 100)
        updater.update()
        assert message in updater.status.val and not updater.available.val and not updater.busy.val, updater.status.val
        assert request.call_count == 1 and not deferred and not ui.messageBox.called
    studio, ui, request, deferred = setup()
    updater = studio.ext.StudioExt.studioUpdate
    studio.op('StudioExt').par.file = par('studio/StudioExt.py')
    updater.check()
    updater.received({'code': 200}, {}, release(), 100)
    assert 'development' in updater.status.val and not updater.available.val
    studio.op('StudioExt').par.file = par('')
    updater.check()
    updater.received({'code': 200}, {}, release('v1.10.0f'), 101)
    studio.par.Repository = par('other/repository')
    updater.update()
    assert 'again' in updater.status.val and not updater.available.val
    assert request.call_count == 2 and not deferred and not ui.messageBox.called
    updater.check()
    updater.ended(102, 'offline')
    assert not updater.busy.val and 'offline' in updater.status.val
    updater.check()
    updater.received({'code': 403}, {}, b'', 103)
    assert '403' in updater.status.val and not updater.busy.val


def test_corrupt_downloads():
    for code, headers, data, message in (
            (200, {}, PAYLOAD[:-1], 'bytes'), (200, {}, b'x' * len(PAYLOAD), 'checksum'),
            (302, {'Location': 'https://unrelated.invalid/replacement.tox'}, b'', 'redirect'),
            (500, {}, b'', '500')):
        studio, _, request, deferred = setup()
        updater = studio.ext.StudioExt.studioUpdate
        updater.check()
        updater.received({'code': 200}, {}, release(), 100)
        updater.update()
        updater.received({'code': code}, headers, data, 101)
        assert message in updater.status.val and not updater.busy.val and not updater.available.val
        assert request.call_count == 2 and not deferred


def test_separate_assets():
    studio, _, request, _ = setup()
    updater = studio.ext.StudioExt.studioUpdate
    family = SOURCE.FamilySource(studio, SOURCE.empty_state(), ValueError, None)
    with TemporaryDirectory() as temp:
        studio.par.Downloadfolder = par(temp)
        family.AskLatest()
        updater.check()
        assert not updater.received({'code': 200}, {}, b'', 100)
        assert family.Received({'code': 200}, {}, release(asset='TDXFam_create.tox'), 100)
        assert updater.received({'code': 200}, {}, release(), 101)
        assert family.Download() == 'v1.1.0'
        assert request.call_args.args[0].endswith('/TDXFam_create.tox')
        assert family.Received({'code': 200}, {}, PAYLOAD, 102)
        assert Path(family.Downloaded()['v1.1.0']).read_bytes() == PAYLOAD
        assert updater.available.val and updater.client.state['release']['url'].endswith('/' + ASSET)


def test_reload_and_backup():
    module = runpy.run_path('studio/StudioUpdate.py')
    with TemporaryDirectory() as temp:
        first = module['_keep'](Path(temp), 'backup', b'old')
        other = module['_keep'](Path(temp), 'backup', b'new')
        assert first != other and Path(first).read_bytes() == b'old'
    studio = NS(par=Pars(reloadcustom=0, reloadbuiltin=0))
    def reload(path):
        assert studio.par.reloadcustom == studio.par.reloadbuiltin == 1
        assert path == 'fixture.tox'
    studio.reload = reload
    module['_reload'](studio, 'fixture.tox')
    assert module['version']('v1.10.0f') > module['version']('1.9.0')
    refused(lambda: module['version']('../1.0.0'), 'version')


if __name__ == '__main__':
    test_credits()
    test_about_page()
    test_website()
    test_latest_follows_rename()
    test_repository_by_id()
    test_no_typed_address()
    test_manual_update()
    test_update_after_rename()
    test_refusals()
    test_corrupt_downloads()
    test_separate_assets()
    test_reload_and_backup()
    print('Passed Studio credits, About page, website link, isolated release checks, update guards, download validation and reload flags')
