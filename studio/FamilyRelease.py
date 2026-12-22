"""
Puts together a release of a family: a copy that is cleaned, compared with the last release,
packed, loaded again and checked. Nothing in the project changes until MarkReleased().

The copy lives in /sys/quiet, where nothing cooks, and only for as long as one call takes.
Everything stays in memory until it has passed, then all files are written at once.

Folder of a release, in the folder set on the studio:

	<family>/<version>/          the files users get
	<family>/<version>.json      the record: versions, parameters and a fingerprint of each operator

The last record that is marked as released is what the next release is compared with.
"""

import datetime
import hashlib
import json
import os
import re
import shutil

FORMAT = 1
VERSION = re.compile(r'\d+\.\d+\.\d+')
UNVERSIONED = '0.0.0'      # what the registry gives an operator without a version. A release gives it the family's.


def source_hashes(tox: str, manifest: dict) -> dict:
	"""Hash the authoring file before cleaning it and just this operator's JSON entry."""
	# Registry deployment stamps the family version into every sidecar after publication.
	# Keep the operator version, authored metadata and rules in the comparison.
	info = manifest.get('OpInfo')
	if isinstance(info, dict) and 'fam_version' in info:
		manifest = dict(manifest, OpInfo={k: v for k, v in info.items() if k != 'fam_version'})
	text = json.dumps(manifest, sort_keys=True, separators=(',', ':'))
	return {'tox': tox, 'manifest': hashlib.sha256(text.encode()).hexdigest()}


def file_status(now: dict, before: dict, since: str) -> dict:
	if not before:
		return {'state': 'unknown', 'text': 'No earlier file hashes. Studio will flag changes during this session.'}
	changed = [label for key, label in (('tox', '.tox'), ('manifest', 'Manifest')) if now[key] != before.get(key)]
	return {'state': 'changed' if changed else 'same',
	        'text': (' and '.join(changed) + ' changed' if changed else 'Files unchanged') + ' since ' + since + '.'}


def file_digest(path: str, cache: dict) -> str:
	"""Avoid reading large .tox files on every page focus. A release always hashes the actual bytes."""
	stat = os.stat(path)
	key = (stat.st_mtime_ns, stat.st_size, stat.st_ino, stat.st_ctime_ns)
	if path not in cache or cache[path][0] != key:
		with open(path, 'rb') as f:
			digest = hashlib.sha256()
			for chunk in iter(lambda: f.read(1024 * 1024), b''):
				digest.update(chunk)
		cache[path] = key, digest.hexdigest()
	return cache[path][1]


def as_numbers(version):
	return tuple(int(n) for n in version.split('.')) if VERSION.fullmatch(version or '') else None


def raised(version, part):
	"""The next version: part 0 is major, 1 minor, 2 patch."""
	numbers = list(as_numbers(version) or (0, 0, 0))
	numbers[part] += 1
	return '.'.join(str(n) for n in numbers[:part + 1] + [0] * (2 - part))


def described(finding):
	"""A finding in one line. This is how a warning is named when it is accepted."""
	return '%s: %s' % (finding['where'], finding['text']) if finding['where'] else finding['text']


def unwire(comp):
	"""
	Remove every wire of a COMP that is about to be saved. A .tox keeps the names of the
	operators its COMP was wired to, and where it is loaded TouchDesigner wires it to
	whatever has those names there. Only for copies and loaded files: nothing is wired back.
	"""
	for connector in comp.inputConnectors + comp.outputConnectors + comp.inputCOMPConnectors + comp.outputCOMPConnectors:
		connector.disconnect()


def stamp(master, version, family_version):
	"""Write the versions into an operator."""
	dat = master.op('FamManifest/OpInfo') if master.isCOMP else None
	if dat is None:
		return
	info = json.loads(dat.text or '{}')
	info['op_version'] = version
	if 'fam_version' in info:
		info['fam_version'] = family_version
	text = json.dumps(info, indent=4)
	if json.loads(dat.text or '{}') != info:
		dat.text = text
	par = master.par['Version']
	if par is not None and par.mode == ParMode.CONSTANT and str(par.val) != version:
		par.val = version


