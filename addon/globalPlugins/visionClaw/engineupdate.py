# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the engine the models run in, kept up to date (claw/engines.py), and FFmpeg for it (claw/ffmpeg.py). The
# owner said on 2026-11-23: "give the user the option to download and update the engine to the latest version, along
# with all the latest dlls that go with it. including any that decode video and audio for future work on this project.
# I do not want the user's engine such as llamacpp to become outdated. everything must remain in sync." Asked when to
# look, he chose "Only when asked, daily as a choice"; asked about FFmpeg, "FFmpeg-Builds on GitHub".
#
#   engine_info    which engine runs the models: llama.cpp, its build, where it is from and where it is, FFmpeg, the
#                  other engines here; only looks
#   check_engine   look for a newer build of llama.cpp after a question, and get it after a second one: downloaded,
#                  checked against GitHub's size and SHA-256, its help read, and tested with the user's own models
#                  before it is used; once it is in use, the engines it replaces are deleted
#   engine_back    go back to the engine before, after a question
#   get_ffmpeg     download FFmpeg for video, after a question
#   remove_engine  remove engines no longer used, or FFmpeg, after a question
#
# Nothing here goes online by itself unless the user chose the daily look in the settings; then a newer build is only
# said, in one sentence. Nothing is downloaded without a yes. Only files of the one release file that claw/engines.py
# names are kept, in the folder engine of VisionClaw's data; NVDA itself, its folders and Windows' PATH are never
# touched. The owner said on 2026-11-24: "when a new version of llamacpp is downloaded by visionclaw, delete the old llama
# engine because it is no longer needed. visionclaw must not clutter the user's computer." So the engines a new build
# replaces are deleted once it passed its test and is in use, which the question before the download says. Asked whether
# the engine that came with VisionClaw, in the add-on's own folder engine, should go too, he said: "Yes, delete it too".
# It goes only where the new engine was tested with one of the user's models; else it stays as the one to go back to.
# Nothing else of the add-on's folder is ever removed.

import datetime
import hashlib
import json
import os
import shutil
import subprocess
import threading
import time
import zipfile

import addonHandler
import globalVars
import ui
import wx
from .vclog import log

from . import net
from .claw import backend, catalog, changes, debuglog, engines, ffmpeg, host, tune
from .claw.catalog import CODER, VISION, displayName
from .claw.tools import FILE, STATE, VERBATIM, ToolError
from .engine import Engine, EngineError, prepareImage
from .claw import safewrite

addonHandler.initTranslation()

CREATE_NO_WINDOW = 0x08000000
# After NVDA has started, how long to wait before looking by itself, so that start-up is not slowed.
START_DELAY_MS = 60000
# How long the new engine may take to say its version, its options or its graphics chips.
RUN_SECONDS = 90
# The test is one small question; the context need not be larger.
TEST_CONTEXT = 2048
TEST_SCHEMA = {"type": "object", "properties": {"answer": {"type": "string", "enum": ["yes", "no"]}},
	"required": ["answer"], "additionalProperties": False}
# A file of a download larger than this is not one of llama.cpp's or FFmpeg's.
MAX_FILE = 500 * 2 ** 20


class TestFailed(Exception):
	"""The new engine or FFmpeg did not pass the test here; the message says why, in words."""


def _today():
	return datetime.date.today().isoformat()


def _run(exe, arguments, timeout=RUN_SECONDS):
	"""What a program says when it is started with these arguments, as text: its own output, nothing more. It is
	started by its full path, with a list of arguments and no shell, in its own folder, without a window."""
	done = subprocess.run(
		[exe] + list(arguments), capture_output=True, timeout=timeout, creationflags=host.flags(CREATE_NO_WINDOW),
		stdin=subprocess.DEVNULL, cwd=os.path.dirname(exe))
	return (done.stdout + done.stderr).decode("utf-8", "replace")


def _hashed(folder):
	"""Every file of a folder with its size and SHA-256, for engine.json and ffmpeg.json."""
	files = {}
	for name in sorted(os.listdir(folder)):
		path = os.path.join(folder, name)
		if not os.path.isfile(path) or name in (engines.INFO, ffmpeg.INFO):
			continue
		digest = hashlib.sha256()
		with open(path, "rb") as f:
			for block in iter(lambda: f.read(1 << 20), b""):
				digest.update(block)
		files[name] = {"size": os.path.getsize(path), "sha256": digest.hexdigest()}
	return files


def _writeJson(path, data):
	with safewrite.atomic(path, encoding="utf-8") as f:
		json.dump(data, f, indent=1)


def _setAside(folder):
	"""Rename a folder that is to be deleted with engines.LEAVING in front of its name, beside it, and return the new
	path; raises OSError where Windows refuses, as it does while a file of it is open. Renamed, it is no engine or FFmpeg
	any more at once, and whatever of it a running program still holds is swept when VisionClaw starts next, instead of
	a half folder staying behind for good."""
	leaving = os.path.join(os.path.dirname(folder), engines.LEAVING + os.path.basename(folder))
	shutil.rmtree(leaving, ignore_errors=True)
	os.replace(folder, leaving)
	return leaving


def _dropTestLog(path, tell=False):
	"""Take away the log a tested engine wrote about itself (engines.TEST_LOG): CLAUDE.md, "Everything temporary is
	deleted when its job ends, however it ended". tell: where the test did not pass, what the engine wrote is put into
	VisionClaw's own log first, whole, where a failed test is looked into. Where Windows does not let go of the file yet,
	it is swept when VisionClaw starts next (Keeper.cleanIncoming). Never raises."""
	try:
		if not os.path.isfile(path):
			return
		if tell:
			try:
				with open(path, encoding="utf-8", errors="replace") as f:
					written = f.read().rstrip()
			except OSError:
				written = ""
			if written:
				debuglog.log("engine", f"What the new engine wrote about itself in its test:\n{written}")
		os.remove(path)
	except OSError as e:
		debuglog.error("engine", f"The test's log {path} could not be taken away now; it is swept at the next start", e)


