"""Migration: create the TDXFam_studio companion COMP next to the family COMP.

Run ONCE in the main TDXFam_DEV.toe (TD 2023), with the checkout on the
branch that holds this file, from TouchDesigner's textport:

	exec(open(project.folder + '/scripts/migrations/family_studio.py', encoding='utf-8').read())

wait for the line about Private Investigator, then save the project. Set DRY_RUN = True below to only print what would change.
Safe to run again. It upgrades the old stock Family File to TDXFam_create.tox
and keeps custom values.

What it does:
 1. Finds the family COMP: the parent of the DAT whose file is
    install_scripts/OpFamExt.py (exactly one, else it stops).
 2. Creates the Container TDXFam_studio beside it, or finds the one that already
    has the file studio/StudioExt.py in it, and gives it its grey color and big tile
    (COLOR and TILE below).
 3. Adds the DATs that load studio/*.py and the built page
    studio/ui/dist/index.html, a Web Server DAT and a Parameter Execute DAT, and a
    Web Client DAT that asks GitHub for the release a new family is made from.
 4. Adds webBrowser from the palette of the running TouchDesigner build, which fills
    the panel, and a Window COMP to open the panel in.
 5. Adds the Studio and About pages and points Family at the family COMP. Release Folder,
    Release Hooks and Create Hooks on it belong to the Release page: where the files go and
    the DAT with your own steps. Nothing is written until a release is made.
 6. Adds the button for TouchDesigner's main menu bar in `menubar`, and
    studio/vendor/FNS_MainMenuRegistry.tox as a virtual file of the studio. The studio
    itself adds the registry from that file, in TD 2025 and newer.
 7. In TD 2023 only: adds the studio to Private Investigator, the same way as
    TDXFam_create. That saves modules/suspects/TDXFam_studio.tox and links the COMP
    to it. From then on Save and Release work from Private Investigator, and Release
    writes modules/release/TDXFam_studio.tox. Other builds skip this step, because a
    .tox saved there does not load in TD 2023.

Rerun after an update to add missing DATs and parameters. FamilyLayout resolves
TDFam and TDXFam packages. FamilyMigrate provides an optional upgrade to TDXFam.

TDXFam_create itself is not changed. The studio is a separate component, so it is
not part of a family release.

Keep this file ASCII. It must run in TD 2023.
"""

DRY_RUN = False
SEARCH_ROOT = '/'        # narrow this if the anchor is found more than once

TOPIC = 'family_studio'
FAMILY_FILE = 'install_scripts/OpFamExt.py'
STUDIO_FILE = 'studio/StudioExt.py'
NAME = 'TDXFam_studio'
PAGE = 'Studio'
PORT = 9987
COLOR = (0.35, 0.35, 0.35)                         # the studio's tile in the network
TILE = (612, 398)                                  # node width and height, big enough to read the panel
BROWSER_TOX = '/Palette/Tools/webBrowser.tox'      # in app.samplesFolder
RELEASE_BUILD = '2023.'                            # the only build that may save the .tox
SUSPECT_TAG = 'pi_suspect'
REGISTRY_FILE = 'studio/vendor/FNS_MainMenuRegistry.tox'
ICON_FONT = 'Material Design Icons'                # comes with TouchDesigner
ICON = chr(0xF1353)                                # pencil and ruler
TOOLTIP = ('TDXFam studio. Click to open it. Drop an operator to compare it with its master or to add it '
           'to the family, or a parameter to describe it and choose if placed operators keep its value.')