class FamilyRelease:

	def __init__(self, store, rules, folder, hooks, first_seen=None):
		"""
		rules   the module ReleaseRules
		folder  where releases are written
		hooks   the DAT with the hooks of the developer, or None

		Release the same package Studio opened, including inferred legacy wrappers.
		"""
		self.store, self.rules, self.hooks = store, rules, hooks
		self.first_seen = first_seen if first_seen is not None else {}
		self.package = store.package
		self.operator_folder = rules.operator_folder(store.family)
		self.refused = store.refused
		self.home = os.path.join(folder, tdu.validName(store.name)).replace('\\', '/')
		self.findings = []

# region Public

	def Records(self):
		"""Every release that was written, oldest first."""
		records = []
		for name in os.listdir(self.home) if os.path.isdir(self.home) else ():
			if name.endswith('.json'):
				try:
					with open(os.path.join(self.home, name), encoding='utf-8') as f:
						records.append(json.load(f))
				except ValueError as e:
					path = os.path.join(self.home, name)
					raise self.refused('The release record %s is not valid JSON: %s. Repair it, or delete it if that '
					                   'release never went out.' % (name, e), {'type': 'locate', 'path': path, 'label': 'Show the file'})
		return sorted(records, key=lambda r: (as_numbers(r['version']), r['written']))

	def Overview(self):
		"""What is known without preparing anything."""
		return {'folder': self.home, 'hooks': self.hooks.path if self.hooks else '', 'package': self.package.path,
		        'file': self.package.name + '.tox', 'external': self.operator_folder,
		        'records': [self._summary(r) for r in reversed(self.Records())]}

	def FileStatus(self, rows: list, cache: dict, first_seen: dict) -> None:
		"""Like the Private Investigator lamp, keep comparing to the same clean baseline."""
		try:
			last = next((r for r in reversed(self.Records()) if r['state'] == 'released'), None)
		except (self.refused, OSError, KeyError, TypeError):
			# A broken release record must not stop the operator editor opening.
			last = None
		for row in rows:
			if row['source'] == 'embedded':
				continue
			name = row['type'] + (' (file)' if row['source'] == 'patched' else '')
			previous = last.get('operators', {}).get(name, {}).get('source_hashes') if last else None
			key = (self.store.family.id, row['id'])
			try:
				entry = self.store._existing_entry(row['id'])
				now = source_hashes(file_digest(entry['path'], cache), self.store._folder_target(entry).load())
				baseline = previous or first_seen.get(key)
				row['fileStatus'] = file_status(now, baseline, last['version'] if previous else 'opening Studio')
				first_seen.setdefault(key, now)
			except (OSError, self.refused) as exc:
				row['fileStatus'] = {'state': 'error', 'text': 'Cannot check the operator files. %s' % exc}

	def Prepare(self):
		"""Do everything up to the comparison and throw the copy away. Returns the plan."""
		with Stage(self) as stage:
			return self._plan(stage)

	def Export(self, version, versions, notes='', accepted=()):
		"""
		Make the release files.

		version   of the family
		versions  {operator type: version} for embedded operators that get another one
		notes     release notes, kept in the record
		accepted  the warnings that are fine, as "where: text", or the text if it has no where

		Raises with the reason if anything is wrong, and then nothing was written. Returns the summary.
		"""
		self._check_free(version)
		with Stage(self) as stage:
			plan = self._plan(stage)
			self._check_versions(plan, version, versions)
			self._stop_on_findings(accepted)
			stage.stamp(version, versions)
			files = stage.pack()
			operators = self._verify(stage, files, version)
			family_path = stage.family_path
		self._stop_on_findings(accepted)
		record = {
			'format': FORMAT, 'state': 'written', 'family': self.store.name, 'version': version,
			'written': datetime.datetime.now().isoformat(timespec='seconds'), 'td_build': app.build,
			'tdxfam_version': str(self._value('Packageversion')), 'notes': notes,
			'files': {name: {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()} for name, data in files.items()},
			'package': self.package.name, 'family_path': family_path, 'operator_folder': self.operator_folder,
			'registry': self.store.layout.registry_name(self.store.family),
			'operators': operators, 'accepted': sorted(described(f) for f in self.findings if f['level'] == 'warning'),
		}
		self._write(record, files)
		summary = dict(self._summary(record), problem='')
		try:
			self._run_hook('onWritten', folder=self._folder(version), files=list(files), record=record)
		except self.refused as e:      # the files are there, only what came after them failed
			summary['problem'] = str(e)
		return summary

	def MarkReleased(self, version):
		"""
		Call this when the files are out. The family in the project gets the versions of the
		release, and the next release is compared with this one.
		"""
		record = next((r for r in self.Records() if r['version'] == version), None)
		if record is None:
			raise self.refused('There is no release %s.' % version)
		if record['state'] == 'released':
			raise self.refused('%s is already marked as released.' % version)
		family = self.store.family
		if (as_numbers(str(self._value('Version'))) or (0,)) > as_numbers(version):
			raise self.refused('The family in the project is already at %s, so an older release cannot be marked.'
			                   % self._value('Version'))
		record['state'] = 'released'
		self._run_hook('onReleased', folder=self._folder(version), files=list(record['files']), record=record)
		self._save_record(record)
		for master in self.store._masters():
			entry = record['operators'].get(self.store._type_of(master))
			if entry and entry['source'] == 'embedded':
				stamp(master, entry['version'], version)
		family.par.Version = version
		self.store.RefreshFamily()

