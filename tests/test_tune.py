# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The engine tuned for the computer it runs on (claw/tune.py, enginetune.py): made-up computers of many kinds, each with an engine that has its own fastest settings; what is kept and for whom; when it runs, how it gives way,
what the words ask and what the user hears. No engine is started and nothing goes online."""

import json
import os
import shutil
import sys
import tempfile
import threading
import time
import types

import harness  # noqa: F401
from visionClaw.claw import backend, engines, janas, planner, tune
from visionClaw.claw.processor import Cpu

work = tempfile.mkdtemp(prefix="vc-tune-")
CARD = backend.Device("Vulkan0", "NVIDIA GeForce RTX 5060 Laptop GPU", 7810, 7000, True)
BUILT_IN = backend.Device("Vulkan0", "Intel(R) Arc(TM) Graphics", 16000, 15000, False)
ARM_CHIP = backend.Device("Vulkan0", "Qualcomm(R) Adreno(TM) X1-85 GPU", 15000, 14000, False)
ALIKE, HYBRID, SMALL, ARM, TWO = Cpu(8, 8, 16, 16), Cpu(14, 6, 20, 12), Cpu(4, 4, 8, 8), Cpu(12, 12, 12, 12), Cpu(2, 2, 2, 2)
FLASH = (tune.FLASH,)


class Computer:
	"""A made-up computer: which settings are fastest there (best), how much each step away from them costs, and which do not start."""

	def __init__(self, best, cost=0.15, broken=(), load=20.0, base=(400.0, 300.0, 200.0, 20.0)):
		self.best, self.cost, self.broken, self.load, self.base = best, cost, broken, load, base
		self.now, self.tried = 0.0, []

	def clock(self):
		return self.now

	def trial(self, ladders):
		def trial(setting):
			self.now += self.load
			self.tried.append(dict(setting))
			if any(setting.get(name) == value for name, value in self.broken):
				return None
			away = 0
			for name, values, usual in ladders:
				away += abs(values.index(setting.get(name, usual)) - values.index(self.best.get(name, usual)))
			slow = (1 + self.cost) ** away
			return dict(zip(("long", "middle", "short", "wrote"), (value / slow for value in self.base)))
		return trial


def tuned(best, where, cpu, flags=(), **more):
	computer = Computer(best, **more)
	ladders = tune.ladders(where, cpu, flags)
	found = tune.run(computer.trial(ladders), where, cpu, flags, clock=computer.clock)
	return found, computer


# --- Every kind of computer finds its own ---
for title, best, where, cpu, flags in (
		("a dedicated card, the model whole on it", {"batch": 2048}, backend.WHOLE, ALIKE, FLASH),
		("a dedicated card that is faster without flash attention", {"flash": "off"}, backend.WHOLE, ALIKE, FLASH),
		("a model shared with the processor", {"batch": 8192, "onChip": 512}, backend.SPLIT, ALIKE, FLASH),
		("a built-in chip with a smaller batch", {"batch": 256}, backend.WHOLE, HYBRID, FLASH),
		("the processor alone, cores of one kind", {"threads": 6, "reading": 8}, backend.PROCESSOR, ALIKE, ()),
		("a processor with efficiency cores that help", {"threads": 14, "reading": 18}, backend.PROCESSOR, HYBRID, ()),
		("a small laptop", {"batch": 1024, "threads": 3}, backend.PROCESSOR, SMALL, ()),
		("an ARM computer, every core alike and none with a second thread", {"threads": 9}, backend.PROCESSOR, ARM, ()),
		("two cores and nothing else", {"batch": 256}, backend.PROCESSOR, TWO, ())):
	found, computer = tuned(best, where, cpu, flags)
	assert found.setting == best, (title, found.setting, best, computer.tried)
	assert found.whole and tune.cost(found.best) < tune.cost(found.usual) and found.tried <= 14, (title, found.tried)
	# Never all of the processor: NVDA and the user's programs keep theirs, unless it has no more than its usual cores.
	for setting in computer.tried:
		for name in ("threads", "reading"):
			assert setting.get(name, 1) <= max(cpu.fast, cpu.logical - backend.LEFT_FREE), (title, setting)
# The usual ones are the fastest: they stay, and that is said.
found, computer = tuned({}, backend.SPLIT, ALIKE, FLASH)
assert found.setting == {} and "the usual ones are the fastest on this computer, so they stay" in tune.text(found, "llama.cpp build 13696", "Qwen4 35B A3B", "the card")
# A gain that is no more than the difference between two runs does not count.
found, computer = tuned({"batch": 2048}, backend.WHOLE, ALIKE, FLASH, cost=0.02)
assert found.setting == {}, found.setting
# What does not start is dropped, and the search goes on; where the model does not run even as usual, there is nothing to tune.
found, computer = tuned({"batch": 2048}, backend.WHOLE, ALIKE, FLASH, broken=(("batch", 2048),))
assert found.setting == {"batch": 1024}, found.setting
assert tune.run(lambda setting: None, backend.WHOLE, ALIKE) is None
# Luck in one run is found out by the second one.
runs = []


def lucky(setting):
	runs.append(setting)
	fast = setting == {"batch": 1024} and runs.count(setting) == 1
	return {"long": 800.0 if fast else 400.0, "middle": None, "short": 200.0, "wrote": 40.0 if fast else 20.0}


assert tune.run(lucky, backend.WHOLE, ALIKE).setting == {} and runs.count({"batch": 1024}) == 2
# As on the owner's computer on 2026-12-24, the first real one: the model still comes from the disk at the first start, and another program is at work until the second. Nothing is faster than the usual settings there,
# and before this a batch of 1024 was kept and "2.2 times as fast" said of it.
real = {"long": 374.0, "middle": 369.0, "short": 333.0, "wrote": 25.8}


def loaded(slow, fast=None):
	"""A computer whose starts are slower by these shares, one after the other, and then no more. fast: {a setting as text: how much faster it is}."""
	left, starts = list(slow), []

	def trial(setting):
		starts.append(dict(setting))
		share = (left.pop(0) if left else 1.0) * (fast or {}).get(json.dumps(setting, sort_keys=True), 1.0)
		return {name: value * share for name, value in real.items()}
	return trial, starts


cleared = []
trial, starts = loaded((0.45, 0.7))
found = tune.run(trial, backend.SPLIT, ALIKE, FLASH, fresh=lambda: cleared.append(len(starts)))
assert found.setting == {} and found.steady and starts[:4] == [{}] * 4 and starts[-1] == {} and found.usual["long"] == 374.0, (found.setting, starts)
assert cleared == [0, 1, 2, 3], cleared  # how long the pages are is worked out again for each start that everything after it may be held against
trial, starts = loaded((0.45, 0.7), {json.dumps({"batch": 2048}): 1.3})
found = tune.run(trial, backend.SPLIT, ALIKE, FLASH)
assert found.setting == {"batch": 2048} and "1.3 times as fast" in tune.text(found, "llama.cpp build 13696", "Qwen4 35B A3B", "the card"), found.setting
# Another program begins in the middle: every setting looks slow then, and the usual ones too. Nothing is said to be the fastest, and nothing kept.
trial, starts = loaded((1, 1, 1) + (0.5,) * 40)
found = tune.run(trial, backend.SPLIT, ALIKE, FLASH)
assert found.setting == {} and not found.steady
# It ends in the middle: what was measured afterwards looks faster than it is.
trial, starts = loaded((0.5,) * 5)
found = tune.run(trial, backend.SPLIT, ALIKE, FLASH)
assert found.setting == {} and not found.steady and found.usual["long"] == 374.0, (found.setting, found.usual)
assert "The usual settings stay" in tune.unsteady() and "while you are away" in tune.unsteady() and "tune the engine" in tune.unsteady(False)
# On a slow computer it ends in time, with the best until then.
found, computer = tuned({"batch": 8192, "onChip": 128, "threads": 6}, backend.SPLIT, ALIKE, FLASH, load=150.0)
assert not found.whole and computer.now <= tune.MOST_SECONDS + 3 * 150 and found.setting.get("batch") == 8192, (computer.now, found.setting)
# It was stopped, and goes on from what was measured: nothing is started twice.
known, count = {}, [0]
computer = Computer({"batch": 8192, "onChip": 512})
trial = computer.trial(tune.ladders(backend.SPLIT, ALIKE, FLASH))


def stopped(setting):
	count[0] += 1
	if count[0] == 4:
		raise tune.Stopped()
	return trial(setting)


try:
	tune.run(stopped, backend.SPLIT, ALIKE, FLASH, known=known)
	raise AssertionError("it was stopped")
except tune.Stopped:
	assert len(known) == 2 and computer.tried == [{}, {}, {"batch": 2048}], (known, computer.tried)
cleared = []
found = tune.run(stopped, backend.SPLIT, ALIKE, FLASH, known=known, fresh=lambda: cleared.append(1))
assert found.setting == {"batch": 8192, "onChip": 512} and computer.tried.count({"batch": 2048}) == 1 and computer.tried[3:5] == [{}, {"batch": 8192}] and not cleared, computer.tried
# After a break the computer is another one, as with another program at work: everything is measured again.
trial, starts = loaded(())
known = {"{}": {name: value / 2 for name, value in real.items()}, json.dumps({"batch": 2048}): dict(real)}
assert tune.run(trial, backend.SPLIT, ALIKE, FLASH, known=known).setting == {} and starts[:3] == [{}, {}, {"batch": 2048}], starts
# How long the pages are follows how fast this computer reads.
assert tune.lengths(500, backend.SPLIT) == (2400, 1200, 400) and tune.lengths(500, backend.WHOLE) == (2400, 0, 400) and tune.lengths(60, backend.PROCESSOR) == (1200, 0, 400) and tune.lengths(None, backend.SPLIT) == (600, 300, 400)

# --- The engine's options from it ---
card, alone = backend.Backend(backend.DEDICATED, CARD), backend.Backend(backend.CPU, None)
assert backend.engineArgs(card, True, True, cpu=ALIKE) == backend.engineArgs(card, True, True, cpu=ALIKE, tuned={}) == ["-ngl", "auto", "--fit", "on", "--device", "Vulkan0", "-b", "4096", "-ub", "4096", "-tb", "14"]
assert backend.engineArgs(card, True, True, cpu=ALIKE, tuned={"batch": 8192, "onChip": 512, "threads": 6}) == ["-ngl", "auto", "--fit", "on", "--device", "Vulkan0", "-b", "8192", "-ub", "8192", "-t", "6", "-tb", "14"]
assert backend.engineEnv(card, True, {"onChip": 512}) == {"GGML_OP_OFFLOAD_MIN_BATCH": "512"} and backend.engineEnv(card, True) == {"GGML_OP_OFFLOAD_MIN_BATCH": "2048"} and backend.engineEnv(card, False, {"onChip": 512}) == {}
assert backend.engineArgs(card, True, cpu=ALIKE, tuned={"batch": 1024, "flash": "off"}) == ["-ngl", "99", "--device", "Vulkan0", "-b", "2048", "-ub", "1024", "-fa", "off"]
assert backend.engineArgs(alone, False, cpu=HYBRID, tuned={"reading": 99}) == ["-ngl", "0", "--device", "none", "-t", "6", "-tb", "18"]
assert backend.engineArgs(alone, False, cpu=TWO, tuned={"batch": 256}) == ["-ngl", "0", "--device", "none", "-b", "2048", "-ub", "256"]

# --- What is kept, and for which computer ---
folder = os.path.join(work, "engine")
kept = tune.Kept(folder)
name = tune.key("llama.cpp build 13696", "C:/models/Qwen4.gguf", card, True, ALIKE, 31.2)
assert not kept.has(name) and kept.setting(name) == {} and kept.about(name) == ""
result = tune.Result({"batch": 8192}, {"long": 400, "short": 200, "wrote": 20}, {"long": 600, "short": 210, "wrote": 20}, 9, True, 400)
assert kept.keep(name, result, ["llama.cpp build 13696"]) and tune.Kept(folder).setting(name) == {"batch": 8192}
assert "the model writes as fast as before and a long request is read 1.5 times as fast" in kept.about(name), kept.about(name)
# Another build, another model, another chip, another processor, more memory, or the model whole on the chip: tuned anew.
others = [tune.key(*facts) for facts in (("llama.cpp build 13700", "Qwen4.gguf", card, True, ALIKE, 31.2), ("llama.cpp build 13696", "Gemma.gguf", card, True, ALIKE, 31.2),
	("llama.cpp build 13696", "Qwen4.gguf", backend.Backend(backend.VULKAN, BUILT_IN), True, ALIKE, 31.2), ("llama.cpp build 13696", "Qwen4.gguf", card, True, HYBRID, 31.2),
	("llama.cpp build 13696", "Qwen4.gguf", card, True, ALIKE, 63.0), ("llama.cpp build 13696", "Qwen4.gguf", card, False, ALIKE, 31.2), ("llama.cpp build 13696", "Qwen4.gguf", alone, False, ALIKE, 31.2),
	("llama.cpp build 13696", "Qwen4.gguf", backend.Backend(backend.VULKAN, ARM_CHIP), False, ARM, 15.6))]
assert len(set(others + [name])) == 9 and not any(kept.has(other) for other in others)
# A build that is gone leaves nothing behind.
assert kept.keep(others[0], result, ["llama.cpp build 13700"]) and not kept.has(name) and kept.has(others[0])
assert kept.usual(others[0]) and kept.has(others[0]) and kept.setting(others[0]) == {} and "usual settings" in kept.about(others[0])
# What was kept when the usual settings were timed only once does not count: the engine is tuned anew.
with open(kept.path, encoding="utf-8") as f:
	before = json.load(f)
with open(kept.path, "w", encoding="utf-8") as f:
	json.dump({name: {"setting": {"batch": 1024}, "usual": {"long": 170}, "best": {"long": 374}, "day": "2026-12-24", "tried": 10}}, f)
assert all(item["way"] == tune.WAY for item in before.values()) and not tune.Kept(folder).has(name) and tune.Kept(folder).setting(name) == {} and tune.Kept(folder).about(name) == ""
with open(kept.path, "w", encoding="utf-8") as f:
	f.write("{broken")
assert tune.Kept(folder).setting(others[0]) == {} and sorted(os.listdir(folder)) == [tune.FILE]

# --- When ---
for wanted, facts in ((True, dict(idle=200, mains=True)), (True, dict(idle=200, mains=None)), (False, dict(idle=60, mains=True)), (False, dict(idle=200, mains=False)), (False, dict(idle=900, mains=True, busy=True)),
		(False, dict(idle=900, mains=True, listening=True)), (False, dict(idle=900, mains=True, full=True)), (True, dict(idle=0, mains=True, asked=True)), (False, dict(idle=0, mains=False, asked=True)),
		(True, dict(idle=0, mains=True, asked=True, full=True)), (False, dict(idle=0, mains=True, asked=True, rested=20, rest=180)), (True, dict(idle=0, mains=True, asked=True, rested=200, rest=180))):
	facts = dict(dict(busy=False, listening=False), **facts)
	assert tune.mayNow(**facts) == wanted, facts

# --- What the model is asked ---
pages = [tune.page(400, number) for number in range(5)]
assert len({page for page, _colour in pages}) == 5 and {colour for _page, colour in pages} == set(tune.COLOURS)
for page, colour in pages:
	assert page.count(f"painted {colour} last") == 1 and not any(f"painted {other} last" in page for other in tune.COLOURS if other != colour)
assert 1.7 < len(tune.page(2400, 1)[0]) / len(tune.page(1200, 1)[0]) < 2.2
assert tune.figure({"prompt_n": 2400, "prompt_ms": 4800.0}, "prompt") == 500 and tune.figure({}, "prompt") is None and tune.figure(None, "predicted") is None

# --- The words ---
TUNES = ("tune the engine", "Tune the engine for this computer.", "please tune llama.cpp for my computer", "retune the engine", "optimize the engine for my pc", "optimise llama.cpp for this laptop", "make the engine faster",
	"make the engine run as fast as it can on this computer", "find the fastest settings for the engine", "tune the models for this computer", "tune yourself for my computer", "tune visionclaw for this computer",
	"tune goose for my computer", "speed up the engine", "could you tune your engine again")
USUAL = ("stop using the tuned settings of the engine", "use the engine's usual settings", "go back to the usual settings of the engine", "untune the engine", "don't tune the engine")
NOT = ("tune my guitar", "tune in to radio one", "tune the radio", "make nvda speak faster", "make the voice faster", "how do I tune the engine", "why do you tune the engine", "add a tune, don't compile it",
	"which engine do you use", "update the engine", "is the engine tuned for this computer", "make the game faster", "optimize this picture", "speed up the speech", "make the text bigger", "write a program that tunes a guitar",
	"tune the car's engine", "optimize my resume for this job", "make visionclaw speak faster", "find the best settings for my microphone")
for words in TUNES + USUAL:
	found = engines.wish(words) or {}
	assert found.get("job") == engines.TUNE_JOB and found.get("usual") == (words in USUAL), (words, found)
	assert planner.hint(words) == "tune_engine", (words, planner.hint(words))
for words in NOT:
	assert engines.jobOf(words) != engines.TUNE_JOB, words
assert janas.wish("tune the janas engine for my computer") == janas.TUNE_JOB and janas.wish("calibrate janas") == janas.TUNE_JOB
tests = os.path.dirname(os.path.abspath(__file__))
older = 0
for file in ("known.json",) + tuple(sorted(n for n in os.listdir(os.path.join(tests, "eval")) if n.startswith("requests"))):
	with open(os.path.join(tests, "eval", file), encoding="utf-8") as f:
		data = json.load(f)
	for item in data if isinstance(data, list) else data.get("requests", []):
		words = item if isinstance(item, str) else item[0] if isinstance(item, list) else item.get("request", "")
		older += 1
		assert engines.jobOf(words) != engines.TUNE_JOB, (file, words)
assert older > 1000, older

# --- What the user hears ---
said = tune.text(result, "llama.cpp build 13696", "Qwen4 35B A3B", "the graphics card, shared with the processor")
assert "a long request is read 1.5 times as fast" in said and "in 7 minutes" in said and "Goose works with them too" in said, said
for text in (said, tune.unsteady(), tune.unsteady(False), tune.question(), tune.soonText(), tune.soonText(True, False), tune.soonText(False), tune.STOPPED, tune.USUAL, tune.NO_MODEL):
	assert not any(sign in text for sign in ("ubatch", "-ub", "GGML", "flash", "—")), text
assert "plugged in" in tune.soonText(True, False) and "NVDA+Alt+X" in tune.soonText() and "gives way" in tune.question()
shutil.rmtree(work)
print("OK")
