"""
TDXFam studio: edit the metadata of an operator family.

Point the Family parameter at a family COMP and pulse Open. The panel shows a web page
in the webBrowser COMP. The Web Server DAT serves the page and talks JSON with it over
a WebSocket on the same port, so the same page also works in a normal browser. All
reading and writing of the family is in OperatorStore.

From the page: edit, undo, open, compare, promote, previous, remove, editcopy, candidate, newcomp, add,
               source, download, choosefile, newfamily, migrate, savesettings, editcallbacks, definecallback, moveinfo,
               manifest, savemanifest, replacement, overwrite, dropchoice,
               follow, link, unlink, update, release, prepare, write, released, showrelease, createhooks, moveoperators,
               unwire, install, releasefolder, refresh, family, locate, paste, copy, ping.
A refused message answers with a `result` that says what to do, and with a `fix` when one
button can do it: see EditRefused.
To the page:   snap (everything), parameters, copies, comparison, candidate, show, result, notice, removal,
               release (folder, hooks and records), plan (what would be released),
               source (the release of TDXFam_create), familyplan, familymade, migrationplan,
               clipboard, denied, pong. Each carries `page`, the version of the page the studio serves now.

Two programs can listen on one port, and TouchDesigner reports no error for the second. The page
of the second would then talk to the first, which refuses it. So the studio asks its own port a
question after its server started, see checkPort, and says so when another program answers.

An operator or a parameter dropped on the panel, or on the button in the main menu bar, opens on
every connected page. A drop itself changes nothing in the family.
"""

import json
import os
import secrets
import socket
import webbrowser
import zlib
from html import escape
from urllib.parse import quote

UNDO_NAME = 'TDXFam studio edit'
RELEASE_FOLDER = 'releases'      # offered when the Release Folder is empty


REMOVED = '.removed'
PORT_CHECK = '/port-check'       # what the studio asks its own port, see checkPort
PORT_ERROR = 'TDXFam studio: port'      # how the error on the COMP starts, to clear only that one
AWAIT_FRAMES = 30                # between two looks at a family that waits for its registry
AWAIT_CHECKS = 240               # then the page keeps its message until it is refreshed


def on_remove_undo(is_undo, info):
	"""ui.undo callback of RemoveOperator: puts the renamed files back, or takes them away again."""
	for path, removed in info['files']:
		source, target = (removed, path) if is_undo else (path, removed)
		if os.path.exists(source) and not os.path.exists(target):
			os.replace(source, target)
	if info['studio'].valid:
		info['studio'].ext.StudioExt.afterFamilyChange(info['family'])


def on_undo(is_undo, info):
	"""ui.undo callback. Looks the extension up again, it may have been reinitialized."""
	if info['studio'].valid:
		info['studio'].ext.StudioExt.restoreChanges(info['changes'], is_undo)


def _tab_color(family):
	"""The family's OP Create tab color as [r, g, b] from 0 to 1, or None if it can't be read."""
	pars = [family.par[name] for name in ('Colorr', 'Colorg', 'Colorb')]
	if any(par is None for par in pars):
		return None
	try:
		return [min(1.0, max(0.0, float(par.eval()))) for par in pars]
	except (TypeError, ValueError):
		return None


class StudioExt:

	def __init__(self, ownerComp):
		self.ownerComp = ownerComp
		self._lastChanges = None      # of the last edit, for the Undo link on the page
		self._selectedFamily = None   # operator ids can repeat in different families
		self._waitingDrop = None      # dropped before a page was connected
		self._droppedPars = {}        # row id -> [(path inside the master, name)], listed on its page
		self._sourceState = None      # what is known about the release of TDXFam_create, see FamilySource
		self._studioUpdate = None     # independent of New Family, initialized by the About page
		self._website = None          # the address of the website, looked up the first time it is opened
		self._fileDigests, self._firstSeen = {}, {}
		self._portCheck = None        # the question to the own port that waits for its answer, see checkPort
		self._portProblem = ''        # why the page cannot be reached on this port
		self._awaited = None          # [family path, checks left] while the page shows that a family waits
		run('args[0].ext.StudioExt.ensureMenuButton() if args[0].valid else None', ownerComp, delayFrames=5)
		# A problem found before this code was loaded again is still on the panel
		run('args[0].ext.StudioExt.checkPort() if args[0].valid else None', ownerComp, delayFrames=30)

	def onDestroyTD(self):
		if self._menuButton:
			self._menuButton.removePlain(self.ownerComp)

	__delTD__ = onDestroyTD      # TD 2023 calls this name on reinit and deletion

	@property
	def _menuButton(self):
		dat = self.ownerComp.op('MenuButton') if self.ownerComp.valid else None
		return dat.module if dat else None

	def ensureMenuButton(self):
		if self.ownerComp.op('menubar/button'):      # not there until the migration has run
			self._menuButton.ensure(self.ownerComp)

	@property
	def _server(self):
		return self.ownerComp.op('webserver')

	@property
	def _module(self):
		return self.ownerComp.op('OperatorStore').module

	@property
	def _layout(self):
		dat = self.ownerComp.op('FamilyLayout')
		if dat is None:
			raise self._module.EditRefused('Studio is missing FamilyLayout. Update Studio and try again.')
		return dat.module

	def _families(self):
		"""Installed families by name for the placed-operator API. Refuse ambiguous tags."""
		owners = {}
		for item in self._layout.catalog().values():
			if item['installed']:
				name = item['name']
				owners[name] = None if name in owners else item['family']
		return {name: owner for name, owner in owners.items() if owner is not None}

	def _familyFor(self, comp, known=None):
		return self._layout.resolve(comp, self._module.EditRefused, known)

	def _awaitInstall(self, family):
		"""A family installs after the page asked, at project start for one. Look again for a while."""
		if getattr(self, '_awaited', None) is None:
			self._awaited = [family.path, AWAIT_CHECKS]
			run('args[0].ext.StudioExt.sendWhenInstalled() if args[0].valid else None', self.ownerComp,
			    delayFrames=AWAIT_FRAMES)

	def sendWhenInstalled(self):
		"""Send the page its state once the family it waits for is installed. Gives up after AWAIT_CHECKS."""
		awaited, self._awaited = getattr(self, '_awaited', None), None
		if not awaited:
			return
		path, left = awaited
		entry = self._layout.catalog().get(path)
		if entry and entry['installed']:
			self._broadcast(self._snapshot())
		elif left > 1:
			self._awaited = [path, left - 1]
			run('args[0].ext.StudioExt.sendWhenInstalled() if args[0].valid else None', self.ownerComp,
			    delayFrames=AWAIT_FRAMES)

	def _store(self, family=None, known=None):
		"""Direct editing uses the registry that owns this family, regardless of template generation."""
		refused = self._module.EditRefused
		if family is None:
			family = self.ownerComp.par.Family.eval()
		elif isinstance(family, str):
			family = op(family)
		known = self._layout.catalog() if known is None else known
		if family is None:
			raise refused('Choose a family above or point the Family parameter at a family or its package.')
		family = self._familyFor(family, known)
		if not self._layout.is_family(family):
			raise refused('%s is not a family or a package. Choose a TDFam or TDXFam family.' % family.path)
		item = known.get(family.path)
		if not item or not item['installed']:
			if family.par.Install.eval():
				self._awaitInstall(family)
				raise refused('%s is waiting for its registry. Check its installation and refresh Studio.' % family.path)
			raise refused('%s is not installed.' % family.path,
			              {'type': 'install', 'path': family.path, 'label': 'Install %s' % family.par.Family.eval()})
		self._layout.sync_callbacks(family)
		return self._module.OperatorStore(family, self.ownerComp.op('OperatorCompare').module,
		                                  self.ownerComp.op('OperatorRetain').module, self.ownerComp.op('OperatorFile').module,
		                                  item['registry'], self._layout)

