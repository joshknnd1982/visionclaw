# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""How fast each model really answers on this computer (claw/pace.py), and what plain code makes of it: how long a
model may stay silent before the first piece of an answer (claw/stall.py), and how much work one request may take in
a loop (claw/psloop.py) and in a chain. Plain Python: no engine and no model; the times are made up by the test, for
setups from a small model on a graphics card to a large one on a processor alone.
"""
import threading
import time

import harness  # noqa: F401
from visionClaw.claw import backend, pace, psloop, reading, runtime, skillchain, stall
from visionClaw.claw import task as taskModule
from visionClaw.claw.catalog import CODER, VISION
from visionClaw.claw.llm import LLM


def check(condition, message):
	if not condition:
		raise AssertionError(message)


def testSize():
	check(pace.size([{"role": "system", "content": "abc"}, {"role": "user", "content": "defgh"}]) == 8, "the characters of the texts")
	check(pace.size([{"role": "user", "content": [{"type": "text", "text": "what is this"}, {"type": "image_url", "image_url": {"url": "x" * 5000}}]}]) == 12,
		"a picture is not counted")
	check(pace.size(None) == 0 and pace.size([None, 7, {"content": None}]) == 0, "nothing that can be read is nothing")


def testPace():
	kept = pace.Pace()
	fast, slow = "Qwen3.5-2B-Q4_K_M.gguf on a graphics card", "Qwen3-14B-Q4_K_M.gguf on the processor"
	check(not kept.known(fast) and kept.reading(fast) is None and kept.first(fast, 5000) is None and kept.typical(fast) is None,
		"nothing is known of a model that was never timed")
	# A small model on a graphics card: a long question is read in well under a second.
	kept.note(fast, 4000, 0.4, 30, 1.5)
	kept.note(fast, 6000, 0.5, 60, 2.5)
	# A large model on the processor alone: the same question takes minutes.
	kept.note(slow, 4000, 80.0, 30, 110.0)
	kept.note(slow, 6000, 130.0, 60, 190.0)
	check(abs(kept.reading(fast) - 0.1) < 1e-9, f"the slowest reading seen, a second for 1000 characters: {kept.reading(fast)}")
	check(abs(kept.reading(slow) - 21.666666) < 1e-3, kept.reading(slow))
	check(abs(kept.first(fast, 6000) - 0.6) < 1e-9 and abs(kept.first(slow, 6000) - 130.0) < 1e-6, "what is expected for a question of a size")
	check(abs(kept.typical(fast) - 2.0) < 1e-9 and abs(kept.typical(slow) - 150.0) < 1e-9, "how long a question usually takes")
	# A question that begins like the one before is read faster, because the engine kept its reading: the slowest counts.
	kept.note(slow, 6000, 3.0, 60, 60.0)
	check(abs(kept.reading(slow) - 21.666666) < 1e-3, "a question the engine had half read already does not make the model look fast")
	# A short question says nothing about reading, but it counts for how long a question takes.
	kept.note(fast, 50, 0.3, 5, 0.5)
	check(abs(kept.reading(fast) - 0.1) < 1e-9 and abs(kept.typical(fast) - 1.5) < 1e-9, "a short question is no measure of reading")
	# Nothing that came back empty or without times is kept, and nothing raises.
	for bad in ((fast, 4000, None, 3, 1.0), (fast, 4000, 0.4, 0, 1.0), ("", 4000, 0.4, 3, 1.0), (fast, "x", "y", "z", None)):
		kept.note(*bad)
	check(len(kept._samples(fast)) == 3, kept._samples(fast))
	# Only the last few are kept, so a model that was moved to another chip is soon known as it runs now.
	for _ in range(40):
		kept.note(slow, 5000, 10.0, 10, 20.0)
	check(len(kept._samples(slow)) == pace.KEPT and abs(kept.reading(slow) - 2.0) < 1e-9, "only the last questions count")
	check("takes about" in kept.said(slow) and kept.said("never asked") == "", kept.said(slow))


def testSilence():
	base = stall.STALL_SECONDS
	check(pace.silence(base, None) == base and pace.silence(base, 0) == base, "nothing known: the watchdog's own time")
	check(pace.silence(base, 1.5) == base, "a fast model keeps the watchdog's own time")
	check(pace.silence(base, 130.0) == pace.PATIENCE * 130.0, "a slow model gets several times what it is expected to need")
	check(pace.silence(base, "nonsense") == base, "what is no number changes nothing")
	check(pace.budget(600, None) == 600 and pace.budget(600, 3.0) == 600, "a fast model keeps the loop's own limit")
	check(pace.budget(600, 45.0) == pace.QUESTIONS * 45.0, "a slow model gets as long as its own questions take")
	check(pace.budget(600, 10000.0) == pace.MOST, "and never longer than the most")
	check(pace.budget(600, "nonsense") == 600, "what is no number changes nothing")


class Engine:
	"""Stands in for the engine: it answers after a silence, in pieces, and says when each came."""

	def __init__(self, first, pieces, gap):
		self.running, self.modelPath, self.first, self.pieces, self.gap = True, r"C:\models\Qwen3.5-9B-Q4_K_M.gguf", first, pieces, gap

	def chat(self, messages, maxTokens, onText, cancel, options, raw, info):
		began = time.monotonic()
		waited = 0.0
		while waited < self.first:
			if cancel is not None and cancel.is_set():
				return None
			time.sleep(0.01)
			waited = time.monotonic() - began
		for _ in range(self.pieces):
			if cancel is not None and cancel.is_set():
				return None
			info.setdefault("first", time.monotonic() - began)
			info["pieces"] = info.get("pieces", 0) + 1
			if info.get("beat") is not None:
				info["beat"]()
			until = time.monotonic() + self.gap
			while time.monotonic() < until:
				if cancel is not None and cancel.is_set():
					return None
				time.sleep(0.01)
		info["seconds"] = time.monotonic() - began
		return "an answer"


def makeRuntime(engine):
	"""The real runtime's own chat and paceKey around a stand-in engine: what a question took is kept as in real use."""
	made = runtime.ModelRuntime.__new__(runtime.ModelRuntime)
	made.pace = pace.Pace()
	made.engines = {VISION: engine, CODER: engine}
	made.backends = {VISION: None, CODER: None}
	made.split = {VISION: False, CODER: True}
	made._idle = threading.Condition()
	made._busy = {VISION: 0, CODER: 0}
	made._lastUse = {VISION: 0.0, CODER: 0.0}
	made.ensure = lambda role, context=None, cancel=None: engine
	made._slot = lambda role: role
	made.entry = lambda role: {"id": "made-up", "name": "Made up"}
	made.loaded = lambda role: True
	return made


