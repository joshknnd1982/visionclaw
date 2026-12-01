# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the stall watchdog (docs/skillschain.md, Part 07; the owner's decision D8 of 2026-11-20: "Built and
# on", with a setting to turn it off; never for the first loading of a large model). A loop that asks a model
# round after round must not sit for ever on a model that has stopped answering. So while such a loop waits for a
# model, a watcher looks at when the engine last sent anything, a piece of the answer or of the model's thinking
# alike. Where nothing came for STALL_SECONDS, that one question is ended, and the loop is told that the model
# stalled; the request itself goes on, and the user's own stop still ends everything at once.
#
# The idea is SmallClaw's (XposeMarket, MIT: src/gateway/preempt-watchdog.ts, a generation raced against a stall
# timer), written anew in Python. What is different here: the time is counted only from when the model is loaded
# (a large model can take minutes to load, and that is no stall), and the watcher ends the question through the
# same event the user's stop uses, so nothing new can hang.
#
# A model sends nothing while it still reads the question. On a graphics card that is a second or two; on a processor
# alone, with a large model and a long question, it can be minutes. So the silence that is allowed BEFORE THE FIRST
# PIECE of an answer is not one number: it is STALL_SECONDS, or several times what this model, as it runs on this
# computer, is expected to need for a question of that size, whichever is longer (claw/pace.py, which times every
# question). Once the first piece has come, STALL_SECONDS between pieces holds for every model: a model that is
# writing sends pieces. Measured on 2026-11-23 on the owner's computer (tests/live_stall.py; docs/STATUS.md).
# No NVDA dependencies.

import threading
import time

from . import debuglog, pace
from . import task as taskModule

# How long the engine may send nothing at all, once the model is loaded, before the question is ended.
STALL_SECONDS = 180
TICK = 0.25


class Stalled(Exception):
	"""A model sent nothing for too long and its question was ended. The request goes on."""


class _Proxy:
	"""Stands in for a task where a model is asked: everything is the task's own, except the event that ends a
	question, which the watcher may set without stopping the request."""

	def __init__(self, task, cancel):
		object.__setattr__(self, "_task", task)
		object.__setattr__(self, "cancel", cancel)

	def __getattr__(self, name):
		return getattr(object.__getattribute__(self, "_task"), name)

	def __setattr__(self, name, value):
		if name == "cancel":
			object.__setattr__(self, name, value)
		else:
			setattr(object.__getattribute__(self, "_task"), name, value)


class Watched:
	"""The models of a loop, with every question watched: json() and text() are the models' own, asked under the
	guard. Everything else is the models' own as it is."""

	def __init__(self, guard, llm):
		self._guard, self._llm = guard, llm

	def _loaded(self, role):
		loaded = getattr(self._llm, "_loaded", None)
		try:
			return True if loaded is None else bool(loaded(role))
		except Exception:
			return True

	def _first(self, role, args, options):
		"""How long the model of a role may stay silent before the first piece of its answer to this question: the
		guard's own time, or longer where this model is slow to read on this computer (claw/pace.py)."""
		try:
			system = args[0] if args else options.get("system", "")
			user = args[1] if len(args) > 1 else options.get("user", "")
			expected, _usual = self._llm.paced(role, system, user)
		except Exception:
			expected = None
		return pace.silence(self._guard.seconds, expected)

	def json(self, role, *args, **options):
		return self._guard.ask(lambda: self._llm.json(role, *args, **options), self._loaded(role), self._first(role, args, options))

	def text(self, role, *args, **options):
		return self._guard.ask(lambda: self._llm.text(role, *args, **options), self._loaded(role), self._first(role, args, options))

	def __getattr__(self, name):
		return getattr(self._llm, name)


class Guard:
	"""Watches the questions a loop puts to a model. task: the request. on: False turns it off (the user's
	setting); then ask() only asks. seconds: how long nothing may come. clock: for tests.

	llm(make): the models to ask through, built by make(task) with the stand-in task, so that every question
	of the loop is watched. ask(call, loaded): do one question; raises Stalled where the model stalled, and
	lets the user's own stop pass on as taskModule.Cancelled. loaded: whether the model is in memory now; a
	question that must load it first is not watched. first: how long nothing may come before the first piece of
	this answer, where that is longer than seconds (a slow model reading a long question); after the first piece,
	seconds holds."""

	def __init__(self, task, on=True, seconds=STALL_SECONDS, clock=time.monotonic, tick=TICK):
		self.task, self.on, self.seconds, self.clock, self.tick = task, bool(on), float(seconds), clock, tick
		self.cancel = threading.Event()
		self.proxy = _Proxy(task, self.cancel)
		self.stalls = 0
		self._last = clock()
		self._lock = threading.Lock()
		# For the question that is asked now: how long nothing may come before its first piece, and whether one came.
		self._firstLimit = self.seconds
		self._came = False

	def beat(self):
		"""The engine sent something."""
		self._came = True
		self._last = self.clock()

	def llm(self, make):
		"""The models to ask through: make(task) builds them (claw/llm.LLM) on the stand-in task, and every form
		and every text asked through what this returns is watched. Asked any other way with the stand-in task, a
		question would not hear the user's stop, so nothing else is handed out."""
		found = make(self.proxy)
		try:
			found.beat = self.beat
		except Exception:
			pass
		return Watched(self, found)

	def _watch(self, done, watched, state):
		real = getattr(self.task, "cancel", None)
		while not done.wait(self.tick):
			if real is not None and real.is_set():
				self.cancel.set()
				return
			limit = self.seconds if self._came else self._firstLimit
			if watched and self.clock() - self._last >= limit:
				state["stalled"], state["limit"] = True, limit
				self.cancel.set()
				return

	def ask(self, call, loaded=True, first=None):
		"""What call() returns. Raises Stalled where the watcher ended it."""
		real = getattr(self.task, "cancel", None)
		if real is not None and real.is_set():
			raise taskModule.Cancelled()
		with self._lock:
			self.cancel.clear()
			self._last = self.clock()
			self._came = False
			try:
				self._firstLimit = max(self.seconds, float(first)) if first else self.seconds
			except (TypeError, ValueError):
				self._firstLimit = self.seconds
			done, state = threading.Event(), {"stalled": False, "limit": self.seconds}
			watcher = threading.Thread(target=self._watch, args=(done, self.on and bool(loaded), state), daemon=True)
			watcher.start()
			try:
				return call()
			except taskModule.Cancelled:
				if state["stalled"] and not (real is not None and real.is_set()):
					self.stalls += 1
					debuglog.log("stall", f"A model sent nothing for {state['limit']:.0f} seconds; its question was ended.")
					raise Stalled(f"The model sent nothing for {state['limit']:.0f} seconds, so that question was ended.")
				raise
			finally:
				done.set()
				watcher.join(2.0)
				self.cancel.clear()
