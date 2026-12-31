# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - what can be opened, and opening it: the programs of the applications menu (.desktop files, "Desktop
# Entry Specification", specifications.freedesktop.org/desktop-entry-spec), the user's own folders (user-dirs.dirs, which
# xdg-user-dirs writes), the places and settings of the desktop, and the trash ("The FreeDesktop.org Trash specification").
# Nothing here needs Linda, and nothing is run by looking.

import configparser
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import time
import urllib.parse

from ..claw import computer, debuglog, host

OPEN_SECONDS = 15
MOST_PROGRAMS = 3000
_CODES = re.compile(r"%(.)")
_menu = {}
_VARIABLE = re.compile(r'^\s*XDG_([A-Z]+)_DIR="(.*)"\s*$', re.MULTILINE)

# Places and settings of the desktop: (id, name, kind, what is opened, other words). What is opened is a target of open_():
# "folder:<name of a user folder>", "uri:<address>" or "any:<ids of .desktop files, the first that is installed>".
_CONTROL = "mate-control-center gnome-control-center org.gnome.Settings systemsettings cinnamon-settings xfce-settings-manager"
PLACES = (
	("recycle-bin", "Trash", computer.PLACE, "uri:trash:///", ("trash can", "recycle bin", "wastebasket", "deleted files", "bin")),
	("desktop", "Desktop folder", computer.PLACE, "folder:desktop", ("desktop", "my desktop")),
	("documents", "Documents", computer.PLACE, "folder:documents", ("my documents", "documents folder", "document folder")),
	("downloads", "Downloads", computer.PLACE, "folder:downloads", ("my downloads", "downloads folder", "download folder")),
	("pictures", "Pictures", computer.PLACE, "folder:pictures", ("my pictures", "pictures folder", "photos folder", "my photos")),
	("music", "Music", computer.PLACE, "folder:music", ("my music", "music folder")),
	("videos", "Videos", computer.PLACE, "folder:videos", ("my videos", "videos folder", "video folder")),
	("home", "Your home folder", computer.PLACE, "folder:home", ("home folder", "user folder", "my user folder", "my files", "file manager",
		"files", "file explorer")),
	("task-manager", "System monitor", computer.TOOL, "any:mate-system-monitor org.gnome.SystemMonitor gnome-system-monitor "
		"org.kde.plasma-systemmonitor org.kde.ksysguard", ("task manager", "the task manager", "system monitor")),
	("notepad", "Text editor", computer.TOOL, "any:pluma org.gnome.gedit org.gnome.TextEditor org.kde.kwrite org.kde.kate mousepad "
		"xed", ("notepad", "a text editor")),
	("calculator", "Calculator", computer.TOOL, "any:mate-calc org.gnome.Calculator org.kde.kcalc galculator", ("the calculator",)),
	("command-prompt", "Terminal", computer.TOOL, "any:mate-terminal org.gnome.Terminal org.gnome.Console org.kde.konsole xfce4-terminal "
		"kitty Alacritty xterm", ("terminal", "command line", "command prompt", "console", "shell")),
	("settings", "System settings", computer.SETTING, "any:" + _CONTROL.replace("mate-control-center", "matecc mate-control-center"),
		("settings", "the settings", "windows settings", "system settings", "control panel", "control center", "computer settings", "preferences")),
	("settings-sound", "Sound settings", computer.SETTING, "any:mate-volume-control gnome-sound-panel kcm_pulseaudio org.pulseaudio.pavucontrol "
		"pavucontrol", ("sound", "audio settings", "volume settings", "volume mixer")),
	("settings-bluetooth", "Bluetooth settings", computer.SETTING, "any:blueman-manager gnome-bluetooth-panel kcm_bluetooth", ("bluetooth",
		"bluetooth devices")),
	("settings-network", "Network settings", computer.SETTING, "any:nm-connection-editor gnome-network-panel kcm_networkmanagement",
		("network settings", "internet settings", "wifi settings", "wi fi settings", "wireless settings", "wifi", "wi fi")),
	("settings-display", "Display settings", computer.SETTING, "any:mate-display-properties gnome-display-panel kcm_kscreen", ("display",
		"screen settings", "monitor settings")),
	("settings-printers", "Printers", computer.SETTING, "any:system-config-printer gnome-printers-panel kcm_printer_manager",
		("printer settings", "printers and scanners")),
	("settings-mouse", "Mouse settings", computer.SETTING, "any:mate-settings-mouse gnome-mouse-panel kcm_mouse", ("touchpad settings",)),
	("settings-typing", "Keyboard settings", computer.SETTING, "any:mate-keyboard gnome-keyboard-panel kcm_keyboard", ("typing settings",)),
	("settings-personalization", "Appearance settings", computer.SETTING, "any:mate-appearance-properties gnome-background-panel kcm_lookandfeel",
		("personalization", "themes", "wallpaper", "desktop background", "background settings")),
	("settings-power", "Power settings", computer.SETTING, "any:mate-power-preferences gnome-power-panel kcm_powerdevilprofilesconfig",
		("sleep settings", "battery settings", "power and sleep settings")),
	("sona-manager", "Sona Manager", computer.TOOL, "any:sona-manager", ("software", "installed programs", "installed apps")),
)


