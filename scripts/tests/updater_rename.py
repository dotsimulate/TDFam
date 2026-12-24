"""The registry's update check, without touching TD or GitHub."""

import runpy
import sys
from types import SimpleNamespace as NS
from unittest.mock import Mock


OLD = 'https://github.com/dotsimulate/TDFam/releases/latest'
NEW = 'https://github.com/dotsimulate/Renamed/releases/latest'
TAG = 'https://github.com/dotsimulate/Renamed/releases/tag/v2.1.0'


def setup():
    polled = Mock()
    client = NS(par=NS(request=NS(pulse=Mock())), request=Mock())
    sys.modules.setdefault('requests', NS(Response=object))       # only its download calls need the real one
    cls = runpy.run_path('install_scripts/OpFamRegistry/Updater/githubRemote.py',
                         init_globals=dict(parent=NS(Updater=NS(OnPolledLatestTag=polled))))['githubRemote']
    return cls(NS(op={'webclient1': client}.get)), client, polled


def test_same_name():
    remote, client, polled = setup()
    remote.PollLatestTag()
    client.par.request.pulse.assert_called_once()
    remote.OnCheckResponse(TAG)
    polled.assert_called_once_with('v2.1.0')
    client.request.assert_not_called()


def test_after_rename():
    """A renamed repository first sends its old address to the new one. That answer has no tag yet."""
    remote, client, polled = setup()
    remote.PollLatestTag()
    remote.OnCheckResponse(NEW)
    client.request.assert_called_once_with(NEW, 'GET')
    polled.assert_not_called()
    remote.OnCheckResponse(TAG)
    polled.assert_called_once_with('v2.1.0')


def test_no_tag():
    for location in ('https://github.com/dotsimulate/TDFam/releases', 'https://example.org/a/b/releases/latest', '', None):
        remote, client, polled = setup()
        remote.PollLatestTag()
        remote.OnCheckResponse(location)
        polled.assert_called_once_with(None)
        client.request.assert_not_called()


def test_loop_ends():
    remote, client, polled = setup()
    for _ in range(2):      # every check starts counting again
        client.request.reset_mock()
        polled.reset_mock()
        remote.PollLatestTag()
        for _ in range(20):
            if polled.called:
                break
            remote.OnCheckResponse(OLD)
        polled.assert_called_once_with(None)
        assert client.request.call_count == 5


if __name__ == '__main__':
    test_same_name()
    test_after_rename()
    test_no_tag()
    test_loop_ends()
    print('Passed the registry update check, through a renamed repository and without a release')