# region Public

	def Open(self):
		"""Start the server if needed and open the studio in its own window."""
		self.ownerComp.par.Active = True
		if self._portProblem:
			self.checkPort()      # the other program may be gone by now
		self.ownerComp.op('window').par.winopen.pulse()

	def OpenInBrowser(self):
		"""Start the server if needed and open the studio in the default browser."""
		self.ownerComp.par.Active = True
		run('args[0].ext.StudioExt.launchPage()', self.ownerComp, delayFrames=10)

	def Check(self):
		"""Return {operator type: [problem, ...]} for every operator with problems."""
		return {row['type']: [text for _, text in row['problems']]
		        for row in self._store().Operators() if row['problems']}

	def Compare(self, comp):
		"""
		How a placed operator of any installed family differs from its master, or from its file
		if it ships as one. Changes nothing.

		Returns {'copy', 'master', 'differences', 'notes', 'masterChanged', 'stamp', 'file'}, see
		OperatorStore.Compare. Raises EditRefused when there is nothing to compare with.
		"""
		store, target = self._placed(comp)
		return store.Compare(target)

	def Promote(self, comp, take=(), leave=(), force=False, version=''):
		"""
		Make a placed operator the new master of its type. The copy gives its insides,
		definitions and extensions, the master keeps its starting values, retained content,
		manifest and help. Other placed copies stay as they are, see UpdateCopies().

		For an operator that ships as a file, the file is the master. Without a version it is
		replaced, with one like 1.2.0 the operator goes into a new file beside it.

		take     ids of differences from Compare() to take from the copy as well
		leave    ids of differences to leave as they are in the master
		force    also if the master was changed since this copy was taken
		version  only for a file. A release sets the versions of embedded operators

		The old master or file is kept for RestorePrevious(). Returns notes. Raises EditRefused
		with the reason, and then nothing was changed.
		"""
		store, target = self._placed(comp)
		found = store.Compare(target)
		if found['masterChanged'] == 'yes' and not force:
			master = 'file' if found['file'] else 'master'
			raise self._module.EditRefused(
				'The %s was changed since this copy was taken. This would drop those changes.' % master,
				{'force': True, 'label': '%s anyway, drop them' % ('Save' if found['file'] else 'Promote')})
		promoter, followers = self._promoter(store), self._link(store).Followers(target)
		kind, source = store.SourceOf(store.TypeOfCopy(target))
		if kind == 'file':
			source, notes = source.Save(promoter, target, found['differences'], take, leave, version)
		elif version:
			raise self._module.EditRefused('The version of an embedded operator is set by a release.')
		else:
			notes = promoter.Promote(source, target, found['differences'], take, leave)
			source = store.MasterOf(target)
		# The copies that follow have the same insides, so they are up to date as well
		with store.Opened(kind, source) as master:
			for comp in [target] + followers:
				if version:
					self.ownerComp.op('FamilyRelease').module.stamp(comp, version, str(store.family.par.Version.eval()))
				promoter.MarkBase(comp, master)
		self._mastersChanged()
		return notes

	def RestorePrevious(self, op_type, family=None):
		"""Swap the master or file of a type with the one before the last Promote. Call it again to swap back."""
		store = self._store(family)
		kind, source = store.SourceOf(op_type)
		if kind == 'file':
			source.RestorePrevious()
		else:
			self._promoter(store).RestorePrevious(op_type)
		self._mastersChanged()

	def RemoveOperator(self, op_type, family=None, confirm=False):
		"""
		Take an operator out of the family. Without confirm nothing changes and the result says
		what would happen: {'type', 'masters', 'files', 'copies'}. With confirm the embedded master
		is deleted, and its .tox files in the operator folder, with their JSON, are renamed to
		<name>.removed, so the family does not see them any more. Placed copies stay as they are,
		without a master. Ctrl+Z in TouchDesigner brings everything back. Returns the description.
		"""
		store = self._store(family)
		op_type = str(op_type)
		wanted = op_type.lower()
		masters = [m for m in store._masters() if store._type_of(m).lower() == wanted]
		files = []
		root = store.ext.Properties.get('operators_folder') or ''
		folder = os.path.join(project.folder, root) if root else ''
		if folder and os.path.isdir(folder):
			for directory in [folder] + [e.path for e in os.scandir(folder) if e.is_dir()]:
				for filename in sorted(os.listdir(directory)):
					if filename.endswith('.tox') and store._file_name(filename).lower() == wanted:
						tox = os.path.join(directory, filename)
						files += [p for p in (tox, tox[:-len('.tox')] + '.json') if os.path.isfile(p)]
		if not masters and not files:
			raise self._module.EditRefused('%s has no operator %s.' % (store.name, op_type))
		copies = sorted(c.path for c in store.ext.FindOps() if c.isCOMP and store._type_of(c).lower() == wanted)
		def shown(path):
			# Inside the project relative to it, anywhere else in full
			try:
				relative = os.path.relpath(path, project.folder)
			except ValueError:    # another drive
				relative = '..'
			return (path if relative.startswith('..') else relative).replace('\\', '/')
		described = {'type': op_type, 'masters': [m.path for m in masters], 'files': [shown(p) for p in files],
		             'copies': copies}
		if not confirm:
			return described
		promoter = self._promoter(store)
		kept = promoter.shelf(False).op(promoter._slot(op_type)) if promoter.HasPrevious(op_type) else None
		moves = [(path, self._freeName(path + REMOVED)) for path in files]
		ui.undo.startBlock('Remove %s from %s' % (op_type, store.name))
		try:
			for master in masters + ([kept] if kept else []):
				master.destroy()
			done = []
			try:
				for path, removed in moves:
					os.replace(path, removed)
					done.append((path, removed))
			finally:
				if done:
					ui.undo.addCallback(on_remove_undo, {'files': done, 'studio': self.ownerComp, 'family': store.family})
		finally:
			ui.undo.endBlock()
		self.afterFamilyChange(store.family)
		return described

	def _freeName(self, path):
		"""path, or path2, path3, ... if it is taken: an earlier removal of the same file."""
		found, number = path, 1
		while os.path.exists(found):
			number += 1
			found = '%s%d' % (path, number)
		return found

	def afterFamilyChange(self, family):
		"""After masters or files of a family changed, also by Ctrl+Z."""
		if family.valid:
			self._store(family).RefreshFamily()
		self._mastersChanged()

	def UpdateCopies(self, comp, force=False):
		"""
		Update all other placed copies of the type of `comp` to what is in its master or file now.
		They keep their parameter values, wires and what ParRetain and StateRetain protect. Copies
		that may have work of their own inside are refused unless force is True. Returns
		(number of updated copies, notes).
		"""
		store, target = self._placed(comp)
		promoter = self._promoter(store)
		kind, source = store.SourceOf(store.TypeOfCopy(target))

		def previous(copy):
			if kind == 'file':
				return source.Known(str(store.registry.OpManager.GetOpInfo(copy).get('op_version') or ''))
			return promoter.Previous(store.TypeOfCopy(copy))

		ui.undo.startBlock('Update copies')
		try:
			return self._link(store).Update(target, previous, promoter.MarkBase, force)
		finally:
			ui.undo.endBlock()

	def EditCopy(self, op_type, target=None, family=None):
		"""
		Place a copy of a master to work on, in `target` or in the network that is open. The
		copy remembers its master, so Compare can tell if the master changes meanwhile.
		Returns the copy.
		"""
		refused = self._module.EditRefused
		store = self._store(family)
		kind, source = store.SourceOf(op_type)
		pane = self._networkPane()
		network = op(target) if target else pane.owner if pane else None
		self._layout.workspace(network, self.ownerComp, refused, (self._shelf(False),))
		start = (pane.x, pane.y) if pane and not target else (0, 0)
		size = (160, 130) if kind == 'file' else (source.nodeWidth, source.nodeHeight)
		x, y = self._freeSpot(network, *size, *start)
		copy = store.ext.PlaceOp(network, op_type, x=x, y=y)
		if copy is None:
			raise refused('The family did not allow placing %s.' % op_type)
		with store.Opened(kind, source) as master:
			self._promoter(store).MarkBase(copy, master)
		return copy

	def AddOperator(self, comp, op_type, family=None, as_file=None, manifest=None, adopt_from=None):
		"""
		Make a COMP from an open network the master of a new operator. Its values become the
		starting values. The COMP stays in place. By default use the masters COMP if present,
		otherwise the family folder. Set as_file explicitly to choose between the two.

		manifest  what the operator says about itself, every key optional:
		          {'label', 'group' (kept on the Groups page of the family, not on the operator),
		           'summary', 'words': 'a, b',
		           'kept': {parameter: 'both', 'update', 'stub' or 'none'},
		           'help': {parameter: text}}
		adopt_from  original family of a foreign master or placed operator. Copies it without changing the source.
		Nothing is written if one of them is refused. Returns notes.
		"""
		store = self._store(family)
		if as_file is None:
			as_file = store.ext.operators_comp is None
		origin = self._store(adopt_from) if adopt_from is not None else None
		manifest = dict(manifest or {})
		group = ' '.join(str(manifest.get('group') or '').split())
		if group:
			manifest['group'] = ''
		notes = self._promoter(store).AddOperator(op(comp), op_type, as_file, manifest, origin)
		if group:
			try:
				self.ownerComp.op('FamilySettings').module.add_to_group(
					store, self.ownerComp.op('FamilyConfig').module, [op_type], group)
			except (self._module.EditRefused, ValueError) as e:
				notes = notes + ['It is not in the group %s yet. %s' % (group, e)]
		self._mastersChanged()
		return notes

	def LinkCopies(self, comp, force=False):
		"""
		Make a placed operator the live master of all other placed copies of its type. They become
		clones of it, so a change inside it shows in all of them. Their own parameter values stay,
		and so does what ParRetain and StateRetain protect. Copies with work of their own inside
		are refused unless force is True. The embedded master does not change, use Promote for
		that. Returns notes.
		"""
		store, target = self._placed(comp)
		return self._link(store).Link(target, force)

	def UnlinkCopies(self, op_type, family=None):
		"""Turn the copies that follow a live master back into normal ones. Returns how many."""
		return self._link(self._store(family)).Unlink(op_type)

	def PrepareRelease(self, family=None):
		"""
		What a release of the family would be: {'version', 'suggested', 'last', 'build',
		'operators', 'findings'}. Works on a copy that is gone afterwards, changes nothing.
		"""
		return self._release(family).Prepare()

	def WriteRelease(self, version, versions=None, notes='', accepted=(), family=None):
		"""
		Pack, verify and write the files of a release into the Release Folder.

		version   of the family, like 1.2.3
		versions  {operator type: version} for embedded operators that get another one
		notes     release notes, kept in the record
		accepted  the warnings from PrepareRelease() that are fine, each as "where: text", or
		          only the text if it has no where

		Raises EditRefused with the reason, and then nothing was written. Returns the summary.
		"""
		return self._release(family).Export(version, versions or {}, notes, accepted)

	def MoveOperatorsIntoFamily(self, family=None):
		"""
		Move the COMP that holds the masters into the family COMP, so that they are released
		with it, and point Opcomp at it. Returns the moved COMP. Raises EditRefused with the
		reason, and then nothing was changed.
		"""
		refused = self._module.EditRefused
		store = self._store(family)
		family, masters = store.family, store.ext.operators_comp
		if masters is None:
			raise refused('%s has no operators COMP. Set its Opcomp first.' % family.path)
		if masters.path.startswith(family.path + '/'):
			raise refused('%s is already inside %s.' % (masters.path, family.path))
		if family.path.startswith(masters.path + '/'):
			raise refused('%s is inside %s, so it cannot be moved into it.' % (family.path, masters.path))
		if family.op(masters.name):
			raise refused('%s already has an operator named %s. Rename one of them first.' % (family.path, masters.name))
		x, y = self._freeSpot(family, masters.nodeWidth, masters.nodeHeight, 0, -400)
		# TouchDesigner cannot reparent an operator, so it is copied and the old one goes
		moved = family.copy(masters, name=masters.name)
		if len(moved.children) != len(masters.children):
			moved.destroy()
			raise refused('Copying %s into %s lost operators, nothing was moved.' % (masters.path, family.path))
		moved.nodeX, moved.nodeY = x, y
		family.par.Opcomp = './' + moved.name
		store.ext.Properties['operators_comp'] = moved      # also if the parexec of the family runs later
		masters.destroy()
		store.RefreshFamily()
		self._mastersChanged()
		return moved

	def MarkReleased(self, version, family=None):
		"""Call this when the files are out. Writes the versions into the family of the project
		and makes this release the one the next is compared with."""
		self._release(family).MarkReleased(version)
		self._mastersChanged()