def _absolute(name, usual):
	value = os.environ.get(name) or ""
	return value if os.path.isabs(value) else usual


def dataDirs():
	"""Where .desktop files are looked for, the user's own first."""
	home = os.path.expanduser("~")
	user = os.environ.get("USER") or os.path.basename(home)
	found = [_absolute("XDG_DATA_HOME", os.path.join(home, ".local", "share"))]
	found += [folder for folder in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":") if os.path.isabs(folder)]
	# A program started by the session before the login finished may not have these in its environment yet.
	found += [os.path.join(home, ".nix-profile", "share"), f"/etc/profiles/per-user/{user}/share", "/run/current-system/sw/share",
		os.path.join(home, ".local", "share", "flatpak", "exports", "share"), "/var/lib/flatpak/exports/share"]
	return list(dict.fromkeys(os.path.normpath(folder) for folder in found))


def _languages():
	"""The ends a localized key may have, the closest first: "de_AT", "de"."""
	for name in ("LC_ALL", "LC_MESSAGES", "LANG"):
		value = (os.environ.get(name) or "").split(".")[0].split("@")[0]
		if value:
			return [value, value.split("_")[0]] if "_" in value else [value]
	return []


def readEntry(path):
	"""The [Desktop Entry] of a .desktop file as a dictionary, or None where it is none."""
	parser = configparser.RawConfigParser(strict=False, delimiters=("=",), comment_prefixes=("#",), interpolation=None)
	parser.optionxform = str
	try:
		with open(path, encoding="utf-8", errors="replace") as f:
			parser.read_file(f)
		return dict(parser["Desktop Entry"])
	except (OSError, configparser.Error, KeyError):
		return None


def _localized(entry, key):
	for language in _languages():
		if entry.get(f"{key}[{language}]"):
			return entry[f"{key}[{language}]"].strip()
	return (entry.get(key) or "").strip()


def _yes(entry, key):
	return (entry.get(key) or "").strip().lower() == "true"


def _shownHere(entry):
	desktops = [name for name in (os.environ.get("XDG_CURRENT_DESKTOP") or "").split(":") if name]
	only = [name for name in (entry.get("OnlyShowIn") or "").split(";") if name]
	never = [name for name in (entry.get("NotShowIn") or "").split(";") if name]
	if desktops and only and not set(desktops) & set(only):
		return False
	return not set(desktops) & set(never)


def _files(folder):
	"""(the file's id, its path) of the .desktop files in a data folder's applications."""
	root = os.path.join(folder, "applications")
	for place, _folders, names in os.walk(root, followlinks=True):
		for name in sorted(names):
			if name.endswith(".desktop"):
				path = os.path.join(place, name)
				yield os.path.relpath(path, root).replace(os.sep, "-")[:-len(".desktop")], path


