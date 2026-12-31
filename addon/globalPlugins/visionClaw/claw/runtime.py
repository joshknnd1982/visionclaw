# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - runs the two models. Each has its own engine process, started when first needed, on the best
# backend that works (dedicated graphics card, then Vulkan, then the processor). The context size grows when a
# request needs more. When both models do not fit on one graphics chip, the second goes to another chip or to
# the processor so both stay loaded; only when there is no room anywhere do they take turns. No NVDA dependencies.

import contextlib
import os
import threading
import time

from . import backend, host, enginekinds, engines as enginesModule, gguf, janas, pace, reading, speed
from .catalog import CODER, PICTURES as SEES, VISION, displayName, expertsGb, inputsText, isJns, isMoe, isPlanner, loadedInputs
from . import debuglog
from ..engine import Engine, EngineError, imageMessages

try:
	from logHandler import log
except ImportError:
	import logging
	log = logging.getLogger("visionClaw")
	log.debugWarning = log.warning

# The engine that reads pictures while the model for looking and planning runs in an engine that gives it text only
# (Janas-LLM; the owner, 2026-12-21: "A small seeing model beside it"): a model that sees, in llama.cpp.
EYES = "pictures"
SLOTS = (VISION, CODER, EYES)
DEFAULT_CONTEXT = {VISION: 4096, CODER: 8192, EYES: 4096}
GOOSE_ENGINE = "Goose works with the engine llama.cpp only, and the model runs in another one now. Choose llama.cpp for the models, then try again."
# The context a model in Janas starts with, and the most a question gets there: a start again for more context empties its
# memory, and the next question waits (docs/STATUS.md, "Janas-LLM measured").
JANAS_CONTEXT, JANAS_MOST = 16384, 32768
# A model for pictures that needs more memory than this, in GB, is passed over where a smaller one is here: it stays beside a
# model that takes most of the memory. Qwen3.5 4B in Q4_K_M fits, the 9B does not.
EYES_GB = 4.5
# How much of a graphics card must be free before a model goes back to it (moveBack): then no other program uses it for much.
FREE_CARD = 0.8
# Said where the engine's program is not on this computer (Engine.present): what happened, and the words that get one.
ENGINE_MISSING = (
	"VisionClaw's engine is not on this computer: its program vcengine.exe is missing, so no model can start. Say "
	"\"update the engine\" to download llama.cpp's newest build, after a question, or install VisionClaw again.")
if host.LINUX:
	ENGINE_MISSING = (
		"VisionClaw's engine is not on this computer: the program llama-server of llama.cpp was not found, so no model can start. Install "
		"VisionClaw's package, which brings it along, or the system's package llama-cpp, and restart Linda.")
CONTEXT_SIZES = (4096, 8192, 16384, 32768)
# Memory kept free for Windows and other programs when deciding whether both models fit.
SPARE_GB = 1.0
# Graphics memory kept free on a chip when deciding whether another model fits on it.
GPU_SPARE_GB = 0.3
# Memory kept aside, besides the model and its context, for what the engine works out while it answers: a rough figure,
# not measured, used only for how much context fits (contextCeiling).
COMPUTE_GB = 0.5


class ModelMissing(EngineError):
	"""The model for a role has not been downloaded."""

	def __init__(self, role):
		super().__init__(f"The {role} model has not been downloaded.")
		self.role = role


def contextFor(tokens):
	"""The smallest context size that holds this many tokens."""
	for size in CONTEXT_SIZES:
		if tokens <= size:
			return size
	return CONTEXT_SIZES[-1]


def _isJanas(engine):
	return getattr(engine, "kind", enginekinds.LLAMA).ident == enginekinds.JANAS_ID


def _hasPicture(messages):
	return any(isinstance(part, dict) and part.get("type") == "image_url" for message in messages or ()
		if isinstance(message.get("content"), list) for part in message["content"])


NO_EYES = (
	"No model that sees pictures is on this computer, and the model chosen for planning is given text only. Download a small one, "
	"such as Qwen3.5 2B, in the models window, NVDA+Alt+M. It is then used for pictures by itself.")