# endregion

# region A new family

	def LatestRelease(self):
		"""
		Ask GitHub for the newest release of TDXFam_create. Does not wait for the answer: returns
		what is known now, and an open page is told when there is more. Call it again to read it.

		{'known': 'no', 'asking', 'yes' or 'failed', 'problem', 'release': {'version', 'notes',
		 'published', 'page', 'bytes'} or None, 'downloaded': {version: path}, 'downloading':
		 [versions], 'chosen': a file chosen by hand, 'repository', 'fileName', 'folder', 'network'}
		"""
		source = self._source()
		if source.state['known'] != 'yes':
			source.AskLatest()
		return source.Describe(self._networkForFamily())

	def Download(self):
		"""
		Get the file of the newest release into the download folder. Does not wait: LatestRelease()
		lists it under 'downloaded' when it is there. Nothing is loaded into the project.
		"""
		source = self._source()
		source.Download()
		return source.Describe(self._networkForFamily())

	def NewFamily(self, name, source=None, network=None, version='0.1.0', color=None, operators='embedded', folder='',
	              dry=False, expected=None, request=None):
		"""Create a package from a TDXFam_create file or downloaded version.

		The package contains the family and callbacks, plus masters for the embedded
		option. A folder is relative to the project. Pass dry=True to review the
		destination and expected=plan['stamp'] to confirm that exact plan.
		"""
		maker = self._source()
		network = op(network) if network else self._networkForFamily()
		source = self._templateChoice(maker, source)
		plan = maker.Check(name, source, network, operators, folder, version, color)
		if dry:
			with maker.Template(plan['tox']):
				return plan
		maker.Confirm(plan, expected)
		family = maker.Load(plan, network)
		state = dict(name=plan['name'], installed=True, path=family.path, package=family.parent(), request=request)
		self._waitForFamily(family, state, 0)
		return dict(plan, family=family.path)

	def _waitForFamily(self, family, state, waited):
		run('args[0].ext.StudioExt.finishFamily(args[1], args[2], args[3]) if args[0].valid else None',
		    self.ownerComp, family, state, waited + 2, delayFrames=2, delayRef=op.TDResources)

	def finishFamily(self, family, state, waited):
		"""Only report success when the registry owns this exact COMP with the intended install state."""
		migrating = 'legacy' in state
		name = state['name']
		try:
			if not family.valid:
				raise self._module.EditRefused('The new family disappeared before registration.')
			if not self._source().Registered(family, name, state['installed']):
				if waited >= 120:
					raise self._module.EditRefused('%s did not finish registering.' % state['path'])
				self._waitForFamily(family, state, waited)
				return
			if migrating:
				self._migrator().Finish(family, state)
			else:
				self._layout.sync_callbacks(family)
		except Exception as exc:
			if migrating:
				exc = self._migrator().Rollback(family, state, exc)
			elif state['package'].valid:
				try:
					for registry in self._layout.registries():
						if family.valid and registry.RegisteredFams.get(name) == family:
							registry.UnregisterFamily(family)
					state['package'].destroy()
				except Exception as cleanup:
					exc = '%s Check %s. %s' % (exc, state['path'], cleanup)
			self._broadcast({'type': 'result', 'ok': False, 'text': str(exc), 'request': state['request']})
			self._broadcast(self._snapshot())
			return
		self.ownerComp.par.Family = family
		if migrating:
			message = 'Migrated %s to TDXFam. Original saved at %s.' % (name, state['backup'])
		else:
			message = 'Created and installed %s in %s.' % (name, family.parent().path)
		self._broadcast(self._snapshot())
		self._broadcast({'type': 'familymade', 'name': name, 'family': family.path})
		self._broadcast({'type': 'result', 'ok': True, 'text': message, 'request': state['request']})
		if not migrating and self._networkPane():
			self._show(family.parent())

	def _templateChoice(self, maker, source):
		"""The TDXFam_create to use: `source`, else the file chosen by hand, else the newest release,
		else the last version in the download folder."""
		release = maker.state['release']
		files = maker.Downloaded()
		latest = release['version'] if release and release['version'] in files else ''
		def version_key(value):
			return tuple(int(v) if v.isdigit() else -1 for v in value.lstrip('v').split('.'))
		return source or maker.state['chosen'] or latest or max(files, key=version_key, default='')

	def _source(self):
		dat = self.ownerComp.op('FamilySource')
		if dat is None or self.ownerComp.par['Repository'] is None:
			raise self._module.EditRefused('Update Studio at %s before creating a family.'
			                               % self.ownerComp.path)
		if self._sourceState is None:
			self._sourceState = dat.module.empty_state()
		return dat.module.FamilySource(self.ownerComp, self._sourceState, self._module.EditRefused, self._freeSpot)

	def _networkForFamily(self):
		"""The network that is open, or the one the studio is in."""
		pane = self._networkPane()
		return pane.owner if pane else self.ownerComp.parent()

	def receiveResponse(self, status, headers, data, connection):
		"""From the Web Client DAT."""
		if self._portChecked(connection):
			return
		if self._studioUpdate and self._studioUpdate.received(status, headers, data, connection):
			return
		if self._website and self._website.Received(status, headers, data, connection):
			return
		if self._sourceState and self._source().Received(status, headers, data, connection):
			self._broadcastSource()

	def endRequest(self, connection, reason=''):
		"""From the Web Client DAT: a connection closed, with or without an answer."""
		if self._portChecked(connection, reason or 'no answer'):
			return
		if self._studioUpdate and self._studioUpdate.ended(connection, reason):
			return
		if self._website and self._website.Ended(connection, reason):
			return
		if self._sourceState and self._source().Ended(connection, reason):
			self._broadcastSource()

	def _broadcastSource(self):
		self._broadcast(dict(self._source().Describe(self._networkForFamily()), type='source'))

# endregion

# region Migrating an older family

	def MigrateFamily(self, family, source=None, dry=False, expected=None, request=None, wrap=False):
		"""Migrate explicitly. Request wrap=True to create a Package COMP for a standalone family."""
		legacy = self._familyFor(op(family) if isinstance(family, str) else family)
		if legacy is None or not legacy.valid:
			raise self._module.EditRefused('%s is no longer in the project.' % family)
		migrator = self._migrator()
		source = self._templateChoice(migrator.source, source)
		if dry:
			return migrator.Check(legacy, source, wrap)
		family, state = migrator.Replace(legacy, source, expected, wrap)
		state['request'] = request
		try:
			self._waitForFamily(family, state, 0)
		except Exception as exc:
			raise migrator.Rollback(family, state, exc) from exc
		return {'path': family.path, 'name': state['name'], 'backup': state['backup']}

	def _migrator(self):
		dat = self.ownerComp.op('FamilyMigrate')
		if dat is None:
			raise self._module.EditRefused('Update Studio to enable family migration.')
		return dat.module.FamilyMigrate(self._source(), self._module.EditRefused, self.ownerComp)

# endregion

