# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - what computertools.py has Windows do: opening things, the trash, facts about the computer, the open
# windows, the volume, and locking, sleeping, restarting and shutting down. Each function has the name, the arguments and
# the answer of the one it stands in for; computertools.py takes these on Linux.

import os
import socket
import subprocess
import time

import api

from ..claw import computer, debuglog, host
from . import appnames, facts, programs, x11
from .sound import setMute, setVolume  # noqa: F401
from .sound import volume as volumeNow  # noqa: F401

THINGS_SECONDS = 120
_things = {"at": 0.0, "found": []}
_MANY = 60


# --- Opening ---

def frontNow():
	"""The window in front as (its number, its name). Main thread."""
	window = api.getForegroundObject()
	try:
		ident = x11.front()
	except OSError:
		ident = None
	return ident, " ".join(str(getattr(window, "name", "") or "").split())


def shellOpen(target, arguments=None):
	"""Open a thing with the program the desktop has for it. arguments: for the program target names."""
	if arguments is not None:
		if not (os.path.isabs(target) and os.access(target, os.X_OK)):
			raise OSError(f"There is no program at {target}.")
		programs.start([target] + ([arguments] if isinstance(arguments, str) else list(arguments)))
		return
	programs.open_(target)


userFolders = programs.userFolders


def gather():
	"""Everything on this computer that can be opened by its name: the places and settings of the desktop, the programs of
	the applications menu, and what is on the desktop."""
	if _things["found"] and time.monotonic() - _things["at"] < THINGS_SECONDS:
		return _things["found"]
	found = computer.places()
	have = {computer.slug(item["name"]) for item in found}
	desktop = userFolders()["desktop"]
	try:
		names = sorted(os.listdir(desktop))
	except OSError:
		names = []
	for name in names:
		if name.startswith("."):
			continue
		path, shown = os.path.join(desktop, name), name
		if name.endswith(".desktop"):
			entry = programs.readEntry(path) or {}
			shown = entry.get("Name") or name[:-len(".desktop")]
		found.append(computer.thing("desktop", shown, computer.ON_DESKTOP, path))
		have.add(computer.slug(shown))
	for name, path, words in programs.programs():
		if computer.slug(name) not in have:
			have.add(computer.slug(name))
			found.append(computer.thing("program", name, computer.PROGRAM, path, words))
	_things["found"], _things["at"] = found, time.monotonic()
	return found


def browserPath(exe):
	"""Where a browser's program is, by the name of its file on Windows."""
	name = os.path.splitext(os.path.basename(str(exe)))[0].lower()
	for one in {"chrome": ("google-chrome-stable", "google-chrome", "chromium", "chromium-browser"), "msedge": ("microsoft-edge", "microsoft-edge-stable"),
			"firefox": ("firefox", "firefox-esr"), "brave": ("brave", "brave-browser")}.get(name, (name,)):
		path = host.program(one)
		if path:
			return path
	return None


# --- The trash ---

def binInfo():
	try:
		return programs.trashInfo()
	except OSError as e:
		debuglog.error("computer", "The trash could not be read", e)
		return None


emptyBin = programs.emptyTrash
recycle = programs.trash


# --- Facts about the computer ---

drives = facts.drives
memory = facts.memory
upSeconds = facts.upSeconds
programFile = facts.programFile


def systemDrive():
	"""(free bytes, total bytes) of the drive the user's files are on, or (None, None)."""
	import shutil
	try:
		usage = shutil.disk_usage(os.path.expanduser("~"))
		return usage.free, usage.total
	except OSError:
		return None, None


def processorText():
	return f"The processor is {facts.processorName() or 'not named by the system'}, with {computer.many(os.cpu_count() or 1, 'thread')}."


def networkText():
	said = "This computer is connected to a network." if facts.connected() else "This computer is not connected to a network."
	address = facts.address()
	if address:
		said += f" Its address on the network is {address}."
	return said + " Whether a website can be reached was not tried, because VisionClaw sends nothing by itself."


def systemText():
	return (
		f"This computer is called {socket.gethostname() or 'an unknown name'}. You are signed in as "
		f"{os.environ.get('USER') or 'an unknown user'}. The system is {facts.system()}, with the Linux kernel {facts.kernel()}.")


# --- The windows that are open ---

def openWindows():
	"""The windows the user can switch to, the one in front first. Raises x11.Unavailable, which says why, in Wayland."""
	found, active = x11.windows(_MANY)
	return [{"hwnd": ident, "title": title[:90], "app": appnames.filesApp(x11.programName(ident), title), "front": ident == active, "minimized": minimized}
		for ident, title, minimized in found]


def focusWindow(ident):
	return x11.bringToFront(ident)


def closeWindow(ident):
	return x11.askToClose(ident)


def showWindow(ident, action):
	x11.show(ident, {computer.MINIMIZE: x11.MINIMIZED, computer.MAXIMIZE: x11.MAXIMIZED, computer.RESTORE: x11.NORMAL}[action])


