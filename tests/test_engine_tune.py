# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The engine tuned for this computer, on NVDA's side (enginetune.py), against stand-ins for NVDA, the engines, the models and Windows: after an update and when asked, in the background; giving way the moment a model is
needed, also in the middle of a start, and going on from what was measured; stopped by the user; by itself only while the user is away; Janas's own measuring kept only where it helps. No engine is started."""
import builtins
import json
import logging
import os
import shutil
import sys
import tempfile
import threading
import time
import types

import harness  # noqa: F401

builtins._ = lambda text: text
_log = logging.getLogger("visionClaw-test")
_log.debugWarning = _log.warning
said = []
for name, attributes in (
		("addonHandler", {"initTranslation": lambda: None}), ("globalVars", {"appArgs": types.SimpleNamespace(secure=False)}), ("ui", {"message": said.append}),
		("wx", {"CallAfter": lambda fn, *a, **k: fn(*a, **k), "CallLater": lambda ms, fn, *a: None}), ("logHandler", {"log": _log})):
	module = types.ModuleType(name)
	module.__dict__.update(attributes)
	sys.modules.setdefault(name, module)

from visionClaw import engineupdate, enginetune  # noqa: E402
from visionClaw.claw import backend, busy, engines, janas, tune  # noqa: E402
from visionClaw.claw.catalog import CODER, VISION  # noqa: E402
from visionClaw.claw.processor import Cpu  # noqa: E402
from visionClaw.engine import EngineError  # noqa: E402

work = tempfile.mkdtemp(prefix="vc-enginetune-")
CARD = backend.Device("Vulkan0", "NVIDIA GeForce RTX 5060 Laptop GPU", 7810, 7000, True)
windows = {"idle": 0.0, "mains": True, "full": False, "reads": False}
enginetune.idleSeconds, enginetune.onMains = lambda: windows["idle"], lambda: windows["mains"]
share = {"busy": 0.05}
enginetune.busyShare = lambda stop, seconds=1.0: share["busy"]
enginetune.fullScreen, enginetune._readsOn = lambda: windows["full"], lambda: windows["reads"]
enginetune.processor.facts, enginetune.hardware.memoryGb = lambda: Cpu(8, 8, 16, 16), lambda: 31.2
HELP = "-ub,   --ubatch-size N   physical maximum batch size\n-fa,   --flash-attn [on|off|auto]       set Flash Attention use"
engineupdate._run = lambda exe, arguments: HELP


class FakeEngine:
	"""An engine that reads fastest with batches of 8192 and the chip's help from 512 pieces on."""
	starts, slow, wrong, broken = [], 0.0, (), ()
	alive = 0

	def __init__(self, folder, logPath=None, extraArgs=(), kind=None):
		assert folder == os.path.join(work, "engine", "b13696") and list(extraArgs) == ["--no-warmup"], (folder, extraArgs)
		self.killed = threading.Event()

	def ensure(self, model, mmproj, args, context, env=None):
		FakeEngine.starts.append((os.path.basename(model), tuple(args), dict(env or {}), context))
		if self.killed.wait(FakeEngine.slow):
			raise EngineError("the engine stopped while loading the model")
		self.batch = int(args[args.index("-ub") + 1]) if "-ub" in args else 512
		self.chip = int((env or {}).get("GGML_OP_OFFLOAD_MIN_BATCH", 32))
		if self.batch in FakeEngine.broken:
			raise EngineError("out of memory")
		FakeEngine.alive += 1
		self.up = True

	up = False

	def chat(self, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None):
		text = messages[-1]["content"]
		if cancel.is_set() or self.killed.is_set():
			return None
		if text == tune.WRITE:
			info["timings"] = {"predicted_n": 96, "predicted_ms": 96 * 1000 / 20.0}
			return "one, two, three"
		pieces = len(text) // 4
		rate = 100 + 60 * (self.batch >= 8192) + 40 * (self.batch >= 4096) + 50 * (self.chip <= 512)
		info["timings"] = {"prompt_n": pieces, "prompt_ms": pieces * 1000 / rate}
		colour = next(c for c in tune.COLOURS if f"painted {c} last" in text)
		return json.dumps({"colour": colour if self.batch not in FakeEngine.wrong else "none"})

	def abort(self):
		self.killed.set()

	def stop(self):
		if self.up:
			FakeEngine.alive -= 1
			self.up = False


