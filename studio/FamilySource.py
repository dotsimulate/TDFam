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
never waits for it. A file is loaded into the project only by Load.
"""

import hashlib
import json
import os
import re


API = 'https://api.github.com/repos/%s/releases/latest'
FOLDER = 'TDXFam'      # in the user palette folder, beside the registries: where releases are kept, unless the studio names another folder
HEADERS = {'Accept': 'application/vnd.github+json', 'User-Agent': 'TDXFam-studio'}
REDIRECTS = 5
OPERATORS = ('embedded', 'folder')
# The tabs TouchDesigner has itself
BUILT_IN = ('COMP', 'TOP', 'CHOP', 'SOP', 'POP', 'MAT', 'DAT', 'CUSTOM')
# The family name TDXFam_create is released with (its pre_release script sets it)
STARTS_AS = 'URFAM'
LEGACY_TEMPLATE = re.compile(r'TDFam_create(?:[_-].*)?\.tox', re.IGNORECASE)


def empty_state():
	"""What is known about the release. `asked`: connection id -> ('latest',) or ('file', version, hops)."""
	return {'known': 'no', 'problem': '', 'release': None, 'asked': {}, 'chosen': ''}


class FamilySource:

	def __init__(self, studio, state, refused, free_spot):
		"""
		state      the dict from empty_state() that the extension keeps, changed in place
		refused    the exception for what cannot be done
		free_spot  (network, width, height, x, y) -> a free position in a network
		"""
		self.studio = studio
		self.state = state
		self.refused = refused
		self.free_spot = free_spot

# region Reading

	@property
	def repository(self):
		return str(self.studio.par.Repository.eval()).strip().strip('/')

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
			'problem': state['problem'], 'repository': self.repository, 'fileName': self.file_name, 'folder': self.folder,
			'downloading': [a[1] for a in state['asked'].values() if a[0] == 'file'],
			'downloaded': self.Downloaded(), 'chosen': state['chosen'],
			'network': network.path if network else '', 'release': None,
		}
		if release:
			described['release'] = {key: release[key] for key in ('version', 'notes', 'published', 'page', 'bytes')}
		return described

# endregion

# region The release

	def AskLatest(self):
		"""Ask GitHub for the newest release. The answer comes in Received."""
		if any(a[0] == 'latest' for a in self.state['asked'].values()):
			return
		if not re.fullmatch(r'[\w.-]+/[\w.-]+', self.repository):
			raise self.refused('%s is not a repository on GitHub. Set Repository on %s to owner/name.'
			                   % (self.repository or 'Nothing', self.studio.path))
		self.state['problem'] = ''
		self._ask(API % self.repository, ('latest',))

	def Download(self):
		"""Get the file of the newest release into the folder. Returns its version."""
		release = self.state['release']
		if not release:
			raise self.refused('Ask for the newest release first.')
		version = release['version']
		if version in self.Downloaded() or any(a[:2] == ('file', version) for a in self.state['asked'].values()):
			return version
		self.state['problem'] = ''
		self._download_path(version)
		self._ask(release['url'], ('file', version, 0))
		return version

	def Received(self, status, headers, data, connection):
		"""A response of the Web Client DAT. Returns True if the page has something new to show."""
		asked = self.state['asked'].pop(connection, None)
		if asked is None:
			return False
		code = int(status.get('code', 0))
		headers = {str(k).lower(): v for k, v in (headers or {}).items()}
		try:
			if asked[0] == 'file' and 300 < code < 400 and headers.get('location') and asked[2] < REDIRECTS:
				self._ask(headers['location'], ('file', asked[1], asked[2] + 1))
			elif code != 200:
				raise self.refused(self._http_problem(code, status, asked))
			elif asked[0] == 'latest':
				self._read_release(data)
			else:
				self._keep_file(asked[1], data)
		except self.refused as e:
			self._failed(asked, str(e))
		return True

	def Ended(self, connection, reason=''):
		"""A connection that closed. One that never answered has failed. Returns True if it had."""
		asked = self.state['asked'].pop(connection, None)
		if asked is None:
			return False
		self._failed(asked, 'No answer from GitHub%s. Check the network, or choose a file you already have.'
		             % (': %s' % reason if reason else ''))
		return True

	def _ask(self, url, what):
		client = self.studio.op('webclient')
		if client is None:
			raise self.refused('%s has no Web Client DAT yet. Run scripts/migrations/family_studio.py first.' % self.studio.path)
		self.state['asked'][client.request(url, 'GET', header=HEADERS)] = what

	def _failed(self, asked, problem):
		self.state['problem'] = problem
		if asked[0] == 'latest':
			self.state['known'] = 'failed'

	def _http_problem(self, code, status, asked):
		if asked[0] == 'latest' and code == 404:
			return '%s has no release on GitHub.' % self.repository
		if code == 403:
			return 'GitHub refused the request (403). It limits how often it can be asked, try again in a while.'
		return 'GitHub answered %s %s.' % (code, status.get('message', ''))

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
			raise self.refused('The newest release of %s has no %s. Choose a local TDXFam_create .tox instead.'
			                   % (self.repository, self.file_name))
		except (ValueError, KeyError, TypeError) as e:
			raise self.refused('The answer of GitHub could not be read: %s' % e)
		if not re.fullmatch(r'[\w.+-]+', self.state['release']['version']):
			self.state['release'] = None
			raise self.refused('The newest release has a name that cannot be a folder.')
		self.state['known'] = 'yes'

	def _keep_file(self, version, data):
		"""Write a downloaded file, if it is the file the release describes."""
		release, data = self.state['release'], bytes(data)
		if not release or release['version'] != version:
			raise self.refused('The release changed while its file was downloaded. Ask again.')
		if len(data) != release['bytes']:
			raise self.refused('The download is %d bytes, the release says %d. Nothing was kept.' % (len(data), release['bytes']))
		kind, _, wanted = release['digest'].partition(':')
		if kind == 'sha256' and hashlib.sha256(data).hexdigest() != wanted:
			raise self.refused('The download does not match the checksum of the release. Nothing was kept.')
		path = self._download_path(version)
		os.makedirs(os.path.dirname(path), exist_ok=True)
		with open(path + '.partial', 'wb') as f:
			f.write(data)
		os.replace(path + '.partial', path)

# endregion

# region A new family

	def Check(self, name, source, network, operators='embedded', folder=''):
		"""
		Raise if a family cannot be made like this. Returns what Load and Finish would do:
		{'name', 'tox', 'network', 'comp', 'operators', 'folder'}.
		"""
		registry = getattr(op, 'FAMREGISTRY', None)
		name = str(name).strip()
		if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', name):
			raise self.refused('Use letters, numbers and _ for the name of the family, starting with a letter.')
		if name.upper() in BUILT_IN:
			raise self.refused('%s is a tab TouchDesigner has itself. Choose another name.' % name)
		if registry and name in getattr(registry, 'RegisteredFams', {}):
			raise self.refused('This project already has a family %s. Choose another name.' % name)
		if registry and STARTS_AS in getattr(registry, 'RegisteredFams', {}):
			raise self.refused('This project has a family %s, the name every new TDXFam_create starts with. Rename %s first.'
			                   % (STARTS_AS, registry.RegisteredFams[STARTS_AS].path))
		tox = self._tox(source)
		if network is None or not network.isCOMP:
			raise self.refused('Open the network the family should be in.')
		for owner in list(getattr(registry, 'InstalledFams', {}).values()) + [self.studio]:
			if owner and (network == owner or network.path.startswith(owner.path + '/')):
				raise self.refused('%s belongs to a family or the studio. Open your own network first.' % network.path)
		if operators not in OPERATORS:
			raise self.refused('Unknown choice %s.' % operators)
		folder = str(folder).strip().replace('\\', '/').strip('/')
		if operators == 'folder':
			if not folder or os.path.isabs(folder) or folder.startswith('..') or ':' in folder:
				raise self.refused('Name a folder inside the project for the operators, like operators/%s.' % name.lower())
		comp = name + '_FAM'
		number = 1
		while network.op(comp):
			number += 1
			comp = '%s_FAM%d' % (name, number)
		return {'name': name, 'tox': tox, 'network': network.path, 'comp': comp, 'operators': operators,
		        'folder': folder if operators == 'folder' else ''}

	def Load(self, name, source, network, operators='embedded', folder=''):
		"""
		Load TDXFam_create into `network`. Returns the COMP, which still has the name it comes with.

		The file registers and installs itself at the end of the frame, under that name. Only
		then can it be renamed, so Finish is called a few frames later: see Registered.
		"""
		plan = self.Check(name, source, network, operators, folder)
		# Inspect a local file before any installer can run. The file's name alone
		# cannot tell us which registry it carries.
		holder = opex('/sys/quiet').create(baseCOMP, 'studio_template')
		holder.allowCooking = False
		try:
			template = holder.loadTox(plan['tox'])
			if (not template or template.par['Family'] is None or template.par['Install'] is None
					or not template.op('OpFamExt') or not template.op('TDXFamRegistry')):
				raise self.refused('Choose a TDXFam_create file with a bundled TDXFamRegistry.')
			template.par.externaltox = ''
			family = network.copy(template, name=plan['comp'])
		finally:
			holder.destroy()
		try:
			# Room for what the family puts beside and below itself: its operators COMP and its callbacks
			x, y = self.free_spot(network, family.nodeWidth + 400, family.nodeHeight + 200, 0, 0)
			family.nodeX, family.nodeY = x, y + 200
		except Exception:
			family.destroy()
			raise
		return family

	def Registered(self, family):
		"""Whether a loaded family has put itself into the registry."""
		registry = getattr(op, 'FAMREGISTRY', None)
		return bool(registry and registry.path == '/sys/TDXFamRegistry' and family in registry.RegisteredFams.values())

	def Finish(self, family, name, version='0.1.0', color=None, operators='embedded', folder=''):
		"""
		Make a loaded and registered TDXFam_create the family `name`.

		version    of the family, like 0.1.0
		color      (r, g, b) from 0 to 1, or None for the one the file has
		operators  'embedded': a COMP for the masters beside the family.
		           'folder': the operators are .tox files in `folder`, inside the project.

		Returns notes. The family is installed.
		"""
		ext, notes = family.ext.OpFamExt, []
		# The parameter callbacks of the family run later in the frame, so their work is done here in order
		family.par.Family = name
		ext.onParFamily()
		if family.Properties['family_name'] != name:
			raise self.refused('The registry did not take the name %s. %s is still the family %s.'
			                   % (name, family.path, family.Properties['family_name']))
		family.par.Version = str(version).strip() or '0.1.0'
		if color:
			family.par.Colorr, family.par.Colorg, family.par.Colorb = [max(0.0, min(1.0, float(c))) for c in color]
			ext.onParColor()
		if operators == 'folder':
			os.makedirs(os.path.join(project.folder, folder), exist_ok=True)
			family.par.Opfolder = folder
			ext.onParOpfolder()
			notes.append('Its operators are the .tox files in %s.' % folder)
		elif not family.par.Opcomp.eval():
			ext.onParCreateopcomp()
			notes.append('Its masters go into %s.' % family.par.Opcomp.eval().path)
		if family.par.Callbackdat.eval() in (None, family.op('default_callbacks')):
			ext.onParCreatecallbacks()
		if not family.par.Install.eval():
			family.par.Install = True
			ext.Install(True)
		return notes

	def _tox(self, source):
		source = str(source or '').strip()
		path = self.Downloaded().get(source) or source
		if LEGACY_TEMPLATE.fullmatch(os.path.basename(path)):
			raise self.refused('Choose TDXFam_create.tox. Studio only opens TDX family templates.')
		if not path or not os.path.isfile(path) or not path.lower().endswith('.tox'):
			raise self.refused('%s is not here. Download the release or choose a .tox file first.' % (source or 'The file'))
		return path.replace('\\', '/')

# endregion