def entries(folders=None):
	"""{id: (path, entry)} of every program, the user's own file of an id before the system's. A file that says it is
	hidden takes the program away, as the specification says; one that is only not shown in the menu stays, marked."""
	found = {}
	for folder in folders if folders is not None else dataDirs():
		for ident, path in _files(folder):
			if ident in found or len(found) >= MOST_PROGRAMS:
				continue
			entry = readEntry(path)
			if entry is not None and (entry.get("Type") or "Application").strip() == "Application":
				found[ident] = (path, entry)
	return {ident: (path, entry) for ident, (path, entry) in found.items() if not _yes(entry, "Hidden")}


def programs(folders=None):
	"""The programs of the applications menu: (name, path of the .desktop file, other words people use for it)."""
	found = []
	for _ident, (path, entry) in entries(folders).items():
		name = _localized(entry, "Name")
		if not name or _yes(entry, "NoDisplay") or not _shownHere(entry):
			continue
		tried = (entry.get("TryExec") or "").strip()
		if tried and not (shutil.which(tried) or host.program(os.path.basename(tried))):
			continue
		words = [_localized(entry, "GenericName"), (entry.get("Name") or "").strip()]
		found.append((name, path, tuple(dict.fromkeys(word for word in words if word and word != name))))
	return sorted(found, key=lambda program: program[0].lower())


def opensWindow(command):
	"""Whether a command is that of a program of the applications menu which has a window of its own."""
	if _menu.get("until", 0) < time.monotonic():
		_menu["names"] = {next(iter(os.path.basename(part) for part in commandOf(path, entry) if "=" not in part and part != "env"), "") for path, entry in entries().values() if not _yes(entry, "Terminal")}
		_menu["until"] = time.monotonic() + 60
	return command in _menu["names"]


def isConsole(path):
	"""Whether a program is one for the command line: it can be run, and the applications menu has no window of its name."""
	try:
		with open(path, "rb") as f:
			return f.read(4)[:2] in (b"\x7fE", b"#!") and os.access(path, os.X_OK) and not opensWindow(os.path.basename(path))
	except OSError:
		return False


def userFolders():
	"""The user's own folders by the names of computer.FOLDERS, as xdg-user-dirs keeps them."""
	home = os.path.expanduser("~")
	usual = {"desktop": "Desktop", "documents": "Documents", "downloads": "Downloads", "pictures": "Pictures", "music": "Music",
		"videos": "Videos"}
	named = {}
	try:
		with open(os.path.join(_absolute("XDG_CONFIG_HOME", os.path.join(home, ".config")), "user-dirs.dirs"), encoding="utf-8") as f:
			for name, value in _VARIABLE.findall(f.read()):
				value = value.replace("$HOME", home, 1) if value.startswith("$HOME") else value
				named[{"DOWNLOAD": "downloads"}.get(name, name.lower())] = os.path.normpath(value)
	except OSError:
		pass
	found = {}
	for name, folder in usual.items():
		path = named.get(name)
		# A folder set to the home folder itself means that there is none of this kind.
		found[name] = path if path and os.path.isabs(path) and path != os.path.normpath(home) else os.path.join(home, folder)
	return found


def toUri(path):
	return "file://" + urllib.parse.quote(os.path.abspath(path))


def fromUri(text):
	"""The path in a file: address, or ""."""
	parts = urllib.parse.urlsplit(str(text or "").strip())
	if parts.scheme != "file" or parts.netloc not in ("", "localhost"):
		return ""
	return urllib.parse.unquote(parts.path)


def commandOf(path, entry):
	"""The command of a .desktop file as a list, without the places for files (its codes %f, %u and so on), or []."""
	try:
		parts = shlex.split((entry.get("Exec") or "").replace("\\\\", "\\"))
	except ValueError:
		return []
	found = []
	for part in parts:
		if part in ("%f", "%F", "%u", "%U", "%d", "%D", "%n", "%N", "%v", "%m"):
			continue
		if part == "%i":
			found += ["--icon", entry["Icon"]] if entry.get("Icon") else []
			continue
		name = _localized(entry, "Name")
		found.append(_CODES.sub(lambda code: {"%": "%", "c": name, "k": path}.get(code.group(1), ""), part))
	return found


