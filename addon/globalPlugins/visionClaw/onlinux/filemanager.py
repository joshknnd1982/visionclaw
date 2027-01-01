# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - the file the user is on in a file manager, and the folder it shows. Windows says both of its File
# Explorer; no file manager of Linux says them. But each of them asks the kernel to be told of changes in the folders it
# shows (inotify), and the kernel says in /proc which folders these are, by their numbers on the drive (inotify(7),
# proc_pid_fdinfo(5)). So the folder is found by its number, starting in the user's own folders, and the name the screen
# reader says is that of the file in it. Nothing is asked of the file manager, and nothing of it is changed.
#
# Sona Files, Sona's own, says it: the line above its list is the folder's name and its whole path (show_line, arrive and
# show_found in sona-tools/sona-desktop of github.com/sona-linux/Sona, read on 2027-01-01). That line is read first there.

import collections
import os
import re
import time

from . import programs

_found = {}  # the last folder found, by its program and title: the next file is mostly in the same one
# So long a key press may wait for the folder to be found among all the others, and so long it is looked for a second one
# that would do as well.
SECONDS, SECOND = 0.6, 0.15
_FOLDER = re.compile(r"^inotify .*?\bino:([0-9a-f]+)", re.MULTILINE)
# Not the user's, and very many: the kernel's own, and the packages.
_NEVER = {"/proc", "/sys", "/dev", "/run", "/nix/store"}


def watched(pid):
	"""The numbers on their drives of the folders a program is told changes of."""
	found, base = set(), f"/proc/{int(pid)}"
	try:
		numbers = os.listdir(base + "/fd")
	except OSError:
		return found
	for number in numbers:
		try:
			if os.readlink(f"{base}/fd/{number}") != "anon_inode:inotify":
				continue
			with open(f"{base}/fdinfo/{number}", encoding="ascii", errors="replace") as f:
				found.update(int(one, 16) for one in _FOLDER.findall(f.read()))
		except OSError:
			continue
	return found


def _starts():
	home = os.path.expanduser("~")
	drives = os.path.join("/run/media", os.path.basename(home))
	return [home, *programs.userFolders().values(), drives, "/media", "/mnt", "/"]


def shown(pid, until):
	"""The paths of the folders a program is told changes of, those nearest to the user's own first. until: [the time it ends]."""
	numbers = watched(pid)
	if not numbers:
		return
	row, hidden, seen, given = collections.deque(), collections.deque(), set(), set()
	for start in _starts():
		try:
			start = os.path.realpath(start, strict=True)
			number = os.stat(start).st_ino
		except OSError:
			continue
		row.append(start)
		if number in numbers and start not in given:
			given.add(start)
			yield start
	while (row or hidden) and time.monotonic() < until[0]:
		folder = (row or hidden).popleft()
		if folder in seen or folder in _NEVER:
			continue
		seen.add(folder)
		try:
			with os.scandir(folder) as parts:
				parts = [(part.name, part.path, part.inode()) for part in parts if part.is_dir(follow_symlinks=False)]
		except OSError:
			continue
		for name, path, number in parts:
			(hidden if name.startswith(".") else row).append(path)
			if number in numbers and path not in given:
				given.add(path)
				yield path


def _within(folder, name):
	"""What in a folder a line of its list is about, or None. In a list with columns Linda says the others after the name."""
	parts = str(name or "").split("; ")
	for count in range(len(parts), 0, -1):
		said = "; ".join(parts[:count])
		if said not in ("", ".", "..") and "/" not in said and "\0" not in said:
			path = os.path.join(folder, said)
			if os.path.lexists(path):
				return path
	return None


def titled(folder, title):
	"""Whether a file manager's window has the title of this folder: its name, alone or before the program's."""
	name = os.path.basename(folder) or "/"
	if title == f"{name[:1].upper()}{name[1:]} - Files" or title == "Your home folder - Files" and folder == os.path.expanduser("~"):
		return True  # Sona Files
	return title == name or str(title or "").startswith((name + " - ", name + " \u2013 ", name + " \u2014 "))