class ModelRuntime:
	"""settings() returns the user's choices: {"backend", "visionModel", "coderModel"}.
	freeMemoryGb() returns the memory Windows still has free, or None."""

	def __init__(self, engineDir, catalog, settings, freeMemoryGb=None, logPaths=None):
		logPaths = logPaths or {}
		self.catalog = catalog
		self._settings = settings
		self._freeMemoryGb = freeMemoryGb or (lambda: None)
		self.engines = {slot: Engine(engineDir, logPaths.get(slot)) for slot in SLOTS}
		# llama.cpp's folder and extra arguments, for a slot that ran in another engine; and Janas-LLM where it is here
		# (useJanas), or None.
		self._llama = (engineDir, ())
		self._janas = None
		self._lock = threading.RLock()
		self._idle = threading.Condition()
		self._busy = {slot: 0 for slot in SLOTS}
		self._lastUse = {slot: time.monotonic() for slot in SLOTS}
		self._failed = set()
		self._devices = None
		# The most context each model may have here, as last worked out, so that a change is written to the log once.
		self._ceilings = {}
		# The model a hard case uses for this thread's request alone (hardCase), or None.
		self._local = threading.local()
		# What was found fastest for a model on this computer (enginetune.py): tuned(model, choice, split) gives the settings,
		# untuned is told where the engine did not start with them, and giveWay ends a tuning that is under way.
		self.tuned = self.untuned = self.giveWay = None
		# The backend each engine is running on, and whether its model is split between a chip and the processor.
		self.backends = {slot: None for slot in SLOTS}
		self.split = {slot: False for slot in SLOTS}
		# How fast each model really answers here, timed with every question (claw/pace.py). In memory only.
		self.pace = pace.Pace()
		# The engine the models run in, in words ("llama.cpp build 12651"), as the add-on read it (engineupdate.py), for
		# aboutText; "" where nobody said.
		self.engineName = ""
		# The engine to go back to from the one in use, in words, or "": a function NVDA's side gives
		# (engineupdate.Keeper.olderName), asked only where a model started on no choice (startFailed).
		self.olderEngine = None

	# --- What is available ---

	def devices(self, refresh=False):
		if self._devices is None or refresh:
			self._devices = backend.listDevices(self.engines[VISION].exe)
		return self._devices

	def chain(self):
		"""Backends still worth trying, best first."""
		choice = self._settings().get("backend", backend.AUTO)
		chain = [b for b in backend.plan(choice, self.devices()) if backend.key(b) not in self._failed]
		return chain or [backend.Backend(backend.CPU, None)]

	def entry(self, role):
		if role == EYES:
			return self.eyes()
		over = getattr(self._local, "over", None)
		if over is not None:
			return over
		preferred = self._settings().get("visionModel" if role == VISION else "coderModel")
		return self.catalog.selected(role, preferred)

	def slots(self):
		"""The engines there are, by the job each serves."""
		return [slot for slot in SLOTS if slot in self.engines]

	# --- Janas-LLM, a second engine (claw/janas.py) ---

	def useJanas(self, here, root="", gpu=True, opens=None):
		"""Which Janas-LLM a model may run in from now on (janasupdate.py). here: its record with "dir" (janas.installed), or
		None where none is here; root: the folder engine of VisionClaw's data; gpu: whether its own check found the graphics
		chip to compute rightly; opens(path): whether it can open a model file, None where that was not asked. A model that
		runs in the one before is stopped once no answer is being written."""
		with self._idle:
			while any(self._busy[slot] for slot in self.slots() if _isJanas(self.engines[slot])):
				self._idle.wait(0.2)
			for slot in self.slots():
				if _isJanas(self.engines[slot]):
					self._llamaAgain(slot)
			self._janas = dict(here, root=root, gpu=gpu, opens=opens) if here else None

	def _llamaAgain(self, slot):
		"""The engine of a slot is llama.cpp's again; what ran in it is stopped."""
		self.engines[slot].useDir(*self._llama, kind=enginekinds.LLAMA)
		self.backends[slot] = None
		self.split[slot] = False

	def inJanas(self, entry):
		"""Whether this model runs in Janas-LLM: a model in Janas's own format always; a mixture of experts, the kind of model
		Janas is made for, where the user chose Janas, it is here, and it can open the file. Every other model runs in
		llama.cpp whatever the choice."""
		if isJns(entry):
			return True
		if not entry or not isMoe(entry) or self._janas is None:
			return False
		if self._settings().get("engineKind", enginekinds.LLAMA_ID) != enginekinds.JANAS_ID:
			return False
		opens = self._janas.get("opens")
		return opens is None or opens(self.catalog.paths(entry)[0]) is not False

	def blind(self, entry):
		"""Whether the model chosen for looking and planning is given no pictures, so that they go to another (eyes)."""
		return isPlanner(entry) or self.inJanas(entry)

	def eyes(self):
		"""The model that is asked about pictures while the model for looking and planning is given none (blind): the one the user
		chose (picturesModel), else the largest model that sees, is on this computer, is no mixture of experts and is small
		enough to stay beside it (EYES_GB), else the smallest one that sees; the model itself in llama.cpp, where no other
		sees. None where no model here sees."""
		found = [e for e in self.catalog.installed(VISION) if SEES in loadedInputs(e)]
		wanted = self._settings().get("picturesModel") or ""
		for entry in found:
			if entry["id"] == wanted:
				return entry
		beside = [e for e in found if not isMoe(e) and e["memoryGb"] <= EYES_GB]
		if beside:
			return max(beside, key=lambda e: e["memoryGb"])
		return min(found, key=lambda e: (isMoe(e), e["memoryGb"]), default=None)

	def _roleFor(self, role, messages):
		"""The role that answers these messages: a picture for a model that is given none goes to the model for pictures."""
		if role != VISION or not _hasPicture(messages) or not self.blind(self.entry(VISION)):
			return role
		if self.eyes() is None:
			raise EngineError(NO_EYES)
		return EYES

	def _stopIdle(self, slots, why):
		"""Unload these slots where they run and no answer is being written there. Returns whether any was unloaded."""
		found = False
		for slot in slots:
			if self.engines[slot].running and not self._busy[slot]:
				debuglog.log("runtime", f"Unloading the {slot} model to make room for {why}.")
				self.stop(slot)
				found = True
		return found

	def _ensureJanas(self, slot, entry, model, want, cancel):
		"""Start a model in Janas-LLM, always with a limit for its memory from what is free now (janas.cacheGb), or give the
		one that runs. Never tries another engine by itself: what went wrong is said with the words that go back."""
		name = displayName(entry).split(", used for")[0]
		here, engine = self._janas, self.engines[slot]
		if here is None:
			raise EngineError(f"{name} needs an engine that is not here. {janas.NOT_HERE}")
		if engine.running and _isJanas(engine) and engine.modelPath == model and engine.context >= min(want, entry["maxContext"]):
			return engine
		want = min(max(want, JANAS_CONTEXT), entry["maxContext"], JANAS_MOST)
		with self._idle:
			while self._busy[slot]:
				if cancel is not None and cancel.is_set():
					raise EngineError("Cancelled.")
				self._idle.wait(0.2)
		if not _isJanas(engine) or engine.engineDir != here["dir"]:
			engine.useDir(here["dir"], (), janas.KIND)
		if not engine.present:
			raise EngineError(janas.NOT_HERE)
		engine.stop()
		experts, dense = expertsGb(entry, gguf.expertBytes(model))
		cache = janas.cacheGb(self._freeMemoryGb(), experts, dense)
		if (cache is None or cache < experts) and self._stopIdle([s for s in self.slots() if s != slot], name):
			cache = janas.cacheGb(self._freeMemoryGb(), experts, dense)
		if cache is None:
			raise EngineError(janas.notStartedText(name, janas.tooLittleText(name, self._freeMemoryGb() or 0)))
		chain = self.chain()
		choice = chain[0] if here.get("gpu") else backend.Backend(backend.CPU, None)
		gpu = choice.kind != backend.CPU
		try:
			engine.ensure(model, None, janas.engineArgs(cache, os.path.join(here["root"], janas.FOLDER, janas.CACHE), gpu), want,
				env=janas.environment(here["root"]))
		except EngineError as e:
			debuglog.error("runtime", f"The {slot} model did not start in {janas.named(here)}", e)
			raise EngineError(janas.notStartedText(name, e)) from e
		debuglog.log("runtime", f"{name} runs in {janas.named(here)}, with at most {cache:g} of {experts:.1f} GB of experts in memory.")
		self.backends[slot], self.split[slot] = choice, gpu
		return engine

	@contextlib.contextmanager
	def hardCase(self, entry):
		"""Use the model for hard cases (claw/hardcase.py) for both jobs, for what this thread asks inside the with
		block, and for nothing else: one model writes and reviews, and the everyday models are unloaded so that it
		gets the graphics card. It reads and writes text only. Afterwards it is unloaded again, so that the everyday
		models come back with the next request."""
		path = self.catalog.paths(entry)[0]
		self._local.over = entry
		try:
			with self._idle:
				for slot in self.slots():
					engine = self.engines[slot]
					if engine.running and engine.modelPath != path and not self._busy[slot]:
						debuglog.log("runtime", f"Unloading the {slot} model to make room for the model for hard cases.")
						self.stop(slot)
			yield
		finally:
			self._local.over = None
			with self._idle:
				for slot in self.slots():
					if self.engines[slot].running and self.engines[slot].modelPath == path and not self._busy[slot]:
						self.stop(slot)

	@contextlib.contextmanager
	def chatting(self, entry):
		"""Use this model for both jobs for what this thread asks inside the with block: the model the user chose in the
		VisionClaw chat's Model list (docs/PLAN-chatbot.md, 4.6; the owner, 2026-12-15: "visionclaw chatbot must always
		respect the model used"). Also where the user lets VisionClaw pick, and also an abliterated model. Unlike hardCase
		nothing is unloaded, before or after: the model stays loaded between the chat's turns, as a model of the settings
		does. entry None: the models the settings say, as for any request."""
		if entry is None:
			yield
			return
		before = (getattr(self._local, "over", None), getattr(self._local, "chat", False))
		self._local.over, self._local.chat = entry, True
		try:
			yield
		finally:
			self._local.over, self._local.chat = before

	@contextlib.contextmanager
	def withRoom(self, wide=True):
		"""A model this thread starts, or starts again with more context, inside the with block gets all the context this
		computer holds for it at once: a chat with files attached, whose questions soon need it. Started smaller, it was
		loaded a second time at the second question and read everything again (measured on 2026-12-21 with Qwen3.5 4B on
		the processor alone: 5,507 tokens, where 2,500 of them were new). A model that runs with enough is left alone."""
		before = getattr(self._local, "wide", False)
		self._local.wide = bool(wide)
		try:
			yield
		finally:
			self._local.wide = before

	def inChat(self):
		"""Whether this thread uses the model the user chose in the chat (chatting)."""
		return bool(getattr(self._local, "chat", False)) and getattr(self._local, "over", None) is not None

	def inHardCase(self):
		"""Whether this thread is in a hard case: then the model for hard cases does every job."""
		return getattr(self._local, "over", None) is not None and not getattr(self._local, "chat", False)

	def hasModel(self, role):
		return self.entry(role) is not None

	def _slot(self, role):
		"""Which engine serves a role. When both roles use the same model file, the vision engine serves both."""
		if role == CODER:
			coder, vision = self.entry(CODER), self.entry(VISION)
			if coder and vision and self.catalog.paths(coder)[0] == self.catalog.paths(vision)[0]:
				return VISION
		return role

	def otherEngine(self, role):
		"""The name of the engine the model for a role runs in where that is not llama.cpp, else ""."""
		entry = self.entry(role)
		return janas.NAME if entry is not None and self.inJanas(entry) else ""

	def loaded(self, role):
		"""Whether the model for a role is in memory now and answers without being started first. For what is said
		while the user waits (claw/busy.py): a large model can take a minute to start."""
		entry = self.entry(role)
		if entry is None:
			return False
		slot = self._slot(role)
		engine = self.engines[slot]
		model = self.catalog.paths(entry if slot == role else self.entry(VISION))[0]
		return bool(engine.running and engine.modelPath == model)

	def gemmaThinking(self):
		"""The user's choice of how Gemma 4 thinks for itself (llm.GEMMA_THINKING, the setting gemmaThinking): "follow"
		where the settings do not say."""
		mode = self._settings().get("gemmaThinking", "follow")
		return mode if mode in ("follow", "off", "short", "long") else "follow"

	def oneModel(self):
		"""Whether one model does both jobs: the same model file is chosen for vision and for code. Then there
		are not two models that could agree, and the user must never be told that there are."""
		return self._slot(CODER) == VISION

	def resetFailures(self):
		"""Try every backend again, for example after the user changed the graphics setting."""
		self._failed.clear()
		self._devices = None

	def useEngine(self, engineDir, extraArgs=(), name="", cancel=None):
		"""Run the models with the engine in another folder from now on: a newer build of llama.cpp, or the one before
		it (claw/engines.py). Waits until no answer is being written, stops both engines, and tries every backend again,
		since a newer engine may reach a graphics chip an older one could not. name: the engine in words, for aboutText."""
		with self._idle:
			while any(self._busy.values()):
				if cancel is not None and cancel.is_set():
					raise EngineError("Cancelled.")
				self._idle.wait(0.2)
			self._llama = (engineDir, tuple(extraArgs))
			for slot in self.slots():
				if not _isJanas(self.engines[slot]):
					self._llamaAgain(slot)
			self.resetFailures()
			self.engineName = name or self.engineName
		debuglog.log("runtime", f"The models now run with the engine in {engineDir}" + (f", {name}" if name else "") + ".")

	def stopWhenIdle(self, cancel=None):
		"""Unload both models once no answer is being written, so that a graphics card has room for something else,
		such as a newer engine being tested (engineupdate.py). They start again when they are next needed."""
		if self.giveWay is not None:
			self.giveWay()
		with self._idle:
			while any(self._busy.values()):
				if cancel is not None and cancel.is_set():
					raise EngineError("Cancelled.")
				self._idle.wait(0.2)
			self.stop()

	# --- Starting and stopping ---

	def ensure(self, role, context=None, cancel=None):
		"""Make the model for a role ready, with at least this context size. Returns its engine."""
		if self.giveWay is not None:
			self.giveWay()
		entry = self.entry(role)
		if entry is None:
			raise ModelMissing(role)
		slot = self._slot(role)
		if slot != role:
			entry = self.entry(VISION)
		model, mmproj = self.catalog.paths(entry)
		engine = self.engines[slot]
		usual = DEFAULT_CONTEXT[role]
		if slot == VISION and self.oneModel():
			# One model does both jobs. Started with the smaller of the two usual sizes, it had to be loaded a
			# second time as soon as the other job came up: several gigabytes read twice for the first request.
			usual = max(DEFAULT_CONTEXT.values())
		want = min(context or usual, entry["maxContext"])
		if self.inJanas(entry) and slot != EYES:
			with self._lock:
				return self._ensureJanas(slot, entry, model, want, cancel)
		with self._lock:
			if _isJanas(engine):
				# The model ran in another engine and the user went back, or another model was chosen.
				with self._idle:
					while self._busy[slot]:
						if cancel is not None and cancel.is_set():
							raise EngineError("Cancelled.")
						self._idle.wait(0.2)
				self._llamaAgain(slot)
			if engine.running and engine.modelPath == model:
				want = max(want, engine.context)  # the context only grows while the engine runs
				if engine.context == want:
					return engine
			if getattr(self._local, "wide", False):
				room = self.contextCeiling(role)
				if room:
					want = max(want, min(room, entry["maxContext"]))
			# Restarting would cut off an answer that is being written.
			with self._idle:
				while self._busy[slot]:
					if cancel is not None and cancel.is_set():
						raise EngineError("Cancelled.")
					self._idle.wait(0.2)
			if not getattr(engine, "present", True):
				# Said at once, and no graphics chip is tried and given up for it: the engine's program is not there,
				# which is no fault of a chip. An old engine is deleted once a newer one works (engineupdate.py), so
				# this is reached only where the one in use was taken away afterwards.
				raise EngineError(ENGINE_MISSING)
			chain = self.chain()
			others = [s for s in self.slots() if s != slot and self.engines[s].running]
			if others:
				if self._placeBeside(engine, slot, entry, model, mmproj, want, chain, cancel):
					return engine
				# There is no room beside the other models anywhere, so they take turns.
				self._stopIdle(others, f"the {slot} model")
			last = None
			for choice in chain:
				if cancel is not None and cancel.is_set():
					raise EngineError("Cancelled.")
				split = backend.splits(entry["memoryGb"], choice)
				# A model larger than the chip is split at once. One that should fit is put on the chip whole, as
				# before; where that fails, it is split between the chip and the processor before the chip is given up.
				ways = (split,) if split or choice.kind == backend.CPU else (False, True)
				for way in ways:
					try:
						self._launch(engine, model, mmproj, choice, way, want)
					except EngineError as e:
						log.warning(f"VisionClaw: the {slot} model did not start on {backend.key(choice)}: {e}")
						debuglog.error("runtime", f"The {slot} model did not start on {backend.key(choice)}"
							+ (", split with the processor" if way else "") + "; trying the next choice", e)
						last = e
						continue
					self.backends[slot] = choice
					self.split[slot] = way
					return engine
				# A model too large for the chip says nothing about the chip: the everyday models still use it.
				if choice.kind != backend.CPU and not split:
					self._failed.add(backend.key(choice))
			failed = last or EngineError("The engine could not be started.")
			said = self.startFailed()
			if not said:
				raise failed
			text = str(failed).rstrip()
			raise EngineError(text + ("" if text.endswith((".", "!", "?")) else ".") + " " + said) from failed

	def _launch(self, engine, model, mmproj, choice, split, want):
		"""Start a model in llama.cpp, with what was found fastest for it here. Where it does not start with that, as with less room on the chip than when it was tuned, it is started with the usual settings, which count from then on."""
		tuned = {}
		if self.tuned is not None:
			try:
				tuned = self.tuned(model, choice, split) or {}
			except Exception as e:
				debuglog.error("runtime", "The settings the engine was tuned with could not be read", e)
		try:
			engine.ensure(model, mmproj, backend.engineArgs(choice, bool(mmproj), split, tuned=tuned), want, env=backend.engineEnv(choice, split, tuned))
		except EngineError as e:
			if not tuned:
				raise
			debuglog.error("runtime", f"The model did not start with the settings found fastest here, {tuned}; trying the usual ones", e)
			engine.ensure(model, mmproj, backend.engineArgs(choice, bool(mmproj), split), want, env=backend.engineEnv(choice, split))
			if self.untuned is not None:
				self.untuned(model, choice, split)

	def rested(self):
		"""How many seconds no model has been used; 0 while one is."""
		with self._idle:
			return 0.0 if any(self._busy.values()) else time.monotonic() - max(self._lastUse.values())

	def startFailed(self):
		"""What is said after the engine's own words where a model started on no choice: the engine in use and the
		words that go back to an older one (claw/engines.py, startFailed); "" where the engine in use is not known."""
		older = ""
		try:
			older = self.olderEngine() if self.olderEngine is not None else ""
		except Exception as e:
			debuglog.error("runtime", "Which older engine is here could not be read", e)
			return ""
		return enginesModule.startFailed(self.engineName, older or "")

	def _hasRoom(self, choice, entry, devices):
		"""Whether a model fits on a backend right now, next to whatever is already loaded there. A model split
		between a chip and the processor needs the chip to itself."""
		if backend.splits(entry["memoryGb"], choice):
			return False
		if choice.device is None:
			free = self._freeMemoryGb()
			return free is None or free >= entry["memoryGb"] + SPARE_GB
		device = devices.get(choice.device.id)
		return device is not None and device.freeMb / 1024 >= entry["memoryGb"] + GPU_SPARE_GB

	def _placeBeside(self, engine, slot, entry, model, mmproj, want, chain, cancel):
		"""Start a model while the other one stays loaded: on the best backend that still has room for it.
		With side by side on, that may be another graphics chip or the processor, so that two large models
		which do not fit on one graphics card together do not have to take turns. Returns True if it started."""
		devices = {d.id: d for d in self.devices(refresh=True)}
		candidates = chain if self._settings().get("sideBySide", True) else chain[:1]
		# A model that is only being restarted, for a larger context, already has its place.
		current = backend.key(self.backends[slot]) if engine.running and self.backends[slot] else None
		if chain[0].kind != backend.CPU and isPlanner(self.entry(VISION)) and (slot == EYES or self.engines[EYES].running):
			# The planner and the model for its pictures take turns on the graphics chip rather than one of them working on the
			# processor alone: loading takes seconds, and every answer from the processor would be slower.
			candidates = [choice for choice in candidates if choice.kind != backend.CPU]
		for choice in candidates:
			if cancel is not None and cancel.is_set():
				raise EngineError("Cancelled.")
			if backend.key(choice) != current and not self._hasRoom(choice, entry, devices):
				continue
			try:
				split = backend.splits(entry["memoryGb"], choice)
				self._launch(engine, model, mmproj, choice, split, want)
			except EngineError as e:
				# Most likely it did not fit after all. The backend itself is not marked as broken.
				log.warning(f"VisionClaw: the {slot} model did not start beside the other on {backend.key(choice)}: {e}")
				debuglog.error("runtime", f"The {slot} model did not start beside the other on {backend.key(choice)}", e)
				continue
			self.backends[slot] = choice
			self.split[slot] = backend.splits(entry["memoryGb"], choice)
			return True
		return False

	def _fileFacts(self, path):
		"""The facts at the head of a model's file (claw/gguf.py)."""
		return gguf.facts(path)

	def _fileBytes(self, path):
		"""How large a file is, or None where it cannot be told."""
		try:
			return os.path.getsize(path)
		except (OSError, TypeError, ValueError):
			return None

	def _usual(self, role, slot):
		"""The context the engine of a role starts with: what ensure gives it when nothing asks for more."""
		usual = DEFAULT_CONTEXT[role]
		if slot == VISION and self.oneModel():
			usual = max(DEFAULT_CONTEXT.values())
		return usual

	def _roomBytes(self, slot, entry, choice, split, model, mmproj, kv, running):
		"""How many bytes are left for the context of a model where it runs or would run, or None where that cannot be
		told: on a graphics chip that holds it whole, the chip's memory less the model's files, what another model
		holds on the same chip and what is kept free; shared with the processor or on the processor alone, the memory
		Windows has free now, with what the model already holds of it counted back in, and, for a model that is not started
		yet, what a dedicated card will hold of it (a built-in chip's memory is Windows' own)."""
		if choice is None:
			return None
		sizes = [self._fileBytes(p) for p in (model, mmproj) if p]
		if any(size is None for size in sizes):
			return None
		weights = sum(sizes)
		chip = 0.0
		if choice.device is not None:
			beside = 0.0
			for other in self.slots():
				where = self.backends.get(other)
				if other != slot and self.engines[other].running and where is not None and backend.key(where) == backend.key(choice):
					beside += float((self.entry(other) or {}).get("memoryGb") or 0) * 2 ** 30
			chip = choice.device.totalMb * 2 ** 20 - (GPU_SPARE_GB + COMPUTE_GB) * 2 ** 30
			if running or chip - beside >= weights:
				# Where the chip does not hold both, they take turns (ensure), and this one gets the chip to itself. Found inside NVDA on 2026-12-24: with Qwen3 14B loaded for Goose, the 9B was
				# told "about -9952 MB free" and got a quarter of its context, though the 14B is stopped before it starts.
				chip -= beside
			if not split:
				return chip - weights
		free = self._freeMemoryGb()
		if free is None:
			return None
		held = (weights + kv * int(self.engines[slot].context or 0)) if running else 0
		if split and not running and choice.device is not None and choice.device.dedicated:
			held = min(weights, max(0.0, chip))
		return free * 2 ** 30 + held - weights - (SPARE_GB + COMPUTE_GB) * 2 ** 30

	def contextCeiling(self, role):
		"""The most context a question to the model of a role may need on this computer (claw/reading.py): the largest
		context the catalog gives the model that does the job (with one model for both jobs, that model's), no more
		than fits beside it where it runs, worked out from its own file's facts, and never less than what its engine
		starts with. None where no model is chosen. Never raises: where it cannot be worked out, the catalog's."""
		try:
			entry = self.entry(role)
			if entry is None:
				return None
			slot = self._slot(role)
			if slot != role:
				entry = self.entry(VISION)
			top = entry.get("maxContext")
			if slot != EYES and self.inJanas(entry):
				return min(top or JANAS_MOST, JANAS_MOST)
			usual = self._usual(role, slot)
			model, mmproj = self.catalog.paths(entry)
			engine = self.engines[slot]
			running = bool(engine.running and engine.modelPath == model)
			choice = self.backends.get(slot) if running else None
			if choice is None:
				chain = self.chain()
				choice = chain[0] if chain else None
			split = bool(self.split.get(slot)) if running else bool(
				choice is not None and backend.splits(entry.get("memoryGb"), choice))
			kv = reading.kvBytes(self._fileFacts(model))
			room = self._roomBytes(slot, entry, choice, split, model, mmproj, kv, running)
			found = reading.ceilingTokens(top, kv, room, CONTEXT_SIZES, usual)
			if running:
				# What it runs with is in memory already; the context only grows while the engine runs (ensure).
				found = max(found, min(int(engine.context or 0), top or int(engine.context or 0)))
		except Exception as e:
			debuglog.error("runtime", "How much context the model may have here could not be worked out", e)
			try:
				return self.entry(role).get("maxContext")
			except Exception:
				return None
		said = (entry.get("id"), role, found)
		if self._ceilings.get((entry.get("id"), role)) != said:
			self._ceilings[(entry.get("id"), role)] = said
			debuglog.log("runtime", (
				f"The {role} model ({entry.get('id')}) may have {found} tokens of context here: "
				+ (f"{kv} bytes a token, about {int(room // 2 ** 20)} MB free for it where it "
				+ ("runs" if running else "would run") + f", at most {top} by the catalog, at least {usual}."
				if kv and room is not None else f"its file or where it runs does not say more; {top} by the catalog.")))
		return found

	def whereText(self):
		"""Where each loaded model is running, in a sentence, or ""."""
		found = []
		for slot in self.slots():
			choice = self.backends[slot]
			if self.engines[slot].running and choice is not None:
				inJanas = _isJanas(self.engines[slot])
				shared = ((", shared with the processor" if inJanas else ", shared with the processor because it is larger than the chip")
					if self.split.get(slot) else "")
				name = "model for pictures" if slot == EYES else f"{slot} model"
				found.append(f"The {name} runs on {backend.describe(choice)}{shared}"
					+ (f", in {janas.named(self._janas)}." if inJanas else "."))
		if self.oneModel() and found:
			found = [found[0].replace("The vision model runs", "One model does both jobs and runs")] + [
				line for line in found[1:] if line.startswith("The model for pictures")]
		return " ".join(found)

	def aboutText(self):
		"""Which models VisionClaw has and uses, in sentences: what is chosen for each job, what is stored on the
		disk, and where a loaded model runs. Read from the settings and the disk by plain code; no model is
		asked, because a model does not know its own name."""
		def named(entry):
			return displayName(entry).split(", used for")[0]

		vision, coder = self.entry(VISION), self.entry(CODER)
		lines = []
		if self.oneModel():
			lines.append(
				f"VisionClaw uses one model, {named(vision)}, for both jobs: looking at the screen and planning, and "
				"checking and writing code.")
		else:
			lines.append(
				f"For looking at the screen and planning, VisionClaw uses the model {named(vision)}." if vision
				else "No model is chosen yet for looking at the screen and planning.")
			lines.append(
				f"For checking and writing code, it uses the model {named(coder)}." if coder
				else "No model is chosen yet for checking and writing code.")
		try:
			stored = list(self.catalog.stored())
		except Exception:
			stored = []
		whole = [model for model in stored if not model["partial"]]
		sizes = [f"{model['name']}, {model['bytes'] / 2 ** 30:.1f} GB" for model in whole]
		if len(sizes) == 1:
			lines.append(f"One model is stored on this computer: {sizes[0]}.")
		elif sizes:
			lines.append(f"{len(sizes)} models are stored on this computer: {'; '.join(sizes)}.")
		else:
			lines.append("No model is stored on this computer yet.")
		unfinished = [model["name"] for model in stored if model["partial"]]
		if unfinished:
			lines.append("A download was not finished: " + ", ".join(unfinished) + ".")
		# Whether each chosen model is multimodal and what it takes in, its projector file on the disk read where it is
		# there (the owner, 2026-12-12: "verify to the user in visionclaw whether each model chosen is multimodal or not").
		for entry in ([vision] if self.oneModel() else [vision, coder]):
			if entry:
				try:
					lines.append(inputsText(entry, getattr(self.catalog, "checkedInputs", lambda _e: None)(entry), named(entry)))
				except Exception as e:
					debuglog.error("runtime", "Whether a model is multimodal could not be said", e)
		where = self.whereText()
		if where:
			lines.append(where)
		elif vision or coder:
			lines.append("No model is loaded at the moment. A model is loaded when it is needed.")
		inJanas = []
		for entry in (vision, coder):
			if entry and self.inJanas(entry) and named(entry) not in inJanas:
				inJanas.append(named(entry))
		if inJanas:
			lines.append(f"{' and '.join(inJanas)} runs in " + (f"{janas.named(self._janas)}." if self._janas else
				f"{janas.NAME}, which is not on this computer. Say \"get the Janas engine\" to download it, after a question."))
			if self.inJanas(vision):
				eyes = self.eyes()
				lines.append(f"Questions about pictures go to {named(eyes)}, in llama.cpp." if eyes else NO_EYES)
			if self.engineName:
				lines.append(f"Every other model runs in {self.engineName}.")
		elif self.engineName:
			lines.append(f"The models run in VisionClaw's engine, {self.engineName}.")
		if isPlanner(vision):
			eyes = self.eyes()
			lines.append(f"Questions about pictures go to {named(eyes)}." if eyes else NO_EYES)
		return " ".join(lines)

	def markFailed(self, role):
		"""The backend a role runs on stopped working mid-request. The next request uses the next one."""
		slot = self._slot(role)
		current = self.backends[slot]
		if current is not None and current.kind != backend.CPU and not _isJanas(self.engines[slot]):
			self._failed.add(backend.key(current))
		self.stop(slot)

	def stop(self, role=None):
		for slot in (self.slots() if role is None else (role,)):
			self.engines[slot].stop()
			self.backends[slot] = None

	def unloadIdle(self, role, seconds):
		"""Unload a model nobody has used for this long. Returns True if it was unloaded."""
		with self._idle:
			if self._busy[role] or not self.engines[role].running:
				return False
			if time.monotonic() - self._lastUse[role] < seconds:
				return False
		self.stop(role)
		return True

	def moveBack(self, seconds):
		"""The model for looking and planning goes back to the best graphics chip, where it runs on another one or on the processor
		because that chip was taken when it was started, the chip is free now, and nobody has used the model for this long. It is
		loaded again, which takes seconds, so that the next answers come faster. Returns whether it was moved."""
		with self._idle:
			engine, now = self.engines[VISION], self.backends[VISION]
			if self._busy[VISION] or not engine.running or _isJanas(engine) or now is None or time.monotonic() - self._lastUse[VISION] < seconds:
				return False
		best, entry = self.chain()[0], self.entry(VISION)
		if best.device is None or backend.key(best) == backend.key(now) or entry is None or backend.splits(entry["memoryGb"], best):
			return False
		if any(self.engines[slot].running for slot in self.slots() if slot != VISION):
			return False
		device = next((d for d in self.devices(refresh=True) if d.id == best.device.id), None)
		if device is None or device.freeMb < device.totalMb * FREE_CARD:
			return False
		context = engine.context
		with self._lock:
			if self._busy[VISION]:
				return False
			debuglog.log("runtime", f"The vision model moves to {backend.describe(best)}, which is free again.")
			self.stop(VISION)
			try:
				self.ensure(VISION, context)
			except EngineError as e:
				# It is started with the next request then, which says what is wrong.
				debuglog.error("runtime", "The vision model did not start again after it was moved", e)
				return False
		return True

	# --- Using a model ---

	@contextlib.contextmanager
	def _use(self, slot):
		with self._idle:
			self._busy[slot] += 1
		try:
			yield
		finally:
			with self._idle:
				self._busy[slot] -= 1
				self._lastUse[slot] = time.monotonic()
				self._idle.notify_all()

	def isBusy(self, role=None):
		return bool(self._busy[role]) if role else any(self._busy.values())

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None,
			context=None):
		"""One request to the model of a role. Returns the answer, or None if cancelled."""
		role = self._roleFor(role, messages)
		engine = self.ensure(role, context, cancel)
		info = {} if info is None else info
		with self._use(self._slot(role)):
			answer = engine.chat(messages, maxTokens, onText, cancel, options, raw, info)
		if answer is not None:
			# What this question took, for the model as it runs now: plain code makes its waiting limits from it.
			self.pace.note(self.paceKey(role), pace.size(messages), info.get("first"), info.get("pieces"), info.get("seconds"))
			self._noteSpeed(role, info)
		return answer

	@contextlib.contextmanager
	def noting(self, speeds):
		"""What every question this thread puts to a model inside the with block took is added to speeds, a list
		(task.speeds, claw/speed.py), whoever asks it: the orchestrator's models and a tool that asks the model that sees
		alike. The orchestrator does this for each request it runs."""
		before = getattr(self._local, "speeds", None)
		self._local.speeds = speeds
		try:
			yield
		finally:
			self._local.speeds = before

	def _noteSpeed(self, role, info):
		"""Add what one question took to the list this thread is noting into, if any. Never raises."""
		speeds = getattr(getattr(self, "_local", None), "speeds", None)
		if speeds is None:
			return
		try:
			entry = self.entry(role)
			slot = self._slot(role)
			where = self.backends.get(slot)
			whereText = (
				(backend.describe(where) if where is not None else "")
				+ (", shared with the processor" if where is not None and self.split.get(slot) else ""))
			speeds.append(speed.measured(info, displayName(entry) if entry else "", whereText))
		except Exception as e:
			debuglog.error("runtime", "How fast the model answered could not be kept for the Ask window", e)

	@contextlib.contextmanager
	def serving(self, role, context=None, cancel=None):
		"""The model of a role ready for another program of this computer that asks it itself: Goose, through
		claw/modelrelay.py. Gives (host, port) of its engine, and counts as a use for as long as the with block lasts, so
		that nothing unloads the model or starts it again in the middle of an answer."""
		engine = self.ensure(role, context, cancel)
		if _isJanas(engine):
			# Goose's questions carry its tools, and they go to the engine as they are: tried with llama.cpp only (2026-12-21).
			raise RuntimeError(GOOSE_ENGINE)
		with self._use(self._slot(role)):
			yield "127.0.0.1", engine.port

	def paceKey(self, role):
		"""The model of a role as it runs now, for what is kept of its speed (claw/pace.py): its file, which says the
		model and the quant, the chip it runs on, and whether it is shared with the processor. "" where none is loaded."""
		try:
			slot = self._slot(role)
			engine = self.engines[slot]
			if not engine.running:
				return ""
			where = self.backends.get(slot)
			return (
				os.path.basename(str(engine.modelPath or "")) + " on " + (backend.describe(where) if where is not None else "this computer")
				+ (", shared with the processor" if self.split.get(slot) else ""))
		except Exception:
			return ""

	def readingRate(self, role):
		"""Seconds the model of a role takes here to read 1000 characters of a question (claw/pace.py), for how much of the
		attached files the chat gives it (reading.pacedPassages). Not timed yet: the guess for a processor alone where it runs
		there or the user chose it, else None. Never raises."""
		try:
			known = self.pace.reading(self.paceKey(role))
			if known is not None:
				return known
			where = self.backends.get(self._slot(role)) if self.loaded(role) else None
			kind = where.kind if where is not None else self._settings().get("backend", backend.AUTO)
			return reading.CHAT_PROCESSOR_READS if kind == backend.CPU else None
		except Exception:
			return None

	def describe(self, jpegBytes, prompt, maxTokens, onText=None, cancel=None, options=None, system=None):
		"""One image and a prompt, to the vision model. system: what it is told first (claw/prompts.py), or None."""
		return self.chat(VISION, imageMessages(jpegBytes, prompt, system), maxTokens, onText, cancel, options)

	def status(self):
		"""What is loaded, for telling the user."""
		found = {}
		for role in (VISION, CODER):
			entry = self.entry(role)
			slot = self._slot(role)
			engine = self.engines[slot]
			found[role] = {
				"model": displayName(entry) if entry else None,
				"loaded": engine.running,
				"backend": self.backends[slot],
				"context": engine.context,
			}
		return found
