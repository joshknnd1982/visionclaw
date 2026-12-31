# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - Goose as the user meets it (docs/PLAN-goose.md): installed, set up, tested and removed after a question; a
# coding project made; a task handed over after one yes and followed to its end; what it changed said, put back, kept and
# published. The owner's answers of 2026-12-21 are in the plan's part of that name.
#
#   goose_setup    install Goose through winget where it is not here, Git too where it is missing, point Goose at
#                  VisionClaw's own model, and try it with one small job before it is called ready
#   goose_info     whether Goose is here, how it is set, which projects there are; only looks
#   goose_update   the version VisionClaw was tried with, where an older one is here
#   goose_remove   take what VisionClaw set out of Goose's settings, and uninstall it
#   goose_open     open Goose's own window
#   goose_project  make a new coding project
#   goose_task     hand a task to Goose
#   goose_run      the finished program of a project run after a question, and what it says (claw/gooserun.py)
#   goose_changes  what changed in the project since the restore point; only looks
#   goose_undo     put the project folder back, or bring back what was undone
#   goose_keep     keep the work under a name
#   goose_publish  put a project on the user's own GitHub
#   goose_hints    read out what Goose is always to know, in a project or in every one (claw/goosehints.py); only looks
#   goose_hint     keep one more such hint, take one out again, or open them
#
# What the words ask is plain code's (claw/goose.py, wish), and only the user's own message starts anything.

import json
import os
import re
import shutil
import subprocess
import threading
import time

from . import builder as buildertools
from . import programtests, prover
from . import computertools, goosebridge, languagetools, librarytools, powershelltools, psrun
from .claw import attached as attachedFiles
from .claw import readerscripts
from .claw import accessible, building, busy, changes, chatsend, cmdline, codeplan, debuglog, finder, gitjobs, goose, goosefork, goosehints, goosehome, gooserun, goosetask, host, languages, libraries, madeup, namedpath, psabilities, purpose, proving, pykeys, readback, scrub, trystart, uninstall
from .claw.task import DETAIL, TALK
from .claw.tools import FILE, STATE, VERBATIM, WORDS, Result, ToolError, notChosen

if host.LINUX:
	from . import tooltools
	from .onlinux import goosehere, nixtools, pyenv, terminal

CHANGE = "goose:"
HINT = "hint:"  # behind it: a hint of the user's for Goose, by its file
TEST_WORD = "ready"
TEST = f"Write a file called ready.txt that holds only the word {TEST_WORD}. Then stop."
GH_SECONDS = 180
CREATE_NEW_CONSOLE = 0x00000010
# How long a program with a window of its own is watched for an error right after its start.
START_SECONDS = 6
# How often Goose is asked to correct what stands in a screen reader's way, after a task.
ACCESS_ROUNDS = 2
# How often Goose is asked to correct what keeps its program from being built into a finished one.
BUILD_ROUNDS = 2
# How often a model that only talked about the program is asked again to write it.
WRITE_ROUNDS = 2
# How long a window that came up is given before its controls are read.
SETTLE_SECONDS = 1.0
# How many projects a question offers.
OFFERED = 6
# How many source files beside a named one are taken along when it is compiled.
MAX_BESIDE = 30


def _words(task, asked):
	return str(asked or getattr(task, "request", "") or "")


def _wish(task, asked, job):
	"""What the words ask of Goose for this job: from the step's own words, else from the request."""
	for words in (asked, getattr(task, "request", "")):
		found = goose.wish(words or "") or goose.unnamed(words or "")
		if found and found["job"] == job:
			return found
	if job == goose.TASK and goose.plain(asked):
		# The user's model said that a program is wanted (claw/intent.py): the words themselves are the task, and it is asked about.
		return {"job": job, "what": goose.plain(asked), "project": goose.projectIn(goose.plain(asked)), "unnamed": True, "unsure": True}
	return {}


def _delete(path):
	try:
		os.remove(path)
	except OSError as e:
		debuglog.log("goose", f"{path} could not be deleted: {e}")


def _job(plugin, task, doing, activity, work):
	board = getattr(plugin, "board", None)
	job = board.begin(doing, activity, cancel=getattr(task, "cancel", None)) if board is not None else None
	try:
		return work(job)
	finally:
		if job is not None:
			board.end(job, said=False)


def pythonFor(folder):
	"""The Python that runs a project's programs: the project's own, else the one Windows finds, seen to be one; "" for none."""
	for path in (os.path.join(folder, ".venv", "bin", "python"), os.path.join(folder, "venv", "bin", "python"), pyenv.python()) if host.LINUX else (os.path.join(folder, ".venv", "Scripts", "python.exe"), os.path.join(folder, "venv", "Scripts", "python.exe"),
			psabilities.programPath("python"), psabilities.programPath("py")):
		# Windows has a python.exe of its own that only opens its Store: it does not say a version.
		if path and os.path.isfile(path):
			said = psrun.native(path, ["--version"], timeout=20)
			if said.exit == 0 and (said.out + said.err).strip().startswith("Python"):
				return path
	return ""


