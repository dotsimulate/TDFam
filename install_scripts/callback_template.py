# OpFam Callbacks Template
#
# All callbacks receive an info dict. Pre-action callbacks can:
#   1. Return True/False/None to control flow
#   2. Modify info dict keys to change what gets acted on
#
# Modified info keys are passed through to the caller, so changing
# info['lookupName'] in onPlaceOp will place a different operator.

def onPreInstall(info):
	"""Called before the family is installed into the registry."""
	pass

def onPostInstall(info):
	"""Called after the family is installed into the registry."""
	pass

def onPreUninstall(info):
	"""Called before the family is uninstalled from the registry."""
	pass

def onPostUninstall(info):
	"""Called after the family is uninstalled from the registry."""
	pass

def onFilterMenu(info):
	"""
	Called when OP Create opens from a wire, to show which operators fit it.
	The others are greyed out.

	info keys:
		source (str) - 'output' when the wire comes out of an operator, 'input' when it goes in
		connectTo (str) - family at the other end, like 'TOP' or a custom family
		op - the operator the wire belongs to, or None
		opTypes (list) - every operator type in the menu

	Return: a list of the types that fit, or None for all of them

	Example:
		# if info['connectTo'] == 'CHOP':
		#     return ['audio_filter', 'audio_delay']
	"""
	return None

def onPlaceOp(info):
	"""
	Called before placing an operator from the TAB menu.

	info keys:
		lookupName (str) - operator name, MODIFIABLE to swap operator
		panelValue (int) - click position

	Return: True = place, False = cancel+close, None = ActionOp (keep menu)

	Example - swap operator:
		if some_condition:
			info['lookupName'] = 'alternative_operator'
		return True
	"""
	return True

def onPostPlaceOp(info):
	"""
	Called after operator placement.

	info keys:
		clone - the placed operator
	"""
	pass

def onSupportDot(info):
	"""
	Example callback for a manifest pop_menu item.

	In family_info:
		"PopMenu": [
			{"label": "Support", "callback": "onSupportDot"}
		]

	Or in OpInfo:
		"pop_menu": [
			{"label": "Support", "callback": "onSupportDot"}
		]

	info keys:
		family - family name
		opType - OP Create menu op type
		opLabel - OP Create menu label
		item - clicked menu item label
		menuEntry - original pop_menu entry dict
		scope - 'family' for family_info.PopMenu, 'operator' for OpInfo.pop_menu
	"""
	pass

def onPreStub(info):
	"""
	Called before stubbing an operator.

	info keys:
		comp - the operator to stub, MODIFIABLE

	Return: True = proceed, False = skip this operator
	"""
	return True

def onPostStub(info):
	"""
	Called after stubbing an operator.

	info keys:
		stub - the stub component
		original - the original component
	"""
	pass

def onCaptureExtraInfo(info):
	"""
	Called before stub/update to capture arbitrary data for later restoration.

	info keys:
		comp - the operator about to be stubbed/updated (full access)
		scenario (str) - 'stub' or 'update'

	Return: a dict of data to preserve, or None for nothing.
	This dict is passed as 'extraInfo' in onPostReplace/onPostUpdate.
	Setting info['returnValue'] has no effect: the value the hook returns replaces it.

	Example:
		# return {
		#     'customState': info['comp'].op('state').text,
		#     'userData': info['comp'].fetch('myData', None),
		# }
	"""
	pass

def onPreReplace(info):
	"""
	Called before replacing a stub with the real operator.

	info keys:
		stub - the stub to replace, MODIFIABLE

	Return: True = proceed, False = skip this stub
	"""
	return True

def onPostReplace(info):
	"""
	Called after replacing a stub with the real operator.

	info keys:
		newComp - the restored operator
		stub - the original stub (about to be destroyed)
		extraInfo (dict) - data captured by onCaptureExtraInfo, or {}

	Example:
		# extra = info['extraInfo']
		# if extra.get('customState'):
		#     info['newComp'].op('state').text = extra['customState']
	"""
	pass

def onPreUpdate(info):
	"""
	Called before updating an operator to a new version.

	info keys:
		oldComp - the existing operator
		master - the new master to update from, MODIFIABLE

	Return: True = proceed, False = skip this operator
	"""
	return True

def onPostUpdate(info):
	"""
	Called after updating an operator to a new version.

	info keys:
		newComp - the updated operator
		extraInfo (dict) - data captured by onCaptureExtraInfo, or {}

	Example:
		# extra = info['extraInfo']
		# if extra.get('customState'):
		#     info['newComp'].op('state').text = extra['customState']
	"""
	pass

def onPreserveSpecialParams(info):
	"""
	Called during update/replace to preserve custom parameters.

	info keys:
		newComp - the new operator
		source - the old operator or stored params dict
	"""
	pass

def onCaptureChildrenParams(info):
	"""
	Called after capturing children params during stubbing.
	Modify children_data in place to add/remove entries.

	info keys:
		comp - the operator being stubbed
		children_data (dict) - captured params by relative path, MODIFIABLE
	"""
	pass

def onDeployManifest(info):
	"""
	Called for each operator COMP after its manifest is deployed/updated.

	info keys:
		comp - the operator COMP that received the manifest
		opType (str) - the operator type
		OpInfo (dict) - validated operator info
		ParRetain (dict) - parameter retention rules
		Shortcuts (dict) - keyboard shortcut mappings
	"""
	pass
