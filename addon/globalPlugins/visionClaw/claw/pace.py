# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - how fast each model really answers on this computer, and what follows from it (Phase 9 of
# docs/skillschain.md). The owner said on 2026-11-23: "visionclaw must adapt to each user's hardware including model
# type and quant and thinking effort, whether its a 1b parameters model or a 32b parameters mmoe model or similar so
# that visionclaw always performs its best and does its best work for the user, no matter what."
#
# A number that says how long VisionClaw waits was right for the computer it was chosen on and wrong on the others:
# a 9B model on a graphics card reads a long question in a second, the same model on a processor alone in a minute,
# and a 14B model split between the two somewhere in between. So nothing here is a table of models or of hardware.
# Every question a model answers is timed as it happens, by the engine itself (engine.py: how long until the first
# piece came, how many pieces, how long in all), and kept for the model as it runs now: that file, that quant, on that
# chip, split with the processor or not. Whatever the user chose, what is known is how that choice really behaves here.
#
# What is made of it, all plain code:
#   - how long a model may stay silent before the first piece of an answer (claw/stall.py): a model sends nothing while
#     it still reads the question, so a long question on a slow setup is no stall;
#   - how much work one request may take in a loop (claw/psloop.py): as long as a number of this model's own questions
#     take, so that a slow setup gets as many tries as a fast one.
# Kept in memory only, for as long as NVDA runs: nothing of it is written to the disk, and it is measured anew each time.
# Nothing here may raise. No NVDA dependencies.

import threading

# How many of a model's last questions are kept.
KEPT = 16
# A question shorter than this says little about how fast a model reads: the engine's own start counts for most of it.
MIN_CHARS = 400
# How many times longer than expected a model may stay silent before its first piece.
PATIENCE = 4
# One request's loop may work for as long as this many of the model's own questions take, where that is longer than
# the loop's own limit; and never longer than MOST seconds, whatever the model.
QUESTIONS = 40
MOST = 3600.0


def size(messages):
	"""How much a model has to read for a question: the characters of its texts. A picture is not counted: the loops
	that use this ask no question with a picture."""
	total = 0
	try:
		for message in messages or ():
			content = message.get("content") if isinstance(message, dict) else message
			if isinstance(content, str):
				total += len(content)
			elif isinstance(content, (list, tuple)):
				total += sum(len(str(part.get("text") or "")) for part in content if isinstance(part, dict))
	except Exception:
		pass
	return total


class Pace:
	"""What each model's questions took here. key: the model as it runs (ModelRuntime.paceKey)."""

	def __init__(self):
		self._lock = threading.Lock()
		self._by = {}

	def note(self, key, chars, first, pieces, seconds):
		"""One question that was answered: how many characters it had, how long until the first piece came, how many
		pieces came, how long it took in all. A question with no piece says nothing and is not kept."""
		try:
			if not key or first is None or seconds is None or not pieces:
				return
			sample = (max(0, int(chars or 0)), max(0.0, float(first)), max(1, int(pieces)), max(0.0, float(seconds)))
			with self._lock:
				kept = self._by.setdefault(key, [])
				kept.append(sample)
				del kept[:-KEPT]
		except Exception:
			pass

	def _samples(self, key):
		with self._lock:
			return list(self._by.get(key) or ())

	def known(self, key):
		return bool(self._samples(key))

	def reading(self, key):
		"""Seconds this model needs for 1000 characters of a question before its first piece comes: the slowest of its
		last questions, because the engine keeps what it read of a question that begins like the one before, and such a
		question is read faster than a new one. None where no question long enough was timed."""
		rates = [first * 1000.0 / chars for chars, first, _pieces, _seconds in self._samples(key) if chars >= MIN_CHARS]
		return max(rates) if rates else None

	def first(self, key, chars):
		"""How long until the first piece of an answer to a question of that many characters is to be expected, in
		seconds, or None where nothing is known."""
		rate = self.reading(key)
		if rate is None:
			return None
		return rate * max(0, int(chars or 0)) / 1000.0

	def typical(self, key):
		"""How long one question takes this model here, in seconds: the mean of its last questions. None where none."""
		found = [seconds for _chars, _first, _pieces, seconds in self._samples(key)]
		return sum(found) / len(found) if found else None

	def said(self, key):
		"""What is known of a model's speed here, in one sentence for the log, or ""."""
		rate, usual = self.reading(key), self.typical(key)
		if usual is None:
			return ""
		return (
			f"{key}: a question takes about {usual:.1f} seconds here"
			+ (f", and 1000 characters of a question up to {rate:.1f} seconds to read" if rate is not None else "") + ".")


def silence(base, expected):
	"""How long a model may send nothing before the first piece of an answer: the watchdog's own time, or PATIENCE
	times what this model is expected to need for a question of that size, whichever is longer. expected: Pace.first,
	or None where nothing is known; then it is the watchdog's own time."""
	try:
		if not expected:
			return float(base)
		return max(float(base), PATIENCE * float(expected))
	except Exception:
		return float(base)


def budget(base, usual):
	"""How much work one request may take in a loop, in seconds: the loop's own limit, or as long as QUESTIONS of the
	model's own questions take here, whichever is longer, and at most MOST. usual: Pace.typical, or None."""
	try:
		if not usual:
			return float(base)
		return max(float(base), min(MOST, QUESTIONS * float(usual)))
	except Exception:
		return float(base)
