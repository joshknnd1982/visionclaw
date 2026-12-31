# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - LibreOffice Writer in the place of Microsoft Word, for doctools.py: format_document and check_layout.
#
# writerside.py gives a document of Writer the same parts Word gives, and runs in the Python LibreOffice was built with; the
# objects here pass on what doctools.py asks of them, over that program's input and output. A LibreOffice that is running is
# asked to listen at a pipe with a random name, which only the user's own programs can open, by the way it has for that: the
# command `soffice --accept=...` hands the words over to the one that runs; `--unaccept=` ends it when the work is done
# (LibreOffice, "Starting the LibreOffice Software With Parameters", read on 2026-12-31; desktop/source/app/officeipcthread.cxx).
#
# Never from Linda's main thread: LibreOffice may be busy, and then only this work waits.

import contextlib
import json
import os
import re
import secrets
import select
import subprocess
import time

from ..claw import debuglog
from ..claw.tools import ToolError
from . import deeplook

SIDE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "writerside.py")
# How the title of a Writer window ends, whatever language LibreOffice speaks.
TITLE = re.compile(r"LibreOffice Writer\s*$")
CHUNK_PARAGRAPHS = 200
START_SECONDS, CONNECT_SECONDS, ANSWER_SECONDS = 20, 15, 60
SHUT_OUT = (
	"This LibreOffice was installed as a Flatpak or a Snap, which keeps other programs out, so VisionClaw cannot reach the document. "
	"The LibreOffice of Sona Manager, or of the system's own packages, can be reached. Nothing was changed.")
NO_PYTHON = (
	"VisionClaw reaches a document through LibreOffice's interface for Python, and that part is not on this computer. "
	"On Debian and Ubuntu it is the package python3-uno; the LibreOffice of Sona Manager has it. Nothing was changed.")
NOT_REACHED = (
	"LibreOffice did not let VisionClaw reach the document. This happens while a dialog of LibreOffice is open or while it is busy. "
	"Press Escape, move into the text, and ask again.")


class Refused(Exception):
	"""LibreOffice did not do or give what was asked."""


class Lost(Refused):
	"""LibreOffice, or the program between, does not answer any more."""


def isOffice(app):
	return str(app or "").lower() in ("soffice", "soffice.bin", "libreoffice", "swriter")


class Thing:
	"""One of writerside.py's objects. Its members are asked for as Word's are; a method is one that is called."""

	__slots__ = ("_side", "_number")

	def __init__(self, side, number):
		object.__setattr__(self, "_side", side)
		object.__setattr__(self, "_number", number)

	def __getattr__(self, name):
		if not name[:1].isupper():
			raise AttributeError(name)
		return self._side.ask({"on": self._number, "do": "get", "name": name})

	def __setattr__(self, name, value):
		self._side.ask({"on": self._number, "do": "set", "name": name, "to": value})


