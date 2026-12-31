# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - keys that are VisionClaw's only for a while: those of pointer mode, of a held control, and the
# hotkeys of a program's helpers. NVDA asks a global plugin for a script when a key is pressed (GlobalPlugin.getScript), and
# keeps every key that has one from the program. Linda has to ask the X server for a key before it is pressed, and takes those
# in the plugin's own table of keys (linuxPlatform.inputHook._findBound, which looks at it twenty times a second); any other key
# reaches the program too, so H for help would also be typed into its text. So the keys are put into that table while they are
# VisionClaw's, and taken out again. A key that turns out to have no script when it is pressed is given back to the program.

import api
import inputCore

from ..claw import dragcontrol, pointer
from ..vclog import log


def _taken(plugin, gesture):
	"""Stands in the table for a key that GlobalPlugin.getScript finds the script of. Never run."""


def isMark(script):
	return getattr(script, "__func__", script) is _taken


def commandOf(table, identifier):
	"""What a table of keys (pointer.KEYS, dragcontrol.KEYS) has for a pressed key, or None. The names in a key are put in
	order first: the screen reader calls Shift+Left Arrow "kb:leftarrow+shift", and the tables "kb:shift+leftarrow"."""
	return next((command for key, command in table.items() if inputCore.normalizeGestureIdentifier(key) == identifier), None)


def _wanted(plugin):
	keys = set()
	mode, held, helpers = (getattr(plugin, name, None) for name in ("pointerMode", "controlKeys", "helpers"))
	if mode is not None and mode.kept is not None:
		keys.add("kb:escape")
	if mode is not None and mode.active:
		keys.update(pointer.KEYS)
	if held is not None and held.active:
		keys.update(dragcontrol.KEYS)
	if helpers is not None and helpers.hasKeys():
		try:
			app = api.getForegroundObject().appModule.appName
		except Exception:
			app = None  # objects can die at any time
		keys.update(key for key in helpers.keysOf(app) if key.startswith("kb:"))
	return {inputCore.normalizeGestureIdentifier(key) for key in keys}


def changed(plugin):
	"""Which keys are VisionClaw's may have changed. Main thread."""
	try:
		wanted, now = _wanted(plugin), plugin._gestureMap
		marked = {key for key, script in now.items() if isMark(script)}
		if marked == wanted - (set(now) - marked):
			return
		table = {key: script for key, script in now.items() if key not in marked}
		for key in wanted:
			table.setdefault(key, _taken)
		# Put there as a whole, because Linda reads it from a thread of its own.
		plugin._gestureMap = table
	except Exception:
		log.error("VisionClaw: the keys that are its own for a while could not be set", exc_info=True)
