# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - Janas-LLM on NVDA's side (claw/janas.py; docs/PLAN-janas-lookatmyquant.md, J6): got, tested, timed beside
# llama.cpp, used, left and removed. The owner said on 2026-12-21, after it was measured: "Go on with Janas too".
#
#   janas_info       whether Janas is here and in use, and what it is for; only looks
#   get_janas        look for its newest release after a question, and get it after a second one: downloaded, held against
#                    GitHub's SHA-256 and the release's own, its version and options read, its own check of the graphics
#                    chip run, and tested and timed with a model that is here
#   use_janas        run a mixture of experts in Janas from now on, after a question
#   use_llama        run the models in llama.cpp again
#   calibrate_janas  have it measure how a model runs fastest here, after a question that says how long
#   remove_janas     delete it, after a question
#   best_fit         find which build of Qwen 4 and which engine fit this computer, in a window (bestfitui.py)
#
# Nothing here goes online or is downloaded without a yes. Only the four files claw/janas.py names are kept, in the folder
# engine\janas of VisionClaw's data. llama.cpp stays the engine in use until the user says otherwise.

import json
import os
import shutil
import subprocess
import threading
import time
import zipfile

import addonHandler
import config
import globalVars

from . import engineupdate, hardware, net
from .claw import backend, bestfit, catalog, changes, debuglog, enginekinds, engines, fitcheck, host, janas, processor, scan
from .claw import tune as tuning
from .claw.catalog import CODER, VISION, displayName
from .claw.tools import STATE, VERBATIM, ToolError
from .engine import Engine, EngineError
from .engineupdate import TestFailed

addonHandler.initTranslation()

TEST_CONTEXT = 8192
# A request of about fitcheck.LONG_REQUEST pieces, for the timing: a list as VisionClaw's longer questions are.
_LONG = "\n".join(
	f"{n}. {kind}, {place}, {state}" for n, (kind, place, state) in enumerate((
		(k, p, s) for k in ("Save button", "Open button", "volume slider", "search field", "history list", "settings tab")
		for p in ("in the toolbar", "in the status bar", "in the main area", "in the menu bar") for s in (
			"available", "not available", "selected", "not selected", "has the focus")), 1))
LONG_QUESTION = f"These are the things in a window:\n{_LONG}\n\nSay in two sentences what kind of program this may be and why."
LONG_TOKENS = 60
# How long a calibration may take before it is given up, and how often it is asked how far it is.
CALIBRATE_SECONDS, CALIBRATE_LOOK = 2700, 3.0
# Janas reads each expert from the disk when it is first needed, so the first long answer after a start is written several times
# slower than those after it (1 to 3 pieces a second, then 9; seen on 2026-12-21). What is timed is the second one. It begins with
# other words, so that nothing worked out for the first can be used again.
FIRST_WORDS = "This is another window. "
# And it may fill its memory by itself first: that is waited for until it is done, has not moved for WARM_STILL seconds (its
# filling can stop for good before the end), or has taken WARM_SECONDS.
WARM_SECONDS, WARM_STILL, WARM_LOOK = 180, 10.0, 0.5


def conf():
	return config.conf["visionClaw"]


def _short(entry):
	return displayName(entry).split(", used for")[0]


def _key(path):
	"""What the answer of Janas's own check of a model file is kept under: its name and size."""
	try:
		return f"{os.path.basename(path)}|{os.path.getsize(path)}"
	except OSError:
		return ""


