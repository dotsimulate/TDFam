"""Discover authoring and distributed TDFam / TDXFam families without changing them.

The bundled registry identifies the runtime to ship. The registry that currently
owns the family provides its editing API. Those two can legitimately differ.
"""

import hashlib

REGISTRIES = ('TDXFamRegistry', 'TDFamRegistry', 'OpFamRegistry')
PACKAGE_HELP = ('The COMP Studio releases as one .tox. Choose an ancestor to include its contents. '
                'The release keeps a relative reference. When empty, sibling masters or callbacks '
                'identify a package. Otherwise Studio releases the family itself.')
_OLD_PACKAGE_HELP = ('The COMP the studio releases as one .tox. Empty: the family itself. Point it at a COMP the '
                     'family is inside of to release that COMP, with your other tools or families beside the '
                     'family; then only references outside of it are problems. It is cleared in the release.')
# Stock template reset scripts, ignoring Private Investigator headers, comments and blank lines.
# A developer's own pre_release must still run normally. scripts/tests/release_scripts.py checks
# that the current ones are here.
TEMPLATE_RESETS = {
	'50e5af0d23284bc49b948dfce018473695dc264d5266021483f8a8adbfa52ed0',  # shipped 0.9.0 / 0.9.1
	'b9c19c066575c37145d85e2cdd4337a1ae4c2b09054d37611f8c9005000e5ed3',  # 0.9
	'3124dbd50e1fc01a4e1951f5b15793bb8c9f7855ab255f6982d8ffcf46016a5b',  # 1.0
	'151ec6126d7348546c4a1c097a5808589f54525e987c8a0e5025c7bb42b80382',  # TDX
	'57daa6b8bbdd1d5cb314cd5fa0b221b1de6277d190c614f843fba7657e8aae63',  # Info COMP
	'85e0cd08f5d4a1be9b0226c86fe18e0c388925637b2d05c3b46c4d597b304bd6',  # drops file links
	'296ff2a134138f2019d7ba8178e98c87c3615230a83385c4baa68d0df706fd52',  # clears the data of the family
}


def update_package_help(par):
	"""Refresh stock help on new or staged families. Preserve the author's own help."""
	if par is not None and (not par.help or par.help == _OLD_PACKAGE_HELP):
		par.help = PACKAGE_HELP


def _body(script):
	body = script.text.split("Info Header End'''")[-1]
	return '\n'.join(line.rstrip() for line in body.splitlines() if line.strip() and not line.lstrip().startswith('#'))


def factory_reset(script):
	return script is not None and hashlib.sha256(_body(script).encode('utf-8')).hexdigest() in TEMPLATE_RESETS


def detach_template(family):
	"""Only on a staging copy. A template's own release script would reset the family to URFAM."""
	script = family.op('pre_release')
	if not factory_reset(script):
		return False
	script.destroy()
	registry = family.op(registry_name(family))
	reset = registry.op('pre_release') if registry else None
	if reset is not None and _body(reset) in (
			'parent().customPages[1].destroy()',
			"internal = op('internal_pars')\nfor _par in internal.customPars:\n    _par.val = False\n"
			'parent().customPages[1].destroy()\nme.destroy()',
			"for dat in parent().findChildren(type=DAT):\n"
			"    if dat.par['file'] is not None and dat.par['syncfile'] is not None:\n"
			"        dat.par.syncfile = False\n        dat.par.file = ''\n"
			"internal = op('internal_pars')\nfor _par in internal.customPars:\n    _par.val = False\n"
			'parent().customPages[1].destroy()\nme.destroy()'):
		reset.destroy()
	for comp in (family, registry):
		internal = comp.op('internal_pars') if comp else None
		for par in internal.customPars if internal else ():
			if par.isToggle:
				par.val = 0
		for page in comp.customPages if comp else ():
			if page.name == 'Version Ctrl':
				page.destroy()
				break
	return True


def sync_callbacks(family):
	"""Earlier installers cache this pointer at startup, even when the DAT changes."""
	target = family.par.Callbackdat.eval()
	if getattr(family.ext.OpFamExt, 'callbackDat', target) != target:
		family.ext.OpFamExt.callbackDat = target
		if hasattr(family.ext.OpFamExt, 'InvalidateCallbackCache'):
			family.ext.OpFamExt.InvalidateCallbackCache()


def registry_name(comp):
	"""The actual bundled registry, including families maintained on the old runtime."""
	if comp is None or not comp.valid or not comp.isCOMP or comp.par['Family'] is None or comp.par['Install'] is None:
		return ''
	return next((name for name in REGISTRIES if comp.op(name)), '')



