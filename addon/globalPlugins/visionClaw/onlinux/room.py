# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - what takes the room on the drives (the tool disk_space): how full each drive is, the trash, the
# models of VisionClaw, and the largest folders of the user's own. Only looks, and deletes nothing.

import os

from ..claw import computer, diskspace
from . import facts, programs

NAMED = 8
# A folder is named where it holds the room itself: while one folder inside holds most of it, that one is.
_MOSTLY = 0.7


def _drill(sizes, path):
	while True:
		inner = [(size, full) for size, full in sizes.values() if os.path.dirname(full) == path]
		whole = sizes[path][0]
		if not inner or max(inner)[0] < _MOSTLY * whole:
			return path
		path = max(inner)[1]


def largest(sizes, home, dataDir=""):
	"""The largest folders inside the home folder: [(size, what it is)], the largest first, none inside another."""
	models = os.path.join(dataDir, "models") if dataDir else ""
	found, seen = [], []
	top = sorted(((size, full) for size, full in sizes.values() if os.path.dirname(full) == home), reverse=True)
	for _size, full in top[:3 * NAMED]:
		full = _drill(sizes, full)
		if any(full == one or full.startswith(one + os.sep) for one in seen):
			continue
		seen.append(full)
		shown = " in ".join(reversed(os.path.relpath(full, home).split(os.sep)))
		found.append((sizes[full][0], "VisionClaw's local AI models; to remove one, open VisionClaw's settings and choose Manage models"
			if models and (full == models or full.startswith(models + os.sep) or models.startswith(full + os.sep)) else f"the folder {shown}"))
	return sorted(found, reverse=True)[:NAMED]


def report(home, dataDir="", cancel=None, drives=facts.drives, trash=programs.trashInfo):
	"""What takes the room, in sentences. Raises InterruptedError where it was stopped."""
	lines = []
	for folder, label, free, total in drives():
		name = "The system's drive" if folder == "/" else f"The drive {label or os.path.basename(folder) or folder}"
		lines.append(f"{name} has {computer.sizeText(free)} free of {computer.sizeText(total)}, {round(100 * free / total)} percent free.")
	sizes, measured, denied = diskspace.scan(home, cancel)
	lines.append(f"Your home folder holds {computer.sizeText(measured)}.")
	found = largest({os.path.normpath(full): (size, os.path.normpath(full)) for size, full in sizes.values()}, os.path.normpath(home), dataDir)
	if found:
		lines.append("The largest things in it:")
		lines.extend(f"{number}. {what[0].upper()}{what[1:]}, {computer.sizeText(size)}." for number, (size, what) in enumerate(found, 1))
	if denied:
		lines.append(f"{computer.many(denied, 'place')} in it could not be read.")
	try:
		count, size = trash()
	except OSError:
		count = size = 0
	if count:
		lines.append(f"The trash holds {computer.many(count, 'item')}, {computer.sizeText(size)}; to empty it, say: empty the trash.")
	if os.path.isdir("/nix/store"):
		lines.append("The programs of the system are in /nix/store; the system itself clears old versions of them, and VisionClaw deletes nothing there.")
	return "\n".join(lines)
