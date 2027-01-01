# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - the programs that run, from the kernel's own files (proc(5)). A program is named as Linda names it
# (linuxPlatform/processes.py): by its file, without what NixOS puts around the name, and by the script where Python or
# another interpreter runs one. Every reader takes the root folder it reads from, for the tests.

import dataclasses
import os
import re

from .facts import _read

_WRAPPED = re.compile(r"^\.(.+?)(?:-wrapped_*)+$")
_STATES = {"R": "running", "S": "waiting for something to do", "D": "waiting for a drive or another device", "T": "stopped for now", "t": "stopped for now", "Z": "ended, and not yet cleared away",
	"I": "waiting for something to do"}


@dataclasses.dataclass
class Process:
	pid: int
	name: str
	parent: int
	state: str
	started: float
	memory: int
	user: int
	path: str = ""


def unwrapped(name):
	found = _WRAPPED.match(name)
	return found.group(1) if found else name


def _named(pid, comm, path):
	try:
		from linuxPlatform import processes
		found = processes.getAppName(pid)
		if found:
			return found
	except Exception:
		pass
	return unwrapped(os.path.basename(path) or comm).lower()


def _number(name, usual):
	try:
		return os.sysconf(name)
	except (AttributeError, OSError, ValueError):
		return usual


def booted(root="/"):
	found = re.search(r"^btime (\d+)$", _read(os.path.join(root, "proc/stat")), re.MULTILINE)
	return float(found.group(1)) if found else 0.0


def one(pid, root="/", start=None):
	"""What the kernel says of one process, or None where it is gone. A process of the kernel itself has no memory and no file."""
	place = os.path.join(root, "proc", str(pid))
	said = _read(os.path.join(place, "stat"))
	before, close, after = said.rpartition(")")
	parts = after.split()
	if not close or len(parts) < 20:
		return None
	comm = before.partition("(")[2]
	try:
		path = os.readlink(os.path.join(place, "exe"))
	except OSError:
		path = ""
	try:
		user = os.stat(place).st_uid
	except OSError:
		return None
	pages = _read(os.path.join(place, "statm")).split()
	start = booted(root) if start is None else start
	return Process(int(pid), _named(int(pid), comm, path), int(parts[1]), parts[0], start + int(parts[19]) / _number("SC_CLK_TCK", 100),
		int(pages[1]) * _number("SC_PAGE_SIZE", 4096) if len(pages) > 1 else 0, user, path.removesuffix(" (deleted)"))


def running(root="/"):
	"""Every program that runs, without the kernel's own threads."""
	try:
		numbers = sorted(int(name) for name in os.listdir(os.path.join(root, "proc")) if name.isdigit())
	except OSError:
		return []
	start = booted(root)
	found = [one(pid, root, start) for pid in numbers]
	return [process for process in found if process is not None and process.memory and process.state != "Z"]


def called(name, root="/"):
	"""The programs of a name: as Linda names them, or by their file's own name, or by the name the applications menu has."""
	from . import programs
	wanted = " ".join(str(name or "").lower().split())
	names = {wanted, wanted.replace(" ", "-"), wanted.replace(" ", "")}
	if names & {"linda", "nvda"}:
		names |= {"linda", "nvda"}  # Linda, by either of its names
	for path, entry in programs.entries().values():
		if (entry.get("Name") or "").strip().lower() == wanted:
			names |= {unwrapped(os.path.basename(part)).lower() for part in programs.commandOf(path, entry)[:3] if "=" not in part and not part.startswith("-") and os.path.basename(part) != "env"}
	return [process for process in running(root) if process.name.lower() in names or unwrapped(os.path.basename(process.path)).lower() in names]


def above(pid, root="/"):
	"""The numbers of a process and of every one it was started by, up to the first."""
	found = []
	while pid and pid not in found:
		found.append(pid)
		here = one(pid, root, 0.0)
		pid = here.parent if here else 0
	return found


def state(process):
	return _STATES.get(process.state, "running")


_STORE = re.compile(r"^/nix/store/[a-z0-9]{32}-(?P<whole>[^/]+)")
_VERSION = re.compile(r"^(?P<name>.+?)-(?P<version>\d[\w.+~-]*)$")


def package(path):
	"""(the package's folder in the Nix store, its name, its version) a file belongs to, or None."""
	found = _STORE.match(os.path.realpath(path) if path else "") or _STORE.match(path or "")
	if not found:
		return None
	parts = _VERSION.match(found.group("whole"))
	return found.group(0), parts.group("name") if parts else found.group("whole"), parts.group("version") if parts else ""
