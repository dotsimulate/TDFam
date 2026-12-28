"""
Where a new family comes from: the newest release of TDXFam_create on GitHub, kept in a
folder of this computer, and the steps that make a family of it.

Downloads go where TDXFam already keeps its own: the folder TDXFam of the user palette, in
which the updater saves TDXFamRegistry_<version>.tox. The files here are named the same way
and lie beside them: TDXFam/<asset stem>_<version>.tox. Families load only
TDXFamRegistry_<version>.tox from that folder as a registry (installer.py), and families
up to v1.0.1 read only the old TDFam folder. Keep family downloads out of that folder.

Holds no state. What is being asked for is kept by the studio extension in `state`, the
files that are here are read from disk, and the family that is made is the only place
where its settings live.

The network is only reached through the Web Client DAT of the studio, so TouchDesigner
never waits for it. Only Load puts a new family in the project. Studio updates use a separate ReleaseClient.
"""

from contextlib import contextmanager
import hashlib
import json
import os
import re


API = 'https://api.github.com/'
FOLDER = 'TDXFam'      # in the user palette folder, beside the registries: where releases are kept, unless the studio names another folder
HEADERS = {'Accept': 'application/vnd.github+json', 'User-Agent': 'TDXFam-studio'}
REDIRECTS = 5
OPERATORS = ('embedded', 'folder')
# The tabs TouchDesigner has itself
BUILT_IN = ('COMP', 'TOP', 'CHOP', 'SOP', 'POP', 'MAT', 'DAT', 'CUSTOM')
PACKAGE_PAR = 'Packagecomp'
PACKAGE_LABEL = 'Package COMP'
LEGACY_TEMPLATE = re.compile(r'TDFam_create(?:[_-].*)?\.tox', re.IGNORECASE)


def empty_state():
	"""What is known about the release. `asked`: connection id -> (what, version, redirects so far)."""
	return {'known': 'no', 'problem': '', 'release': None, 'asked': {}, 'chosen': ''}


class ReleaseClient:
	"""One GitHub asset and its own request IDs. Studio and New Family share only the Web Client DAT."""

	def __init__(self, studio, state, refused, asset, validate_url=None):
		self.studio, self.state, self.refused = studio, state, refused
		self.asset, self.validate_url = asset, validate_url

	@property
	def file_name(self):
		return self.asset

	@property
	def repository(self):
		return str(self.studio.par.Repository.eval()).strip().strip('/')

	@property
	def title(self):
		page = re.match(r'https://github\.com/([\w.-]+/[\w.-]+)/releases/', (self.state['release'] or {}).get('page', ''))
		return page.group(1) if page else 'Repository %s' % self.repository if self.repository.isdigit() else self.repository

	@property
	def endpoint(self):
		if self.repository.isdigit():
			return API + 'repositories/' + self.repository
		if re.fullmatch(r'[\w.-]+/[\w.-]+', self.repository):
			return API + 'repos/' + self.repository
		raise self.refused('%s is not a repository on GitHub. Set Repository on %s to its ID or owner/name.'
		                   % (self.repository or 'Nothing', self.studio.path))

