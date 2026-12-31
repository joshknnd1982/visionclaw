# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""What takes the room on a drive (disk_space), and deleting temporary files and saved downloads (clean_disk).

The measuring, the choosing of what may be deleted and the sentences are plain code (claw/diskspace.py). No model is
asked anything. Nothing is deleted without a question that names each place and its size, whatever the settings say.
"""
import os
import shutil

from .claw import diskspace, host
from .claw.task import SAY, STEP
from .claw.tools import STATE, VERBATIM


def systemRoot(environment=None):
	environment = environment if environment is not None else os.environ
	if host.LINUX:
		return os.path.expanduser("~")  # the drive of the user's own files
	return (environment.get("SystemDrive") or "C:") + "\\"


def register(add, plugin, text, mustAgree, binInfo, environment=None, usage=shutil.disk_usage):
	environment = environment if environment is not None else os.environ
	home = os.path.expanduser("~") if host.LINUX else environment.get("USERPROFILE", "")
	leftovers = diskspace.leftovers
	if host.LINUX:
		from .onlinux import room as onLinux
		leftovers = onLinux.leftovers

	def room(root):
		try:
			held = usage(root)
			return held.free, held.total, held.used
		except OSError:
			return None, None, None

	def cancellable(task, work):
		try:
			return work()
		except InterruptedError:
			task.check()
			raise

	def wholeReport(task, root, withSafe=True):
		"""Measures the drive and says what takes the room."""
		if host.LINUX:
			task.emit(STEP, _("Measuring your home folder. This can take a few minutes; NVDA+Alt+X stops it."))
			return cancellable(task, lambda: onLinux.report(home, plugin.dataDir, task.cancel, withSafe=withSafe))
		# Translators: Said when VisionClaw starts measuring a drive. {drive} is its letter, like C.
		task.emit(STEP, _("Measuring drive {drive}. This can take a few minutes; NVDA+Alt+X stops it.").format(drive=root[:1]))
		sizes, measured, _denied = cancellable(task, lambda: diskspace.scan(root, task.cancel))
		free, total, used = room(root)
		if total is None:
			return f"Windows did not say how large drive {root[:1]} is."
		onProfile = home[:1].lower() == root[:1].lower()
		found = None
		if withSafe:
			found = cancellable(task, lambda: diskspace.leftovers(diskspace.places(environment), home, task.cancel)) if onProfile else None
		mine = diskspace.choices(sizes, root, home, environment.get("APPDATA", ""), environment.get("LOCALAPPDATA", ""), plugin.dataDir)
		held = binInfo() if onProfile else None
		return diskspace.reportText(
			root, free, total, diskspace.parts(sizes, root, home), found, mine,
			binSize=held[1] if held and held[0] else None, unread=max(0, used - measured))

	def diskSpace(task, asked):
		return wholeReport(task, systemRoot() if host.LINUX else diskspace.driveOf(asked or task.request, systemRoot(environment)))

	add("disk_space",
		"measure the drive and say what takes the room on it: the big parts, the temporary files and saved downloads that "
		"are safe to delete, and the largest folders, each with what can be done about it; changes nothing",
		diskSpace, {"asked": text("what the user asked for, in their own words", maxLength=300, auto=True)},
		looks=True, title="Looking at what takes the room on your drive", tell=VERBATIM)

	def cleanDisk(task, asked):
		words = asked or task.request
		root = systemRoot() if host.LINUX else diskspace.driveOf(words, systemRoot(environment))
		both = diskspace.wish(words) == diskspace.BOTH
		# Translators: Said when VisionClaw starts looking for old temporary files before it asks about deleting them.
		task.emit(STEP, _("Looking for temporary files and saved downloads that can be deleted."))
		among = diskspace.asked(words, diskspace.places(environment))
		found = cancellable(task, lambda: leftovers(among, home, task.cancel))
		if not found:
			said = f"There are no temporary files or saved downloads older than {diskspace.DAYS} days to delete. Nothing was deleted."
			return said + ("\n" + wholeReport(task, root, withSafe=False) if both else "")
		# Always asked, whatever the settings say: what is deleted here cannot be brought back.
		mustAgree(diskspace.question(found))
		before = room(root)[0]
		# Translators: Said while VisionClaw deletes the temporary files the user agreed to.
		task.emit(STEP, _("Deleting. NVDA+Alt+X stops it."))
		freed, deleted, left = diskspace.delete(found, task.cancel)
		said = diskspace.doneText(root, freed, deleted, left, before, room(root)[0])
		if task.cancel.is_set():
			task.emit(SAY, said)
			task.check()
		if both:
			said += "\n" + wholeReport(task, root, withSafe=False)
		return said

	add("clean_disk",
		"delete old temporary files and the saved downloads programs keep, to free room on the drive; always asks first, "
		"naming each with its size; documents, pictures, music and programs are never touched",
		cleanDisk, {"asked": text("what the user asked for, in their own words", maxLength=300, auto=True)},
		changes=True, title="Freeing room on your drive", tell=VERBATIM, readback=STATE)
