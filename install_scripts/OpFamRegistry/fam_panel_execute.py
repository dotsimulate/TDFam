# me - this DAT
# panelValue - the PanelValue object that changed
# prev - the previous value of the PanelValue object that changed
# Make sure the corresponding toggle is enabled in the Panel Execute DAT.
#
# This script is deployed to /ui/dialogs/menu_op/{family}_panel_execute
# Family name is derived dynamically from the script's own name.

import ctypes

def _get_family():
	"""Get current family from TAB menu context."""
	current_op = op('/ui/dialogs/menu_op/current')
	return current_op[0,0].val if current_op else ''

def _get_installer(family=None):
	"""Get the installer component for this family via the Registry."""
	if not family:
		family = _get_family()
	registry = getattr(op, 'FAMREGISTRY', None)
	if registry and family in registry.InstalledFams:
		return registry.InstalledFams[family]
	return None

def _cell(table, row, col):
	"""Cell text, or '' when the column is missing."""
	cell = table[row, col]
	return cell.val if cell is not None else ''

def _resolve_row(panelValue):
	"""Return (table, row) for the operator the user picked, or (None, -1).

	The node table draws nodetable/node_detail one row per cell, so cell id N
	is row N+1: the same lookup TD's own create_node uses (set line = `$id+1`).
	Reading the drawn table keeps the mapping right whatever stages run after
	inject_opfam_registry, and needs no column or group arithmetic.

	panelValue -8358 is the Enter key from the search field. The best match is
	row 1 of nodetable/destil, found in node_detail by name and family (the
	same name can exist in more than one family).
	"""
	nodetable = parent.OPCREATE.op('nodetable')
	table = nodetable.op('node_detail') or nodetable.op('inject_opfam_registry')
	if not table or table.numRows < 2:
		return None, -1

	value = int(getattr(panelValue, 'val', panelValue))

	if value == -8358:  # ENTER key
		destil = nodetable.op('destil')
		if not destil or destil.numRows < 2:
			return None, -1
		name = _cell(destil, 1, 'name')
		family = _cell(destil, 1, 'family')
		if not name or _cell(destil, 1, 'score') == '0':      # nothing matches the search and the wire
			return None, -1
		for row in range(1, table.numRows):
			if _cell(table, row, 'name') == name and (not family or _cell(table, row, 'family') == family):
				return table, row
		return None, -1

	row = value + 1
	if row < 1 or row >= table.numRows or not _cell(table, row, 'name'):
		return None, -1
	return table, row

def onOffToOn(panelValue):
	return

def whileOn(panelValue):
	return

def onOnToOff(panelValue):
	return

def whileOff(panelValue):
	return

def onValueChange(panelValue, prev):
    if panelValue == -1:
        return

    # Skip placement on right-click — let panelexec3 handle the pop menu
    nodetable = parent.OPCREATE.op('nodetable')
    if nodetable and nodetable.panel.rselect:
        return

    table, target_index = _resolve_row(panelValue)
    if table is None:
        return

    # The row's family column says whose operator it is. Rows of TD's own
    # families are created by TD's create_node, not here.
    family = _cell(table, target_index, 'family') or _get_family()
    installer = _get_installer(family)
    if not installer:
        return

    display_name = table[target_index, 'name'].val
    # normalized_name = display_name.lower().replace(' ', '_')

    # PlaceOp hook - returns dict with:
    #   returnValue: True = place, False = cancel+close, None = ActionOp
    #   lookupName: the callback can change it to place another operator of the family
    #   'nohook' string if no hook method exists

    lookup_name = display_name.lower().replace(' ', '_')
    result = op.FAMREGISTRY.CallHook(family, '_PlaceOp', panelValue, lookup_name)

    if isinstance(result, dict):
        should_place = result.get('returnValue', True)
    else:
        should_place = result if result != 'nohook' else True

    if should_place is False:
        parent.OPCREATE.par.winclose.pulse()
        return
    if should_place is None:
        # ActionOp - don't place, keep menu open
        return

    # Manage op clone before placement
    # Validates registry, acts on op name, color
    opType = table[target_index, 'opType'].val
    swapped = result.get('lookupName') if isinstance(result, dict) else None
    if isinstance(swapped, str) and swapped and swapped != lookup_name:
        # onPlaceOp chose another operator of the family
        opType = display_name = swapped
    clone = op.FAMREGISTRY.ext.OpFamRegistryExt.manageOpClone(family, opType, display_name)
    if clone is None:
        # The family has no such operator. manageOpClone has said so
        parent.OPCREATE.par.winclose.pulse()
        return

    # Place OP
    placed = ui.panes.current.placeOPs([clone],inputIndex=0,outputIndex=0)

    parent.OPCREATE.par.winclose.pulse()
    op.FAMREGISTRY.CallHook(family, '_PostPlaceOp', clone)
