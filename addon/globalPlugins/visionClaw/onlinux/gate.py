# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - the tools that work only on Windows. Each stays among the tools, so that a request for it is
# understood as before; asked for, it says in one or two sentences that this is not there on Linux and what there is in its
# place, and nothing is tried (nvdatools.build puts gated() around every tool). Never a silent failure.

import functools

from ..claw import host
from ..claw.tools import ToolError
from . import commands, picture, sound, x11

OF_SYSTEM = (
	"The engine, llama.cpp's server, comes with the system's packages here, so VisionClaw does not download, update or remove it itself. "
	"A newer one comes with a newer VisionClaw package or with the system's updates.")
_WORD = "It works inside Microsoft Word, which is a Windows program. Say: proofread this document, for one that you attach in the VisionClaw chat."

# {tool: (what it would do, what is said besides)}; or {tool: a whole sentence} where nothing is missing.
WINDOWS_ONLY = {
	"check_engine": OF_SYSTEM, "engine_back": OF_SYSTEM, "remove_engine": OF_SYSTEM,
	"get_ffmpeg": "FFmpeg is on this computer already: it came with VisionClaw's package, and a newer one comes with that.",
	"format_document": ("changing the formatting of a document in Word", _WORD), "check_layout": ("checking the layout of a document in Word", _WORD),
}


def sentence(name):
	"""What is said for a tool that works only on Windows, or "" for one that works here."""
	found = WINDOWS_ONLY.get(name, "")
	return found if isinstance(found, str) else host.notHere(*found)


def gated(name, fn, plugin=None, tools=None, confirm=None, agree=None):
	"""The tool's function, the one that does its work on Linux (commands.py), or one that says why it is not there. What the desktop does not give, such as the windows in a
	Wayland session, a picture of the screen or sound, is told in the sentence it comes with."""
	fn = commands.forTool(name, plugin, tools, confirm, agree) or fn
	said = sentence(name)
	if not said:
		@functools.wraps(fn)
		def here(*arguments, **named):
			try:
				return fn(*arguments, **named)
			except (picture.NoPicture, sound.NoSound, x11.Unavailable) as e:
				raise ToolError(str(e)) from e
		return here

	def notThere(*_arguments, **_named):
		raise ToolError(said)
	return notThere