def start(command, folder=None):
	"""Start a program that goes on by itself: it is no part of Linda's session, and Linda ending does not end it."""
	debuglog.log("computer", f"Starting {command[0]}.")
	subprocess.Popen(command, cwd=folder or os.path.expanduser("~"), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
		start_new_session=True)


def _asked(command):
	"""Run one of the desktop's own openers, which ends when the thing was handed on. Raises OSError with what it said."""
	# A file and no pipe: the program that was opened keeps what its opener wrote to, and a pipe would end only with it.
	with tempfile.TemporaryFile() as out:
		try:
			done = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=out, stderr=out, timeout=OPEN_SECONDS, start_new_session=True)
		except subprocess.TimeoutExpired:
			return  # it went on running with what it opened, as some openers do
		if done.returncode != 0:
			out.seek(0)
			said = " ".join(out.read(4000).decode("utf-8", "replace").split())
			raise OSError(said or f"The desktop did not open it (the answer was {done.returncode}).")


def launchEntry(path):
	"""Start the program of a .desktop file as the applications menu does."""
	entry = readEntry(path)
	if entry is None:
		raise OSError("The file that starts this program could not be read.")
	opener = host.program("gio")
	if opener:
		_asked([opener, "launch", path])
		return
	command = commandOf(path, entry)
	if not command:
		raise OSError("The file that starts this program does not say how.")
	if _yes(entry, "Terminal"):
		raise OSError("This program runs in a terminal, and nothing here can open one for it.")
	start(command, (entry.get("Path") or "").strip() or None)


class NotOpened(OSError):
	"""The desktop did not open something, as where it has no program for that kind of file: with a whole sentence for the user."""


def openUri(address):
	"""Open a file, a folder or an address with the program the user chose for it. Raises NotOpened with what the desktop said."""
	for name, arguments in (("gio", ["open"]), ("xdg-open", [])):
		opener = host.program(name)
		if opener:
			try:
				_asked([opener] + arguments + [address])
			except OSError as e:
				if str(address).lower().startswith(("http://", "https://")):
					raise NotOpened(f"This computer's desktop did not open the web address: is a browser installed, and set to open web addresses? It said: {e}") from None
				raise NotOpened(f"This computer's desktop did not open {address}: is a program set to open things of this kind? It said: {e}") from None
			return
	raise NotOpened("Neither gio nor xdg-open is on this computer, and one of them is needed to open things.")


def open_(target):
	"""Open what a thing of places() or of this computer names. Raises OSError with a whole sentence."""
	kind, _colon, rest = str(target).partition(":")
	if kind == "folder" and rest:
		path = os.path.expanduser("~") if rest == "home" else userFolders()[rest]
		if not os.path.isdir(path):
			raise OSError(f"There is no folder {path}.")
		openUri(path)
	elif kind == "uri" and rest:
		openUri(rest)
	elif kind == "any" and rest:
		have = entries()
		for ident in rest.split():
			if ident in have:
				launchEntry(have[ident][0])
				return
		raise OSError("No program for it is installed on this computer.")
	elif str(target).endswith(".desktop"):
		launchEntry(target)
	else:
		openUri(target)


def placesHere():
	"""The places and settings of PLACES, as computer.places() gives those of Windows; what no installed program opens is
	left out, so that it is never offered."""
	have = entries()
	found = []
	for ident, name, kind, target, words in PLACES:
		if target.startswith("any:") and not any(one in have for one in target[len("any:"):].split()):
			continue
		found.append((ident, name, kind, target, words))
	return tuple(found)


# --- The trash ---