# --- Sona Files ---

_TAB = re.compile(r"^Tab \d+ of \d+\. ")
_BACK = ". Backspace goes back to the folder."
# What has very many parts, and none of them is that line.
_LARGE = ("TABLE", "TREEVIEW", "LIST", "MENUBAR", "MENU", "POPUPMENU")


def sonaFolder(line, title):
	"""(the folder that the line above the list of Sona Files names, whether the list is what a search in it found), or None
	where it is another text. title: the window's, which begins with what the line begins with."""
	name, line = str(title or "").removesuffix(" - Files"), _TAB.sub("", str(line or ""))
	for between, after, found in ((": ", "", False), (" in ", _BACK, True)):
		if name and line.startswith(name + between + "/") and line.endswith(after):
			path = line[len(name + between):len(line) - len(after)]
			if os.path.isdir(path):
				return path, found
	return None


def _texts(window, most=60):
	"""What stands in a window, as the screen reader has it, from the outside in, without the lines of its lists."""
	row, seen = collections.deque([(window, 0)]), 0
	while row and seen < most:
		part, depth = row.popleft()
		inside = part.firstChild
		while inside and seen < most:
			seen += 1
			yield inside.name
			if depth < 5 and getattr(inside.role, "name", "") not in _LARGE:
				row.append((inside, depth + 1))
			inside = inside.next


def inSona(folder, found, said):
	"""The path of a line of the list of Sona Files or of Sona's Desktop, or None. It says ", picked" and ", shortcut" after a
	name, and where a search found it, ", in letters/old"."""
	said = str(said or "").removesuffix(", picked")
	tries = [(said, "")]
	if found:
		name, between, inside = said.rpartition(", in ")
		if between and ".." not in inside.split("/") and not inside.startswith("/"):
			tries.append((name, inside))
	for name, inside in tries:
		for name in (name, name.removesuffix(", shortcut"), name.removesuffix(", folder")):
			if name not in ("", ".", "..") and "/" not in name and "\0" not in name:
				path = os.path.join(folder, inside, name)
				if os.path.lexists(path):
					return path
	return None


def sona(window, said=""):
	"""(the folder a window of Sona Files shows, the path of the line said there), each None where it cannot be told."""
	title = window.name
	try:
		for text in _texts(window):
			where = sonaFolder(text, title)
			if where:
				return where[0], inSona(*where, said)
	except Exception:
		pass  # a window that is closing, or has changed
	# Another Sona Files than the one that was read: the folder by what the kernel says.
	path = folder(window.processID, title, str(said or "").removesuffix(", picked"))
	return path, inSona(path, False, said) if path else None


def folder(pid, title, name=""):
	"""The folder that the file manager's window with this title shows, or None. name: what the focus is on there."""
	last = _found.get((pid, title))
	try:
		if last and name and _within(last, name) and os.stat(last).st_ino in watched(pid):
			return last
	except OSError:
		pass
	path = _search(pid, title, name)
	_found.clear()
	if path:
		_found[pid, title] = path
	return path


def _search(pid, title, name):
	byBoth, byName, byTitle = [], [], []
	until = [time.monotonic() + SECONDS]
	for path in shown(pid, until):
		holds, called = bool(name and _within(path, name)), titled(path, title)
		if holds and called:
			byBoth.append(path)
			until[0] = min(until[0], time.monotonic() + SECOND)
		elif holds:
			byName.append(path)
		elif called:
			byTitle.append(path)
	# Two folders that would do are not chosen between: a wrong one would be taken for the right one.
	for found in (byBoth, byName, byTitle):
		if found:
			return found[0] if len(found) == 1 else None
	return None


def file(pid, title, name):
	"""The path of the file the focus is on in that window, or None; a folder is no file."""
	where = folder(pid, title, name) if name else None
	path = where and _within(where, name)
	return path if path and os.path.isfile(path) else None
