"""
Hooks for the Release page of TDXFam studio. Delete the ones you do not need.

The steps of a release are fixed, a hook adds to one of them. Every hook gets a dict:

	family      the family COMP in your project
	name        name of the family
	error       error(where, text) stops the release
	warning     warning(where, text) has to be accepted on the page

Returning False or raising an exception stops the release. A hook cannot take away a problem
that was found, and the packed files are checked after your last change.
"""


def onCheck(info):
	"""Your own rules. Only reads.

	operators   list of dicts with type, label, summary, group, words, link, version, help
	"""
	# for operator in info['operators']:
	# 	if not operator['summary']:
	# 		info['error'](operator['type'], 'Every operator needs a summary.')


def onClean(info):
	"""Change the copy that is released. It does not cook, and your project is not affected.

	comp        the copy of the family
	operators   {type: copy of the operator}
	"""


def onPlan(info):
	"""Called when the copy was compared with the last release.

	plan        version, suggested, last, operators: list of dicts with type, change, version,
	            suggested, last. Change the suggested versions to use your own scheme.
	"""


def onVerify(info):
	"""Look at what was packed, after it was loaded again. Nothing is on the disk yet.

	comp        the loaded family
	package     the loaded Package COMP, the same as comp if the family is released alone
	operators   {type: loaded operator}
	files       names of the files
	"""


def onWritten(info):
	"""The files are in the release folder. Upload them from here, for example.

	folder      folder with the files
	files       names of the files
	record      what is kept about this release
	"""


def onReleased(info):
	"""Called when the release is marked as released, before your project gets the new versions.

	folder, files, record   as in onWritten
	"""