enginetune.Engine = FakeEngine


class Runtime:
	def __init__(self):
		self.engineName, self.working, self.quiet, self.stopped, self.warm, self.ensured = "llama.cpp build 13696", False, 1000.0, 0, False, []
		self.giveWay = None

	def chain(self):
		return [backend.Backend(backend.DEDICATED, CARD)]

	def inJanas(self, entry):
		return entry.get("janas", False)

	def loaded(self, role):
		return self.warm

	def isBusy(self, role=None):
		return self.working

	def rested(self):
		return self.quiet

	def stopWhenIdle(self, cancel=None):
		self.stopped += 1

	def ensure(self, role, context=None, cancel=None):
		if self.giveWay:
			self.giveWay()
		self.ensured.append(role)


class Janas:
	"""Janas-LLM as janasupdate.Keeper has it: timed, and measuring itself."""

	def __init__(self):
		self.here, self._working, self.folder, self.figures, self.kept = None, threading.Lock(), os.path.join(work, "engine", "janas"), [], {}

	def using(self):
		return self.here

	def all(self):
		return [self.here] if self.here else []

	def time(self, entry, path, version, folder, job, cancel, llama=True):
		return {"janas": self.figures.pop(0)}

	def tests(self):
		return self.kept

	def keepTest(self, path, test):
		self.kept[os.path.basename(path)] = test

	def calibrate(self, entry, path, job, cancel):
		with open(os.path.join(self.folder, janas.CACHE, "threads.txt"), "w") as f:
			f.write("measured")
		self.keepTest(path, {"janas": self.figures.pop(0), "version": "v2026.12.16"})
		return "Janas-LLM measured how it runs fastest here, in 5 minutes."


def plugged(entries):
	"""A plugin with these models in use and the engine b13696."""
	folder = os.path.join(work, "engine", "b13696")
	os.makedirs(folder, exist_ok=True)
	conf = {"engineTune": "idle"}
	models = []
	for entry in entries:
		path = os.path.join(work, entry["file"])
		open(path, "wb").close()
		models.append((entry, path, None))
	using = {"build": 13696, "dir": folder, "flags": ["--no-warmup"]}
	keeper = types.SimpleNamespace(using=lambda: using, all=lambda: [using], modelsToTest=lambda: models, args=lambda using=None: ["--no-warmup"])
	plugin = types.SimpleNamespace(runtime=Runtime(), engines=keeper, janas=Janas(), board=busy.Board(said.append, lambda: 0), clawAsk=None)
	plugin.voice = types.SimpleNamespace(listening=lambda: False)
	plugin.tuner = enginetune.Tuner(plugin, work, lambda: conf)
	plugin.runtime.giveWay = plugin.tuner.giveWay
	plugin.conf = conf
	return plugin


def fresh():
	shutil.rmtree(os.path.join(work, "engine"), ignore_errors=True)
	os.makedirs(os.path.join(work, "engine", "janas", janas.CACHE))
	FakeEngine.starts, FakeEngine.slow, FakeEngine.wrong, FakeEngine.broken = [], 0.0, (), ()
	said.clear()
	windows.update(idle=0.0, mains=True, full=False, reads=False)


def until(condition, what, seconds=8):
	end = time.monotonic() + seconds
	while not condition():
		assert time.monotonic() < end, what
		time.sleep(0.01)


