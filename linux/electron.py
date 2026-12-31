# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - which program a shared Electron runs, for Goose Desktop alone. NixOS starts every such program with
# the same file, electron, and Linda finds the program's own name in the command line. But Chromium writes that line again
# as one text with spaces, soon after the start, and Linda, which looks for its parts, then has no name but "electron"
# (linuxPlatform/processes.py, getAppName, read on 2026-12-31). So Linda asks here, as NVDA does with every module that has
# getAppNameFromHost. Of any other program nothing is said, and Linda's own module for Electron serves it as before.
# make_addon.py puts this file among the add-on's app modules; it is for Linux only.

from nvdaBuiltin.appModules.electron import *  # noqa: F401,F403
from nvdaBuiltin.appModules.electron import AppModule  # noqa: F401

NAME = "goose-desktop"


def runs(line):
	"""The program in the command line of an Electron, as /proc gives it: the first argument that is no switch, or ""."""
	parts = line.decode("utf-8", "replace").rstrip("\0 ").split("\0")
	rest = iter((parts[0].split(" ") if len(parts) == 1 else parts)[1:])
	for part in rest:
		if part in ("-r", "--require"):
			next(rest, None)
		elif part and not part.startswith("-"):
			return part
	return ""


def isGoose(line):
	parts = [part for part in runs(line).split("/") if part]
	while parts and parts[-1] in ("app.asar", "app", "resources"):
		parts.pop()
	return parts[-1:] == [NAME]


def getAppNameFromHost(processId):
	try:
		with open(f"/proc/{int(processId)}/cmdline", "rb") as f:
			if isGoose(f.read()):
				return NAME
	except (OSError, ValueError, TypeError):
		pass
	raise LookupError("not Goose")  # Linda then says the name it found itself
