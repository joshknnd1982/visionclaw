# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - what an ability (claw/psabilities.py) changes here, in the place of its PowerShell text. As on Windows:
# plain code says what will change, from what to what, and asks, whatever the settings say; it is done; it is looked at again;
# and what can be put back goes on the list of changes, so that "undo that" puts it back. Files are made and changed only in the
# user's own folders, and never over something that is there.
#
# A doing is a function doing(job, **the ability's values) that gives (what to say, [what changed], [the files it made]).
# job.agree(question) raises where the user says no, and then nothing was changed.

import os
import re
import shlex
import shutil
import signal
import time
import zipfile

from ..claw import changes, host, pocket
from ..claw.pocket import PocketError
from . import desktopsettings, looks, processes, programs

KIND = changes.ON_LINUX
UNDO = " To put it back, say: undo that."


def _asked(job):
	return f"You asked: {job.request}\n" if job.request else ""


# --- The desktop's settings ---

def _settings(job, label, pairs, was, now, more=""):
	"""Set some of the desktop's settings together. pairs: [(group, key, value)]; was, now: how the old and the new are said."""
	before = [(group, key, desktopsettings.read(group, key)) for group, key, _value in pairs]
	What = label[:1].upper() + label[1:]
	if all(old == value for (_group, _key, old), (_group2, _key2, value) in zip(before, pairs)):
		return f"{What} is {now} already, so nothing was changed.", [], []
	job.agree(f"{_asked(job)}Change {label} from {was} to {now}? VisionClaw keeps what it was, so it can be put back.")
	done = []
	try:
		for (group, key, value), old in zip(pairs, before):
			desktopsettings.write(group, key, value)
			done.append(old)
	except OSError as e:
		for group, key, old in reversed(done):
			desktopsettings.write(group, key, old)
		raise PocketError(str(e))
	job.plugin.changes.add(f"{KIND}setting", label, was, now, was, now, job.request, more={"keys": [[group, key, old, value] for (group, key, old), (_g, _k, value) in zip(before, pairs)]})
	return f"{What} was {was} and is now {now}.{' ' + more if more else ''}{UNDO}", [f"{What}: from {was} to {now}"], []


def _look(job, dark):
	was, theme = desktopsettings.look()
	name = "dark" if dark else "light"
	said = f"{'left to each program' if was is None else 'dark' if was else 'light'}, with the look {theme}"
	return _settings(job, "the look of windows, menus and programs", desktopsettings.lookValues(dark), said, name,
		"Some programs change at once, and some only after they are started again. Nothing changes for speech or braille.")


def showHidden(job):
	group, key = desktopsettings.hidden()
	return _settings(job, "showing hidden files in the file manager", [(group, key, True)], "off", "on", "A window of the file manager that is open may show them only after it is opened again.")


def repeatDelay(job, delay):
	return _settings(job, "the wait before a held key repeats", desktopsettings.repeatDelay(delay), f"{desktopsettings.repeat()[1]} milliseconds", f"{delay} milliseconds")


def repeatSpeed(job, speed):
	return _settings(job, "how often a held key repeats", desktopsettings.repeatRate(speed), f"{desktopsettings.repeat()[2]} times a second", f"{speed} times a second")


def pointerSpeed(job, speed):
	was = desktopsettings.mouse()[1]
	return _settings(job, "the speed of the mouse pointer", desktopsettings.pointer(speed), "the usual one" if was < 0 else f"{was:g}", f"{speed}")


def _buttons(job, swapped):
	names = ("the usual way round", "swapped, so that the right button is the main one")
	return _settings(job, "the way round of the mouse buttons", desktopsettings.buttons(swapped), names[bool(desktopsettings.mouse()[0])], names[swapped])


# --- Programs ---

# What every program needs, what gives speech, sound and the screen, and what looks after the session: never ended.
_NEVER = re.compile(
	r"linda|nvda|orca|systemd.*|init|dbus.*|xorg|x|xwayland|marco|metacity|mutter.*|gnome-shell.*|kwin.*|plasmashell|cinnamon.*|xfwm4|xfce4-session|openbox|sway|labwc|wayfire|sona-.*|linda-.*|mate-session|mate-panel|"
	r"gnome-session.*|lightdm.*|gdm.*|sddm.*|login|sshd|pipewire.*|wireplumber|pulseaudio|speech-dispatcher.*|sd_.*|espeak.*|at-spi.*|brltty|xbrlapi|dconf-service|gvfsd?.*|networkmanager|wpa_supplicant|polkit.*|"
	r"xdg-desktop-portal.*|llama-server|x-session.*|bash-session")