# region The release

	def AskLatest(self):
		"""Ask GitHub for the newest release. The answer comes in Received."""
		if any(a[0] == 'latest' for a in self.state['asked'].values()):
			return
		address = self.endpoint + '/releases/latest'
		self.state['problem'] = ''
		self._ask(address, ('latest', '', 0))

	def Download(self):
		"""Keep a verified download in memory until its caller decides how to use it."""
		release = self.state['release']
		if not release:
			raise self.refused('Ask for the newest release first.')
		self.state['problem'] = ''
		self.state.pop('data', None)
		self._ask(release['url'], ('file', release['version'], 0))
		return release['version']

	def Received(self, status, headers, data, connection):
		"""A response of the Web Client DAT. Returns True if the page has something new to show."""
		asked = self.state['asked'].pop(connection, None)
		if asked is None:
			return False
		code = int(status.get('code', 0))
		headers = {str(k).lower(): v for k, v in (headers or {}).items()}
		try:
			# A file is kept elsewhere, and a repository that was renamed answers from its old address
			if 300 < code < 400 and headers.get('location') and asked[2] < REDIRECTS:
				self._ask(headers['location'], (asked[0], asked[1], asked[2] + 1))
			elif code != 200:
				raise self.refused(self._http_problem(code, status, asked))
			else:
				self._read(asked, data)
		except (self.refused, OSError) as e:
			self._failed(asked, str(e))
		return True

	def Ended(self, connection, reason=''):
		"""A connection that closed. One that never answered has failed. Returns True if it had."""
		asked = self.state['asked'].pop(connection, None)
		if asked is None:
			return False
		self._failed(asked, 'No answer from GitHub%s. Check the network%s.'
		             % (': %s' % reason if reason else '', '' if asked[0] == 'site' else ', or choose a file you already have'))
		return True

	def _ask(self, url, what):
		client = self.studio.op('webclient')
		if client is None:
			raise self.refused('%s is missing its Web Client DAT. Update Studio and try again.' % self.studio.path)
		if self.validate_url:
			self.validate_url(url, what)
		try:
			connection = client.request(url, 'GET', header=HEADERS)
		except Exception as exc:
			raise self.refused('Could not reach GitHub. %s' % exc) from exc
		self.state['asked'][connection] = what

	def _failed(self, asked, problem):
		self.state['problem'] = problem
		if asked[0] == 'latest':
			self.state['known'] = 'failed'

	def _http_problem(self, code, status, asked):
		if asked[0] == 'latest' and code == 404:
			return '%s has no release on GitHub.' % self.title
		if code == 403:
			return 'GitHub refused the request (403). It limits how often it can be asked, try again in a while.'
		return 'GitHub answered %s %s.' % (code, status.get('message', ''))

	def _read(self, asked, data):
		if asked[0] == 'latest':
			self._read_release(data)
		else:
			self._keep_file(asked[1], data)

	def _read_release(self, data):
		try:
			answer = json.loads(bytes(data).decode('utf-8'))
			asset = next(a for a in answer['assets'] if a['name'] == self.file_name)
			self.state['release'] = {
				'version': str(answer['tag_name']), 'notes': str(answer.get('body') or ''),
				'published': str(answer.get('published_at') or ''), 'page': str(answer.get('html_url') or ''),
				'url': str(asset['browser_download_url']), 'bytes': int(asset['size']), 'digest': str(asset.get('digest') or ''),
			}
		except StopIteration:
			raise self.refused('The newest release of %s has no %s.'
			                   % (self.title, self.file_name))
		except (ValueError, KeyError, TypeError, AttributeError) as e:
			raise self.refused('The answer of GitHub could not be read: %s' % e)
		if not re.fullmatch(r'[\w.+-]+', self.state['release']['version']):
			self.state['release'] = None
			raise self.refused('The newest release has a name that cannot be a folder.')
		self.state['known'] = 'yes'

	def _keep_file(self, version, data):
		self.state['data'] = self._verified(version, data)

	def _verified(self, version, data):
		"""Verify the download before loading it or putting it in the palette."""
		release, data = self.state['release'], bytes(data)
		if not release or release['version'] != version:
			raise self.refused('The release changed while its file was downloaded. Ask again.')
		if len(data) != release['bytes']:
			raise self.refused('The download is %d bytes, the release says %d. Nothing was kept.' % (len(data), release['bytes']))
		kind, _, wanted = release['digest'].partition(':')
		if kind == 'sha256' and hashlib.sha256(data).hexdigest() != wanted:
			raise self.refused('The download does not match the checksum of the release. Nothing was kept.')
		return data

# endregion


class Website(ReleaseClient):
	"""Opens pages of the website. Its address is the Website field of the repository on GitHub, so the
	site can move without a new Studio."""

	def __init__(self, studio, tell):
		super().__init__(studio, empty_state(), ValueError, None)
		self.tell = tell
		self.site = self.page = ''
		self.path = None

	def Open(self, path=None):
		waiting, self.path = bool(self.state['asked']), path
		if self.page:
			self._open()
		elif not waiting:
			try:
				self._ask(self.endpoint, ('site', '', 0))
			except ValueError as exc:
				self._failed(('site',), str(exc))

	def _read(self, asked, data):
		try:
			answer = json.loads(bytes(data).decode('utf-8'))
			page, site = str(answer['html_url']), str(answer.get('homepage') or '')
		except (ValueError, KeyError, TypeError, AttributeError) as e:
			raise self.refused('The answer of GitHub could not be read: %s' % e)
		if not re.fullmatch(r'https://github\.com/[\w.-]+/[\w.-]+', page):
			raise self.refused('The answer of GitHub names no repository.')
		self.page, self.site = page, site.rstrip('/') if re.fullmatch(r'https://[\w.-]+(/[\w./~-]*)?', site) else ''
		self._open()

	def _failed(self, asked, problem):
		self.tell('The page could not be opened. ' + problem)

	def _open(self):
		ui.viewFile(self.site + self.path if self.site and self.path else self.page)