# name, operator type, file, language, x, y
MODULES = (
	('StudioExt', textDAT, STUDIO_FILE, 'python', 0, 0),
	('OperatorStore', textDAT, 'studio/OperatorStore.py', 'python', 200, 0),
	('OperatorCompare', textDAT, 'studio/OperatorCompare.py', 'python', 600, 0),
	('OperatorPromote', textDAT, 'studio/OperatorPromote.py', 'python', 0, -400),
	('OperatorRetain', textDAT, 'studio/OperatorRetain.py', 'python', 400, -400),
	('MenuButton', textDAT, 'studio/MenuButton.py', 'python', 600, -400),
	('drop_callbacks', textDAT, 'studio/drop_callbacks.py', 'python', 200, -400),
	('OperatorFile', textDAT, 'studio/OperatorFile.py', 'python', 0, -800),
	('CopyLink', textDAT, 'studio/CopyLink.py', 'python', 0, -600),
	('FamilyRelease', textDAT, 'studio/FamilyRelease.py', 'python', 200, -600),
	('ReleaseRules', textDAT, 'studio/ReleaseRules.py', 'python', 400, -600),
	('release_hooks', textDAT, 'studio/release_hooks.py', 'python', 600, -600),
	('page', textDAT, 'studio/ui/dist/index.html', 'text', 400, 0),
	('web_callbacks', textDAT, 'studio/web_callbacks.py', 'python', 0, -200),
	('webserver', webserverDAT, None, None, 200, -200),
	('parexec', parameterexecuteDAT, 'studio/parexec.py', None, 400, -200),
	('pre_release', textDAT, 'studio/pre_release.py', 'python', 600, -200),
	('window', windowCOMP, None, None, 800, -200),
	('menubar', baseCOMP, None, None, 800, -400),
	('button_clicks', panelexecuteDAT, 'studio/button_clicks.py', None, 1000, -400),
	('FamilySource', textDAT, 'studio/FamilySource.py', 'python', 200, -800),
	('client_callbacks', textDAT, 'studio/client_callbacks.py', 'python', 400, -800),
	('webclient', webclientDAT, None, None, 600, -800),
	('FamilyMigrate', textDAT, 'studio/FamilyMigrate.py', 'python', 800, -800),
	('FamilyLayout', textDAT, 'studio/FamilyLayout.py', 'python', 1000, -800),
	('FamilySettings', textDAT, 'studio/FamilySettings.py', 'python', 1000, 0),
	('FamilyConfig', textDAT, 'install_scripts/src/config_system.py', 'python', 1000, -200),
	('FamilyWatch', textDAT, 'install_scripts/config_datexec.py', 'python', 1000, -600),
	('FamilyOpManager', textDAT, 'install_scripts/OpFamRegistry/src/OpManager.py', 'python', 1200, 0),
	('FamilyShortcutManager', textDAT, 'install_scripts/OpFamRegistry/src/ShortcutManager.py', 'python', 1200, -200),
	('OperatorRename', textDAT, 'studio/OperatorRename.py', 'python', 1200, -400),
	('StudioUpdate', textDAT, 'studio/StudioUpdate.py', 'python', 1200, -600),
	('LICENSE', textDAT, None, 'text', 1200, -800),
)

ABOUT_MODULES = ('FamilySource', 'StudioUpdate', 'LICENSE', 'StudioExt')
ABOUT_PULSES = ('About', 'License', 'Tdxfamcreators0support', 'Tdxfamcreators1support', 'Check', 'Update')
ABOUT_FIELDS = (
	('About', 'Pulse', 'About', 'Open the TDXFam project on GitHub.'),
	('License', 'Pulse', 'License', 'Read the credits and Apache License bundled with Studio.'),
	('Tdxfamcreators', 'Sequence', 'TDXFam Creators', 'The creators of TDXFam.'),
	('Version', 'Str', 'Studio Version', 'Version of this Studio component, independent of the selected family.'),
	('Updatestatus', 'Str', 'Update Status', 'Result of the last Studio update check in this session.'),
	('Check', 'Pulse', 'Check for Updates', 'Check the latest release in Repository for TDXFam_studio.tox.'),
	('Update', 'Pulse', 'Update Studio', 'Confirm a newer Studio release. Back up this Studio and keep its settings.'),
)
ABOUT_STATE = 'me.ext.StudioExt.studioUpdate.'

