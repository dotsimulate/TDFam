"""Check which migrations are in this project. It changes nothing.

Run in the main TDXFam_DEV.toe (TD 2023) or in the 2025 copy, with the checkout on the
branch that holds this file, from TouchDesigner's textport:

	exec(open(project.folder + '/scripts/migrations/check.py', encoding='utf-8').read())

Every script in this folder has a DRY_RUN switch and is safe to run again: a dry run prints what
the script would still change, and changes nothing. This runs each of them as a dry run, keeps
what it prints, and reads it:

 - DONE         the script found everything in place.
 - TO DO        the script would still change something. The lines below it say what. Run it.
 - STOP         the script could not go on. The line says why: often an earlier script is missing.
 - NOT CHECKED  the script has no DRY_RUN line that can be switched on, so it was not run.

A WARNING line is something the script found different and left alone. It says what to do by
hand, and a script can be DONE and still have one.

The last line says how many scripts are done and which one to run next.

Run it before the migrations to see what is missing, and after them: all DONE means the
structure this branch expects is in the project. It does not look at saved files. After a run
that changed something in TD 2023, save the suspects with Private Investigator, then the project.

Keep this file ASCII. It must run in TD 2023.
"""


def _check_migrations():
	import ast
	import os
	import re

	me = 'check.py'
	folder = project.folder + '/scripts/migrations'
	# The order the scripts are run in. A script that is not listed is checked too, after these.
	order = ('enforce_op_colors', 'package_comp', 'family_studio', 'dev_studio', 'studio_authoring',
	         'studio_rename', 'studio_about', 'tdx_version', 'repository_id', 'studio_note',
	         'demo_family', 'demo_template', 'dev_family')
	# The Studio scripts print their plan as a dict. These are the keys that hold work to do.
	plan_keys = ('add', 'reload', 'about', 'create', 'addPulse', 'checkOnLoad')
	switch = re.compile(r'^DRY_RUN = (True|False)\b', re.M)
	outer = globals()

	def dry_run(name):
		"""What a dry run of the script printed, and the error that ended it. None: not run."""
		with open(folder + '/' + name, encoding='utf-8-sig') as source:
			text = source.read()
		if len(switch.findall(text)) != 1:
			return None, None
		text = switch.sub('DRY_RUN = True', text)
		lines = []

		def keep(*args, **kwargs):
			lines.extend(' '.join(str(a) for a in args).split('\n'))

		# Its own namespace, as the Studio scripts do it. Every script and every script it loads
		# prints through this, so nothing reaches the textport but the result.
		scope = dict((key, value) for key, value in outer.items() if not key.endswith('_BATCH'))
		scope['print'] = keep
		try:
			exec(compile(text, folder + '/' + name, 'exec'), scope)
		except Exception as e:
			return lines, '%s: %s' % (type(e).__name__, e)
		return lines, None

	def read(lines, error):
		"""Sort the lines of a dry run: what stopped it, what is left to do, what it warns about."""
		stop, todo, warn = [], [], []
		for line in lines:
			plan = None
			start = line.find('{')
			if start >= 0:
				try:
					plan = ast.literal_eval(line[start:])
				except (ValueError, SyntaxError):
					plan = None
			if isinstance(plan, dict):
				left = ['%s %s' % (key, plan[key]) for key in plan_keys if plan.get(key)]
				if left:
					todo.append(line[:start] + 'would change: ' + ', '.join(left))
			elif 'STOP' in line:
				stop.append(line)
			elif 'WARNING' in line:
				warn.append(line)
			elif re.search(r'\bwould\b', line) and 'done:' not in line:
				todo.append(line)
		if error:
			stop.append(error)
		return stop, todo, warn

	names = [f for f in os.listdir(folder) if f.endswith('.py') and f != me]
	names.sort(key=lambda f: (order.index(f[:-3]) if f[:-3] in order else len(order), f))
	print('[check] %s in TouchDesigner %s. Dry runs only: nothing is changed.' % (project.name, app.build))
	verdicts = []
	warnings = 0
	for name in names:
		lines, error = dry_run(name)
		if lines is None:
			verdict, details = 'NOT CHECKED', ['no DRY_RUN line that can be switched on: not run']
		else:
			stop, todo, warn = read(lines, error)
			verdict = 'STOP' if stop else 'TO DO' if todo else 'DONE'
			details = stop + todo + warn
			warnings += len(warn)
		verdicts.append((name, verdict))
		print('[check] %-11s %s' % (verdict, name))
		for line in details:
			print('[check]             ' + line)

	done = [name for name, verdict in verdicts if verdict == 'DONE']
	rest = [name for name, verdict in verdicts if verdict in ('TO DO', 'STOP')]
	skipped = [name for name, verdict in verdicts if verdict == 'NOT CHECKED']
	summary = '%d of %d done.' % (len(done), len(verdicts))
	if rest:
		summary += ' Run next: %s.' % rest[0]
	if skipped:
		summary += ' Not checked: %s.' % ', '.join(skipped)
	if warnings:
		summary += ' %d WARNING line%s above to read.' % (warnings, '' if warnings == 1 else 's')
	print('[check] ' + summary)
	if rest:
		print("[check] exec(open(project.folder + '/scripts/migrations/%s', encoding='utf-8').read())" % rest[0])


_check_migrations()
