# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""What VisionClaw writes by itself is read back before it is said to be kept (docs/PLAN-small-steps.md, part S3, the
audit of 2026-12-04): a memory it noticed from what the user did (claw/curator.py), a window's layout (claw/windowlearn.py)
and a line on a program's learning scratchpad (claw/scratchpad.py). A write that did not land is said as not kept, and
the file is left as it was. Plain Python in folders of the test's own; nothing of the computer is changed.

  python tests/test_written.py
"""
import os
import shutil
import tempfile

import harness  # noqa: F401
import eval_learning
import layoutstandin as L
from visionClaw.claw import learned, safewrite, scratchpad
from visionClaw.claw import windowlearn as W

FOLDERS = []


def check(holds, what):
	if not holds:
		raise AssertionError(what)


def folder():
	made = tempfile.mkdtemp(prefix="vc-written-")
	FOLDERS.append(made)
	return made


try:
	# --- 1. A memory VisionClaw noticed: kept and told only where its file holds it -----------------------------------
	step = {"say": "use grep to find dentist in minutes.txt", "job": "ps_look", "ask": {"tool": "download"},
		"choose": {"download": "No, use the closest"}}
	world = eval_learning.World()
	# The memory's file is not written (a full drive, a file the user has open): the write reports nothing.
	world.memories._write = lambda entry: None
	world.say(dict(step, day=1))
	world.say(dict(step, day=1, say="use wc to find dentist in minutes.txt"))
	world.say(dict(step, day=2, say="use nl to find dentist in minutes.txt"))
	check(not any(entry.observed for entry in world.memories.all()), "no memory is on the disk")
	check(world.things(learned.OBSERVED) == [] and world.told() == [],
		f"a memory that is not on the disk is neither recorded as learned nor told: {world.told()}")
	# Written as it should be, it is kept and told, as before.
	world = eval_learning.World()
	world.say(dict(step, day=1))
	world.say(dict(step, day=1, say="use wc to find dentist in minutes.txt"))
	world.say(dict(step, day=2, say="use nl to find dentist in minutes.txt"))
	check(len(world.things(learned.OBSERVED)) == 1 and len(world.told()) == 1, "a memory that is on the disk is told")

	# --- 2. A window's layout: through the safe write, and read back -------------------------------------------------
	layouts = W.Layouts(os.path.join(folder(), W.FOLDER))
	written, note = layouts.keep(L.before())
	check(written and layouts.read(L.ident(), L.PROGRAM) is not None, "a layout is kept and read back")
	path = layouts.path(L.PROGRAM)
	with open(path, encoding="utf-8") as f:
		was = f.read()
	# A write that fails part way leaves the file as it was, whole.
	realWrite = safewrite.writeText
	used = []

	def failing(target, text, **options):
		used.append(target)
		raise OSError("the drive is full")

	safewrite.writeText = failing
	try:
		written, note = layouts.keep(L.spaceTrader(W.DEEP))
	finally:
		safewrite.writeText = realWrite
	check(used == [path], f"the layout is written through the safe write: {used}")
	with open(path, encoding="utf-8") as f:
		check(f.read() == was, "a write that failed leaves the file as it was")
	check(not written and "could not be written" in note, note)
	# Lines that cannot be read back as that window: not kept, and the file is put back as it was.
	realLines = W.sectionLines
	W.sectionLines = lambda found: [f"## {found.title}", "- Nothing here says which window it is."]
	try:
		written, note = layouts.keep(L.spaceTrader(W.DEEP))
	finally:
		W.sectionLines = realLines
	check(not written and "could not be read back" in note, f"a layout that is not there afterwards is not kept: {note}")
	with open(path, encoding="utf-8") as f:
		check(f.read() == was, "the file is put back as it was")
	# A new file whose layout cannot be read back is taken away again.
	fresh = W.Layouts(os.path.join(folder(), W.FOLDER))
	W.sectionLines = lambda found: [f"## {found.title}", "- Nothing here says which window it is."]
	try:
		written, note = fresh.keep(L.before())
	finally:
		W.sectionLines = realLines
	check(not written and not os.path.exists(fresh.path(L.PROGRAM)), "no file of a layout that was not kept")

	# --- 3. A line on a program's learning scratchpad: returned only where its file holds it --------------------------
	pads = scratchpad.Pads(folder())
	note = pads.learn("notepad", "The Format menu has Word Wrap.", scratchpad.BY_MODEL, "a test")
	check(note is not None and any(n.text == "The Format menu has Word Wrap." for n in pads.learning("notepad").notes),
		"a line is kept and found again")
	pads._write = lambda pad: False  # the file could not be written
	check(pads.learn("notepad", "The Edit menu has Go To.", scratchpad.BY_MODEL, "a test") is None,
		"a line whose file was not written is not returned as kept")
	pads2 = scratchpad.Pads(folder())
	pads2._write = lambda pad: True  # said to be written, and the file was not changed
	pads2.learning("notepad")
	check(pads2.learn("notepad", "The View menu has Zoom.", scratchpad.BY_MODEL, "a test") is None,
		"a line that is not in the file afterwards is not returned as kept")
finally:
	for made in FOLDERS:
		shutil.rmtree(made, ignore_errors=True)

print("test_written: all passed. OK")