# region Masters and copies

	def _link(self, store):
		return self.ownerComp.op('CopyLink').module.CopyLink(store)

	def _release(self, family=None):
		folder = self.ownerComp.par.Releasefolder.eval()
		if not folder:
			raise self._module.EditRefused('Set the Release Folder of %s first. Releases are written there, relative to '
			                               'the project.' % self.ownerComp.path,
			                               {'type': 'releasefolder', 'label': 'Use the folder %s' % RELEASE_FOLDER})
		return self.ownerComp.op('FamilyRelease').module.FamilyRelease(
			self._store(family), self.ownerComp.op('ReleaseRules').module,
			os.path.join(project.folder, folder), self.ownerComp.par.Releasehooks.eval(), self._firstSeen)

	def _promoter(self, store):
		return self.ownerComp.op('OperatorPromote').module.OperatorPromote(store, self._shelf)

	def _shelf(self, create):
		"""The COMP beside the studio that keeps the previous masters. It never cooks."""
		network, name = self.ownerComp.parent(), self.ownerComp.name + '_previous'
		shelf = network.op(name)
		if shelf is None and create:
			x, y = self._freeSpot(network, 160, 130, self.ownerComp.nodeX, self.ownerComp.nodeY - 200)
			shelf = network.create(baseCOMP, name)
			shelf.allowCooking = False
			shelf.comment = 'Previous masters, kept by the studio. Not part of a release.'
			shelf.nodeX, shelf.nodeY = x, y
		return shelf

	def _freeSpot(self, network, width, height, x, y):
		"""The first free tile on the 200 grid, from a position to the right and then down."""
		tiles = network.findChildren(maxDepth=1)
		left, top = round(x / 200) * 200, round(y / 200) * 200
		for step in range(400):
			x, y = left + step % 8 * 200, top - step // 8 * 200
			if not any(x < c.nodeX + c.nodeWidth + 40 and c.nodeX < x + width + 40
			           and y < c.nodeY + c.nodeHeight + 40 and c.nodeY < y + height + 40 for c in tiles):
				return x, y
		raise self._module.EditRefused('No free space in %s. Open another network.' % network.path)

	def _networkPane(self):
		return next((p for p in ui.panes if p.type == PaneType.NETWORKEDITOR), None)

	def RenameOperator(self, old, new, expected=None, family=None, row_id=None):
		"""Review a type rename. Pass the returned stamp as expected to commit that exact review."""
		store = self._store(family)
		module = self.ownerComp.op('OperatorRename')
		if not module:
			raise self._module.EditRefused('Update Studio to enable type renaming.')
		job = module.module.OperatorRename(
			store, self._promoter(store), self.ownerComp.op('FamilyConfig').module,
			row_id or store.RowOf(old), old, new, confirm=expected is not None)
		if expected is None:
			return job.plan
		if expected != job.plan['stamp']:
			raise self._module.EditRefused('The operator or its references changed. Review the rename again.')
		result = self._applyRename(job, True)
		self._remember(job)
		return result

	def _applyRename(self, job, forward):
		# Let a settings draft follow exactly this change, without accepting unrelated callback edits.
		if not job.store.family.valid:
			raise self._module.EditRefused('This family is no longer in the project.')
		try:
			stamp = self.ownerComp.op('FamilySettings').module.describe(
				job.store, self.ownerComp.op('FamilyConfig').module)['stamp']
		except (ValueError, TypeError, IndexError):
			stamp = None
		event = job.applyRename(forward)
		snap = self._snapshot()
		if snap['path'] == job.store.family.path:
			if event['oldId'] in self._droppedPars:
				self._droppedPars[event['id']] = self._droppedPars.pop(event['oldId'])
			snap['renamed'] = dict(event, settingsBefore=stamp)
		self._broadcast(snap)
		return event

	def _mastersChanged(self):
		self._lastChanges = None      # they can belong to a master that is gone
		self._broadcast(self._snapshot())

	def _placed(self, comp):
		"""The store of its family and the operator itself, for a placed operator or its path."""
		refused = self._module.EditRefused
		target = op(comp)
		if target is None:
			raise refused('%s does not exist.' % comp)
		manifest = target.op('FamManifest') if target.isCOMP else None
		tags = manifest.tags if manifest else ()
		families = self._families()
		family = next((owner for name, owner in families.items() if '<FAM:%s>' % name in tags), None)
		if family is None:
			raise refused('%s is not a placed operator of an installed family.' % target.path)
		return self._store(family), target

# endregion

# region Session

	def launchPage(self):
		if self._server.errors():
			debug('TDXFam studio: the server did not start, try another Port.', self._server.errors())
			return
		if self._portProblem:
			ui.status = self._portProblem
			debug(self._portProblem)
			self.checkPort()      # the other program may be gone by now: the next pulse then opens the page
			return
		webbrowser.open(self._address())

	def _address(self, query=''):
		return 'http://127.0.0.1:%d/%s#%s' % (self.ownerComp.par.Port.eval(), query, self._token())

	def startSession(self):
		"""Called when the server started. The webBrowser COMP reads `address` from storage."""
		self.ownerComp.store('token', secrets.token_urlsafe(18))
		self.ownerComp.store('address', self._address('?in=touchdesigner'))
		run('args[0].ext.StudioExt.checkPort() if args[0].valid else None', self.ownerComp, delayFrames=5)

	def endSession(self):
		self.ownerComp.store('address', 'about:blank')

	def _token(self):
		"""Proof that a page was opened from here. Without it any website could use the port."""
		if not self.ownerComp.fetch('token', '', search=False):
			self.startSession()
		return self.ownerComp.fetch('token', '', search=False)

	def _isTrusted(self, client, token):
		local = str(client).rsplit(':', 1)[0] in ('127.0.0.1', 'localhost')
		return local and secrets.compare_digest(str(token).encode(), self._token().encode())

	def servePage(self, request, response):
		path = request['uri'].split('?')[0]
		found = path == '/'
		response['statusCode'] = 200 if found else 404
		response['statusReason'] = 'OK' if found else 'Not Found'
		response['content-type'] = 'text/html; charset=utf-8'
		response['cache-control'] = 'no-store'
		response['data'] = self.ownerComp.op('page').text if found else ''
		check = self._portCheck
		if check and secrets.compare_digest(path.encode(), ('%s/%s' % (PORT_CHECK, check['word'])).encode()):
			check['heard'] = True      # the question arrived here, so this port is the studio's own
		return response

	def checkPort(self):
		"""
		Ask the own port a question that only this studio can hear. When an answer comes back and the
		question never arrived here, another program has the port. The answer comes later, through the
		Web Client DAT: see _portChecked.
		"""
		server, client = self._server, self.ownerComp.op('webclient')
		if server is None or client is None or not server.par.active.eval():
			return
		port, word = int(self.ownerComp.par.Port.eval()), secrets.token_urlsafe(12)
		check = {'word': word, 'port': port, 'heard': False, 'connection': None}
		self._portCheck = check      # before the request: its answer must find the question
		try:
			check['connection'] = client.request('http://127.0.0.1:%d%s/%s' % (port, PORT_CHECK, word), 'GET')
		except Exception as e:
			self._portCheck = None
			debug('TDXFam studio: could not check port %d.' % port, e)

	def _portChecked(self, connection, failure=''):
		"""From the Web Client DAT: an answer, or a connection that closed. True if it was the port check."""
		check = self._portCheck
		if not check or check['connection'] != connection:
			return False
		self._portCheck = None
		port = check['port']
		if port != int(self.ownerComp.par.Port.eval()):
			return True      # the port was changed meanwhile, and the server that started on the new one asks again
		if check['heard']:
			self._setPortProblem('')
		elif failure:
			self._setPortProblem('Nothing answers on port %d (%s): the server of the studio did not start. %s.'
			                     % (port, failure, self._portAdvice(port)))
		else:
			self._setPortProblem('Port %d is used by another program, most likely another TouchDesigner project '
			                     'that has TDXFam studio open. %s, or close the other program and pulse Open.'
			                     % (port, self._portAdvice(port)))
		return True

	def _portAdvice(self, port):
		free = self._freePort(port)
		return 'Set Port on %s to a free port%s' % (self.ownerComp.path, ', for example %d' % free if free else '')

	def _freePort(self, after):
		"""The next port that nothing listens on, or None."""
		for port in range(after + 1, after + 50):
			probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
			try:
				probe.bind(('127.0.0.1', port))
				return port
			except OSError:
				continue
			finally:
				probe.close()
		return None

	def _setPortProblem(self, problem):
		"""Show the problem on the panel and as an error on the COMP, or take both away again."""
		studio, changed = self.ownerComp, problem != self._portProblem
		self._portProblem = problem
		if changed or not problem:
			studio.clearScriptErrors(recurse=False, error=PORT_ERROR + '*')
		if problem:
			# The page itself cannot be served while the port is not the studio's own
			page = ('<!doctype html><meta charset="utf-8"><title>TDXFam studio</title>'
			        '<body style="margin:0;padding:28px;background:#111214;color:#d4d4d8;font:15px/1.6 system-ui,sans-serif">'
			        '<p style="color:#fff;font-weight:600;margin:0 0 8px">TDXFam studio cannot use its port</p>'
			        '<p style="margin:0;max-width:60em">%s</p></body>' % escape(problem))
			studio.store('address', 'data:text/html;charset=utf-8,' + quote(page))
			if changed:
				studio.addScriptError(PORT_ERROR + ' problem. ' + problem)
				debug('TDXFam studio: ' + problem)
		elif str(studio.fetch('address', '', search=False)).startswith('data:'):
			studio.store('address', self._address('?in=touchdesigner'))

	def acceptClient(self, client, uri):
		if self._isTrusted(client, uri.rsplit('token=', 1)[-1]):
			self._send(client, self._snapshot())
			if self._waitingDrop:
				dropped, self._waitingDrop = self._waitingDrop, None
				self._openDropped([client], dropped)
		else:
			self._send(client, {'type': 'denied'})
			self._server.webSocketClose(client)