def trashDirs():
	"""The trash folders of this user: the one in the home, and one at the top of each other drive that has one."""
	from . import facts
	found = [os.path.join(_absolute("XDG_DATA_HOME", os.path.join(os.path.expanduser("~"), ".local", "share")), "Trash")]
	user = str(os.getuid())
	for top, *_rest in facts.mounts():
		for path in (os.path.join(top, ".Trash", user), os.path.join(top, f".Trash-{user}")):
			# A trash folder that is a link is not used ("the implementation MUST NOT follow it").
			if os.path.isdir(os.path.join(path, "files")) and not os.path.islink(path) and not os.path.islink(os.path.dirname(path)):
				found.append(path)
	return [path for path in dict.fromkeys(found) if os.path.isdir(os.path.join(path, "files")) and not os.path.islink(os.path.join(path, "files"))]


def _size(path, until):
	if os.path.islink(path) or not os.path.isdir(path):
		return os.lstat(path).st_size
	total = 0
	for folder, _folders, names in os.walk(path):
		if time.monotonic() > until:
			break
		for name in names:
			try:
				total += os.lstat(os.path.join(folder, name)).st_size
			except OSError:
				pass
	return total


def trashInfo(seconds=10):
	"""(how many things are in the trash, their size in bytes). Only looks."""
	count = size = 0
	until = time.monotonic() + seconds
	for trash in trashDirs():
		for item in os.scandir(os.path.join(trash, "files")):
			count += 1
			try:
				size += _size(item.path, until)
			except OSError:
				pass
	return count, size


def trash(path):
	"""Move a file or folder to the trash, from where it can be brought back. Never deletes: where the desktop cannot put it
	in the trash, it stays where it is and OSError says why."""
	mover = host.program("gio")
	if not mover:
		raise OSError("The program gio is needed to move something to the trash, and it is not installed.")
	done = subprocess.run([mover, "trash", "--", os.path.abspath(path)], stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
	if done.returncode != 0:
		said = " ".join(done.stderr.decode("utf-8", "replace").split())
		raise OSError(f"It was not moved to the trash. {said}".strip())


def _delete(path):
	"""Delete one thing for good; what a link leads to is never touched. A folder that may not be written is made writable first."""
	if os.path.islink(path) or not os.path.isdir(path):
		os.unlink(path)
		return
	for folder, _folders, _names in os.walk(path):
		os.chmod(folder, 0o700)
	shutil.rmtree(path)


def emptyTrash():
	"""Empty the trash, for good: exactly the folders trashInfo counted. The user was asked by VisionClaw. Not by gio: it can
	do that only where the desktop's own service for trash:/// (gvfs) runs, which it does not in every session."""
	failed = []
	for trash in trashDirs():
		for item in list(os.scandir(os.path.join(trash, "files"))):
			try:
				_delete(item.path)
				os.unlink(os.path.join(trash, "info", item.name + ".trashinfo"))
			except FileNotFoundError:
				pass  # something without a note of where it was
			except OSError as e:
				debuglog.log("computer", f"One thing in the trash could not be deleted: {e}")
				failed.append(item.name)
		try:
			os.unlink(os.path.join(trash, "directorysizes"))  # only what the desktop remembers of the sizes of folders that are gone
		except OSError:
			pass
	if failed:
		raise OSError(f"{computer.many(len(failed), 'thing')} in the trash could not be deleted, the first is {failed[0]}. The rest of the trash is empty.")


def recent(name):
	"""The newest file of this name among those the user opened lately, from the list the desktop's programs keep
	(recently-used.xbel, "Desktop Bookmark Specification"), or None."""
	import xml.etree.ElementTree
	path = os.path.join(_absolute("XDG_DATA_HOME", os.path.join(os.path.expanduser("~"), ".local", "share")), "recently-used.xbel")
	try:
		if os.path.getsize(path) > 20 * 2 ** 20:
			return None
		marks = xml.etree.ElementTree.parse(path).getroot().iter("bookmark")
		found = [(mark.get("visited") or mark.get("modified") or "", fromUri(mark.get("href"))) for mark in marks]
	except (OSError, xml.etree.ElementTree.ParseError):
		return None
	found = [(when, file) for when, file in found if os.path.basename(file) == name and os.path.isfile(file)]
	return max(found)[1] if found else None
