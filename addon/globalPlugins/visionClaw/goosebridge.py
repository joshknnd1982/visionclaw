# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the bridge to Goose on NVDA's side (docs/PLAN-goose.md, B1 to B3 and B5): VisionClaw's own model offered to
# Goose on an address of this computer (claw/modelrelay.py), VisionClaw's tools that look or speak offered to it for one
# task (claw/mcpserve.py), and one task run from start to end (claw/goosetask.py) with a restore point before it.
#
# Goose is a program of its own, outside NVDA, started as a child that always ends. Nothing of it runs inside NVDA. What
# comes from it, an answer, a tool call, a question, is a model's text: it is said or judged, never followed.

import os
import sys
import threading
import time

import config

from . import asktools, computertools, languagetools, learnedtools, net, nvdatools, powershelltools, psrun, tooltools
from .claw import accessible, cmdline, debuglog, finder, gitjobs, goose, goosehints, goosehome, gooserun, goosetask, host, learnrules, llm, mcpserve, modelrelay, policy, prompts, pscheck, psflow, reading, scrub
from .claw import attached as attachedFiles
from .claw.catalog import CODER, GEMMA, VISION, displayName
from .claw.task import DETAIL, TALK, THINK
from .claw.tools import ToolError

if host.LINUX:
	from .onlinux import pyenv

FOLDER = "goose"
# The folder for new projects, in the user's Documents.
PROJECTS = "Projects"
# tell_user: how long it may be, and how soon after the one before it is spoken again.
TELL_CHARS, TELL_SECONDS = 400, 5.0
# How long Goose waits for one look of VisionClaw's.
LOOK_CHARS = 6000


def _conf(name, usual):
	try:
		return config.conf["visionClaw"][name]
	except Exception:
		return usual


def shell():
	if host.LINUX:
		return goose.BASH
	found = str(_conf("gooseShell", goose.POWERSHELL))
	return found if found in goose.SHELLS else goose.POWERSHELL


def everyChange():
	return str(_conf("gooseAsk", "task")) == "every"


def free():
	"""Whether the user lets Goose run its commands by itself after the one yes for the task."""
	return str(_conf("gooseAsk", "task")) == "free"


def surroundings():
	"""What Goose's commands find: on Linux the Python that has windows and the libraries VisionClaw installed is the first there."""
	found = psrun.childEnvironment()
	if host.LINUX:
		found["PATH"] = os.pathsep.join([*pyenv.folders(), found.get("PATH", "")])
	return found


def tests():
	"""Whether new and changed programs are tested before the user gets them."""
	return bool(_conf("gooseTests", True))


def offer():
	found = str(_conf("gooseOffer", goose.ASK_ME))
	return found if found in goose.OFFERS else goose.ASK_ME


