# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - search by meaning in the chat's attached files (Group 8c, idea 21 of docs/PLAN-chatbot.md; the logic and every
# sentence are claw/meaning.py's). Finder: the small model in an engine of its own, on the processor and below normal priority
# (engine.py), started for one job and stopped again, so that it takes no memory while nothing is asked and leaves the graphics
# card to the chat's model. Meaning: a mixin of chattools.Session, which reads the attached files on a thread of its own while
# the chat is not answering, and gives each question the nearness of their passages. The numbers are kept in memory with the
# attached file and nowhere else. Where anything of it fails, the question goes by its words, as without it.

import array
import json
import threading
import time
import urllib.request

from .claw import backend, debuglog, meaning, processor
from .claw import task as taskModule
from .engine import Engine, EngineError

# --pooling last is what the model's card asks for. A passage must fit into one batch (-ub).
ARGS = ("-ngl", "0", "--device", "none", "--embedding", "--pooling", "last", "-b", "2048", "-ub", "2048")
CONTEXT = 2048
# How many passages go to the engine at once: a stop, and a question that comes meanwhile, wait for one batch.
BATCH = 8
# The most characters read inside a turn, while the user waits; the rest is read between turns. About 5 seconds here (2,900
# characters a second on the owner's processor, 2026-12-21).
IN_TURN = 15000


class Finder:
	"""engineDir(): the folder of the engine in use; store: meaning.Store; logPath: the engine's own log, which holds no text."""

	def __init__(self, engineDir, store, logPath=None):
		self._engineDir, self.store, self._logPath = engineDir, store, logPath
		self._lock = threading.Lock()
		self._downloading = None

	def ready(self):
		return self._downloading is None and self.store.installed(meaning.MODEL)

	def numbers(self, texts, stop=None):
		"""Yields the numbers of each batch of texts as arrays; ends early where stop() says so. Raises EngineError."""
		with self._lock:
			engine = Engine(self._engineDir(), self._logPath)
			# The engine's own first question is a chat's; this one answers none.
			engine._warmUp = lambda hasProjector: None
			try:
				engine.ensure(self.store.path(), None, list(ARGS) + backend.threadArgs(processor.facts(), backend.PROCESSOR), CONTEXT)
				for at in range(0, len(texts), BATCH):
					if stop is not None and stop():
						return
					yield self._ask(engine, texts[at:at + BATCH])
			finally:
				engine.stop()

	def _ask(self, engine, texts):
		request = urllib.request.Request(engine._url("/v1/embeddings"), data=json.dumps({"input": texts}).encode("utf-8"),
			headers={"Content-Type": "application/json"})
		try:
			with urllib.request.urlopen(request, timeout=120) as answer:
				found = sorted(json.load(answer)["data"], key=lambda one: one["index"])
		except (OSError, ValueError, KeyError) as e:
			raise EngineError(f"The model for search by meaning gave no answer: {type(e).__name__}")
		if len(found) != len(texts):
			raise EngineError("The model for search by meaning answered for another number of passages.")
		return [array.array("f", one["embedding"]) for one in found]

	# --- The download ---

	def downloading(self):
		return self._downloading is not None

	def stopDownload(self):
		cancel = self._downloading
		if cancel is not None:
			cancel.set()

	def download(self, onPercent=None):
		"""Download the model, only ever after the user said yes. The sentence to say. On a worker thread."""
		from . import net
		cancel = self._downloading = threading.Event()
		said = [0]

		def progress(done, total):
			percent = int(done * 10 / total) * 10 if total else 0
			if onPercent is not None and said[0] < percent < 100:
				said[0] = percent
				onPercent(percent)
		try:
			self.store.download(meaning.MODEL, progress, cancel)
		except net.Cancelled:
			return meaning.STOPPED
		except (OSError, ValueError) as e:
			return f"The model for search by meaning could not be downloaded: {e}"
		finally:
			self._downloading = None
		return meaning.READY if self.store.installed(meaning.MODEL) else meaning.NOT_WHOLE


def _missing(item):
	"""The places of an attached file's passages that have no numbers yet."""
	had = getattr(item, "near", None)
	if had is None or len(had) != len(item.pieces):
		item.near = had = [None] * len(item.pieces)
	return [at for at, one in enumerate(had) if one is None]


class Meaning:
	"""Search by meaning for the chat's Session, which gives: files, busy, _quiet."""

	# The Finder, set by the plugin; None in the tests and where it cannot be used.
	finder = None
	_meaningThread = None
	# A failure ends it for this start of NVDA: the words' own search goes on.
	_meaningBroken = False

	def meaningReady(self):
		try:
			return self.finder is not None and not self._meaningBroken and self.finder.ready()
		except Exception:
			return False

	def _readItems(self, items, stop):
		"""Give every passage of these files its numbers, the first file first."""
		wanted = [(item, at) for item in items for at in _missing(item)]
		if not wanted:
			return
		done = 0
		for batch in self.finder.numbers([meaning.passageText(item.pieces[at]) for item, at in wanted], stop):
			for (item, at), one in zip(wanted[done:done + len(batch)], batch):
				item.near[at] = one
			done += len(batch)

	def _failedMeaning(self, error):
		self._meaningBroken = True
		debuglog.log("chat", f"Search by meaning could not be used: {error}")

	def meaningSoon(self):
		"""Read the attached files for the search by meaning on a thread of its own, while the chat is not answering."""
		if not self.meaningReady() or not any(_missing(item) for item in self.files):
			return
		thread = self._meaningThread
		if thread is not None and thread.is_alive():
			return

		def run():
			with self._quiet():
				try:
					while self.meaningReady():
						while self.busy():
							time.sleep(0.3)
						item = next((one for one in list(self.files) if _missing(one)), None)
						if item is None:
							return
						self._readItems([item], lambda: self.busy() or item not in self.files)
				except Exception as e:
					self._failedMeaning(e)
		self._meaningThread = threading.Thread(target=run, name="visionClaw-chat-meaning", daemon=True)
		self._meaningThread.start()

	def nearnessOf(self, question, files, task):
		"""{id(a passage): how near it is to the question} for the passages that have numbers, or None where there is no search
		by meaning. What is short and not read yet is read now. Raises only Cancelled."""
		if not self.meaningReady() or not files:
			return None
		try:
			left = [item for item in files if _missing(item)]
			short = [item for item in left if sum(len(piece.text) for piece in item.pieces) <= IN_TURN]
			while short and sum(len(piece.text) for item in short for piece in item.pieces) > IN_TURN:
				short.pop()
			if short:
				task.activity = "reading " + " and ".join(item.name for item in short[:3])
				self._readItems(short, task.cancel.is_set)
				task.check()
			pieces = [(piece, one) for item in files for piece, one in zip(item.pieces, item.near) if one is not None]
			if not pieces:
				return None
			asked = next(self.finder.numbers([meaning.INSTRUCT + question]), None)
			task.check()
			if not asked:
				return None
			return dict(zip((id(piece) for piece, _one in pieces), meaning.nearness(asked[0], [one for _piece, one in pieces])))
		except taskModule.Cancelled:
			raise
		except Exception as e:
			self._failedMeaning(e)
			return None
