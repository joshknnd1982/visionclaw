# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The engine tuned for the computer it runs on, on NVDA's side (claw/tune.py says what is tried and what counts).

When: right after a newer build of llama.cpp or Janas-LLM was taken into use, when the user asks for it in words, and by itself while the user is away from the keyboard, for a build, a model or a computer that has no tuning
yet (the setting engineTune). Always in the background, in a thread of its own: the moment VisionClaw needs a model, or the user comes back to a computer that was tuned by itself, the tuning ends its engine and gives way
(giveWay, called by the runtime before it starts or unloads a model). What was measured until then is kept in memory, and it goes on from there later. The engine it starts is one of its own, below normal priority like
every engine of VisionClaw's, never the one that answers the user.

Windows' own functions, read on Microsoft Learn on 2026-12-24: GetLastInputInfo and LASTINPUTINFO (winuser.h; the tick count of the last key or mouse event of this session, 32 bits, against GetTickCount),
GetSystemPowerStatus and SYSTEM_POWER_STATUS (winbase.h; ACLineStatus 0 is the battery, 1 plugged in, 255 unknown), SHQueryUserNotificationState (shellapi.h; 2 a program on the whole screen or presentation settings,
3 a Direct3D program on the whole screen, 4 presentation mode), GetSystemTimes (processthreadsapi.h; the time all processors were idle, in the kernel, which counts the idle time too, and in programs)."""

import ctypes
import json
import os
import re
import shutil
import subprocess
import threading
import time

import addonHandler
import globalVars
import ui
import wx

from . import engineupdate, hardware, net
from .claw import backend, debuglog, engines, host, janas, processor, tune
from .claw.catalog import CODER, VISION, displayName
from .claw.runtime import DEFAULT_CONTEXT
from .claw.tools import STATE, VERBATIM, ToolError
from .engine import Engine, EngineError

addonHandler.initTranslation()

# How long whoever needs a model waits for the tuning's engine to be gone.
GIVE_SECONDS = 10.0
# After it gave way to a request: how long no model has to be used before a tuning that was asked for goes on.
REST_SECONDS = 180.0
# The user is back when a key was pressed or the mouse moved this lately.
BACK_SECONDS = 2.0
# Other programs that take more of the processor than this spoil the figures: a start waits until they are done, but in all no longer than this.
OTHERS, CALM_SECONDS = 0.25, 180.0
# After a tuning whose figures could not be compared: when it is tried again by itself, and how often while NVDA runs.
AGAIN_SECONDS, MOST_UNSTEADY = 1800.0, 3


class _LastInput(ctypes.Structure):
	_fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint32)]


class _Power(ctypes.Structure):
	_fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte), ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
		("BatteryLifeTime", ctypes.c_uint32), ("BatteryFullLifeTime", ctypes.c_uint32)]


def idleSeconds():
	"""How long nothing was typed and the mouse was not moved; 0 where Windows does not say."""
	if host.LINUX:
		from .onlinux import x11
		return x11.idleSeconds()
	info = _LastInput(ctypes.sizeof(_LastInput), 0)
	try:
		if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
			return 0.0
		return ((ctypes.windll.kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF) / 1000
	except (AttributeError, OSError):
		return 0.0


def onMains():
	"""True where the computer is plugged in, False on its battery, None where Windows does not say."""
	if host.LINUX:
		from .onlinux import facts
		return facts.onMains()
	power = _Power()
	try:
		if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(power)):
			return None
	except (AttributeError, OSError):
		return None
	return {0: False, 1: True}.get(power.ACLineStatus)


def fullScreen():
	"""Whether a program has the whole screen, such as a game, or presentation settings are on."""
	if host.LINUX:
		from .onlinux import x11
		return x11.fullScreen()
	state = ctypes.c_int(0)
	try:
		return ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state)) == 0 and state.value in (2, 3, 4)
	except (AttributeError, OSError):
		return False


def _times():
	"""(how long all processors were idle, how long there was in all), or None where Windows does not say."""
	if host.LINUX:
		from .onlinux import facts
		return facts.times()
	idle, kernel, programs = (ctypes.c_uint64(0) for _one in range(3))
	try:
		if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(programs)):
			return None
	except (AttributeError, OSError):
		return None
	return idle.value, kernel.value + programs.value


def busyShare(stop, seconds=1.0):
	"""How much of the processor is used at this moment, from 0 to 1, looked at for a second; 0 where Windows does not say."""
	before = _times()
	stop.wait(seconds)
	after = _times()
	if not before or not after or after[1] <= before[1]:
		return 0.0
	return max(0.0, 1 - (after[0] - before[0]) / (after[1] - before[1]))


def _readsOn():
	"""Whether NVDA is reading on by itself (say all)."""
	try:
		from speech.sayAll import SayAllHandler
		return bool(SayAllHandler.isRunning())
	except Exception:
		return False


class Tuner:
	"""One tuning at a time, in a thread of its own."""

	def __init__(self, plugin, dataDir, conf):
		self.plugin, self._conf = plugin, conf
		self.root = os.path.join(dataDir, engines.FOLDER)
		self.kept = tune.Kept(self.root)
		# What was measured before a tuning gave way, by what it is for; and what is not tried again while NVDA runs.
		self._known, self._over = {}, set()
		# How long the pages are here, and what the model answers with the usual settings: the measure for every other one, also after the tuning gave way.
		self._fixed = {}
		# What the user asked to have tuned although it was before.
		self._again = set()
		self.asked, self._rest = False, 0.0
		# How often the figures could not be compared, and before when it is not tried again by itself; how long this tuning waited for other programs.
		self._unsteady, self._notBefore, self._waited = {}, 0.0, 0.0
		self._wake, self._closed, self._done = threading.Event(), threading.Event(), threading.Event()
		self._done.set()
		self._stop = self._engine = self._thread = None
		self._gaveWay = False

	# --- What it is for ---

	def _computer(self):
		return processor.facts(), hardware.memoryGb()

	def _key(self, engine, model, choice, split):
		return tune.key(engine, model, choice, split, *self._computer())

	def settingFor(self, model, choice, split):
		"""What was found fastest for this model on this chip with the engine in use, for the runtime; {} for the usual settings."""
		return self.kept.setting(self._key(self.plugin.runtime.engineName, model, choice, split))

	def failed(self, model, choice, split):
		"""The engine did not start with what was found fastest: the usual settings count from now on."""
		self.kept.usual(self._key(self.plugin.runtime.engineName, model, choice, split))

	def _models(self):
		"""[(what it is kept for, entry, model file, picture file, the chip, shared with the processor, in Janas)] of the models in use."""
		runtime, models = self.plugin.runtime, self.plugin.engines.modelsToTest()
		if not models:
			return []
		choice = (runtime.chain() or [backend.Backend(backend.CPU, None)])[0]
		found = []
		for entry, model, mmproj in models:
			split = bool(backend.splits(entry.get("memoryGb"), choice))
			inJanas = bool(runtime.inJanas(entry))
			here = self.plugin.janas.using() if inJanas else None
			if inJanas and not here:
				continue
			engine = janas.named(here) if inJanas else runtime.engineName
			found.append((self._key(engine, model, choice, split), entry, model, mmproj, choice, split, inJanas))
		return found

	def pending(self):
		return [item for item in self._models() if item[0] not in self._over and (item[0] in self._again or not self.kept.has(item[0]))]

	def infoText(self):
		"""What is kept for the models in use, for "which engine do you use"."""
		try:
			return " ".join(dict.fromkeys(text for text in (self.kept.about(item[0]) for item in self._models()) if text))
		except Exception as e:
			debuglog.error("engine", "What the engine was tuned to could not be read", e)
			return ""

	# --- When ---

	def byItself(self):
		return self._conf()["engineTune"] == tune.BY_ITSELF

	def start(self):
		"""When NVDA starts: from then on it looks once a minute whether this is the moment."""
		if not globalVars.appArgs.secure and self._thread is None:
			self._thread = threading.Thread(target=self._watch, name="visionClaw-tuning", daemon=True)
			self._thread.start()

	def begin(self, again=False):
		"""Tune as soon as VisionClaw has nothing else to do, with nobody having to be away. again: also what was tuned before. Whether there is something to tune."""
		if again:
			names = {item[0] for item in self._models()}
			self._again |= names
			self._over -= names
			for name in names:
				self._known.pop(name, None)
				self._fixed.pop(name, None)
				self._unsteady.pop(name, None)
		if not self.pending():
			return False
		self.asked, self._rest = True, 0.0
		self.start()
		self._wake.set()
		return True

	def afterUpdate(self):
		"""The sentence after a newer build was taken into use; the tuning is begun where the user lets it run by itself. "" where there is no model."""
		if not self.pending():
			return ""
		if self.byItself():
			self.begin()
		return tune.soonText(self.byItself(), onMains())

	def close(self):
		self._closed.set()
		self._wake.set()
		self.giveWay()

	@property
	def running(self):
		return self._stop is not None

	def _busy(self):
		"""Whether VisionClaw does something else: a job beside the tuning's own, a model that answers, or the microphone."""
		plugin = self.plugin
		if any(job is not getattr(self, "_job", None) for job in plugin.board.running()) or plugin.runtime.isBusy():
			return True
		voice = getattr(plugin, "voice", None)
		return bool(voice is not None and voice.listening())

	def _mayNow(self):
		if not self.asked and (not self.byItself() or time.monotonic() < self._notBefore):
			return False
		return tune.mayNow(idleSeconds(), onMains(), self._busy(), _readsOn(), fullScreen(), self.asked, self.plugin.runtime.rested(), self._rest)

	def _watch(self):
		faults = 0
		while not self._closed.is_set() and faults < 3:
			self._wake.wait(tune.LOOK_SECONDS if not self.asked else 5)
			self._wake.clear()
			if self._closed.is_set():
				return
			try:
				if self._mayNow():
					text = self.round()
					if text:
						self._tell(text)
			except Exception as e:
				# A fault of the tuning is never one of VisionClaw's: the usual settings stand, and after a third it is left alone.
				faults += 1
				self.asked = False
				debuglog.error("engine", "The engine could not be tuned", e)
		self._thread = None

	def _tell(self, text):
		"""Say what came of it once the user is there and VisionClaw is not in the middle of something."""
		while not self._closed.is_set() and (idleSeconds() > 20 or self._busy() or _readsOn()):
			self._closed.wait(2)
		if not self._closed.wait(1):
			wx.CallAfter(ui.message, text)

	# --- Giving way ---

	def giveWay(self):
		"""Whoever needs a model calls this: a tuning that is under way ends its engine, and goes on later. Never from the tuning's own thread."""
		if self._stop is None or threading.current_thread() is self._thread:
			return
		self._gaveWay = True
		until = time.monotonic() + GIVE_SECONDS
		while time.monotonic() < until:
			stop, engine = self._stop, self._engine
			if stop is not None:
				stop.set()
			if engine is not None:
				engine.abort()
			if self._done.wait(0.2):
				return

	def _look(self, stop):
		"""Beside a tuning by itself: it gives way as soon as the user is back, the power cord is pulled, or VisionClaw has something else to do."""
		while not stop.wait(0.5):
			if self._closed.is_set() or self._busy() or onMains() is False or (not self.asked and idleSeconds() < BACK_SECONDS):
				self.giveWay()
				return

	# --- The tuning ---

	def round(self):
		"""Tune everything that is due. Returns what the user is told, or "" where there is nothing to say yet."""
		todo = self.pending()
		if not todo:
			self.asked = False
			return ""
		runtime = self.plugin.runtime
		loaded = [role for role in (VISION, CODER) if runtime.loaded(role)]
		stop = threading.Event()
		self._gaveWay, self._waited = False, 0.0
		self._done.clear()
		self._stop = stop
		# Translators: What VisionClaw is doing, as NVDA+Alt+P says it: "Tuning the engine for this computer".
		self._job = job = self.plugin.board.begin(_("tuning the engine for this computer"), "", cancel=stop)
		job.hush()
		threading.Thread(target=self._look, args=(stop,), name="visionClaw-tuning-look", daemon=True).start()
		said, whole = [], False
		try:
			for item in todo:
				said.append((self._janas if item[6] else self._llama)(item, stop, job))
				self._again.discard(item[0])
			whole = True
			self.asked = False
		except (tune.Stopped, net.Cancelled):
			if self._gaveWay or self._closed.is_set():
				self._rest = REST_SECONDS
				debuglog.log("engine", "The tuning gave way; it goes on later from what was measured.")
			else:
				self._over |= {item[0] for item in todo}
				self.asked = False
				said.append(tune.STOPPED)
		finally:
			stop.set()
			self._stop = self._engine = None
			self.plugin.board.end(job, said=False)
			self._job = None
			self._done.set()
		if whole and loaded:
			# The model was in memory before, so the next request does not have to wait for it.
			try:
				runtime.ensure(loaded[0])
			except Exception as e:
				debuglog.error("engine", "The model could not be loaded again after the tuning", e)
		return " ".join(text for text in said if text)

	def _keep(self, name, result):
		here = [engines.named(one) for one in self.plugin.engines.all()] + [janas.named(one) for one in self.plugin.janas.all()]
		if not self.kept.keep(name, result, here):
			debuglog.log("engine", "What the tuning found is not in its file, so the usual settings are used.")
			self._over.add(name)
			return False
		self._known.pop(name, None)
		return True

	def _flash(self, folder):
		"""Whether this build lets flash attention be turned off, from its own help."""
		try:
			said = engineupdate._run(os.path.join(folder, engines.EXE), ["--help"])
		except (OSError, subprocess.SubprocessError) as e:
			debuglog.error("engine", "The engine could not be asked for its options", e)
			return False
		return bool(re.search(r"(?m)^\s*-fa,.*\[on\|off\|auto\]", said))

	def _llama(self, item, stop, job):
		name, entry, model, mmproj, choice, split, _inJanas = item
		using = self.plugin.engines.using()
		if using is None:
			raise tune.Stopped()
		try:
			self.plugin.runtime.stopWhenIdle(stop)
		except EngineError:
			raise tune.Stopped()
		cpu, _memory = self._computer()
		flags = (tune.FLASH,) if self._flash(using["dir"]) else ()
		called = displayName(entry).split(", used for")[0]
		for shared in (split,) if split or choice.kind == backend.CPU else (False, True):
			kept = self._key(self.plugin.runtime.engineName, model, choice, shared)
			where = tune.place(choice, shared)

			def say(number):
				# Translators: What VisionClaw is doing while it tunes the engine, as NVDA+Alt+P says it. {number} counts the settings tried, {model} is a model's name.
				job.setActivity(_("Trying setting {number} with {model}").format(number=number, model=called))
			debuglog.log("engine", f"Tuning: {kept}")
			fixed = self._fixed.setdefault(kept, {})
			result = tune.run(self._trial(using, model, mmproj, choice, shared, stop, fixed), where, cpu, flags, known=self._known.setdefault(kept, {}), say=say, fresh=fixed.clear)
			if result is not None and not result.steady:
				# Nothing is kept of it, and it is tried again later.
				self._known.pop(kept, None)
				self._fixed.pop(kept, None)
				self._unsteady[name] = self._unsteady.get(name, 0) + 1
				self._notBefore = time.monotonic() + AGAIN_SECONDS
				if self._unsteady[name] >= MOST_UNSTEADY:
					self._over.add(name)
				debuglog.log("engine", f"The usual settings did not take the same time at the end as at the beginning ({result.usual}), so the figures cannot be compared, and nothing is kept.")
				return tune.unsteady(self.byItself() and name not in self._over) if self.asked else ""
			if result is not None:
				self._keep(kept, result)
				if kept != name:
					# It does not fit on the chip whole: that way has nothing to be tuned.
					self._keep(name, tune.Result({}, {}, {}, 1, True, 0.0))
				return tune.text(result, engines.named(using), called, backend.describe(choice) + (_(", shared with the processor") if shared else ""))
			if stop.is_set():
				raise tune.Stopped()
		self._over.add(name)
		debuglog.log("engine", f"{called} did not run with the usual settings while the engine was tuned, so it was left.")
		return ""

	def _calm(self, stop):
		"""Before a start: wait until other programs leave the processor alone, so that the figures can be compared."""
		while self._waited < CALM_SECONDS and not stop.is_set():
			began = time.monotonic()
			if busyShare(stop) <= OTHERS:
				return
			if self._job is not None:
				# Translators: What VisionClaw is doing while it tunes the engine, as NVDA+Alt+P says it, when another program uses the processor.
				self._job.setActivity(_("Waiting until the computer has less to do"))
			stop.wait(2)
			self._waited += time.monotonic() - began

	def _trial(self, using, model, mmproj, choice, split, stop, fixed):
		"""The function that starts the model with some settings and times it (tune.run). fixed: self._fixed for this."""
		number = [0]
		where = tune.place(choice, split)
		context = max(4096, *DEFAULT_CONTEXT.values())

		def ask(engine, pieces):
			"""Pieces a second a page of this length was read with, and whether the model still answers rightly."""
			number[0] += 1
			page, colour = tune.page(pieces, number[0])
			info = {}
			said = engine.chat([{"role": "user", "content": page}], 16, cancel=stop, raw=True, info=info, options={
				"response_format": {"type": "json_schema", "json_schema": {"name": "form", "strict": True, "schema": tune.FORM}}})
			if said is None or stop.is_set():
				raise tune.Stopped()
			try:
				right = json.loads(said).get("colour") == colour
			except (ValueError, AttributeError):
				right = False
			return tune.figure(info.get("timings"), "prompt"), right

		def trial(setting):
			self._calm(stop)
			if stop.is_set():
				raise tune.Stopped()
			engine = Engine(using["dir"], None, self.plugin.engines.args(using))
			self._engine = engine
			try:
				engine.ensure(model, mmproj, backend.engineArgs(choice, bool(mmproj), split, tuned=setting), context, env=backend.engineEnv(choice, split, setting))
				if stop.is_set():
					raise tune.Stopped()
				# The first page is not counted: a chip works its programs out with it.
				first, _right = ask(engine, tune.SHORT)
				longPage, middle, short = fixed.setdefault("lengths", tune.lengths(first, where))
				figures, right = {}, []
				for name, pieces in (("long", longPage), ("middle", middle), ("short", short)):
					if pieces:
						figures[name], good = ask(engine, pieces)
						right.append(good)
				info = {}
				if engine.chat([{"role": "user", "content": tune.WRITE}], tune.WRITE_PIECES, cancel=stop, raw=True, info=info) is None or stop.is_set():
					raise tune.Stopped()
				figures["wrote"] = tune.figure(info.get("timings"), "predicted")
				# Settings with which the model answers something else than with the usual ones are none.
				if right != fixed.setdefault("right", right) or not figures["long"] or not figures["wrote"]:
					debuglog.log("engine", f"Tuning: with {setting} the model answered otherwise: {right} instead of {fixed['right']}, {figures}")
					return None
				return figures
			except EngineError as e:
				if stop.is_set():
					raise tune.Stopped()
				debuglog.error("engine", f"Tuning: the model did not run with {setting or 'the usual settings'}", e)
				return None
			finally:
				engine.stop()
				self._engine = None
		return trial

	def _janas(self, item, stop, job):
		"""Janas-LLM measures itself how a model runs fastest (its calibration); what it found is kept only where a long request is then answered sooner: on the owner's computer it made one build of two slower (2026-12-21)."""
		name, entry, model = item[:3]
		keeper = self.plugin.janas
		if not keeper._working.acquire(blocking=False):
			self._gaveWay = True
			raise tune.Stopped()
		cache = os.path.join(keeper.folder, janas.CACHE)
		# A copy left behind when NVDA is closed in the middle is swept at the next start by its first letters (janasupdate.Keeper.start).
		saved = os.path.join(keeper.folder, engines.LEAVING + janas.CACHE)
		here = keeper.using()
		try:
			known = self._known.setdefault(name, {})
			before = known.get("before")
			if before is None:
				before = known["before"] = keeper.time(entry, model, here["version"], here["dir"], job, stop, llama=False)["janas"]
			shutil.rmtree(saved, ignore_errors=True)
			if os.path.isdir(cache):
				shutil.copytree(cache, saved)
			finished = False
			try:
				said = keeper.calibrate(entry, model, job, stop)
				test = keeper.tests()[os.path.basename(model)]
				finished = True
				better = _janasCost(test["janas"]) <= _janasCost(before) * (1 - tune.GAIN)
			finally:
				if not finished or not better:
					shutil.rmtree(cache, ignore_errors=True)
					if os.path.isdir(saved):
						os.replace(saved, cache)
			if not better:
				keeper.keepTest(model, dict(test, janas=before))
			self._keep(name, tune.Result({"calibrated": True} if better else {}, {"wrote": before["wrote"], "long": 1 / before["wait"]},
				{"wrote": test["janas"]["wrote"], "long": 1 / test["janas"]["wait"]} if better else {}, 1, True, 0.0))
			return said if better else (f"VisionClaw had {janas.named(here)} measure how {displayName(entry).split(', used for')[0]} runs fastest here. Its usual choices are as fast on this computer, so they stay.")
		except engineupdate.TestFailed as e:
			if stop.is_set():
				raise tune.Stopped()
			self._over.add(name)
			debuglog.error("engine", "Janas-LLM could not be tuned", e)
			return ""
		finally:
			shutil.rmtree(saved, ignore_errors=True)
			keeper._working.release()