class FamilySource(ReleaseClient):

	def __init__(self, studio, state, refused, free_spot):
		"""
		state      the dict from empty_state() that the extension keeps, changed in place
		refused    the exception for what cannot be done
		free_spot  (network, width, height, x, y) -> a free position in a network
		"""
		super().__init__(studio, state, refused, None)
		self.free_spot = free_spot

# region Reading

	@property
	def file_name(self):
		return str(self.studio.par.Familyfile.eval()).strip()

	@property
	def folder(self):
		chosen = str(self.studio.par.Downloadfolder.eval()).strip()
		return (chosen or os.path.join(app.userPaletteFolder, FOLDER)).replace('\\', '/')

	def _kept_as(self, version):
		"""The path a release is kept at: the file name with the version at its end, as the updater names registries."""
		stem, extension = os.path.splitext(self.file_name)
		return '%s/%s_%s%s' % (self.folder, stem, version, extension)

	def _download_path(self, version):
		path = self._kept_as(version)
		if LEGACY_TEMPLATE.fullmatch(self.file_name):
			raise self.refused('Set Family File to TDXFam_create.tox. Studio requires a TDX template.')
		def canonical(folder):
			return os.path.normcase(os.path.realpath(folder))
		if canonical(os.path.dirname(path)) == canonical(os.path.join(app.userPaletteFolder, 'TDFam')):
			raise self.refused('Older installers can mistake a family for a registry in TDFam. Clear Download Folder or choose another folder.')
		if os.path.basename(path).lower().startswith('tdxfamregistry_'):
			raise self.refused('That filename is reserved for registry updates. Check Family File.')
		return path

	def Downloaded(self):
		"""{version: path} of the releases that are in the folder."""
		found = {}
		if LEGACY_TEMPLATE.fullmatch(self.file_name):
			return found
		start, end = os.path.basename(self._kept_as('\n')).split('\n')
		for entry in os.scandir(self.folder) if os.path.isdir(self.folder) else ():
			name = entry.name
			if entry.is_file() and name.startswith(start) and name.endswith(end) and len(name) > len(start) + len(end):
				found[name[len(start):len(name) - len(end)]] = entry.path.replace('\\', '/')
		return found

	def Describe(self, network=None):
		"""Everything the page shows about the source, and where a new family would go."""
		state, release = self.state, self.state['release']
		described = {
			'known': 'asking' if any(a[0] == 'latest' for a in state['asked'].values()) else state['known'],
			'problem': state['problem'], 'repository': self.title, 'fileName': self.file_name, 'folder': self.folder,
			'downloading': [a[1] for a in state['asked'].values() if a[0] == 'file'],
			'downloaded': self.Downloaded(), 'chosen': state['chosen'],
			'network': network.path if network else '', 'release': None,
		}
		if release:
			described['release'] = {key: release[key] for key in ('version', 'notes', 'published', 'page', 'bytes')}
		return described

# endregion

	def Download(self):
		"""Get the file of the newest release into the folder. Returns its version."""
		release = self.state['release']
		if not release:
			raise self.refused('Ask for the newest release first.')
		version = release['version']
		if version in self.Downloaded() or any(a[:2] == ('file', version) for a in self.state['asked'].values()):
			return version
		self._download_path(version)
		return super().Download()

	def _keep_file(self, version, data):
		data = self._verified(version, data)
		path = self._download_path(version)
		os.makedirs(os.path.dirname(path), exist_ok=True)
		with open(path + '.partial', 'wb') as f:
			f.write(data)
		os.replace(path + '.partial', path)