QWEN = {"id": "qwen4-35b-a3b", "name": "Qwen4 35B A3B", "role": VISION, "memoryGb": 26.2, "quant": "Q4_K_M", "file": "qwen4.gguf"}
card = backend.Backend(backend.DEDICATED, CARD)

# --- Right after an update: in the background, and what was found is what the runtime starts the model with ---
fresh()
plugin = plugged([QWEN])
tuner = plugin.tuner
plugin.runtime.warm = True
sentence = tuner.afterUpdate()
assert "in the background" in sentence and "5 to 15 minutes" in sentence, sentence
until(lambda: said, "it is said when it is done")
assert len(said) == 1 and "a long request is read 1.8 times as fast" in said[0] and "Qwen4 35B A3B" in said[0] and "shared with the processor" in said[0], said
model = os.path.join(work, "qwen4.gguf")
assert tuner.settingFor(model, card, True) == {"batch": 8192, "onChip": 512} and tuner.settingFor(model, card, False) == {}, tuner.kept._all()
assert FakeEngine.starts[0][1] == tuple(backend.engineArgs(card, False, True)) and FakeEngine.starts[0][3] == 8192 and FakeEngine.alive == 0, FakeEngine.starts[0]
assert plugin.runtime.stopped == 1 and plugin.runtime.ensured == [VISION], "the model that was in memory is there again"
assert not plugin.board.running() and not tuner.running and not tuner.pending() and tuner.afterUpdate() == ""
assert "It is tuned for this computer since" in tuner.infoText()
assert sorted(os.listdir(os.path.join(work, "engine"))) == ["b13696", "janas", tune.FILE]
# Asked in words: tuned once more; the usual settings again in words.
tools = {}
enginetune.register(plugin, lambda name, description, fn, fields=None, **options: tools.setdefault(name, (fn, options)), lambda description, **extra: {}, None, None, None)
task = types.SimpleNamespace(request="tune the engine")
starts = len(FakeEngine.starts)
assert "now, in the background" in tools["tune_engine"][0](task, asked="tune the engine")
until(lambda: len(said) == 2, "tuned again")
assert len(FakeEngine.starts) > starts + 4
assert "usual settings again" in tools["tune_engine"][0](task, asked="use the engine's usual settings")
assert tuner.settingFor(model, card, True) == {} and not tuner.pending(), "and nothing is tried again by itself"
tuner.close()

# --- It gives way the moment a model is needed, in the middle of a start too, and goes on later from there ---
fresh()
plugin = plugged([QWEN])
tuner = plugin.tuner
enginetune.REST_SECONDS = 180.0
FakeEngine.slow = 0.15
assert tuner.begin()
until(lambda: len(FakeEngine.starts) >= 3, "it works")
FakeEngine.slow = 30.0
# What the usual settings answered stays the measure when it goes on: a setting with which the model answers wrongly is none then either.
FakeEngine.wrong = (256,)
started = len(FakeEngine.starts)
until(lambda: len(FakeEngine.starts) > started, "a start that takes long")
began = time.monotonic()
plugin.runtime.quiet = 0.0
plugin.runtime.ensure(CODER)
assert time.monotonic() - began < 3 and not tuner.running and FakeEngine.alive == 0 and not said, "whoever needs a model waits a moment only"
measured = {key: dict(value) for key, value in tuner._known.items()}
assert len(next(iter(measured.values()))) >= 2 and tuner.asked and tuner.pending()
# While models are used it waits; once they rest it goes on, without measuring again what it knows.
FakeEngine.slow, FakeEngine.starts = 0.0, []
assert not tuner._mayNow()
plugin.runtime.quiet = 200.0
tuner._wake.set()
until(lambda: said, "it went on")
assert tuner.settingFor(model, card, True) == {"batch": 8192, "onChip": 512}
assert next(iter(tuner._fixed.values()))["right"] == [True, True, True]
usual = [at for at, start in enumerate(FakeEngine.starts) if start[1] == tuple(backend.engineArgs(card, False, True)) and start[2] == backend.engineEnv(card, True)]
assert usual == [0, len(FakeEngine.starts) - 1], "the usual settings once, to see whether the computer is as it was, and once at the end"
tuner.close()

