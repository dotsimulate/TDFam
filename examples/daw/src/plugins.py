"""The VST3 plugins of this computer, found once and remembered in a file.

The list belongs to the computer and not to a project, so the file is in the cache folder of the
user. `load()` gives the list from that file and scans only when the file is missing or a VST3
folder has changed. A folder does not change when a plugin is added below one of its vendor folders:
for that there is `scan()`, the "Rescan VST3 Folders" entry of the family.

A plugin is {'name': str, 'path': str, 'kind': str, 'group': str}. `path` is what an Audio VST CHOP
loads. `kind` is 'instrument', 'effect' or '' when the plugin does not say: only a bundle with a
moduleinfo.json does. `group` is the vendor folder the plugin is in, '' for none.
"""
import json
import os
import sys
import time

CACHE_VERSION = 1
MAX_DEPTH = 3          # vendor folders below a VST3 folder that are looked into
MAX_SECONDS = 1.0      # a scan stops after this long and keeps what it found
RECENT = 5             # how many chosen plugins are remembered


def cacheFile() -> str:
	if sys.platform == 'darwin':
		base = os.path.expanduser('~/Library/Caches')
	else:
		base = os.environ.get('LOCALAPPDATA') or os.path.expanduser('~')
	return os.path.join(base, 'TDXFam', 'DAW', 'vst3_plugins.json').replace('\\', '/')


def folders(extra: str = '') -> list:
	"""The VST3 folders that exist here: of TouchDesigner, of the system, of the user, and `extra`, split at ';'."""
	found = [app.samplesFolder + '/VST3']
	if sys.platform == 'darwin':
		found += ['/Library/Audio/Plug-Ins/VST3', os.path.expanduser('~/Library/Audio/Plug-Ins/VST3')]
	else:
		found += [os.path.join(os.environ.get('CommonProgramFiles', 'C:/Program Files/Common Files'), 'VST3'),
		          os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs', 'Common', 'VST3')]
	found += [part.strip() for part in extra.split(';') if part.strip()]
	unique = []
	for folder in found:
		folder = folder.replace('\\', '/').rstrip('/')
		if folder not in unique and os.path.isdir(folder):
			unique.append(folder)
	return unique


def _binary(bundle: str) -> str:
	"""The file in a bundle that this computer loads, or '' when the bundle has none for it."""
	if sys.platform == 'darwin':
		return bundle
	folder = os.path.join(bundle, 'Contents', 'x86_64-win')
	try:
		names = [name for name in os.listdir(folder) if name.lower().endswith('.vst3')]
	except OSError:
		return ''
	return os.path.join(folder, names[0]) if names else ''


def _kind(bundle: str) -> str:
	for place in ('Contents/Resources/moduleinfo.json', 'Contents/moduleinfo.json'):
		try:
			with open(os.path.join(bundle, place), encoding='utf-8', errors='replace') as f:
				text = f.read()
		except OSError:
			continue
		# Not read as JSON: these files have commas that JSON does not allow
		if '"Instrument"' in text:
			return 'instrument'
		return 'effect' if '"Fx"' in text else ''
	return ''


def _mtimes(found: list) -> dict:
	return {folder: os.path.getmtime(folder) for folder in found}


def _read() -> dict:
	try:
		with open(cacheFile(), encoding='utf-8') as f:
			data = json.load(f)
	except (OSError, ValueError):
		return {}
	return data if isinstance(data, dict) and data.get('version') == CACHE_VERSION else {}


def _write(data: dict) -> None:
	path = cacheFile()
	try:
		os.makedirs(os.path.dirname(path), exist_ok=True)
		with open(path, 'w', encoding='utf-8') as f:
			json.dump(data, f, indent=1)
	except OSError as error:
		debug('DAW: the list of plugins was not saved to %s: %s' % (path, error))


def scan(extra: str = '') -> dict:
	"""Look through the VST3 folders now and save what is there."""
	started = time.time()
	found, plugins, partial = folders(extra), [], False
	for root in found:
		pending = [(root, 0, '')]
		while pending and not partial:
			folder, depth, group = pending.pop()
			try:
				entries = list(os.scandir(folder))
			except OSError:
				continue
			for entry in entries:
				if time.time() - started > MAX_SECONDS:
					partial = True
					break
				if entry.name.lower().endswith('.vst3'):
					bundle = entry.is_dir()
					path = _binary(entry.path) if bundle else entry.path
					if path:
						plugins.append({'name': entry.name[:-5], 'path': path.replace('\\', '/'),
						                'kind': _kind(entry.path) if bundle else '', 'group': group})
				elif depth < MAX_DEPTH and entry.is_dir():
					pending.append((entry.path, depth + 1, group or entry.name))
	# "Name.vst3" beside "Name(x64).vst3" is the 32 bit build, which does not load
	paths = {plugin['path'].lower() for plugin in plugins}
	plugins = [plugin for plugin in plugins if plugin['path'][:-5].lower() + '(x64).vst3' not in paths]
	data = {'version': CACHE_VERSION, 'folders': _mtimes(found), 'partial': partial,
	        'seconds': round(time.time() - started, 3),
	        'plugins': sorted(plugins, key=lambda plugin: (plugin['name'].lower(), plugin['path'])),
	        'recent': _read().get('recent', [])}
	_write(data)
	return data


def load(extra: str = '') -> dict:
	"""The saved list, scanned again first when a VST3 folder was added, removed or changed."""
	data = _read()
	if not data or data.get('folders') != _mtimes(folders(extra)):
		return scan(extra)
	return data


def remember(path: str) -> None:
	"""Put a chosen plugin first in the list of recent ones."""
	data = _read()
	if data:
		data['recent'] = ([path] + [other for other in data.get('recent', []) if other != path])[:RECENT]
		_write(data)