# endregion

# region Drops

	def receiveDrop(self, items):
		"""Show the operator or parameters that were dropped, now or when a page is connected."""
		clients = self._server.webSocketConnections
		if clients:
			self._openDropped(clients, items)
		else:
			self._waitingDrop = items
			self.ownerComp.par.Active = True

	def _openDropped(self, clients, items):
		try:
			pars = [item if isinstance(item, Par) else item[0] for item in items if isinstance(item, (Par, ParGroup))]
			if pars:
				messages = self._describeParDrop(pars)
			else:
				messages = self._describeDrop([item for item in items if isinstance(item, OP)])
		except self._module.EditRefused as e:
			# A fix that is a message of its own works here too: Place a copy for a dropped master
			fix = e.fix if e.fix and 'type' in e.fix else None
			messages = [{'type': 'result', 'ok': False, 'text': str(e), 'fix': fix}]
		for client in clients:
			for message in messages:
				self._send(client, message)

	def _describeDrop(self, operators):
		"""The messages that open a placed copy for comparison, or any other COMP as a new operator."""
		refused = self._module.EditRefused
		if len(operators) != 1:
			raise refused('Drop one operator at a time.')
		target, studio = operators[0], self.ownerComp
		if not target.valid:
			raise refused('The dropped operator is gone.')
		if not target.isCOMP:
			raise refused('%s is not a COMP. Only a COMP can be compared or added.' % target.path)
		if target == studio or target.path.startswith(studio.path + '/'):
			raise refused('%s is part of the studio.' % target.path)
		if not target.op('FamManifest'):
			family = self._familyFor(target)
			if self._layout.is_family(family):
				studio.par.Family = target
				return [self._snapshot(), {'type': 'selected'}]
			return [self._candidate(target)]
		store = self._familyOfMaster(target) or self._placed(target)[0]
		try:
			selected = self._store()
		except refused:
			selected = None  # opening an installed family is still possible
		if selected and selected.family != store.family and '<STUB>' not in target.op('FamManifest').tags:
			return [dict(type='foreign', family=selected.family.path, destination=selected.name, sourceId=target.id,
			             origin=store.family.path, source=store.name, name=store._type_of(target), path=target.path)]
		return self._openOperator(store, target)

	def _openOperator(self, store, target):
		studio = self.ownerComp
		if target in store._masters():
			studio.par.Family = store.family
			return [self._snapshot(), {'type': 'show', 'id': store.RowOf(store._type_of(target)), 'path': ''}]
		if self._promoter(store).Adoptable(target) is not None:
			# Its operator was taken out of the family: offer to add it again
			if studio.par.Family.eval() != store.family:
				studio.par.Family = store.family
			return [self._snapshot(), self._candidate(target)]
		store.Compare(target)      # raises if there is nothing to compare with
		if studio.par.Family.eval() != store.family:
			studio.par.Family = store.family
		row_id = store.RowOf(store.TypeOfCopy(target))
		return [self._snapshot(), self._describeCopies(store, row_id),
		        {'type': 'show', 'id': row_id, 'path': target.path}]

	def _describeParDrop(self, pars):
		"""The messages that open the operator a parameter belongs to, with its row marked."""
		refused = self._module.EditRefused
		operators = {self._operatorAround(par.owner) for par in pars}
		if len(operators) != 1:
			raise refused('Drop parameters of one operator at a time.')
		operator = operators.pop()
		store = self._familyOfMaster(operator) or self._placed(operator)[0]
		found = [store.FindPar(par, operator) for par in pars]
		row_id = found[0][0]
		if self.ownerComp.par.Family.eval() != store.family:
			self.ownerComp.par.Family = store.family
		snap = self._snapshot()
		known = self._droppedPars.setdefault(row_id, [])
		known.extend(key for _, *key in found if key not in known)
		return [snap, self._describeParameters(row_id),
		        {'type': 'show', 'id': row_id, 'path': '', 'parameters': [':'.join(key) for _, *key in found]}]

	def _operatorAround(self, owner):
		"""The placed operator or master that a COMP is, or that an operator is inside of."""
		studio, found = self.ownerComp, owner
		if owner == studio or owner.path.startswith(studio.path + '/'):
			raise self._module.EditRefused('%s is part of the studio.' % owner.path)
		while found is not None and not (found.isCOMP and found.op('FamManifest')):
			found = found.parent()
		if found is None:
			raise self._module.EditRefused('%s is not part of an operator of a family.' % owner.path)
		return found

	def _familyOfMaster(self, operator):
		"""The store of the family that has this operator as a master, or None."""
		for family in self._families().values():
			if operator.parent() == family.ext.OpFamExt.operators_comp:
				return self._store(family)
		return None

	def _candidate(self, comp, origin=None):
		store = self._store()
		promoter = self._promoter(store)
		suggestion = promoter.CheckNew(comp, origin)
		folder = store.ext.Properties.get('operators_folder') or ''
		folder = folder if folder and os.path.isdir(os.path.join(project.folder, folder)) else ''
		masters = store.ext.operators_comp
		message = {'type': 'candidate', 'path': comp.path, 'sourceId': comp.id, 'name': suggestion, 'folder': folder,
		           'family': store.family.path, 'masters': masters.path if masters else ''}
		adopted = promoter.Adoptable(comp, origin)
		if origin is not None:
			message['origin'] = promoter.Origin(origin, comp)
		# What the steps of the page start with. Nothing is written before Add.
		info = adopted['OpInfo'] if adopted else {}
		message['fields'] = {field: self._module.shown(field, info) for field in self._module.NEW_FIELDS}
		message['parameters'] = store.NewParameters(comp, adopted['ParRetain'] if adopted else {})
		if adopted:
			info = adopted['OpInfo']
			kept = ['%d retain rule%s' % (len(adopted['ParRetain']), '' if len(adopted['ParRetain']) == 1 else 's')] if adopted['ParRetain'] else []
			kept += ['%d shortcut%s' % (len(adopted['Shortcuts']), '' if len(adopted['Shortcuts']) == 1 else 's')] if adopted['Shortcuts'] else []
			if adopted['StateRetain']:
				kept.append('retained state')
			message['adopted'] = {
				'type': adopted['type'], 'label': str(info.get('op_label', '')), 'group': str(info.get('op_group', '')),
				'version': str(info.get('op_version', '')), 'kept': kept, 'dropped': adopted['dropped'],
				# It shipped as a file if RemoveOperator renamed its file
				'ships': 'file' if folder and self._removedFile(store, folder, adopted['type']) else 'embedded'}
		return message

	def _removedFile(self, store, folder, op_type):
		"""Whether the operator folder holds a .tox of op_type that RemoveOperator renamed."""
		root = os.path.join(project.folder, folder)
		for directory in [root] + [e.path for e in os.scandir(root) if e.is_dir()]:
			for filename in os.listdir(directory):
				tox, found, _ = filename.rpartition('.tox' + REMOVED)
				if found and store._file_name(tox + '.tox').lower() == op_type.lower():
					return True
		return False

# endregion

