# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - the Python that runs the user's own programs. The package brings one with GTK's windows, which a
# screen reader reads. It is a part of the system, so pip can put nothing into it; the first time a program needs a library,
# VisionClaw makes a place of its own for libraries (a virtual environment in its data folder), and from then on programs run
# with the Python there, which has the libraries and the windows. On NixOS a library with machine code does not find the
# libraries of the system it needs, such as the C++ runtime; a small file in that place loads them first.

import os
import shutil

from .. import librarytools, psrun
from ..claw import debuglog, host

FOLDER = "python"
SECONDS = 300
_LOADS = '''# Written by VisionClaw. It is run whenever this Python starts.
import ctypes
import os
import sys

sys.path += [path for path in {sites!r} if os.path.isdir(path) and path not in sys.path]
for name, value in {environment!r}.items():
	if value not in os.environ.get(name, ""):
		os.environ[name] = os.pathsep.join(filter(None, (value, os.environ.get(name))))
for path in {libraries!r}:
	try:
		ctypes.CDLL(path)
	except OSError:
		pass
'''


def _facts():
	found = host.paths().get("programPython")
	return found if isinstance(found, dict) else {}


def folder():
	return os.path.join(host.dataDir(), FOLDER)


def own():
	"""The Python of VisionClaw's place for libraries, or "" where that was not made yet."""
	path = os.path.join(folder(), "bin", "python3")
	return path if os.path.isfile(path) and os.access(path, os.X_OK) else ""


def python():
	"""The Python that runs the user's programs."""
	return own() or _facts().get("path") or host.program("python3")


def folders():
	"""For the PATH of what builds and starts programs, so that python3 there is the same one."""
	path = python()
	return [os.path.dirname(path)] if path else []


def _loads(sites):
	"""The files that let a library find what it needs."""
	facts = _facts()
	text = _LOADS.format(sites=list(facts.get("sites") or ()), environment=dict(facts.get("environment") or {}), libraries=list(facts.get("libraries") or ()))
	with open(os.path.join(sites, "visionclaw_here.py"), "w", encoding="utf-8") as f:
		f.write(text)
	with open(os.path.join(sites, "visionclaw_here.pth"), "w", encoding="utf-8") as f:
		f.write("import visionclaw_here\n")


def make(run=psrun.native, cancel=None):
	"""Make the place for libraries, or make it anew where the Python it was made of is gone. Its Python. Nothing goes online. Raises OSError."""
	base, place = _facts().get("base") or host.program("python3"), folder()
	os.makedirs(os.path.dirname(place), exist_ok=True)
	done = run(base, ["-m", "venv", *(["--upgrade"] if os.path.isdir(place) else []), place], cancel=cancel, timeout=SECONDS)
	if getattr(done, "exit", 1) != 0:
		shutil.rmtree(place, ignore_errors=True)
		raise OSError((str(done.err or done.out or done.problem or "").strip().splitlines() or ["Python did not say why"])[-1])
	lib = os.path.join(place, "lib")
	for name in os.listdir(lib):
		if os.path.isdir(os.path.join(lib, name, "site-packages")):
			_loads(os.path.join(lib, name, "site-packages"))
	return own()


class Libraries(librarytools.Libraries):
	"""librarytools.Libraries, with the place for libraries made where a program needs the first one."""

	def _which(self, path):
		"""The Python meant now: of the package's own, the one of the place for libraries as soon as that is there."""
		if path and path not in (own(), _facts().get("path"), host.program("python3")):
			return path  # a project's own
		here = own()
		if here and getattr(self.run(here, ["-c", "import visionclaw_here"], timeout=60), "exit", 1) == 0:
			return here
		return self._made() if here else path

	def _made(self, cancel=None):
		try:
			return make(self.run, cancel)
		except OSError as e:
			debuglog.log("libraries", f"The place for Python's libraries was not made: {e}")
			return _facts().get("path") or host.program("python3")

	def lacks(self, python, names, folder="", cancel=None):
		return super().lacks(self._which(python), names, folder, cancel)

	def need(self, python, names, folder="", cancel=None, say=lambda text: None, **options):
		which = self._which(python)
		if not own() and which != "" and super().lacks(which, names, folder, cancel):
			which = self._made(cancel)
		return super().need(which, names, folder, cancel, say, **options)
