"""Check that the Studio sends its page a new state once a family that was waiting is installed.

At project start the page can ask before a family has its registry. Without TouchDesigner.
Run from the repo root.
"""
import runpy
from types import SimpleNamespace as NS


class Refused(Exception):
    def __init__(self, text, fix=None):
        super().__init__(text)
        self.fix = fix


def setup():
    """A Studio whose Family parameter points at one family that has Install on."""
    deferred, sent, state = [], [], {'installed': False}
    family = NS(path='/Demo/Demo_FAM', par=NS(Install=NS(eval=lambda: True), Family=NS(eval=lambda: 'Demo')))
    layout = NS(
        catalog=lambda: {family.path: dict(name='Demo', family=family, registry=None, installed=True)}
        if state['installed'] else {},
        resolve=lambda comp, refused, known=None: comp, is_family=lambda comp: True)
    studio = NS(path='/Studio', valid=True, par=NS(Family=NS(eval=lambda: family)))
    studio.op = {'FamilyLayout': NS(module=layout), 'OperatorStore': NS(module=NS(EditRefused=Refused))}.get
    module = runpy.run_path('studio/StudioExt.py', init_globals=dict(
        run=lambda *args, **kwargs: deferred.append((args, kwargs))))
    ext = module['StudioExt'].__new__(module['StudioExt'])
    ext.ownerComp = studio
    ext._broadcast = sent.append
    ext._snapshot = lambda: 'state'
    return ext, family, state, deferred, sent, module


def ask(ext, family):
    try:
        ext._store(family)
    except Refused as refusal:
        return str(refusal)
    raise AssertionError('The family is not installed, the Studio has to refuse')


def test_installed_later():
    ext, family, state, deferred, sent, module = setup()
    assert 'waiting for its registry' in ask(ext, family)
    assert len(deferred) == 1 and deferred[0][1] == {'delayFrames': module['AWAIT_FRAMES']}
    # A second question while the first look is pending starts no second one
    ask(ext, family)
    assert len(deferred) == 1
    # Not installed yet: nothing is sent, and it looks again
    ext.sendWhenInstalled()
    assert not sent and len(deferred) == 2
    state['installed'] = True
    ext.sendWhenInstalled()
    assert sent == ['state'] and len(deferred) == 2
    # Nothing is pending now: a late call does nothing
    ext.sendWhenInstalled()
    assert sent == ['state'] and len(deferred) == 2


def test_gives_up():
    ext, family, state, deferred, sent, module = setup()
    ask(ext, family)
    for _ in range(module['AWAIT_CHECKS'] + 5):
        ext.sendWhenInstalled()
    assert len(deferred) == module['AWAIT_CHECKS'] and not sent
    # The next question from the page starts it again
    ask(ext, family)
    assert len(deferred) == module['AWAIT_CHECKS'] + 1


if __name__ == '__main__':
    test_installed_later()
    test_gives_up()
    print('Passed: the Studio looks again for a family that waits, and gives up after a while')