def registry_problem(comp):
	"""Why the registry inside a TDX family or template cannot run, or ''. A .tox saved from the
	source project holds an empty COMP that only fills itself from the files beside it."""
	registry = comp.op('TDXFamRegistry') if comp is not None else None
	if registry is None:
		return 'It has no TDXFamRegistry inside.'
	return '' if registry.op('OpFamRegistryExt') else 'The TDXFamRegistry inside it is empty.'


def is_family(comp):
	# .ext searches ancestors. An operator inside a family must never be treated as its owner.
	return bool(registry_name(comp) and getattr(getattr(comp.ext, 'OpFamExt', None), 'ownerComp', None) == comp)


def is_legacy(comp):
	return is_family(comp) and registry_name(comp) in REGISTRIES[1:]


def registries():
	"""Active registry first. Older projects can still have more than one live registry."""
	found = []
	for registry in [getattr(op, 'FAMREGISTRY', None)] + [op('/sys/' + name) for name in REGISTRIES]:
		if (registry is not None and registry.valid and registry not in found
				and hasattr(registry, 'RegisteredFams') and hasattr(registry, 'InstalledFams')
				and 'LegacyCompatibility' not in registry.tags):
			found.append(registry)
	return found


def catalog():
	"""One entry per COMP path. Registration alone is enough to offer Install."""
	found = {}
	for registry in registries():
		for installed, owners in ((True, registry.InstalledFams), (False, registry.RegisteredFams)):
			for name, family in owners.items():
				if not is_family(family):
					continue
				if family.path not in found or (installed and not found[family.path]['installed']):
					found[family.path] = dict(name=name, family=family, registry=registry, installed=installed)
	return found


def contains(parent, child):
	return child == parent or child.path.startswith(parent.path.rstrip('/') + '/')


def _can_wrap(comp):
	if comp is None or not comp.valid or not comp.isCOMP or comp.path == '/':
		return False
	return comp.path.startswith('/sys/quiet/') or comp.path.split('/')[1] not in ('ui', 'sys', 'local')


def declared(family):
	par = family.par['Packagecomp']
	return par.eval() if par is not None else None


def references(family):
	"""Only the TDX family runtime owns an Info COMP. Older authors may use that parameter name."""
	for name in ('Opcomp', 'Callbackdat', 'Infocomp'):
		par = family.par[name]
		if par is None:
			continue
		if name == 'Infocomp' and (par.style != 'COMP' or not family.op('TDXFamRegistry')):
			continue
		yield name, par


def package_of(family):
	"""An explicit package wins. Sibling masters, callbacks or data identify older wrappers.

	A standalone family can live in any network. An operator folder on disk and the
	mere presence of a child family are never evidence that its parent should ship.
	"""
	package = declared(family)
	if package is not None:
		return package
	parent = family.parent()
	if not _can_wrap(parent):
		return family
	for _, par in references(family):
		target = par.eval()
		if target is not None and target.parent() == parent and target != family:
			return parent
	return family


def resolve(comp, refused, known=None):
	"""Resolve a family or its wrapper. Never let installation order break a tie."""
	if comp is None or is_family(comp) or not _can_wrap(comp):
		return comp
	found = {}
	for entry in (catalog() if known is None else known).values():
		family = entry['family']
		if contains(comp, family) and package_of(family) == comp:
			found[family.path] = family
	# An unregistered release may have no Packagecomp at all. Only inspect direct
	# children for the old shape, and specifically marked descendants for deep packages.
	for family in comp.findChildren(type=COMP, maxDepth=1) + comp.findChildren(type=COMP, parName='Packagecomp'):
		if family.path not in found and is_family(family) and package_of(family) == comp:
			found[family.path] = family
	if len(found) > 1:
		raise refused('%s contains several families. Choose one directly in Family (%s).'
		              % (comp.path, ', '.join(sorted(found))))
	return next(iter(found.values()), comp)


def protected():
	"""Packages and any masters kept outside them, including uninstalled families."""
	for entry in catalog().values():
		family = entry['family']
		package = package_of(family)
		if not _can_wrap(package) or not contains(package, family):
			package = family
		yield package
		for name, par in references(family):
			if name == 'Callbackdat':
				continue
			target = par.eval()
			if target is not None and target.path != '/' and not contains(package, target):
				yield target


def workspace(network, studio, refused, extra=()):
	"""Working copies must stay outside the package, including sibling masters and callbacks."""
	if network is None or not network.isCOMP:
		raise refused('Open a network outside the package and Studio.')
	for owner in (studio, *extra, *protected()):
		if owner is not None and contains(owner, network):
			raise refused('%s is inside %s. Open a network outside the package and Studio.'
			              % (network.path, owner.path))
