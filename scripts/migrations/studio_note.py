"""Migration: a note around TDXFam_studio that says what Studio is for and how to start.

Run in the main opfam-create_dev.toe (TD 2023), with the checkout on the branch
that holds this file, from TouchDesigner's textport:

	exec(open(project.folder + '/scripts/migrations/studio_note.py', encoding='utf-8').read())

then save the project. Set DRY_RUN = True below to only print what would change.
Safe to run again: a note that is there is not made twice.

What it does:
 1. Finds the Studio: the parent of the DAT whose file is studio/StudioExt.py
    (exactly one, else it stops).
 2. Looks for room. The note frames the Studio's tile, with space above the tile
    for the text. If another operator or annotation stands in that frame, the
    Studio's tile is moved along the 200 grid, down or to the right, to the nearest
    place where the frame is free. Only the tile moves: nothing is wired to the
    Studio and nothing refers to where it stands.
 3. Adds the annotation `studio_note` around it, with TITLE and TEXT below.

On a later run:
 - The text is replaced only if it is still one this script wrote (TEXT, or an
   entry of OLD_TEXTS). A text edited by hand is left alone, with a WARNING.
 - A note that no longer has the Studio inside it is left alone, with a WARNING.
   Delete the note and run the script again to get a new one.

The note is part of the project network, not of the Studio. It does not travel
with TDXFam_studio.tox.

Keep this file ASCII. It must run in TD 2023.
"""

DRY_RUN = False
SEARCH_ROOT = '/'        # narrow this if the anchor is found more than once

TOPIC = 'studio_note'
STUDIO_FILE = 'studio/StudioExt.py'
NAME = 'studio_note'
TITLE = 'Studio: create and author families'
TEXT = '\n'.join((
	'Studio is the place to create and author operator families: a new family, its operators, '
	'the OP Create menu, the settings and the releases. It works on any family in the project '
	'and is not part of a family release.',
	'More in docs/tdx-integration.md.',
	'',
	'First steps',
	'1. Pulse Open on TDXFam_studio. Open in Browser shows the same page in your web browser.',
	'2. Choose a family at the top of the page, or "New family..." to make one: '
	'a Base COMP with the family, its callbacks DAT and TDXFam_Info.',
	'3. Operators: drop a COMP on Studio, or choose Add operator, to make it an operator of the family.',
	'4. Settings: name, version, color, the groups and labels of OP Create, the right-click menu.',
	'5. Release: writes the files of the family to the Release Folder.',
))
OLD_TEXTS = ()           # texts of earlier versions of this script, which a run may replace

PAD = 70                 # left, right and below the tile
TEXT_ROOM = 260          # above the tile: the title (30) and the text (about 210 at this width in TD 2025.33070)
GAP = 30                 # kept free between the frame and other operators
NOTE_GAP = 400           # kept free between the frame and other annotations
STEPS = 8                # how many grid steps down or right a free place is looked for


def _log(msg):
	print('[%s migration] %s' % (TOPIC, msg))


def _file_of(dat):
	return str(dat.par.file.eval()).replace('\\', '/') if hasattr(dat.par, 'file') else ''


def _parents_of(filename):
	return [d.parent() for d in op(SEARCH_ROOT).findChildren(type=DAT) if _file_of(d) == filename]


def _tiles(studio):
	"""The Studio's tile and what is docked to it."""
	return [studio] + list(studio.docked)


def _frame(studio, dx=0, dy=0):
	"""Left, bottom, width and height of the note, for the Studio moved by dx, dy."""
	tiles = _tiles(studio)
	left, bottom = min(c.nodeX for c in tiles), min(c.nodeY for c in tiles)
	right, top = max(c.nodeX + c.nodeWidth for c in tiles), max(c.nodeY + c.nodeHeight for c in tiles)
	return left + dx - PAD, bottom + dy - PAD, right - left + 2 * PAD, top - bottom + PAD + TEXT_ROOM


def _notes(network):
	"""The annotations of a network, or None in a build that cannot list them."""
	try:
		found = network.findChildren(maxDepth=1, includeUtility=True)
	except TypeError:
		return None
	return [c for c in found if c.OPType == 'annotateCOMP' and not c.name.startswith('envoy_bot_')]