_END_SECONDS = 3


def endProgram(job, name):
	if _NEVER.fullmatch(str(name).strip().lower()):
		raise PocketError(f"VisionClaw does not end {'Linda' if str(name).lower() == 'nvda' else name}: the system, Linda or sound needs it.")
	found = processes.called(name, looks.ROOT)
	if not found:
		return f"No program called {name} is running.", [], []
	mine = set(processes.above(os.getpid(), looks.ROOT))
	me = next((process.user for process in [processes.one(os.getpid(), looks.ROOT)] if process), None)
	for process in found:
		if process.pid in mine or _NEVER.fullmatch(process.name.lower()):
			raise PocketError(f"VisionClaw does not end {process.name}: the system, Linda or sound needs it.")
	own = [process for process in found if process.user == me]
	if not own:
		raise PocketError(f"{name} was not started by you, so this account may not end it.")
	titles = [title for process in own for title in looks._windows().get(process.pid, ())]
	job.agree(f"{_asked(job)}End {own[0].name} at once" + (f", {len(own)} programs of that name" if len(own) > 1 else "") + (f"? Its windows: {'; '.join(titles)}. " if titles else "? ")
		+ "What was not saved in it is lost, and this cannot be undone.")
	for how in (signal.SIGTERM, getattr(signal, "SIGKILL", signal.SIGTERM)):
		for process in own:
			now = processes.one(process.pid, looks.ROOT)
			if now is not None and now.started == process.started and now.state != "Z":  # not another one that got its number since
				try:
					os.kill(process.pid, how)
				except ProcessLookupError:
					pass
		until = time.monotonic() + _END_SECONDS
		while time.monotonic() < until:
			left = [process for process in own if (now := processes.one(process.pid, looks.ROOT)) is not None and now.started == process.started and now.state != "Z"]
			if not left:
				return f"{own[0].name} is ended. Work in it that was not saved is lost.", [f"{own[0].name} was ended"], []
			time.sleep(0.1)
	raise PocketError(f"{own[0].name} was told to end, but it is still running.")


# Programs that run whatever they are given: what they would do cannot be said here. A command has its own way, which reads it.
_RUNS = re.compile(
	r"(?:ba|da|z|fi|k|c|tc|a)?sh|fish|nu|python[\d.]*|perl|ruby|node|deno|lua\w*|php|java|wine\S*|env|xargs|nice|nohup|setsid|timeout|watch|ssh|sftp|scp|rsync|curl|wget|dd|rm|mv|cp|shred|tee|tar|find|flatpak|gio|dbus-send|busctl|gdbus|"
	r"\S*term(?:inal)?\S*|kitty|alacritty|konsole|foot|kgx|ptyxis|ghostty|linda|orca", re.IGNORECASE)


def _mayStart(program):
	from . import goosehere
	name = os.path.basename(program)
	if _RUNS.fullmatch(processes.unwrapped(name)) or goosehere.LASTING.match(f"{name} "):
		raise PocketError(f"{name} can run or change anything it is told to, so VisionClaw does not start it this way. Say: run the command, and then the command itself.")
	if not programs.opensWindow(name):
		raise PocketError(f"{name} is a program of the command line and opens no window of its own. Say: run the command {name}, and what it is to get.")
	return name


def openWith(job, program, file):
	name = _mayStart(program)
	job.agree(f"{_asked(job)}Open {file} with {name}, the program at {program}?")
	programs.start([program, file], os.path.dirname(file))
	return f"{name} was started with {os.path.basename(file)}. Alt+Tab goes to its window if the focus is not there already.", [f"Started {name}"], []


def startWith(job, program, arguments):
	name = _mayStart(program)
	try:
		given = shlex.split(arguments)
	except ValueError:
		raise PocketError("The quotation marks in the argument do not come in pairs, so it cannot be handed to the program.")
	job.agree(f"{_asked(job)}Start {name}, the program at {program}, and hand it this, word for word: {arguments}? What it does with that is the program's own.")
	programs.start([program, *given])
	return f"{name} was started with {arguments}. Alt+Tab goes to its window if the focus is not there already.", [f"Started {name}"], []


# --- The clock and the formats ---