# endregion

# region Steps

	def _plan(self, stage):
		"""Check the family, make the clean copy and compare it with the last release."""
		store = self.store
		self._check_package()
		rows = store.Operators()
		masters = store.ext.operators_comp
		if masters and not self.rules.is_inside(masters.path, self.package.path):
			raise self.refused('The operators are in %s, outside of %s, so they would not be in the release.'
			                   % (masters.path, self.package.path),
			                   {'type': 'moveoperators', 'label': 'Move %s into %s' % (masters.name, store.family.name)})
		self.findings = self.rules.check_live(store, rows, self.package)
		self._run_hook('onCheck', operators=rows)
		stage.fill(rows)
		self._run_hook('onClean', comp=stage.top, operators=stage.operators())
		stage.staged = {name: item for name, item in stage.staged.items() if item['comp'].valid}
		last = next((r for r in reversed(self.Records()) if r['state'] == 'released'), None)
		operators = [self._compare(name, stage, last) for name in sorted(stage.staged)]
		for name in sorted(set(last['operators']) - set(stage.staged)) if last else ():
			self._warn(name, 'It was in %s and is gone. Placed copies cannot be updated or come back from a stub.'
			           % last['version'])
		if last and last['td_build'].split('.')[0] != app.build.split('.')[0]:
			self._warn('', '%s was made in TouchDesigner %s. This one will not open in versions before %s.'
			           % (last['version'], last['td_build'], app.build))
		current = str(self._value('Version'))
		suggested = current
		if last and (as_numbers(current) or (0,)) <= as_numbers(last['version']):
			suggested = raised(last['version'], 1 if any(o['change'] == 'new' for o in operators) else 2)
		plan = {'version': current, 'suggested': suggested, 'last': last['version'] if last else '',
		        'build': app.build, 'operators': operators, 'findings': self.findings}
		self._run_hook('onPlan', plan=plan)
		self._add_notes(rows)
		return plan

	def _check_package(self):
		package, family = self.package, self.store.family
		show = {'type': 'locate', 'path': family.path, 'label': 'Show %s' % family.name}
		par = family.par['Packagecomp']
		if par is not None and par.eval() is None and (par.mode != ParMode.CONSTANT or par.val):
			raise self.refused('Package COMP on %s does not resolve. Fix or clear it before release.' % family.path, show)
		if not package.valid or not package.isCOMP:
			raise self.refused('The Package COMP of %s is not a COMP any more. Point it at a COMP the family is in, '
			                   'or leave it empty to release the family.' % family.path, show)
		if self.rules.is_shared(package.path):
			raise self.refused('%s cannot be released. Point the Package COMP of %s at a COMP of your own that the '
			                   'family is in, or leave it empty.' % (package.path, family.path), show)
		if not self.rules.is_inside(family.path, package.path):
			raise self.refused('%s is not inside its Package COMP %s, so it would not be in the release. Point the '
			                   'Package COMP at a COMP the family is in, or leave it empty.'
			                   % (family.path, package.path), show)

	def _add_notes(self, rows):
		for text, count in (
				('without a summary', sum(1 for r in rows if not r['summary'] and not r['locked'])),
				('without search words', sum(1 for r in rows if not r['words'] and not r['locked'])),
				('with parameters that have no help',
				 sum(1 for r in rows if r['help'] and r['help']['written'] < r['help']['total']))):
			if count:
				self.findings.append(self.rules.finding('note', '', '%d operator%s %s.' % (count, '' if count == 1 else 's', text)))

	def _compare(self, name, stage, last):
		"""One operator of the plan."""
		now_is = stage.describe(name)
		before = last['operators'].get(name) if last else None
		version = now_is['version']
		row = {'type': name, 'source': now_is['source'], 'version': version, 'suggested': version,
		       'last': before['version'] if before else '', 'change': 'new' if last else 'first',
		       'editable': now_is['source'] == 'embedded' and stage.staged[name]['comp'].isCOMP}
		if 'source_hashes' in now_is:
			previous = (before or {}).get('source_hashes')
			if previous:
				row['fileStatus'] = file_status(now_is['source_hashes'], previous, last['version'])
			else:
				key = (self.store.family.id, stage.staged[name]['row_id'])
				row['fileStatus'] = file_status(now_is['source_hashes'], self.first_seen.get(key), 'opening Studio')
				self.first_seen.setdefault(key, now_is['source_hashes'])
		if not before:
			return row
		if before.get('source_hashes') and row.get('fileStatus', {}).get('state') == 'changed':
			row['change'] = 'changed'
		elif last['td_build'] != app.build:      # other builds can have other default values
			row['change'] = 'unknown'
		else:
			row['change'] = 'same' if before['fingerprint'] == now_is['fingerprint'] else 'changed'
		if row['change'] == 'changed' and (as_numbers(version) or (0,)) <= (as_numbers(before['version']) or (0,)):
			if row['editable']:
				row['suggested'] = raised(before['version'], 2)
			elif now_is['source'] == 'folder':
				self._warn(name, 'Changed, but its file still has version %s, so placed copies are not offered an update. '
				           'Save it with a higher version from a placed copy if they should be.' % version)
		for par, style in before['parameters'].items():
			now = now_is['parameters'].get(par)
			if now is None:
				self._warn(name, 'Parameter %s was in %s and is gone. An update drops its value.' % (par, last['version']))
			elif now != style:
				self._warn(name, 'Parameter %s was %s in %s and is %s now.' % (par, style, last['version'], now))
		for side in ('inputs', 'outputs'):
			if now_is[side] < before[side]:
				self._warn(name, 'It had %d %s in %s and has %d now. Wires of placed copies are lost.'
				           % (before[side], side, last['version'], now_is[side]))
		return row

	def _check_versions(self, plan, version, versions):
		if plan['last'] and as_numbers(version) <= as_numbers(plan['last']):
			raise self.refused('%s is not higher than the last release %s.' % (version, plan['last']),
			                   self._next_free(plan['last']))
		known = {o['type']: o for o in plan['operators']}
		for name, wanted in versions.items():
			if name not in known or not known[name]['editable']:
				raise self.refused('The version of %s cannot be set here. It comes from the name of its file.' % name)
			if not as_numbers(wanted):
				raise self.refused('Version %s of %s is not like 1.2.3.' % (wanted, name))
			last = as_numbers(known[name]['last'])
			if last and as_numbers(wanted) < last:
				raise self.refused('%s was released as %s, %s is lower.' % (name, known[name]['last'], wanted),
				                   {'versions': dict(versions, **{name: known[name]['last']}),
				                    'label': 'Use %s for %s' % (known[name]['last'], name)})

	def _verify(self, stage, files, version):
		"""Load every file again and check what users would get. Returns the operators for the record."""
		staged = {name: stage.describe(name) for name in stage.staged}
		holder = self._quiet('studio_verify')
		try:
			tops = {name: self._load(holder, data, name) for name, data in files.items() if name.endswith('.tox')}
			package = tops[stage.family_file]
			family = package.op(stage.family_path) if stage.family_path else package
			if family is None:
				self._error('', 'The packed file %s has no family at %s.' % (stage.family_file, stage.family_path))
				return staged
			operators = package.op(stage.operators_path) if stage.operators_path else None
			masters = stage.masters_in(operators)
			self._verify_layout(package, family)
			if 'Devmode' in [p.name for p in family.customPars] and family.par.Devmode.eval():
				self._error('', 'Dev mode is on in the packed family.')
			found = str(family.par.Family.eval()), str(family.par.Version.eval())
			if found != (self.store.name, version):
				self._error('', 'The packed family is %s %s instead of %s %s.' % (found + (self.store.name, version)))
			self.findings.extend(self.rules.check_export(package, masters, operators, family=family))
			loaded = {self.store._type_of(m): m for m in masters}
			for name, top in tops.items():
				if top != package:
					self.findings.extend(self.rules.check_export(top, [top], None, stage.types[name]))
					loaded[stage.types[name]] = top
			for name, expected in staged.items():
				if name not in loaded:
					self._error(name, 'It is missing in the packed files.')
				elif stage.describe(name, loaded[name])['fingerprint'] != expected['fingerprint']:
					self._error(name, 'It came out different after packing.')
			self._run_hook('onVerify', comp=family, package=package, operators=loaded, files=list(files))
		finally:
			holder.destroy()
		return staged

	def _verify_layout(self, package, family):
		"""Verify the entry point and the actual family references after the .tox round trip."""
		live, layout = self.store.family, self.store.layout
		expected = layout.registry_name(live)
		if not expected or layout.registry_name(family) != expected:
			self._error('', 'The packed family must still bundle %s.' % expected)
		elif expected == 'TDXFamRegistry' and layout.registry_problem(family):
			self._error('', '%s People who install the family would get one that does not work.' % layout.registry_problem(family))
		par = family.par['Packagecomp']
		if (live.par['Packagecomp'] is not None and package != family
				and (par is None or par.mode != ParMode.CONSTANT or par.val != family.relativePath(package))):
			self._error('', 'The packed Package COMP must refer to its enclosing COMP by a relative path.')
		if layout.package_of(family) != package:
			self._error('', 'The packed family lost its package reference.')
		for name, par in layout.references(live):
			target = par.eval()
			if target is not None:
				relative = target.path[len(self.package.path) + 1:]
				packed = package.op(relative) if relative else package
				if (not self.rules.is_inside(target.path, self.package.path) or packed is None
						or family.par[name] is None or family.par[name].eval() != packed):
					self._error('', '%s no longer points at the packaged %s.' % (name, relative))
				elif name == 'Infocomp':
					for table in ('family_info', 'settings', 'group_mapping', 'label_replacements', 'os_incompatible'):
						if not packed.op(table) or not target.op(table) or packed.op(table).text != target.op(table).text:
							self._error('', 'The packed Info COMP lost or changed %s.' % table)
		if live.par.Opfolder.mode == ParMode.CONSTANT and family.par.Opfolder.eval() != self.operator_folder:
			self._error('', 'Opfolder no longer points at the distributed operators folder.')

	def _stop_on_findings(self, accepted):
		errors = [f for f in self.findings if f['level'] == 'error']
		unseen = [f for f in self.findings if f['level'] == 'warning' and described(f) not in accepted]
		for problems, lead in ((errors, 'Nothing was written.'), (unseen, 'Nothing was written. Look at this first.')):
			if problems:
				more = ' And %d more.' % (len(problems) - 1) if len(problems) > 1 else ''
				raise self.refused('%s %s%s' % (lead, described(problems[0]), more))

