"""Family data layout for Studio packages and the follow-up development migration."""

from __future__ import annotations

import hashlib

INFO = 'TDXFam_Info'
INFO_HELP = ('Holds family_info, settings, group_mapping, label_replacements and os_incompatible. '
             'When empty the family uses the DATs inside it.')
POSITIONS = {'family_info': (0, 0), 'settings': (200, 0), 'group_mapping': (400, 0),
             'label_replacements': (200, -200), 'os_incompatible': (400, -200)}
# Stock v1.0.1 TDX template. Never replace custom code to upgrade a template.
STOCK_CONFIG = 'ba76538fb097dccd387d9979df1fcc46957fe5382f1731282aaa732eeb026601'
STOCK_WATCH = 'dfbe51bee373cb3d6550c011a80968ccf75cc8b30945a15e8ae3b37198077ba4'


def _hash(dat: DAT) -> str:
	lines = dat.text.split("Info Header End'''")[-1].splitlines()
	body = '\n'.join(line.rstrip() for line in lines if line.strip() and not line.lstrip().startswith('#'))
	return hashlib.sha256(body.encode()).hexdigest()


def check_info(family: COMP, config: DAT, watch: DAT, refused: type) -> COMP | None:
	"""The only existing sibling we can use is one the family explicitly owns."""
	par = family.par['Infocomp']
	if par is not None and (par.style != 'COMP' or par.mode != ParMode.CONSTANT):
		raise refused('Keep the Info COMP parameter in constant mode before moving family data.')
	linked = par.eval() if par is not None else None
	if linked is None and par is not None and par.val:
		raise refused('The Info COMP on %s is missing. Restore the link before moving data.' % family.path)
	if linked is not None and (linked == family or linked.parent() != family.parent()):
		raise refused('The Info COMP must be a sibling of %s.' % family.path)
	if linked is None and family.parent().op(INFO) is not None:
		raise refused('%s is occupied. No family data was replaced.' % family.parent().op(INFO).path)
	for path, module, stock in (('src/config_system', config, STOCK_CONFIG), ('config_datexec_dat', watch, STOCK_WATCH)):
		dat = family.op(path)
		if dat is None or not dat.isDAT:
			raise refused('The template is missing %s.' % path)
		if _hash(dat) != _hash(module) and _hash(dat) != stock:
			raise refused('%s has custom code. Use a stock TDXFam_create template to keep those edits safe.' % dat.path)
		if _hash(dat) != _hash(module) and dat.par['file'] is not None and dat.par.file.eval():
			raise refused('Reload the linked file on %s before moving family data.' % dat.path)
	for name in POSITIONS:
		for owner in (family, linked) if linked else (family,):
			dat = owner.op(name)
			if not dat or not dat.isDAT or (name != 'family_info' and not dat.isTable):
				raise refused('Missing or incompatible %s in %s.' % (name, owner.path))
			if owner == family and dat.par['file'] is not None and dat.par.file.eval():
				raise refused('The %s DAT has a file link. Keep it inside the family or unlink it first.' % name)
	return linked


def annotate(owner: COMP, name: str, title: str, children: list) -> None:
	"""Copy the stock annotation without stealing keyboard focus."""
	master = getattr(op, 'TDAnnotate', None)
	if not children or not master or not master.op('annotate'):
		return
	box = owner.copy(master.op('annotate'), name=name)
	box.utility = True
	box.par.Titletext = title
	box.nodeX = min(c.nodeX for c in children) - 70
	box.nodeY = min(c.nodeY for c in children) - 70
	box.nodeWidth = max(c.nodeX + c.nodeWidth for c in children) - box.nodeX + 70
	box.nodeHeight = max(c.nodeY + c.nodeHeight for c in children) - box.nodeY + 170


def attach_info(studio: COMP, family: COMP, spot: tuple, refused: type) -> COMP:
	"""Create from the original values once. Replaying only updates wiring and stock code."""
	config, watch = studio.op('FamilyConfig'), studio.op('FamilyWatch')
	if config is None or watch is None:
		raise refused('Run scripts/migrations/studio_authoring.py to install the Studio family editor.')
	linked = check_info(family, config, watch, refused)
	owner = linked or family.parent().create(baseCOMP, INFO)
	try:
		if not linked:
			owner.nodeX, owner.nodeY = spot
			owner.comment = 'Edit these DATs here or in Studio. Callbacks can use ExportConfig and ImportConfig.'
			for name, position in POSITIONS.items():
				dat = owner.copy(family.op(name), name=name)
				dat.nodeX, dat.nodeY = position
				dat.expose = True
				dat.tags.clear()
				if config.module.contents(dat) != config.module.contents(family.op(name)):
					raise refused('The copy of %s lost data.' % name)
			annotate(owner, 'family_data', 'Family settings', owner.children)
		for path, module in (('src/config_system', config), ('config_datexec_dat', watch)):
			dat = family.op(path)
			if _hash(dat) != _hash(module):
				dat.text = module.text
		par = family.par['Infocomp']
		if par is None:
			page = family.par.Opcomp.page
			par = page.appendCOMP('Infocomp', label='Info COMP', replace=False)[0]
			par.order = family.par.Opcomp.order - 0.5
			par.help = INFO_HELP
		if not linked:
			par.val = family.relativePath(owner)
		if par.eval() != owner:
			raise refused('The family could not resolve its Info COMP.')
		watcher = family.op('config_datexec_dat')
		expr = ("' '.join((parent().par.Infocomp.eval() or parent()).path + '/' + n for n in %r)"
		        % (tuple(POSITIONS),))
		if watcher.par.dat.expr != expr:
			watcher.par.dat.expr = expr
		watcher.par.dat.mode = ParMode.EXPRESSION
		for name in POSITIONS:
			# Retain a hidden, readable fallback for old registries and detached .tox files.
			family.op(name).expose = False
		return owner
	except Exception:
		if not linked:
			if family.par['Infocomp'] is not None and family.par.Infocomp.eval() == owner:
				family.par.Infocomp = ''
			owner.destroy()
		raise
