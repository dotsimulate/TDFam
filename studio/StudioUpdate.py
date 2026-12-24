"""Manual updates for the standalone Studio COMP. The registry and families are never update targets."""

from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit


VERSION = '2.0.0'
ASSET = 'TDXFam_studio.tox'
PROJECT_URL = 'https://github.com/dotsimulate/TDFam'
CREATORS = (
	('Lyell Hintz / dotsimulate', 'https://dotsimulate.com'),
	('Dan Molnar / Function Store', 'https://www.functionstore.xyz/link-in-bio'),
)


def version(value):
	"""TDXFam tags may carry the updater's leading v and trailing f."""
	match = re.fullmatch(r'[vV]?(\d+)\.(\d+)\.(\d+)f?', str(value).strip())
	if not match:
		raise ValueError('Unrecognized Studio version %s.' % value)
	return tuple(map(int, match.groups()))


def development(studio):
	"""Linked Python belongs to the source checkout, even if the Studio itself is embedded."""
	return any(studio.op(name) and studio.op(name).par.file.eval() for name in ('StudioExt', 'StudioUpdate'))


class StudioUpdater:
	"""The About page has its own request state, independent of the family template picker."""

	def __init__(self, studio):
		self.studio = studio
		source = studio.op('FamilySource').module
		self.client = source.ReleaseClient(studio, source.empty_state(), ValueError, ASSET, self._validate_url)
		self.status = tdu.Dependency('Check for a newer Studio release.')
		self.available = tdu.Dependency(False)
		self.busy = tdu.Dependency(False)
		self.repository = ''
		self.moved = False      # GitHub sent the question for the newest release on, as it does after a rename

	def _source(self):
		"""owner/name the release is from. After GitHub's own redirect that is the name on the release page."""
		release = self.client.state['release']
		if self.moved and release:
			page = re.fullmatch(r'https://github\.com/([\w.-]+/[\w.-]+)/releases/tag/[^/]+', release['page'])
			if page:
				return page.group(1)
		return self.repository

	def _validate_url(self, url, request):
		if self.repository != self.client.repository:
			raise ValueError('Repository changed. Check for Studio updates again.')
		if request[0] == 'latest':
			target = urlsplit(url)
			if target.scheme != 'https' or target.hostname != 'api.github.com':
				raise ValueError('Unexpected Studio release redirect.')
			self.moved = request[2] > 0
			return
		if request[2] == 0:
			expected = 'https://github.com/%s/releases/download/%s/%s' % (self._source(), request[1], ASSET)
			if url.lower() != expected.lower():
				raise ValueError('The Studio asset does not belong to this GitHub release.')
		else:
			target = urlsplit(url)
			if target.scheme != 'https' or target.hostname not in (
					'github.com', 'release-assets.githubusercontent.com', 'objects.githubusercontent.com',
					'github-releases.githubusercontent.com'):
				raise ValueError('Unexpected Studio download redirect.')

	def _message(self, text, *, busy=False, available=False):
		self.status.val = text
		self.busy.val = busy
		self.available.val = available

	def check(self):
		if self.busy.val:
			return
		self.repository = self.client.repository
		self.client.state['release'] = None
		self._message('Checking GitHub for Studio updates…', busy=True)
		try:
			self.client.AskLatest()
		except ValueError as exc:
			self._message(str(exc))

	def _newer(self):
		release = self.client.state['release']
		if not release or self.repository != self.client.repository:
			raise ValueError('Check for Studio updates again.')
		tag = release['version']
		if version(tag) <= version(self.studio.par.Version.eval()):
			return False
		self._validate_url(release['url'], ('file', tag, 0))
		if release['bytes'] <= 0 or (release['digest'] and not re.fullmatch(r'sha256:[a-f0-9]{64}', release['digest'])):
			raise ValueError('Invalid Studio release size or checksum.')
		if development(self.studio):
			raise ValueError('%s available. Update this development copy from source.' % tag)
		return True

	def update(self):
		if self.busy.val or not self.available.val:
			return
		try:
			if not self._newer():
				self._message('Studio is up to date.')
				return
			tag = self.client.state['release']['version']
			message = ('Update %s from %s to %s using %s from %s?\n\n'
			           'Save any unfinished edits first. Studio will restart and keep its settings. '
			           'A backup will be saved in the project’s Backup folder.'
			           % (self.studio.path, self.studio.par.Version.eval(), tag, ASSET, self._source()))
			if self.studio.par.externaltox.eval():
				message += '\n\nThe external link will point to the downloaded version. The original file stays in place.'
			if ui.messageBox('Update TDXFam Studio', message, buttons=['Cancel', 'Update Studio']) != 1:
				return
			self._message('Downloading Studio %s…' % tag, busy=True)
			self.client.Download()
		except ValueError as exc:
			self._message(str(exc))

	def received(self, status, headers, data, connection):
		if not self.client.Received(status, headers, data, connection):
			return False
		state = self.client.state
		if state['asked']:  # Redirect to the release asset.
			return True
		payload = state.pop('data', None)
		try:
			if state['problem']:
				self._message(state['problem'])
			elif not self._newer():
				self._message('Studio is up to date.')
			elif payload is None:
				self._message('Studio %s available.' % state['release']['version'], available=True)
			else:
				self._message('Installing Studio…', busy=True)
				# The Web Client callback lives inside the COMP that will be reloaded.
				run(self._install, payload, delayFrames=1, delayRef=op.TDResources)
		except ValueError as exc:
			self._message(str(exc))
		return True

	def ended(self, connection, reason):
		if not self.client.Ended(connection, reason):
			return False
		self._message(self.client.state['problem'])
		return True

	def _install(self, data):
		if not self.studio.valid or self.studio.ext.StudioExt.studioUpdate is not self:
			return
		try:
			if not self._newer():
				self._message('Studio is up to date.')
				return
			tag = self.client.state['release']['version']
			backup = install(self.studio, tag, data)
			self.studio.ext.StudioExt.studioUpdate._message('Updated to %s. Save the project.' % tag)
			ui.messageBox('Studio updated', 'Studio %s is ready. Save the project to keep the update.\n\nBackup\n%s'
			              % (tag, backup))
		except Exception as exc:
			self._message(str(exc))
			ui.messageBox('Studio update failed', str(exc))


