# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - VisionClaw's own log, for finding out afterwards why something went wrong. NVDA's log is often
# switched off, and then nothing could be read; this one is a plain text file in VisionClaw's data folder that
# does not depend on NVDA's logging level. It records every request, every step, every form a model filled in,
# every question put to a model with its answer, every tool with its result, and every error with the place in
# the code where it happened. It stays on this computer: nothing here sends it anywhere.
# The file is kept small: when it is full it is put aside under a number, and only a few old ones are kept.
# Nothing here may raise: a log that fails must never stop the work it records. No NVDA dependencies.

import contextlib
import os
import sys
import threading
import time
import traceback

from . import scrub

DETAILED, BRIEF, OFF = "detailed", "brief", "off"
LEVELS = (DETAILED, BRIEF, OFF)
NAME = "visionclaw.log"
MAX_BYTES = 2 * 2 ** 20
# How many full logs are kept beside the one being written.
KEPT = 3
# Nothing written to the log is cut, however long: the owner reads whole prompts there (2026-11-19). An entry
# longer than the log's size is written whole into a fresh log.
# The one thing that is not written is what looks like a secret, such as a password or a token a program printed:
# the owner said on 2026-11-20, "Hide it everywhere, say so." It is replaced by [hidden], and the entry says that
# something was hidden (claw/scrub.py).

_lock = threading.Lock()
_state = {"path": None, "level": OFF, "max": MAX_BYTES}
# Nothing of a chat is written to the log (the owner, 2026-12-15: "logging should be turned off for all chatbot chats,
# and turned back on once chat is complete for privacy"; docs/PLAN-chatbot.md, 4.7). The user's Log setting is never
# changed for it: every thread that does the chat's work enters quiet() itself, and while it is inside, nothing that
# thread writes reaches the log, at any level, errors included. A thread does not take it over from the thread that
# started it, so a crash cannot leave logging off, and a request made outside the chat meanwhile is logged as before.
_quiet = threading.local()


@contextlib.contextmanager
def quiet(private=False):
	"""Nothing this thread writes to the log inside the with block is written. Blocks may be nested. private: the work of a
	private chat (claw/chatprivate.py): what the stores of the data folder write inside it is held back too (isPrivate)."""
	_quiet.depth = getattr(_quiet, "depth", 0) + 1
	before = getattr(_quiet, "private", False)
	_quiet.private = bool(private) or before
	try:
		yield
	finally:
		_quiet.depth = max(0, getattr(_quiet, "depth", 1) - 1)
		_quiet.private = before


def isPrivate():
	"""Whether this thread does the work of a private chat."""
	return bool(getattr(_quiet, "private", False))


def isQuiet():
	"""Whether this thread is inside quiet(): then nothing it writes reaches the log."""
	return getattr(_quiet, "depth", 0) > 0


def carried(fn):
	"""fn, to be run on another thread (NVDA's main thread, through wx.CallAfter): where the thread that hands it over is
	inside quiet(), the other thread runs it inside quiet() too, so that what a request made in the chat has done on NVDA's
	main thread is not written to the log either (docs/PLAN-chatbot.md, 4.7, Phase 6). Outside quiet(), fn as it is."""
	if not isQuiet():
		return fn
	private = isPrivate()

	def run(*args, **kwargs):
		with quiet(private=private):
			return fn(*args, **kwargs)
	return run


def start(folder, level=DETAILED, maxBytes=MAX_BYTES):
	"""Begin writing to visionclaw.log in a folder. Returns the path, or None if the folder cannot be used."""
	try:
		os.makedirs(folder, exist_ok=True)
		with _lock:
			_state["path"] = os.path.join(folder, NAME)
			_state["level"] = level if level in LEVELS else DETAILED
			_state["max"] = max(4096, int(maxBytes))
	except Exception:
		return None
	return _state["path"]


def stop():
	with _lock:
		_state["path"] = None
		_state["level"] = OFF


def setLevel(level):
	with _lock:
		_state["level"] = level if level in LEVELS else DETAILED


def level():
	return _state["level"]


def path():
	"""Where the log is written, or None when it was never started."""
	return _state["path"]


def on():
	return _state["path"] is not None and _state["level"] != OFF and not isQuiet()


def detailed():
	return _state["path"] is not None and _state["level"] == DETAILED and not isQuiet()


def _rotate(path):
	"""Put the full log aside as .1, the one before it as .2, and so on; the oldest is dropped."""
	for number in range(KEPT, 0, -1):
		old = f"{path}.{number - 1}" if number > 1 else path
		try:
			if os.path.isfile(old):
				os.replace(old, f"{path}.{number}")
		except OSError:
			pass


def _write(area, text):
	if isQuiet():
		return
	try:
		# What looks like a secret is not written (claw/scrub.py): [hidden] stands in its place and the entry says
		# so. Nothing else of the entry is cut.
		text, hidden = scrub.scrub(str(text))
		if hidden:
			text = f"{text}\n({scrub.said(hidden)})"
		now = time.time()
		stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)) + f".{int(now * 1000) % 1000:03d}"
		lines = text.splitlines() or [""]
		entry = f"{stamp} [{threading.current_thread().name}] {area}: {lines[0]}\n" + "".join(
			f"\t{line}\n" for line in lines[1:])
		with _lock:
			path = _state["path"]
			if path is None:
				return
			try:
				if os.path.getsize(path) + len(entry) > _state["max"]:
					_rotate(path)
			except OSError:
				pass
			with open(path, "a", encoding="utf-8", errors="replace") as f:
				f.write(entry)
	except Exception:
		pass


def log(area, text):
	"""Something worth knowing in every log: a request, a step, a result, a choice."""
	if on():
		_write(area, text)


def detail(area, text):
	"""Something only the detailed log holds: whole prompts, whole answers, whole results."""
	if detailed():
		_write(area, text)


def error(area, text, exc=None):
	"""An error, with the place in the code where it happened. exc: the exception; without it, the one being
	handled now, if any."""
	if not on():
		return
	try:
		if exc is None:
			exc = sys.exc_info()[1]
		trace = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)) if exc is not None else ""
	except Exception:
		trace = ""
	_write(area, f"ERROR: {text}" + (f"\n{trace.rstrip()}" if trace else ""))


def tail(lines=40):
	"""The last lines of the log, for showing or for a test."""
	path = _state["path"]
	if path is None:
		return ""
	try:
		with _lock:
			with open(path, encoding="utf-8", errors="replace") as f:
				return "".join(f.readlines()[-lines:])
	except OSError:
		return ""


def files():
	"""The log and the older ones kept beside it, newest first."""
	path = _state["path"]
	if path is None:
		return []
	return [name for name in [path] + [f"{path}.{number}" for number in range(1, KEPT + 1)] if os.path.isfile(name)]