def register(add, plugin, text, onMain, confirm, mustAgree):
	bridge = goosebridge.bridgeFor(plugin)
	home = bridge.home
	asked = text("what the user asked for, in their own words", maxLength=2000, auto=True)
	plugin.undoers[CHANGE] = lambda plugin_, change, confirm_: undoChange(change)

	def needGoose(task):
		"""Goose for what the user asked: looked for each time, by having it say its version, because a file of its name alone says nothing. Where it is missing, does not start or is not set up, that is
		offered at once, with the whole question of "set up Goose" (the owner, 2026-12-22: "Yes, offer it then", and 2026-12-24: "visionclaw plus goose must always check to see if goose is really
		installed. if so, user request continues. if not, visionclaw sets up goose for user from my github fork"), and after a yes the request goes on."""
		works = home.works(task.cancel)
		task.check()
		if not works or not home.ready():
			task.emit(TALK, makeReady(task, (
				"What you asked for needs Goose." if works else "Goose is on this computer but does not start, and what you asked for needs it." if home.present() else
				"Goose is not on this computer, and what you asked for needs it.") + " With a yes, VisionClaw goes on with what you asked once Goose is ready. "))

	def needGit():
		git = bridge.git()
		if git is None:
			if host.LINUX:
				raise ToolError("Git is not on this computer, and it is what keeps the state of a project. Say: install git.")
			raise ToolError("Git is not on this computer, and it is what keeps the state of a project. Say: set up Goose, and VisionClaw offers to install it.")
		return git

	def wished(task, asked, job):
		"""What the words ask (_wish). Where they fit several of the user's projects equally well, the user says which one, once for a request."""
		found = _wish(task, asked, job)
		names = list(found.get("among") or ())
		if not names:
			return found
		if getattr(task, "whichProject", None) not in names:
			index = plugin.clawAsk("Which of your projects do you mean?", names[:OFFERED] + ["Stop"])
			if index is None or not 0 <= index < len(names[:OFFERED]):
				raise ToolError("You chose none, so nothing was done.")
			task.whichProject = names[index]
		return dict(found, project=task.whichProject, among=())

	def coding():
		"""The coding projects, the last used first. The folder that commands run in is none: it is taken only by its name."""
		return [item for item in home.projects() if (item[1].get("name") or os.path.basename(item[0])) != cmdline.PLACE]

	def pick(name="", asking="Which project?", newName=""):
		"""A project: the one named, the only one, or the one the user chooses. (folder, facts), or None for a new one."""
		if name:
			found = home.project(name)
			if found is None:
				# Not a project's name: it may still say which one is meant ("in my walking project").
				near = finder.find(f"my {name} program", (finder.PROGRAM,))
				if near is not None:
					names = [thing.name for thing in near.things]
					index = 0 if len(names) == 1 and asking.startswith("Which project's program") else plugin.clawAsk(f"There is no coding project called {name}. Which one do you mean?", names[:OFFERED] + ["Stop"])
					if index is None or not 0 <= index < len(names[:OFFERED]):
						raise ToolError("You chose none, so nothing was done.")
					found = home.project(names[index])
			if found is None:
				known = [facts.get("name") or os.path.basename(folder) for folder, facts in home.projects()]
				raise ToolError(f"There is no coding project called {name}." + (f" There are: {', '.join(known)}." if known else " Say: start a coding project called, and its name."))
			return found
		found = coding()
		if not found:
			if newName:
				return None
			raise ToolError("There is no coding project yet. Say: start a coding project called, and its name.")
		if len(found) == 1 and not newName:
			return found[0]
		names = [facts.get("name") or os.path.basename(folder) for folder, facts in found[:OFFERED]]
		choices = names + ([f"A new project called {newName}"] if newName else []) + ["Stop"]
		index = plugin.clawAsk(asking, choices)
		if index is None or not 0 <= index < len(choices) - 1:
			raise ToolError("You chose none, so nothing was done.")
		return found[index] if index < len(names) else None

	# --- Installing and setting up ---

	def install(task, package, question, there):
		if host.LINUX:
			why = question if package["id"] == goose.GOOSE else {goose.GIT: goose.GIT_WHY, goose.GH: goose.GH_WHY}.get(package["id"], "")
			said = nixtools.bring(plugin, task, package, why, lambda what, work: _job(plugin, task, busy.INSTALL.format(what=what), "Waiting for Nix to download and install it; that can take a few minutes", lambda _job_: work()))
			if not there():
				raise ToolError(f"{said} But VisionClaw does not find it on this computer.")
			task.emit(TALK, said)
			return
		mustAgree(question)
		worked, said = _job(
			plugin, task, busy.INSTALL.format(what=package["name"]), "Waiting for winget to download and install it; that can take a few minutes",
			lambda _job_: home.install(package, there, task.cancel))
		if not worked:
			raise ToolError(said)
		task.emit(TALK, said)

	tongues = languagetools.languagesFor(plugin)
	tongues.install = install
	make = bridge.builder = buildertools.Builder(tongues, mustAgree, lambda: os.path.join(plugin.dataDir, "work"))

	def pythonChanged():
		# A library was installed or removed: what is remembered about this computer's Python is read again.
		tongues._wx = None
		tongues._python.clear()
	make.libraries = (pyenv if host.LINUX else librarytools).Libraries(plugin, onInstalled=pythonChanged)

	def usersOf(items):
		"""The user's own programs whose source imports one of these libraries, for the question before they go."""
		found = []
		for folder, _facts in home.projects():
			sources = [path for path in gooserun.sourcesOf(folder) if os.path.splitext(path)[1].lower() in gooserun.PYTHON and not gooserun.ours(path)]
			used = libraries.usedBy({os.path.relpath(path, folder): accessible.read(path) for path in sources}, items) if sources else []
			if used:
				found.append((nameOf(folder), used, not host.LINUX and bool(building.finished(folder, nameOf(folder), languages.PYTHON))))
		return found
	make.libraries.programs = usersOf
	make.clean()
	prover.clean(os.path.join(plugin.dataDir, "work"))

	# --- The finished program ---

	def kitFor(task, what, existing, target):
		"""(what builds the language of a task, the Windows it reaches back to), for the words and what the project is written in."""
		if target not in building.OLD:
			return tongues.ready(task, what, existing), target
		ident, name = languages.named(what)
		if not ident and existing:
			ident, name = existing
		if ident in (languages.WEB, languages.ANDROID, languages.SHELL, languages.IOS):
			return tongues.ready(task, what, existing), ""
		if ident and ident != languages.CSHARP:
			tools = make.tools(ident)[0].get("target", "")
			if building.reaches(ident, target, tools):
				return tongues.ready(task, what, existing), target
			question, choices = building.tooOld(name, ident, target, tools)
			index = plugin.clawAsk(question, choices)
			if index == 1:
				return tongues.ready(task, what, existing), ""
			if index != 0:
				raise ToolError("You chose to stop, so nothing was started.")
		kit = make.oldKit(target)
		if kit is None:
			raise ToolError(f"A program that runs on {building.WINDOWS[target][1]} needs the C# compiler that comes with Windows, and it is not on this computer. Nothing was started.")
		return kit, target

	def learned(folder, said, task):
		"""What an error says about a library or this computer is kept, so that the next program is written without it (claw/goosehints.py). Never what is the project's own."""
		if bridge.remembers(task) and goosehints.mistakes(said):
			home.mistakes(goosehints.mistakes(said, goosehints.ownNames(bridge.sources(folder)[0])))

	def rightName(folder):
		"""The file of a program that nobody would take for one gets its right name, also in what is kept of the project. (the old name, the new one), or None."""
		named = gooserun.rename(folder)
		if named:
			home.renamed(folder, *named)
		return named

	class Finish:
		"""The finished program of one task in a project: built once Goose's source is ready, given back to Goose where that fails, and what
		is said about it."""

		def __init__(self, folder, kit, target="", installer=False, since=0.0, wanted=False, console=False, linux=""):
			self.folder, self.kit, self.target, self.installer, self.since, self.wanted, self.console, self.linux = folder, kit, target, installer, since, wanted, console, linux
			self.path = self.whole = self.why = self.setup = self.noSetup = ""
			self.left, self.own, self.given = BUILD_ROUNDS, False, False
			self.tests = None  # programtests.Tests, where this task's program is tested

		def proved(self, task, say):
			"""The program tested as a person works it (programtests.py). Returns what Goose is asked next, or ""."""
			if self.tests is None or not gooserun.sourcesOf(self.folder):
				return ""
			ident = self.language()[0]
			return self.tests.round(ident, nameOf(self.folder), programtests.finishedOf(self.folder, ident, self.path), say, task.cancel)

		def language(self):
			kept = [self.kit.ident, self.kit.name] if self.kit is not None else languages.ofFiles(gooserun.sourcesOf(self.folder))
			return kept or ("", "")

		def build(self, task, say):
			"""Built now. Returns what Goose is asked where its source kept it from being built, else ""."""
			named = rightName(self.folder)
			if named:
				say(f"The program was in a file called {named[0]}. VisionClaw named it {named[1]}.")
			ident, name = self.language()
			self.path = self.why = ""
			if not ident or ident in (languages.WEB, languages.SHELL, languages.IOS):
				return self.proved(task, say) if ident == languages.WEB and building.newest(self.folder) >= self.since else ""
			if not self.wanted and building.newest(self.folder) < self.since:
				return ""
			if self.linux:
				# What starts it there is plain code's; an .exe is made besides only where the words name Windows too.
				start = building.linuxStart(self.folder, ident, nameOf(self.folder))
				if start:
					with open(os.path.join(self.folder, building.START), "w", encoding="utf-8", newline="\n") as f:
						f.write(start)
				if self.linux == "only" and not host.LINUX:
					return ""
			if self.kit is not None and self.kit.what == "":
				return ""
			# A program that only works with something typed after its name is of no use to whoever opens it, unless one for the command line was asked for.
			wants = "" if self.console else building.given(self.folder, ident)
			self.given = bool(wants)
			if wants and self.left > 0:
				self.left -= 1
				say("The program wants something typed after its name on a command line; Goose has it ask for that itself now.")
				return wants
			try:
				self.path, self.whole, self.why, self.own = make.build(
					ident, nameOf(self.folder), self.folder, cancel=task.cancel, say=say, target=self.target, asked=self.wanted, console=self.console, tries=goosebridge.free(),
					prove=(lambda: self.proved(task, say)) if ident in (languages.PYTHON, languages.NODE) else None)
			except Exception as e:
				if type(e).__name__ != "UserSaidNo":
					raise
				self.why, self.own = "you said no to PyInstaller", False
			task.check()
			if self.why.startswith(proving.MARK):
				again, self.why = self.why[len(proving.MARK):], ""
				return again
			if self.path and ident not in (languages.PYTHON, languages.NODE):
				again = self.proved(task, say)
				if again:
					self.path = ""
					return again
			if self.why and self.own:
				learned(self.folder, self.why, task)
			if self.why and self.own and self.left > 0:
				self.left -= 1
				say("The program stops with an error; Goose corrects it." if trystart.STARTED in self.why else "The finished program could not be built yet; Goose corrects what keeps it from that.")
				return building.failed(name, self.why)
			if self.path and ident == languages.PYTHON and self.tests is not None and not host.LINUX:
				# What the user gets is the finished file, and the tests ran the source: one step more says that it works too.
				fault = self.tests.packed(nameOf(self.folder), self.path, say, task.cancel)
				if fault:
					os.remove(self.path)
					self.path, self.own = "", False
					self.why = f"made into one file, it stops with an error that it does not have as it was written, {fault}. The program itself works: to run it, say: run my {nameOf(self.folder)} program"
			if self.path and self.installer and ident != languages.ANDROID:
				self.setup, self.noSetup = make.installer(nameOf(self.folder), self.folder, self.path, self.whole, self.target, cancel=task.cancel, say=say)
			return ""

		def text(self):
			ident, name = self.language()
			project = nameOf(self.folder)
			if self.path and ident == languages.ANDROID:
				return languages.onPhone(self.folder)
			if ident == languages.IOS:
				return languages.onMac(self.folder)
			there = building.onLinux(self.folder, os.path.isfile(os.path.join(self.folder, building.START))) if self.linux and gooserun.sourcesOf(self.folder) else ""
			if host.LINUX and not self.why:
				return " ".join(part for part in (there, building.installed(self.setup) if self.setup else "", "It only works with something typed after its name on a command line, and Goose did not change that." if self.given else "") if part)
			if self.linux == "only" and not host.LINUX:
				return there
			if self.path:
				old = make.tools(ident, self.target)[0].get("target", "") if self.target else ""
				return " ".join(part for part in (
					building.ready(self.path, self.whole), building.inWindow(project) if building.wrapped(self.path) else building.onCommandLine(project) if self.console and not gooserun.windowed(self.path) else "",
					"It only works with something typed after its name on a command line, and Goose did not change that." if self.given else "",
					building.runsOn(ident, self.target, old, os.path.isfile(self.path + ".config")),
					building.installed(self.setup, self.target) if self.setup else f"There is no installer: {self.noSetup}." if self.noSetup else "",
					f"To run it, say: run my {project} program.", there) if part)
			if self.why:
				# What a compiler wrote is for Goose; the user hears that it failed and the words that go on.
				short = ("it stops with an error when it is started, and Goose did not get that out" if trystart.STARTED in self.why else
					"the tool that builds it reported an error that Goose did not get out") if self.own else self.why
				return building.notBuilt(project, short) + f" To try again, say: compile my {project} program."
			return ""

	def mayTest(task):
		"""Whether the programs of this task may be started for a test: without a question where the user lets Goose run programs by itself, else asked once."""
		answer = []

		def may():
			if not answer:
				answer.append(goosebridge.free() or plugin.clawAsk(
					"The program can be tested now, where nobody sees or hears it: VisionClaw starts a copy of it, types into it, also wrong things, presses its buttons, and has Goose correct what is not right. "
					"VisionClaw cannot say for sure what a program does that Goose wrote. Test it?", ["Yes, test it", "No"]) == 0)
			return answer[0]
		return may

	def testsOf(task, folder, words, how="", changing=False, rounds=programtests.ROUNDS):
		"""The tests of a task in a project, or None where the user turned them off."""
		if not goosebridge.tests():
			return None
		entry = bridge.model()
		return programtests.Tests(
			lambda: prover.Prover(tongues.look, lambda: os.path.join(plugin.dataDir, "work"), make._framework), folder, words, how, None if entry.get("suggest") is False else bridge.asker(task), mayTest(task),
			(home.data()["projects"].get(folder) or {}).get("checks") or (), changing, rounds)

	def tested(task, folder, tests, words=""):
		"""What is kept of the tests of a task: the examples for the next change, and what is still wrong, for "correct what the test found"."""
		if tests is None or not tests.ran or not bridge.remembers(task):
			return
		home.remember(folder, checks=tests.keep(), found=[proving.wrong(item) for item in tests.outcome.wrong + tests.outcome.older][:6])

	def finished(task, folder):
		"""The finished program of a project that VisionClaw itself had written (taketools.py), in a sentence."""
		facts = home.data()["projects"].get(folder) or {}
		finish = Finish(folder, None, wanted=True, console=bool(facts.get("console")), linux=str(facts.get("linux") or ""))
		finish.left = 0
		_job(plugin, task, f"building {nameOf(folder)}", "Building the finished program", lambda _job_: finish.build(task, lambda step: task.emit(TALK, step)))
		return finish.text()

	bridge.finished = finished

	def setup(task, asked):
		return makeReady(task) + " To begin, say: start a coding project called, and a name. Then say: ask Goose to, and what you want."

	def makeReady(task, lead=""):
		"""Goose installed where it is missing, set up and tried, after its question; lead: said before the question."""
		if not bridge.can():
			raise ToolError("Goose is made for Windows on x64 processors, and this computer has an ARM processor, so it cannot be installed here.")
		bridge.model()
		package, git = goose.PACKAGES[goose.GOOSE], gitjobs.find()
		parts = []
		works = home.works(task.cancel)
		task.check()
		if host.LINUX and not works:
			if home.present():
				raise ToolError("Goose is on this computer but does not start. " + goosehere.BROKEN)
			install(task, package, lead + goosehere.WHOSE, lambda: home.works(task.cancel))
			parts.append(f"Goose {home.version(task.cancel) or 'of an unknown version'} is installed.")
		elif not works:
			fork = goosefork.FORK
			free = shutil.disk_usage(os.path.dirname(goose.folder()) if os.path.isdir(os.path.dirname(goose.folder())) else os.path.expanduser("~")).free
			if free < goosefork.UNPACKED_BYTES + fork["size"] + 500 * 2 ** 20:
				raise ToolError(f"Goose needs about {goose.megabytes(goosefork.UNPACKED_BYTES)}, and the drive has {goose.megabytes(free)} free. Nothing was downloaded.")
			mustAgree(lead + goosefork.question(bool(git), home.present()))
			done, said = _job(plugin, task, busy.INSTALL.format(what="Goose"), "Downloading Goose", lambda job: home.getFork(bridge.fetch, task.cancel, job.setActivity if job is not None else None, bridge.link))
			task.check()
			if not done:
				# Without the fork's: the Goose of its makers, after a question of its own.
				install(task, package, f"{said} The Goose of its makers, without the change for accessibility, can be installed instead; VisionClaw tells it the same with every task. "
					+ goose.setupQuestion(package, gitHere=bool(git)), lambda: home.works(task.cancel))
			parts.append(f"Goose {home.version(task.cancel) or 'of an unknown version'} is installed" + (", from the fork that puts accessibility first." if done else "."))
		elif not home.ready():
			mustAgree(lead + goose.connectQuestion(home.version(task.cancel)))
		if not git:
			try:
				uac = psrun.uacWords()
			except Exception:
				uac = ""
			try:
				install(task, goose.PACKAGES[goose.GIT], goose.packageQuestion(goose.PACKAGES[goose.GIT], goose.GIT_WHY, uac), gitjobs.find)
				parts.append("Git is installed.")
			except ToolError:
				raise
			except Exception as e:
				# A no to Git is no reason not to set Goose up: it is said, and Goose then asks before every change.
				if type(e).__name__ != "UserSaidNo":
					raise
				parts.append("Git was not installed, so what Goose changes cannot be put back, and VisionClaw asks before each change.")
		try:
			home.configure(bridge.relay().port, bridge.context())
		except goosehome.HomeError as e:
			raise ToolError(" ".join(parts + [str(e)]))
		took = tryOut(task)
		home.data()["tested"] = time.strftime("%Y-%m-%d")
		home.save()
		bridge.refresh()
		parts.append(
			f"Goose is ready. It did a small test job with the model {bridge.modelName()} in {took:.0f} seconds. {goose.measured(bridge.model())}")
		return " ".join(parts)

	def tryOut(task):
		"""One small job in a folder of VisionClaw's own, judged by what is in the folder afterwards. Seconds it took."""
		folder = os.path.join(plugin.psKeep.workFolder(), "goose-test")
		shutil.rmtree(folder, ignore_errors=True)
		os.makedirs(folder)
		task.emit(TALK, "Goose is trying one small job, to see that it works here.")
		started = time.monotonic()
		try:
			out = _job(plugin, task, "trying Goose", "Goose does one small job with your model", lambda _job_: bridge.work(
				task, folder, TEST, lambda question, labels: labels.index(goosetask.LABELS[goosetask.NO]), lambda step: None, tools=False))
			task.check()
			try:
				with open(os.path.join(folder, "ready.txt"), encoding="utf-8", errors="replace") as f:
					held = f.read().strip().strip(".").lower()
			except OSError:
				held = ""
			if held != TEST_WORD:
				bridge.refresh()
				raise ToolError(
					f"Goose is installed and set, but its small test job did not work with the model {bridge.modelName()}: "
					+ goose.ended(out.reason, out.detail) + " The file it was to write is " + ("not there." if not held else "not what was asked for.")
					+ " A larger model may do better: NVDA+Alt+M. Then say again: set up Goose.")
			return time.monotonic() - started
		finally:
			shutil.rmtree(folder, ignore_errors=True)

	def info(task, asked):
		if not home.present():
			if host.LINUX:
				return "Goose is not on this computer. Goose is an AI agent that writes programs in a folder of yours. To have VisionClaw install it through Nix and set it up, say: set up Goose."
			return "Goose is not on this computer. Goose is an AI agent that writes programs in a folder of yours. To have VisionClaw install it and set it up, say: set up Goose."
		version = home.version(task.cancel)
		parts = [f"Goose {version or 'of an unknown version'} is on this computer" + (f", from github.com/{goosefork.SOURCES[home.unpacked()['from']]['repo']}, put here by VisionClaw." if home.unpacked() else ", installed by VisionClaw." if home.ours() else ".")]
		if version and version not in goose.TESTED:
			parts.append(f"VisionClaw was tried with version {goose.TESTED[-1]}.")
		if not home.ready():
			return " ".join(parts + ["VisionClaw has not set it up. Say: set up Goose."])
		shells = {goose.POWERSHELL: "PowerShell", goose.BASH: "bash" if host.LINUX else "Git Bash", goose.CMD: "the Windows command prompt, cmd"}
		parts.append(
			f"It uses VisionClaw's own model on this computer, now {bridge.modelName()}, asks VisionClaw before every tool it uses, and its shell is {shells[goosebridge.shell()]}. {goose.measured(bridge.model())}")
		found = home.projects()
		names = [facts.get("name") or os.path.basename(folder) for folder, facts in found]
		parts.append(f"Your coding projects, the last used first: {', '.join(names)}." if names else "There is no coding project yet.")
		parts.append(tongues.overview())
		parts.append("Git is on this computer, so what Goose changes can be put back." if gitjobs.find() else "Git is not on this computer, so what Goose changes cannot be put back.")
		parts.append(goose.SENT)
		return " ".join(parts)

	def update(task, asked):
		"""A newer Goose looked for on GitHub and put in place of the one that is here (the owner, 2026-12-24: "there must be a button in visionclaw to update to the latest goose, for the user,
		from my github fork or from the original goose project, depending on user choice."). Two questions, each asked whatever the settings say: before anything goes online, which is also
		the choice of where it comes from, and before the download, with every fact GitHub gave and that nobody at VisionClaw has read the release."""
		if not home.present():
			raise ToolError("Goose is not on this computer. Say: set up Goose.")
		if host.LINUX:
			if tooltools.shelfFor(plugin).oursOf("goose"):
				return nixtools.bring(plugin, task, goose.PACKAGES[goose.GOOSE], "", lambda _what, work: _job(plugin, task, busy.INSTALL.format(what="Goose"), "Waiting for Nix to download and install it", lambda _job_: work()), update=True)
			return f"Goose {home.version(task.cancel) or 'of an unknown version'} is on this computer. {goosehere.UPDATES}"
		if not bridge.can():
			raise ToolError("Goose is made for Windows on x64 processors, and this computer has an ARM processor, so there is no newer Goose for it.")
		version, kept, place = home.version(task.cancel), home.unpacked(), goose.folder()
		task.check()
		source = goosefork.sourceSaid(asked) or goosefork.sourceSaid(getattr(task, "request", ""))
		index = plugin.clawAsk(goosefork.lookQuestion(version, kept), [goosefork.LOOK_FORK, goosefork.LOOK_ORIGINAL, goosefork.LOOK_NOT] if not source else [
			goosefork.LOOK_FORK if source == goosefork.FROM_FORK else goosefork.LOOK_ORIGINAL, goosefork.LOOK_ORIGINAL if source == goosefork.FROM_FORK else goosefork.LOOK_FORK, goosefork.LOOK_NOT])
		task.check()
		if index not in (0, 1):
			return goosefork.NOT_LOOKED
		source = (goosefork.FROM_FORK, goosefork.FROM_ORIGINAL)[index] if not source else source if index == 0 else (goosefork.FROM_ORIGINAL if source == goosefork.FROM_FORK else goosefork.FROM_FORK)
		task.emit(TALK, goosefork.LOOKING.format(repo=goosefork.SOURCES[source]["repo"]))
		debuglog.log("goose", f"Reading {goosefork.latestUrl(source)} after the user's yes.")
		try:
			found = goosefork.newest(bridge.read(goosefork.latestUrl(source), limit=2 * 2 ** 20, hosts=goosefork.API_HOSTS), source)
		except goosefork.ForkError as e:
			return goosefork.couldNotLook(source, e)
		except (OSError, ValueError) as e:
			return goosefork.couldNotLook(source, e)
		task.check()
		how = goosefork.against(found, version, kept)
		debuglog.log("goose", f"GitHub's newest release of {found['source']} is {found['release']}, {found['size']} bytes, SHA-256 {found['sha256']}: {how} against Goose {version} here.")
		if how in (goosefork.SAME, goosefork.OLDER):
			return goosefork.nothingNewer(found, version, kept, how)
		free = shutil.disk_usage(os.path.dirname(place) if os.path.isdir(os.path.dirname(place)) else os.path.expanduser("~")).free
		# Unpacked, both zips that were read take a little over two and a half times their download.
		if free < found["size"] * 4 + 500 * 2 ** 20:
			raise ToolError(f"Goose {found['version']} needs about {goose.megabytes(found['size'] * 4)} while it is put in place, and the drive has {goose.megabytes(free)} free. Nothing was downloaded.")
		tests = bool(home.data().get("before"))
		if plugin.clawAsk(goosefork.updateQuestion(found, version, kept, how, place, goose.PACKAGES[goose.GOOSE]["version"], goosefork.folderBytes(place), home.byInstaller(), tests),
				[goosefork.YES_REPLACE, goosefork.NO_REPLACE]) != 0:
			task.check()
			return goosefork.SAID_NO
		bridge.close()
		took = []

		def proves():
			# The new Goose does VisionClaw's own small job with the user's model before the old one is let go.
			if not tests:
				return ""
			bridge.refresh()
			try:
				took.append(tryOut(task))
			except ToolError as e:
				debuglog.log("goose", f"The newer Goose did not do the small test job: {e}")
				return "it did not do VisionClaw's small test job with your model"
			return ""

		done, said = _job(plugin, task, busy.INSTALL.format(what="Goose"), "Downloading Goose", lambda job: home.getFork(
			bridge.fetch, task.cancel, job.setActivity if job is not None else None, bridge.link, release=found, proves=proves))
		bridge.refresh()
		task.check()
		if not done:
			raise ToolError(said)
		return goosefork.updated(found, version, took[0] if took else None)

	def remove(task, asked):
		if not home.present():
			if home.data().get("before"):
				said = home.unconfigure()
				bridge.refresh()
				return "Goose is not on this computer any more. " + said
			return "Goose is not on this computer, so there is nothing to remove."
		if host.LINUX:
			shelf = tooltools.shelfFor(plugin)
			own = shelf.oursOf("goose")
			mustAgree("Remove Goose from this computer? What VisionClaw set in its settings is taken out first, then Nix takes it out of your profile. Your project folders stay, and so does Goose's own record of its sessions."
				if own else "Take out of Goose's settings what VisionClaw set there? Goose itself stays: VisionClaw did not install it, and the place it came from removes it. Your project folders stay too.")
			said = home.unconfigure()
			home.data().pop("tested", None)
			home.save()
			bridge.close()
			bridge.refresh()
			if own:
				return f"{said} {_job(plugin, task, 'removing Goose', 'Goose is being removed', lambda _job_: shelf.remove(own, task.cancel))[1]}"
			return f"{said} Goose itself is still here. To remove it, use Sona Manager, Installed Programs, or have whoever looks after this computer take the package out."
		mustAgree(
			"Remove Goose from this computer? "
			+ ("" if home.ours() else "VisionClaw did not install it; it was here before. ")
			+ "What VisionClaw set in its settings is taken out first, then " + ("its folder and its Start menu entry are deleted" if home.unpacked() else "winget uninstalls it") + ". Your project folders stay, and so does Goose's own record of its sessions.")
		said = _job(plugin, task, "removing Goose", "Goose is being removed", lambda _job_: home.remove(task.cancel, bridge.link))
		bridge.close()
		bridge.refresh()
		if home.present():
			raise ToolError(said)
		return said

	def openGoose(task, asked):
		if not home.works(task.cancel):
			needGoose(task)
		env = None
		if home.ready():
			home.point(bridge.relay().port, bridge.context())
			env = bridge.environment()
		if host.LINUX and not goose.desktop():
			raise ToolError("Goose's own window is a program of its own, Goose Desktop, and it is not on this computer. " + goosehere.DESKTOP)
		confirm("Open Goose's own window?")
		before = onMain(computertools.frontNow)
		try:
			subprocess.Popen([goose.desktop()], env=env, cwd=os.path.expanduser("~"), close_fds=True)
		except OSError as e:
			raise ToolError(f"Goose did not start: {e}")
		_changed, said = readback.openedText(before, computertools.watchFront(before, onMain, task.cancel))
		return f"Goose's window was started. {said} " + (
			"In its window you answer Goose's questions yourself: NVDA says them as they come, and Alt+0 there says the keys. "
			"To have VisionClaw check what Goose wants to do and keep a way back, say: ask Goose to, and what you want.")

	# --- Projects ---

	def project(task, asked):
		name = goose.projectName(wished(task, asked, goose.PROJECT).get("name") or "")
		if not name:
			name = goose.projectName(plugin.clawAskText("What is the new coding project to be called?") or "")
			if not name:
				raise ToolError("No name was given, so no project was made.")
		git = gitjobs.find()
		folder = os.path.join(bridge.root(), name)
		if home.project(name) is not None and os.path.isdir(folder):
			return f"There is a coding project called {name} already, in {folder}."
		if os.path.isdir(folder):
			return adopt(task, folder, name, git)
		confirm(
			f"Make the coding project {name}? It is a new folder, {folder}, with a file that tells Goose who its programs are for. "
			+ (bridge.cloud() + " " if bridge.cloud() else "") + ("Git keeps the state of the folder before every task, so that what Goose changes can be put back." if git else goose.NO_WAY_BACK))
		_folder, said = bridge.make(name)
		return Result(said + " Say: ask Goose to, and what you want.", {"folder": folder}, changed=[folder])

	def adopt(task, folder, name, git):
		"""A folder that is there already becomes a project: it may hold instructions a stranger wrote."""
		there = [found for found in goose.INSTRUCTION_FILES if os.path.isfile(os.path.join(folder, found))]
		mustAgree(
			f"There is a folder {folder} already. Use it as the coding project {name}? Nothing in it is changed now. "
			+ (f"It holds {' and '.join(there)}, which Goose reads as instructions for itself; if this folder came from somebody else, they wrote them. " if there else "")
			+ (bridge.cloud(folder) + " " if bridge.cloud(folder) else "")
			+ ("Git keeps the state of the folder before every task, so that what Goose changes can be put back." if git else goose.NO_WAY_BACK))
		if git:
			try:
				bridge.git().init(folder)
			except gitjobs.GitError as e:
				raise ToolError(f"The folder could not be made a project. {e}")
		home.remember(folder, name=name, points=bool(git))
		return f"The folder {folder} is now the coding project {name}."

	# --- A task ---

	def handOver(task, folder, what, shown, again=None, after=None, enough=None, plain=False):
		"""Something VisionClaw itself hands to Goose in a project after a yes of its own question (taketools.py). what: Goose's
		instructions, whole; shown: the task in a few words, for the record; again(): after each round, what Goose is asked next, or ""
		where it is done; after(): a sentence said with how it ended; enough: see goosetask.Run; plain: what came out is
		said first, and nothing of a folder in which nothing changed (cmdtools.py)."""
		return run(task, shown, {"folder": folder, "what": what, "shown": shown, "again": again, "after": after, "enough": enough, "plain": plain})

	bridge.handOver, bridge.needGoose = handOver, needGoose

	def about(words, name):
		"""The words of a request without the name of the project it is for: "add a tune to my Command line tool project" asks for no program of the command line."""
		return re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", " ", words, flags=re.IGNORECASE) if str(name or "").strip() else words

	def speechFile(folder, ident, linux):
		"""VisionClaw's part for speech put into a project, or brought up to date there; a file of that name that is not VisionClaw's stays."""
		# Where wxPython is not here yet, VisionClaw gets it after a question (librarytools.py), so the part that needs it is put there all the same.
		ownPart(folder, *accessible.speechFile(ident, ident == languages.PYTHON and (tongues.hasWx(folder) or make.libraries is not None), linux))

	def soundFile(folder, ident, linux):
		"""VisionClaw's part for sounds put into a Python project whose words ask for a game played by ear or for sounds (accessible.sounds)."""
		ownPart(folder, *accessible.soundFile(ident, linux))

	def ownPart(folder, name, text):
		"""A part of VisionClaw's own written into a project, or brought up to date there; a file of that name that is not VisionClaw's stays."""
		path = os.path.join(folder, name)
		if name and (not os.path.lexists(path) or gooserun.ours(path) and accessible.read(path) != text):
			with open(path, "w", encoding="utf-8", newline="\n") as f:
				f.write(text)

	def freeName(name):
		"""A new project's name that no folder has yet."""
		free, number = name, 2
		while name and os.path.lexists(os.path.join(bridge.root(), free)):
			free, number = f"{name} {number}", number + 1
		return free

	def understood(task, what):
		"""What the user's model takes a new program to be for (claw/purpose.py), or None: a request that says enough itself needs none, and without it the task goes on as it is."""
		if len(what.split()) > purpose.LONG:
			return None
		task.emit(TALK, "Your model works out first what the program has to do.")
		try:
			return purpose.of(what, bridge.asker(task), ownHints(home.hintsFile()))
		except Exception as e:
			task.check()
			if type(e).__name__ in ("Cancelled", "EngineCancelled"):
				raise
			debuglog.error("goose", "What the program is for could not be worked out", e)
			return None

	def libraryFirst(task, words, kit):
		"""The Python libraries the user's own words name (claw/libraries.named), asked about before anything is written. ([those that are here], [those that are not and do not come])."""
		names = libraries.named(words) if make.libraries is not None and (kit is None or kit.ident == languages.PYTHON) else []
		python = (tongues.look("python") or tongues.look("py")) if names else ""
		if not python:
			return [], []
		say = lambda step: task.emit(TALK, step)  # noqa: E731
		lacking = make.libraries.lacks(python, names, cancel=task.cancel)
		if lacking:
			make.libraries.need(python, lacking, cancel=task.cancel, say=say, asked=True, why=libraries.asked(lacking), request=scrub.request(words))
			task.check()
			lacking = make.libraries.lacks(python, lacking, cancel=task.cancel)
		return [name for name in names if name not in lacking], lacking

	def run(task, asked, handed=None, project=""):
		needGoose(task)
		if handed is None and make.libraries is not None:
			make.libraries.newTask()
		wish = {"what": asked, "project": project} if project else wished(task, asked, goose.TASK) if handed is None else {}
		if wish.get("compile"):
			return compileIt(task, wish)
		what = str(handed["what"] if handed else wish.get("what") or _words(task, asked)).strip()
		model = bridge.modelName()
		goOn = handed is None and re.match(r"^(?:to\s+)?(?:continue|go on|keep going|carry on|finish (?:it|that|the task))\b", what, re.IGNORECASE) is not None
		newName = "" if goOn or handed else freeName(goosehome.nameFrom(what))
		known = coding()
		# The files the user attached to this request (claw/attached.py). A file of a project that is there means that project; attached code, where the words name
		# no project and ask for no new program, begins a new project with a copy of it, so that the task changes a program that is there.
		given, leftOut = attachedFiles.checked(getattr(task, "attached", None) or ()) if handed is None else ([], [])
		itsOwn = next((item for item in known if any(attachedFiles.inside(path, item[0]) for path in given)), None) if not wish.get("project") else None
		begins = bool(given) and itsOwn is None and not wish.get("project") and not goOn and not goose.makesNew(what) and attachedFiles.begins(what, given)
		if begins:
			newName = freeName(attachedFiles.projectName(given))
		if handed:
			picked = (handed["folder"], home.data()["projects"].get(handed["folder"]) or home.remember(handed["folder"]))
		elif itsOwn is not None:
			picked = itsOwn
		elif begins:
			picked = None
		elif goOn and not wish.get("project") and known:
			picked = known[0]
		elif newName and not wish.get("project") and goose.makesNew(what):
			# A program that is not there yet gets a project of its own, and nobody is asked where it goes.
			picked = None
		else:
			picked = pick(wish.get("project") or "", f"Which project is this for: {what.rstrip('.')}?", newName)
		git = bridge.git()
		everyChange, free = goosebridge.everyChange(), goosebridge.free()
		# Which language the words name, or the project has, and what builds it here; what is missing is offered first.
		target = installer = linux = ""
		console, wants = False, what
		# Which screen reader a script is asked for, where it is not NVDA: from the words, or because the project is one already.
		reader = (readerscripts.wanted(what) or next((ident for ident in readerscripts.NAMES if picked and (picked[1].get("language") or [""])[0] == ident), "")) if handed is None else ""
		if handed is None:
			# A project that begins with attached code is written in the language of that code.
			facts = picked[1] if picked else {"language": languages.ofFiles(attachedFiles.beginsWith(given))} if begins else {}
			wants = about(what, facts.get("name"))
			target, installer = building.windowsWanted(wants) or facts.get("windows") or "", building.installerWanted(wants) or bool(facts.get("installer"))
			linux, console = "only" if host.LINUX else building.linuxWanted(wants) or str(facts.get("linux") or ""), building.consoleWanted(wants)
			console = bool(facts.get("console")) if console is None else console
			if linux == "only":
				# It is built and tried on the Linux computer: nothing is missing here for that, and nothing is offered to be downloaded.
				ident, name = languages.named(what)
				ident, name = (ident, name) if ident else tuple(facts.get("language") or (languages.PYTHON, languages.NAMES[languages.PYTHON]))
				kit, target = tongues.kit(ident, name) or languages.Kit(ident, name, languages.untried(name), ""), ""
			elif reader:
				# A script for another screen reader than NVDA: no language's tools are needed, and nothing is built (claw/readerscripts.py).
				kit, target, installer = languages.Kit(reader, readerscripts.NAMES[reader], readerscripts.says(reader), ""), "", False
			else:
				kit, target = kitFor(task, "" if goOn else what, facts.get("language"), target)
			other = languages.named(what)[0]
			if kit is not None and other not in ("", kit.ident, languages.WEB, languages.IOS, languages.ANDROID, languages.SHELL):
				# The user chose another language than the words name: the words Goose is handed say so too, or its model takes the first one.
				what = languages.instead(what, kit.name)
		else:
			kit = handed.get("kit")
		builds = handed is None and not building.leftAlone(what) and not reader
		# Where the user lets Goose begin by itself, a library they name is asked about right away; else once they agreed to the task, so that none is installed for a task that is not done.
		names = builds and linux != "only"
		haves, lacks = libraryFirst(task, wants, kit) if names and free and not everyChange else ([], [])
		# What a new program is for is asked of the model first; a program that begins with attached code is there already.
		meant = understood(task, what) if builds and picked is None and not begins else None
		if meant is not None:
			newName = freeName(goosehome.nameFrom(what, meant.title))
			task.emit(TALK, meant.said())
		where = (
			f"the project {picked[1].get('name')}, in {picked[0]}" if picked else
			f"a new project called {newName}, in {os.path.join(bridge.root(), newName)}") + (f", written in {kit.name}" if kit is not None else "")
		wayBack = git is not None
		# Copies of the attached files go into the project, so where that lies in OneDrive is said, also for a project that is there.
		along = attachedFiles.goesAlong(given, begins)
		cloud = "" if picked and not given else bridge.cloud(picked[0] if picked else "")
		if handed is None and free and not everyChange and (wayBack or picked is None) and not wish.get("unsure"):
			# The user lets Goose work by itself, the words are sure, and all of it can be put back: it begins, and that is said.
			task.emit(TALK, " ".join(part for part in (goose.begins(where, model, bridge.expect(), bridge.slow(), debuglog.isPrivate(), cloud), along) if part))
		elif handed is None:
			mustAgree(" ".join(part for part in (
				goose.taskQuestion(what, where, model, bridge.expect(), everyChange or not (wayBack or free), bridge.slow(), wayBack, bool(wish.get("unnamed")), debuglog.isPrivate(), free, cloud),
				along, building.asked(target, installer) if builds else "") if part))
		if names and not (free and not everyChange):
			haves, lacks = libraryFirst(task, wants, kit)
		if meant is not None and any(re.search(rf"\b{re.escape(one)}\b", meant.how, re.IGNORECASE) for name in lacks for one in (name, libraries.projectOf(name))):
			meant.how = ""  # how it comes out with a library that does not come
		# What is kept of the task's words: in the chat's own work a stand-in, never the words (scrub.request).
		keptWords = scrub.request(handed["shown"] if handed else what)
		if picked is None:
			folder, said = bridge.make(newName, what if keptWords == what else "")
			task.emit(TALK, said)
			facts = home.remember(folder)
			wayBack = bool(facts.get("points"))
		else:
			folder, facts = picked
		if not computertools.insideOwn(folder, computertools.userFolders()):
			raise ToolError(f"{folder} is not in one of your own folders, so Goose does not work there.")
		if kit is not None and handed is None and accessible.talks(wants) and not console:
			# A program that talks gets VisionClaw's part for it, with every setting of the voice (the owner, 2026-12-23).
			speechFile(folder, kit.ident, linux)
		# A game played by ear, or a program that makes sounds: VisionClaw's part for sounds, so that no model has to write sound code (the owner, 2026-12-24).
		# With no language named, Goose's model takes Python: then both parts are there before it begins, as it is told.
		inPython = (kit.ident if kit is not None else (languages.ofFiles([path for path in gooserun.sourcesOf(folder) if not gooserun.ours(path)]) or [languages.PYTHON])[0]) == languages.PYTHON
		sound = handed is None and not reader and not console and inPython and linux != "only" and accessible.sounds(wants)
		if sound:
			soundFile(folder, languages.PYTHON, linux)
			speechFile(folder, languages.PYTHON, linux)
		if kit is not None:
			tongues.place(kit, folder)
			facts = home.remember(folder, language=[kit.ident, kit.name])
		if handed is None:
			facts = home.remember(folder, windows=target, installer=installer, console=console, linux=linux)
		finish = (handed or {}).get("finish") or (Finish(folder, kit, target, installer, time.time() - 1, console=console, linux=linux) if builds else None)
		point = ""
		placed = []

		def bring():
			# Copies of what the user attached, before the state of the project is kept: a project that begins with attached code is put back to that code.
			if given:
				found, more = attachedFiles.place(given, folder, begins=begins, cancel=task.cancel)
				placed.extend(found)
				leftOut.extend(more)
				if not found:
					raise ToolError(" ".join(["None of the attached files could be put into the project, so Goose was not started."] + leftOut))
		if not wayBack:
			bring()
		if wayBack:
			try:
				git.init(folder, task.cancel)
				if given:
					# The folder of attached files is no part of what is kept, put back or published.
					git.leaveOut(folder, attachedFiles.LEFT_OUT)
				bring()
				point = git.point(folder, "Before: " + keptWords[:200], task.cancel)
				home.remember(folder, points=True)
			except gitjobs.GitError as e:
				raise ToolError(f"The state of the project could not be kept first, so Goose was not started. {e}")
		begun = building.stateOf(folder)
		# What the words ask to be heard is held against what the program says: in them, or in the project's name.
		hears = handed is None and not console and (accessible.aloud(wants) or accessible.aloud(facts.get("name")))
		reads = lambda: accessible.problems(folder, hears)  # noqa: E731
		# A program that is not there yet: then something has to be written, whatever the model says.
		fresh = builds and not [path for path in gooserun.sourcesOf(folder) if not gooserun.ours(path)] and not gooserun.find(folder, project=facts.get("name") or "") and (goOn or picked is None or goose.makesNew(what))
		session = str(facts.get("session") or "") if goOn else ""
		# The project's .goosehints and the notes that fit this task, written now and left alone while Goose works (claw/goosehints.py).
		terminal = facts.get("name") == cmdline.PLACE
		home.remember(folder, notes=bridge.prepare(
			folder, what, (kit.ident if kit is not None else (languages.ofFiles(gooserun.sourcesOf(folder)) or [""])[0]) if handed is None else "", coding=handed is None, packages=handed is None or terminal,
			fresh=not bridge.sources(folder)[0], console=console, linux=linux))
		# A change of a program that is there: it has to be there in the end, and it is VisionClaw that sees to it, never the user (the owner, 2026-12-24).
		changing = builds and not fresh and not goOn and goose.toBeChanged(what) and not accessible.only(finder.whole(what), facts.get("name"))
		if finish is not None and handed is None and not reader and linux != "only":
			finish.tests = testsOf(task, folder, what, meant.how if meant is not None else "", changing=not fresh)
			if finish.tests is not None and not fresh and not goOn:
				task.emit(TALK, "VisionClaw tries the program as it is first, so that it can tell afterwards what else changed.")
				ident = finish.language()[0]
				_job(plugin, task, "trying the program as it is", "Trying the program before it is changed", lambda _job_: finish.tests.before(
					ident, nameOf(folder), programtests.finishedOf(folder, ident, building.finished(folder, nameOf(folder), ident)), task.cancel))
		before = bridge.sources(folder)[0] if changing else {}
		started = time.monotonic()
		access = {
			"before": reads() if handed is None else [], "asked": handed is None and accessible.asks(what), "left": ACCESS_ROUNDS, "first": [], "finished": False, "session": "",
			"answer": "", "write": WRITE_ROUNDS, "wrote": False, "told": None, "no": False, "now": "", "rounds": 0, "handed": None, "bare": "", "back": False, "quick": True, "own": [],
			"stuck": "", "about": "", "loops": 0, "lost": "", "readerLeft": readerscripts.ROUNDS}

		if access["asked"] and not any(item.kind == "label" for item in access["before"]):
			noticed = accessible.seen(*(facts.get("seen") or (None, "")))
			access["before"] += [noticed] if noticed is not None and os.path.isfile(os.path.join(folder, noticed.file)) else []

		def ask(question, labels):
			index = plugin.clawAsk(question, labels)
			return index if isinstance(index, int) else None
		# A place the model makes up for the program's files is the project's folder (claw/madeup.py); what the user's own words or files name is theirs.
		places = None if terminal else madeup.Places(folder, " ; ".join([what, str(getattr(task, "request", "") or ""), *(getattr(task, "attached", None) or ())]))

		def follow(job):
			def say(step):
				if job is not None:
					job.now(step)
				task.emit(TALK, step)
			def work(now):
				was = building.stateOf(folder)
				bridge.brief = access["handed"] is not None
				try:
					out = bridge.work(task, folder, now, ask, say, session, everyChange=everyChange or not (wayBack or free),
						doing=job.setActivity if job is not None else None, free=free, enough=handed["enough"] if handed else written, kit=kit, places=places)
				finally:
					bridge.mustUse, bridge.mustPath, bridge.brief = "", "", False
				quick = handed is None and out.reason == "enough"
				access["stuck"], access["about"] = (out.detail, out.about) if out.reason == "stuck" else ("", "")
				if access["stuck"]:
					access["loops"] += 1
					say(goose.stuckNow(access["stuck"]))
				# What a model that was stuck had written is read and built like any other: that says best what is still wrong.
				access["finished"], access["session"] = out.finished or quick or bool(access["stuck"]), access["session"] or out.session
				if not quick:
					access["answer"] = out.answer
				access["back"] = False
				if access["handed"]:
					name, old = access["handed"]
					access["handed"], new = None, accessible.read(os.path.join(folder, name))
					whole = goose.withStart(name, old, new)
					if whole:
						# Only the lines that start the program were lost: they are the old ones.
						with open(os.path.join(folder, name), "w", encoding="utf-8", newline="") as f:
							f.write(whole)
						new = whole
					if new != old and not goose.wholeVersion(name, old, new):
						# What came out lacks a part of the program or does not read as one: the file is put back as it was.
						with open(os.path.join(folder, name), "wb") as f:
							f.write(access["bytes"])
						os.utime(os.path.join(folder, name), ns=access["times"])  # as it was, so it is no change
						access["back"], access["lost"] = True, goose.lostParts(name, old, new)
						say("What Goose's model wrote was not the whole program, so VisionClaw put the file back.")
				access["wrote"], access["no"], access["now"] = building.stateOf(folder) != was, access["no"] or bool(out.declined), access["bare"] or now
				# What VisionClaw's own rules refused is no no of the user's: only where something was written all the same does it end the asking again.
				access["no"] = access["no"] or bool(out.refused) and access["wrote"]
				access["bare"] = ""
				access["rounds"] += 1
				if (access["wrote"] or access["told"] is None and not changing) and not quick:
					access["told"] = out.answer
				return out

			def written(tool, given, done, said=""):
				"""The one file the model was handed is written: the round ends here, and plain code reads it. What the model thinks and says
				after that changes nothing: seven of nearly twelve minutes inside NVDA on 2026-12-23. So it is with a new program that is whole and has a
				window, which Goose cannot work, and with one that Goose ran and that was still running without an error: plain code reads it, builds it and
				starts it. Left to go on, the real Qwen3 14B gave a good window up and wrote five worse programs in 21 minutes, the same day."""
				path = str(given.get("path") or "")
				if tool == goose.SHELL and handed is None:
					learned(folder, said, task)
				if fresh and not access["handed"]:
					full = os.path.realpath(os.path.join(folder, path))
					if tool == goose.WRITE and done and path and os.path.normcase(full).startswith(os.path.normcase(os.path.realpath(folder)) + os.sep):
						return gooserun.wholeWindow(full, folder) and not (kit is not None and "Begin with" in kit.says and not building.scaffolded(folder)) and not (
							full.lower().endswith((".py", ".pyw")) and codeplan.undefinedNames(accessible.read(full)))
					programs = gooserun.find(folder, project=facts.get("name") or "") if tool == goose.SHELL and goose.stillRan(said) else []
					return bool(programs) and os.path.basename(programs[0].path).lower() in str(given.get("command") or "").lower() and (
						programs[0].kind == gooserun.WINDOW or not re.match(r"\s*(?:\(no output\)|Command timed out)", said))
				return bool(access["handed"] and access["quick"] and done and tool == goose.WRITE and os.path.normcase(os.path.normpath(os.path.join(folder, path))) == os.path.normcase(
					os.path.normpath(os.path.join(folder, access["handed"][0]))))

			def withFile(correction, names):
				"""A correction with the one short file it is about, which the model then has to write again; else the correction as it is."""
				names = list(dict.fromkeys(names))
				path = os.path.join(folder, names[0]) if len(names) == 1 else ""
				text = accessible.read(path) if path else ""
				if not text.strip() or len(text) > goose.WHOLE_CHARS or not point:
					return correction
				with open(path, "rb") as f:
					access["bytes"] = f.read()
				was, access["bare"] = os.stat(path), correction
				access["times"], access["handed"], bridge.mustUse, bridge.mustPath = (was.st_atime_ns, was.st_mtime_ns), (names[0], text), goose.WRITE, names[0].replace(os.sep, "/")
				return correction + "\n\n" + goose.writeAgain(names[0].replace(os.sep, "/"), text)

			def put(name, text, mode):
				with open(os.path.join(folder, name), mode, encoding="utf-8", newline="\n") as f:
					f.write(text)
				# Of a program it only showed, the model says how it is to be saved and started, and that is done: nothing of it is passed on.
				access["wrote"], access["told"] = True, "" if mode == "x" else access["answer"]

			def unwritten():
				"""The model only talked about the program, or showed it or a change to it in its answer, and wrote nothing in this round: found
				inside NVDA on 2026-12-22 with Qwen3 14B, twice. Plain code puts what it showed into the file where that is certain; else it is
				asked again, and has to write. Never where the user or plain code said no to something in between."""
				same = changing and building.stateOf(folder) == begun
				if access["write"] <= 0 or access["wrote"] or access["no"] or access["back"] and not same:
					return ""
				answer, sources = access["answer"], [path for path in gooserun.sourcesOf(folder) if not gooserun.ours(path)]
				ident = kit.ident if kit is not None else (languages.ofFiles(sources) or [""])[0]
				texts = {os.path.relpath(path, folder): accessible.read(path) for path in sources}
				nothing = fresh and building.stateOf(folder) == begun
				if not nothing and not same and not (goose.changes(what) and (goose.newCode(answer, ident, texts) or access["rounds"] == 1 and goose.claims(answer))):
					return ""
				access["write"] -= 1
				if nothing and access["rounds"] == 1:
					home.talked(bridge.model().get("id"))
				shown = goose.shownFile(answer, ident) if nothing else None
				if shown and not os.path.lexists(os.path.join(folder, shown[0])):
					put(*shown, "x")
					program = gooserun.programOf(os.path.join(folder, shown[0]), folder)
					if finish is not None and program.kind == gooserun.WINDOW and shown[0].endswith(".py") and not codeplan.undefinedNames(shown[1]):
						# Goose cannot work a window, so its trying shows nothing: it cost five of eight minutes. Plain code reads it, as after every round.
						say("Goose's model only showed the program. VisionClaw put it into a file.")
						return ""
					say("Goose's model only showed the program. VisionClaw put it into a file, and Goose tries it now.")
					return access["now"] + "\n\n" + goose.tryIt(shown[0])
				better = goose.replacing(answer, ident, texts) if point and not nothing else None
				if better:
					put(*better, "w")
					say("Goose's model only showed what it changed. VisionClaw put it into the file.")
					return ""
				if same and texts:
					# Whatever kept the model from it, a file it looked for under another name or a question to the user: it gets the file itself, and has to write it.
					lost, access["lost"] = access["lost"], ""
					say("Nothing in the program changed yet. VisionClaw puts the program itself before Goose's model, and it has to make the change now.")
					again = "\n\n".join(part for part in (access["now"], goose.CHANGE_IT, lost) if part)
					access["quick"] = len(texts) == 1
					handedOver = withFile(again, [goose.likely(wants, texts)])
					return handedOver if handedOver != again else again + "\n\n" + (goose.isNow(texts) or goose.theFiles(texts))
				say("Goose's model only talked about it and wrote nothing. It is asked again, and has to write it now.")
				bridge.mustUse = goose.WRITE
				if nothing:
					bridge.mustPath = goose.firstFiles(ident if kit is not None else "")
				again = access["now"] + "\n\n" + goose.WRITE_IT
				return again if nothing else withFile(again, list(texts))

			def byItself(found):
				"""What plain code corrects of the problems found, before a model is asked. Whether it was anything."""
				done = accessible.correct(folder, found) if point and found else []
				if any(item.kind == "voice" for item in done):
					access["own"] += [item for item in done if item.kind == "voice"]
					say("VisionClaw puts a button for the settings of the voice into the window itself.")
				voice, done = [item for item in done if item.kind == "voice"], [item for item in done if item.kind != "voice"]
				spoken = [item for item in done if item.kind == "mute"]
				if spoken:
					access["own"] += spoken
					say("VisionClaw lets the program say what it only showed.")
				told = [item for item in done if item.kind == "unheard"]
				if told:
					access["own"] += [item for item in told if item.plain not in {other.plain for other in access["own"]}]
					say("VisionClaw lets the window say what comes of " + ("a button" if len(told) == 1 else "its buttons") + ".")
				keys = [item for item in done if item.kind == pykeys.KIND]
				if keys:
					access["own"] += [item for item in keys if item.plain not in {other.plain for other in access["own"]}]
					say("VisionClaw corrects where the keyboard goes in the window itself." if any(item.plain != pykeys.LONG for item in keys) else "VisionClaw lets the window say a long result from its beginning.")
				done = [item for item in done if item.kind not in ("mute", "unheard", pykeys.KIND)]
				if done:
					# A field Goose's model wrote anew without its label is the same one again.
					access["own"] += [item for item in done if item.key not in {other.key for other in access["own"]}]
					say("VisionClaw gives " + ("a field its label" if len(done) == 1 else f"{len(done)} fields their labels") + " itself.")
				return bool(done or spoken or voice or keys or told)

			def unstuck(kinds):
				"""The next task of a model that was stuck in one of these ways: the same, with what went wrong. "" where it was not, or was too often."""
				if access["stuck"] not in kinds or access["loops"] >= goose.MOST_LOOPS:
					return ""
				why, access["stuck"] = access["stuck"], ""
				say(goose.ANOTHER_WAY)
				return access["now"] + "\n\n" + goose.outOfIt(why, access["about"])

			def corrected():
				"""After each round of a task of the user's: what stands in a screen reader's way in the files is Goose's next task."""
				if reader:
					# A script for a screen reader: what plain code reads as wrong in it goes back once, and nothing is built.
					wrong = readerscripts.problems(reader, folder) if access["readerLeft"] > 0 else []
					access["readerLeft"] -= 1
					return readerscripts.task(wrong) if wrong else ""
				if not access["finished"] or access["loops"] >= goose.MOST_LOOPS and not access["wrote"] and building.stateOf(folder) == begun:
					return ""
				again = unstuck((goosetask.COMMAND, goosetask.FILE))
				if again:
					return again
				again = further()
				# Nothing in the files says what is still wrong, and the round came to nothing: it is asked once more.
				return again or ("" if access["wrote"] or not goose.changes(what) else unstuck(tuple(goose.STUCK)))

			def further():
				access["quick"] = True
				again = unwritten()
				if again:
					return again
				left = lambda found: accessible.wanted(found if access["asked"] else accessible.more(found, access["before"]), what)
				new = left(reads())
				if byItself(new):
					new = left(reads())
				if not new or access["left"] <= 0:
					# Then the finished program is built; where the source keeps it from that, the error is Goose's next task.
					wrong = finish.build(task, say) if finish is not None else ""
					return withFile(wrong, [os.path.relpath(path, folder) for path in gooserun.sourcesOf(folder) if not gooserun.ours(path)]) if wrong else ""
				access["left"] -= 1
				access["first"] = access["first"] or new
				if any(item.kind == "voice" for item in new):
					speechFile(folder, kit.ident if kit is not None else (languages.ofFiles(gooserun.sourcesOf(folder)) or [""])[0], linux)
					new = left(reads()) or new
				say("VisionClaw read the files and found something in a screen reader's way; Goose corrects it now.")
				return withFile(accessible.task(new), [item.file for item in new])

			toDo = "Go on with the task where you stopped." if goOn and session else what
			access["quick"] = accessible.only(finder.whole(what), facts.get("name"))
			if access["asked"] and byItself(access["before"]):
				access["before"] = reads()
			if access["own"] and not access["before"] and access["quick"]:
				# Nothing is left for Goose: the finished program is built, and no model is loaded.
				toDo, access["finished"], access["wrote"] = "", True, True
			elif handed is None:
				# Accessibility goes with every task, in every language (the owner, 2026-12-22).
				ident = kit.ident if kit is not None else (languages.ofFiles(gooserun.sourcesOf(folder)) or [""])[0]
				if not ident and any(item.kind == gooserun.PAGE for item in gooserun.find(folder, project=facts.get("name") or "")):
					ident = languages.WEB  # a page, which is told how pages speak and not how windows do
				toDo = "\n\n".join(part for part in (
					toDo, attachedFiles.told(placed, lambda name: accessible.read(os.path.join(folder, name))), libraries.asIs(haves) if haves else "", libraries.without(lacks) if lacks else "", meant.forModel() if meant is not None else "",
					# A script for a screen reader is told what holds for scripts (readerscripts.says), not what holds for a program with a window.
					"" if reader else accessible.says(ident, ident in (languages.PYTHON, "") and tongues.hasWx(folder), linux, accessible.talks(wants), console, hears, sound=sound,
						comes=ident in (languages.PYTHON, "") and make.libraries is not None), accessible.there(access["before"]) if access["asked"] else "", kit.says if kit is not None else "") if part)
				if access["asked"] and access["before"]:
					# The task is what plain code found: with one short file, the first round corrects it at once.
					access["first"] = access["before"]
					# Where nothing else is wanted, it is asked in the words of the later rounds: in the user's own with all the rules beside them, the real
					# Qwen3 14B wrote its game again and corrected nothing (2026-12-23).
					short = accessible.task(access["before"])
					given = withFile(short if access["quick"] else toDo, [item.file for item in access["before"]])
					toDo = given if given != short else toDo
				if fresh and not access["handed"] and (kit is None or "Begin with" not in kit.says) and bridge.holds():
					# This model only talks where it may: it writes from its first step on.
					toDo += "\n\n" + goose.WRITE_IT
					bridge.mustUse, bridge.mustPath = goose.WRITE, goose.firstFiles(kit.ident if kit is not None else "")
				elif changing and not access["handed"] and goose.isNow(before) and goose.inItsFile(what) and ident == (languages.ofFiles(before) or [""])[0]:
					# The program is one short file: no model has to look for it, or to guess what is in it. One that only talks where it may writes it from its first step on.
					if point and bridge.holds():
						toDo, access["quick"] = withFile(toDo, list(before)), True
					else:
						toDo += "\n\n" + goose.isNow(before)

			def rebuilt():
				return finish.build(task, say) if access["finished"] else ""

			def onward():
				"""After each round of a task that came with its own next steps, such as work on the command line."""
				again = unstuck(tuple(goose.STUCK))
				return again or (rebuilt() if finish is not None else handed["again"]() if handed["again"] is not None else "")

			return goosetask.rounds(work, toDo, corrected if handed is None else onward)

		out = _job(plugin, task, "having Goose work", f"Goose works with the model {model}", follow)
		facts = home.remember(folder, session=access["session"] or out.session)
		# "drafted" without anything handed over: plain code corrected all there was.
		parts, data = ["VisionClaw corrected it itself, and Goose was not needed." if handed is None and out.reason == "drafted" else goose.ended(out.reason, out.detail)], {"reason": out.reason, "seconds": round(time.monotonic() - started), "used": out.used}
		if point:
			try:
				# What changed is read from the folder itself, not from what the model says it did.
				after = git.point(folder, "After: " + keptWords[:200])
				changed = git.changedSince(folder, point)
				parts.append(changed.text())
				if changed:
					if meant is not None and bridge.remembers(task):
						# What it is for, so that "my walking program" finds it (claw/finder.py).
						home.remember(folder, about="; ".join([*meant.gives, *meant.tells]))
					home.remember(folder, last={"before": point, "after": after, "what": keptWords[:300]}, seen=None)
					plugin.changes.add(
						CHANGE + folder, f"what Goose changed in the project {facts.get('name')}", point, after,
						"as it was before", f"{changed.files()} file" + ("" if changed.files() == 1 else "s") + " changed", _words(task, asked),
						more={"said": f"Goose changed {changed.files()} file" + ("" if changed.files() == 1 else "s") + f" in the project {facts.get('name')}"})
				if handed is None and (changed or access["first"]):
					# Also where nothing changed in the end, if something was to be corrected.
					now = reads()
					new = now if access["asked"] else accessible.more(now, access["before"])
					kept = {id(item) for item in new}
					parts.append(accessible.report(access["first"], new, [item for item in now if id(item) not in kept], facts.get("name"), accessible.shows(folder), access["own"]))
				if changed:
					# The model says how a program is started from a command line; here are words that start it.
					if finish is not None and (finish.path or finish.why):
						pass
					elif kit is not None and kit.ident == languages.ANDROID:
						if os.path.isfile(os.path.join(folder, "build", "app.apk")):
							parts.append(languages.onPhone(folder))
					elif gooserun.find(folder, project=facts.get("name") or ""):
						page = gooserun.find(folder, project=facts.get("name") or "")[0]
						if page.kind == gooserun.PAGE:
							parts.append(f"The finished page is {page.path}; it opens in any web browser.")
						parts.append(f"To run the program, say: run my {facts.get('name')} program.")
					parts.append("To put all of it back, say: undo what Goose did.")
				data["files"] = changed.files()
			except gitjobs.GitError as e:
				parts.append(f"What changed could not be read from the folder. {e}")
		if handed is None and keptWords == what and bridge.remembers(task):
			now = building.stateOf(folder)
			if not goOn:
				home.did(folder, goosehints.entry(
					time.strftime("%Y-%m-%d"), what, [name for name in now if name not in begun], [name for name in now if name in begun and now[name] != begun[name]], [name for name in begun if name not in now]))
		untouched = changing and out.reason in goosetask.ENDED_BY_ITSELF and not access["no"] and building.stateOf(folder) == begun
		if finish is not None and finish.text():
			# The finished program is what the user wanted: it is said first.
			parts.insert(1, finish.text())
			data["finished"] = finish.setup or finish.path
		if finish is not None and finish.tests is not None and finish.tests.ran:
			# What was tested and what came of it, right after the finished program.
			parts.insert(2 if finish.text() else 1, finish.tests.text(facts.get("name") or nameOf(folder)))
			data["tested"] = {"tries": finish.tests.outcome.tried, "right": len(finish.tests.outcome.right), "wrong": len(finish.tests.outcome.wrong)}
			tested(task, folder, finish.tests)
		if untouched is False and changing and len(before) == 1 and next(iter(before)).lower().endswith((".py", ".pyw")):
			# What whoever opens it finds now, where the change made that another.
			was, shown = (purpose.inWindow(text) for text in (next(iter(before.values())), accessible.read(os.path.join(folder, next(iter(before))))))
			parts[2:2] = [shown] if shown and shown != was else []
		if builds and picked is None and data.get("files"):
			# What whoever opens it finds, read from the program itself, and what the model worked out for it.
			own = [path for path in gooserun.sourcesOf(folder) if not gooserun.ours(path)]
			shown = purpose.inWindow(accessible.read(own[0])) if len(own) == 1 and own[0].lower().endswith((".py", ".pyw")) else ""
			parts[2:2] = [part for part in (shown, f"Your model works it out so: {meant.how}" if meant is not None and meant.how else "") if part]
		if lacks and data.get("files"):
			parts[2:2] = [libraries.wrote(lacks)]
		if handed and handed["after"] is not None:
			parts.append(handed["after"]())
		nothing = fresh and out.finished and building.stateOf(folder) == begun
		if nothing:
			# Never "finished" where there is no program, and nothing of what the model only talked about.
			parts = [goose.nothingWritten(access["rounds"], bool(out.declined), out.outside)]
		if untouched and out.reason != "stuck":
			# Never "finished" where a change was asked for and there is none.
			parts = [goose.unchanged(access["rounds"])]
			if out.answer and goose.handsBack(out.answer):
				# The user is not sent to look for files, and no question of the model's stands in for the work: what it said is kept to be read (NVDA+Alt+C, Last task).
				task.emit(DETAIL, "Goose's model said at the end: " + out.answer)
				out.answer = ""
		if out.reason == "stuck":
			# Why it was stopped, and never the text it wrote over and over.
			parts = [goose.stillStuck(out.detail, access["loops"], model, building.stateOf(folder) != begun)] + parts[1:]
			out.answer = ""
		if handed is None:
			if out.reason == "enough":
				out.answer = access["told"] or ""  # the last round was over once its file was written
			# What the model says it changed is passed on only from a round in which something was written.
			if untouched and goose.claims(out.answer):
				out.answer = ""  # it is said above that nothing was changed
			elif not nothing and building.stateOf(folder) == begun and goose.claims(out.answer):
				out.answer = ""
				parts.append("Goose's model said that it changed something, but it wrote nothing.")
			elif not access["wrote"] and goose.claims(out.answer):
				out.answer = access["told"] or ""
			out.answer = goose.spoken(out.answer)
			if finish is not None and finish.path and not console:
				out.answer = goose.withoutCommands(out.answer)
		if out.answer and not nothing:
			# A line without a stop at its end, such as a command to type, does not run into the next one when it is spoken.
			parts.append("Goose's model says: " + re.sub(r"(?<=[^\s.,:;!?])\n\n", ".\n\n", chatsend.plainText(out.answer)))
		if reader:
			# Where the script is, what was not done, and how it is put into its screen reader, as that one's own guide has it.
			parts.append(readerscripts.after(reader, folder, readerscripts.problems(reader, folder)))
		if placed or leftOut:
			parts.append(attachedFiles.after(placed, leftOut))
			data["attached"] = [item.name for item in placed]
		if handed and handed["plain"]:
			data["ran"] = list(out.ran)
		if handed and handed["plain"] and out.finished and out.answer:
			# The user was told at the start that their model does it: what came out comes first, as it is.
			parts = [parts[-1].partition(": ")[2]] + (parts[1:-1] if data.get("files") else [])
		if task.cancel.is_set():
			# Stopped with NVDA+Alt+X: the request ends here, so what was done until then is said first.
			task.emit(TALK, " ".join(part for part in parts if part))
			task.check()
		if out.reason in ("gone", "failed", "mode"):
			raise ToolError(" ".join(parts), data)
		return Result(" ".join(part for part in parts if part), data, changed=[folder] if data.get("files") else ())

	def compileIt(task, wish):
		"""A program built into a finished one: a project of the user's, the one worked on last, or a source file they named."""
		path = wish.get("path") or (fileNamed(task, wish["file"]) if wish.get("file") else "")
		if path:
			if not os.path.isfile(path):
				raise ToolError(namedpath.notThere(namedpath.Named(path, "", "")))
			folder = next((folder for folder, _facts in home.projects() if os.path.normcase(os.path.realpath(path)).startswith(os.path.normcase(os.path.realpath(folder)) + os.sep)), None)
			if folder is None:
				# A file of its own is built in a project made for it, from a copy: its own folder stays as it is.
				stem, number = goose.projectName(os.path.splitext(os.path.basename(path))[0]) or "Program", 2
				name = stem
				while os.path.lexists(os.path.join(bridge.root(), name)):
					name, number = f"{stem} {number}", number + 1
				folder, said = bridge.make(name)
				task.emit(TALK, said)
				ending = os.path.splitext(path)[1].lower()
				beside = [item for item in os.listdir(os.path.dirname(path)) if languages.COMPILED.get(os.path.splitext(item)[1].lower()) == languages.COMPILED.get(ending) or os.path.splitext(item)[1].lower() in (".h", ".hpp")]
				for item in ([os.path.basename(path)] if len(beside) > MAX_BESIDE else set(beside) | {os.path.basename(path)}):
					shutil.copy2(os.path.join(os.path.dirname(path), item), os.path.join(folder, item))
		else:
			folder = (coding()[0] if wish.get("last") and coding() else pick(wish.get("project") or "", "Which project do you want compiled?"))[0]
		named = rightName(folder)
		if named:
			task.emit(TALK, f"The program was in a file called {named[0]}. VisionClaw named it {named[1]}.")
		facts = home.data()["projects"].get(folder) or {}
		kept = facts.get("language") or languages.ofFiles(gooserun.sourcesOf(folder))
		if not kept:
			raise ToolError(f"The project {nameOf(folder)} holds no program that can be compiled. A web page or a PowerShell program needs no compiling. To run it, say: run my {nameOf(folder)} program.")
		started, said = time.time(), str(wish.get("what") or "")
		wants = about(said, nameOf(folder))
		target, installer = building.windowsWanted(wants) or facts.get("windows") or "", bool(wish.get("install")) or building.installerWanted(wants) or bool(facts.get("installer"))
		was = kept[0]
		kit, target = kitFor(task, "", kept, target)
		if kit.ident != was:
			# The Windows asked for needs another language: that is a task of its own for Goose, in the same project.
			home.remember(folder, windows=target, installer=installer, language=[kit.ident, kit.name])
			return run(task, f"Write the program of this project again in {kit.name}, so that it does exactly the same, and delete the files of the old one.", project=nameOf(folder))
		console, linux = building.consoleWanted(wants), building.linuxWanted(wants) or str(facts.get("linux") or "")
		console = bool(facts.get("console")) if console is None else console
		home.remember(folder, windows=target, installer=installer, console=console, linux=linux)
		try:
			# A project from before VisionClaw built programs by itself: git is told that the folder dist is no part of its record.
			if bridge.git() is not None and bridge.git().isProject(folder):
				bridge.git().init(folder, task.cancel)
		except gitjobs.GitError as e:
			debuglog.log("goose", f"Git could not be told of the finished programs: {e}")
		finish = Finish(folder, kit, target, installer, wanted=True, console=console, linux="only" if host.LINUX else "too" if linux == "only" and not building.linuxWanted(wants) else linux)
		fault = _job(plugin, task, f"building {nameOf(folder)}", "Building the finished program", lambda job: finish.build(
			task, lambda step: (job.now(step) if job is not None else None, task.emit(TALK, step))))
		if finish.path or not fault and finish.why != "VisionClaw knows no way to build it by itself":
			lead = finish.text()
			if finish.path and wish.get("run"):
				task.emit(TALK, lead)
				return runProgram(task, f"run my {nameOf(folder)} program")
			if finish.path and wish.get("install") and finish.setup:
				task.emit(TALK, lead)
				before = onMain(computertools.frontNow)
				try:
					terminal.start([host.program("bash"), finish.setup], folder) if host.LINUX else computertools.shellOpen(finish.setup)
				except OSError as e:
					raise ToolError(f"The installer {finish.setup} did not open: {e}")
				_changed, front = readback.openedText(before, computertools.watchFront(before, onMain, task.cancel))
				return Result(f"VisionClaw opened the installer of your {nameOf(folder)} program, which asks you whether to install it. {front}", {"finished": finish.setup})
			if not finish.path:
				raise ToolError(lead)
			return Result(lead, {"finished": finish.setup or finish.path})
		mine = f"compile the project {nameOf(folder)}"
		if not goosebridge.free():
			mustAgree(f"Have Goose compile the project {nameOf(folder)}, in {folder}, into a finished program? It is written in {kept[1]}. Every command is still asked about by the setting for Goose.")
		if fault:
			return run(task, mine, {"folder": folder, "what": fault, "shown": mine, "again": None, "after": None, "enough": None, "plain": False, "kit": kit, "finish": finish})
		out = run(task, mine, {"folder": folder, "what": languages.compileTask(kit.ident, kit.name), "shown": mine, "again": None, "after": None, "enough": None, "plain": False, "kit": kit})
		apk = os.path.join(folder, "build", "app.apk")
		made = [item.path for item in gooserun.built(folder) if gooserun.isBuilt(item.path) and os.path.getmtime(item.path) >= started]
		if kit.ident == languages.ANDROID and os.path.isfile(apk) and os.path.getmtime(apk) >= started:
			lead = languages.onPhone(folder)
		elif made:
			lead = languages.finished(max(made, key=os.path.getmtime))
			if wish.get("run"):
				task.emit(TALK, lead)
				return runProgram(task, f"run my {nameOf(folder)} program")
			lead += f" To run it, say: run my {nameOf(folder)} program."
		else:
			lead = "No finished program was there when VisionClaw looked, so it was not compiled."
		return Result(f"{lead} {out}", getattr(out, "data", None))

	# --- A finished program run ---

	def python(folder):
		"""The Python that runs a project's programs: the project's own, else the one Windows finds, seen to be one."""
		path = pythonFor(folder)
		if path:
			return path
		raise ToolError("The program is written in Python, and Python is not on this computer. Nothing was run. Python is free, from python.org.")

	def starter(program, folder):
		"""What starts a program, as a list: its language's own program where it needs one, then its file."""
		ending = os.path.splitext(program.path)[1].lower()
		if ending in gooserun.PYTHON:
			return [python(folder), program.path]
		if gooserun.isBuilt(program.path):
			return [host.program("bash"), program.path] if ending == ".sh" else [program.path]
		tool, language = ("java", "Java") if ending == ".java" else ("node", "Node.js")
		path = tongues.look(tool)
		if not path:
			raise ToolError(f"{program.name} is written for {language}, and {language} is not on this computer. Nothing was run.")
		return [path] + ([accessible.JAVA_BRIDGE] if program.kind == gooserun.WINDOW else []) + ["-cp", os.path.join(folder, "build"), program.main] if ending == ".java" else [path, program.path]

	def mendAll(folder):
		"""What plain code can put right for certain in the Python files of a project, put right. Returns whether anything was."""
		files = [os.path.relpath(path, folder) for path in gooserun.files(folder) if path.lower().endswith((".py", ".pyw"))]
		return any([goose.mend(folder, {"path": file}) for file in files])

	def inWindow(task, program, folder, name, given=(), again=False):
		"""A program with a window of its own, or one that waits for typing: started, and what is in front then. One that stops or shows no window is
		corrected where plain code can for certain, and started once more (again)."""
		command = starter(program, folder)
		env = dict(psrun.childEnvironment(), PYTHONDONTWRITEBYTECODE="1")
		before = onMain(computertools.frontNow)
		typed = program.kind == gooserun.TYPED
		try:
			child = terminal.start(gooserun.kept(command, given, pythonFor(folder)), folder, env) if typed and host.LINUX else subprocess.Popen(
				(gooserun.kept(command, given, pythonFor(folder)) if typed else [*command, *given]), cwd=folder, env=env, close_fds=True,
				**({"creationflags": CREATE_NEW_CONSOLE} if typed else {
					"creationflags": host.flags(psrun.CREATE_NO_WINDOW), "stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.PIPE}))
		except OSError as e:
			raise ToolError(f"{program.name} did not start: {e}")
		wrote = []
		if not typed:
			def read():
				# Read for as long as the program runs, so that it never waits for room; only the end is kept.
				for line in iter(child.stderr.readline, b""):
					wrote.append(line)
					del wrote[:-60]
			reader = threading.Thread(target=read, name="visionClaw-program", daemon=True)
			reader.start()
		changed, said = readback.openedText(before, computertools.watchFront(before, onMain, task.cancel))
		if not typed and not changed:
			until = time.monotonic() + START_SECONDS
			while child.poll() is None and time.monotonic() < until and not task.cancel.is_set():
				task.cancel.wait(0.2)
		if child.poll() is not None and not typed:
			reader.join(2)
			done = psrun.Done()
			done.exit, done.err = child.returncode, b"".join(wrote).decode("utf-8", "replace")
			source = program.path.lower().endswith((".py", ".pyw"))
			debuglog.log("goose", f"{program.name} ended with {done.exit} and no window was seen. {done.err[-1500:]}")
			if name and source and not again and mendAll(folder):
				task.emit(TALK, f"{program.saying()} " + ("stopped with an error." if done.exit else "ended, and no window of it came up.") + " VisionClaw corrected that in it by itself, and starts it once more.")
				return inWindow(task, program, folder, name, given, True)
			if done.exit:
				raise ToolError(gooserun.outcome(program, done, name, 0))
			if source:
				raise ToolError(gooserun.noWindow(program, name))
			return f"{program.saying()} started and has ended already, without an error. VisionClaw saw no window of it."
		return f"{program.saying()} is running. {said} " + (
			"Its words and your typing are in that window. When it has ended, Enter closes the window." if typed else ("Alt+Tab goes between it and your other windows. " + (
				inFront(task, name, folder, program.path) if changed else "")).strip())

	def inFront(task, name, folder="", path=""):
		"""What NVDA itself finds of the names in a program's window that just came up, or "". Only looks, and never fails what ran."""
		task.cancel.wait(SETTLE_SECONDS)
		try:
			from . import accesstools
			counted = accesstools.namesNow(task)
			if name:
				# "Ask Goose to make my ... project accessible" then knows of it too.
				home.remember(folder, seen=[list(counted), os.path.relpath(path, folder)])
			return accessible.windowText(*counted, name)
		except Exception as e:
			task.check()
			debuglog.error("goose", "The controls of the program's window could not be read", e)
			return ""

	def nameOf(folder):
		return str((home.data()["projects"].get(folder) or {}).get("name") or os.path.basename(folder))

	def fileNamed(task, file):
		"""The whole path of a program's file named without its project or folder: in the user's projects first, then in their own
		folders. The user chooses among several."""
		found = [item.path for folder, _facts in home.projects() for item in gooserun.find(folder, file)]
		if not found:
			found = computertools.filesNamed(os.path.basename(file.replace("/", os.sep)), task.cancel)
		if not found:
			raise ToolError(f"There is no file called {file} in your coding projects or your own folders. Nothing was run.")
		if len(found) == 1:
			return found[0]
		choices = found[:OFFERED] + ["None of these"]
		index = plugin.clawAsk(f"There are {len(found)} files called {file}. Which one do you want to run?", choices)
		if index is None or not 0 <= index < len(choices) - 1:
			raise ToolError("You chose none, so nothing was run.")
		return found[index]

	def lookedFor(task, folder, name, file=""):
		"""The program of a project where none is found by its name: in a file nobody would take for a program, as source that was never built, or under another name than the user said. A list as gooserun.find gives."""
		named = rightName(folder)
		if named:
			task.emit(TALK, f"The program was in a file called {named[0]}. VisionClaw named it {named[1]}, so that it can be run.")
			# It went past everything that reads a new program: what plain code corrects by itself, it corrects now.
			mendAll(folder)
			if accessible.correct(folder, accessible.problems(folder)):
				task.emit(TALK, "VisionClaw corrected by itself what stood in a screen reader's way in it.")
		found = gooserun.find(folder, "", name)
		if not found and gooserun.sourcesOf(folder):
			task.emit(TALK, f"The program of {name} was not built yet. VisionClaw builds it now.")
			compileIt(task, {"project": name, "what": ""})
			found = gooserun.find(folder, "", name)
		if found and file:
			if len(found) != 1:
				return []
			if plugin.clawAsk(f"There is no file called {file} in the project {name}. Run {found[0].name} instead?", [gooserun.YES, gooserun.NO]) != 0:
				raise ToolError("You said no, so nothing was run.")
		return found

	def withLibraries(task, program, folder, name):
		"""A Python program whose library is no longer here: its finished program, which has the library inside, or the program itself once the library is installed again after a question."""
		texts = {os.path.relpath(path, folder): accessible.read(path) for path in gooserun.sourcesOf(folder) if os.path.splitext(path)[1].lower() in gooserun.PYTHON}
		which = starter(program, folder)[0]
		lacking = make.libraries.lacks(which, sorted(libraries.imported(texts)), cancel=task.cancel)
		if not lacking:
			return program
		made = "" if host.LINUX else building.finished(folder, name, languages.PYTHON)  # there it is the script that starts this very source
		if made:
			inside = gooserun.programOf(made, folder)
			inside.called, inside.kind = program.called or inside.called, program.kind if program.kind == gooserun.WINDOW or not building.wrapped(made) else gooserun.WINDOW
			debuglog.log("goose", f"{lacking} is not here, so the finished program is run: {made}")
			return inside
		why = make.libraries.need(which, lacking, cancel=task.cancel, say=lambda text: task.emit(TALK, text), asked=True, request=scrub.request(str(getattr(task, "request", "") or name)))
		if why:
			raise ToolError(f"Your {name} program needs {uninstall.listed(libraries.projectOf(one) for one in lacking)}, which is not on this computer, so it was not started.")
		return program

	def runProgram(task, asked):
		wanted = wished(task, asked, goose.RUN)
		path = wanted.get("path") or ""
		if wanted.get("file") and not wanted.get("project"):
			path = fileNamed(task, wanted["file"])
		if path:
			# Exactly the file the user named, whether it lies in a project or not.
			if not os.path.isfile(path):
				raise ToolError(namedpath.notThere(namedpath.Named(path, "", "")))
			folder, facts = next((
				(folder, facts) for folder, facts in home.projects() if os.path.normcase(os.path.realpath(path)).startswith(os.path.normcase(os.path.realpath(folder)) + os.sep)),
				(os.path.dirname(path), None))
			name, found = nameOf(folder) if facts is not None else "", [gooserun.programOf(path, folder)]
		else:
			folder, facts = coding()[0] if wanted.get("last") and coding() else pick(wanted.get("project") or "", "Which project's program do you want to run?")
			name = nameOf(folder)
			if not computertools.insideOwn(folder, computertools.userFolders()):
				raise ToolError(f"{folder} is not in one of your own folders, so VisionClaw runs nothing there.")
			found = gooserun.find(folder, wanted.get("file") or "", name)
			if not found and os.path.isfile(os.path.join(folder, "build", "app.apk")):
				return "An Android app cannot run on this computer. " + languages.onPhone(folder)
			if not found:
				# The owner, 2026-12-24: "it must look for the needed program to run".
				found = lookedFor(task, folder, name, wanted.get("file") or "")
		given = [part.strip("\"") for part in re.findall(r"\"[^\"]*\"|\S+", wanted.get("given") or "")]
		if not found:
			if wanted.get("file"):
				raise ToolError(f"There is no file called {wanted['file']} in the project {name}. Nothing was run.")
			# An answer, not a step that did not work: trying it again would find nothing either.
			return (
				f"Nothing was run: the project {name} has no program yet that VisionClaw can run. To go on with what you asked for there, say: tell Goose to continue. "
				"To have something else written, say: ask Goose to, and what you want.")
		program = found[0]
		if len(found) > 1:
			choices = [item.name + (f": {item.about}" if item.about else "") for item in found[:gooserun.OFFERED]] + ["Stop"]
			index = plugin.clawAsk(f"The project {name} has {len(found)} programs. Which one do you want to run?", choices)
			if index is None or not 0 <= index < len(choices) - 1:
				raise ToolError("You chose none, so nothing was run.")
			program = found[index]
		elif not path and not wanted.get("file"):
			program.called = f"Your {name} program"
		if facts is not None and os.path.splitext(program.path)[1].lower() in gooserun.PYTHON and make.libraries is not None:
			program = withLibraries(task, program, folder, name)
		around = ""
		if program.kind in (gooserun.TYPED, gooserun.SAYS) and facts is not None and not given:
			# What waits for typing runs in its finished window, where every new line is said, and not in Windows' console; what only says something is said in the
			# answer, and is opened in that window where the words ask for it.
			made = building.finished(folder, name, (facts.get("language") or languages.ofFiles(gooserun.sourcesOf(folder)) or [""])[0])
			around = made if made and building.wrapped(made) else ""
			if around and (program.kind == gooserun.TYPED or wanted.get("window")):
				called, program = program.called, gooserun.programOf(made, folder)
				program.called, program.kind = called, gooserun.WINDOW
		if program.kind == gooserun.SCRIPT:
			# A PowerShell script goes the one way every script goes: checked, said in plain words, asked about, run.
			with open(program.path, encoding="utf-8-sig", errors="replace") as f:
				out = powershelltools.flowFor(plugin, mustAgree).attempt(task, f.read(), _words(task, asked))
			return f"{program.name}: {out.text}" if out.worked else Result(f"{program.name}: {out.text}")
		if facts is None:
			# A file in no project is asked about every time.
			if plugin.clawAsk(gooserun.question(program, "", folder, " ".join(given)), [gooserun.YES, gooserun.NO]) != 0:
				return "You said no, so nothing was run."
		else:
			mark, runs = gooserun.mark(folder), dict(facts.get("runs") or {})
			# Where the user lets Goose's work run by itself (the setting gooseAsk, "free"), a program of their own project runs at once too:
			# "just do it. then give user the results" (the owner, 2026-12-22).
			if (given or runs.get(program.name) != mark) and not goosebridge.free():
				choices = [gooserun.YES, gooserun.ALWAYS, gooserun.NO] if not given else [gooserun.YES, gooserun.NO]
				index = plugin.clawAsk(gooserun.question(program, name, folder, " ".join(given)), choices)
				if index is None or not 0 <= index < len(choices) - 1:
					return "You said no, so nothing was run."
				runs[program.name] = mark if index == 1 else runs.get(program.name, "")
			home.remember(folder, runs={key: kept for key, kept in runs.items() if kept})
		if program.kind == gooserun.PAGE:
			before = onMain(computertools.frontNow)
			try:
				computertools.shellOpen(program.path)
			except OSError as e:
				raise ToolError(f"{program.name} did not open: {e}")
			_changed, said = readback.openedText(before, computertools.watchFront(before, onMain, task.cancel))
			return f"{program.name} was handed to your web browser. {said}"
		if program.kind in (gooserun.TYPED, gooserun.WINDOW):
			return inWindow(task, program, folder, name, given)
		command = starter(program, folder)
		seconds = powershelltools.timeout()
		done = _job(plugin, task, f"running {program.name}", "Waiting for the program to end", lambda _job_: psrun.native(
			command[0], [*command[1:], *given], cancel=task.cancel, timeout=seconds, cwd=folder,
			env=dict(psrun.childEnvironment(), PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")))
		said = gooserun.outcome(program, done, name, seconds)
		if done.ended == psrun.STOPPED:
			task.emit(TALK, said)
			task.check()
		data = {"exit": done.exit, "ended": done.ended, "asWritten": True}
		if done.ended or done.exit:
			raise ToolError(said, data)
		return Result(said + (f"\n\n{gooserun.opens(name)}" if around else ""), data)

	def testProgram(task, asked):
		"""A program of the user's tested when they ask for it, or what the last test found handed to Goose."""
		wanted = wished(task, asked, goose.TEST)
		folder, facts = coding()[0] if wanted.get("last") and coding() else pick(wanted.get("project") or "", "Which project's program do you mean?")
		name = nameOf(folder)
		if not computertools.insideOwn(folder, computertools.userFolders()):
			raise ToolError(f"{folder} is not in one of your own folders, so VisionClaw runs nothing there.")
		if wanted.get("fix"):
			found = [str(item) for item in facts.get("found") or ()]
			if not found:
				return f"The last test of your {name} program found nothing that is wrong. To test it again, say: test my {name} program."
			return run(task, "Correct this in the program, which a test of it found, and change nothing else:\n" + "\n".join("- " + item for item in found), project=name)
		if not gooserun.sourcesOf(folder):
			return f"Nothing was tested: the project {name} has no program yet. To go on with what you asked for there, say: tell Goose to continue."
		ident = (facts.get("language") or languages.ofFiles(gooserun.sourcesOf(folder)) or [""])[0]
		words = str((facts.get("last") or {}).get("what") or facts.get("about") or name) if not facts.get("about") else f"a program for this: {facts['about']}"
		tests = testsOf(task, folder, words, rounds=0) or programtests.Tests(
			lambda: prover.Prover(tongues.look, lambda: os.path.join(plugin.dataDir, "work"), make._framework), folder, words, "", bridge.asker(task), mayTest(task), facts.get("checks") or (), rounds=0)
		built = programtests.finishedOf(folder, ident, building.finished(folder, name, ident))
		_job(plugin, task, f"testing {name}", "Testing the program where nobody sees it", lambda job: tests.round(ident, name, built, lambda step: task.emit(TALK, step), task.cancel))
		if not tests.ran:
			return "You said no, so nothing was tested."
		tested(task, folder, tests)
		return Result(tests.text(name), {"wrong": len(tests.outcome.wrong)})

	# --- What changed, and the way back ---

	def last(name, asking):
		# With no project named, the one Goose changed last is meant; the answer, and the question before anything is put back, name it.
		changed = [] if name else [item for item in home.projects() if isinstance(item[1].get("last"), dict) and item[1]["last"].get("before")]
		folder, facts = changed[0] if changed else pick(name, asking)
		kept = facts.get("last") if isinstance(facts.get("last"), dict) else {}
		return folder, facts, kept

	def whatChanged(task, asked):
		git = needGit()
		folder, facts, kept = last(wished(task, asked, goose.CHANGES).get("project") or "", "Which project do you mean?")
		if not kept.get("before"):
			return f"Goose has changed nothing in the project {facts.get('name')} yet."
		try:
			changed = git.changedSince(folder, kept["before"], task.cancel)
		except gitjobs.GitError as e:
			raise ToolError(str(e))
		return f"In the project {facts.get('name')}, since before the task: {kept.get('what', '').rstrip('.')}. " + changed.text()

	def restore(folder, facts, to, now, why, question):
		"""Put a project back to one of its points after a question; what is there now is kept first."""
		git = needGit()
		try:
			back = git.changedSince(folder, to)
			if not back:
				return f"The project {facts.get('name')} is already as it was then, so nothing was changed."
			own = git.changedSince(folder, now) if now else None
			mustAgree(
				question + " " + _putBack(back) + (
					" You or a program changed the folder since then too, and that goes back as well: " + own.text() if own else "")
				+ " What is there now is kept, and \"bring back what I undid\" brings it back.")
			_told, aside = git.restore(folder, to, why)
		except gitjobs.GitError as e:
			raise ToolError(str(e))
		return aside

	def undoIt(folder, facts, kept):
		aside = restore(
			folder, facts, kept["before"], kept.get("after") or "", "Before undoing what Goose did",
			f"Put the project {facts.get('name')} back as it was before the task: {str(kept.get('what') or '').rstrip('.')}?")
		if aside.startswith("The project"):
			return aside
		home.remember(folder, aside=aside)
		home.undone(folder, kept.get("what"))
		# The finished program was built from what is undone now, and is made again from the source at any time.
		gone = building.products(folder, nameOf(folder))
		for path in gone:
			_delete(path)
		try:
			os.rmdir(os.path.join(folder, building.DIST))
		except OSError:
			pass
		return f"The project {facts.get('name')} is as it was before that task; the folder was read again and is the same. To have the work back, say: bring back what I undid." + (
			f" The finished program built from it is gone too. To have one of what is there now, say: compile my {nameOf(folder)} program." if gone and gooserun.sourcesOf(folder) else "")

	def undo(task, asked):
		wish = wished(task, asked, goose.UNDO)
		folder, facts, kept = last(wish.get("project") or "", "Which project do you mean?")
		if wish.get("again"):
			aside = str(facts.get("aside") or "")
			if not aside:
				return f"Nothing was undone in the project {facts.get('name')}, so there is nothing to bring back."
			said = restore(folder, facts, aside, "", "Before bringing back what was undone", f"Bring back what was undone in the project {facts.get('name')}?")
			if said.startswith("The project"):
				return said
			home.remember(folder, aside="")
			home.undone(folder, kept.get("what"), False)
			return f"What was undone in the project {facts.get('name')} is back; the folder was read again and is the same as then."
		if not kept.get("before"):
			return f"Goose has changed nothing in the project {facts.get('name')} that VisionClaw could put back."
		said = undoIt(folder, facts, kept)
		for change in plugin.changes.pending():
			if change.get("setting") == CHANGE + folder and change.get("old") == kept["before"]:
				plugin.changes.markUndone(change)
				break
		return said

	def undoChange(change):
		"""For "undo that" (nvdatools.undoChange): one recorded task of Goose's."""
		folder = str(change.get("setting") or "")[len(CHANGE):]
		if folder.startswith(HINT):
			return undoHint(change, folder[len(HINT):])
		facts = home.data()["projects"].get(folder)
		if not os.path.isdir(folder) or not isinstance(facts, dict):
			raise ToolError(f"The project folder {folder} is not there any more, so nothing can be put back.")
		return undoIt(folder, facts, {"before": change.get("old"), "after": change.get("new"), "what": change.get("request")})

	def keep(task, asked):
		git = needGit()
		folder, facts, kept = last(wished(task, asked, goose.KEEP).get("project") or "", "Which project do you mean?")
		name = " ".join(str(kept.get("what") or "Work with Goose").split())[:72]
		confirm(f"Keep the work in the project {facts.get('name')} in Git's record, under the name: {name}?")
		try:
			did = git.keep(folder, name[:1].upper() + name[1:], cancel=task.cancel)
		except gitjobs.GitError as e:
			raise ToolError(str(e))
		return f"The work in the project {facts.get('name')} is kept, under the name: {name}." if did else f"Everything in the project {facts.get('name')} is kept already."

	# --- What Goose is always to know ---

	def hintsOf(wish):
		"""(the project's folder or "", its name or "", the file with the hints a request is about)."""
		if not wish.get("project"):
			return "", "", home.hintsFile()
		folder, facts = pick(wish["project"])
		return folder, str(facts.get("name") or os.path.basename(folder)), home.hintsFile(folder)

	def ownText(path):
		return goosehints.split(goosehints.read(path))[1]

	def ownHints(path):
		return goosehints.items(ownText(path))

	def hints(task, asked):
		wish = wished(task, asked, goose.HINTS)
		folder, name, path = hintsOf(wish)
		mistakes = sum(len(there) for there in (home.data().get("mistakes") or {}).values())
		facts = home.data()["projects"].get(folder) or {}
		return goosehints.told(name, ownHints(path) if folder else (), ownHints(home.hintsFile()), facts.get("notes") or (), mistakes)

	def putHints(path, text):
		"""Write the file with the hints and read it back."""
		try:
			held = goosehints.put(path, text)
		except OSError as e:
			raise ToolError(f"The hints could not be written: {e}. Nothing was changed.")
		if not held:
			raise ToolError(f"The hints were written to {path}, but when VisionClaw read them again they were not as they should be.")

	def hint(task, asked):
		wish = wished(task, asked, goose.HINT)
		if wish.get("which") == "mistakes":
			kept = home.data().get("mistakes") or {}
			if not any(kept.values()):
				return "VisionClaw keeps no mistake that came up in programs here, so there was nothing to forget."
			confirm(f"Forget the {sum(len(there) for there in kept.values())} mistakes that came up in programs here? Goose is then no longer told to avoid them.")
			home.data()["mistakes"] = {}
			home.save()
			return "They are forgotten."
		if not wish.get("do"):
			raise ToolError("Say what Goose is always to know, such as: tell Goose to always use metric units in my, and the name of your project.")
		if not wish.get("project") and not home.present():
			needGoose(task)
		if wish["do"] == goosehints.FORGET and not wish.get("project") and wish.get("which") == "last":
			# With no project named, the hint that was given last is meant, wherever it stands.
			last = str(home.data().get("lastHint") or "")
			folder = next((folder for folder, _facts in home.projects() if home.hintsFile(folder) == last), "")
			wish = dict(wish, project=nameOf(folder)) if folder and ownHints(last) else wish
		folder, name, path = hintsOf(wish)
		where = f"in the project {name}" if folder else "in every project"
		text = goosehints.read(path)
		before, was = ownHints(path), ownText(path)
		if folder:
			git = bridge.git()
			if git is not None and git.isProject(folder):
				git.leaveOut(folder, goosehints.leftOut(folder))
		if wish["do"] == goosehints.OPEN:
			if not text:
				putHints(path, goosehints.compose(name, "", ()))
			front = onMain(computertools.frontNow)
			try:
				if host.LINUX:
					host.startfile(path)
				else:
					subprocess.Popen([os.path.join(os.environ.get("SystemRoot") or "C:\\Windows", "System32", "notepad.exe"), path], close_fds=True)
			except OSError as e:
				raise ToolError(f"The hints did not open: {e}")
			_changed, said = readback.openedText(front, computertools.watchFront(front, onMain, task.cancel))
			return f"The file with the hints {where} is handed to Notepad. {said} Write your own under the heading Your own hints, one to a line, and save with Control+S."
		if wish["do"] == goosehints.ADD:
			what = wish["what"]
			if scrub.clean(what) != what:
				raise ToolError("That looks as if it holds a password or a key, and hints are read by a model at every step, so it was not kept.")
			new = goosehints.withHint(text, what, name)
			if new is None:
				return f"Goose has that hint {where} already: {goosehints.shown(what)}."
			putHints(path, new)
			if what not in ownHints(path):
				raise ToolError(f"The hint is not in {path} as it should be, so it was not kept.")
			home.data()["lastHint"] = path
			home.save()
			plugin.changes.add(CHANGE + HINT + path, f"your hint for Goose {where}", was, ownText(path), "not there", goosehints.shown(what), _words(task, asked), more={"said": f"You gave Goose a hint {where}"})
			return Result(
				f"From the next task on, Goose keeps to this {where}: {goosehints.shown(what)}. " + (f"To have the program changed now, say: ask Goose to, and what you want, in my {name} project. " if folder else "")
				+ "To take the hint out again, say: undo that.", changed=[path])
		left, gone = goosehints.withoutHints(text, wish.get("which") or "last", name)
		if not gone:
			raise ToolError(f"You gave Goose no such hint {where}." + (" There are: " + " ".join(before) if before else ""))
		if len(gone) > 1:
			confirm(f"Take {len(gone)} hints for Goose out {where}? They are: {' '.join(gone)}")
		putHints(path, left)
		plugin.changes.add(CHANGE + HINT + path, f"your hints for Goose {where}", was, ownText(path), " ".join(before), "taken out", _words(task, asked), more={"said": f"You took a hint for Goose out {where}"})
		return Result(f"Taken out {where}: {' '.join(gone)} To have {'it' if len(gone) == 1 else 'them'} back, say: undo that.", changed=[path])

	def undoHint(change, path):
		"""For "undo that": the user's hints as they were before one was added or taken out."""
		text, old = goosehints.read(path), str(change.get("old") or "")
		if ownText(path) != str(change.get("new") or ""):
			raise ToolError("Your hints for Goose were changed since then, so nothing was put back. To hear them, say: read the hints for Goose.")
		folder = next((folder for folder, _facts in home.projects() if home.hintsFile(folder) == path), "")
		putHints(path, goosehints.compose(nameOf(folder) if folder else "", text, *goosehints.notesIn(text), own=old))
		plugin.changes.markUndone(change)
		return "Your hints for Goose are as they were before" + (f": {' '.join(goosehints.items(old))}" if old else ": there is none.")

	# --- GitHub ---

	def gh():
		if host.LINUX:
			return host.program("gh")
		for path in (
				shutil.which("gh", path=psrun.childEnvironment().get("PATH")), os.path.join(os.environ.get("ProgramFiles", ""), "GitHub CLI", "gh.exe"),
				os.path.join(os.environ.get("ProgramW6432", ""), "GitHub CLI", "gh.exe")):
			if path and os.path.isabs(path) and os.path.isfile(path):
				return path
		return ""

	def publish(task, asked):
		git = needGit()
		wish = wished(task, asked, goose.PUBLISH)
		folder, facts, kept = last(wish.get("project") or "", "Which project do you want on GitHub?")
		name = facts.get("name") or os.path.basename(folder)
		if not gh():
			install(task, goose.PACKAGES[goose.GH], goose.packageQuestion(goose.PACKAGES[goose.GH], goose.GH_WHY, psrun.uacWords()), lambda: bool(gh()))
		program = gh()
		signed = psrun.native(program, ["auth", "status", "--hostname", "github.com"], cancel=task.cancel, timeout=60)
		if signed.exit != 0:
			mustAgree(
				"You are not signed in to GitHub on this computer. Open GitHub's own sign-in in a command window? It shows a code of eight "
				"characters and asks you to press Enter; your browser then opens, where you sign in yourself and type the code. VisionClaw sees no password.")
			signIn = [program, "auth", "login", "--hostname", "github.com", "--git-protocol", "https", "--web"]
			if host.LINUX:
				try:
					terminal.start(signIn, os.path.expanduser("~"))
				except OSError as e:
					raise ToolError(f"No window was opened for the sign-in: {e}")
			else:
				subprocess.Popen(signIn, creationflags=CREATE_NEW_CONSOLE, cwd=os.path.expanduser("~"))
			return f"GitHub's sign-in is open in a window of its own. When it says that you are logged in, say again: publish my {name} project to GitHub."
		try:
			secret = git.secrets(folder)
			remote = git.remote(folder)
		except gitjobs.GitError as e:
			raise ToolError(str(e))
		if secret:
			raise ToolError(f"These files often hold a password or a key, so nothing was published: {', '.join(secret)}. Take them out of the project folder first, or have Goose name them in the file .gitignore.")
		public = bool(wish.get("public"))
		if remote:
			mustAgree(f"Send the newest work of the project {name} to {remote}? Whoever may see that place then sees it.")
		else:
			mustAgree(
				f"Put the project {name} on GitHub, in your own account, as a " + (
					"public place? Everybody on the internet can then see every file in it." if public else
					"private place? Only you, and whom you let in there, can see it."))
		repo = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-.") or "project"

		def work(_job_):
			git.keep(folder, " ".join(str(kept.get("what") or "Work with Goose").split())[:72], cancel=task.cancel)
			if remote:
				git.push(folder, cancel=task.cancel)
				return
			done = psrun.native(
				program, ["repo", "create", repo, "--public" if public else "--private", "--source", folder, "--remote", "origin", "--push"],
				cancel=task.cancel, timeout=GH_SECONDS, cwd=folder, env=dict(psrun.childEnvironment(), **git.quiet()))
			if done.exit != 0:
				first = next((line.strip() for line in str(done.err or "").splitlines() if line.strip()), "")
				raise ToolError("GitHub's program could not do it." + (f" It said: {first}" if first else ""))

		try:
			_job(plugin, task, "publishing the project", "Sending the project to GitHub", work)
			if remote:
				return f"The newest work of the project {name} was sent to {remote}."
			looked = psrun.native(program, ["repo", "view", "--json", "url,visibility"], cancel=task.cancel, timeout=60, cwd=folder)
			found = json.loads(looked.out) if looked.exit == 0 else {}
		except gitjobs.GitError as e:
			raise ToolError(str(e))
		except ValueError:
			found = {}
		if not found.get("url"):
			return f"GitHub's program said it was done, but VisionClaw could not look at the place afterwards, so this is not confirmed. The project is called {repo} there."
		return f"The project {name} is on GitHub, {str(found.get('visibility') or '').lower()}, at {found['url']}."

	plain = {"asked": asked}
	readWords = "it takes only the user's own words, which plain code reads; what it finds is asked about with every fact"
	add(goose.SETUP, "install Goose, the AI agent that writes programs, and set it up with VisionClaw's own model, after questions",
		setup, plain, changes=True, title="Setting up Goose", tell=VERBATIM, readback=FILE, precheck=notChosen(readWords))
	add(goose.INFO, "say whether Goose is on this computer, how it is set and which coding projects there are",
		info, plain, looks=True, title="Looking at Goose", tell=VERBATIM)
	add(goose.UPDATE, "look on GitHub for a newer Goose, from the fork or the original project as the user chooses, and put it in place after a question",
		update, plain, changes=True, title="Looking for a newer Goose", tell=VERBATIM, readback=FILE, precheck=notChosen(readWords))
	add(goose.REMOVE, "remove Goose from this computer, after a question",
		remove, plain, changes=True, title="Removing Goose", tell=VERBATIM, readback=FILE, precheck=notChosen(readWords))
	add(goose.OPEN, "open Goose's own window",
		openGoose, plain, changes=True, title="Opening Goose", tell=VERBATIM, readback=STATE, precheck=notChosen(readWords))
	add(goose.PROJECT, "make a new coding project folder for Goose, after a question",
		project, plain, changes=True, title="Making a coding project", tell=VERBATIM, readback=FILE, precheck=notChosen(readWords))
	add(goose.TASK, "hand a coding task to Goose and follow it to the end, after a question",
		run, plain, changes=True, title="Handing the task to Goose", tell=VERBATIM, readback=FILE, precheck=notChosen(readWords))
	add(goose.RUN, "run the finished program of one of the user's coding projects, after a question, and say what it says",
		runProgram, plain, changes=True, title="Running the program", tell=VERBATIM, readback=STATE, precheck=notChosen(readWords))
	add(goose.TEST, "test the program of one of the user's coding projects where nobody sees it, and say what is right and what is wrong, or have Goose correct what the last test found",
		testProgram, plain, changes=True, title="Testing the program", tell=VERBATIM, readback=STATE, precheck=notChosen(readWords))
	add(goose.HINTS, "read out what the user asked Goose always to know, in one coding project or in every one",
		hints, plain, looks=True, title="Looking at the hints for Goose", tell=VERBATIM)
	add(goose.HINT, "keep something Goose is always to know, in one coding project or in every one, or take it out again",
		hint, plain, changes=True, title="Changing the hints for Goose", tell=VERBATIM, readback=FILE, precheck=notChosen(readWords))
	add(goose.CHANGES, "say which files Goose made, changed or took away in a coding project",
		whatChanged, plain, looks=True, title="Looking at what Goose changed", tell=VERBATIM)
	add(goose.UNDO, "put a coding project back as it was before Goose's last task, after a question, or bring back what was undone",
		undo, plain, changes=True, title="Putting the project back", tell=VERBATIM, readback=FILE, precheck=notChosen(readWords))
	add(goose.KEEP, "keep the work in a coding project in Git's record",
		keep, plain, changes=True, title="Keeping the work", tell=VERBATIM, readback=FILE, precheck=notChosen(readWords))
	add(goose.PUBLISH, "put a coding project on the user's own GitHub, after a question",
		publish, plain, changes=True, title="Publishing the project", tell=VERBATIM, readback=STATE, precheck=notChosen(readWords))


def _number(version):
	return tuple(int(part) for part in re.findall(r"\d+", str(version or ""))[:4])


def _putBack(back):
	"""What going back does, from the difference between the point and the folder now, read the other way round."""
	parts = []
	for items, what in ((back.told(back.new), "goes away"), (back.told(back.gone), "comes back"), (back.told(back.changed), "gets back what it held")):
		if items:
			names = ", ".join(path for path, _in, _out in items)
			parts.append(f"{names}: " + (what if len(items) == 1 else {"goes away": "go away", "comes back": "come back", "gets back what it held": "get back what they held"}[what]) + ".")
	return " ".join(parts)