# endregion

# region Files

	def _folder(self, version):
		return '%s/%s' % (self.home, version)

	def _check_free(self, version):
		if not as_numbers(version):
			raise self.refused('Version %s is not like 1.2.3.' % version)
		known = next((r for r in self.Records() if r['version'] == version), None)
		if known and known['state'] == 'released':
			raise self.refused('%s is already released.' % version, self._next_free(version))
		if not known and os.path.exists(self._folder(version)):
			raise self.refused('%s exists, but was not written by the studio. Move it away, or write another version.'
			                   % self._folder(version), self._next_free(version))

	def _next_free(self, version):
		"""A fix that writes the first patch version after `version` that is neither written nor in the way."""
		taken = {r['version'] for r in self.Records()}
		for _ in range(100):
			version = raised(version, 2)
			if version not in taken and not os.path.exists(self._folder(version)):
				return {'version': version, 'label': 'Write as %s' % version}
		return None

	def _write(self, record, files):
		"""All files or none: they are written beside their place and moved there at the end."""
		target = self._folder(record['version'])
		partial = target + '.partial'
		if os.path.isdir(partial):      # left from a write that failed
			shutil.rmtree(partial)
		if self.operator_folder:
			os.makedirs(os.path.join(partial, self.operator_folder), exist_ok=True)
		for name, data in files.items():
			path = os.path.join(partial, *name.split('/'))
			os.makedirs(os.path.dirname(path), exist_ok=True)
			with open(path, 'wb') as f:
				f.write(data)
		if os.path.isdir(target):      # _check_free has made sure that it was not released
			shutil.rmtree(target)
		os.replace(partial, target)
		self._save_record(record)

	def _save_record(self, record):
		path = self._folder(record['version']) + '.json'
		with open(path + '.partial', 'w', encoding='utf-8', newline='\n') as f:
			json.dump(record, f, indent='\t', ensure_ascii=False)
		os.replace(path + '.partial', path)

	def _summary(self, record):
		return {'version': record['version'], 'state': record['state'], 'written': record['written'],
		        'build': record['td_build'], 'notes': record['notes'], 'folder': self._folder(record['version']),
		        'files': [{'name': name, 'bytes': file['bytes']} for name, file in record['files'].items()]}

