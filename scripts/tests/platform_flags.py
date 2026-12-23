"""Windows and Mac flags of a family and of an operator, without TouchDesigner."""
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace as NS
from unittest.mock import patch

REGISTRY = Path('install_scripts/OpFamRegistry')
ON = {'windows': 1, 'mac': 1}


def test_combined():
    """A platform is on unless a source turns it off. A missing source or flag is on."""
    flags = runpy.run_path(str(REGISTRY / 'src/RegistryHelpers.py'))['platform_flags']
    assert flags() == flags(None, {}, 'broken', {'linux': 0}) == ON
    assert flags({'mac': 0}) == {'windows': 1, 'mac': 0}
    assert flags({'mac': False}, {'windows': '0'}) == {'windows': 0, 'mac': 0}
    # Nothing turns a platform back on
    assert flags({'mac': 0}, {'mac': 1}, {'windows': 1, 'mac': 1, 'exclude': 1}) == {'windows': 1, 'mac': 0}


def test_menu_flags():
    """The OP Create menu gets the family's flags and those of the operators that turn a platform off."""
    def master(name, info):
        return NS(op={'OpInfo': NS(text=json.dumps(info))}.get, parent=lambda: NS(name=name))

    masters = [master('tone', {'op_type': 'Tone', 'os_compatible': {'windows': 0}}),
               master('plain', {'search_words': ['simple']}),
               master('both', {'os_compatible': {'windows': 1, 'mac': 1}})]
    files = {'spout': {'manifest': {'OpInfo': {'os_compatible': {'mac': 0}}}},
             'named': {'manifest': {'OpInfo': {'op_type': 'Syphon', 'os_compatible': {'windows': 0}}}},
             'bare': {'manifest': None}}
    family = NS(Properties={'folder_cache': files}, operators_comp=NS(findChildren=lambda **kw: masters))
    info = {}
    registry = NS(GetFamilyExt=lambda name: family if name == 'WAVE' else None, getFamilyInfo=lambda name: info if name == 'WAVE' else {})
    with patch.object(sys, 'path', [str(REGISTRY / 'src')] + sys.path):
        manager = runpy.run_path(str(REGISTRY / 'src/FileManager.py'), init_globals=dict(families={}))['FileManager']
    files_of = manager(None, registry)

    # Built on the first question, by operator type in lowercase
    own = {'tone': {'windows': 0, 'mac': 1}, 'spout': {'windows': 1, 'mac': 0}, 'syphon': {'windows': 0, 'mac': 1}}
    assert files_of.GetOsCompatible('WAVE') == (ON, own)
    assert files_of.GetSearchWords('WAVE') == {'plain': ['simple']}

    # The family turns a platform off for every operator, also for those that are listed
    info['os_compatible'] = {'mac': 0}
    family_flags, listed = files_of.GetOsCompatible('WAVE')
    assert family_flags == {'windows': 1, 'mac': 0}
    assert listed['tone'] == {'windows': 0, 'mac': 0} and listed['spout'] == {'windows': 1, 'mac': 0}

    # An edited manifest counts after the next refresh
    masters[0] = master('tone', {'op_type': 'Tone'})
    files_of.refresh_search_words_cache('WAVE')
    assert 'tone' not in files_of.GetOsCompatible('WAVE')[1]
    assert files_of.GetOsCompatible('MISSING') == (ON, {})


def test_studio_fields():
    """Studio shows both flags of an operator and only stores os_compatible while one is off."""
    api = runpy.run_path('studio/OperatorStore.py')
    shown, set_field, refused = api['shown'], api['set_field'], api['EditRefused']
    info = {'op_type': 'tone'}
    assert [shown(name, info) for name in api['PLATFORMS']] == ['1', '1']
    set_field(info, 'mac', '0')
    assert info == {'op_type': 'tone', 'os_compatible': {'windows': 1, 'mac': 0}}
    assert (shown('windows', info), shown('mac', info)) == ('1', '0')
    set_field(info, 'windows', '0')
    assert info['os_compatible'] == {'windows': 0, 'mac': 0}
    set_field(info, 'windows', '1')
    set_field(info, 'mac', '1')
    assert info == {'op_type': 'tone'}
    # A flag written by hand in another form reads the same, and a field of another kind is left alone
    assert shown('mac', {'os_compatible': {'mac': False}}) == '0'
    assert shown('mac', {'os_compatible': 'broken'}) == '1'
    try:
        set_field(info, 'mac', 'yes')
    except refused:
        pass
    else:
        raise AssertionError('Only 1 and 0 are flags')
    assert info == {'op_type': 'tone'}


def test_family_info():
    """ImportConfig takes the family's flags and refuses anything else under os_compatible."""
    changes = runpy.run_path('install_scripts/src/config_system.py')['changes']
    good = {'family_info': {'summary': 'Waves', 'os_compatible': {'windows': 1, 'mac': 0}}}
    assert changes(good) == good
    for bad in ({'mac': 2}, {'linux': 1}, {'mac': '0'}, 'windows', [1, 0]):
        try:
            changes({'family_info': {'os_compatible': bad}})
        except ValueError:
            pass
        else:
            raise AssertionError('Accepted os_compatible %r' % (bad,))


if __name__ == '__main__':
    test_combined()
    test_menu_flags()
    test_studio_fields()
    test_family_info()
    print('Passed combined platform flags, the menu cache, Studio fields and family_info validation')
