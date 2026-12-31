# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - native deep-query helpers as the user meets them (docs/skillschain.md, Part 10; Phase 8b of the plan).
# The owner said on 2026-11-20: "user gives permission to write deep query c++ helpers for mostly nvda, for visionclaw
# if needed, skills for visionclaw, such skills must only be used as a last resort to improve accessibility."
#
#   native_look    run one of VisionClaw's native helpers on the window in front, after a question; only looks
#   native_info    say which native helpers VisionClaw has, what each looks at, and how to remove one; only looks
#   native_remove  remove a helper, or all of them, after a question; or turn one back on
#   native_build   have the model for hard cases write a new helper's own lines and build it, after three questions
#
# Each is the tool of a kind of request that plain code reads from the user's own words (claw/lastresort.wish). A
# helper is VisionClaw's last resort: the gate of claw/lastresort.py must be open (the user's own words ask for a
# helper, or every simpler way was tried for this program and none helped), and whatever is run or built is asked
# about EVERY time, whatever the settings say. The work is in claw/native.py (which program is run, what it found,
# the list, removal) and claw/nativebuild.py (a helper written and built here, link by link). This file hands them
# what NVDA has: the window in front, the asking, the board of jobs, the runner, the model for hard cases, the
# program's access notes.
#
# Nothing here runs or builds anything by itself: never at start-up, never after an error, never because a model or
# a text that was fetched named a helper.
#
# The owner said on 2026-11-21, while this was built: "don't modify nvda itself, I want everything inside of the
# addon", and: "don't touch nvda itself with any c++ code. if you make a c++ helper, everything must be in the
# visionclaw addon itself." So every file of a helper is a file of the add-on (its folder native, and its own data
# folder for what is built here); nothing is written to NVDA's folders, built into NVDA or its helper, or loaded
# into NVDA's process; and a helper never looks at a window of NVDA itself, VisionClaw's own windows included.

import os

import addonHandler
import api
import config

from . import guidetools, psrun
from .claw import busy, debuglog, hardcase, host, lastresort, native, nativebuild
from .claw.catalog import CODER
from .claw.llm import LLM, MEDIUM
from .claw.tools import FILE, VERBATIM, ToolError

if host.LINUX:
	from .onlinux import deeplook
	native.said, native.noteText = deeplook.said, deeplook.noteText
else:
	import winreg

addonHandler.initTranslation()

# The add-on's own folder is two levels above this file: addon/globalPlugins/visionClaw.
ADDON_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SETTING = "nativeBuild"


def _safe(fn, default=None):
	try:
		return fn()
	except Exception:
		return default


def helpersFor(plugin):
	"""VisionClaw's native helpers: those that came with it (the add-on's folder native) and those built here
	(data/native), kept in one list with the tools VisionClaw downloaded. Nothing is run or looked for."""
	found = getattr(plugin, "native", None)
	if found is None:
		from . import tooltools
		found = plugin.native = (deeplook if host.LINUX else native).Helpers(
			os.path.join(ADDON_DIR, native.FOLDER), os.path.join(plugin.dataDir, native.FOLDER),
			store=tooltools.toolsFor(plugin),
			run=lambda path, arguments, **options: psrun.native(path, arguments, **options))
	return found


def startUp(plugin):
	helpersFor(plugin)
	# A build that NVDA was closed in the middle of leaves its folder: it goes now (never a request's own work).
	_safe(lambda: nativebuild.cleanBuilds(os.path.join(plugin.dataDir, native.FOLDER)))


def _front():
	"""(the window in front as a number, how it is said, the program's name, whether it is a window of NVDA itself,
	VisionClaw's own windows included). Main thread."""
	window = _safe(api.getForegroundObject)
	hwnd = int(_safe(lambda: window.windowHandle) or 0)
	program, title = guidetools.inFront()
	said = f"the window {title}" + (f" of {program}" if program else "") if title else (f"the window of {program}" if program else "the window in front")
	if host.LINUX:
		hwnd = deeplook.front(window)
	return hwnd, said, program, bool(_safe(guidetools.ownWindow, False)) or ofNvda(program)