def _prepare(studio, candidate, tag):
	"""Check the downloaded component while cooking is off. Carry only the user's Studio settings."""
	if (not candidate or candidate.OPType != 'containerCOMP'
			or any(not candidate.op(name) for name in ('StudioExt', 'StudioUpdate', 'FamilySource', 'webclient',
			                                        'webserver', 'page', 'parexec', 'window', 'webBrowser'))
			or candidate.par['Version'] is None or candidate.par['Update'] is None
			or development(candidate) or candidate.par.externaltox.eval()):
		raise ValueError('Expected a standalone TDXFam_studio release.')
	if version(candidate.par.Version.eval()) != version(tag):
		raise ValueError('The Studio version in the download does not match %s.' % tag)
	for par in studio.customPars:
		if par.page.name != 'Studio' or par.isPulse:
			continue
		target = candidate.par[par.name]
		if target is None or target.style != par.style or par.mode == ParMode.EXPORT:
			raise ValueError('Cannot preserve the Studio setting %s. The current Studio was left in place.' % par.name)
		target.copy(par)
	candidate.nodeWidth, candidate.nodeHeight = studio.nodeWidth, studio.nodeHeight
	candidate.color, candidate.comment = studio.color, studio.comment
	for tag_name in studio.tags:
		candidate.tags.add(tag_name)


def _keep(folder, name, data):
	"""Use a fresh filename, including for a repeat update after restoring a backup."""
	folder.mkdir(parents=True, exist_ok=True)
	path = folder / (name + '.tox')
	number = 1
	while path.exists():
		path = folder / ('%s_%d.tox' % (name, number))
		number += 1
	with path.open('xb') as f:
		f.write(data)
	return path.as_posix()


def _reload(studio, path):
	"""COMP.reload honors these flags even with an explicit replacement file."""
	studio.par.reloadcustom = 1
	studio.par.reloadbuiltin = 1
	studio.reload(path)


def install(studio, tag, data):
	"""Stage, back up, then reload only this Studio. Never replace the original external file."""
	if development(studio) or version(tag) <= version(studio.par.Version.eval()):
		raise ValueError('The current Studio cannot be replaced by this release.')
	if studio.par.clone.eval() or studio.par.externaltox.mode != ParMode.CONSTANT:
		raise ValueError('Update the Studio clone master or its external source instead.')
	linked = studio.par.enableexternaltox.eval() and bool(studio.par.externaltox.eval())
	flags = (studio.par.reloadcustom.eval(), studio.par.reloadbuiltin.eval())
	folder = Path(app.userPaletteFolder) / 'TDXFam'
	quiet = opex('/sys/quiet')
	holder = quiet.create(baseCOMP, 'studio_update')
	holder.allowCooking = 0
	try:
		candidate = holder.loadByteArray(bytearray(data))
		_prepare(studio, candidate, tag)
		prepared = candidate.saveByteArray()
	finally:
		holder.destroy()

	with tempfile.TemporaryDirectory() as temp:
		path = _keep(Path(temp), 'Studio', prepared)
		cache = _keep(folder, 'TDXFam_studio_' + tag, data) if linked else ''
		backup = _keep(Path(project.folder) / 'Backup', studio.name + '_before_' + tag, studio.saveByteArray())
		try:
			_reload(studio, path)
			if version(studio.par.Version.eval()) != version(tag) or not studio.ext.StudioExt.studioUpdate:
				raise RuntimeError('The new Studio did not initialize.')
			if linked:
				studio.par.reloadcustom = 0
				studio.par.reloadbuiltin = 0
				studio.par.externaltox = cache
				studio.par.enableexternaltox = 1
			else:
				studio.par.reloadcustom, studio.par.reloadbuiltin = flags
		except Exception as exc:
			try:
				_reload(studio, backup)
			except Exception as restore:
				raise RuntimeError('Could not restore Studio. Load %s. %s' % (backup, restore)) from exc
			raise RuntimeError('Restored the original Studio from %s. %s' % (backup, exc)) from exc
	return backup
