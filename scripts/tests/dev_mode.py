"""Dev mode is gone: no family asks its users to update, also not one that still has the toggle on."""

from pathlib import Path
import runpy
import sys
from types import SimpleNamespace as NS
from unittest.mock import Mock


def poll(tag):
    ui, stored = NS(messageBox=Mock(return_value=0), viewFile=Mock()), {}
    family = NS(par=NS(Devmode=NS(eval=lambda: True)), store=stored.__setitem__)
    registry = NS(parent=lambda: family)
    sys.modules['TDFunctions'] = NS()
    module = runpy.run_path('install_scripts/OpFamRegistry/Updater/ExtUpdater.py', init_globals=dict(
        ui=ui, debug=lambda *a: None, parent=NS(OpFamRegistry=registry), op=NS(FAMREGISTRY=registry), iop=Mock()))
    updater = module['ExtUpdater'].__new__(module['ExtUpdater'])
    updater.ownerComp = NS(par=NS(Target=NS(eval=lambda: NS(name='registry', par=NS(Version=NS(eval=lambda: 'v1.0.1'))))))
    updater.IsUpdatable, updater.isMajorUpdateAllowed = NS(val=False), True
    updater.page, updater._opening = '', False
    updater.Update, updater._set_update_indicator, updater._set_status_message = Mock(), Mock(), Mock()
    updater.OnPolledLatestTag(tag)
    assert not ui.messageBox.called and not updater.Update.called, tag
    updater._set_update_indicator.assert_called_once_with(updater.IsUpdatable.val)
    assert stored == {'new_tdfamregistry_version': tag.strip('v')}
    return updater.IsUpdatable.val


if __name__ == '__main__':
    assert poll('v2.0.0') and not poll('v1.0.1')
    assert 'Devmode' not in Path('install_scripts/pre_release.py').read_text('utf-8-sig')
    print('Passed: a newer registry lights the update indicator and never opens a message box')
