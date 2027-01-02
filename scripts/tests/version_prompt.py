"""Check when the two registry version checks ask the user, without TouchDesigner.

A family asks before the registry it carries replaces one of an older major version.
It never asks when its own is the older one: the newer registry stays.
Run from the repo root.
"""
import ast
from pathlib import Path
from types import SimpleNamespace as NS

INSTALLER = Path('install_scripts/installer.py')
REGISTRY = Path('install_scripts/OpFamRegistry/OpFamRegistryExt.py')


def methods(path, names):
	tree = ast.parse(path.read_text('utf-8-sig'))
	found = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name in names]
	assert sorted(n.name for n in found) == sorted(names), path
	return found


def comp(version):
	return NS(par=NS(Version=NS(eval=lambda: version)), path='/sys/TDXFamRegistry')


def checker(path, names, answer):
	"""The methods as a class, with a message box that answers with the given button."""
	asked = []
	ns = dict(ui=NS(messageBox=lambda *args, **kwargs: asked.append(args[0]) or answer))
	exec(compile(ast.Module(methods(path, names), []), str(path), 'exec'), ns)
	return type('Checker', (), dict((name, ns[name]) for name in names))(), asked


def family_keeps(existing, bundled, answer=0):
	"""What a family decides about the registry in /sys: (keep it, asked)."""
	installer, asked = checker(INSTALLER, ('_check_version',), answer)
	installer._registry_template = lambda: comp(bundled)
	return bool(installer._check_version(comp(existing))), bool(asked)


def registry_keeps(other, own, answer=0):
	"""What a registry decides about another one: (keep the other, asked)."""
	registry, asked = checker(REGISTRY, ('_check_version_against', '_get_version', '_parse_version'), answer)
	registry.ownerComp = comp(own)
	return bool(registry._check_version_against(comp(other))), bool(asked)


def test(keeps):
	# same major version: the higher one wins and nobody is asked
	assert keeps('2.0.0', '2.0.0') == (True, False)
	assert keeps('2.1.0', '2.0.0') == (True, False)
	assert keeps('2.0.0', '2.1.0') == (False, False)
	# the family's own is a major version behind: the newer one stays, without a question
	assert keeps('2.0.0', '1.0.1') == (True, False)
	assert keeps('2.0.0', '1.99.99', answer=0) == (True, False)
	assert keeps('3.0.0', '2.4.1') == (True, False)
	# the family's own is a major version ahead: the user decides
	assert keeps('1.0.1', '2.0.0', answer=0) == (False, True)
	assert keeps('1.0.1', '2.0.0', answer=1) == (True, True)


if __name__ == '__main__':
	test(family_keeps)
	test(registry_keeps)
	print('Passed: an older bundled registry never asks, a newer major version does')
