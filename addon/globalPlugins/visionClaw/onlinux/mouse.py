# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - the mouse and the modifier keys held with it, in the place of what mousetools.py has Windows do.
# Linda's own winUser module moves and presses the pointer (linuxPlatform.pointer) and the keys.

import winUser

from ..claw import scrolling
from . import x11


def position():
	return winUser.getCursorPos()


def setPosition(x, y):
	winUser.setCursorPos(int(x), int(y))


def event(flag, dx=0, dy=0, amount=0):
	"""One event of the mouse, with Windows' own numbers for what it is, which Linda takes: a move, a button, the wheel."""
	winUser.mouse_event(flag, int(dx), int(dy), int(amount), 0)


def key(code, up):
	winUser.keybd_event(code, 0, 2 if up else 0, 0)


def keyDown(code):
	return bool(winUser.getKeyState(code) & 0x8000)


def dpi():
	"""The dots per inch the desktop draws with (the X resource Xft.dpi, which every desktop sets); 96 is 100 percent."""
	try:
		with x11._server() as connection:
			from Xlib import Xatom
			found = connection.screen().root.get_full_property(Xatom.RESOURCE_MANAGER, Xatom.STRING)
			text = found.value.decode("latin-1") if found is not None else ""
	except OSError:
		return scrolling.BASE_DPI
	for line in text.splitlines():
		name, _colon, value = line.partition(":")
		if name.strip() == "Xft.dpi":
			try:
				return max(48, min(384, round(float(value))))
			except ValueError:
				break
	return scrolling.BASE_DPI