def _in_the_way(network, studio, frame):
	"""Operators and annotations, other than the Studio's own, that stand in the frame."""
	x, y, width, height = frame
	own = _tiles(studio)
	others = [(c, GAP) for c in network.children if c not in own and c.OPType != 'annotateCOMP']
	others += [(c, NOTE_GAP) for c in _notes(network) or () if c.name != NAME]
	return [c for c, gap in others
	        if x < c.nodeX + c.nodeWidth + gap and c.nodeX < x + width + gap
	        and y < c.nodeY + c.nodeHeight + gap and c.nodeY < y + height + gap]


def _free_place(network, studio):
	"""How far to move the Studio so that its frame is free: (dx, dy), nearest first, or None."""
	places = sorted(((row + column, column, row) for row in range(STEPS) for column in range(STEPS)))
	for _, column, row in places:
		dx, dy = column * 200, -row * 200
		if not _in_the_way(network, studio, _frame(studio, dx, dy)):
			return dx, dy
	return None


def _holds(note, studio):
	return all(note.nodeX <= c.nodeX and c.nodeX + c.nodeWidth <= note.nodeX + note.nodeWidth
	           and note.nodeY <= c.nodeY and c.nodeY + c.nodeHeight <= note.nodeY + note.nodeHeight
	           for c in _tiles(studio))


def _check_note(note, studio):
	"""A note that is there: bring its text up to date if this script wrote it."""
	changed = False
	if not _holds(note, studio):
		_log('WARNING %s is not inside %s: left alone. Delete the note and run again for a new one.'
		     % (studio.path, note.path))
	title, text = note.par.Titletext.eval(), note.par.Bodytext.eval()
	if (title, text) == (TITLE, TEXT):
		_log('skip: %s is up to date' % note.path)
	elif text == TEXT or text in OLD_TEXTS:
		_log('%s the text of %s' % ('would replace' if DRY_RUN else 'replacing', note.path))
		if not DRY_RUN:
			note.par.Titletext, note.par.Bodytext = TITLE, TEXT
		changed = True
	else:
		_log('WARNING the text of %s was edited by hand: left alone' % note.path)
	return changed


def _add_note(network, studio):
	master = getattr(op, 'TDAnnotate', None)
	if master is None or master.op('annotate') is None:
		_log('STOP: this build has no annotation to copy (op.TDAnnotate)')
		return False
	place = _free_place(network, studio)
	if place is None:
		_log('STOP: no free place for the note within %d grid steps of %s. In the way now: %s'
		     % (STEPS, studio.path, [c.name for c in _in_the_way(network, studio, _frame(studio))]))
		return False
	dx, dy = place
	if dx or dy:
		_log('%s %s from (%d, %d) to (%d, %d), to clear the frame of %s'
		     % ('would move' if DRY_RUN else 'moving', studio.path, studio.nodeX, studio.nodeY,
		        studio.nodeX + dx, studio.nodeY + dy, [c.name for c in _in_the_way(network, studio, _frame(studio))]))
	x, y, width, height = _frame(studio, dx, dy)
	_log('%s %s/%s at (%d, %d), %d by %d' % ('would add' if DRY_RUN else 'adding', network.path.rstrip('/'), NAME,
	                                        x, y, width, height))
	if DRY_RUN:
		return True
	for tile in _tiles(studio):
		tile.nodeX, tile.nodeY = tile.nodeX + dx, tile.nodeY + dy
	# A copy of the stock annotation: create() would take the keyboard focus for its title
	note = network.copy(master.op('annotate'), name=NAME)
	note.utility = True
	note.par.Titletext, note.par.Bodytext = TITLE, TEXT
	note.nodeX, note.nodeY = x, y
	note.nodeWidth, note.nodeHeight = width, height
	return True


def migrate():
	studios = _parents_of(STUDIO_FILE)
	if len(studios) != 1:
		_log('STOP: expected one COMP that loads %s, found %s. Check SEARCH_ROOT.'
		     % (STUDIO_FILE, [c.path for c in studios]))
		return
	studio = studios[0]
	network = studio.parent()
	notes = _notes(network)
	if notes is None:
		_log('STOP: this build cannot list annotations, so a note that is there would be made twice')
		return
	mine = [c for c in notes if c.name == NAME]
	if len(mine) > 1:
		_log('WARNING more than one %s in %s: left alone' % (NAME, network.path))
		return
	if mine:
		changed = _check_note(mine[0], studio)
	else:
		changed = _add_note(network, studio)
		if not changed:
			return
	if DRY_RUN:
		_log('dry run: nothing was changed')
	elif changed:
		_log('ready: the note is around %s. Save the project.' % studio.path)
	else:
		_log('ready: nothing to do')


migrate()
_log('done')