def _ofSystem(where, what):
	"""Said besides where the system's own list of settings holds it, as on Sona."""
	if host.program("sona-manager"):
		return f" On Sona this is one of the system's own settings: open Sona Manager, {where}, choose {what}, and Sona sets it for good after your password."
	return " On this system it is held by the list of the system's own settings, and is changed there." if os.path.exists("/etc/NIXOS") else ""


def setZone(job, zone):
	zone = " ".join(str(zone).split()).strip(" .,!?\"'")
	wanted = zone.replace(" ", "_").lower()
	known = looks.zones()
	fits = [name for name in known if name.lower() == wanted] or [name for name in known if name.lower().rpartition("/")[2] == wanted]
	if not fits:
		raise PocketError(f"There is no time zone called {zone}. Ask which time zones have a word in their name to hear them, such as: which time zones have London.")
	new, old = fits[0], looks.zoneName()
	if new == old:
		return f"The time zone is {new} already, so nothing was changed.", [], []
	job.agree(f"{_asked(job)}Set the computer's time zone from {old or 'one that is not known'} to {new}? The system may ask for your password.")
	said = looks.ran("timedatectl", "set-timezone", new, seconds=120)
	if said is None or said[0] != 0 or looks.zoneName() != new:
		raise PocketError("The time zone was not changed" + (f"; the system said: {said[2].rstrip('.')}." if said and said[2] else ".") + _ofSystem("Date and Time", "Time zone"))
	return f"The time zone was {old or 'not known'} and is now {new}. To put it back, set the one you had in the same way.", [f"The time zone: from {old} to {new}"], []


_FORMATS = ("LC_TIME", "LC_NUMERIC", "LC_MONETARY", "LC_MEASUREMENT", "LC_PAPER")


def setFormats(job, culture):
	code = str(culture).strip().replace("-", "_")
	if not re.fullmatch(r"[A-Za-z]{2,3}(?:_[A-Za-z]{2})?", code):
		raise PocketError(f"{culture} is not the code of a language and a country, such as en-GB.")
	language, _line, country = code.partition("_")
	code = language.lower() + (f"_{country.upper()}" if country else "")
	have = (looks.ran("locale", "-a") or (1, "", ""))[1].split()
	found = next((name for name in have if name.replace("-", "").lower() == f"{code}.utf8".lower()), "")
	where = _ofSystem("System", "Language and formats")
	if not found:
		raise PocketError(f"The formats of {culture} are not installed on this computer.{where}")
	name = found.partition(".")[0] + ".UTF-8"
	job.agree(f"{_asked(job)}Set how dates, times and numbers are written to those of {name}? The system may ask for your password. The language of programs stays as it is.")
	said = looks.ran("localectl", "set-locale", *(f"{one}={name}" for one in _FORMATS), seconds=120)
	if said is None or said[0] != 0:
		raise PocketError("The regional format was not changed" + (f"; the system said: {said[2].rstrip('.')}." if said and said[2] else ".") + where)
	return f"The regional format is now set to {name}. Programs use it after you have signed out and in again.", [f"The regional format: {name}"], []


# --- Files, in the user's own folders ---

def _new(job, path):
	if not job.mine(os.path.dirname(path)):
		raise PocketError(f"{path} is not in one of your own folders, so nothing is made there.")
	if os.path.lexists(path):
		raise PocketError(f"{path} is there already, and VisionClaw never writes over something.")


def _made(job, path, what):
	"""Looked at again, and put on the list of changes with what tells whether it was changed since."""
	try:
		facts = os.stat(path)
	except OSError:
		raise PocketError(f"{path} was to be made, but when its folder was looked at again it was not there.")
	where = os.path.dirname(path)
	job.plugin.changes.add(f"{KIND}made", what, "", path, "not there", where, job.request, more={"size": facts.st_size, "stamp": facts.st_mtime_ns, "folder": os.path.isdir(path)})
	return f"Made {what} in {where}", path