class Keeper:
	"""The Janas-LLM on this computer: which one, whether it passed, what it measured, and which engine the user chose."""

	def __init__(self, plugin, dataDir):
		self.plugin = plugin
		self.root = os.path.join(dataDir, engines.FOLDER)
		self.folder = os.path.join(self.root, janas.FOLDER)
		self._working = threading.Lock()

	# --- What is here ---

	def _state(self):
		try:
			with open(os.path.join(self.folder, janas.TESTS), encoding="utf-8") as f:
				state = json.load(f)
		except (OSError, ValueError):
			state = {}
		state = state if isinstance(state, dict) else {}
		for key in ("tests", "failed", "opens"):
			if not isinstance(state.get(key), dict):
				state[key] = {}
		return state

	def _saveState(self, **found):
		state = dict(self._state(), **found)
		os.makedirs(self.folder, exist_ok=True)
		engineupdate._writeJson(os.path.join(self.folder, janas.TESTS), state)

	def all(self):
		return janas.installed(self.root)

	def using(self):
		return (self.all() or [None])[0]

	def chosen(self):
		return conf()["engineKind"] == enginekinds.JANAS_ID

	def tests(self):
		"""What was timed here, by a model's file: only with the release that is here."""
		here = self.using()
		return {name: test for name, test in self._state()["tests"].items()
			if here and isinstance(test, dict) and test.get("version") == here["version"]}

	def start(self):
		"""When NVDA starts: what a stopped download left is swept, and the runtime is told what is here. Nothing is run."""
		try:
			names = os.listdir(self.folder)
		except OSError:
			names = []
		for name in names:
			if name.startswith((engines.INCOMING, engines.LEAVING)):
				shutil.rmtree(os.path.join(self.folder, name), ignore_errors=True)
				debuglog.log("engine", f"Took away what a stopped download or deletion of Janas left: {name}")
		self.apply()

	def apply(self):
		self.plugin.runtime.useJanas(self.using(), self.root, self._state().get("gpu") is not False, self.opens)

	def opens(self, path):
		"""Whether Janas can open this model file, as its own check said it: None where it was not asked."""
		return self._state()["opens"].get(_key(path))

	def askOpens(self, path, folder=None):
		"""opens, asked of Janas's own check now where it was not (it reads the head of the file only)."""
		known = self.opens(path)
		here = folder or (self.using() or {}).get("dir")
		if known is not None or not here:
			return known
		try:
			said = engineupdate._run(os.path.join(here, janas.FILE_EXE), [path])
		except (OSError, subprocess.SubprocessError) as e:
			debuglog.error("engine", "Janas could not be asked whether it opens a model file", e)
			return None
		found = bool(janas.fileOk(said))
		debuglog.log("engine", f"Janas {'opens' if found else 'cannot open'} {os.path.basename(path)}: {said.strip()[-300:]}")
		if _key(path):
			self._saveState(opens=dict(self._state()["opens"], **{_key(path): found}))
		return found

	def models(self):
		"""The models on this computer that may run in Janas, each file once, the ones in use first: (entry, file)."""
		models = self.plugin.runtime.catalog
		inUse = [conf()["visionModel"], conf()["coderModel"]]
		found = [e for role in (VISION, CODER) for e in models.installed(role) if catalog.isJns(e) or catalog.isMoe(e)]
		found.sort(key=lambda e: (e["id"] not in inUse, catalog.isAbliterated(e), e["memoryGb"]))
		each = {}
		for entry in found:
			each.setdefault(models.paths(entry)[0], entry)
		return [(entry, path) for path, entry in each.items()]

	def infoText(self):
		return janas.infoText(self.all(), None, conf()["engineKind"])

	# --- Online ---

	def look(self):
		"""Read Janas's list of releases: the one that may be downloaded, or None. Goes online: only on the user's say."""
		here = self.using()
		found = janas.newest(json.loads(net.fetchText(janas.RELEASES_URL, limit=janas.LIST_BYTES, hosts=janas.HOSTS)),
			(here or {}).get("version") or "", engineupdate.machine(), failed=self._state()["failed"])
		debuglog.log("engine", f"Looked for Janas-LLM: {found['name'] + ' ' + found['version'] if found else 'nothing newer'}.")
		return found

	# --- The test ---

	def _engineFor(self, folder, entry, path, inJanas, log):
		"""(an engine that is started with a model, what to call when it is done). Raises TestFailed or EngineError."""
		runtime = self.plugin.runtime
		if not inJanas:
			choice = (runtime.chain() or [backend.Backend(backend.CPU, None)])[0]
			split = backend.splits(entry["memoryGb"], choice)
			engine = Engine(self.plugin.engineDir, log, self.plugin.engines.args())
			# Without its picture file, as Janas has it.
			engine.ensure(path, None, backend.engineArgs(choice, False, split), TEST_CONTEXT, env=backend.engineEnv(choice, split))
			return engine
		experts, dense = catalog.expertsGb(entry, None if catalog.isJns(entry) else self._expertBytes(path))
		free = hardware.freeMemoryGb()
		cache = janas.cacheGb(free, experts, dense)
		if cache is None:
			raise TestFailed(janas.tooLittleText(_short(entry), free or 0))
		gpu = self._state().get("gpu") is not False and conf()["backend"] != backend.CPU
		engine = Engine(folder, log, (), kind=janas.KIND)
		engine.ensure(path, None, janas.engineArgs(cache, os.path.join(self.folder, janas.CACHE), gpu), TEST_CONTEXT,
			env=janas.environment(self.root))
		return engine

	@staticmethod
	def _expertBytes(path):
		from .claw import gguf
		return gguf.expertBytes(path)

	@staticmethod
	def _timed(engine, cancel, before=""):
		"""{"wait", "wrote"}: seconds before the first word of an answer to a long request, and words written a second."""
		info = {}
		answer = engine.chat([{"role": "user", "content": before + LONG_QUESTION}], LONG_TOKENS, cancel=cancel, raw=True, info=info)
		if answer is None:
			raise net.Cancelled()
		timings = info.get("timings") or {}
		pieces = timings.get("predicted_per_second") or (
			info.get("pieces", 0) / max(0.1, info.get("seconds", 0) - info.get("first", 0)))
		if not answer.strip() or not info.get("first") or not pieces:
			raise TestFailed("it gave no answer to a long request")
		return {"wait": round(info["first"], 1), "wrote": round(pieces * fitcheck.WORDS_PER_TOKEN, 1)}

	@staticmethod
	def _warm(engine, cancel):
		"""Wait until Janas has filled its memory, so that what is timed is how it runs, not how it starts."""
		began = moved = time.monotonic()
		filled = None
		while True:
			health = engine.api("/health")
			health = health if isinstance(health, dict) else {}
			now = time.monotonic()
			if health.get("state") != "warming" or now - began > WARM_SECONDS:
				break
			if health.get("preload") != filled:
				filled, moved = health.get("preload"), now
			elif now - moved > WARM_STILL:
				break
			if (cancel.wait(WARM_LOOK) if cancel is not None else time.sleep(WARM_LOOK)):
				raise net.Cancelled()
		debuglog.log("engine", f"Janas is timed after {now - began:.0f} s of waiting for its memory; it says: {health}")

	def _form(self, engine, name, cancel):
		answer = engine.chat([{"role": "user", "content": "Is two more than one? Answer in the form."}], 24, cancel=cancel,
			options={"response_format": {"type": "json_schema", "json_schema": {
				"name": "form", "strict": True, "schema": engineupdate.TEST_SCHEMA}}}, raw=True)
		if answer is None:
			raise net.Cancelled()
		try:
			form = json.loads(answer)
		except ValueError:
			form = None
		if not isinstance(form, dict) or form.get("answer") not in ("yes", "no"):
			raise TestFailed(f"{name}'s answer through it did not keep to VisionClaw's form: {answer!r}")

	def time(self, entry, path, version, folder, job, cancel, llama=True):
		"""Test a model in the Janas of a folder and time it, then in llama.cpp with the same file: {"model", "version", "day",
		"janas", "llama"}. llama: False for Janas alone, or the figures from before. Raises TestFailed or net.Cancelled."""
		name = _short(entry)
		found = {"model": name, "version": version, "day": engineupdate._today(), "janas": None,
			"llama": llama if isinstance(llama, dict) else None}
		try:
			self.plugin.runtime.stopWhenIdle(cancel)
		except EngineError:
			raise net.Cancelled()
		both = llama is True and not catalog.isJns(entry)
		for inJanas in (True, False) if both else (True,):
			called = janas.NAME if inJanas else "llama.cpp"
			if job is not None:
				# Translators: What VisionClaw is doing while it times a model in an engine, as a status update says it.
				job.setActivity(_("Testing and timing {model} in {engine}").format(model=name, engine=called))
			log = os.path.join(self.root, engines.TEST_LOG)
			engine, passed = None, False
			try:
				try:
					engine = self._engineFor(folder, entry, path, inJanas, log)
					if cancel is not None and cancel.is_set():
						raise net.Cancelled()
					self._form(engine, name, cancel)
					if inJanas:
						self._timed(engine, cancel, FIRST_WORDS)
						self._warm(engine, cancel)
					found["janas" if inJanas else "llama"] = self._timed(engine, cancel)
				except EngineError as e:
					if cancel is not None and cancel.is_set():
						raise net.Cancelled()
					if inJanas:
						raise TestFailed(f"{name} did not run in it: {e}")
					# llama.cpp is the engine the user has: where it cannot run this file now, there is nothing to compare.
					debuglog.error("engine", f"{name} could not be timed in llama.cpp", e)
				except TestFailed:
					if inJanas:
						raise
				passed = True
			finally:
				if engine is not None:
					engine.stop()
				engineupdate._dropTestLog(log, tell=not passed)
		debuglog.log("engine", f"Timed: {found}")
		return found

	def keepTest(self, path, test):
		self._saveState(tests=dict(self._state()["tests"], **{os.path.basename(path): test}))

	def _check(self, folder, found, job, cancel, wanted=None):
		"""What a downloaded Janas must pass before it is kept: (the options its help names, the timing or None). wanted: the
		entry it was got for, tested first."""
		exe = os.path.join(folder, janas.EXE)
		if job is not None:
			# Translators: What VisionClaw is doing while it checks an engine it downloaded.
			job.setActivity(_("Asking the new engine its version and options"))
		try:
			version = janas.parseVersion(engineupdate._run(exe, ["--version"]))
			helpText = engineupdate._run(exe, ["--help"])
		except (OSError, subprocess.SubprocessError) as e:
			raise TestFailed(f"it did not start to say its version: {e}")
		if version != found["version"]:
			raise TestFailed(f"it says it is {version or 'nothing'}, not {found['version']}")
		missing = janas.missingFlags(helpText)
		if missing:
			raise TestFailed(f"its help does not name {engines._joined(missing)}, which VisionClaw starts it with")
		try:
			chip = janas.chipOk(engineupdate._run(os.path.join(folder, janas.CHIPS_EXE), []))
		except (OSError, subprocess.SubprocessError) as e:
			debuglog.error("engine", "Janas's check of the graphics chip did not run", e)
			chip = None
		# Only a chip its own check passed is given to it; the processor alone always works.
		self._saveState(gpu=chip is True)
		test = None
		for entry, path in sorted(self.models(), key=lambda one: wanted is None or one[0]["dir"] != wanted["dir"]):
			if self.askOpens(path, folder) is False:
				continue
			test = self.time(entry, path, version, folder, job, cancel)
			self.keepTest(path, test)
			break
		return engines.flagsIn(helpText) & set(janas.FLAGS), test

	# --- Getting it ---

	def get(self, found, request, job, cancel, wanted=None):
		"""Download, check, test and keep a release; the one before is deleted once it passed. Returns (the sentence for the
		user, whether it is here now). A release that fails is not kept and not offered again."""
		before = self.all()
		incoming = os.path.join(self.folder, engines.INCOMING + found["version"])
		zipPath = None
		try:
			janas.confirmed(found, net.fetchText(found["shaUrl"], limit=janas.SHA_BYTES, hosts=janas.HOSTS))
		except (OSError, ValueError) as e:
			debuglog.error("engine", f"Janas-LLM {found['version']} could not be checked before its download", e)
			return f"{janas.NAME} {found['version']} was not downloaded: {str(e).rstrip('.')}. Your models run as before.", bool(before)
		try:
			os.makedirs(self.folder, exist_ok=True)
			zipPath = self.plugin.engines._download(found, job, cancel)
			with zipfile.ZipFile(zipPath) as z:
				kept, left = janas.unpackPlan(z.namelist())
			self.plugin.engines._unpack(zipPath, kept, incoming, cancel)
			flags, test = self._check(incoming, found, job, cancel, wanted)
		except net.Cancelled:
			shutil.rmtree(incoming, ignore_errors=True)
			return "You stopped it, so Janas-LLM was not kept. Your models run as before.", bool(before)
		except (TestFailed, ValueError, KeyError, zipfile.BadZipFile) as e:
			shutil.rmtree(incoming, ignore_errors=True)
			self.plugin.engines._forget(zipPath)
			self._saveState(failed=dict(self._state()["failed"], **{found["version"]: str(e)}))
			debuglog.error("engine", f"Janas-LLM {found['version']} was not used", e)
			return janas.failedText(found, str(e).rstrip(".")), bool(before)
		except OSError as e:
			shutil.rmtree(incoming, ignore_errors=True)
			debuglog.error("engine", f"Janas-LLM {found['version']} could not be downloaded or unpacked", e)
			return f"{janas.NAME} {found['version']} could not be downloaded: {e}. Nothing was changed. You can try again later.", bool(before)
		except BaseException:
			shutil.rmtree(incoming, ignore_errors=True)
			raise
		final = os.path.join(self.folder, found["version"])
		shutil.rmtree(final, ignore_errors=True)
		said = janas.timingText(test)
		engineupdate._writeJson(os.path.join(incoming, janas.INFO), janas.record(
			found, engineupdate._hashed(incoming), flags, said, engineupdate._today()))
		os.replace(incoming, final)
		self.plugin.engines._forget(zipPath)
		now = self.using()
		if not now or now["version"] != found["version"]:
			return f"{janas.NAME} {found['version']} was unpacked, but it was not there whole when its folder was read again. It is not used.", bool(before)
		self.apply()
		removed, freed, stayed = self.plugin.engines.removeChecked(before)
		self.plugin.changes.add(f"{changes.ENGINE}janas", janas.NAME, before[0]["version"] if before else "", now["version"],
			janas.named(before[0]) if before else "not there", janas.named(now), request, more={"what": "janas", "to": now["version"]})
		debuglog.log("engine", f"{janas.named(now)} is here; {left} files of the download were not unpacked.")
		return janas.adoptedText(now, said, janas.removedText(removed, freed, stayed) if before else ""), True

	# --- Which engine is used, and removing it ---

	def choose(self, ident, request):
		"""Which engine the models run in from now on; read back from the settings. Returns whether it changed."""
		was = conf()["engineKind"]
		if was == ident:
			return False
		conf()["engineKind"] = ident
		if conf()["engineKind"] != ident:
			raise ToolError("The setting did not take, so your models run as before.")
		names = {enginekinds.JANAS_ID: janas.NAME}
		self.plugin.changes.add(f"{changes.ENGINE}kind", "The engine the models run in", was, ident,
			names.get(was, "llama.cpp"), names.get(ident, "llama.cpp"), request, more={"what": "engineKind", "from": was, "to": ident})
		return True

	def remove(self, found):
		"""Delete these; the models run in llama.cpp again. Returns removeChecked's three."""
		if self.chosen():
			conf()["engineKind"] = enginekinds.LLAMA_ID
		self.plugin.runtime.useJanas(None)
		done = self.plugin.engines.removeChecked(found)
		if not self.all():
			shutil.rmtree(os.path.join(self.folder, janas.CACHE), ignore_errors=True)
		self.apply()
		return done

	def calibrate(self, entry, path, job, cancel):
		"""Have Janas measure how a model runs fastest here. Returns the sentence. Raises TestFailed or net.Cancelled."""
		here, before = self.using(), self.tests().get(os.path.basename(path))
		try:
			self.plugin.runtime.stopWhenIdle(cancel)
		except EngineError:
			raise net.Cancelled()
		log = os.path.join(self.root, engines.TEST_LOG)
		engine, passed, began = None, False, time.monotonic()
		try:
			engine = self._engineFor(here["dir"], entry, path, True, log)
			engine.api("/janas/calibration", "POST")
			while True:
				if (cancel.wait(CALIBRATE_LOOK) if cancel is not None else time.sleep(CALIBRATE_LOOK)):
					raise net.Cancelled()
				state = engine.api("/janas/calibration")
				if state.get("running") is False and time.monotonic() - began > 3 * CALIBRATE_LOOK:
					break
				if time.monotonic() - began > CALIBRATE_SECONDS:
					raise TestFailed("it was not done after 45 minutes")
				if job is not None and isinstance(state.get("fraction"), (int, float)):
					# Translators: What VisionClaw is doing while Janas-LLM measures how a model runs fastest, as a status update says it.
					job.setActivity(_("Measuring how the model runs fastest here, {percent} percent").format(percent=round(state["fraction"] * 100)))
			passed = True
		except EngineError as e:
			raise TestFailed(str(e))
		finally:
			if engine is not None:
				engine.stop()
			engineupdate._dropTestLog(log, tell=not passed)
		seconds = time.monotonic() - began
		test = self.time(entry, path, here["version"], here["dir"], job, cancel, llama=(before or {}).get("llama") or False)
		self.keepTest(path, test)
		return janas.calibratedText(_short(entry), seconds, (before or {}).get("janas"), test["janas"])

	# --- The computer, for the set-up ---

	def scan(self, cancelled=lambda: False):
		"""(fitcheck.Machine, scan.Scan) of this computer: only read. The drive is timed with a model file that is there."""
		models = self.plugin.runtime.catalog
		free, kind, drive = hardware.diskFacts(models.modelsDir)
		here = fitcheck.machine(hardware.memoryGb(), self.plugin.runtime.devices(), conf()["backend"], free, kind, drive)
		largest = ""
		for role in (VISION, CODER):
			for entry in models.installed(role):
				path = models.paths(entry)[0]
				if not largest or os.path.getsize(path) > os.path.getsize(largest):
					largest = path
		return here, scan.read(drive, largest, engineupdate.machine(), processor.facts(), hardware.freeMemoryGb(), cancelled)

	def setUp(self, row, request, job, cancel):
		"""Carry out a choice of the set-up after the user's yes: what is missing downloaded, the engine got and tested, the
		models and the engine chosen. Returns the sentences for the user, whole."""
		models = self.plugin.runtime.catalog
		entries = models.entries()
		wanted = [e for e in (row.entry, bestfit.coderOf(entries, row.entry)) if e is not None]
		name, said = displayName(row.entry), []

		def progress(done, total):
			if job is not None and total:
				# Translators: What VisionClaw is doing while it downloads a model, as a status update says it.
				job.setActivity(_("Downloading {name}, {percent} percent of {size} GB").format(
					name=name, percent=done * 100 // total, size=f"{total / 2 ** 30:.1f}"))
		try:
			models.download(row.entry, progress, cancel)
			for entry in wanted[1:]:
				models.download(entry, None, cancel)
		except net.Cancelled:
			return f"You stopped the download of {name}. What arrived is kept, so that it goes on from there. Nothing else was changed."
		except (OSError, ValueError) as e:
			return f"{name} could not be downloaded: {e}. What arrived is kept, so that it goes on from there. Nothing else was changed."
		if row.engine == enginekinds.JANAS_ID and not self.using():
			try:
				found = self.look()
			except (OSError, ValueError) as e:
				return f"{name} is on this computer. {janas.NAME}'s list of releases could not be read: {e}. Your models run as before."
			if found is None:
				return f"{name} is on this computer. {janas.newestText([])} Your models run as before."
			text, here = self.get(found, request, job, cancel, row.entry)
			said.append(text)
			if not here:
				return " ".join([f"{name} is on this computer."] + said)
		if row.engine == enginekinds.JANAS_ID and self.askOpens(models.paths(row.entry)[0]) is False:
			return " ".join([f"{name} is on this computer, but {janas.NAME} says that it cannot open it. Your models run as before."] + said)
		path = models.paths(row.entry)[0]
		if row.engine == enginekinds.JANAS_ID and os.path.basename(path) not in self.tests():
			here = self.using()
			try:
				test = self.time(row.entry, path, here["version"], here["dir"], job, cancel)
			except net.Cancelled:
				return " ".join([f"You stopped the test. {name} is on this computer, and your models run as before."] + said)
			except TestFailed as e:
				return " ".join([f"{name} is on this computer, but the test failed: {e}. Your models run as before."] + said)
			self.keepTest(path, test)
			said.append(janas.timingText(test))
		conf()["visionModel"] = row.entry["id"]
		if len(wanted) > 1:
			conf()["coderModel"] = wanted[1]["id"]
		self.choose(enginekinds.JANAS_ID if row.engine == enginekinds.JANAS_ID else enginekinds.LLAMA_ID, request)
		self.apply()
		self.plugin.modelsChanged()
		eyes = self.plugin.runtime.eyes() if row.engine == enginekinds.JANAS_ID else None
		if row.engine == enginekinds.JANAS_ID:
			said.append(f"Questions about pictures go to {_short(eyes)}, in llama.cpp." if eyes else
				"No model that sees pictures is on this computer: get a small one, such as Qwen3.5 2B, in the models window, NVDA+Alt+M.")
		return " ".join(said + [f"{name} runs in {janas.NAME if row.engine == enginekinds.JANAS_ID else 'llama.cpp'} from now on and starts "
			"with your next request."])


def flow(plugin, keeper, ask, request, cancel):
	"""Look for Janas-LLM's newest release after a question, get it after a second one, and offer the calibration after a
	third. ask(question, choices) is the plugin's question. Returns the sentences for the user, whole."""
	if not keeper._working.acquire(blocking=False):
		return "VisionClaw is already getting or testing Janas-LLM. Press NVDA+Alt+P to hear how far it is."
	try:
		if host.LINUX:
			return keeper.testNow(ask, request, cancel)  # it came with the package: tested, and not downloaded
		# Translators: Asked before VisionClaw goes online to look for the Janas-LLM engine.
		if ask(_("VisionClaw will go online once, to the page of Janas-LLM on GitHub, github.com/prabanta-dev/janas, and read its "
				"list of releases. Nothing about you or your computer is sent; GitHub sees your internet address, as any website "
				"does. Look now?"),
				# Translators: The choices before VisionClaw goes online to look for the Janas-LLM engine.
				[_("Yes, look"), _("No")]) != 0:
			return "You said no, so VisionClaw did not go online."
		why = bestfit.janasRuns(scan.Scan(arch=engineupdate.machine(), windows=scan._safe(scan.windows)))
		if why:
			return f"{why}, so it was not looked for."
		try:
			found = keeper.look()
		except (OSError, ValueError) as e:
			return f"{janas.NAME}'s list of releases could not be read: {e}. Nothing was changed."
		here = keeper.all()
		if found is None:
			return janas.newestText(here)
		if cancel is not None and cancel.is_set():
			return "You stopped it. Nothing was changed."
		models = [_short(entry) for entry, _path in keeper.models()[:1]]
		# Translators: The choices before VisionClaw downloads the Janas-LLM engine.
		# Tuned after the download only where a model runs in Janas already: elsewhere llama.cpp stays the engine in use.
		tuner = getattr(plugin, "tuner", None)
		inUse = tuner is not None and here and any(entry is not None and plugin.runtime.inJanas(entry) for entry in (plugin.runtime.entry(VISION), plugin.runtime.entry(CODER)))
		if ask(janas.question(found, here, janas.modelLine(models), tuning.question(tuner.byItself()) if inUse else ""), [_("Yes, download and test it"), _("No, not now")]) != 0:
			return janas.availableText(found) + " You said not now, so nothing was downloaded."
		# Translators: What VisionClaw is doing, as a status update says it: "Still getting Janas-LLM".
		job = engineupdate._job(plugin, _("getting Janas-LLM"), cancel)
		try:
			said, _here = keeper.get(found, request, job, cancel)
		finally:
			engineupdate._end(plugin, job)
		if inUse and (keeper.using() or {}).get("version") == found["version"]:
			said = " ".join(text for text in (said, tuner.afterUpdate()) if text)
		return said
	finally:
		keeper._working.release()


def tune(plugin, keeper, ask, cancel, always=False):
	"""Offer the calibration for the model that would run in Janas, and do it after a yes."""
	found = [(entry, path) for entry, path in keeper.models() if keeper.askOpens(path) is not False]
	if not keeper.using():
		return janas.NOT_HERE
	if not found:
		return "No model that Janas-LLM can run is on this computer, so there is nothing to measure."
	entry, path = found[0]
	# Translators: The choices before Janas-LLM measures how a model runs fastest on this computer.
	if ask(janas.calibrateQuestion(_short(entry), catalog.isJns(entry)), [_("Yes, measure it"), _("No")]) != 0:
		return "You said no, so nothing was measured. The model works as it is."
	if not keeper._working.acquire(blocking=False):
		return "VisionClaw is already getting or testing Janas-LLM. Press NVDA+Alt+P to hear how far it is."
	# Translators: What VisionClaw is doing, as a status update says it: "Still measuring how Janas-LLM runs fastest".
	job = engineupdate._job(plugin, _("measuring how Janas-LLM runs fastest"), cancel)
	try:
		return keeper.calibrate(entry, path, job, cancel)
	except net.Cancelled:
		return "You stopped it. The model works as before."
	except TestFailed as e:
		return f"It could not be measured: {e}. The model works as before."
	finally:
		engineupdate._end(plugin, job)
		keeper._working.release()


def undo(plugin, change, confirm):
	"""Put back what a change of this file did (engineupdate.undoEngine hands it here): the engine chosen before, or Janas
	taken away again."""
	keeper = plugin.janas
	if change.get("what") == "engineKind":
		ident = change.get("from") or enginekinds.LLAMA_ID
		if ident == enginekinds.JANAS_ID and not keeper.using():
			plugin.changes.markUndone(change)
			return janas.NOT_HERE
		# Translators: Asked before the models run in the engine they ran in before. {name} is the engine's name.
		confirm(_("Run your models in {name} again?").format(name=enginekinds.kind(ident).name))
		conf()["engineKind"] = ident
		if conf()["engineKind"] != ident:
			return "The setting did not take, so this stays on the list of changes."
		plugin.changes.markUndone(change)
		return f"Your models run in {enginekinds.kind(ident).name} again from the next request on."
	found = [one for one in keeper.all() if one["version"] == change.get("to")]
	if not found:
		plugin.changes.markUndone(change)
		return "That Janas-LLM is not here any more, so there is nothing to take away."
	confirm(janas.removeQuestion(found, keeper.chosen()))
	gone, freed, stayed = keeper.remove(found)
	if gone:
		plugin.changes.markUndone(change)
	return janas.removedText(gone, freed, stayed or found)


def register(plugin, add, text, onMain, confirm, mustAgree):
	"""The tools for Janas-LLM and the set-up. The helpers are those of nvdatools.build."""
	asked = text("what the user asked for, in their own words", maxLength=400, auto=True)

	def keeper():
		found = getattr(plugin, "janas", None)
		if found is None:
			raise ToolError("The part of VisionClaw that keeps the Janas-LLM engine is not ready.")
		return found

	def words(task, asked):
		return str(asked or getattr(task, "request", "") or "")

	def info(task, asked):
		return keeper().infoText()

	def get(task, asked):
		return flow(plugin, keeper(), plugin.clawAsk, words(task, asked), getattr(task, "cancel", None))

	def use(task, asked):
		found = keeper()
		here = found.using()
		if here is None:
			raise ToolError(janas.NOT_HERE)
		models = [(entry, path) for entry, path in found.models() if found.askOpens(path) is not False]
		chosen = [entry for entry, _path in models if entry["id"] in (conf()["visionModel"], conf()["coderModel"])]
		if not models:
			raise ToolError("Janas-LLM runs mixtures of experts, such as Qwen4 35B A3B, and none is on this computer. Say \"set up "
				"Qwen 4 for this computer\" to choose one. Nothing was changed.")
		if not chosen:
			raise ToolError(f"The models you chose run in llama.cpp only: Janas-LLM runs mixtures of experts, such as {_short(models[0][0])}, "
				"which is on this computer. Choose it in the models window, NVDA+Alt+M, and say it again. Nothing was changed.")
		if found.chosen():
			return f"{_short(chosen[0])} runs in {janas.named(here)} already. Nothing was changed."
		if host.LINUX:
			found.checkChip()
		eyes = plugin.runtime.eyes()
		mustAgree(janas.switchQuestion(here, _short(chosen[0]), _short(eyes) if eyes and not catalog.isMoe(eyes) else ""))
		found.choose(enginekinds.JANAS_ID, words(task, asked))
		found.apply()
		return janas.switchedText(here, _short(chosen[0]))

	def leave(task, asked):
		found = keeper()
		jns = [e for e in (plugin.runtime.entry(VISION), plugin.runtime.entry(CODER)) if catalog.isJns(e)]
		if not found.choose(enginekinds.LLAMA_ID, words(task, asked)) and not jns:
			return janas.ALREADY_LLAMA
		return janas.LEFT if not jns else (f"{_short(jns[0])} runs in {janas.NAME} only. Choose another model in the models window, "
			"NVDA+Alt+M, to use llama.cpp for it; every other model runs in llama.cpp.")

	def calibrate(task, asked):
		return tune(plugin, keeper(), plugin.clawAsk, getattr(task, "cancel", None))

	def remove(task, asked):
		found = keeper()
		here = found.all()
		if not here:
			return f"{janas.NAME} is not on this computer, so there is nothing to remove."
		if host.LINUX:
			return found.setAside(words(task, asked))
		confirm(janas.removeQuestion(here, found.chosen()))
		return janas.removedText(*found.remove(here))

	def fit(task, asked):
		if globalVars.appArgs.secure:
			raise ToolError("This is not available on Windows' secure screens.")
		from . import bestfitui
		task.check()
		here, facts = keeper().scan(lambda: bool(getattr(task, "cancel", None) and task.cancel.is_set()))
		onMain(bestfitui.show, plugin, here, facts, words(task, asked))
		rows = bestfit.rows(plugin.runtime.catalog.entries(), here, facts, keeper().tests())
		return (f"{bestfit.rowText(rows[0], plugin.runtime.catalog.missingBytes(rows[0].entry))}. {rows[0].why} A window shows what "
			"VisionClaw found about this computer and every other choice. Nothing was changed or downloaded.")

	add("janas_info", "say whether the Janas-LLM engine, a second engine beside llama.cpp, is on this computer and in use, and what it is for",
		info, {"asked": asked}, looks=True, title="Looking at the Janas engine", tell=VERBATIM)
	add("get_janas", "look on Janas-LLM's own page on GitHub for its newest release, after a question, and get it after a second one: "
		"checked, and tested and timed with a model on this computer; llama.cpp stays the engine in use",
		get, {"asked": asked}, changes=True, title="Looking for the Janas engine", tell=VERBATIM, readback=STATE)
	add("use_janas", "run the user's mixture-of-experts model in the Janas-LLM engine from now on, after a question",
		use, {"asked": asked}, changes=True, title="Switching to the Janas engine", tell=VERBATIM, readback=STATE)
	add("use_llama", "run the models in llama.cpp again instead of Janas-LLM",
		leave, {"asked": asked}, changes=True, title="Going back to llama.cpp", tell=VERBATIM, readback=STATE)
	add("calibrate_janas", "have the Janas-LLM engine measure how the model runs fastest on this computer, after a question that says how long",
		calibrate, {"asked": asked}, changes=True, title="Measuring the Janas engine", tell=VERBATIM, readback=STATE)
	add("remove_janas", "remove the Janas-LLM engine VisionClaw downloaded, after a question",
		remove, {"asked": asked}, changes=True, title="Looking at the Janas engine", tell=VERBATIM, readback=STATE)
	add("best_fit", "look at this computer and suggest which build of Qwen 4 and which engine fit it best, in a window with every other choice",
		fit, {"asked": asked}, looks=True, title="Looking at this computer", tell=VERBATIM)