class Side:
	"""writerside.py at work beside a LibreOffice that runs."""

	def __init__(self, pid, title):
		self.office = Office(pid)
		self.process = None
		self._read = b""
		name = "visionclaw-" + secrets.token_hex(16)
		self.accept = f"pipe,name={name};urp;StarOffice.ComponentContext"
		try:
			self.office.hand("--accept=" + self.accept)
			self.process = subprocess.Popen(
				[self.office.python, "-B", SIDE, name, str(CONNECT_SECONDS)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
				env=self.office.pythonSettings, cwd="/", start_new_session=True)
			ready = self._exchange({"title": str(title or "")}, CONNECT_SECONDS + START_SECONDS)
		except (OSError, subprocess.SubprocessError, Lost) as fault:
			self.close()
			raise ToolError(NOT_REACHED) from fault
		except BaseException:
			self.close()
			raise
		self.why = "" if ready.get("ready") else str(ready.get("why") or "connection")
		if ready.get("error"):
			debuglog.log("document", f"LibreOffice's document was not reached with {self.office.python}: {str(ready['error'])[:300]}")
		if self.why:
			self.close()
			if self.why == "python":
				raise ToolError(NO_PYTHON)
			if self.why != "document":
				raise ToolError(NOT_REACHED)

	document = property(lambda self: Thing(self, 0))
	application = property(lambda self: Thing(self, 1))

	def _exchange(self, asked, seconds):
		if self.process is None or self.process.poll() is not None:
			raise Lost("The program between has ended.")
		try:
			self.process.stdin.write(json.dumps(asked).encode("ascii") + b"\n")
			self.process.stdin.flush()
		except (OSError, ValueError) as fault:
			raise Lost(str(fault)) from fault
		until, out = time.monotonic() + seconds, self.process.stdout.fileno()
		while b"\n" not in self._read:
			ready, _none, _never = select.select([out], [], [], max(0, until - time.monotonic()))
			some = os.read(out, 65536) if ready else b""
			if not some:
				self._end()
				raise Lost("No answer came.")
			self._read += some
		line, self._read = self._read.split(b"\n", 1)
		try:
			return json.loads(line)
		except ValueError as fault:
			self._end()
			raise Lost("The answer cannot be read.") from fault

	def ask(self, asked):
		answer = self._exchange(asked, ANSWER_SECONDS)
		if "error" in answer:
			raise Refused(answer["error"])
		if answer.get("method"):
			return lambda *arguments: self.ask({"on": asked["on"], "do": "call", "name": asked["name"], "with": list(arguments)})
		return Thing(self, answer["object"]) if "object" in answer else answer.get("value")

	def _end(self):
		process, self.process = self.process, None
		if process is None:
			return
		with contextlib.suppress(OSError):
			process.stdin.close()
		try:
			process.wait(3)
		except subprocess.TimeoutExpired:
			process.kill()
			process.wait()
		process.stdout.close()

	def close(self):
		"""End the program between, and have LibreOffice listen no more."""
		self._end()
		with contextlib.suppress(OSError, subprocess.SubprocessError):
			self.office.hand("--unaccept=" + self.accept)


class Office:
	"""The LibreOffice whose window is in front: its folder, how it was started, and the Python it goes with."""

	def __init__(self, pid):
		self.pid = int(pid or 0)
		here = f"/proc/{self.pid}/"
		try:
			self.program = os.path.dirname(os.readlink(here + "exe"))
			with open(here + "environ", "rb") as f:
				self.settings = dict(part.split(b"=", 1) for part in f.read().split(b"\0") if b"=" in part)
			with open(here + "cmdline", "rb") as f:
				self.options = [part for part in f.read().split(b"\0") if part.startswith(b"-env:")]
			boxed = os.path.exists(here + "root/.flatpak-info") or b"SNAP" in self.settings
		except OSError as fault:
			raise ToolError(NOT_REACHED) from fault
		if boxed or not os.access(os.path.join(self.program, "soffice"), os.X_OK):
			raise ToolError(SHUT_OUT if boxed else NOT_REACHED)
		self.python = _known.get(self.program) or next(filter(self._loads, pythonsOf(self.program)), "")
		if self.python:
			_known[self.program] = self.python
		else:
			raise ToolError(NO_PYTHON)

	def _loads(self, python):
		"""Whether this Python loads LibreOffice's interface."""
		try:
			done = subprocess.run([python, "-B", SIDE, "--selftest"], env=self.pythonSettings, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=START_SECONDS, cwd="/")
		except (OSError, subprocess.SubprocessError) as fault:
			done = None
			said = str(fault)
		else:
			said = done.stderr.strip()[-300:]
		if done is not None and done.returncode == 0 and "uno: ok" in done.stdout:
			return True
		debuglog.log("document", f"{python} does not load LibreOffice's interface: {said}")
		return False

	@property
	def pythonSettings(self):
		settings = {name: value for name, value in os.environ.items() if not name.startswith("PYTHON")}
		return settings | {"PYTHONPATH": self.program, "URE_BOOTSTRAP": "vnd.sun.star.pathname:" + os.path.join(self.program, "fundamentalrc")}

	def hand(self, words):
		"""Hand some words of a command line to the LibreOffice that runs. Where it has ended meanwhile, nothing is started."""
		if not os.path.exists(f"/proc/{self.pid}/exe"):
			raise OSError("LibreOffice has ended.")
		done = subprocess.run(
			[os.path.join(self.program, "soffice"), *self.options, words], env=self.settings, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
			timeout=START_SECONDS, cwd="/", check=False)
		if done.returncode:
			raise OSError(f"soffice ended with {done.returncode}")


# The Python that loaded LibreOffice's interface, by LibreOffice's folder.
_known = {}


def pythonsOf(program):
	"""The Pythons that may load LibreOffice's interface: its own, the one its libraries were built with, the system's."""
	tried = [os.path.join(program, name) for name in ("python", "python.bin")]
	for name in ("libpyuno.so", "pyuno.so", "libpythonloaderlo.so"):
		libraries, folders = deeplook.dynamic(os.path.join(program, name))
		for library in libraries:
			if library.startswith("libpython"):
				tried += [os.path.join(os.path.dirname(folder), "bin", "python3") for folder in folders if os.path.exists(os.path.join(folder, library))]
	tried.append("/usr/bin/python3")
	return [path for path in dict.fromkeys(tried) if os.path.isfile(path) and os.access(path, os.X_OK)]


def pieces(pid, title, most, cancel=None, progress=None):
	"""The main text of the Writer document in a window, for frontreader.read: (its pieces, as frontreader.plainItems gives them,
	None or the sentence that says why there are none), or None where the user stopped it. Nothing is changed."""
	try:
		side = Side(pid, title)
	except ToolError as fault:
		return [], str(fault)
	try:
		if side.why:
			return [], NOT_REACHED
		chunks, size, at = [], 0, 0
		while at is not None and size < most:
			if cancel is not None and cancel.is_set():
				return None
			items, at, more = side.document.Pieces(at, CHUNK_PARAGRAPHS)
			chunks.append(items)
			size += more
			if progress is not None:
				progress(f"reading the document, {size:,} characters so far")
		if at is not None:
			chunks.append([{"cut": size}])
		return chunks, None
	except Refused:
		return [], NOT_REACHED
	finally:
		side.close()


def _who(screen):
	app, title, window, focus = screen.where()
	return app, title, getattr(focus, "processID", 0) or getattr(window, "processID", 0)


@contextlib.contextmanager
def inFront(onMain, front, screen):
	"""What doctools.front gives, for the time of the work: the document of LibreOffice Writer in Word's place."""
	from .. import doctools
	found = onMain(front, screen)
	app, title, pid = onMain(_who, screen)
	if found[0] != doctools.OTHER or not isOffice(app):
		yield found
		return
	side = Side(pid, title)
	try:
		if side.why:
			yield found  # a spreadsheet, slides or the start centre
		else:
			yield doctools.WORD, str(side.document.Name or title or ""), side.document, side.application
	finally:
		side.close()