# region A new family

	@property
	def layout(self):
		return self.studio.op('FamilyLayout').module

	def Stamp(self, plan, *identity):
		"""Identify the reviewed inputs, including a replacement file at the same path."""
		with open(plan['tox'], 'rb') as f:
			digest = hashlib.sha256(f.read())
		digest.update(json.dumps([plan, identity], sort_keys=True, default=str).encode('utf-8'))
		return digest.hexdigest()

	def Confirm(self, plan, expected):
		# Direct Python callers may request the operation in a single call.
		if expected is not None and expected != plan['stamp']:
			raise self.refused('The family, template or destination changed. Review the current details and try again.')

	def Identity(self, name, version, color, current=None):
		"""Shared by the creation wizard and subsequent family edits."""
		name = str(name).strip()
		if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', name):
			raise self.refused('Use letters, numbers and _ for the family name, starting with a letter.')
		if name.upper() in BUILT_IN:
			raise self.refused('%s is a tab TouchDesigner has itself. Choose another name.' % name)
		# Case-insensitive: the default operator folder and the release folder share a name on Windows
		taken = next((item['name'] for item in self.layout.catalog().values()
		              if item['name'].lower() == name.lower() and item['family'] != current), None)
		if taken:
			raise self.refused('This project already has a family %s. Choose another name.' % taken)
		version = str(version).strip() or '0.1.0'
		if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', version):
			raise self.refused('Use a version like 0.1.0.')
		if color is not None and (len(color) != 3 or any(not 0 <= float(c) <= 1 for c in color)):
			raise self.refused('Choose a color with red, green and blue values from 0 to 1.')
		return name, version

	def Folder(self, name, folder):
		folder = str(folder).strip().replace('\\', '/').rstrip('/')
		root = os.path.realpath(project.folder)
		path = os.path.realpath(os.path.join(root, folder))
		if (not folder or os.path.isabs(folder) or any(p in ('', '.', '..') for p in folder.split('/'))
				or any(c in folder for c in ':*?"<>|') or os.path.commonpath([root, path]) != root or path == root):
			raise self.refused('Choose a folder inside the project, like operators/%s.' % name.lower())
		if os.path.exists(path) and not os.path.isdir(path):
			raise self.refused('%s is already a file. Choose a folder.' % folder)
		return folder

	def FolderOwner(self, folder, family=None):
		"""Name of another family in the project whose Opfolder is folder, or None."""
		def where(value):
			return os.path.normcase(os.path.realpath(os.path.join(project.folder, value)))
		path = where(folder)
		for entry in self.layout.catalog().values():
			other = entry['family']
			used = other.par['Opfolder'].eval() if other.par['Opfolder'] is not None else ''
			if other != family and used and where(used) == path:
				return entry['name']
		return None

	def Check(self, name, source, network, operators='embedded', folder='', version='0.1.0', color=None):
		"""Resolve the destination and inputs without creating a folder or a live family."""
		name, version = self.Identity(name, version, color)
		self.layout.workspace(network, self.studio, self.refused)
		tox = self._tox(source)
		if operators not in OPERATORS:
			raise self.refused('Unknown choice %s.' % operators)
		folder = self.Folder(name, folder) if operators == 'folder' else ''
		owner = self.FolderOwner(folder) if folder else None
		if owner:
			raise self.refused('%s belongs to %s. Choose a separate folder.' % (folder, owner))
		package, number = name, 1
		while network.op(package):
			number += 1
			package = '%s%d' % (name, number)
		plan = dict(name=name, source=source, tox=tox, network=network.path, package=package, comp=name + '_FAM',
		            operators=operators, folder=folder, version=version, color=color)
		plan['stamp'] = self.Stamp(plan, network.id)
		return plan

	@contextmanager
	def Template(self, tox):
		"""Open a template without running its installer. Only a configured copy may leave the holder."""
		quiet = opex('/sys/quiet')
		holder = quiet.create(baseCOMP, 'studio_template')
		holder.allowCooking = 0
		try:
			template = holder.loadTox(tox)
			required = ('Family', 'Version', 'Install', 'Callbackdat', 'Opcomp', 'Opfolder')
			if (not template or not template.isCOMP or not template.op('OpFamExt')
					or not template.op('default_callbacks')
					or any(template.par[key] is None for key in required)):
				raise self.refused('Choose a TDXFam_create file with a bundled TDXFamRegistry.')
			problem = self.layout.registry_problem(template)
			if problem:
				raise self.refused('This TDXFam_create cannot make a family. %s Use the TDXFam_create.tox of a release.' % problem)
			template.par.enableexternaltox = 0
			template.par.externaltox = ''
			self.layout.detach_template(template)
			settings = self.studio.op('FamilySettings')
			if settings is None:
				raise self.refused('Update Studio before creating a family.')
			settings.module.prepare_template(self.studio, template, self.refused)
			yield template
		finally:
			holder.destroy()

	def Load(self, plan, network):
		"""Build the entire package before cooking. Registration only sees the chosen name and sources."""
		with self.Template(plan['tox']) as family:
			holder = family.parent()
			family.name = plan['comp']
			family.nodeX, family.nodeY = 0, 0
			family.par.Family = plan['name']
			family.par.Version = plan['version']
			family.par.Install = 1
			if plan['color'] is not None:
				family.par.Colorr, family.par.Colorg, family.par.Colorb = plan['color']
			self.SetPackage(family, holder)
			callbacks = holder.copy(family.op('default_callbacks'), name=family.name + '_callbacks')
			callbacks.tags.clear()
			callbacks.par.syncfile = 0
			callbacks.par.file = ''
			callbacks.nodeX, callbacks.nodeY = 0, -200
			callbacks.dock = family
			family.par.Callbackdat = callbacks
			family.par.Opfolder = plan['folder']
			if plan['operators'] == 'folder':
				family.par.Opcomp = ''
				os.makedirs(os.path.join(project.folder, plan['folder']), exist_ok=True)
			else:
				masters = holder.create(baseCOMP, 'custom_operators')
				masters.nodeX, masters.nodeY = 200, 0
				masters.allowCooking = 0
				family.par.Opcomp = masters
			settings = self.studio.op('FamilySettings')
			info = settings.module.attach_info(self.studio, family, (400, 0), self.refused)
			self.studio.op('FamilyConfig').module.annotate(holder, 'family_package', 'Family package', holder.children)
			spot = self.free_spot(network, holder.nodeWidth, holder.nodeHeight, 0, 0)
			package = network.copy(holder, name=plan['package'])
			try:
				package.nodeX, package.nodeY = spot
				created = package.op(plan['comp'])
				if (created is None or self.layout.package_of(created) != package
						or created.par.Callbackdat.eval() != package.op(callbacks.name)
						or created.par.Infocomp.eval() != package.op(info.name)
						or created.par.Opcomp.eval() != package.op('custom_operators')):
					raise self.refused('The template could not keep its package references.')
				package.allowCooking = 1
				return created
			except Exception:
				package.destroy()
				raise

	def Registered(self, family, name, installed):
		"""Check both registry maps. A name already held by someone else is never success."""
		registry = getattr(op, 'FAMREGISTRY', None)
		if not registry or registry.path != '/sys/TDXFamRegistry' or registry.RegisteredFams.get(name) != family:
			return False
		owner = registry.InstalledFams.get(name)
		return owner == family if installed else owner is None

	def SetPackage(self, family, package):
		"""Only called for a new TDX family, including an explicit migration."""
		if family.par[PACKAGE_PAR] is None:
			self._add_package_par(family)
		self.layout.update_package_help(family.par[PACKAGE_PAR])
		family.par[PACKAGE_PAR].val = family.relativePath(package) if package != family else ''

	def _add_package_par(self, family):
		"""Add the Package COMP parameter to families released before it was available."""
		page = next((p for p in family.customPages if p.name == 'Family'), None) or family.appendCustomPage('Family')
		par = page.appendCOMP(PACKAGE_PAR, label=PACKAGE_LABEL)[0]
		par.startSection = True
		after = family.par['Famuicomp']
		if after is not None and after.page == page:
			par.order = after.order + 0.5

	def Tox(self, source):
		"""The path of the TDXFam_create file `source` names: a downloaded version or a path. Raises if there is none."""
		return self._tox(source)

	def _tox(self, source):
		source = str(source or '').strip()
		path = self.Downloaded().get(source) or source
		if LEGACY_TEMPLATE.fullmatch(os.path.basename(path)):
			raise self.refused('Choose a TDXFam_create template for creation or migration.')
		if not path or not os.path.isfile(path) or not path.lower().endswith('.tox'):
			raise self.refused('%s is not here. Download the release or choose a .tox file first.' % (source or 'The file'))
		return path.replace('\\', '/')

# endregion