# endregion

# region Tools

	def _value(self, name):
		par = self.store.family.par[name]
		return '' if par is None else par.eval()

	def _quiet(self, name):
		quiet = op('/sys/quiet')
		# TouchDesigner uniquifies the name if another operation is already staging a copy.
		holder = quiet.create(baseCOMP, name)
		holder.allowCooking = 0
		return holder

	def _load(self, holder, data, name):
		box = holder.create(baseCOMP, 'file%d' % len(holder.children))
		box.allowCooking = False
		top = box.loadByteArray(bytearray(data))
		if top is None:
			raise self.refused('%s could not be loaded.' % name)
		return top

	def _warn(self, where, text):
		self.findings.append(self.rules.finding('warning', where, text))

	def _error(self, where, text):
		self.findings.append(self.rules.finding('error', where, text))

	def _show_hooks(self):
		return {'type': 'locate', 'path': self.hooks.path, 'label': 'Open the hooks'}

	def _run_hook(self, name, **info):
		"""A hook can add problems or stop the release. It cannot take a problem away."""
		if self.hooks is None:
			return
		found = [dict(f) for f in self.findings]
		info.update(family=self.store.family, name=self.store.name, error=self._error, warning=self._warn)
		try:
			hook = getattr(self.hooks.module, name, None)
			answer = hook(info) if hook else None
		except Exception as e:
			raise self.refused('%s in %s failed: %s. Fix it and prepare again.' % (name, self.hooks.path, e), self._show_hooks())
		if answer is False:
			raise self.refused('%s in %s stopped the release. It says why in the textport, if it printed anything.'
			                   % (name, self.hooks.path), self._show_hooks())
		if self.findings[:len(found)] != found:
			self.findings[:] = found + self.findings[len(found):]