def _janasCost(figures):
	"""Seconds for the first word of a long request, and for an answer of two hundred words."""
	return figures["wait"] + 200 / max(0.1, figures["wrote"])


def register(plugin, add, text, onMain, confirm, mustAgree):
	"""The tool "tune the engine". The helpers are those of nvdatools.build."""
	asked = text("what the user asked for, in their own words", maxLength=400, auto=True)

	def tuning(task, asked):
		tuner = getattr(plugin, "tuner", None)
		if tuner is None:
			raise ToolError("The part of VisionClaw that tunes its engine is not ready.")
		wish = engines.wish(str(asked or "")) or engines.wish(str(getattr(task, "request", "") or "")) or {}
		models = tuner._models()
		if not models:
			return tune.NO_MODEL
		if wish.get("usual"):
			tuner.giveWay()
			tuner.asked = False
			if not all([tuner.kept.usual(item[0]) for item in models]):
				raise ToolError("The usual settings could not be written down, so nothing was changed.")
			return tune.USUAL
		tuner.begin(again=True)
		if not tuner.asked:
			raise ToolError("The tuning could not be started. Nothing was changed.")
		return tune.soonText(True, onMains())

	add("tune_engine", "have VisionClaw find, in the background, which settings of its engine are fastest with the user's own model on this computer, and use them; or go back to the usual settings",
		tuning, {"asked": asked}, changes=True, title="Tuning the engine", tell=VERBATIM, readback=STATE)
