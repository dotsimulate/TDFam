"""The registry's update check, without touching TD or GitHub."""

import json
import runpy
import sys
from types import SimpleNamespace as NS
from unittest.mock import Mock

from studio_menu import Pars, par, refused


ID = '1107317297'
LATEST = f'https://api.github.com/repositories/{ID}/releases/latest'
PAGE = 'https://github.com/dotsimulate/Renamed'
FILE = PAGE + '/releases/download/v2.1.0/TDXFamRegistry.tox'


def release(name='TDXFamRegistry.tox', **changes):
    body = dict(tag_name='v2.1.0', html_url=PAGE + '/releases/tag/v2.1.0', assets=[
        dict(name='TDXFam_create.tox', browser_download_url=FILE.replace('Registry', '_create')),
        dict(name=name, browser_download_url=FILE)])
    return json.dumps(dict(body, **changes)).encode()


def setup(repository=ID):
    polled = Mock()
    client = NS(request=Mock(side_effect=range(100, 150)))
    sys.modules.setdefault('requests', NS(Response=object))       # only its download calls need the real one
    cls = runpy.run_path('install_scripts/OpFamRegistry/Updater/githubRemote.py',
                         init_globals=dict(parent=NS(Updater=NS(OnPolledLatestTag=polled))))['githubRemote']
    cls.log = lambda self, *text: None
    remote = cls(NS(op={'webclient1': client}.get, par=Pars(Repository=par(repository), Fileregex=par(r'^TDXFamRegistry\.tox$'))))
    return remote, client, polled


def test_by_id():
    remote, client, polled = setup()
    remote.PollLatestTag()
    client.request.assert_called_once()
    assert client.request.call_args.args == (LATEST, 'GET')
    assert client.request.call_args.kwargs['header']['User-Agent']
    remote.OnCheckResponse({'code': 200}, release(), 99)
    polled.assert_not_called()
    remote.OnCheckResponse({'code': 200}, release(), 100)
    polled.assert_called_once_with('v2.1.0', PAGE)
    assert remote.FileUrl == FILE
    remote.OnCheckEnded(100)
    remote.OnCheckResponse({'code': 200}, release(), 100)
    polled.assert_called_once()


def test_address():
    for repository in ('https://github.com/some-one/a.repo_1', ' https://github.com/some-one/a.repo_1/ '):
        remote, client, polled = setup(repository)
        remote.PollLatestTag()
        assert client.request.call_args.args[0] == 'https://api.github.com/repos/some-one/a.repo_1/releases/latest'
        remote.OnCheckResponse({'code': 301}, b'{"message": "Moved Permanently"}', 100)
        polled.assert_not_called()
        remote.OnCheckResponse({'code': 200}, release(), 100)
        polled.assert_called_once_with('v2.1.0', PAGE)
    for repository in ('', 'dotsimulate', 'https://example.org/a/b'):
        remote, client, polled = setup(repository)
        refused(remote.PollLatestTag, 'Invalid GitHub repository')
        client.request.assert_not_called()


def test_no_update():
    for code, data, page in ((404, b'{}', ''), (403, b'', ''), (200, b'not json', ''), (200, b'[]', ''), (200, b'{}', ''),
                             (200, release('TDFamRegistry.tox'), PAGE), (200, release(assets=[]), PAGE)):
        remote, client, polled = setup()
        remote.PollLatestTag()
        remote.OnCheckResponse({'code': code}, data, 100)
        polled.assert_called_once_with(None, page)
        assert not remote.FileUrl
    remote, client, polled = setup()
    remote.PollLatestTag()
    remote.OnCheckEnded(100)
    remote.OnCheckEnded(100)
    polled.assert_called_once_with(None, '')


def updater(live=True):
    remote = NS(PollLatestTag=Mock(), FileUrl='')
    downloader = NS(par=NS(Download=NS(pulse=Mock())))
    asked = []
    registry = NS(parent=lambda: NS(store=Mock()))
    class Settings:
        Status = property(lambda self: self.status, lambda self, value: setattr(self.status, 'val', value))
        status = NS(val='-')
    settings = NS(par=Settings())
    registry.op = {'OpFamUI/general_settings': settings}.get
    ui = NS(viewFile=Mock(), status='')
    class Op:
        FAMREGISTRY = registry if live else NS(op=registry.op)
        def __call__(self, path):
            return None
    sys.modules.setdefault('TDFunctions', NS())
    cls = runpy.run_path('install_scripts/OpFamRegistry/Updater/ExtUpdater.py', init_globals=dict(
        tdu=NS(Dependency=lambda v: NS(val=v)), debug=lambda *text: None, ui=ui, op=Op(),
        parent=NS(OpFamRegistry=registry), ParMode=NS(EXPRESSION='expression'),
        iop=NS(GitHub=remote, Downloader=downloader, TDAsyncIO=NS(Run=lambda jobs: [asked.append(1), jobs[0].close()]))))['ExtUpdater']
    owner = NS(par=Pars(Enabled=par(True), Url=par(''), Target=par(NS(par=NS(Version=par('2.0.0')))), Location=None, Filename=None),
               DoCallback=Mock())
    return cls(owner), remote, downloader, ui, settings, asked


def test_only_the_live_one_asks_at_start():
    for live in (True, False):
        ext, _, _, _, _, asked = updater(live)
        ext.CheckAtStart()
        assert len(asked) == live
        ext.Check('pressed')
        assert len(asked) == live + 1


def test_download_address():
    ext, remote, downloader, _, settings, _ = updater()
    ext.Update()
    downloader.par.Download.pulse.assert_not_called()
    remote.FileUrl = FILE
    ext.OnPolledLatestTag('v2.1.0', PAGE)
    assert ext.IsUpdatable.val and settings.par.Status.val == 'Update available!'
    ext.Update()
    downloader.par.Download.pulse.assert_called_once()
    assert ext.ownerComp.par.Url == FILE
    ext.OnPolledLatestTag(None)
    assert not ext.IsUpdatable.val and settings.par.Status.val == PAGE


def test_page():
    ext, remote, _, ui, _, _ = updater()
    ext.OpenPage()
    ext.OpenPage()
    remote.PollLatestTag.assert_called_once()
    ext.OnPolledLatestTag(None)
    ui.viewFile.assert_not_called()
    assert 'did not answer' in ui.status
    ext.OpenPage()
    ext.OnPolledLatestTag(None, PAGE)
    ui.viewFile.assert_called_once_with(PAGE)
    ext.OpenPage()
    assert remote.PollLatestTag.call_count == 2 and ui.viewFile.call_count == 2


if __name__ == '__main__':
    test_by_id()
    test_address()
    test_no_update()
    test_only_the_live_one_asks_at_start()
    test_download_address()
    test_page()
    print('Passed the registry update check: by ID, after a rename, without an answer, and one question per start')