# region Messages

	def receive(self, client, text):
		message = json.loads(text)
		if not self._isTrusted(client, message.get('token', '')):
			return
		handler = getattr(self, '_on%sMessage' % str(message.get('type')).capitalize(), None)
		if handler is None:
			debug('TDXFam studio: unknown message', message.get('type'))
			return
		try:
			handler(client, message)
		except self._module.EditRefused as e:
			self._send(client, self._snapshot())
			self._send(client, {'type': 'result', 'ok': False, 'text': str(e), 'fix': self._fixMessage(e, message), 'request': message.get('request')})
		except Exception as e:      # tell the page, which waits for an answer, and the textport
			self._send(client, {'type': 'result', 'ok': False, 'text': 'This failed: %s' % e, 'request': message.get('request')})
			raise

	def _fixMessage(self, refusal, message):
		"""What the fix button of a refusal sends. A fix without a type is the message again with its values."""
		fix = refusal.fix
		if fix and 'type' not in fix:
			fix = dict({k: v for k, v in message.items() if k != 'token'}, **fix)
		return fix

	def _onPingMessage(self, client, message):
		self._send(client, {'type': 'pong'})

	def _onRefreshMessage(self, client, message):
		self._send(client, self._snapshot())

	def _onOpenMessage(self, client, message):
		self._send(client, self._describeParameters(message['id']))
		self._sendCopies(client, message['id'])

	def _onRenameMessage(self, client, message):
		store = self._store()
		if message.get('path') != store.family.path or not message.get('id'):
			raise self._module.EditRefused('The selected family changed. Reopen this operator.')
		confirm = message.get('confirmed') is True
		result = self.RenameOperator(message.get('from'), message.get('to'),
		                             (message.get('stamp') or '') if confirm else None,
		                             store.family, message['id'])
		if confirm:
			self._send(client, {'type': 'result', 'ok': True, 'undo': True, 'request': message.get('request'),
			                    'text': 'Renamed %s to %s.' % (result['from'], result['to'])})
		else:
			self._send(client, dict(result, type='renameplan', request=message.get('request')))

	def _onManifestMessage(self, client, message):
		store = self._store()
		if message.get('path') != store.family.path:
			return
		try:
			result = self._module.Manifest(store, message['id']).describe()
		except (self._module.EditRefused, OSError, ValueError) as exc:
			result = {'id': message['id'], 'problem': str(exc)}
		self._send(client, dict(result, type='manifest', path=store.family.path))

	def _onSavemanifestMessage(self, client, message):
		store = self._store()
		if message.get('path') != store.family.path:
			raise self._module.EditRefused('The family changed. Reopen this operator before saving.')
		try:
			target = self._module.Manifest(store, message['id'])
			changes = target.save(message['document'], message.get('stamp'), message.get('confirmed') is True)
		except (OSError, ValueError) as exc:
			raise self._module.EditRefused(str(exc)) from exc
		self._recordEdits(changes)
		self._send(client, {'type': 'result', 'ok': True, 'undo': bool(changes), 'request': message.get('request'),
		                    'text': 'Saved rules for %s.' % target.op_type if changes else 'Nothing to save.'})

	def _onCompareMessage(self, client, message):
		self._sendComparison(client, message['path'])

	def _onPromoteMessage(self, client, message):
		path = message['path']
		if self.Compare(path)['stamp'] != message['stamp']:
			self._sendComparison(client, path)
			raise self._module.EditRefused('The copy or its master changed meanwhile. Look at the list again.')
		notes = self.Promote(path, message['take'], message['leave'], message['force'], message['version'])
		self._sendComparison(client, path)
		self._answer(client, ('Saved %s to its file.' if message['file'] else 'Promoted %s.') % path, notes)

	def _onUpdateMessage(self, client, message):
		count, notes = self.UpdateCopies(message['path'], message['force'])
		self._sendCopies(client, message['id'])
		text = 'Updated %d %s.' % (count, 'copy' if count == 1 else 'copies') if count or notes else 'The other copies are up to date.'
		self._answer(client, text, notes)

	def _onRemoveMessage(self, client, message):
		described = self.RemoveOperator(message['name'], confirm=message['confirm'])
		if message['confirm']:
			self._answer(client, 'Removed %s from the family. Ctrl+Z in TouchDesigner brings it back.' % message['name'])
		else:
			self._send(client, dict(described, name=described['type'], type='removal', id=message['id']))

	def _onPreviousMessage(self, client, message):
		self.RestorePrevious(message['name'])
		self._answer(client, 'Swapped %s with its previous state.' % message['name'])

	def _onEditcopyMessage(self, client, message):
		copy = self.EditCopy(message['name'])
		self._show(copy)
		self._sendCopies(client, message['id'])
		self._answer(client, 'Placed %s.' % copy.path)

	def _onCandidateMessage(self, client, message):
		pane = self._networkPane()
		chosen = next(iter(pane.owner.selectedChildren), None) if pane else None
		store = self._store()
		if chosen is None or chosen in (store.package, store.family):
			raise self._module.EditRefused('Select a COMP in the network editor first.',
			                               {'type': 'newcomp', 'label': 'Start with an empty COMP'})
		self._send(client, self._candidate(chosen))

	def _onNewcompMessage(self, client, message):
		"""An empty COMP in the open network, as the start of a new operator."""
		pane = self._networkPane()
		if pane is None:
			raise self._module.EditRefused('Open a network to put the COMP in.')
		network, store = pane.owner, self._store()
		self._layout.workspace(network, self.ownerComp, self._module.EditRefused, (self._shelf(False),))
		x, y = self._freeSpot(network, 160, 130, pane.x, pane.y)
		comp = network.create(baseCOMP, 'operator1')
		comp.nodeX, comp.nodeY = x, y
		try:
			candidate = self._candidate(comp)
		except Exception:
			comp.destroy()
			raise
		self._show(comp)
		self._send(client, candidate)

	def _onDropchoiceMessage(self, client, message):
		store = self._store()
		comp = op(message.get('path', ''))
		if store.family.path != message.get('family') or comp is None or comp.id != message.get('sourceId'):
			raise self._module.EditRefused('The family or dropped operator changed. Drop it again.')
		origin = self._familyOfMaster(comp) or self._placed(comp)[0]
		if origin.family.path != message.get('origin') or origin.family == store.family:
			raise self._module.EditRefused('The operator’s original family changed. Drop it again.')
		if message.get('choice') == 'adopt':
			self._send(client, self._candidate(comp, origin))
		elif message.get('choice') == 'open':
			for answer in self._openOperator(origin, comp):
				self._send(client, answer)
		else:
			raise self._module.EditRefused('Choose Open or Adopt a copy.')

	def _candidateSource(self, message):
		store = self._store()
		if message.get('family') != store.family.path:
			raise self._module.EditRefused('The selected family changed. Choose the operator again.')
		comp = op(message.get('path', ''))
		if comp is None or message.get('sourceId') != comp.id:
			raise self._module.EditRefused('The selected COMP changed. Drop it on Studio again.')
		promoter, origin = self._promoter(store), None
		if message.get('origin'):
			origin = self._familyOfMaster(comp) or self._placed(comp)[0]
			if promoter.Origin(origin, comp) != message['origin']:
				raise self._module.EditRefused('The original operator changed. Drop it again to review the new version.')
		promoter.CheckNew(comp, origin)
		return store, comp, origin

	def _onReplacementMessage(self, client, message):
		store, comp, _ = self._candidateSource(message)
		plan = self._promoter(store).Replacement(comp, message['name'])
		self._send(client, dict(plan, type='replacement'))

	def _onOverwriteMessage(self, client, message):
		store, comp, _ = self._candidateSource(message)
		plan = self._promoter(store).Overwrite(comp, message['name'], message.get('stamp'))
		self._mastersChanged()
		self._send(client, {'type': 'show', 'id': store.RowOf(plan['name']), 'path': ''})
		self._answer(client, 'Replaced %s. Restore the previous version from Copies.' % plan['name'])

	def _onAddMessage(self, client, message):
		store, comp, origin = self._candidateSource(message)
		as_file = message.get('ships') == 'file'
		notes = self.AddOperator(comp, message['name'], family=store.family, as_file=as_file,
		                         manifest=message.get('manifest'), adopt_from=origin.family if origin else None)
		row_id = store.RowOf(message['name'])
		self._send(client, {'type': 'candidate', 'path': '', 'name': ''})
		# Its page opens with the COMP as the copy that is worked on
		for answer in (self._snapshot(), self._describeCopies(store, row_id),
		               {'type': 'show', 'id': row_id, 'path': '' if origin else comp.path, 'added': True}):
			self._send(client, answer)
		self._answer(client, 'Added %s to the family%s.' % (message['name'], ' as a file in its folder' if as_file else ''), notes)

	def _onFollowMessage(self, client, message):
		"""The workflow where the other copies follow the one that is worked on. Places a second
		copy first if there is none."""
		store, target = self._placed(message['path'])
		op_type = store.TypeOfCopy(target)
		placed = ''
		if len(store.Copies(message['id'])) < 2:
			placed = self.EditCopy(op_type, target=target.parent().path).path
		notes = self.LinkCopies(target, message['force'])
		self._sendCopies(client, message['id'])
		self._answer(client, ('Placed %s. ' % placed if placed else '') + 'The other copies follow %s now.' % target.path, notes)

	def _onLinkMessage(self, client, message):
		notes = self.LinkCopies(message['path'], message['force'])
		self._sendCopies(client, message['id'])
		self._answer(client, 'The other copies follow %s now.' % message['path'], notes)

	def _onUnlinkMessage(self, client, message):
		count = self.UnlinkCopies(message['name'])
		self._sendCopies(client, message['id'])
		self._answer(client, '%d %s on %s own again.' % (count, *(('copy is', 'its') if count == 1 else ('copies are', 'their'))))

	def _onReleaseMessage(self, client, message):
		self._sendRelease(client)

	def _onPrepareMessage(self, client, message):
		self._sendRelease(client)
		self._send(client, dict(self.PrepareRelease(), type='plan'))

	def _onWriteMessage(self, client, message):
		summary = self.WriteRelease(message['version'], message['versions'], message['notes'], message['accepted'])
		self._sendRelease(client)
		self._answer(client, 'Wrote %s.' % summary['folder'], [summary['problem']] if summary['problem'] else [])

	def _onReleasedMessage(self, client, message):
		self.MarkReleased(message['version'])
		self._sendRelease(client)
		self._answer(client, '%s is released. The family in this project has its versions now.' % message['version'])

	def _onShowreleaseMessage(self, client, message):
		folder = next((r['folder'] for r in self._release().Overview()['records'] if r['version'] == message['version']), '')
		if not os.path.isdir(folder):
			raise self._module.EditRefused('The files of %s are not here any more.' % message['version'])
		ui.viewFile(folder)

	def _onMoveoperatorsMessage(self, client, message):
		masters = self.MoveOperatorsIntoFamily()
		self._send(client, self._snapshot())
		if self._networkPane():
			self._show(masters)
		self._answer(client, 'Moved the operators to %s and set Opcomp to it. Prepare the release again.' % masters.path)

	def _onUnwireMessage(self, client, message):
		"""Fix for a wired master: a master stands alone, placed copies get their own wires."""
		store = self._store()
		master = op(message['path'])
		if master is None or master not in store._masters():
			raise self._module.EditRefused('%s is not a master of %s any more.' % (message['path'], store.name))
		for connector in master.inputConnectors + master.outputConnectors:
			connector.disconnect()
		self._answer(client, 'Removed the wires of %s. Try again.' % master.path)

	def _onInstallMessage(self, client, message):
		family = self._familyFor(self.ownerComp.par.Family.eval())
		if not self._layout.is_family(family) or message.get('path', family.path) != family.path:
			raise self._module.EditRefused('The family changed. Select the family to install again.')
		self._layout.sync_callbacks(family)
		family.par.Install = 1
		self.afterInstall(family, 0)

	def afterInstall(self, family, waited=0):
		entry = self._layout.catalog().get(family.path) if family.valid else None
		ok = bool(entry and entry['installed'])
		if not ok and family.valid and family.par.Install.eval() and waited < 120:
			run('args[0].ext.StudioExt.afterInstall(args[1], args[2]) if args[0].valid else None',
			    self.ownerComp, family, waited + 2, delayFrames=2, delayRef=op.TDResources)
			return
		self._broadcast(self._snapshot())
		self._broadcast({'type': 'result', 'ok': ok, 'text': 'Installed %s.' % entry['name'] if ok else
		                 'Installation did not finish. Check the family COMP for errors.'})

	def _onReleasefolderMessage(self, client, message):
		self.ownerComp.par.Releasefolder = RELEASE_FOLDER
		self._sendRelease(client)
		self._answer(client, 'Releases go to %s in the project folder now. Try again.' % RELEASE_FOLDER)

	def _onCreatehooksMessage(self, client, message):
		dat = self._createHooks()
		self._sendRelease(client)
		self._show(dat)
		self._answer(client, 'Created %s.' % dat.path)

	def _sendRelease(self, client):
		self._send(client, dict(self._release().Overview(), type='release'))

	def _onSourceMessage(self, client, message):
		"""What the steps for a new family show. With `ask` GitHub is asked again."""
		source = self._source()
		if message.get('ask') or (source.state['known'] == 'no' and not source.state['chosen'] and not source.Downloaded()):
			source.AskLatest()
		self._send(client, dict(source.Describe(self._networkForFamily()), type='source'))

	def _onDownloadMessage(self, client, message):
		self._send(client, dict(self.Download(), type='source'))

	def _onChoosefileMessage(self, client, message):
		source = self._source()
		path = ui.chooseFile(load=True, fileTypes=['tox'], title='Choose a TDXFam_create .tox')
		if path:
			source.state['chosen'] = str(path).replace('\\', '/')
		self._send(client, dict(source.Describe(self._networkForFamily()), type='source'))

	def _onNewfamilyMessage(self, client, message):
		dry = bool(message.get('dry'))
		request = message.get('request')
		made = self.NewFamily(message['name'], message.get('source'), None, message.get('version', ''), message.get('color'),
		                      message.get('operators', 'embedded'), message.get('folder', ''), dry=dry,
		                      expected=message.get('stamp') or '', request=request)
		if dry:
			self._send(client, dict(made, type='familyplan', request=request))

	def _onMigrateMessage(self, client, message):
		dry = bool(message.get('dry'))
		request = message.get('request')
		selected = self._familyFor(self.ownerComp.par.Family.eval())
		if selected is None or selected.path != message['path']:
			raise self._module.EditRefused('The selected family changed. Review the family again.')
		made = self.MigrateFamily(selected, message.get('source'), dry=dry, expected=message.get('stamp') or '',
		                          request=request, wrap=message.get('wrap') is True)
		if dry:
			self._send(client, dict(made, type='migrationplan', request=request))

	def _onFamilyMessage(self, client, message):
		known = self._layout.catalog()
		item = known.get(message['path']) if 'path' in message else None
		if 'path' not in message and 'name' in message:
			matches = [i for i in known.values() if i['name'] == message['name']]
			item = matches[0] if len(matches) == 1 else None
		if not item:
			raise self._module.EditRefused('Choose a family that is still in the project.')
		self.ownerComp.par.Family = item['family']
		self._broadcast(self._snapshot())
		self._broadcast({'type': 'selected'})

	def _onSavesettingsMessage(self, client, message):
		store = self._store()
		if message.get('path') != store.family.path:
			raise self._module.EditRefused('The selected family changed. Reopen its settings.')
		# Operators whose own group makes way for the Groups page. Both are saved, or neither.
		released = store.Apply([{'id': r['id'], 'field': 'group', 'value': '', 'expected': r['group']}
		                        for r in message.get('released', [])])
		try:
			self.ownerComp.op('FamilySettings').module.apply(
				store, self._source(), self.ownerComp.op('FamilyConfig').module,
				message['values'], message['config'], message.get('stamp'))
		except Exception:
			self._module.restore(released, True)
			raise
		self._mastersChanged()
		self._send(client, {'type': 'result', 'ok': True, 'request': message.get('request'),
		                    'text': 'Saved settings for %s.' % store.name})

	def _callbackStore(self, message):
		store = self._store()
		if message.get('path') != store.family.path:
			raise self._module.EditRefused('The selected family changed. Check its callbacks before editing.')
		return store

	def _onEditcallbacksMessage(self, client, message):
		self.ownerComp.op('FamilySettings').module.edit_callbacks(self._callbackStore(message), message.get('target'))

	def _onDefinecallbackMessage(self, client, message):
		store = self._callbackStore(message)
		settings = self.ownerComp.op('FamilySettings').module
		dat, change = settings.define_callback(store, message, self._module.DatChange)
		name = message['name']
		if change:
			self._recordEdits([change])
			text = 'Added %s to %s.' % (name, dat.path)
		else:
			text = 'Copied %s. Paste it into %s and save.' % (name, dat.path)
		# The definition is already added or copied even if the configured editor fails to launch.
		try:
			settings.edit_callbacks(store, message['target'])
		except store.refused as exc:
			text += ' ' + str(exc)
		self._send(client, {'type': 'result', 'ok': True, 'text': text, 'undo': bool(change)})

	def _onMoveinfoMessage(self, client, message):
		store = self._store()
		if message.get('path') != store.family.path:
			raise self._module.EditRefused('The selected family changed. Reopen its settings.')
		info = self.ownerComp.op('FamilySettings').module.move_info(
			store, self.ownerComp, self._source(), message.get('stamp'))
		self._mastersChanged()
		self._answer(client, 'Linked and verified the family data in %s.' % info.path)

	def _onLocateMessage(self, client, message):
		if 'path' in message:      # an operator, or a file on disk
			target = message['path'] if os.path.isfile(message['path']) else op(message['path'])
		else:
			target = self._store().Locate(message['id'])
		if target is None:
			raise self._module.EditRefused('%s is gone.' % message['path'])
		if isinstance(target, str):
			ui.viewFile(target, showInFolder=True)
			return
		self._show(target)

	def _show(self, target):
		pane = self._networkPane()
		if pane is None:
			raise self._module.EditRefused('No network editor is open in TouchDesigner.')
		pane.owner = target.parent()
		for sibling in target.parent().selectedChildren:
			sibling.selected = False
		target.current = True
		pane.homeSelected()

	def _onPasteMessage(self, client, message):
		# TouchDesigner's browser has no access to the clipboard
		self._send(client, {'type': 'clipboard', 'text': str(ui.clipboard or '')})

	def _onCopyMessage(self, client, message):
		ui.clipboard = message['text']

	def _openWebsite(self, path=None):
		if self._website is None:
			self._website = self.ownerComp.op('FamilySource').module.Website(self.ownerComp, self._linkFailed)
		self._website.Open(path)

	def _linkFailed(self, text):
		ui.status = text
		self._broadcast({'type': 'result', 'ok': False, 'text': text})

	def _onListMessage(self, client, message):
		"""The form of the website that reads what Copy listing put on the clipboard."""
		self._openWebsite('/get-listed/studio/')

	def _onVisitMessage(self, client, message):
		"""A link of the About page. The page names the link, never an address."""
		update, to = self.ownerComp.op('StudioUpdate').module, message['to']
		if to == 'website':
			self._openWebsite('/')
		elif to == 'docs':
			self._openWebsite('/docs/')
		elif to == 'github':
			self._openWebsite()
		elif to in range(len(update.CREATORS)):
			ui.viewFile(update.CREATORS[to][1])
		else:
			raise self._module.EditRefused('The About page has no link %s.' % to)

	def _onUndoMessage(self, client, message):
		changes, self._lastChanges = self._lastChanges, None
		if not changes:
			raise self._module.EditRefused('Nothing left to undo here. Use Ctrl+Z in the network editor.')
		if ui.undo.undoStack and ui.undo.undoStack[0] == UNDO_NAME:
			ui.undo.undo()
		else:
			# Something else was done since then, so undo only this edit
			self.restoreChanges(changes, True)

	def _remember(self, changes):
		ui.undo.startBlock(UNDO_NAME)
		try:
			ui.undo.addCallback(on_undo, {'studio': self.ownerComp, 'changes': changes})
		finally:
			ui.undo.endBlock()
		self._lastChanges = changes

	def _recordEdits(self, changes, parameter_ids=()):
		if changes:
			self._remember(changes)
			self._familyChanged(parameter_ids)

	def _onEditMessage(self, client, message):
		store, edits, arrange = self._store(), message['edits'], message.get('arrange')
		changes = store.Apply(edits)
		if arrange:      # {group, ids}, for the Groups page. Both are saved, or neither.
			try:
				changes = changes + self.ownerComp.op('FamilySettings').module.add_to_group(
					store, self.ownerComp.op('FamilyConfig').module,
					[row_id.split(':', 1)[1] for row_id in arrange['ids']], arrange['group'])
			except Exception:
				self._module.restore(changes, True)
				raise
		self._recordEdits(changes, {e['id'] for e in edits if e['field'] in ('help', 'kept')})
		ids = {e['id'] for e in edits}.union(arrange['ids'] if arrange else ())
		name = ids.pop().split(':', 1)[1] if len(ids) == 1 else '%d operators' % len(ids)
		self._send(client, {
			'type': 'result', 'ok': True, 'undo': bool(changes),
			'text': 'Saved %s.' % name if changes else 'Nothing to save.'})

	def restoreChanges(self, changes, is_undo):
		if hasattr(changes, 'applyRename'):
			try:
				event = self._applyRename(changes, not is_undo)
				text = 'Renamed %s to %s.' % (event['from'], event['to'])
			except self._module.EditRefused as exc:
				self._broadcast({'type': 'notice', 'ok': False, 'text': 'Could not restore the type. %s' % exc})
				return
			self._broadcast({'type': 'notice', 'text': text})
			return
		skipped = self._module.restore(changes, is_undo)
		self._familyChanged()
		text = 'Undone.' if is_undo else 'Redone.'
		if skipped:
			text += ' %d edited since then and left as is.' % skipped
		self._broadcast({'type': 'notice', 'text': text})

	def _familyChanged(self, parameter_ids=()):
		self._store().RefreshFamily()
		self._broadcast(self._snapshot())
		for row_id in parameter_ids:
			self._broadcast(self._describeParameters(row_id))

	def _describeParameters(self, row_id):
		also = [tuple(key) for key in self._droppedPars.get(row_id, ())]
		return {'type': 'parameters', 'id': row_id, 'parameters': self._store().Parameters(row_id, also)}

	def _sendCopies(self, client, row_id):
		self._send(client, self._describeCopies(self._store(), row_id))

	def _describeCopies(self, store, row_id):
		paths = store.Copies(row_id)
		link = self._link(store).Status(paths) if paths else None
		return {'type': 'copies', 'id': row_id, 'paths': paths, 'link': link}

	def _sendComparison(self, client, path):
		self._send(client, dict(self.Compare(path), type='comparison'))

	def _answer(self, client, text, notes=()):
		self._send(client, {'type': 'result', 'ok': True, 'text': ' '.join([text] + list(notes))})

	def _snapshot(self):
		target = self.ownerComp.par.Family.eval()
		snap = {'type': 'snap', 'families': [], 'choices': [], 'family': '', 'path': '', 'package': '',
		        'target': target.path if target else '', 'legacy': False, 'version': '', 'problem': '', 'fix': None,
		        'warning': '', 'groups': [], 'operators': [], 'build': app.build, 'about': self._about(),
		        'platform': 'windows' if os.name == 'nt' else 'mac'}
		try:
			known = self._layout.catalog()
			for path, entry in sorted(known.items(), key=lambda pair: (pair[1]['name'].lower(), pair[0])):
				comp = entry['family']
				snap['families'].append(entry['name'])
				snap['choices'].append({'path': path, 'name': entry['name'], 'installed': entry['installed'],
				                        'legacy': self._layout.is_legacy(comp), 'color': _tab_color(comp)})
			family = self._familyFor(target, known)
			if self._layout.is_family(family):
				if self._selectedFamily != family.id:
					self._lastChanges = None
					self._droppedPars = {}
					self._selectedFamily = family.id
				snap.update(path=family.path, legacy=self._layout.is_legacy(family),
				            package=self._layout.package_of(family).path)
				if snap['legacy'] and self.ownerComp.op('FamilyMigrate'):
					snap['wrapProblem'] = self._migrator().PackageProblem(family)
			store = self._store(family, known)
		except self._module.EditRefused as e:
			snap['problem'], snap['fix'] = str(e), e.fix
			return snap
		settings, config = self.ownerComp.op('FamilySettings'), self.ownerComp.op('FamilyConfig')
		snap['canRename'] = bool(settings and config and self.ownerComp.op('OperatorRename'))
		if settings and config:
			snap['callbacks'] = settings.module.callbacks(store.family)
			try:
				snap['settings'] = settings.module.describe(store, config.module)
			except (ValueError, TypeError, IndexError) as exc:
				snap['settingsProblem'] = 'Check the family data in TouchDesigner. %s' % exc
		else:
			snap['settingsProblem'] = 'Update Studio to enable the family editor.'
		rows, promoter = store.Operators(), self._promoter(store)
		if any(row['source'] != 'embedded' for row in rows):
			folder = self.ownerComp.par.Releasefolder.eval() or RELEASE_FOLDER
			self.ownerComp.op('FamilyRelease').module.FamilyRelease(
				store, self.ownerComp.op('ReleaseRules').module, os.path.join(project.folder, folder), None
			).FileStatus(rows, self._fileDigests, self._firstSeen)
		for row in rows:
			if row['source'] == 'embedded':
				row['previous'] = promoter.HasPrevious(row['type'])
			else:
				row['previous'] = store.operator_file.OperatorFile(store, row['file']).HasPrevious()
		snap.update({'family': store.name, 'path': store.family.path, 'operators': rows, 'color': _tab_color(store.family),
		             'warning': self._placementWarning(store), 'groups': store.Groups(rows), 'version': str(store.family.par.Version.eval())})
		return snap

	def _about(self):
		version, update = self.ownerComp.par['Version'], self.ownerComp.op('StudioUpdate')
		return {'version': str(version.eval()) if version is not None else '',
		        'creators': [name for name, _ in update.module.CREATORS] if update else []}

	def _placementWarning(self, store):
		for comp in (store.package, store.family, store.ext.operators_comp):
			if comp and self.ownerComp.path.startswith(comp.path.rstrip('/') + '/'):
				return ('The studio is inside %s and would be released with the family. '
				        'Move %s out of it.' % (comp.path, self.ownerComp.name))
		return ''

	def _send(self, client, message):
		# A page that is older than this one reloads instead of reading a message it may not understand
		page = zlib.crc32(self.ownerComp.op('page').text.encode())
		self._server.webSocketSendText(client, json.dumps(dict(message, page=page)))

	def _broadcast(self, message):
		for client in self._server.webSocketConnections:
			self._send(client, message)

