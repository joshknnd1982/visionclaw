# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - Goose from the fork of VisionClaw's owner, joshknnd1982/goose: the Goose of its makers, told that everything it makes has to work with a screen reader and the keyboard. The owner on
# 2026-12-24: "visionclaw plus goose must always check to see if goose is really installed. if so, user request continues. if not, visionclaw sets up goose for user from my github fork."
#
# Its release is a zip file and no installer: it is downloaded from that one address, held against the size and the SHA-256 pinned here, unpacked beside the place where Goose's own installer puts it, tried
# there, and only then put in that place. Nothing is started as administrator, and Windows' list of installed programs is not changed. Whoever calls this has asked (goosetools.py).
#
# Read on 2026-12-24 with GitHub's API and in the zip's own list of files: 97 entries, all in the folder Goose, 606,766,238 bytes unpacked; goose.exe in it is built from the fork and not signed.
# For a newer release read them again, never write them from memory. No NVDA dependencies.

import os
import shutil
import stat
import time
import zipfile

from . import goose

FORK = {
	"id": "goose", "name": "Goose, accessibility first", "source": "joshknnd1982/goose", "version": "1.64.0", "release": "accessible-1.64.0-1",
	"publisher": "Josh Kennedy, who makes VisionClaw", "licence": "the Apache License 2.0", "size": 243855594,
	"url": "https://github.com/joshknnd1982/goose/releases/download/accessible-1.64.0-1/Goose-win32-x64-accessible.zip",
	"sha256": "b7dbc17270ffb4fa12f193e07944ffede45e8c35a49d289bdb0f1292b93b9f14",
}
# The only servers the file may come from, also after a redirect.
HOSTS = ("github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com")
UNPACKED_BYTES = 606766238
TOP, PROGRAM = "Goose", os.path.join("resources", "bin", "goose.exe")
# What the installer of Goose's makers leaves beside it, so that Windows can take it away.
UNINSTALLER = "Uninstall Goose.exe"
MOST_FILES, MOST_BYTES = 2000, 2 * 2 ** 30
# Folders of VisionClaw's own beside Goose's: the new one until it was tried, and the one that is replaced until the new one is in its place.
NEW, OLD = ".visionclaw-new", ".visionclaw-old"
HOLD_SECONDS = 10


class ForkError(Exception):
	"""It could not be done; the message is a sentence for the user, without its first capital."""


class Stopped(Exception):
	"""The user stopped it."""


def question(gitHere=True, broken=False, where=""):
	"""Before Goose is set up from the fork: every fact and every change, by plain code."""
	return "\n".join((
		f"Set up Goose, version {FORK['version']}? Goose is an AI agent that writes and changes programs in a folder on this computer. VisionClaw hands it tasks, asks you before it does anything that matters, and says what it did.",
		f"Where it comes from: VisionClaw downloads it from github.com/{FORK['source']}, the page of {FORK['publisher']}, {goose.megabytes(FORK['size'])}, and checks that it arrived whole. It is the Goose of the Agentic AI "
		"Foundation with one change: it tells its model that everything it makes has to work with a screen reader and the keyboard. It is free, under " + FORK["licence"] + ". Its program is not signed, so Windows does not know who made it.",
		f"What it changes: it is put into {where or goose.folder()}, for you only, takes about {goose.megabytes(UNPACKED_BYTES)}, and gets a Start menu entry. " + (
			"The Goose that is there now and does not start is taken away. " if broken else "") + "It needs no administrator rights.",
		goose.SETS, goose.SENT,
		("" if gitHere else "Git, which gives you the way back from what Goose changes, is not on this computer; VisionClaw asks about it next.")
		+ " To remove Goose later, say: remove Goose. Your project folders and Goose's own record of its sessions stay.",
	)).replace("\n ", "\n")


def _check(cancel):
	if cancel is not None and cancel.is_set():
		raise Stopped()


def entries(archive):
	"""The files of the zip as [(entry, its path below Goose's folder)], or ForkError where it is laid out in another way than was read."""
	found, whole = [], 0
	for item in archive.infolist():
		parts = item.filename.replace("\\", "/").split("/")
		if parts[0] != TOP or any(part in ("", ".", "..") or ":" in part for part in parts[1:-1]) or parts[-1] in (".", "..") or ":" in parts[-1] or stat.S_ISLNK(item.external_attr >> 16):
			raise ForkError("the download is packed in a way VisionClaw does not know")
		whole += item.file_size
		if parts[-1]:
			found.append((item, os.path.join(*parts[1:])))
	if len(found) > MOST_FILES or whole > MOST_BYTES or PROGRAM.lower() not in (path.lower() for _item, path in found):
		raise ForkError("the download is packed in a way VisionClaw does not know")
	return found


def unpack(path, to, cancel=None, progress=None):
	"""Unpack the zip into the folder to, which must not be there. progress(done, all): in bytes."""
	try:
		with zipfile.ZipFile(path) as archive:
			files, done = entries(archive), 0
			whole = sum(item.file_size for item, _name in files)
			for item, name in files:
				_check(cancel)
				target = os.path.join(to, name)
				os.makedirs(os.path.dirname(target), exist_ok=True)
				with archive.open(item) as source, open(target, "xb") as f:
					for block in iter(lambda: source.read(1 << 20), b""):
						_check(cancel)
						f.write(block)
						done += len(block)
						if progress is not None:
							progress(done, whole)
	except (zipfile.BadZipFile, EOFError, NotImplementedError, RuntimeError) as e:
		raise ForkError(f"the download could not be unpacked ({e})")


def _rename(was, to, cancel=None):
	"""Windows' virus scanner may still be reading what was just written: tried again for a moment."""
	end = time.monotonic() + HOLD_SECONDS
	while True:
		try:
			return os.rename(was, to)
		except PermissionError:
			if time.monotonic() >= end:
				raise
			_check(cancel)
			time.sleep(0.5)


def put(new, place, cancel=None):
	"""The folder new takes the place of Goose's. What was there is taken away once it is; where it cannot be moved, all stays as it was."""
	old = place + OLD
	shutil.rmtree(old, ignore_errors=True)
	there = os.path.lexists(place)
	if there:
		try:
			_rename(place, old, cancel)
		except OSError:
			raise ForkError("the Goose that is there is in use. Close Goose's window and say it again")
	try:
		_rename(new, place, cancel)
	except (OSError, Stopped) as e:
		if there:
			os.rename(old, place)
		if isinstance(e, Stopped):
			raise
		raise ForkError(f"Windows did not let it be put into its folder ({e})")
	shutil.rmtree(old, ignore_errors=True)


def takeAway(place):
	"""Goose's folder deleted, whole or not at all. ForkError where it is in use."""
	old = place + OLD
	shutil.rmtree(old, ignore_errors=True)
	try:
		os.rename(place, old)
	except OSError:
		raise ForkError("Goose is still in use. Close its window and say it again")
	shutil.rmtree(old, ignore_errors=True)