# endregion


class Stage:
	"""The copy of a family a release is made from. Use it in a `with`, it is gone afterwards."""

	def __init__(self, release):
		self.release, self.store, self.rules = release, release.store, release.rules
		self.staged = {}        # type -> {'comp', 'source'}, from the folder also 'file', 'version', 'data'
		self.types = {}         # file name in the release -> type
		self.manifests = {}     # file name in the release -> bytes, JSON files of folder operators
		self.top = None             # the copy of the package
		self.family = None          # the copy of the family: inside top, or top itself
		self.family_path = ''       # of the family inside the package, '' if it is the package
		self.operators_path = ''    # of the masters inside the package
		self.family_file = release.package.name + '.tox'

	def __enter__(self):
		self.before = self._project_state()
		self.holder = self.release._quiet('studio_release')
		return self

	def __exit__(self, kind, error, trace):
		if self.holder.valid:
			self.holder.destroy()
		if kind is None and self._project_state() != self.before:
			raise self.store.refused('Making the copy changed the installed families or global operators of this project. '
			                         'The release was stopped.')

	def _project_state(self):
		"""What a second copy of a family could take over: the registry and the global shortcuts."""
		shortcuts = {m.par.opshortcut.eval() for m in self.store._masters() if m.isCOMP} | {'FAMREGISTRY'}
		return ({name: owner.path for name, owner in self.store.registry.InstalledFams.items()},
		        {name: getattr(op, name).path for name in shortcuts if name and getattr(op, name, None)})

	def fill(self, rows):
		"""Copy the family and load the operators of its folder, then clean all of it."""
		store, package = self.store, self.release.package
		family, masters = store.family, store.ext.operators_comp
		self.top = self.holder.copy(package, name=package.name)
		self.family_path = family.path[len(package.path) + 1:] if family != package else ''
		self.family = self.top.op(self.family_path) if self.family_path else self.top
		self.operators_path = masters.path[len(package.path) + 1:] if masters else ''
		operators = self.top.op(self.operators_path) if masters else None
		self._clean(self.top, self.masters_in(operators), package.path, operators, family=self.family)
		for master in self.masters_in(operators):
			self.staged[store._type_of(master)] = {'comp': master, 'source': 'embedded'}
		root = store.ext.Properties.get('operators_folder') or ''
		for row in rows:
			if row['source'] != 'embedded':
				entry = store._existing_entry('folder:' + row['id'].split(':', 1)[1])
				self._load_file(row, entry, root)

	def masters_in(self, operators):
		return [c for c in operators.findChildren(maxDepth=1) if c.OPType != 'annotateCOMP'] if operators else []

	def operators(self):
		return {name: item['comp'] for name, item in self.staged.items()}

	def _load_file(self, row, entry, root):
		def released_as(path):
			relative = os.path.relpath(path, root).replace('\\', '/')
			if not self.release.operator_folder or relative == '..' or relative.startswith('../'):
				raise self.store.refused('The operator folder changed. Refresh Studio before packing %s.' % path)
			return self.release.operator_folder + '/' + relative

		name = row['type']
		with open(entry['path'], 'rb') as f:
			data = f.read()
		path = released_as(entry['path'])
		comp = self.release._load(self.holder, data, path)
		before = self._fingerprint(comp)
		fixed = self._clean(comp, [comp], '', None, name)
		# A patch for an embedded operator is released beside it
		key = name + ' (file)' if name in self.staged else name
		unchanged = not fixed and self._fingerprint(comp) == before
		self.staged[key] = {'comp': comp, 'source': 'folder', 'file': path, 'row_id': row['id'], 'version': row['version'],
		                    'data': data if unchanged else None}
		self.types[path] = key
		target = self.store._folder_target(entry)
		manifest = {}
		if os.path.isfile(target.path):
			with open(target.path, 'rb') as f:
				raw = self.manifests[released_as(target.path)] = f.read()
			manifest = target.parse(raw.decode('utf-8-sig'))
		self.staged[key]['source_hashes'] = source_hashes(hashlib.sha256(data).hexdigest(), manifest)
		info = manifest.get('OpInfo') or {}
		for where, version in (('its JSON file', info.get('op_version')), ('the operator inside', self._own_version(comp))):
			if entry.get('version') and version and str(version) != entry['version']:
				self.release._warn(name, 'The file name says %s, %s says %s.' % (entry['version'], where, version))

	def _clean(self, top, masters, live_path, operators, name='', family=None):
		"""Returns True if something was put right."""
		found = self.rules.clean(top, masters, live_path, self._read_file, operators, name, family)
		if family is not None:
			self.store.layout.update_package_help(family.par['Packagecomp'])
			self.store.layout.detach_template(family)
		self.release.findings.extend(found)
		# Last, so the scripts see what would be released: the operators, the family, the package
		owners = []
		for comp in [m for m in masters if m != top] + [family or top, top]:
			if comp not in owners:
				owners.append(comp)
		scripts = [c.op('pre_release') for c in owners if c.isCOMP and c.op('pre_release')]
		for script in scripts:
			where = script.parent().name
			try:
				script.run()
			except Exception as e:
				raise self.store.refused('pre_release of %s failed: %s. Fix that DAT and prepare again.'
				                         % (where, ' '.join(str(e).split())))
			if script.valid:
				script.destroy()
		return bool(found or scripts)

	def _read_file(self, name):
		try:
			with open(os.path.join(project.folder, name), encoding='utf-8-sig') as f:
				return f.read()
		except (OSError, UnicodeDecodeError):
			return None

	def _own_version(self, comp):
		version = str(self.store.registry.OpManager.GetOpInfo(comp, None).get('op_version') or '') if comp.isCOMP else ''
		return '' if version == UNVERSIONED else version

	def _fingerprint(self, comp):
		return self.store.compare.OperatorCompare(comp, comp, self.store.helpers).ReleaseFingerprint()

	def describe(self, name, comp=None):
		"""What the record keeps of an operator."""
		comp = comp or self.staged[name]['comp']
		return {'version': self.staged[name].get('version') or self._own_version(comp) or str(self.release._value('Version')),
		        'source': self.staged[name]['source'], 'fingerprint': self._fingerprint(comp),
		        **({'source_hashes': self.staged[name]['source_hashes']} if 'source_hashes' in self.staged[name] else {}),
		        'parameters': {p.tupletName: p.style for p in self.store._documented_pars(comp)} if comp.isCOMP else {},
		        'inputs': len(comp.inputConnectors), 'outputs': len(comp.outputConnectors)}

	def stamp(self, version, versions):
		self.family.par.Version = version
		for name, item in self.staged.items():
			if item['source'] == 'embedded':
				own = versions.get(name) or self._own_version(item['comp']) or version
				stamp(item['comp'], own, version)

	def pack(self):
		"""{file name: bytes} of everything users get."""
		unwire(self.top)
		files = {self.family_file: bytes(self.top.saveByteArray())}
		for item in self.staged.values():
			if item['source'] == 'folder' and not item['data']:      # an untouched file is released byte for byte
				unwire(item['comp'])
				files[item['file']] = bytes(item['comp'].saveByteArray())
			elif item['source'] == 'folder':
				files[item['file']] = item['data']
		files.update(self.manifests)
		return files