class Bridge:
	def __init__(self, plugin):
		self.plugin = plugin
		self.home = goosehome.Home(
			os.path.join(plugin.dataDir, FOLDER), psrun.native, lambda: tooltools.toolsFor(plugin).winget(), psrun.childEnvironment())
		self._relay = None
		self._lock = threading.Lock()
		# The tool Goose's model has to use in its next question, or "" (goose.onlyTool), and the one file that is about, or "".
		self.mustUse = self.mustPath = ""
		# Whether a round is about one short file its model was handed: once it was held to writing it, it thinks no more before it answers.
		self.brief = False
		# The project Goose works in, and what its model was told of files that are not there: {the result: the sentence} (goose.filesHere).
		self._folder, self._lost = "", {}
		# {a step's own name: why VisionClaw's own rules refused it}, kept while NVDA runs: a session of Goose's goes on over several rounds, and a result is to be told the same each time.
		self._whys = {}
		self.fetch = net.download
		# The list of releases of one page on GitHub, read as text when the user asks for a newer Goose (goosetools.update).
		self.read = net.fetchText

	def lost(self, ident):
		"""What Goose's model is told after a result that says a file is not there: the files that are, with the text of the only short one the first time. The same result always gets the same
		sentence, so that what the engine has read already stays the same."""
		if ident not in self._lost:
			texts = self.sources(self._folder)[0] if self._folder else {}
			self._lost[ident] = goose.filesHere(texts, whole=not self._lost)
			debuglog.log("goose", "Goose's model named a file that is not there, and is told which files are.")
		return self._lost[ident]

	def close(self):
		with self._lock:
			relay, self._relay = self._relay, None
		if relay is not None:
			relay.close()

	def refresh(self):
		"""Tell the plain code that reads the user's words whether Goose is set up (goose.setState)."""
		projects = [(facts.get("name") or os.path.basename(folder), facts) for folder, facts in self.home.projects()]
		goose.setState(self.home.ready(), offer(), [name for name, _facts in projects], can=self.can())
		# What the user has that a request can mean without its name: programs, add-ons and commands (claw/finder.py).
		there = [
			finder.Thing(name, finder.PROGRAM, [str(item.get("what") or "") for item in facts.get("done") or () if isinstance(item, dict)][:3] + [str((facts.get("last") or {}).get("what") or "")], facts.get("about") or "")
			for name, facts in projects if name != cmdline.PLACE and not name.startswith("NVDA add-on ")]
		try:
			there += [finder.Thing(meta["name"], finder.ADDON, [meta.get("purpose") or ""]) for meta in (self.plugin.helpers.store.list() if hasattr(self.plugin, "helpers") else ())]
		except Exception as e:
			debuglog.log("goose", f"The add-ons VisionClaw made could not be listed: {e}")
		finder.setThings(there + [finder.Thing(item["what"], finder.COMMAND, [item["what"]], " ".join(item.get("ran") or ()), item) for item in self.home.commands()])

	def can(self):
		"""Whether Goose runs on this computer at all: it is made for x64 processors."""
		if host.LINUX:
			return True
		return "arm" not in (os.environ.get("PROCESSOR_ARCHITEW6432") or os.environ.get("PROCESSOR_ARCHITECTURE") or "").lower()

	def link(self, path, target):
		"""Goose's entry in the user's Start menu, as Goose's own installer makes it; target "": it is taken away."""
		if host.LINUX:
			return  # its package brings the entry
		if not target:
			if os.path.isfile(path):
				os.remove(path)
			return
		import comtypes
		import comtypes.client
		try:
			comtypes.CoInitialize()  # this runs in the request's own thread
		except OSError:
			pass
		made = comtypes.client.CreateObject("WScript.Shell").CreateShortcut(path)
		made.TargetPath, made.WorkingDirectory, made.Description = target, os.path.dirname(target), "Goose, an AI agent that writes programs"
		made.Save()
		if not os.path.isfile(path):
			raise OSError("the entry is not there")

	# --- The model ---

	def role(self, coding=True):
		"""Which of the user's models Goose is given: the one that writes code, unless that is a small one and the other
		is not. Goose's work is one long job with many tools, where a small model loses its way. coding: the coding model the user
		chose is used also where VisionClaw picks the models; False for a question only answered in words."""
		runtime = self.plugin.runtime
		if coding:
			self.plugin.useOwnCoder()
		coder, vision = runtime.entry(CODER), runtime.entry(VISION)
		if coder is None or (vision is not None and coder.get("small") and not vision.get("small")):
			return VISION
		return CODER

	def model(self):
		entry = self.plugin.runtime.entry(self.role())
		if entry is None or not self.plugin.runtime.hasModel(self.role()):
			raise ToolError("VisionClaw has no model on this computer yet, and Goose needs one. Press NVDA+Alt+M to choose one.")
		return entry

	def holds(self):
		"""Whether the model that does Goose's work is held to writing a new program from its first step on (goose.holds)."""
		return goose.holds(self.model().get("id"), self.home.data().get("talked"))

	def context(self):
		return int(self.plugin.runtime.contextCeiling(self.role()) or 0) or 16384

	def _change(self, body):
		"""What plain code adds to a question of Goose's before the model gets it."""
		try:
			entry = self.model()
		except ToolError:
			entry = {}
		# Only a model that can think for itself is given room for it; for Gemma 4 the user's own setting says how much.
		room = 0 if self.brief and not self.mustUse else llm.ownThinking(entry, str(_conf("reasoning", policy.AUTO)), str(_conf("gemmaThinking", llm.GEMMA_FOLLOW)))
		made = goose.question(body, bool(room), room, self.lost if self._folder else None, self._whys)
		if self.mustUse and body.get("tools"):
			made, self.mustUse, self.mustPath, room = goose.onlyTool(
				made, self.mustUse, self.mustPath, llm.NO_FORM_THINKING if entry.get("family") == GEMMA else None), "", "", 0
		return goose.longest(made, room, self.context())

	def asker(self, task):
		"""ask(system, user, schema, room): one small form put to the model that does Goose's work. The model is started with the room Goose needs, so that it is not started twice."""
		role, runtime = self.role(), self.plugin.runtime
		def ask(system, user, schema, room):
			with runtime.serving(role, self.context(), getattr(task, "cancel", None)):
				pass
			return llm.LLM(runtime, task).json(role, prompts.IDENTITY + " " + system, user, schema, room)
		return ask

	def relay(self):
		"""The address of VisionClaw's model for Goose, opened where it is not. The port stays the same as long as it is
		free, so that Goose finds the model also when it is started from the Start menu."""
		with self._lock:
			if self._relay is None:
				use = lambda cancel: self.plugin.runtime.serving(self.role(), self.context(), cancel)
				port = int(self.home.data().get("port") or 0)
				try:
					self._relay = modelrelay.Relay(use, self.home.key(), port, change=self._change)
				except OSError:
					self._relay = modelrelay.Relay(use, self.home.key(), 0, change=self._change)
			return self._relay

	def expect(self):
		"""What is likely with this model, in a sentence: measured, or said to be not measured."""
		entry = self.model()
		if entry.get("small"):
			return "This is a small model: Goose's work is long, and it may lose its way in it."
		return ""

	# --- Goose as a child ---

	def environment(self):
		chosen = shell()
		if host.LINUX:
			chosen = host.program("bash") or goose.BASH
		elif chosen == goose.BASH:
			git = gitjobs.find()
			bash = os.path.join(os.path.dirname(os.path.dirname(git)), "bin", "bash.exe") if git else ""
			if not os.path.isfile(bash):
				raise ToolError("Git Bash, which you chose as Goose's shell, is not on this computer. Choose PowerShell in VisionClaw's settings.")
			chosen = bash
		return goose.environment(surroundings(), goosehome.MODEL, chosen)

	def checker(self, folder, cancel=None):
		"""A command read by PowerShell's own parser, as it stands in the project folder, or None."""
		if host.LINUX:
			return lambda command: None  # nothing reads a bash command there, so every one is asked about, word for word
		where = powershelltools.whereNow(self.plugin)
		where = pscheck.Where(
			cwd=folder, home=where.home, own=list(where.own) + [folder], work=where.work, data=where.data, addon=where.addon,
			nvda=where.nvda, env=where.env)

		def check(command):
			try:
				return pscheck.check(command, psrun.program, where, cancel=cancel)[1]
			except pscheck.CheckFailed as e:
				debuglog.log("goose", f"The command could not be checked: {e}")
				return None

		return check

	def work(self, task, folder, what, ask, say, session="", tools=True, everyChange=False, doing=None, free=False, enough=None, kit=None, places=None):
		"""One task of Goose in a folder. kit: what builds the language of the program (claw/languages.py). places: the places the model made up in this task (claw/madeup.py). Returns goosetask.Outcome."""
		self.home.point(self.relay().port, self.context())
		self._folder, self._lost = folder, {}
		env = self.environment()
		if kit is not None:
			env.update(kit.env)
			env["PATH"] = os.pathsep.join([*kit.path, env.get("PATH") or env.pop("Path", "")])
		env.update(goosehints.environment(folder))
		server = mcpserve.Server(self.tools(task)) if tools else None

		def wrote(given):
			if goose.mend(folder, given):
				task.emit(DETAIL, "VisionClaw put line breaks right that the model had written wrongly into " + str(given.get("path")) + ".")

		try:
			run = goosetask.Run(
				folder, lambda: psrun.Talking(goose.program(), ["acp"], cwd=folder, env=env), ask, say=say,
				think=lambda text: task.emit(THINK, text), heard=lambda text: task.emit(DETAIL, "Goose's model wrote: " + text),
				check=self.checker(folder, task.cancel), psShell=shell() == goose.POWERSHELL,
				looksToo=powershelltools.mode() == psflow.CHANGES, everyChange=everyChange, doing=doing, free=free,
				note=lambda text: task.emit(DETAIL, text), enough=enough, wrote=wrote, whys=self._whys)
			# The model is watched while it writes: an answer that does not get anywhere ends the round, and a status update tells how much is written.
			relay = self.relay()
			relay.stuck, relay.writes = run.stuck, None if doing is None else lambda characters: doing(goose.writing(characters))
			relay.calls = places.calls if places is not None else None
			return run.go(what, task.cancel, goose.sessionMeta(server.mcpServer() if server else None, what), session)
		finally:
			self.relay().stuck = self.relay().writes = self.relay().calls = None
			self._folder = ""
			if server is not None:
				server.close()

	# --- What Goose's model knows before it begins (claw/goosehints.py) ---

	def sources(self, folder):
		"""A project's source files as {name: text}, the last changed first, without VisionClaw's own part; and the names of that part."""
		paths = gooserun.sourcesOf(folder)
		mine = [os.path.relpath(path, folder) for path in paths if gooserun.ours(path)]
		own = sorted((path for path in paths if not gooserun.ours(path)), key=lambda path: os.path.getmtime(path), reverse=True)
		return {os.path.relpath(path, folder): accessible.read(path) for path in own}, mine

	def prepare(self, folder, words, ident="", coding=True, packages=True, fresh=True, console=False, linux=""):
		"""Write a project's .goosehints and the notes that fit a task, before Goose begins. words: the task as the user said it. ident: its language, or "". coding: a program is written
		or changed. packages: what this computer's Python has is told, where it may matter. Returns the names of the notes given; [] where they could not be written: Goose works without them too."""
		facts = self.home.data()["projects"].get(folder) or {}
		try:
			git = self.git()
			if git is not None and git.isProject(folder):
				# First of all: they are no part of what is kept, put back or published.
				git.leaveOut(folder, list(goosehints.leftOut(folder)) + list(attachedFiles.LEFT_OUT))
			texts, mine = self.sources(folder)
			tongues = languagetools.languagesFor(self.plugin)
			python = packages and ident in ("", goosehints.L.PYTHON) and tongues.pythonFacts(folder) or None
			if host.LINUX:
				from .onlinux import facts as systemFacts
				system = systemFacts.system()
			else:
				build = sys.getwindowsversion().build
				system = "Windows 11" if build >= 22000 else "Windows 10" if build >= 10240 else "Windows"
			notes = goosehints.notes(
				words, ident, texts, mine, python, system, self.home.data().get("mistakes"), facts.get("done") or (),
				powershell=shell() == goose.POWERSHELL, console=console, linux=linux, fresh=fresh, coding=coding,
				there=lambda name: os.path.exists(os.path.join(folder, name)), attached=attachedFiles.note(folder))
			try:
				rate = self.plugin.runtime.readingRate(self.role())
			except Exception:
				rate = None
			given = goosehints.write(folder, str(facts.get("name") or os.path.basename(folder)), notes, reading.gooseNotes(self.context(), rate))
			if given is None:
				debuglog.log("goose", f"The hints in {folder} were read again and do not hold what VisionClaw wrote.")
				return []
			debuglog.log("goose", f"Hints for Goose: {', '.join(given[0])}" + (f"; only named: {', '.join(given[1])}" if given[1] else ""))
			return list(given[0])
		except Exception as e:
			# They help and are not needed: whatever goes wrong with them never ends a task.
			debuglog.error("goose", "The hints for Goose could not be written", e)
			return []

	def remembers(self, task):
		"""Whether what was done in a project may be kept for the next task there: not for a request of the chat, and not where the user turned learning by itself off."""
		if debuglog.isQuiet():
			return False
		may = getattr(getattr(self.plugin, "orchestrator", None), "_mayLearn", None)
		return may is None or bool(may(task))

	# --- VisionClaw's tools for Goose: they look or speak, and change nothing ---

	def tools(self, task):
		text = {"type": "string"}
		plugin, spoken = self.plugin, [0.0]

		def private():
			"""Why nothing of the screen is given where the user is, or ""."""
			try:
				never = getattr(getattr(plugin, "curator", None), "never", None)
				return learnrules.privateReason(nvdatools.onMain(learnedtools.placeNow, plugin), never) or ""
			except Exception:
				return "a place that could not be read"

		def open_():
			reason = private()
			if reason:
				raise mcpserve.ToolProblem("The user is in a private place now, so nothing of the screen is told. Go on without it.")

		def tell(form):
			said = " ".join(form["text"].split())
			if time.monotonic() - spoken[0] < TELL_SECONDS:
				raise mcpserve.ToolProblem("The user was told something a moment ago. Say more only when it matters.")
			spoken[0] = time.monotonic()
			task.emit(TALK, "Goose's model says: " + said)
			return "The user heard it."

		def ask(form):
			choices = form.get("choices") or []
			question = "Goose's model asks: " + " ".join(form["question"].split())
			if len(choices) >= 2:
				index = plugin.clawAsk(question, choices + ["None of these"])
				if index is None or not 0 <= index < len(choices):
					return "The user chose none of these."
				return "The user chose: " + choices[index]
			answer = plugin.clawAskText(question)
			return "The user gave no answer." if not str(answer or "").strip() else "The user answered: " + str(answer).strip()

		def where(form):
			open_()
			now = nvdatools.onMain(asktools.programNow)
			return " ".join(part for part in (
				f"Program: {now.get('app') or 'unknown'}.", nvdatools.onMain(plugin.clawScreen.situation)) if part)[:LOOK_CHARS]

		def look(name, form):
			open_()
			tool = plugin.orchestrator.registry.get(name)
			try:
				return scrub.clean(str(tool.fn(task, **form)))[:LOOK_CHARS]
			except ToolError as e:
				raise mcpserve.ToolProblem(str(e))

		# These run in the server's own threads: what is quiet for a chat stays quiet there (debuglog.carried).
		tell, ask, where, look = (debuglog.carried(work) for work in (tell, ask, where, look))
		return (
			mcpserve.Tool(
				"tell_user", "Say one or two short plain sentences to the user, who is blind and hears them. Use it rarely.",
				{"text": dict(text, maxLength=TELL_CHARS)}, tell, ("text",)),
			mcpserve.Tool(
				"ask_user", "Ask the user one short question, with a few answers to choose from where that is possible.",
				{"question": dict(text, maxLength=500), "choices": {"type": "array", "items": text, "maxItems": 6}}, ask, ("question",)),
			mcpserve.Tool(
				"where_is_user", "Say which program and window the user is in now and which control has the focus.", {}, where),
			mcpserve.Tool(
				"check_accessibility",
				"Check the window or web page in front with a screen reader's facts: controls without a name, controls the keyboard "
				"cannot reach, missing states. Open the window or page you built first.", {},
				lambda form: look("check_access", {"target": "auto", "depth": "quick"})),
			mcpserve.Tool(
				"look_at_screen", "Ask one question about how the window in front looks. The answer is read from a picture.",
				{"question": dict(text, maxLength=300)}, lambda form: look("look", {"target": "window", "question": form["question"]}), ("question",)),
			mcpserve.Tool(
				"nvda_lookup", "Look something up in the help of the NVDA screen reader and its developer guide.",
				{"question": dict(text, maxLength=300)}, lambda form: look("look_up", {"question": form["question"]}), ("question",)),
			mcpserve.Tool(
				"what_takes_space",
				"Measure the user's drive and say what takes the room on it, what is safe to delete and the largest folders. It reads "
				"only. Say what it found to the user; never delete anything of theirs.", {},
				lambda form: look("disk_space", {"asked": "what is taking up the room on my drive"})),
		)

	# --- Projects ---

	def git(self):
		"""Git's jobs, or None where it is not on this computer."""
		path = gitjobs.find()
		return gitjobs.Git(path, psrun.native) if path else None

	def root(self):
		"""Where new projects are made: the folder Projects in the user's Documents."""
		documents = computertools.userFolders().get("documents") or os.path.join(os.path.expanduser("~"), "Documents")
		return os.path.join(documents, PROJECTS)

	def cloud(self, folder=""):
		"""goose.IN_ONEDRIVE where a folder, or a new project, lies in the user's OneDrive, else ""."""
		return goose.IN_ONEDRIVE if self.home.inOneDrive(folder or os.path.join(self.root(), "new")) else ""

	def make(self, name, asked=""):
		"""Make a new project folder with its AGENTS.md, and git's record where git is here. Returns (folder, sentence)."""
		folder = os.path.join(self.root(), name)
		if os.path.lexists(folder):
			raise ToolError(f"There is something called {name} in {self.root()} already. Say another name for the project.")
		os.makedirs(folder)
		path = os.path.join(folder, goose.AGENTS)
		with open(path, "x", encoding="utf-8", newline="\n") as f:
			f.write(goose.agentsText(name, asked, shell()))
		if not os.path.isfile(path):
			raise ToolError(f"The folder {folder} was made, but it was read again and its file {goose.AGENTS} is not there.")
		git, said = self.git(), ""
		if git is not None:
			try:
				git.init(folder)
			except gitjobs.GitError as e:
				said = f" There is no way back in it yet: {e}"
		self.home.began(folder, name=name, points=git is not None and not said)
		return folder, f"The project {name} is made, in {folder}.{said}"

	def modelName(self):
		# One file does both jobs for many models; what this entry is used for is no part of the model's name.
		return displayName(self.model()).split(", used for")[0]

	def slow(self):
		"""A sentence where the model is slow on this computer, from what fitcheck knows, or ""."""
		try:
			# Seconds for 1000 characters; Goose's first question alone holds about 8000 (measured on 2026-12-21).
			rate = self.plugin.runtime.readingRate(self.role())
			if rate and rate > 2.5:
				return "The model reads slowly on this computer, so a task can take many minutes."
		except Exception:
			pass
		return ""


def bridgeFor(plugin):
	if getattr(plugin, "goose", None) is None:
		plugin.goose = Bridge(plugin)
	return plugin.goose


def startUp(plugin):
	"""When VisionClaw starts: what is kept about Goose is read. Goose is not started. Where the user had Goose set up, the
	address its settings name is opened again, so that Goose opened from the Start menu finds the model; the model itself
	is loaded only when Goose asks it something."""
	bridge = bridgeFor(plugin)
	bridge.refresh()
	if bridge.home.ready():
		def work():
			try:
				bridge.home.point(bridge.relay().port, bridge.context())
			except Exception as e:
				debuglog.error("goose", "The address of the model for Goose could not be opened", e)
		threading.Thread(target=work, name="visionClaw-goose", daemon=True).start()