windowShown = x11.shown


def minimizeAll():
	x11.showDesktop()


def desktopInFront():
	"""Whether the desktop is what is in front, after everything was minimized."""
	found, _active = x11.windows(_MANY)
	return all(minimized for _ident, _title, minimized in found)


# --- Locking, sleeping, restarting, shutting down ---

# So long a lock may take until it shows, in seconds. Sona says first how to unlock, and locks after that.
LOCK_SECONDS = 20


def _desktops():
	"""The names of the desktop that runs, such as {"SONA"}."""
	return set(filter(None, (os.environ.get("XDG_CURRENT_DESKTOP") or "").upper().split(":")))


def _isLocked(run):
	"""Whether the session says that it is locked. What locks the screen of GNOME, KDE Plasma and others tells it to logind."""
	path = host.program("loginctl")
	if not path:
		return False
	done = run([path, "show-session", os.environ.get("XDG_SESSION_ID") or "self", "--property=LockedHint", "--value"],
		stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10)
	return (done.stdout or "").strip() == "yes"


def _children(pid):
	"""The names of the programs that a program has started and waits for."""
	found = set()
	try:
		with open(f"/proc/{int(pid)}/task/{int(pid)}/children", encoding="ascii") as f:
			for child in f.read().split():
				with open(f"/proc/{child}/comm", encoding="utf-8", errors="replace") as name:
					found.add(name.read().strip())
	except OSError:
		pass  # one of them has just ended
	return found


def _lock(run=subprocess.run, start=subprocess.Popen, wait=LOCK_SECONDS):
	"""Lock the screen, and see that it is locked: somebody who was told so walks away from the computer."""
	sonas = host.program("sona-settings") if _desktops() & {"SONA", "MATE", "LINDECK"} else ""
	if sonas:
		# Sona's own lock: it says how to unlock, starts what covers the screen, and runs until that ends.
		lock = start([sonas, "lock"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
		until = time.monotonic() + wait
		while lock.poll() is None and time.monotonic() < until:
			if _children(lock.pid) - {"spd-say"}:
				return
			time.sleep(0.2)
		if lock.poll() == 0:
			return  # it was locked already, or has been unlocked again
	for name, *arguments in (("mate-screensaver-command", "--lock"), ("loginctl", "lock-session"), ("xdg-screensaver", "lock")):
		path = host.program(name)
		if not path or run([path] + arguments, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20).returncode:
			continue
		until = time.monotonic() + wait
		while time.monotonic() < until:
			if _isLocked(run):
				return
			time.sleep(min(0.5, wait / 4))
	raise OSError("The computer was told to lock, but nothing shows that it is locked. Do not leave it on its own before you have checked it.")


def _ways(what):
	"""The commands for it, the first that is on this computer and works is used."""
	wait = f"+{computer.POWER_WAIT}s"
	return {
		computer.SLEEP: (("systemctl", "suspend"),),
		# "--when=": schedules it, and --when=cancel calls it off (systemctl(1)).
		computer.RESTART: (("systemctl", "reboot", f"--when={wait}"),),
		computer.SHUTDOWN: (("systemctl", "poweroff", f"--when={wait}"),),
		computer.CANCEL: (("systemctl", "poweroff", "--when=cancel"),),
		# Sona's own way tells the programs first, so that they can save. The last one only stops them.
		computer.SIGN_OUT: (("sona-session", "logout"), ("mate-session-save", "--logout"), ("gnome-session-quit", "--logout", "--no-prompt"),
			("loginctl", "terminate-session", os.environ.get("XDG_SESSION_ID") or "self")),
	}[what]


def power(what, run=subprocess.run):
	"""Lock, sleep, restart, shut down, sign out, or call off a restart or shutdown that is waiting. run: for tests."""
	if what == computer.LOCK:
		return _lock(run)
	said = ""
	for name, *arguments in _ways(what):
		path = host.program(name)
		if not path:
			continue
		if what == computer.SIGN_OUT and name != "loginctl" and not _session(name):
			continue
		done = run([path] + arguments, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
		if done.returncode == 0:
			return
		said = " ".join((done.stderr or done.stdout or "").split()) or said
	raise OSError(said or "No program that can do it was found on this computer.")


def _session(name):
	"""Whether this is the kind of session a program that ends one is for."""
	return {"sona": "SONA", "mate": "MATE"}.get(name.split("-")[0], "GNOME") in _desktops()


__all__ = (
	"frontNow", "shellOpen", "userFolders", "gather", "browserPath", "binInfo", "emptyBin", "recycle", "drives", "systemDrive", "memory",
	"upSeconds", "processorText", "networkText", "systemText", "programFile", "openWindows", "focusWindow", "closeWindow", "showWindow",
	"windowShown", "minimizeAll", "volumeNow", "setVolume", "setMute", "power")
