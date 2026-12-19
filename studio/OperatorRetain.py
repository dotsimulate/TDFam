"""
The ParRetain rules of one operator: which parameters of a placed operator keep their value
when it is stubbed or updated. Says in plain words what the rules come down to for one
parameter, and changes them for that parameter only.

The registry decides with the same helpers, so this shows what users will get. The operator
itself keeps everything and a rule takes out ("!Arm"). An operator inside it keeps nothing
and a rule adds ("Cutoff"). A rule can be about one parameter, a page ("<Settings>") or a
pattern ("Cache*"), and can be limited to ":stub" or ":update".
"""

# what the page shows -> (kept on an update, kept on a stub)
KEPT = {'both': (True, True), 'update': (True, False), 'stub': (False, True), 'none': (False, False)}
SCENARIOS = ('update', 'stub')


def bare(rule):
	"""The parameter, page or pattern a rule is about."""
	return rule.lstrip('!').split(':', 1)[0]


class OperatorRetain:

	def __init__(self, master, rules, helpers, refused):
		"""rules: the content of ParRetain, changed in place. helpers: the RegistryHelpers module."""
		self.master = master
		self.rules = rules
		self.helpers = helpers
		self.refused = refused

	def Kept(self, child, name):
		"""'both', 'update', 'stub', 'none' or, if the parts of a parameter differ, 'mixed'."""
		names = {p.name for p in self._pars(child, name)}
		kept = []
		for scenario in SCENARIOS:
			found = names & self._retained(child, scenario)
			if found and found != names:
				return 'mixed'
			kept.append(bool(found))
		return next(key for key, value in KEPT.items() if value == tuple(kept))

	def Reason(self, child, name):
		"""Why this cannot be chosen for a parameter, or empty."""
		par = self._pars(child, name)[0]
		if par.isPulse:
			return 'A pulse has no value to keep.'
		if not child and hasattr(self.helpers, 'is_source_owned') and self.helpers.is_source_owned(par):
			return 'Always comes from the master.'
		if getattr(par, 'sequence', None) is not None:
			return 'Part of a sequence, which is kept or not as a whole.'
		return ''

	def Set(self, child, name, kept):
		"""Change the rules so that one parameter is kept as asked. Raises if a wider rule prevents it."""
		if kept not in KEPT:
			raise self.refused('Unknown choice %s.' % kept)
		reason = self.Reason(child, name)
		if reason:
			raise self.refused('%s: %s' % (name, reason))
		names = [p.name for p in self._pars(child, name)]
		key = self._key(child)
		rules = [r for r in self._list(key) if bare(r) not in names]
		self._store(key, rules)
		for par_name in names:
			wrong = [(s, wanted) for s, wanted in zip(SCENARIOS, KEPT[kept])
			         if (par_name in self._retained(child, s)) != wanted]
			same = len(wrong) == 2 and wrong[0][1] == wrong[1][1]
			for scenario, wanted in wrong[:1] if same else wrong:
				rules.append(('' if wanted else '!') + par_name + ('' if same else ':' + scenario))
		self._store(key, rules)
		if self.Kept(child, name) != kept:
			wide = ', '.join('%s in %s' % (rule, where) for where, rule in self._wide(child, names))
			raise self.refused('Not saved: the rule %s also covers %s. Change it in FamManifest/ParRetain.'
			                   % (wide or 'for several parameters', name))

	def Exact(self):
		"""(child, parameter name) of every parameter that has a rule of its own."""
		found = []
		for key in self.rules:
			child = '' if key in ('.', '') else key
			owner = self.master.op(child) if child else self.master
			if owner is None:
				continue
			for rule in self._list(key):
				par = owner.par[bare(rule)] if bare(rule).isidentifier() else None
				if par is not None and (child, par.tupletName) not in found:
					found.append((child, par.tupletName))
		return found

	def Others(self):
		"""The rules that are not about one parameter that exists: pages, patterns and leftovers."""
		others = []
		for key in self.rules:
			owner = self.master if key in ('.', '') else self.master.op(key)
			for rule in self._list(key):
				name = bare(rule)
				if owner is None or not name.isidentifier() or owner.par[name] is None:
					others.append({'path': key or '.', 'rule': rule, 'unused': not self._targets(key, rule)})
		return others

	def _pars(self, child, name):
		owner = self.master.op(child) if child else self.master
		pars = [p for p in owner.pars() if p.tupletName == name] if owner else []
		if not pars:
			raise self.refused('The master has no parameter %s. Promote the copy first if it is new.'
			                   % '/'.join(filter(None, (child, name))))
		return pars

	def _key(self, child):
		if child:
			return child
		return next((k for k in ('.', '') if k in self.rules), '.')

	def _list(self, key):
		rules = self.rules.get(key) or []
		return [rules] if isinstance(rules, str) else list(rules)

	def _store(self, key, rules):
		# An empty list stays. Without the key an update would use the old rules of the placed copy.
		if rules or key in self.rules:
			self.rules[key] = list(rules)

	def _retained(self, child, scenario):
		if not child:
			# TDFam returned a list, newer registries return a set.
			return set(self.helpers.get_self_pars_to_retain(self.master, scenario, self._list(self._key(''))))
		target, found = self.master.op(child), set()
		for key in self.rules:
			if key not in ('.', '') and target in self.master.ops(key):
				found.update(self.helpers.get_params_to_retain(key, scenario, self.rules, comp=target))
		return found

	def _targets(self, key, rule):
		"""If a rule matches any parameter at all."""
		owners = [self.master] if key in ('.', '') else self.master.ops(key)
		plain = bare(rule)
		return any(self.helpers._parse_retain_rules([plain], 'update', o)[0] for o in owners)

	def _wide(self, child, names):
		"""(key, rule) of the page and pattern rules that cover one of the parameters."""
		target = self.master.op(child) if child else self.master
		found = []
		for key in self.rules:
			if (target in self.master.ops(key)) if child and key not in ('.', '') else (not child and key in ('.', '')):
				for rule in self._list(key):
					matched = self.helpers._parse_retain_rules([bare(rule)], 'update', target)[0]
					if matched & set(names) and bare(rule) not in names:
						found.append((key, rule))
		return found