def pack(job, folder, archive):
	_new(job, archive)
	files, links = [], 0
	for where, folders, names in os.walk(folder):
		pocket._check(job.cancel)
		led = {name for name in names + folders if os.path.islink(os.path.join(where, name))}
		links += len(led)
		folders[:] = sorted(name for name in folders if name not in led)
		here = [os.path.join(where, name) for name in sorted(names) if name not in led and os.path.isfile(os.path.join(where, name))]
		files += here or ([] if folders else [where])  # an empty folder is packed too
	job.agree(f"{_asked(job)}Pack the folder {folder} into the new zip file {archive}? The folder stays as it is.")
	top, mine = os.path.dirname(folder), False
	try:
		with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED, strict_timestamps=False) as packed:
			mine = True
			for path in files:
				pocket._check(job.cancel)
				if os.path.abspath(path) != os.path.abspath(archive):
					packed.write(path, os.path.relpath(path, top))
	except FileExistsError:
		raise PocketError(f"{archive} is there already, and VisionClaw never writes over something.")
	except BaseException:
		if mine:
			os.remove(archive)  # begun here a moment ago, and not finished
		raise
	said, path = _made(job, archive, f"the zip file {os.path.basename(archive)}")
	count = sum(1 for one in files if os.path.isfile(one) and one != archive)
	return (f"Packed {count} {'file' if count == 1 else 'files'} into {os.path.basename(archive)}, in {os.path.dirname(archive)}." + (f" {links} {'link was' if links == 1 else 'links were'} left out." if links else "") + UNDO), [said], [path]


def writeNew(path, text):
	with open(path, "x", encoding="utf-8", newline="\n") as f:
		f.write(text)


def makeText(job, text, file):
	_new(job, file)
	job.agree(f"{_asked(job)}Make the text file {file} with this in it: {text}")
	writeNew(file, text + "\n")
	said, path = _made(job, file, f"the text file {os.path.basename(file)}")
	return f"{said}.{UNDO}", [said], [path]


def makeFolder(job, folder):
	_new(job, folder)
	job.agree(f"{_asked(job)}Make the folder {folder}?")
	os.mkdir(folder)
	said, path = _made(job, folder, f"the folder {os.path.basename(folder)}")
	return f"{said}.{UNDO}", [said], [path]


def copyFile(job, file, target):
	_new(job, target)
	job.agree(f"{_asked(job)}Copy {file} to {target}?")
	with open(file, "rb") as read, open(target, "xb") as write:
		shutil.copyfileobj(read, write)
	shutil.copystat(file, target)
	said, path = _made(job, target, f"the copy {os.path.basename(target)}")
	return f"{said}.{UNDO}", [said], [path]


def renameFile(job, file, name):
	if "/" in name or name in (".", ".."):
		raise PocketError("The new name must not have a folder in it.")
	new = os.path.join(os.path.dirname(file), name)
	_new(job, new)
	job.agree(f"{_asked(job)}Rename {file} to {name}?")
	os.rename(file, new)
	if os.path.exists(file) or not os.path.exists(new):
		raise PocketError(f"{file} was to be renamed, but when its folder was looked at again the names were as before.")
	job.plugin.changes.add("file:rename", f"the file {os.path.basename(file)}", file, new, os.path.basename(file), name, job.request)
	return f"{os.path.basename(file)} is now called {name}.{UNDO}", [f"Renamed {os.path.basename(file)} to {name}"], []


def appendLine(job, text, file):
	if not job.mine(file):
		raise PocketError(f"{file} is not in one of your own folders, so it is not changed.")
	if pocket.readText(file) is None:
		raise PocketError(f"{file} is not a text file, or it is very large.")
	job.agree(f"{_asked(job)}Add this line to the end of {file}: {text}")
	size = os.path.getsize(file)
	with open(file, "r+b") as f:
		f.seek(max(0, size - 1))
		added = (b"\n" if size and f.read(1) != b"\n" else b"") + (text + "\n").encode("utf-8")
		f.seek(size)
		f.write(added)
	if os.path.getsize(file) != size + len(added):
		raise PocketError(f"The line was to be added to {file}, but when the file was looked at again its size was not what it should be.")
	name = os.path.basename(file)
	job.plugin.changes.add(f"{KIND}added", f"the file {name}", "", file, "without the line", f"with this line at its end: {text}", job.request, more={"size": size, "added": added.decode("utf-8")})
	return f"The line is at the end of {name} now.{UNDO}", [f"Added a line to {name}"], []


def _onClipboard(job, text):
	import api
	try:
		job.onMain(lambda: api.copyToClip(text))
		return job.onMain(api.getClipData) == text
	except OSError:
		return False


def toClipboard(job, text):
	job.agree(f"{_asked(job)}Put this on the clipboard, in place of what is there: {text}")
	if not _onClipboard(job, text):
		raise PocketError("The text was to go on the clipboard, but when the clipboard was read again it had something else.")
	return "The text is on the clipboard now.", ["The clipboard has the text"], []


