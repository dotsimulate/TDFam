"""Compatibility stand-in for the legacy global registry name.

Lives at /sys/TDFamRegistry once the real registry moves to /sys/TDXFamRegistry.
Holds no state, owns no shortcut, and forwards to whatever holds op.FAMREGISTRY.

Families built before the rename look the registry up by that name; without a
comp there they fall through to their own destroy-by-shortcut loop and destroy
the live registry.

The stand-in COMP must also contain a child named `eventEmitter`: released
families carry an absolute reference to /sys/TDFamRegistry/eventEmitter.
Its `Version` par must parse as plain integer components.
"""


class LegacyStandInError(RuntimeError):
	"""The real registry could not be resolved."""


class LegacyEventEmitter:
	"""Old listeners unsubscribe from the previous path after a registry swap."""

	def Unsubscribe(self, listener):
		# Subscriptions belonged to the displaced registry, never to this placeholder.
		pass


class LegacyStandInExt:
	TAG = 'LegacyCompatibility'
	REAL_PATH = '/sys/TDXFamRegistry'
	REQUIRED_API = ('RegisterFamily', 'RegisteredFams', 'InstalledFams')

	def __init__(self, ownerComp):
		self.ownerComp = ownerComp
		if self.TAG not in self.ownerComp.tags:
			self.ownerComp.tags.add(self.TAG)
		if self.ownerComp.par.opshortcut.eval():
			self.ownerComp.par.opshortcut = ''

	# region Resolution

	@property
	def _real(self):
		"""The live registry, or None.

		Rejects ourselves, any other stand-in, and a comp whose registry
		extension has not initialized yet — the registry defers postInit by a
		frame, so `valid` does not imply ready.
		"""
		reg = getattr(op, 'FAMREGISTRY', None)
		if not reg or not reg.valid:
			return None
		if reg == self.ownerComp or self.TAG in reg.tags:
			return None
		if any(not hasattr(reg, member) for member in self.REQUIRED_API):
			return None
		return reg

	def _require(self, what):
		reg = self._real
		if reg is None:
			raise LegacyStandInError(
				f'legacy stand-in: cannot {what}. No usable registry holds '
				f'op.FAMREGISTRY; expected one at {self.REAL_PATH}.'
			)
		return reg

	# endregion

	# region Forwarded state

	# Legacy installers read both dicts before destroying this comp. Raise
	# rather than return {} — an empty dict reads as a registry with no
	# families and licenses replacement with nothing carried over.

	@property
	def RegisteredFams(self):
		return self._require('report registered families').RegisteredFams

	@property
	def InstalledFams(self):
		return self._require('report installed families').InstalledFams

	# endregion

	# region Forwarded API

	def _handover(self, family_owner, what):
		"""Point the caller at the real registry, then return it.

		Callers re-read fam_registry immediately after these calls. `ext`
		resolution walks up the hierarchy, so confirm the extension belongs to
		this owner and that the write took effect before delegating.
		"""
		reg = self._require(f'{what} {family_owner.name}')
		ext = getattr(getattr(family_owner, 'ext', None), 'OpFamExt', None)
		if ext is None or getattr(ext, 'ownerComp', None) != family_owner:
			raise LegacyStandInError(
				f'legacy stand-in: cannot {what} {family_owner.path} — no '
				f'OpFamExt belonging to that comp.'
			)
		ext.fam_registry = reg
		if ext.fam_registry != reg:
			raise LegacyStandInError(
				f'legacy stand-in: handover to {family_owner.path} did not take '
				f'effect; aborting before delegation.'
			)
		return reg

	# Raise, never return False: legacy callers read False as "already
	# registered" and then index RegisteredFams with their own family name.

	def RegisterFamily(self, family_owner):
		return self._handover(family_owner, 'register').RegisterFamily(family_owner)

	def InstallFamily(self, family_owner):
		return self._handover(family_owner, 'install').InstallFamily(family_owner)

	def UninstallFamily(self, family_owner):
		return self._handover(family_owner, 'uninstall').UninstallFamily(family_owner)

	def UnregisterFamily(self, family_owner):
		return self._handover(family_owner, 'unregister').UnregisterFamily(family_owner)

	# endregion
