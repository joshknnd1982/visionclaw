# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - a copy of VisionClaw with everything in it, to carry away (portableui.py, claw/portable.py).
#
# On Windows there are portable copies of NVDA, a folder with the program and its settings. Linda has none: it is a package of
# the system. What it has is a folder with everything of the user's, and the option --config-path, which starts it with such a
# folder from anywhere. So "straight into a portable NVDA" is here: into a Linda folder, as on a flash drive, which holds the
# user's settings and add-ons and VisionClaw with its models. A small script in it starts the Linda of the computer it is
# plugged into with that folder. As on Windows, VisionClaw then keeps its data in there and not on that computer
# (claw/host.dataDir, by the file claw/host.STAYS).
#
# The programs VisionClaw needs, as its engine, are in its package and not in a copy: they are built for the system they were
# installed in. On another computer they are found in the package there (claw/host.paths).
#
# No Linda dependencies.

import os

from ..claw import host, portable

# What makes a folder one of Linda's: its settings.
SETTINGS = "nvda.ini"
NAME = "linda-portable"
STARTER = "start-linda.sh"
PLACE = "addons/" + portable.OLD_NAME
_START = """#!/bin/sh
# Starts the Linda of this computer with what is in this folder: your settings and add-ons, and VisionClaw with its models.
# In a terminal: sh start-linda.sh
here=$(cd "$(dirname "$0")" && pwd) || exit 1
if ! command -v linda >/dev/null 2>&1; then
	echo "Linda is not installed on this computer. Install it first, and VisionClaw's package for its engine."
	exit 1
fi
exec linda --config-path "$here"
"""
# What is no one's to carry: an add-on that is just being put in or taken out.
_PASSING = (portable.PENDING, ".delete")


def _usual():
	base = os.environ.get("XDG_CONFIG_HOME") or ""
	return os.path.join(base if os.path.isabs(base) else os.path.expanduser("~/.config"), "linda")


def find(folder):
	"""The Linda folder that a folder is, or that is just inside it, as (its path, portable.PORTABLE or INSTALLED), else
	(None, None): claw/portable.findNvda for Linda. INSTALLED: the one Linda uses when it is started without a word."""
	candidates = [folder]
	try:
		candidates += [os.path.join(folder, name) for name in sorted(os.listdir(folder))]
	except OSError:
		pass
	found = [one for one in candidates if os.path.isfile(os.path.join(one, SETTINGS))]
	ours = [one for one in found if os.path.realpath(one) != os.path.realpath(_usual())]
	if ours:
		return ours[0], portable.PORTABLE
	return (found[0], portable.INSTALLED) if found else (None, None)


def settings(configDir):
	"""Every file of the user's Linda folder but VisionClaw itself, as claw/portable.files gives them: the settings, the
	profiles, the dictionaries and the other add-ons. An add-on that is a link, as a system may lay them, is copied whole."""
	found, seen = [], set()
	configDir = os.path.abspath(configDir)
	for dirpath, dirnames, names in os.walk(configDir, followlinks=True):
		real = os.path.realpath(dirpath)
		if real in seen:
			dirnames[:] = []
			continue
		seen.add(real)
		rel = os.path.relpath(dirpath, configDir).replace(os.sep, "/")
		dirnames[:] = sorted(
			name for name in dirnames if name != "__pycache__" and not name.endswith(_PASSING) and not name.startswith("visionclaw-new-")
			and (name if rel == "." else f"{rel}/{name}") not in (PLACE, portable.OLD_NAME))
		for name in sorted(names):
			full = os.path.join(dirpath, name)
			try:
				if not name.endswith(".pyc") and os.path.isfile(full):
					found.append((full, name if rel == "." else f"{rel}/{name}", os.path.getsize(full)))
			except OSError:
				continue
	return found


def into(found, extras):
	"""What goes into a Linda folder, from what goes into VisionClaw's own (claw/portable.files, and what is written new)."""
	extras = {**extras, f"{portable.DATA}/{host.STAYS}": b"VisionClaw keeps its data in this folder, because it is in a Linda folder to carry around.\n"}
	return (
		[(full, f"{PLACE}/{name}", size) for full, name, size in found],
		{**{f"{PLACE}/{name}": data for name, data in extras.items()}, STARTER: _START.encode("utf-8")})