# name, style, label, default, help
PARAMETERS = (
	('Family', 'COMP', 'Family', None,
	 'Choose a TDFam or TDXFam family COMP or its package. Studio offers Install when needed.'),
	('Open', 'Pulse', 'Open', None,
	 'Starts the server if needed and opens the studio in its own window.'),
	('Openinbrowser', 'Pulse', 'Open in Browser', None,
	 'Starts the server if needed and opens the studio in your default web browser instead.'),
	('Active', 'Toggle', 'Active', False,
	 'On: the studio runs. Off: its server and browser are stopped, which costs nothing. '
	 'Open turns it on. Only pages opened from here can connect, and only on this computer.'),
	('Port', 'Int', 'Port', PORT,
	 'Network port of the studio page on this computer. Change it if another program uses it, '
	 'which also restarts the studio.'),
	('Menubutton', 'Toggle', 'Menu Bar Button', True,
	 'Shows an icon in the main menu bar of TouchDesigner that opens the studio. Operators and '
	 'parameters can be dropped on it.'),
	('Releasefolder', 'Folder', 'Release Folder', 'releases',
	 'Where the Release page writes: one folder per family, with the files and a record of every '
	 'release. Relative to the project folder.'),
	('Releasehooks', 'DAT', 'Release Hooks', None,
	 'A DAT with your own functions for the steps of a release, for example more checks or an '
	 'upload. Empty: no hooks.'),
	('Createhooks', 'Pulse', 'Create Release Hooks', None,
	 'Creates the DAT for Release Hooks beside the studio, with every hook explained. Does nothing '
	 'if there is one.'),
	('Repository', 'Str', 'Repository', '1107317297',
	 'GitHub repository for Studio updates and New Family downloads: its ID, which stays the same when it '
	 'is renamed or moved, or owner/name. Use a repository you trust.'),
	('Familyfile', 'Str', 'Family File', 'TDXFam_create.tox',
	 'The TDXFam_create template in that release. It must bundle TDXFamRegistry.'),
	('Downloadfolder', 'Folder', 'Download Folder', '',
	 'Where downloaded releases are kept, with the version at the end of the file name. Empty: the '
	 'folder TDXFam in your palette folder, where the registries are kept too.'),
)


def _log(msg):
	print('[%s migration] %s' % (TOPIC, msg))


def _file_of(dat):
	return str(dat.par.file.eval()).replace('\\', '/') if hasattr(dat.par, 'file') else ''


def _parents_of(filename):
	return [d.parent() for d in op(SEARCH_ROOT).findChildren(type=DAT) if _file_of(d) == filename]


def _set(target, name, value):
	"""Set a built-in parameter if it exists in this build and is different."""
	par = getattr(target.par, name, None)
	if par is not None and par.mode == ParMode.CONSTANT and par.eval() != value:
		par.val = value