def machine():
	"""llama.cpp's word for this computer's processor, read from what Windows tells the program."""
	for name in ("PROCESSOR_ARCHITEW6432", "PROCESSOR_ARCHITECTURE"):
		found = engines.arch(os.environ.get(name))
		if found:
			return found
	import platform
	return engines.arch(platform.machine()) or "x64"


class Keeper:
	"""The engines on this computer: which one is used, a newer one fetched and tested, going back, FFmpeg."""

	def __init__(self, plugin, bundledDir, dataDir, conf):
		self.plugin = plugin
		self.bundledDir = bundledDir
		self.dataDir = dataDir
		self.root = os.path.join(dataDir, engines.FOLDER)
		self._conf = conf
		self._working = threading.Lock()
		self._timer = None
		self._cancel = threading.Event()
		self._dll = (None, None, b"")

	# --- What is here ---

	def _state(self):
		try:
			with open(os.path.join(self.root, engines.STATE), encoding="utf-8") as f:
				state = json.load(f)
		except (OSError, ValueError):
			state = {}
		if not isinstance(state, dict):
			state = {}
		state.setdefault("pinned", "")
		if not isinstance(state.get("failed"), dict):
			state["failed"] = {}
		return state

	def _saveState(self, state):
		os.makedirs(self.root, exist_ok=True)
		_writeJson(os.path.join(self.root, engines.STATE), state)

	def all(self):
		return engines.installed(self.bundledDir, self.dataDir)

	def using(self):
		return engines.choose(self.all(), str(self._state().get("pinned") or ""))

	def ffmpegs(self):
		return ffmpeg.installed(self.root)

	def ffmpegDir(self):
		found = self.ffmpegs()
		return found[0]["dir"] if found else ""

	def args(self, using=None):
		return engines.extraArgs(using or self.using(), self.ffmpegDir())

	def cleanIncoming(self):
		"""What an update that NVDA closed in the middle of left: the folders an engine or FFmpeg is unpacked into before
		it is checked, named by VisionClaw's own prefix (engines.INCOMING), and what is left of an old engine or FFmpeg
		that was being deleted while a file of it was in use (engines.LEAVING), in the engine folder and its FFmpeg folder
		only. Nothing else is touched: the engines and FFmpeg that are kept, and an unfinished download, which is kept on
		purpose so that it can go on. In the add-on's own folder, only what is left of the engine that came with
		VisionClaw, under that one name."""
		for folder in (self.root, os.path.join(self.root, ffmpeg.FOLDER)):
			try:
				names = os.listdir(folder)
			except OSError:
				continue
			for name in names:
				path = os.path.join(folder, name)
				if name.startswith((engines.INCOMING, engines.LEAVING)) and os.path.isdir(path):
					shutil.rmtree(path, ignore_errors=True)
					debuglog.log("engine", f"Took away what a stopped update or deletion left: {path}")
		shippedLeft = os.path.join(os.path.dirname(self.bundledDir), engines.LEAVING + os.path.basename(self.bundledDir))
		if os.path.isdir(shippedLeft):
			shutil.rmtree(shippedLeft, ignore_errors=True)
			debuglog.log("engine", f"Took away what was left of the engine that came with VisionClaw: {shippedLeft}")
		# The log of an engine's test that NVDA closed in the middle of: that one file of VisionClaw's own, by its name.
		testLog = os.path.join(self.root, engines.TEST_LOG)
		if os.path.isfile(testLog):
			_dropTestLog(testLog)
			if not os.path.exists(testLog):
				debuglog.log("engine", f"Took away the log a stopped test of an engine left: {testLog}")

	def start(self):
		"""When NVDA starts: (folder, extra arguments, the engine in words) of the engine to use. Nothing is run; what
		the engine knows is read from its llama.dll when the catalog asks. What a stopped update left is swept first."""
		self.cleanIncoming()
		using = self.using()
		catalog.engineKnows = self.knows
		if using is None:
			return self.bundledDir, [], ""
		debuglog.log("engine", f"The models run with {engines.named(using)}, in {using['dir']}.")
		return using["dir"], self.args(using), engines.named(using)

	def knows(self, architecture):
		"""Whether the engine in use knows a model architecture (catalog.knownArchitecture), from its llama.dll."""
		using = self.using()
		if using is None:
			return False
		path = os.path.join(using["dir"], "llama.dll")
		try:
			stamp = os.path.getmtime(path)
			if self._dll[:2] != (path, stamp):
				with open(path, "rb") as f:
					self._dll = (path, stamp, f.read())
		except OSError:
			return False
		return engines.knows(self._dll[2], architecture)

	def olderName(self):
		"""The engine to go back to from the one in use, in words, or "": said where a model started on no choice of
		graphics (runtime.startFailed), with the words that go back to it. Only read; nothing is changed."""
		try:
			using = self.using()
			older = engines.before(self.all(), using) if using else None
		except Exception as e:
			debuglog.error("engine", "Which older engine is here could not be read", e)
			return ""
		return engines.called(older) if older else ""

	def apply(self, using):
		"""Run the models, and asking by voice, with this engine from now on."""
		self.plugin.useEngine(using["dir"], self.args(using), engines.named(using))

	def infoText(self):
		tuner = getattr(self.plugin, "tuner", None)
		return " ".join(text for text in (engines.infoText(self.using(), self.all(), ffmpeg.infoLine((self.ffmpegs() or [None])[0]), machine()), tuner.infoText() if tuner is not None else "") if text)

	# --- Online ---

	def _releases(self, url, limit):
		return json.loads(net.fetchText(url, limit=limit, hosts=engines.HOSTS))

	def lookEngine(self):
		"""Read llama.cpp's list of releases: (the engine in use, the newer build that may be downloaded, or None).
		Goes online: never call it without the user's say. Raises OSError or ValueError."""
		using = self.using()
		found = engines.newest(
			self._releases(engines.RELEASES_URL, engines.LIST_BYTES), (using or {}).get("build") or 0, machine(),
			failed=self._state()["failed"].keys())
		self._conf()["engineLastCheck"] = str(time.time())
		debuglog.log("engine", f"Looked for a newer engine: {found['name'] if found else 'none is newer'}.")
		return using, found

	def lookFfmpeg(self):
		"""Read FFmpeg-Builds' list of releases: (the FFmpeg here or None, a newer build or None). Goes online."""
		have = (self.ffmpegs() or [None])[0]
		found = ffmpeg.newest(
			self._releases(ffmpeg.RELEASES_URL, ffmpeg.LIST_BYTES), (have or {}).get("version") or "", machine())
		debuglog.log("engine", f"Looked for a newer FFmpeg: {found['name'] if found else 'none is newer'}.")
		return have, found

	def _download(self, found, job, cancel):
		"""Download one file of a release and check its size and SHA-256. Earlier downloads are not kept."""
		folder = os.path.join(self.root, engines.DOWNLOADS)
		os.makedirs(folder, exist_ok=True)
		free = shutil.disk_usage(folder).free
		if free < found["size"] * 4:
			raise OSError(
				f"the drive has {free // 2 ** 20} MB free, and the download with what is unpacked from it needs about "
				f"{found['size'] * 4 // 2 ** 20} MB")
		for name in os.listdir(folder):
			if name not in (found["name"], found["name"] + ".part"):
				try:
					os.remove(os.path.join(folder, name))
				except OSError:
					pass
		path = os.path.join(folder, found["name"])
		megabytes = max(1, found["size"] // 2 ** 20)

		def progress(done, total):
			if job is not None and total:
				# Translators: What VisionClaw is doing while it downloads an engine or FFmpeg, as a status update says it.
				job.setActivity(_("Downloading, {percent} percent of {size} MB").format(percent=done * 100 // total, size=megabytes))

		net.download(found["url"], path, found["size"], found["sha256"], progress, cancel, hosts=engines.HOSTS)
		return path

	@staticmethod
	def _unpack(zipPath, kept, folder, cancel):
		shutil.rmtree(folder, ignore_errors=True)
		os.makedirs(folder)
		with zipfile.ZipFile(zipPath) as z:
			for name, disk in kept:
				if cancel is not None and cancel.is_set():
					raise net.Cancelled()
				info = z.getinfo(name)
				if info.file_size > MAX_FILE:
					raise TestFailed(f"{name} in the download is larger than any file of the build")
				with z.open(info) as source, open(os.path.join(folder, disk), "wb") as target:
					shutil.copyfileobj(source, target, 1 << 20)

	# --- The test ---

	def modelsToTest(self):
		"""The user's own models a new engine is tested with, as (entry, model file, picture file or None): the one that
		sees and the one that writes, each once, where its file is on the disk."""
		runtime = self.plugin.runtime
		tried = []
		for role in (VISION, CODER):
			entry = runtime.entry(role)
			if entry is None:
				continue
			model, mmproj = runtime.catalog.paths(entry)
			if not model or not os.path.isfile(model) or any(t[1] == model for t in tried):
				continue
			tried.append((entry, model, mmproj if role == VISION and mmproj and os.path.isfile(mmproj) else None))
		return tried

	def _testModels(self, folder, flags, job, cancel):
		"""Start the new engine with the user's own models, ask each one small question in VisionClaw's form, and have
		the model that sees describe a small picture. Returns (the sentence that says how it went, whether a model was
		tested). Raises TestFailed."""
		runtime = self.plugin.runtime
		tried = self.modelsToTest()
		if not tried:
			return "It was not tested with a model, because no model is downloaded yet.", False
		# The models in use are unloaded for the test, so that the graphics card has room; they start again when needed.
		try:
			runtime.stopWhenIdle(cancel)
		except EngineError:
			raise net.Cancelled()
		said = []
		for entry, model, mmproj in tried:
			name = displayName(entry).split(", used for")[0]
			choice = (runtime.chain() or [backend.Backend(backend.CPU, None)])[0]
			split = backend.splits(entry.get("memoryGb"), choice)
			if job is not None:
				# Translators: What VisionClaw is doing while it tests a newer engine. {model} is a model's name.
				job.setActivity(_("Testing the new engine with {model}").format(model=name))
			testLog = os.path.join(self.root, engines.TEST_LOG)
			engine = Engine(folder, testLog, engines.extraArgs({"flags": flags}, self.ffmpegDir()))
			started = time.monotonic()
			passed = False
			try:
				try:
					engine.ensure(model, mmproj, backend.engineArgs(choice, bool(mmproj), split), TEST_CONTEXT,
						env=backend.engineEnv(choice, split))
				except EngineError as e:
					raise TestFailed(f"it did not start {name} on {backend.describe(choice)}: {e}")
				seconds = time.monotonic() - started
				if cancel is not None and cancel.is_set():
					raise net.Cancelled()
				try:
					answer = engine.chat(
						[{"role": "user", "content": "Is two more than one? Answer in the form."}], 24, cancel=cancel,
						options={"response_format": {"type": "json_schema", "json_schema": {
							"name": "form", "strict": True, "schema": TEST_SCHEMA}}}, raw=True)
				except EngineError as e:
					raise TestFailed(f"{name} did not answer through it: {e}")
				if answer is None:
					raise net.Cancelled()
				try:
					form = json.loads(answer)
				except ValueError:
					form = None
				if not isinstance(form, dict) or form.get("answer") not in ("yes", "no"):
					raise TestFailed(f"{name}'s answer through it did not keep to VisionClaw's form: {answer!r}")
				pictured = ""
				if mmproj:
					from PIL import Image
					try:
						text = engine.describe(prepareImage(Image.new("RGB", (64, 64), "gray"), 64), "What colour is this? One word.", 8, cancel=cancel)
					except EngineError as e:
						raise TestFailed(f"{name} could not describe a picture through it: {e}")
					if text is None:
						raise net.Cancelled()
					if not text.strip():
						raise TestFailed(f"{name} said nothing about a picture through it")
					pictured = " and described a small picture"
				said.append(f"it started {name} on {backend.describe(choice)} in {seconds:.0f} seconds, which kept to "
					f"VisionClaw's form{pictured}")
				passed = True
			finally:
				# The engine is stopped first, so that Windows lets go of its log; then the log goes, however the test ended:
				# passed, failed, stopped by the user or by the request's own stop.
				engine.stop()
				_dropTestLog(testLog, tell=not passed)
		return "Tested here: " + "; ".join(said) + ".", True

	def _test(self, folder, found, job, cancel):
		"""Everything the new engine must pass before it is used. Returns (facts, flags, the test in a sentence, whether
		it was tested with one of the user's models)."""
		exe = os.path.join(folder, engines.EXE)
		if job is not None:
			# Translators: What VisionClaw is doing while it checks a newer engine.
			job.setActivity(_("Asking the new engine its version and options"))
		try:
			facts = engines.parseVersion(_run(exe, ["--version"]))
			helpText = _run(exe, ["--help"])
		except (OSError, subprocess.SubprocessError) as e:
			raise TestFailed(f"it did not start to say its version: {e}")
		if facts is None:
			raise TestFailed("it did not say its version")
		if facts["build"] != found["build"]:
			raise TestFailed(f"it says it is build {facts['build']}, not {found['build']}")
		missing = engines.missingFlags(helpText)
		if missing:
			raise TestFailed(f"its help does not name {engines._joined(missing)}, which VisionClaw starts it with")
		flags = engines.flagsIn(helpText) & set(engines.RECORDED)
		if job is not None:
			# Translators: What VisionClaw is doing while it checks a newer engine.
			job.setActivity(_("Asking the new engine which graphics chips it sees"))
		try:
			seen = backend.parseDevices(_run(exe, ["--list-devices"]))
		except (OSError, subprocess.SubprocessError) as e:
			raise TestFailed(f"it did not say which graphics chips it sees: {e}")
		had = self.plugin.runtime.devices()
		if had and not seen:
			raise TestFailed("it sees none of the graphics chips the engine you have uses")
		return (facts, flags) + tuple(self._testModels(folder, flags, job, cancel))

	# --- Getting a newer engine ---

	def getEngine(self, found, request, job, cancel):
		"""Download, check, test and use a newer build. Returns the sentence for the user. A build that fails the test
		is not used, not offered again, and nothing of it is kept."""
		using = self.using()
		incoming = os.path.join(self.root, engines.INCOMING + f"b{found['build']}")
		zipPath = None
		try:
			zipPath = self._download(found, job, cancel)
			with zipfile.ZipFile(zipPath) as z:
				kept, leftOut = engines.unpackPlan(z.namelist())
			if job is not None:
				# Translators: What VisionClaw is doing while it unpacks a newer engine.
				job.setActivity(_("Unpacking the new engine"))
			self._unpack(zipPath, kept, incoming, cancel)
			licence = self._licence()
			if licence:
				# llama.cpp's MIT licence goes with every copy; the build itself does not carry it.
				shutil.copy2(licence, os.path.join(incoming, engines.LICENCE_FILE))
			facts, flags, tested, withModel = self._test(incoming, found, job, cancel)
		except net.Cancelled:
			shutil.rmtree(incoming, ignore_errors=True)
			return "You stopped it, so the engine you have stays in use. Nothing was changed."
		except (TestFailed, ValueError, zipfile.BadZipFile) as e:
			shutil.rmtree(incoming, ignore_errors=True)
			self._forget(zipPath)
			state = self._state()
			state["failed"][str(found["build"])] = str(e)
			self._saveState(state)
			debuglog.error("engine", f"llama.cpp build {found['build']} was not used", e)
			return engines.failedText(found, str(e))
		except OSError as e:
			shutil.rmtree(incoming, ignore_errors=True)
			debuglog.error("engine", f"llama.cpp build {found['build']} could not be downloaded or unpacked", e)
			return f"llama.cpp build {found['build']} could not be downloaded: {e}. The engine you have stays in use; nothing was changed. You can try again later."
		except BaseException:
			# Whatever else ended it, the request's own stop included: nothing half unpacked is left behind.
			shutil.rmtree(incoming, ignore_errors=True)
			raise
		final = os.path.join(self.root, f"b{found['build']}")
		shutil.rmtree(final, ignore_errors=True)
		_writeJson(os.path.join(incoming, engines.INFO), engines.record(found, facts, _hashed(incoming), flags, tested, _today()))
		os.replace(incoming, final)
		self._forget(zipPath)
		state = self._state()
		state["pinned"] = ""
		self._saveState(state)
		new = self.using()
		# The models stop running from the engine before (runtime.useEngine), so that its folder can be deleted.
		self.apply(new)
		if using is not None:
			self.plugin.changes.add(
				f"{changes.ENGINE}llama.cpp", "VisionClaw's engine", engines.key(using), engines.key(new), engines.named(using),
				engines.named(new), request, more={"what": "engine", "from": engines.key(using), "to": engines.key(new)})
		debuglog.log("engine", f"Now using {engines.named(new)}; left out of the download: {', '.join(leftOut) or 'nothing'}.")
		# The older engines are no longer needed (the owner, 2026-11-24): deleted, but only where the record of engines, read
		# again, chooses the new one. The one that came with VisionClaw goes too ("Yes, delete it too"), only where the new
		# one was tested with one of the user's models; else it stays to go back to.
		removed = None
		if new and not new.get("bundled") and new.get("build") == found["build"]:
			removed = self.removeChecked(engines.replaced(self.all(), found["build"], shippedToo=withModel))
			if removed[0] or removed[2]:
				debuglog.log("engine", "Deleted the engines it replaces: " + (", ".join(engines.named(e) for e in removed[0]) or "none")
					+ "; still there: " + (", ".join(engines.named(e) for e in removed[2]) or "none") + ".")
		return engines.adoptedText(using, new, tested, removed, engines.shipped(self.all()))

	def _licence(self):
		"""Where llama.cpp's licence is to be copied from: the engine that came with VisionClaw, or, once that was deleted,
		an engine VisionClaw downloaded, which carries a copy. None where no engine here has it."""
		for folder in [self.bundledDir] + [e["dir"] for e in self.all()]:
			path = os.path.join(folder, engines.LICENCE_FILE)
			if os.path.isfile(path):
				return path
		return None

	@staticmethod
	def _forget(path):
		for name in (path, (path or "") + ".part"):
			if name and os.path.isfile(name):
				try:
					os.remove(name)
				except OSError:
					pass

	# --- Going back, removing ---

	def back(self, request):
		"""Use the engine before the one in use. Returns (the engine it was, the engine now) or (using, None). Looked at
		again: the record of engines is read from the disk after the change, and where it does not choose the engine gone
		back to, the engine it chooses is given as the third value and nothing is recorded to undo."""
		everything = self.all()
		using = engines.choose(everything, str(self._state().get("pinned") or ""))
		previous = engines.before(everything, using) if using else None
		if previous is None:
			return using, None, None
		self.pinTo(previous)
		now = self.using()
		if not now or engines.key(now) != engines.key(previous):
			return using, previous, now
		self.plugin.changes.add(
			f"{changes.ENGINE}llama.cpp", "VisionClaw's engine", engines.key(using), engines.key(previous),
			engines.named(using), engines.named(previous), request,
			more={"what": "engine", "from": engines.key(using), "to": engines.key(previous)})
		return using, previous, None

	def pinTo(self, engine):
		"""Use this engine from now on; the newest one needs no pin, so that a newer build is used once it is here."""
		everything = self.all()
		state = self._state()
		state["pinned"] = "" if everything and engines.key(engine) == engines.key(everything[0]) else engines.key(engine)
		self._saveState(state)
		self.apply(engine)

	def _inside(self, folder):
		try:
			return os.path.commonpath([os.path.abspath(folder), os.path.abspath(self.root)]) == os.path.abspath(self.root)
		except ValueError:
			return False

	def removeChecked(self, found):
		"""Remove downloaded engines or FFmpeg folders: only folders inside the engine folder of VisionClaw's data.
		Looks at the disk afterwards. Returns (the items that are gone, the bytes made free, the items still there):
		what is said to the user is made from these, never from what was asked. Besides those, only the add-on's own
		engine folder, the one that came with VisionClaw, is removed, and only that very folder (the owner, 2026-11-24:
		"Yes, delete it too"); any other folder is never removed, and is in neither list.
		A folder is first set aside under another name (_setAside): where Windows refuses, nothing of it is touched and
		it is still there, whole; where a file of it was still in use after that, it is gone with "later" set, and what
		is left is swept when VisionClaw starts next (cleanIncoming). So no half engine stays behind for good."""
		gone, stayed, freed = [], [], 0
		for item in found:
			folder = item["dir"]
			if item.get("bundled"):
				# The engine that came with VisionClaw: its own folder in the add-on, and only while the engine is in it.
				if os.path.abspath(folder) != os.path.abspath(self.bundledDir) or not os.path.isfile(os.path.join(folder, engines.EXE)):
					continue
			elif not self._inside(folder) or os.path.abspath(folder) == os.path.abspath(self.root):
				continue
			size = engines.folderSize(folder)
			try:
				leaving = _setAside(folder)
			except OSError as e:
				debuglog.error("engine", f"Could not set {folder} aside to delete it", e)
				stayed.append(item)
				continue
			shutil.rmtree(leaving, ignore_errors=True)
			if os.path.isdir(leaving):
				left = engines.folderSize(leaving)
				debuglog.log("engine", f"A file of {folder} was still in use; what is left is swept at the next start: {leaving}")
				gone.append(dict(item, later=True))
				freed += max(0, size - left)
			else:
				gone.append(item)
				freed += size
		return gone, freed, stayed

	def remove(self, found):
		"""removeChecked, giving back only the bytes made free."""
		return self.removeChecked(found)[1]

	# --- FFmpeg ---

	def getFfmpeg(self, found, request, job, cancel):
		"""Download, check and keep FFmpeg for the engine. Returns the sentence for the user."""
		have = self.ffmpegs()
		folder = os.path.join(self.root, ffmpeg.FOLDER)
		incoming = os.path.join(folder, engines.INCOMING + found["version"])
		zipPath = None
		try:
			zipPath = self._download(found, job, cancel)
			with zipfile.ZipFile(zipPath) as z:
				kept, _leftOut = ffmpeg.unpackPlan(z.namelist(), found["name"])
			if job is not None:
				# Translators: What VisionClaw is doing while it unpacks FFmpeg.
				job.setActivity(_("Unpacking FFmpeg"))
			self._unpack(zipPath, kept, incoming, cancel)
			try:
				said = _run(os.path.join(incoming, "ffmpeg.exe"), ["-hide_banner", "-version"])
				probe = _run(os.path.join(incoming, "ffprobe.exe"), ["-hide_banner", "-version"])
			except (OSError, subprocess.SubprocessError) as e:
				raise TestFailed(f"its programs did not start: {e}")
			if not ffmpeg.says(said).startswith(found["version"]) or not ffmpeg.says(probe).startswith(found["version"]):
				raise TestFailed(f"its programs say they are {ffmpeg.says(said) or 'nothing'}, not {found['version']}")
			if not ffmpeg.isLgpl(said):
				raise TestFailed("its programs say they are not the LGPL build")
		except net.Cancelled:
			shutil.rmtree(incoming, ignore_errors=True)
			return "You stopped it, so nothing was changed."
		except (TestFailed, ValueError, zipfile.BadZipFile, OSError) as e:
			shutil.rmtree(incoming, ignore_errors=True)
			self._forget(zipPath)
			debuglog.error("engine", f"FFmpeg {found['version']} was not kept", e)
			return f"{ffmpeg.named(found)} was not kept: {e}. Nothing was changed."
		except BaseException:
			# Whatever else ended it, the request's own stop included: nothing half unpacked is left behind.
			shutil.rmtree(incoming, ignore_errors=True)
			raise
		final = os.path.join(folder, "n" + found["version"])
		shutil.rmtree(final, ignore_errors=True)
		_writeJson(os.path.join(incoming, ffmpeg.INFO), ffmpeg.record(found, _hashed(incoming), _today()))
		os.replace(incoming, final)
		self._forget(zipPath)
		# Looked at again: the engine's folder is read, and the new FFmpeg must be the one it finds first.
		now = self.ffmpegs()
		if not now or os.path.abspath(now[0]["dir"]) != os.path.abspath(final):
			self.apply(self.using())
			return (f"{ffmpeg.named(found)} was unpacked, but when the engine's folder was read again it was not the FFmpeg "
				"found there, so the engine may not use it. Nothing was put on the list of changes.")
		# The older build goes once the new one works: there is nothing to go back to in FFmpeg.
		older, _freed, stayed = self.removeChecked([item for item in have if os.path.abspath(item["dir"]) != os.path.abspath(final)])
		self.plugin.changes.add(
			f"{changes.ENGINE}ffmpeg", "FFmpeg for the engine", (have[0]["version"] if have else ""), found["version"],
			ffmpeg.named(have[0]) if have else "not there", ffmpeg.named(found), request,
			more={"what": "ffmpeg", "to": "n" + found["version"]})
		self.apply(self.using())
		later = engines.laterText(ffmpeg.named(item) for item in older if item.get("later"))
		return ffmpeg.doneText(found, len(kept)) + (
			f" The older {ffmpeg.named(stayed[0])} could not be removed and is still there." if stayed else "") + (
			" " + later if later else "")

	# --- From the button, and when NVDA starts ---

	def startLater(self):
		"""With the daily choice, look once after NVDA has started, if a day has passed since the last time."""
		if globalVars.appArgs.secure or not engines.due(self._conf()["engineCheck"], self._conf()["engineLastCheck"], time.time()):
			return
		self._timer = wx.CallLater(START_DELAY_MS, self._lookBySelf)

	def _lookBySelf(self):
		def work():
			try:
				_using, found = self.lookEngine()
			except Exception as e:
				log.warning("VisionClaw: could not look for a newer engine", exc_info=True)
				debuglog.error("engine", "Could not look for a newer engine by itself", e)
				return
			if found is not None:
				# Found by itself: one sentence and no window. Nothing is downloaded until the user asks for it.
				wx.CallAfter(ui.message, engines.startedText(found))
		threading.Thread(target=work, name="visionClaw-engine", daemon=True).start()

	def stop(self):
		self._cancel.set()
		if self._timer is not None:
			self._timer.Stop()
			self._timer = None

	def check(self):
		"""The button in the settings: look now, and offer what is newer. The button is the user's asking. Main thread."""
		if globalVars.appArgs.secure:
			return
		# Translators: Spoken when the user asks VisionClaw to look for a newer engine.
		ui.message(_("Looking for a newer engine for VisionClaw's models."))
		self._cancel.clear()
		threading.Thread(target=self._checkWork, name="visionClaw-engine", daemon=True).start()

	def _checkWork(self):
		said = flow(self.plugin, self, ask=self.plugin.clawAsk, request="Look for a newer engine (the button in the settings)",
			cancel=self._cancel, online=None)
		wx.CallAfter(ui.message, said)


def _job(plugin, doing, cancel):
	board = getattr(plugin, "board", None)
	return board.begin(doing, "", cancel=cancel) if board is not None else None


def _end(plugin, job):
	if job is not None:
		plugin.board.end(job, said=False)


def flow(plugin, keeper, ask, request, cancel, online, wantFfmpeg=False):
	"""Look for a newer engine, offer it, get it, offer to remove what is no longer needed, and do the same for FFmpeg
	where it is here, or where the user's words ask for it too (wantFfmpeg). ask(question, choices) is the plugin's
	question; online: the question before going online, or None where the user's asking already was it (the button).
	Returns the sentences for the user, whole."""
	if not keeper._working.acquire(blocking=False):
		return "VisionClaw is already looking for or getting a newer engine. Press NVDA+Alt+P to hear how far it is."
	try:
		haveFfmpeg = bool(keeper.ffmpegs()) or bool(wantFfmpeg)
		if online is not None:
			# Translators: Added to the question before VisionClaw goes online, where FFmpeg is looked for too.
			also = _(", and FFmpeg-Builds' list, for FFmpeg") if haveFfmpeg else ""
			# Translators: Asked before VisionClaw goes online to look for a newer engine. {also} is empty or the words
			# that say FFmpeg's list is read too.
			question = _(
				"VisionClaw will go online once, to llama.cpp's own page on GitHub, and read its list of releases{also}. "
				"Nothing about you or your computer is sent; GitHub sees your internet address, as any website does. "
				"Look now?").format(also=also)
			# Translators: The choices before VisionClaw goes online to look for a newer engine.
			if ask(question, [_("Yes, look"), _("No")]) != 0:
				return "You said no, so VisionClaw did not go online."
		said = []
		try:
			using, found = keeper.lookEngine()
		except (OSError, ValueError) as e:
			return f"llama.cpp's list of releases could not be read: {e}. Nothing was changed."
		if cancel is not None and cancel.is_set():
			return "You stopped it. Nothing was changed."
		if found is None:
			said.append(engines.newestText(using))
		else:
			# The models the new engine will be tested with, as the test itself finds them on the disk.
			toTest = keeper.modelsToTest()
			tried = []
			for entry, _model, _mmproj in toTest:
				name = displayName(entry).split(", used for")[0]
				if name not in tried:
					tried.append(name)
			picture = any(mmproj for _entry, _model, mmproj in toTest)
			# The question names the older engines that are deleted once the new one works, so that the yes covers it; the
			# one that came with VisionClaw among them only where a model is there to test the new one with.
			tuner = getattr(plugin, "tuner", None)
			question = engines.question(found, using, engines.modelLine(tried, picture), others=keeper.all(),
				shippedToo=bool(toTest), tuning=tune.question(tuner.byItself()) if tuner is not None and toTest else "")
			# Translators: The choices before VisionClaw downloads a newer engine.
			if ask(question, [_("Yes, download and test it"), _("No, not now")]) != 0:
				said.append(engines.availableText(found, using) + " You said not now, so nothing was downloaded.")
			else:
				# Translators: What VisionClaw is doing, as a status update says it: "Still getting a newer engine".
				job = _job(plugin, _("getting a newer engine"), cancel)
				try:
					said.append(keeper.getEngine(found, request, job, cancel))
				finally:
					_end(plugin, job)
				# A new build is tuned for this computer, in the background, once this request is over (the owner, 2026-12-24).
				if tuner is not None and (keeper.using() or {}).get("build") == found["build"]:
					said.append(tuner.afterUpdate())
		if haveFfmpeg and not (cancel is not None and cancel.is_set()):
			try:
				have, newer = keeper.lookFfmpeg()
			except (OSError, ValueError) as e:
				said.append(f"FFmpeg-Builds' list could not be read: {e}.")
			else:
				if newer is None:
					said.append(ffmpeg.newestText(have))
				# Translators: The choices before VisionClaw downloads FFmpeg.
				elif ask(ffmpeg.question(newer, have), [_("Yes, download it"), _("No, not now")]) == 0:
					# Translators: What VisionClaw is doing, as a status update says it: "Still getting FFmpeg".
					job = _job(plugin, _("getting FFmpeg"), cancel)
					try:
						said.append(keeper.getFfmpeg(newer, request, job, cancel))
					finally:
						_end(plugin, job)
				else:
					said.append(f"{ffmpeg.named(newer)} is available. You said not now, so it was not downloaded.")
		elif not keeper.ffmpegs():
			said.append("For video, the engine uses FFmpeg, which is not here: say \"get FFmpeg for video\" to download it, after a question.")
		return " ".join(text for text in said if text)
	finally:
		keeper._working.release()


def undoEngine(plugin, change, confirm):
	"""Put back what an engine change did (registered in plugin.undoers for claw/changes.ENGINE): go back to the engine
	before, or take that FFmpeg away again. confirm raises where the user says no."""
	keeper = plugin.engines
	if change.get("what") in ("janas", "engineKind"):
		from . import janasupdate
		return janasupdate.undo(plugin, change, confirm)
	if change.get("what") == "ffmpeg":
		found = [item for item in keeper.ffmpegs() if os.path.basename(item["dir"]) == change.get("to")]
		if not found:
			plugin.changes.markUndone(change)
			return "That FFmpeg is not here any more, so there is nothing to take away."
		# Translators: Asked before FFmpeg, which VisionClaw downloaded, is taken away again. {name} is its name.
		confirm(_("Take {name} away again? The engine then has no FFmpeg for video.").format(name=ffmpeg.named(found[0])))
		gone, freed, stayed = keeper.removeChecked(found)
		keeper.apply(keeper.using())
		if not gone:
			# The folder is still there: said so, and the change is not marked as put back.
			return (f"{ffmpeg.named(found[0])} could not be taken away: its folder is still there. Close any program that "
				"uses it, and say undo that again.")
		plugin.changes.markUndone(change)
		later = engines.laterText(ffmpeg.named(item) for item in gone if item.get("later"))
		return (f"{ffmpeg.named(found[0])} was taken away" + (f", which made {engines._megabytes(freed)} MB free." if freed > 0 else ".")
			+ (" " + later if later else ""))
	everything = keeper.all()
	using = keeper.using()
	target = engines.byKey(everything, change.get("from") or "")
	if target is None:
		# The engine before was deleted once the newer one was in use (the owner, 2026-11-24): the one there is to go back
		# to now, the engine that came with VisionClaw, is offered instead, and the question says so.
		target = engines.before(everything, using) if using else None
		if target is None:
			plugin.changes.markUndone(change)
			return "The engine VisionClaw used before is not on this computer any more, so it cannot go back to it. Nothing was changed."
		# Translators: Asked where the engine VisionClaw used before was deleted when a newer one came. {now} and {before}
		# are engines in words.
		confirm(_("The engine VisionClaw used before was deleted when the newer one came. Go back from {now} to {before} "
			"instead?").format(now=engines.named(using), before=engines.named(target)))
	else:
		# Translators: Asked before VisionClaw goes back to the engine it used before. {now} and {before} are engines in words.
		confirm(_("Go back from {now} to {before}?").format(now=engines.named(using), before=engines.named(target)))
	keeper.pinTo(target)
	# Looked at again: which engine the record on the disk now chooses.
	now = keeper.using()
	if not now or engines.key(now) != engines.key(target):
		return (f"The models were switched to {engines.named(target)}, but when VisionClaw's record of engines was read again "
			f"it chose {engines.named(now) if now else 'no engine'}, so this stays on the list of changes.")
	plugin.changes.markUndone(change)
	return engines.backText(using, target)


def register(plugin, add, text, onMain, confirm, mustAgree):
	"""The tools for the engine and FFmpeg. add, text, onMain, confirm and mustAgree are the helpers of nvdatools.build."""
	asked = text("what the user asked for, in their own words", maxLength=400, auto=True)
	plugin.undoers[changes.ENGINE] = undoEngine

	def keeper():
		found = getattr(plugin, "engines", None)
		if found is None:
			raise ToolError("The part of VisionClaw that keeps its engine is not ready.")
		return found

	def info(task, asked):
		return keeper().infoText()

	def check(task, asked):
		request = str(asked or getattr(task, "request", "") or "")
		wish = engines.wish(request) or engines.wish(str(getattr(task, "request", "") or "")) or {}
		return flow(plugin, keeper(), plugin.clawAsk, request, getattr(task, "cancel", None), online=True,
			wantFfmpeg=wish.get("ffmpeg"))

	def back(task, asked):
		request = str(asked or getattr(task, "request", "") or "")
		found = keeper()
		everything = found.all()
		using = found.using()
		previous = engines.before(everything, using) if using else None
		if previous is None:
			return engines.noBackText(using)
		# Translators: Asked before VisionClaw goes back to the engine before the one in use.
		confirm(_("Go back from {now} to {before}? The models start with it the next time they are needed.").format(
			now=engines.named(using), before=engines.named(previous)))
		old, new, chosen = found.back(request)
		if new and chosen:
			raise ToolError(engines.notBackText(new, chosen))
		return engines.backText(old, new) if new else engines.noBackText(old)

	def getFfmpeg(task, asked):
		request = str(asked or getattr(task, "request", "") or "")
		found = keeper()
		cancel = getattr(task, "cancel", None)
		# Translators: Asked before VisionClaw goes online to look for FFmpeg.
		if plugin.clawAsk(_(
				"VisionClaw will go online once, to FFmpeg-Builds' page on GitHub, and read its list of releases. Nothing "
				"about you or your computer is sent; GitHub sees your internet address, as any website does. Look now?"),
				# Translators: The choices before VisionClaw goes online to look for FFmpeg.
				[_("Yes, look"), _("No")]) != 0:
			return "You said no, so VisionClaw did not go online."
		try:
			have, newer = found.lookFfmpeg()
		except (OSError, ValueError) as e:
			raise ToolError(f"FFmpeg-Builds' list of releases could not be read: {e}. Nothing was changed.")
		if newer is None:
			return ffmpeg.newestText(have) if have else "FFmpeg-Builds has no LGPL build of a release branch for this computer's processor, so nothing was downloaded."
		task.check()
		# Translators: The choices before VisionClaw downloads FFmpeg.
		if plugin.clawAsk(ffmpeg.question(newer, have), [_("Yes, download it"), _("No, not now")]) != 0:
			return f"{ffmpeg.named(newer)} is available. You said not now, so it was not downloaded."
		# Translators: What VisionClaw is doing, as a status update says it: "Still getting FFmpeg".
		job = _job(plugin, _("getting FFmpeg"), cancel)
		try:
			return found.getFfmpeg(newer, request, job, cancel)
		finally:
			_end(plugin, job)

	def remove(task, asked):
		request = str(asked or getattr(task, "request", "") or "")
		wish = engines.wish(request) or {}
		found = keeper()
		if wish.get("ffmpeg"):
			have = found.ffmpegs()
			if not have:
				return "VisionClaw has no FFmpeg on this computer, so there is nothing to remove."
			size = sum(engines.folderSize(item["dir"]) for item in have)
			# Translators: Asked before VisionClaw removes the FFmpeg it downloaded. {name} is its name, {size} megabytes.
			confirm(_("Remove {name}, {size} MB? The engine then has no FFmpeg for video. Nothing else is touched.").format(
				name=ffmpeg.named(have[0]), size=max(1, size // 2 ** 20)))
			gone, freed, stayed = found.removeChecked(have)
			found.apply(found.using())
			if not gone:
				return (f"{ffmpeg.named(have[0])} could not be removed and is still there. Close any program that uses it, "
					"and say it again.")
			later = engines.laterText(ffmpeg.named(item) for item in gone if item.get("later"))
			return (f"Removed {ffmpeg.named(gone[0])}" + (f", which made {engines._megabytes(freed)} MB free" if freed > 0 else "") + "."
				+ (f" {ffmpeg.named(stayed[0])} is still there." if stayed else "") + (" " + later if later else ""))
		everything = found.all()
		using = found.using()
		if using is None:
			return "There is no engine here to keep or remove."
		# Every downloaded engine that is not in use: old ones are no longer needed, and the one that came with VisionClaw
		# stays to go back to.
		spare = engines.spare(everything, using)
		if not spare:
			return engines.nothingToRemoveText(using)
		confirm(engines.removeQuestion(spare))
		return engines.removedText(*found.removeChecked(spare))

	add("engine_info",
		"say which engine runs VisionClaw's models: llama.cpp's server, its build, where it came from and where it is, "
		"FFmpeg for video, and the other engines on this computer",
		info, {"asked": asked}, looks=True, title="Looking at VisionClaw's engine", tell=VERBATIM)
	add("check_engine",
		"look on llama.cpp's own page on GitHub for a newer build of the engine that runs the models, after a question, "
		"and get it with every DLL that comes with it after a second one: checked, and tested with the user's own models "
		"before it is used; the older engines, the one that came with VisionClaw among them, are then deleted",
		check, {"asked": asked}, changes=True, title="Looking for a newer engine", tell=VERBATIM, readback=STATE)
	add("engine_back",
		"go back to the engine VisionClaw used before the one in use, after a question",
		back, {"asked": asked}, changes=True, title="Going back to the engine before", tell=VERBATIM, readback=FILE)
	add("get_ffmpeg",
		"download FFmpeg, which the engine uses for video, from FFmpeg-Builds on GitHub, after a question",
		getFfmpeg, {"asked": asked}, changes=True, title="Looking for FFmpeg", tell=VERBATIM, readback=FILE)
	add("remove_engine",
		"remove engines VisionClaw downloaded and no longer uses, or the FFmpeg it downloaded, after a question",
		remove, {"asked": asked}, changes=True, title="Looking at what can be removed", tell=VERBATIM, readback=FILE)
