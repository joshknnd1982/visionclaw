# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - what takes the room on the drives (the tool disk_space): how full each drive is, the trash, the
# models of VisionClaw, and the largest folders of the user's own; and where the old temporary files and saved downloads lie
# that the tool clean_disk may delete after its question. This file only looks, and deletes nothing.

import os
import stat
import time

from ..claw import computer, diskspace
from . import facts, programs

NAMED = 8
# A folder is named where it holds the room itself: while one folder inside holds most of it, that one is.
_MOSTLY = 0.7


# Temporary files of everyone: only the user's own there are looked at.
SHARED = ("/tmp", "/var/tmp")


def places(environment=None):
	"""The fixed places whose old contents may be deleted, as diskspace.places() gives them on Windows."""
	environment = environment if environment is not None else os.environ
	home = environment.get("HOME") or os.path.expanduser("~")
	join, Place = os.path.join, diskspace.Place
	cache, data = environment.get("XDG_CACHE_HOME") or join(home, ".cache"), environment.get("XDG_DATA_HOME") or join(home, ".local", "share")
	temp = ("temp", "temporary", "junk", "leftover")
	return [
		Place("temp", "temporary files", SHARED[0], temp),
		Place("vartemp", "temporary files that outlast a restart", SHARED[1], temp),
		Place("thumbnails", "small pictures of files, which file managers make", join(cache, "thumbnails", "normal"), ("thumbnail", "cache")),
		Place("thumbnailsLarge", "larger pictures of files, which file managers make", join(cache, "thumbnails", "large"), ("thumbnail", "cache")),
		Place("pip", "Python's saved downloads", join(cache, "pip"), ("pip", "python", "cache")),
		Place("npm", "Node's saved downloads", join(home, ".npm", "_cacache"), ("npm", "node", "cache")),
		Place("nuget", "NuGet's saved web downloads", join(data, "NuGet", "http-cache"), ("nuget", "cache")),
		Place("go", "Go's build cache", join(cache, "go-build"), ("go build", "golang", "cache")),
		Place("cargo", "Rust's unpacked copies of libraries", join(home, ".cargo", "registry", "src"), ("rust", "cargo", "cache")),
	]


def held(root="/proc"):
	"""What the user's programs have open or work in now: whole paths. Linux would let it be deleted all the same."""
	found = set()
	try:
		processes = [name for name in os.listdir(root) if name.isdigit()]
	except OSError:
		return found
	for process in processes:
		folder = os.path.join(root, process)
		try:
			links = [os.path.join(folder, "fd", name) for name in os.listdir(os.path.join(folder, "fd"))]
		except OSError:
			continue  # another user's, whose files are not looked at
		for link in links + [os.path.join(folder, "cwd"), os.path.join(folder, "exe")]:
			try:
				found.add(os.readlink(link))
			except OSError:
				continue
		try:
			with open(os.path.join(folder, "maps"), encoding="utf-8", errors="replace") as f:
				found.update(line.split(None, 5)[5].strip() for line in f if line.count("/"))
		except (OSError, IndexError):
			continue
	return found


def _talks(path):
	"""Whether a file or folder is one that programs talk through (a socket or a pipe): it looks old while it is in use."""
	def one(info):
		return stat.S_ISSOCK(info.st_mode) or stat.S_ISFIFO(info.st_mode)
	try:
		if one(os.lstat(path)):
			return True
		for folder, _folders, files in os.walk(path):
			if any(one(os.lstat(os.path.join(folder, name))) for name in files):
				return True
	except OSError:
		return True  # what cannot be looked at stays
	return False


def _shared(place, cancel, limit):
	"""What of the user's own in a folder for everyone's temporary files is old."""
	items, size = [], 0
	try:
		info = os.lstat(place.path)
		# The folder itself must be the system's, in which nobody can put a thing in the place of somebody else's.
		if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or not info.st_mode & stat.S_ISVTX:
			return None
		names = os.listdir(place.path)
	except OSError:
		return None
	for name in names:
		full = os.path.join(place.path, name)
		try:
			info = os.lstat(full)
			if info.st_uid != os.getuid() or stat.S_ISLNK(info.st_mode):
				continue
			bytes_, newest = diskspace.measure(full, cancel)
		except OSError:
			continue
		if newest <= limit:
			items.append((full, bytes_))
			size += bytes_
	return diskspace.Leftovers(place, items, size) if items and size else None


def leftovers(among, home, cancel=None, now=None, days=None, inUse=None):
	"""What may be deleted in each place: as diskspace.leftovers, and nothing that a program has open or talks through."""
	days = diskspace.DAYS if days is None else days
	limit = (now if now is not None else time.time()) - days * 86400
	found = diskspace.leftovers([place for place in among if place.path not in SHARED], home, cancel, now, days)
	found = [group for group in (_shared(place, cancel, limit) for place in among if place.path in SHARED) if group] + found
	used = held() if inUse is None else inUse
	kept = []
	for group in found:
		items = [(path, size) for path, size in group.items if not any(one == path or one.startswith(path + os.sep) for one in used) and not _talks(path)]
		if sum(size for _path, size in items):
			kept.append(diskspace.Leftovers(group.place, items, sum(size for _path, size in items)))
	return kept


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


def report(home, dataDir="", cancel=None, drives=facts.drives, trash=programs.trashInfo, withSafe=True):
	"""What takes the room, in sentences; withSafe: also what may be deleted. Raises InterruptedError where it was stopped."""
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
	safe = leftovers(places(), home, cancel) if withSafe else []
	if withSafe:
		lines.append(diskspace.safeText(safe))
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
	if safe:
		lines.append("To delete what is safe, say: clean up my drive.")
	return "\n".join(lines)
