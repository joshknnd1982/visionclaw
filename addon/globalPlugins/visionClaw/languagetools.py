# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the language of a program for Goose: what builds it looked for on this computer, offered where it is missing, and
# downloaded after a question; the first files of an Android app; an NVDA add-on written by Goose and held against VisionClaw's own
# checks. What the words say, the packages and every sentence are claw/languages.py.
#
# The owner, 2026-12-22: "visionclaw code must use goose for all coding if possible ... we must make this easy for user, while minimizing
# development time overall, testing is for remote github users", and of NVDA add-ons: "yes, I want those through goose too." So nothing
# here was tried with a real download, a real Android build or a real add-on written by Goose; the tests use stand-ins.
import glob
import hashlib
import json
import os
import re
import shutil
import tempfile
import zipfile

from . import net, psrun
from .claw import busy, debuglog, fixes, goose, goosehints, host, languages, microaddons, prompts, psabilities
from .claw.llm import LLM, clip
from .claw.task import TALK
from .claw.tools import ToolError

if host.LINUX:
	from .onlinux import pyenv

ANDROID_FOLDER = "android"
INCOMING = "incoming-"
ADDON_FILE = "addon.py"
MAX_UNPACKED = 800 * 1024 * 1024


class Languages:
	"""What builds programs on this computer, for one plugin."""

	def __init__(self, plugin, environ=None):
		self.plugin, self.environ = plugin, environ if environ is not None else os.environ
		self._cl = self._wx = None
		self._python = {}
		self.install = None  # goosetools.py: (task, package, question, there)
		self.show = self._show

	def _show(self, text, title):
		import ui
		import wx
		wx.CallAfter(ui.browseableMessage, text, title)

	# --- Looking ---

	def look(self, program):
		"""A program's path: what Windows finds, else where its installer puts it."""
		if host.LINUX and program in ("python", "python3", "py"):
			return pyenv.python() or None
		path = psabilities.programPath(program)
		if host.LINUX:
			return path
		# Windows has a python.exe that only opens its Store.
		if path and not (program.startswith("py") and "WindowsApps" in path and not os.path.getsize(path)):
			return path
		for pattern in languages.places(program, self.environ):
			for folder in sorted(glob.glob(pattern), reverse=True):
				for ending in (".exe", ".cmd"):
					if os.path.isfile(os.path.join(folder, program + ending)):
						return os.path.join(folder, program + ending)
		return None

	def hasWx(self, folder):
		"""Whether the Python that runs a project has wxPython, whose windows a screen reader reads (claw/accessible.py). Asked once."""
		if self._wx is None:
			path = next((path for path in (self.look("python"), self.look("py")) if path), "")
			done = psrun.native(path, ["-c", "import importlib.util as u; print(bool(u.find_spec('wx')))"], timeout=20, cwd=folder) if path else None
			self._wx = done is not None and done.exit == 0 and "True" in str(done.out or "")
		return self._wx

	def pythonFacts(self, folder):
		"""((version, {package: version}, the old modules it lacks), the word it is started with) of the Python that runs a project, or None. Read once by a
		program of VisionClaw's own that only reads (goosehints.PYTHON_FACTS)."""
		own = next((path for path in (os.path.join(folder, place, *(("bin", "python") if host.LINUX else ("Scripts", "python.exe"))) for place in (".venv", "venv")) if os.path.isfile(path)), None)
		word = "python3" if host.LINUX else "python" if own or self.look("python") else "py"
		path = own or self.look(word)
		if not path:
			return None
		if path not in self._python:
			# Not in the project's folder: a file of the project called json.py would be taken for Python's own.
			done = psrun.native(path, ["-c", goosehints.PYTHON_FACTS], timeout=30, cwd=os.path.dirname(path))
			try:
				version, packages, gone = json.loads(str(done.out or ""))
				self._python[path] = (str(version), dict(packages), list(gone))
			except (ValueError, TypeError):
				debuglog.log("goose", f"What this Python has could not be read: {done.err}")
				return None
		return self._python[path], word

	def sdks(self):
		path = self.look("dotnet")
		if not path:
			return False
		done = psrun.native(path, ["--list-sdks"], timeout=30)
		return done.exit == 0 and bool(str(done.out or "").strip())

	def compiler(self):
		"""Microsoft's C++ compiler with the environment it needs, or None."""
		if host.LINUX:
			return None
		if self._cl is None:
			from . import nativetools  # it needs NVDA's own modules
			found, _why = nativetools._toolchain()
			self._cl = (os.path.dirname(found.cl), {"INCLUDE": ";".join(found.include), "LIB": ";".join(found.lib)}) if found is not None else ()
		return self._cl or None

	def androidFolder(self):
		return os.path.join(self.plugin.dataDir, ANDROID_FOLDER)

	def _part(self, part):
		return next(iter(glob.glob(os.path.join(self.androidFolder(), part["id"], "**", part["holds"]), recursive=True)), None)

	def android(self):
		"""(android.jar, the folder of aapt2.exe), or None."""
		jar, tool = (self._part(part) for part in languages.ANDROID_PARTS)
		return (jar, os.path.dirname(tool)) if jar and tool else None

	def kit(self, ident, name):
		return languages.kit(ident, name, self.look, self.sdks, self.compiler, self.android)

	def overview(self):
		"""Which languages can be used here, in a sentence."""
		found = []
		for ident in (languages.PYTHON, languages.NODE, languages.C, languages.CSHARP, languages.JAVA, languages.RUST, languages.GO, languages.ANDROID):
			kit = self.kit(ident, languages.NAMES[ident])
			if kit is None and ident == languages.CSHARP:
				kit = languages.windowsCsharp(self.look)
			found.append(("C and C++" if ident == languages.C else "Android apps" if ident == languages.ANDROID else languages.NAMES[ident], kit.what if kit else ""))
		return languages.overview(found)

	# --- Getting what is missing ---

	def get(self, task, key, program):
		"""One of languages.PACKAGES through winget, after its question."""
		package = languages.PACKAGES[key]
		lead = "Rust also needs Microsoft's C++ build tools to finish a program, and they are not on this computer; they are free from visualstudio.microsoft.com. " if key == languages.RUST and not self.compiler() else ""
		self.install(task, package, lead + languages.packageQuestion(package), lambda: bool(self.look(program)))

	def getAndroid(self, task):
		"""Google's two packages for building an app, after the user accepted Google's licence."""
		folder = self.androidFolder()
		while True:
			choice = self.plugin.clawAsk(languages.androidQuestion(False, folder), [languages.ACCEPT, languages.READ, languages.NO])
			if choice == 0:
				break
			if choice != 1:
				raise ToolError("You did not accept Google's licence, so nothing was downloaded.")
			try:
				text = languages.licenceText(net.fetchText(languages.ANDROID_LIST, hosts=(languages.ANDROID_HOST,)))
			except (OSError, ValueError) as e:
				raise ToolError(f"Google's licence could not be read: {e}. Nothing was downloaded.")
			if not text:
				raise ToolError("Google's list did not hold the licence, so nothing was downloaded.")
			self.show(text, "Android Software Development Kit License Agreement")
		os.makedirs(folder, exist_ok=True)
		for left in glob.glob(os.path.join(folder, INCOMING + "*")):
			shutil.rmtree(left, ignore_errors=True)
		board = getattr(self.plugin, "board", None)
		for part in languages.ANDROID_PARTS:
			if self._part(part):
				continue
			job = board.begin(busy.INSTALL.format(what=part["name"]), f"Downloading {part['name']}", cancel=task.cancel) if board is not None else None
			incoming = tempfile.mkdtemp(prefix=INCOMING, dir=folder)
			try:
				self._fetch(part, incoming, task.cancel)
			except net.Cancelled:
				task.check()
				raise ToolError("The download was stopped, and nothing of it is kept.")
			except (OSError, ValueError, zipfile.BadZipFile) as e:
				raise ToolError(f"{part['name']} could not be downloaded: {str(e).rstrip('.')}. Nothing of it is kept.")
			finally:
				shutil.rmtree(incoming, ignore_errors=True)
				if job is not None:
					board.end(job, said=False)
			if not self._part(part):
				raise ToolError(f"{part['name']} was downloaded, but {part['holds']} was not there when VisionClaw looked again.")
			task.emit(TALK, f"{part['name']} is here now.")

	def _fetch(self, part, incoming, cancel):
		path = os.path.join(incoming, part["file"])
		net.download(f"https://{languages.ANDROID_HOST}/android/repository/{part['file']}", path, size=part["size"], cancel=cancel, hosts=(languages.ANDROID_HOST,))
		digest = hashlib.sha1()
		with open(path, "rb") as f:
			for block in iter(lambda: f.read(1024 * 1024), b""):
				digest.update(block)
		if digest.hexdigest() != part["sha1"]:
			raise ValueError("the file is not the one Google's list names")
		target = os.path.join(incoming, "unpacked")
		with zipfile.ZipFile(path) as pack:
			if sum(item.file_size for item in pack.infolist()) > MAX_UNPACKED:
				raise ValueError("the file holds far more than it should")
			for item in pack.infolist():
				if os.path.isabs(item.filename) or ".." in re.split(r"[\\/]", item.filename) or ":" in item.filename:
					raise ValueError("the file holds a name that leads out of its folder")
			pack.extractall(target)
		os.replace(target, os.path.join(self.androidFolder(), part["id"]))

	# --- Before a task ---

	def ready(self, task, what, kept=None):
		"""The Kit for the language a task's words name, or the project's own (kept: [ident, name]), or None where neither is.
		What is missing is said with the ways there are, and the user chooses."""
		ident, name = languages.named(what)
		if not ident and kept:
			ident, name = str(kept[0]), str(kept[1])
		if not ident:
			return None
		for _try in range(3):
			kit = self.kit(ident, name)
			if kit is not None:
				return kit
			older = languages.windowsCsharp(self.look) if ident == languages.CSHARP else None
			python = self.kit(languages.PYTHON, languages.NAMES[languages.PYTHON])
			question, choices = languages.missing(ident, name, older is not None, python is not None)
			index = self.plugin.clawAsk(question, choices)
			chosen = choices[index] if isinstance(index, int) and 0 <= index < len(choices) else languages.STOP
			if chosen == languages.STOP:
				raise ToolError("You chose to stop, so nothing was started.")
			if chosen == languages.OLDER:
				return older
			if chosen == languages.IN_PYTHON:
				return python
			if chosen == languages.IN_SWIFT:
				return languages.Kit(ident, name, languages.IPHONE_SAYS, "")
			if chosen == languages.ANYWAY:
				return languages.Kit(ident, name, languages.untried(name), "")
			if chosen == languages.AS_PAGE:
				return languages.Kit(languages.WEB, languages.NAMES[languages.WEB], "Make it one web page, with its style and script inside the same file, that works on a phone without the internet.", "")
			if ident == languages.ANDROID:
				if not self.look("javac"):
					self.get(task, languages.JAVA, "javac")
				self.getAndroid(task)
			else:
				self.get(task, ident, languages.PROGRAMS[ident])
		raise ToolError(f"What a program in {name} needs is still not all here, so nothing was started.")

	def place(self, kit, folder):
		"""The first files of an app, written where they are not there yet; the build script always, because its places can change."""
		for name, text in kit.files.items():
			path = os.path.join(folder, name.replace("/", os.sep))
			if os.path.isfile(path) and name != languages.ANDROID_BUILD:
				continue
			os.makedirs(os.path.dirname(path), exist_ok=True)
			with open(path, "w", encoding="utf-8", newline="") as f:
				f.write(text)