def testRuntime():
	rt = makeRuntime(Engine(0.05, 4, 0.01))
	check(rt.paceKey(VISION) == "Qwen3.5-9B-Q4_K_M.gguf on this computer", rt.paceKey(VISION))
	check(rt.paceKey(CODER).endswith(", shared with the processor"), "split with the processor is another pace than not split")
	question = [{"role": "system", "content": "s" * 300}, {"role": "user", "content": "u" * 700}]
	check(rt.chat(VISION, question, 50) == "an answer", "the answer comes back as before")
	key = rt.paceKey(VISION)
	check(rt.pace.known(key) and 0.04 < rt.pace.first(key, 1000) < 0.5 and rt.pace.typical(key) > 0.05, rt.pace._samples(key))
	llm = LLM(rt, taskModule.Task("a question"))
	expected, usual = llm.paced(VISION, "s" * 300, "u" * 700)
	check(expected is not None and usual is not None and abs(expected - rt.pace.first(key, 1000)) < 1e-9, (expected, usual))
	check(llm.paced(CODER) == (None, None) or llm.paced(CODER)[1] is None, "the other model was not timed yet")
	# A runtime that keeps no pace, as the scripted ones of the tests: nothing is known, and nothing raises.
	check(LLM(object(), taskModule.Task("x")).paced(VISION, "a", "b") == (None, None), "a runtime without a pace")
	# A question that was stopped is not kept.
	stopped = threading.Event()
	stopped.set()
	before = len(rt.pace._samples(key))
	check(rt.chat(VISION, question, 50, cancel=stopped) is None and len(rt.pace._samples(key)) == before, "a stopped question says nothing")


def testChatReads():
	"""How much of the attached files the chat gives a model follows how fast it reads here (Phase 9 of docs/PLAN-chatbot.md)."""
	check(reading.pacedPassages(17000, None) == 17000, "not timed yet: as before")
	check(reading.pacedPassages(17000, 0.6) == 17000, "a model that reads fast gets all of it")
	check(reading.pacedPassages(17000, 1.9) == int(15000 / 1.9), "a slow one what it reads in the time")
	check(reading.pacedPassages(17000, 30.0) == reading.CHAT_LEAST_PASSAGES, "never fewer than the least")
	check(reading.pacedPassages(4000, 30.0) == 4000, "never more than there was room for")
	rt = makeRuntime(Engine(0.05, 4, 0.01))
	rt._settings = lambda: {"backend": backend.AUTO}
	check(rt.readingRate(VISION) is None, "not timed, and not the processor alone")
	rt.chat(VISION, [{"role": "user", "content": "u" * 1000}], 50)
	check(rt.readingRate(VISION) == rt.pace.reading(rt.paceKey(VISION)), "timed")
	fresh = makeRuntime(Engine(0.05, 4, 0.01))
	fresh.loaded = lambda role: False
	fresh._settings = lambda: {"backend": backend.CPU}
	check(fresh.readingRate(VISION) == reading.CHAT_PROCESSOR_READS, "the user chose the processor alone")