# --- Another program needs the processor: a start waits for it, in all no longer than it may; and figures that cannot be compared are not kept ---
fresh()
plugin = plugged([QWEN])
tuner = plugin.tuner
enginetune.CALM_SECONDS = 60.0
share["busy"] = 0.8
assert tuner.begin()
until(lambda: "Waiting until the computer has less to do" in plugin.board.progressText(), "it waits")
assert not FakeEngine.starts
share["busy"] = 0.1
until(lambda: said, "it went on")
assert "VisionClaw tuned" in said[0] and tuner.settingFor(model, card, True) == {"batch": 8192, "onChip": 512}, said
tuner.close()
real = tune.run
for asked, mode in ((True, "idle"), (True, "asked"), (False, "idle")):
	fresh()
	plugin = plugged([QWEN])
	tuner = plugin.tuner
	plugin.conf["engineTune"] = mode
	windows["idle"] = 400
	tune.run = lambda *given, **more: tune.Result({}, {"long": 374}, {"long": 374}, 9, True, 300, steady=False)
	tuner.asked = asked
	heard = tuner.round()
	assert heard == (tune.unsteady(mode == "idle") if asked else "") and not tuner.kept._all() and not tuner.asked and tuner.pending() and not tuner._mayNow(), (asked, mode, heard)
	tuner._notBefore = 0.0
	assert tuner._mayNow() == (mode == "idle")
	tuner.round()
	tuner.round()
	assert not tuner.pending(), "three times is enough while NVDA runs"
	tune.run = real
	assert tuner.begin(again=True) and tuner.pending()
	tuner.close()

# --- Stopped by the user: the usual settings, and no new try by itself ---
fresh()
plugin = plugged([QWEN])
tuner = plugin.tuner
FakeEngine.slow = 0.3
tuner.begin()
until(lambda: plugin.board.running() and len(FakeEngine.starts) >= 2, "it works")
assert "Tuning the engine for this computer" in plugin.board.progressText() and "Trying setting" in plugin.board.progressText(), plugin.board.progressText()
assert plugin.board.due(time.monotonic() + 1000) == [], "it works in the background, so no status updates"
assert plugin.board.stop() == 1
until(lambda: said, "it is said")
assert said == [tune.STOPPED] and not tuner.kept._all() and not tuner.pending() and not tuner.asked, said
tuner.close()

# --- By itself: only while the user is away, plugged in, with nothing on the whole screen; and the user who comes back has the computer at once ---
fresh()
plugin = plugged([QWEN])
tuner = plugin.tuner
for facts, may in ((dict(idle=30), False), (dict(idle=400), True), (dict(idle=400, mains=False), False), (dict(idle=400, full=True), False), (dict(idle=400, reads=True), False)):
	windows.update(dict(dict(idle=0.0, mains=True, full=False, reads=False), **facts))
	assert tuner._mayNow() == may, facts
windows.update(idle=400, mains=True, full=False, reads=False)
plugin.conf["engineTune"] = "asked"
assert not tuner._mayNow() and "tune the engine" in tuner.afterUpdate() and not tuner.asked, "the user chose only when asked"
plugin.conf["engineTune"] = "idle"
job = plugin.board.begin("working on your request")
assert not tuner._mayNow(), "VisionClaw works"
plugin.board.end(job)
FakeEngine.slow = 0.2
worker = tuner._thread = threading.Thread(target=lambda: said.append(tuner.round()))
worker.start()
until(lambda: len(FakeEngine.starts) >= 2, "it works")
windows["idle"] = 0.0
worker.join(5)
assert not worker.is_alive() and said == [""] and tuner.pending() and FakeEngine.alive == 0, said
# Away again: done, and told once the user is back.
said.clear()
FakeEngine.slow = 0.0
windows["idle"] = 400
worker = tuner._thread = threading.Thread(target=lambda: tuner._tell(tuner.round()))
worker.start()
until(lambda: not tuner.pending(), "done")
time.sleep(0.3)
assert not said and worker.is_alive(), "nobody is there to hear it"
windows["idle"] = 3.0
worker.join(8)
assert len(said) == 1 and "VisionClaw tuned llama.cpp build 13696" in said[0], said
tuner.close()