def _free_spot(network, beside, width, height):
	"""A free tile to the right of `beside`, on the 200 grid and 60 units away from any other."""
	gap = 60
	tiles = [c for c in network.findChildren(maxDepth=1)]
	for row in range(0, 12):
		for column in range(0, 6):
			x = (int(beside.nodeX + beside.nodeWidth) // 200 + 1 + column) * 200
			y = round(beside.nodeY / 200.0) * 200 - row * 200
			if not any(x < c.nodeX + c.nodeWidth + gap and c.nodeX < x + width + gap
			           and y < c.nodeY + c.nodeHeight + gap and c.nodeY < y + height + gap
			           for c in tiles):
				return x, y
	return None


def _set_look(studio):
	"""The studio's color and tile size in the network."""
	color = tuple(round(v, 3) for v in studio.color)
	size = (studio.nodeWidth, studio.nodeHeight)
	if color == COLOR and size == TILE:
		return
	_log('%s color %s and tile %s on %s' % ('would set' if DRY_RUN else 'setting', COLOR, TILE, studio.path))
	if not DRY_RUN:
		studio.color = COLOR
		studio.nodeWidth, studio.nodeHeight = TILE


def _module_text(entry):
	def read(relative):
		with open(project.folder + '/' + relative, encoding='utf-8-sig') as source:
			return source.read().strip()
	if entry[0] == 'LICENSE':
		return read('NOTICE') + '\n\n' + read('LICENSE')
	return read(entry[2])


def _pending_modules(studio, names):
	"""Plan a partial upgrade before touching the first DAT. Never take over another file."""
	entries = {m[0]: m for m in MODULES}
	pending = []
	for name in names:
		entry = entries[name]
		_, kind, filename, _, x, y = entry
		source = _module_text(entry)
		if filename and filename.endswith('.py'):
			compile(source, filename, 'exec')
		existing = studio.op(name)
		if existing is None:
			for other in studio.children:
				if (x < other.nodeX + other.nodeWidth and x + 130 > other.nodeX
						and y < other.nodeY + other.nodeHeight and y + 90 > other.nodeY):
					raise RuntimeError('The position for %s is occupied by %s. Move it before migrating.' % (name, other.path))
		else:
			if not isinstance(existing, kind) or _file_of(existing) not in ('', filename):
				raise RuntimeError('Unexpected operator or file at ' + existing.path)
			same = existing.text.strip().replace('\r', '') == source
			synced = existing.par.syncfile.eval()
			if name == 'LICENSE':
				if same:
					continue
				if existing.text.strip() and 'tdxfam_studio_license' not in existing.tags:
					raise RuntimeError('Keep the custom DAT at %s safe. Resolve the name conflict first.' % existing.path)
			else:
				wanted = filename.startswith('studio/')
				if (not _file_of(existing) or (wanted and not synced)) and existing.text.strip() and not same:
					raise RuntimeError('Keep the custom DAT at %s safe. Resolve the name conflict first.' % existing.path)
				if same and _file_of(existing) == filename and synced == wanted:
					continue
		pending.append(entry)
	return pending


def _refresh_modules(studio, modules):
	_add_modules(studio, modules)
	for entry in modules:
		dat = studio.op(entry[0])
		if not dat or dat.text.strip().replace('\r', '') != _module_text(entry):
			raise RuntimeError('Could not load %s/%s. Check its file link before saving.' % (studio.path, entry[0]))


def _about_plan(studio):
	"""Check the whole COMP namespace, including the names the creator sequence will occupy."""
	missing = []
	fields = [(name, style) for name, style, *_ in ABOUT_FIELDS]
	fields += [('Tdxfamcreators%d%s' % (i, suffix), style)
	           for i in range(2) for suffix, style in (('name', 'Str'), ('support', 'Pulse'))]
	for name, style in fields:
		par = studio.par[name]
		if par is None:
			missing.append(name)
		elif par.page.name != 'About' or par.style != style:
			raise RuntimeError('Check the existing %s.%s before adding About.' % (studio.path, name))
	if studio.par['Tdxfamcreators'] is not None:
		seq = studio.seq.Tdxfamcreators
		if seq.blockSize != 2 or seq.numBlocks != 2 or any(n.startswith('Tdxfamcreators') for n in missing):
			raise RuntimeError('Resolve the custom Tdxfamcreators sequence on ' + studio.path)
	else:
		if any(studio.par[n] is not None for n, _ in fields if n.startswith('Tdxfamcreators')):
			raise RuntimeError('Resolve the existing creator parameters on ' + studio.path)
		for name in ('Name', 'Support'):
			if studio.par[name] is not None:
				raise RuntimeError('Keep the existing %s.%s safe before creating the sequence.' % (studio.path, name))
	events = studio.op('parexec')
	if events is not None:
		watched = events.par.pars
		if watched.mode != ParMode.CONSTANT:
			raise RuntimeError('Check the parameter list on ' + events.path)
		if not set(ABOUT_PULSES).issubset(watched.eval().split()):
			missing.append('parexec')
	return missing


def _add_about(studio):
	"""Create native credits and update controls on the Studio COMP, independent of any family."""
	page = next((p for p in studio.customPages if p.name == 'About'), None)
	if page is None:
		page = studio.appendCustomPage('About')
	module = studio.op('StudioUpdate').module
	for name, style, label, help_text in ABOUT_FIELDS:
		par = studio.par[name]
		if par is None:
			par = getattr(page, 'append' + style)(name, label=label, replace=False)[0]
			if style == 'Sequence':
				page.appendStr('Name', label='Name', replace=False)
				page.appendPulse('Support', label='Support', replace=False)
				seq = studio.seq[name]
				seq.blockSize = 2
				seq.numBlocks = len(module.CREATORS)
		par.label, par.help = label, help_text
		if name == 'Tdxfamcreators':
			par.readOnly = True
			for block, (author, url) in zip(studio.seq[name], module.CREATORS):
				credit = block.par.Name
				credit.default = author
				if credit.eval() != author:
					credit.val = author
				credit.readOnly = True
				credit.help = 'TDXFam creator'
				block.par.Support.help = 'Visit ' + url
		elif name == 'Version':
			par.startSection = True
			par.default = module.VERSION
			if par.eval() != module.VERSION:
				par.val = module.VERSION
			par.readOnly = True
		elif name == 'Updatestatus':
			par.expr = ABOUT_STATE + "status.val if me.extensionsReady else ''"
			par.readOnly = True
		elif name == 'Check':
			par.enableExpr = 'not ' + ABOUT_STATE + 'busy.val if me.extensionsReady else False'
		elif name == 'Update':
			par.enableExpr = ABOUT_STATE + 'available.val if me.extensionsReady else False'
	watch = studio.op('parexec').par.pars
	existing = watch.eval().split()
	if not set(ABOUT_PULSES).issubset(existing):
		watch.val = ' '.join(existing + [p for p in ABOUT_PULSES if p not in existing])
	studio.par.Repository.help = next(row[4] for row in PARAMETERS if row[0] == 'Repository')


def _add_modules(studio, modules=MODULES):
	for name, kind, filename, language, x, y in modules:
		dat = studio.op(name)
		if dat is None:
			_log('%s %s/%s' % ('would add' if DRY_RUN else 'adding', studio.path, name))
			if DRY_RUN:
				continue
			dat = studio.create(kind, name)
			for docked in dat.docked:
				docked.destroy()
			dat.nodeX, dat.nodeY = x, y
			dat.viewer = False
		if DRY_RUN:
			continue
		if language:
			_set(dat, 'language', language)
		if name == 'LICENSE':
			dat.text = _module_text((name,))
			dat.tags.add('tdxfam_studio_license')
		if filename and _file_of(dat) != filename:
			dat.par.file = filename
		# Family runtime sources are already owned by the template. Studio reads a copy.
		shared = filename and filename.startswith('install_scripts/')
		if filename:
			_set(dat, 'syncfile', 0 if shared else 1)
			dat.par.loadonstartpulse.pulse()
		# Not the page: Private Investigator can write a header into tagged files
		if filename and filename.endswith('.py') and not shared:
			dat.tags.add(SUSPECT_TAG)


def _add_browser(studio):
	if studio.op('webBrowser') is not None:
		return
	_log('%s %s/webBrowser' % ('would add' if DRY_RUN else 'adding', studio.path))
	if DRY_RUN:
		return
	# The palette file wraps the component in another COMP that only holds its icon
	holder = studio.create(baseCOMP, 'palette_loader')
	holder.loadTox(app.samplesFolder + BROWSER_TOX)
	source = next((c for c in holder.findChildren(type=containerCOMP) if c.op('webrender1')), None)
	if source is None:
		_log('WARNING no browser found in %s: add the palette webBrowser by hand' % BROWSER_TOX)
	else:
		browser = studio.copy(source, name='webBrowser')
		browser.nodeX, browser.nodeY = 800, 0
	holder.destroy()


def _add_button(studio):
	"""The button is in a Base COMP, so it is not part of the panel of the studio."""
	menubar = studio.op('menubar')
	button = menubar.op('button')
	if button is None:
		button = menubar.create(textCOMP, 'button')
		for docked in button.docked:
			docked.destroy()
		button.nodeX, button.nodeY = 0, 0
	tooltip = menubar.op('tooltip')
	if tooltip is None:
		tooltip = menubar.create(textDAT, 'tooltip')
		tooltip.nodeX, tooltip.nodeY = 0, -200
	if tooltip.text != TOOLTIP:
		tooltip.text = TOOLTIP
	for name, value in (('w', 20), ('h', 19), ('text', ICON), ('legacyfontselection', True), ('font', ICON_FONT),
	                    ('fontsize', 14), ('callbacks', ''), ('fontcolorr', 0.8), ('fontcolorg', 0.8),
	                    ('fontcolorb', 0.8), ('bgalpha', 1), ('helpdat', 'tooltip'),
	                    ('borderar', 0.43), ('borderag', 0.43), ('borderab', 0.43),
	                    ('leftborder', 'bordera'), ('rightborder', 'bordera'),
	                    ('bottomborder', 'bordera'), ('topborder', 'bordera'),
	                    ('drop', 'usecallbacks'), ('dragdropcallbacks', '../drop_callbacks')):
		_set(button, name, value)
	for name in ('bgcolorr', 'bgcolorg', 'bgcolorb'):
		par = getattr(button.par, name)
		if par.expr != '0.35 if me.panel.rollover else 0.2':
			par.expr = '0.35 if me.panel.rollover else 0.2'
	clicks = studio.op('button_clicks')
	for name, value in (('panels', 'menubar/button'), ('panelvalue', 'lselect'), ('offtoon', True),
	                    ('whileon', False), ('ontooff', False), ('whileoff', False), ('valuechange', False),
	                    ('active', True)):
		_set(clicks, name, value)

	with open(project.folder + '/' + REGISTRY_FILE, 'rb') as f:
		wanted = f.read()
	name = REGISTRY_FILE.rsplit('/', 1)[1]
	known = next((v for v in studio.vfs if v.name == name), None)
	if known is not None and bytes(known.byteArray) == wanted:
		return
	_log('adding %s to the virtual files of %s' % (name, studio.path))
	if known is not None:
		known.destroy()
		old = menubar.op('FNS_MainMenuRegistry')      # the studio adds the new one
		if old is not None:
			old.destroy()
	studio.vfs.addByteArray(bytearray(wanted), name)


def _upgrade_family_file(studio):
	"""Only the stock asset changed. Preserve custom file names and expressions."""
	par = studio.par['Familyfile']
	if par is None:
		return
	old, new = 'TDFam_create.tox', 'TDXFam_create.tox'
	replace = par.mode == ParMode.CONSTANT and par.eval() == old
	if replace or par.default == old:
		_log(('would update' if DRY_RUN else 'updating') + ' the stock Family File to ' + new)
		if not DRY_RUN:
			if par.default == old:
				par.default = new
			if replace:
				par.val = new


def _add_parameters(studio, family):
	page = next((p for p in studio.customPages if p.name == PAGE), None)
	if page is None:
		page = studio.appendCustomPage(PAGE)
	for name, style, label, default, help_text in PARAMETERS:
		par = getattr(studio.par, name, None)
		if par is None:
			_log('adding parameter %s' % name)
			par = getattr(page, 'append' + style)(name, label=label)[0]
			if default is not None:
				par.default = default
				# The two 2025 worktrees often run simultaneously on the same host.
				if name == 'Port' and app.build.startswith('2025.') and project.folder.rstrip('/').endswith('-wt-dev'):
					default += 1
				par.val = default
			if name == 'Family':
				par.val = family
		elif par.style != style:
			_log('WARNING %s.%s is a %s, expected %s: left untouched, check it'
			     % (studio.path, name, par.style, style))
			continue
		par.help = help_text
	studio.par.Releasefolder.startSection = True
	studio.par.Repository.startSection = True
	port = studio.par.Port
	port.min, port.max, port.clampMin, port.clampMax = 1024, 65535, True, True
	port.normMin, port.normMax = 9900, 9999


def _connect(studio):
	_set(studio, 'parentshortcut', 'Studio')
	# webBrowser fills the panel and uses the settings of its parent
	_set(studio, 'drop', 'usecallbacks')
	_set(studio, 'dragdropcallbacks', './drop_callbacks')
	server = studio.op('webserver')
	_set(server, 'callbacks', 'web_callbacks')
	_set(server, 'localaddress', '127.0.0.1')      # TD 2025 and newer, skipped in 2023
	for name, source in (('active', 'Active'), ('port', 'Port')):
		par = getattr(server.par, name)
		expression = 'parent.Studio.par.%s' % source
		if par.expr != expression:
			par.expr = expression
	client = studio.op('webclient')
	for name, value in (('callbacks', 'client_callbacks'), ('reqmethod', 'get'), ('includeheader', False), ('timeout', 30000)):
		_set(client, name, value)
	browser = studio.op('webBrowser')
	if browser is not None:
		if browser.par.externaltox.expr:      # left in the palette file, points at a Downloads folder
			browser.par.externaltox.expr = ''
			browser.par.externaltox = ''
		_set(browser, 'hmode', 'fill')
		_set(browser, 'vmode', 'fill')
		_set(browser, 'display', True)
		# Studio owns Address. The palette's manual address handler reads info1
		# before the renderer has a URL on cold start. Keep its pulse handlers.
		_set(browser, 'Changeaddress', 0)
		# Left on, it sends every key pressed in TouchDesigner to the page
		browser.op('keyboardin1').par.active.expr = 'parent.WebBrowser.panel.inside'
		manual = browser.op('parexec1')
		if manual and "par.name == 'Address'" in manual.text:
			watched = manual.par.pars.eval().split()
			if 'Address' in watched:
				watched.remove('Address')
				_set(manual, 'pars', ' '.join(watched))
		for name, expression in (('Active', 'parent.Studio.par.Active'),
		                         ('Address', "parent.Studio.fetch('address', 'about:blank')")):
			par = getattr(browser.par, name)
			if par.expr != expression:
				par.expr = expression
	window = studio.op('window')
	for name, value in (('winop', '..'), ('title', 'TDXFam studio'), ('justifyh', 'center'),
	                    ('justifyv', 'center'), ('closeescape', False)):
		_set(window, name, value)
	parexec = studio.op('parexec')
	for name, value in (('op', '..'), ('pars', 'Family Open Openinbrowser Menubutton Createhooks'), ('custom', True), ('builtin', False),
	                    ('valuechange', True), ('onpulse', True), ('active', True)):
		_set(parexec, name, value)
	extension = "op('./StudioExt').module.StudioExt(me)"
	if studio.par.ext0object.eval() != extension:
		studio.par.ext0object.val = extension
		studio.par.ext0name.val = 'StudioExt'
		studio.par.ext0promote.val = True
		studio.par.reinitextensions.pulse()


def _annotate(studio):
	# Copy the stock annotation without taking keyboard focus during replay.
	master = getattr(op, 'TDAnnotate', None)
	if master is None or master.op('annotate') is None:
		return
	# op() cannot see utility operators. Skip annotations on older builds
	# without the option to find an existing one.
	try:
		existing = studio.findChildren(name='studio_modules', maxDepth=1, includeUtility=True)
	except TypeError:
		return
	if existing:
		return
	box = studio.copy(master.op('annotate'), name='studio_modules')
	box.utility = True
	box.par.Titletext = 'Family Studio'
	box.nodeX, box.nodeY = -200, -1000
	box.nodeWidth, box.nodeHeight = 1600, 1400


def _add_to_investigator(studio):
	"""Let Private Investigator save the studio as a .tox of its own and link it."""
	if studio.par.externaltox.eval():
		_log('studio is saved in %s' % studio.par.externaltox.eval())
		return
	if not app.build.startswith(RELEASE_BUILD):
		_log('skipped Private Investigator: TD %s must not save the .tox, run this in the main toe too' % app.build)
		return
	investigators = [d.parent() for d in op('/').findChildren(type=textDAT, name='PrivateInvestigator')]
	if len(investigators) != 1:
		_log('WARNING expected one Private Investigator, found %s: add %s to it by hand'
		     % ([c.path for c in investigators], studio.path))
		return
	investigators[0].Add(studio)
	_log('Private Investigator saved %s. Save the project now.' % studio.par.externaltox.eval())


def _preflight(family):
	"""Check inputs before adding the first operator or changing family parameters."""
	import os
	studios = _parents_of(STUDIO_FILE)
	if len(studios) > 1:
		raise RuntimeError('Several studios: %s. Check SEARCH_ROOT.' % [s.path for s in studios])
	studio = studios[0] if studios else None
	if not studio and family.parent().op(NAME):
		raise RuntimeError('%s is occupied by a different component.' % NAME)
	if not studio and _free_spot(family.parent(), family, *TILE) is None:
		raise RuntimeError('No space for the studio near ' + family.path)
	files = [project.folder + '/' + f for f in [REGISTRY_FILE, 'NOTICE', 'LICENSE'] + [m[2] for m in MODULES if m[2]]]
	if not studio or not studio.op('webBrowser'):
		files.append(app.samplesFolder + BROWSER_TOX)
	missing = [path for path in files if not os.path.isfile(path)]
	if missing:
		raise RuntimeError('Missing Studio files: ' + ', '.join(missing))
	if studio:
		_about_plan(studio)
		_pending_modules(studio, ABOUT_MODULES)
		for name, style, *_ in PARAMETERS:
			if studio.par[name] is not None and studio.par[name].style != style:
				raise RuntimeError('Check the existing %s.%s before migrating.' % (studio.path, name))
		for name, kind, filename, *_ in MODULES:
			child = studio.op(name)
			if child is not None and (not isinstance(child, kind) or
			                          (filename and _file_of(child) not in ('', filename))):
				raise RuntimeError('Unexpected operator or file at ' + child.path)


def migrate():
	_log(('DRY RUN: ' if DRY_RUN else '') + 'searching %s for %s' % (SEARCH_ROOT, FAMILY_FILE))
	families = _parents_of(FAMILY_FILE)
	if len(families) != 1:
		_log('STOP: expected exactly one DAT whose file is %s, found it in %s. '
		     'Set SEARCH_ROOT and run again.' % (FAMILY_FILE, [c.path for c in families]))
		return
	family = families[0]
	_log('family component is %s' % family.path)
	if not globals().get('_DEV_STUDIO_BATCH'):
		_preflight(family)

	studios = _parents_of(STUDIO_FILE)
	if len(studios) > 1:
		_log('STOP: %s is loaded in more than one COMP: %s' % (STUDIO_FILE, [c.path for c in studios]))
		return
	if studios:
		studio = studios[0]
		_log('studio exists at %s' % studio.path)
	else:
		network = family.parent()
		if network.op(NAME) is not None:
			_log('STOP: %s exists but has no %s in it' % (network.op(NAME).path, STUDIO_FILE))
			return
		spot = _free_spot(network, family, TILE[0], TILE[1])
		if spot is None:
			_log('STOP: no free space near %s' % family.path)
			return
		_log('%s %s at %s' % ('would create' if DRY_RUN else 'creating', NAME, spot))
		if DRY_RUN:
			for module in MODULES:
				_log('would add %s' % module[0])
			return
		studio = network.create(containerCOMP, NAME)
		studio.nodeX, studio.nodeY = spot
		studio.par.w, studio.par.h = 1280, 800

	_set_look(studio)
	_add_modules(studio)
	_add_browser(studio)
	_upgrade_family_file(studio)
	if DRY_RUN:
		return
	_add_parameters(studio, family)
	_add_button(studio)
	_connect(studio)
	_add_about(studio)
	_annotate(studio)
	_log('%s is ready. Pulse Open on it to start.' % studio.path)
	run('args[0].ext.StudioExt.ensureMenuButton()', studio, delayFrames=20)
	# Later, so the files are loaded and the extension runs before the .tox is saved
	run(_add_to_investigator, studio, delayFrames=30)


if not globals().get('_DEV_STUDIO_BATCH'):
	migrate()
	_log('done')