def testWatchdog():
	"""The silence before the first piece is as long as the model needs to read, and no longer: a slow model that is
	still reading is not ended, a model that sends nothing at all still is, and between pieces the guard's own time
	holds for every model."""
	task = taskModule.Task("a loop's question")
	# The guard's own time is 0.15 seconds here; the model needs 0.4 seconds before its first piece.
	slow = Engine(0.4, 3, 0.01)

	class Models:
		def __init__(self, engine, expected):
			self.engine, self.expected, self.beat = engine, expected, None

		def paced(self, role, system="", user=""):
			return self.expected, 1.0

		def _loaded(self, role):
			return True

		def text(self, role, system, user, **options):
			info = {"beat": self.beat}
			answer = self.engine.chat([], 10, None, self.task.cancel, None, False, info)
			if answer is None:
				raise taskModule.Cancelled()
			return answer

	def watched(engine, expected):
		guard = stall.Guard(task, seconds=0.15, tick=0.01)

		def make(proxied):
			models = Models(engine, expected)
			models.task = proxied
			return models
		return guard, guard.llm(make)

	# Nothing known of the model: the guard's own time, and the slow reader is ended, as before this was built.
	guard, llm = watched(slow, None)
	try:
		llm.text(VISION, "system", "user")
		check(False, "a model that reads longer than the guard's time, with nothing known of it, is ended")
	except stall.Stalled as e:
		check(guard.stalls == 1 and "sent nothing for 0 seconds" in str(e), str(e))
	# Known to need about 0.4 seconds for this question: it may take four times that, and its answer comes.
	guard, llm = watched(slow, 0.4)
	check(llm.text(VISION, "system", "user") == "an answer" and guard.stalls == 0, "a slow model that is still reading is not ended")
	# A model that sends nothing at all is still ended, after the longer time.
	guard, llm = watched(Engine(30.0, 1, 0.0), 0.1)
	begun = time.monotonic()
	try:
		llm.text(VISION, "system", "user")
		check(False, "a model that sends nothing is ended")
	except stall.Stalled:
		check(0.35 < time.monotonic() - begun < 5 and guard.stalls == 1, time.monotonic() - begun)
	# Once the first piece has come, the guard's own time holds between pieces: a model that stops in the middle is ended
	# after 0.15 seconds, however long it was allowed to read.
	guard, llm = watched(Engine(0.0, 2, 3.0), 2.0)
	begun = time.monotonic()
	try:
		llm.text(VISION, "system", "user")
		check(False, "a model that stops in the middle of its answer is ended")
	except stall.Stalled:
		check(time.monotonic() - begun < 2.5 and guard.stalls == 1, time.monotonic() - begun)
	# The user's own stop still ends everything at once, and is no stall.
	guard, llm = watched(Engine(30.0, 1, 0.0), 100.0)
	threading.Timer(0.1, task.cancel.set).start()
	try:
		llm.text(VISION, "system", "user")
		check(False, "the user's stop ends the question")
	except taskModule.Cancelled:
		check(guard.stalls == 0, "the user's stop is no stall")
	task.cancel.clear()
	# Asked the old way, without a time for the first piece, the guard is what it was.
	guard = stall.Guard(task, seconds=0.05, tick=0.01)
	check(guard.ask(lambda: "x") == "x" and guard.ask(lambda: "y", True, None) == "y" and guard.ask(lambda: "z", True, "nonsense") == "z", "as before")


def testBudgets():
	"""The work one request may take in the PowerShell loop follows the model's own pace."""
	class Fast:
		def paced(self, role, system="", user=""):
			return 0.5, 3.0

	class Slow:
		def paced(self, role, system="", user=""):
			return 100.0, 50.0 if role == CODER else 20.0

	class NoPace:
		pass

	for models, wanted in ((Fast(), psloop.TIME_BUDGET), (Slow(), pace.QUESTIONS * 50.0), (NoPace(), psloop.TIME_BUDGET), (None, psloop.TIME_BUDGET)):
		state = psloop._State.__new__(psloop._State)
		state.llm = models
		state.loop = type("L", (), {"timeBudget": psloop.TIME_BUDGET, "lead": VISION, "coder": CODER})()
		check(state._timeBudget() == wanted, (type(models).__name__, state._timeBudget(), wanted))
	check(pace.budget(skillchain.CHAIN_SECONDS, 3.0) == skillchain.CHAIN_SECONDS and pace.budget(skillchain.CHAIN_SECONDS, 60.0) == 2400.0,
		"a chain's time grows the same way")


def main():
	testSize()
	testPace()
	testSilence()
	testRuntime()
	testChatReads()
	testWatchdog()
	testBudgets()
	print("OK")


if __name__ == "__main__":
	main()