# --- A setting with which the model answers something else, or does not start, is none ---
for field, value in (("wrong", (8192,)), ("broken", (8192,))):
	fresh()
	setattr(FakeEngine, field, value)
	plugin = plugged([QWEN])
	assert plugin.tuner.begin()
	until(lambda: said, "done")
	assert plugin.tuner.settingFor(model, card, True) == {"onChip": 512}, (field, plugin.tuner.kept._all())
	# The runtime could not start the model with it later, as with less room on the chip: the usual settings from then on.
	plugin.tuner.failed(model, card, True)
	assert plugin.tuner.settingFor(model, card, True) == {} and not plugin.tuner.pending()
	plugin.tuner.close()

# --- A model that runs in Janas-LLM: its own measuring, kept only where a long request is answered sooner ---
for after, kept in (({"wait": 20.0, "wrote": 12.0}, True), ({"wait": 40.0, "wrote": 12.0}, False)):
	fresh()
	plugin = plugged([dict(QWEN, janas=True)])
	keeper = plugin.janas
	keeper.here = {"version": "v2026.12.16", "dir": work}
	cache = os.path.join(keeper.folder, janas.CACHE)
	with open(os.path.join(cache, "threads.txt"), "w") as f:
		f.write("before")
	keeper.figures = [{"wait": 30.0, "wrote": 12.0}, after]
	assert plugin.tuner.begin()
	until(lambda: said, "done")
	assert open(os.path.join(cache, "threads.txt")).read() == ("measured" if kept else "before") and os.listdir(keeper.folder) == [janas.CACHE], os.listdir(keeper.folder)
	assert ("measured how" in said[0]) == kept and ("so they stay" in said[0]) != kept and keeper.kept["qwen4.gguf"]["janas"]["wait"] == (20.0 if kept else 30.0), said
	assert not plugin.tuner.pending() and not FakeEngine.starts and keeper._working.acquire(blocking=False)
	plugin.tuner.close()

# --- No model, or an engine that is not there: nothing is begun ---
fresh()
plugin = plugged([])
tools.clear()
enginetune.register(plugin, lambda name, description, fn, fields=None, **options: tools.setdefault(name, (fn, options)), lambda description, **extra: {}, None, None, None)
assert tools["tune_engine"][0](task, asked="tune the engine") == tune.NO_MODEL and plugin.tuner.afterUpdate() == "" and plugin.tuner.infoText() == ""

# --- A fault of its own ends nothing, and after the third it is left alone ---
fresh()
plugin = plugged([QWEN])
tuner, faults = plugin.tuner, []
tuner.round = lambda: faults.append(1) or 1 / 0
for count in (1, 2, 3):
	tuner.asked = True
	tuner.start()
	tuner._wake.set()
	until(lambda: len(faults) == count, "a fault")
until(lambda: tuner._thread is None, "left alone")
assert not said and not plugin.board.running() and not tuner.asked

# --- Windows' own answers, read for real: they only look ---
import importlib  # noqa: E402
real = importlib.reload(enginetune)
assert 0 <= real.busyShare(threading.Event(), 0.2) <= 1 and real._times()[1] > real._times()[0] > 0
assert 0 <= real.idleSeconds() < 4e6 and real.onMains() in (True, False, None) and real.fullScreen() in (True, False)
shutil.rmtree(work, ignore_errors=True)
print("OK")