# endregion

# region Parameters

	@property
	def studioUpdate(self):
		if self._studioUpdate is None:
			self._studioUpdate = self.ownerComp.op('StudioUpdate').module.StudioUpdater(self.ownerComp)
		return self._studioUpdate

	def _onAboutPulse(self, par):
		self._openWebsite('/')

	def _onLicensePulse(self, par):
		self.ownerComp.op('LICENSE').openViewer()

	def _onTdxfamcreators0supportPulse(self, par):
		ui.viewFile(self.ownerComp.op('StudioUpdate').module.CREATORS[0][1])

	def _onTdxfamcreators1supportPulse(self, par):
		ui.viewFile(self.ownerComp.op('StudioUpdate').module.CREATORS[1][1])

	def _onCheckPulse(self, par):
		self.studioUpdate.check()

	def _onUpdatePulse(self, par):
		self.studioUpdate.update()

	def _onOpenPulse(self, par):
		self.Open()

	def _onOpeninbrowserPulse(self, par):
		self.OpenInBrowser()

	def _onCreatehooksPulse(self, par):
		self._createHooks()

	def _createHooks(self):
		"""The DAT with the release hooks, beside the studio. Creates it from the template once."""
		studio, network = self.ownerComp, self.ownerComp.parent()
		dat = studio.par.Releasehooks.eval()
		if dat is None:
			x, y = self._freeSpot(network, 130, 90, studio.nodeX, studio.nodeY - 200)
			dat = network.create(textDAT, studio.name + '_hooks')
			dat.nodeX, dat.nodeY = x, y
			dat.par.language = 'python'
			dat.text = studio.op('release_hooks').text
			studio.par.Releasehooks = dat
		return dat

	def _onMenubuttonValueChange(self, par, prev):
		self.ensureMenuButton()

	def _onFamilyValueChange(self, par, prev):
		self._broadcast(self._snapshot())

# endregion