def languagesFor(plugin):
	if getattr(plugin, "languages", None) is None:
		plugin.languages = Languages(plugin)
	return plugin.languages


# --- An NVDA add-on written by Goose ---

def addon(plugin, task, name, purpose, facts, notes, params, reviewer, keys, confirm, source="", said=""):
	"""An NVDA add-on's source written by Goose, or, where source is what it is now, changed as the words said ask (the owner, 2026-12-24: the same for "building something like a program, game, nvda addon"), in a project of its own and held against VisionClaw's checks after every round, or None
	where Goose is not set up here or did not get it through the checks; VisionClaw's own writer (claw/codeplan.py) then writes it."""
	bridge = getattr(plugin, "goose", None)
	if bridge is None or getattr(bridge, "handOver", None) is None or not bridge.home.ready():
		return None
	from . import goosebridge
	title = goose.projectName(f"NVDA add-on {name}") or "NVDA add-on"
	if not goosebridge.free() and not source:
		# Translators: Asked before Goose writes an NVDA add-on. {name} is the name of its folder.
		confirm(_("Have Goose write this NVDA add-on, in a new project called {name}? VisionClaw checks it afterwards, and asks you before it is turned on.").format(name=title))
	there = bridge.home.project(title) if source else None
	free, number = title, 2
	while there is None and os.path.lexists(os.path.join(bridge.root(), free)):
		free, number = f"{title} {number}", number + 1
	folder = there[0] if there is not None else bridge.make(free)[0]
	path, llm = os.path.join(folder, ADDON_FILE), LLM(plugin.runtime, task)
	if source:
		# As it runs in NVDA now, whatever is in the folder.
		with open(path, "w", encoding="utf-8", newline="\n") as f:
			f.write(source)
		before, purpose = purpose, f"{purpose.rstrip('.')}. {said}"
		was = microaddons.tidy(source, purpose, facts)
	state = {"source": None, "left": max(1, params.codeRepairs) + 1, "reviews": params.codeReviews, "doubt": ""}
	key = next(iter(fixes.freeKeys(1, keys) or ()), "")

	def again():
		"""After each round: the file read, made tidy and checked; what is wrong is Goose's next task."""
		state["source"] = None
		try:
			with open(path, encoding="utf-8-sig", errors="replace") as f:
				source = microaddons.tidy(f.read(), purpose, facts)
		except OSError:
			problems = [f"There is no file {ADDON_FILE} in this folder yet. Write it."]
		else:
			problems = microaddons.check(source) or microaddons.checkAgainst(source, purpose, facts)
			if not problems and said and source == was:
				problems = [f"Nothing in the file was changed yet. It is to be changed so: {said}"]
			if not problems:
				state["source"], state["doubt"] = source, ""
				if state["reviews"] > 0:
					state["reviews"] -= 1
					state["doubt"] = microaddons.review(llm, task, purpose, source, params, reviewer)
					problems = [state["doubt"]] if state["doubt"] else []
			with open(path, "w", encoding="utf-8", newline="\n") as f:
				f.write(source)
		state["left"] -= 1
		if not problems or state["left"] <= 0:
			return ""
		return languages.addonAgain(ADDON_FILE, problems)

	try:
		bridge.handOver(task, folder, languages.addonChange(ADDON_FILE, before, said, microaddons.rules(), clip(facts, 900), clip(notes, 1600), prompts.addonSays(purpose)) if said else languages.addonTask(ADDON_FILE, purpose, microaddons.rules(), clip(facts, 900), clip(notes, 1600), key, prompts.addonSays(purpose)), purpose, again=again)
	except ToolError as e:
		debuglog.log("goose", f"The add-on was not written by Goose: {e}")
	task.check()
	if state["source"] is None:
		task.emit(TALK, "Goose did not get the add-on through VisionClaw's checks, so VisionClaw's own writer writes it now.")
		return None
	task.codeDoubt = state["doubt"]
	return state["source"]
