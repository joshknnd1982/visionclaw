# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - typing for the user, and where typed keys go, in the place of nvdatools.py's own ways, which ask
# Windows. Linda types: linuxPlatform.inputHook.sendChars presses the keys the layout has for a text, and hands a program
# the text itself through the accessibility interface where the layout has no key for a character.

import os

import api
import winUser

from ..claw import debuglog
from ..claw.tools import ToolError
from . import x11


def held(codes):
	"""Which of these keys are held down: codes is {name: Windows' number of the key}, which Linda knows too."""
	try:
		return [name for name, code in codes.items() if winUser.getKeyState(code) & 0x8000]
	except Exception as e:
		debuglog.error("verify", "Whether keys are held down could not be read", e)
		return []


def facts(codes):
	"""Where typed keys go now, as keyboardFacts of nvdatools.py gives it: the window in front, the window that gets the
	keys, their names, and which keys are held down. {} in a Wayland session, where nobody tells."""
	try:
		front = x11.front()
		focus = x11.focus()
		name = " ".join(x11.names(front)) if front else ""
		return {"front": front, "frontClass": name, "focus": focus, "focusClass": name if focus else "", "layout": 0, "held": held(codes)}
	except OSError:
		return {}


def typeText(text):
	"""Type a text into the program in front. Main thread."""
	from linuxPlatform import inputHook
	if not text:
		return
	if not inputHook.sendChars(text.replace("\r\n", "\n").replace("\r", "\n")):
		raise ToolError(
			"Linda could not type into the program in front: this session lets no program press keys. In a Wayland session Linda needs its "
			"own keyboard service, linda-keyd, for this.")


def foreground():
	"""(the number of the window in front, whether it is one of Linda's own). (0, False) where it cannot be read. In a
	Wayland session no window has a number, so only whether it is Linda's own is told, by what Linda has in front."""
	try:
		window = x11.front()
		return window, bool(window) and x11.process(window) == os.getpid()
	except OSError:
		pass
	try:
		return 0, api.getForegroundObject().processID == os.getpid()
	except Exception:
		return 0, False