# --- Where what was found goes ---

def saveTable(job, table, file):
	_new(job, file)
	job.agree(f"{_asked(job)}Write what was found into the new file {file}?")
	writeNew(file, table)
	said, path = _made(job, file, f"the file {os.path.basename(file)}")
	return "What was found was written there as a table of text: the columns' names in the first line, then one line for each thing. " + f"{said}.{UNDO}", [said], [path]


def copyTable(job, table):
	job.agree(f"{_asked(job)}Put what was found on the clipboard, in place of what is there?")
	if not _onClipboard(job, table):
		raise PocketError("What was found was to go on the clipboard, but when the clipboard was read again it had something else.")
	return "What was found is on the clipboard now, as a table of text.", ["The clipboard has what was found"], []


DOINGS = {
	"dark-mode-on": lambda job: _look(job, True), "light-mode-on": lambda job: _look(job, False), "show-hidden-files": showHidden, "keyboard-repeat-delay": repeatDelay, "keyboard-repeat-speed": repeatSpeed,
	"mouse-pointer-speed": pointerSpeed, "swap-mouse-buttons": lambda job: _buttons(job, True), "unswap-mouse-buttons": lambda job: _buttons(job, False), "end-program": endProgram, "open-file-with": openWith,
	"start-with-arguments": startWith, "set-time-zone": setZone, "set-region-format": setFormats, "zip-files": pack, "make-text-file": makeText, "make-folder": makeFolder, "copy-file": copyFile,
	"rename-file": renameFile, "append-line": appendLine, "text-to-clipboard": toClipboard}
SINKS = {"save-as-file": saveTable, "list-to-clipboard": copyTable}


# --- Putting it back ---

def undo(plugin, change, confirm, agree):
	"""Put back what a doing changed (registered in plugin.undoers). Raises ToolError with what stands in the way."""
	from ..claw.tools import ToolError
	try:
		said = {"setting": _undoSetting, "made": _undoMade, "added": _undoAdded}[change["setting"].partition(":")[2]](change, confirm, agree)
	except OSError as e:
		raise ToolError(f"It could not be put back. {e}")
	if said[0]:
		plugin.changes.markUndone(change)
	return said[1]


def _undoSetting(change, confirm, _agree):
	keys, What = change["keys"], change["label"][:1].upper() + change["label"][1:]
	if all(desktopsettings.read(group, key) == old for group, key, old, _new in keys):
		return True, f"{What} is already {change['oldShown']}, as it was before VisionClaw changed it."
	since = any(desktopsettings.read(group, key) != new for group, key, _old, new in keys)
	confirm(f"Put {change['label']} back to {change['oldShown']}, as it was before VisionClaw changed it?" + (" It was changed once more since then." if since else ""))
	for group, key, old, _new_ in keys:
		desktopsettings.write(group, key, old)
	return True, f"{What} is {change['oldShown']} again."


def _undoMade(change, _confirm, agree):
	path, What = change["new"], change["label"][:1].upper() + change["label"][1:]
	try:
		facts = os.stat(path)
	except OSError:
		return True, f"{What} is no longer where VisionClaw made it, so there is nothing to put back."
	if change.get("folder"):
		if os.listdir(path):
			return False, f"{What} has something in it now, so it was left. To remove it, ask to delete it."
	elif (facts.st_size, facts.st_mtime_ns) != (change["size"], change["stamp"]):
		return False, f"{What} was changed after VisionClaw made it, so it was left. To remove it, ask to delete it."
	agree(f"Move {change['label']} to the trash? It can be brought back from there.")
	programs.trash(path)
	if os.path.exists(path):
		raise OSError(f"{What} is still there.")
	return True, f"Moved {change['label']} to the trash."


def _undoAdded(change, confirm, _agree):
	path, What = change["new"], change["label"][:1].upper() + change["label"][1:]
	added = change["added"].encode("utf-8")
	try:
		with open(path, "rb") as f:
			f.seek(change["size"])
			same = f.read() == added
	except OSError:
		return True, f"{What} is no longer there, so there is nothing to put back."
	if not same:
		return False, f"{What} was changed after VisionClaw added the line, so it was left as it is."
	confirm(f"Take the line VisionClaw added off the end of {change['label']} again?")
	os.truncate(path, change["size"])
	return True, f"{What} is as it was before the line was added."