def ofNvda(program):
	"""Whether a program is NVDA itself: no native helper ever looks at a window of NVDA (the owner, 2026-11-21:
	"don't touch nvda itself with any c++ code")."""
	return str(program or "").lower() in guidetools.OWN_APPS


def _scope(program):
	return {"app": program} if program else {}


def triedFor(plugin, program, task=None):
	"""What is known about the simpler ways for a program: what its access notes say, then what this request did."""
	from . import accesstools
	from .claw import accessnotes, planning
	record = lastresort.Tried()
	if program:
		try:
			lines = accesstools.accessNotes(plugin).entries(_scope(program), accessnotes.TRIED)
			record = lastresort.Tried(lastresort.fromNotes(lines))
		except Exception as e:
			debuglog.error("native", "What was tried for this program could not be read", e)
	for rung, _recipe, how in lastresort.fromSteps(
			getattr(task, "steps", None) or (), lambda step: not planning.unanswered(str(getattr(step, "result", "") or ""))):
		record.add(rung, how)
	return record


def keepTried(plugin, program, steps):
	"""After a request: write into the program's access notes how each simpler way went, one line for each rung, the
	newest in place of the older. Whoever calls this has checked that learning is allowed here. Never raises."""
	try:
		from . import accesstools
		from .claw import accessnotes, planning
		if not program:
			return
		notes = accesstools.accessNotes(plugin)
		for rung, recipe, how in lastresort.fromSteps(
				steps, lambda step: not planning.unanswered(str(getattr(step, "result", "") or ""))):
			text, key = lastresort.noteLine(rung, recipe, how)
			notes.keepTried(_scope(program), rung, text, key)
	except Exception as e:
		debuglog.error("native", "What was tried for this program could not be written", e)


def offerFor(plugin, task, program):
	"""The one sentence that offers a native helper, where every simpler way was tried for this program and none
	helped, the request itself asked for none, and it was not said for this program before; else "". Nothing is run."""
	try:
		if not program or lastresort.jobOf(getattr(task, "request", "")):
			return ""
		if not triedFor(plugin, program, task).all():
			return ""
		said = getattr(plugin, "_nativeOffered", None)
		if said is None:
			said = plugin._nativeOffered = set()
		if program.lower() in said or not helpersFor(plugin).names():
			return ""
		said.add(program.lower())
		return lastresort.offer(program)
	except Exception as e:
		debuglog.error("native", "The offer of a native helper could not be made", e)
		return ""


def _toolchain():
	"""Where the C++ build tools are, by looking only: vswhere's answer and the registry. (Toolchain or None, why)."""
	if host.LINUX:
		return deeplook.toolchain(psrun.native)
	base = os.environ.get("ProgramFiles(x86)") or r"C:\Program Files (x86)"
	vswhere = os.path.join(base, native.VSWHERE)
	installation = ""
	if os.path.isfile(vswhere):
		done = psrun.native(vswhere, list(native.VSWHERE_ARGUMENTS), timeout=30)
		lines = str(getattr(done, "out", "") or "").strip().splitlines()
		installation = lines[0].strip() if lines else ""
	sdk = ""
	try:
		with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, native.SDK_KEY) as key:
			sdk = winreg.QueryValueEx(key, "InstallationFolder")[0]
	except OSError:
		pass
	return native.toolchain(installation, sdk)


def _hardEntry(plugin):
	"""(the model for hard cases that is on this computer or None, the sentence where it is not)."""
	try:
		models = plugin.runtime.catalog
		setting = config.conf["visionClaw"]["hardModel"]
		entries = models.entries(CODER)
		entry = native.modelFor(entries, models.isInstalled, setting)
		return entry, ("" if entry is not None else native.modelMissingText(entries, setting))
	except Exception as e:
		debuglog.error("native", "The model for hard cases could not be looked for", e)
		return None, "The model for hard cases could not be looked for, so nothing was written."


def _job(plugin, task, doing, activity, work):
	board = getattr(plugin, "board", None)
	job = board.begin(doing, activity, cancel=getattr(task, "cancel", None)) if board is not None else None
	try:
		return work()
	finally:
		if job is not None:
			board.end(job, said=False)


def register(add, plugin, text, onMain, confirm, mustAgree):
	"""Build the tools. add(name, description, fn, fields, **options) puts one into the registry it is for."""
	helpersFor(plugin)
	asked = text("what the user asked for, in their own words", maxLength=300, auto=True)

	def words(task, asked):
		"""The words that ask: the step's own, or the whole request where those name no helper."""
		own = str(asked or "")
		whole = str(getattr(task, "request", "") or "")
		return own if lastresort.wish(own) else (whole if lastresort.wish(whole) else own or whole)

	def look(task, asked):
		request = words(task, asked)
		helpers = helpersFor(plugin)
		hwnd, windowSaid, program, own = onMain(_front)
		if own or ofNvda(program):
			# Said as one of VisionClaw's own rules, so that it is not offered to be tried again (orchestrator._onFailure).
			raise ToolError("VisionClaw never runs a native helper on a window of NVDA itself, its own windows included. Go to the window you mean and ask again.")
		opened, why = lastresort.gate(request, triedFor(plugin, program, task))
		if not opened:
			raise ToolError(lastresort.closedText(why))
		if not hwnd:
			raise ToolError("No window is in front that a helper could look at. Nothing was run.")
		name = (lastresort.wish(request) or {}).get("helper") or lastresort.DEFAULT_HELPER
		entry, _folder, _route = helpers.entry(name)
		try:
			helpers.locate(name)
		except native.NativeError as e:
			raise ToolError(f"{e} Nothing was run.")
		# Always asked: it runs a program.
		mustAgree(native.lookQuestion(name, entry, windowSaid, "" if why == lastresort.ASKED else why))
		task.check()
		try:
			found = _job(
				plugin, task, busy.TOOL.format(what=f"native helper {name}"),
				"Waiting for the native helper to finish looking; it is ended after half a minute at the latest",
				lambda: helpers.look(name, hwnd, cancel=getattr(task, "cancel", None), request=str(getattr(task, "request", "") or request)))
		except native.NativeError as e:
			raise ToolError(f"{e} Nothing was run.")
		said = native.said(found, whole=native.wantsAll(request))
		note = native.noteText(found)
		if note and program and _mayKeep(plugin, task):
			from . import accesstools
			accesstools.accessNotes(plugin).keepFound(_scope(program), note)
			said += "\nOne line of this was written into VisionClaw's notes on this program."
		if found.problem and not found.records:
			raise ToolError(said)
		return said

	def info(task, asked):
		helpers = helpersFor(plugin)
		lines = [helpers.infoText()]
		if _buildAllowed():
			entry, missing = _hardEntry(plugin)
			lines.append(
				"VisionClaw can also write a new helper for something these do not cover, as a last resort: say, write a "
				"native helper that lists what you need. It asks you three times, and it needs " + ("a" if host.LINUX else "Microsoft's") + " C++ "
				+ ("compiler " if host.LINUX else "build tools ") + "on this computer and the model for hard cases. "
				+ (f"The model for hard cases, {hardcase.name(entry)}, is on this computer." if entry is not None else missing))
		else:
			lines.append("Writing new native helpers on this computer is turned off in VisionClaw's settings.")
		return "\n".join(lines)

	def remove(task, asked):
		request = words(task, asked)
		wish = lastresort.wish(request) or {}
		helpers = helpersFor(plugin)
		names = helpers.names()
		if not names:
			return "This copy of VisionClaw has no native helpers, so there is nothing to remove."
		wanted = [wish["helper"]] if wish.get("helper") and not wish.get("all") else [name for name in names]
		wanted = [name for name in wanted if name in names]
		if not wanted:
			return f"VisionClaw has no native helper called {wish.get('helper')}. Nothing was removed. To hear which it has, say: what native helpers do you have."
		if wish.get("on"):
			return " ".join(helpers.turnOn(name) for name in wanted)
		here = [name for name in wanted if helpers.state(name) == native.ON]
		if not here:
			return ("That helper was removed already." if len(wanted) == 1 else "Every native helper was removed already.") + " Nothing was changed."
		mustAgree(helpers.removeQuestion(here))
		return " ".join(helpers.remove(name) for name in here)

	def build(task, asked):
		request = words(task, asked)
		if not _buildAllowed():
			raise ToolError(
				"Writing new native helpers on this computer is turned off in VisionClaw's settings, under Let VisionClaw "
				"write small native helpers. Nothing was written.")
		helpers = helpersFor(plugin)
		hwnd, windowSaid, program, own = onMain(_front)
		if own or ofNvda(program):
			raise ToolError("VisionClaw never builds a native helper for a window of NVDA itself, its own windows included. Go to the window you mean and ask again.")
		entry, missing = _hardEntry(plugin)
		llm = LLM(plugin.runtime, task)

		def write(system, user):
			# Only the model for hard cases writes C++ (the owner's decision D14), whatever is asked about speed.
			task.emit("talk", hardcase.startText(entry))
			with plugin.runtime.hardCase(entry):
				# Asked as it always was. Asking as code at temperature 0, like the other writers of code, was measured
				# with Qwen3 14B on 2026-11-23 on twelve held-out requests (tests/live_native.py --lines --set held):
				# every helper then built at the first try, 12 where 10, but one of the twelve reported the wrong
				# elements where none had. So the asking stays; what the engine's setting against repeating does to a
				# name the model copies ("seen name" for "seen.name") is corrected by plain code (native.tidyBody).
				return llm.text(CODER, system, user, maxTokens=500, reasoning=MEDIUM)

		env = nativebuild.Env(
			tried=triedFor(plugin, program, task), findToolchain=_toolchain,
			model=lambda: ((hardcase.name(entry), "") if entry is not None else (None, missing)),
			write=write,
			run=lambda path, arguments, **options: psrun.native(path, arguments, cancel=getattr(task, "cancel", None), **options),
			agree=lambda question: plugin.clawAsk(question, [_("Yes, do it"), _("No, leave it")]) == 0,
			say=lambda said: task.emit("talk", said), check=task.check, helpers=helpers,
			source=deeplook.HERE if host.LINUX else os.path.join(ADDON_DIR, native.FOLDER, native.SOURCE_FOLDER), window=(hwnd, windowSaid))
		outcome = _job(
			plugin, task, "writing and building a native helper",
			"Waiting for the model for hard cases or for the compiler; NVDA+Alt+X stops it",
			lambda: nativebuild.build(request, env))
		if outcome.look is not None and outcome.look.worked and program and _mayKeep(plugin, task):
			from . import accesstools
			note = native.noteText(outcome.look)
			if note:
				accesstools.accessNotes(plugin).keepFound(_scope(program), note)
		if not outcome.built:
			raise ToolError(outcome.text)
		return outcome.text

	def _buildAllowed():
		try:
			return bool(config.conf["visionClaw"][SETTING])
		except Exception:
			return True

	def _mayKeep(plugin, task):
		"""Whether a line may be written about this place: not in a private place, not while learning is off."""
		try:
			return bool(plugin.orchestrator._mayLearn(task))
		except Exception:
			return True

	add("native_look",
		"run one of VisionClaw's small native helper programs on the window in front, as a last resort, after a question: "
		"it looks deeper through UI Automation, MSAA and the window's own controls and changes nothing",
		look, {"asked": asked}, looks=True, title="Getting ready to ask about a native helper", tell=VERBATIM)

	add("native_info",
		"say which native helper programs VisionClaw has, what each looks at, when it was last used and how to remove it",
		info, {"asked": asked}, looks=True, title="Looking at VisionClaw's native helpers", tell=VERBATIM)

	add("native_remove",
		"remove one of VisionClaw's native helper programs, or all of them, after a question; or turn one back on",
		remove, {"asked": asked}, changes=True, title="Looking at the native helper to remove", tell=VERBATIM, readback=FILE)

	add("native_build",
		"have VisionClaw's model for hard cases write a new native helper program and build it on this computer, as a "
		"last resort, after three questions",
		build, {"asked": asked}, changes=True, title="Getting ready to ask about writing a native helper", tell=VERBATIM, readback=FILE)
