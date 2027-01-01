# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - PowerShell with the user's final say, as tools (docs/skillschain.md, Part 02; Phase 2 of the plan).
# The owner said on 2026-11-20: "letting it run windows powershell commands of all kinds. user always has final
# say when doing this though." The work is in claw/psflow.py (check, describe, ask, back up, run, read back,
# record), claw/pscheck.py (what a script does, from PowerShell's own parser), claw/psdescribe.py (the plain
# words) and psrun.py (the child process); this file hands them what NVDA has: the asking, the list of changes,
# the settings, the user's own folders, the Recycle Bin.
#
#   ps_look     find something out through one of VisionClaw's abilities (claw/psabilities.py); only looks
#   ps_do       do something through an ability, after plain code has said what it changes and the user said yes
#   ps_run      run a script the user wrote out themselves, after the check and the user's yes
#   ps_history  what was run, in words; the script itself on request
#   ps_forget   delete the history of the last run, or of all (all is always asked about)
#   ps_keep     keep the last run's script under a name
#   ps_abilities  say what VisionClaw can do through a command
#
# From Phase 3 of the plan the tools are in the registry the models are offered, each as the tool of a kind of
# request of its own (claw/planner.py: ps_look, run_powershell, ps_script, ps_history, ps_forget, ps_keep,
# ability_info), and each of those is offered only where plain code finds it in the user's own words
# (planner._NEEDS). So a plan a model writes itself gets these tools only for a request that asks for them
# (router.tools), and tests/test_nvda_stub.py shows that.
#
# No model writes PowerShell here. ps_look and ps_do render a script from an ability's fixed text and a few typed
# fields (claw/psforms.py). ps_run takes a script only from the user's own words: the text after "run this
# PowerShell:" in what the user said, never a text a model wrote into a form.
#
# Nothing here runs a script by itself: never at start-up, never after an error, never from a text that was
# fetched or generated without the check and the question.

import os

import config
import globalVars

from . import computertools, psrun, tooltools
from .claw import changes, debuglog, host, planning, policy, psabilities, pscheck, psfacts, psflow, psforms, pskeep, psloop, pswriter
from .claw import scope, scratchpad, verify
from .claw.catalog import CODER, VISION
from .claw.llm import LLM
from .claw.tools import FILE, VERBATIM, WORDS, Result, ToolError

# The settings, kept in NVDA's configuration under visionClaw: how the question is asked, and a script's time.
ASK_MODES = (psflow.EVERY, psflow.CHANGES)


def _conf(name, default):
	try:
		return config.conf["visionClaw"][name]
	except Exception:
		return default


def timeout():
	"""How long a script may run, in seconds, as the user set it; one of psrun.TIMEOUTS."""
	try:
		seconds = int(_conf("psTimeout", psrun.TIMEOUT))
	except (TypeError, ValueError):
		seconds = psrun.TIMEOUT
	return seconds if seconds in psrun.TIMEOUTS else psrun.TIMEOUT


def mode():
	"""How the question is asked: before every script unless the user chose "only when it changes something"."""
	found = str(_conf("psAsk", psflow.EVERY))
	return found if found in ASK_MODES else psflow.EVERY


def rounds():
	"""How many tries one PowerShell job may have by itself, as the user set it; one of psloop.ROUND_CHOICES."""
	try:
		found = int(_conf("psRounds", psloop.ROUNDS))
	except (TypeError, ValueError):
		found = psloop.ROUNDS
	return found if found in psloop.ROUND_CHOICES else psloop.ROUNDS


def stallOn():
	"""Whether a model that sends nothing for a long time has its question ended; on unless the user turned it off."""
	return bool(_conf("psStall", True))


def whereNow(plugin):
	"""What plain code knows about this computer for the checker: the user's own folders, VisionClaw's and
	NVDA's folders, the folder a script works in (the user's Documents, where that is there), and the
	environment a script gets."""
	home = os.path.expanduser("~")
	try:
		own = [folder for folder in computertools.userFolders().values() if folder]
	except Exception as e:
		debuglog.error("powershell", "The user's own folders could not be found", e)
		own = []
	documents = next((folder for folder in own if os.path.basename(folder).lower() == "documents"), "")
	nvda = [folder for folder in (
		getattr(getattr(globalVars, "appArgs", None), "configPath", ""), getattr(globalVars, "appDir", ""))
		if isinstance(folder, str) and folder]
	return pscheck.Where(
		cwd=documents if documents and os.path.isdir(documents) else home, home=home, own=own,
		work=plugin.psKeep.workFolder(), data=plugin.dataDir, addon=plugin.addonDir, nvda=nvda,
		env=psrun.childEnvironment())


def flowFor(plugin, mustAgree):
	"""The flow for this plugin: made once, with the plugin's own asking, list of changes and board."""
	flow = getattr(plugin, "psFlow", None)
	if flow is not None:
		return flow

	def agree(question):
		try:
			mustAgree(question)
		except Exception as e:
			if type(e).__name__ == "UserSaidNo":
				return False
			raise
		return True

	flow = plugin.psFlow = psflow.Flow(
		plugin.psKeep, lambda: whereNow(plugin), lambda *args, **options: psrun.run(*args, **options),
		lambda *args, **options: psrun.program(*args, **options),
		lambda question, choices: plugin.clawAsk(question, choices), agree, log=plugin.changes,
		board=plugin.board, timeout=timeout, mode=mode, recycle=lambda path: computertools.recycle(path),
		plainMost=psrun.PLAIN_MOST, mostOutput=psrun.MAX_OUTPUT,
		native=lambda path, arguments, **options: psrun.native(path, arguments, **options))
	return flow


def wentFor(plugin):
	"""How each ability went on this computer (planning.Outcomes in abilities-went.json), read once and kept."""
	went = getattr(plugin, "psWent", None)
	if went is None:
		went = plugin.psWent = planning.Outcomes(os.path.join(plugin.dataDir, pskeep.FOLDER, "abilities-went.json"))
	return went


def startUp(plugin):
	"""When VisionClaw starts: the folder for PowerShell runs, emptied of what a script left in its work folder,
	and kept within its limits. Nothing is run."""
	plugin.psKeep = pskeep.Keep(os.path.join(plugin.dataDir, pskeep.FOLDER))
	plugin.psFlow = None
	folder = os.path.join(plugin.dataDir, pskeep.FOLDER)
	# VisionClaw's own abilities and the user's (data/powershell/abilities); what PowerShell on this computer knows,
	# which is asked only when a request needs it; and the abilities by where they apply, as a file to open.
	# On Linux each is done without PowerShell (onlinux/abilities.py); one of the user's that is a PowerShell text is not used.
	plugin.psAbilities = psabilities.Abilities([
		(psabilities.BUILT_IN, psabilities.OURS), (os.path.join(folder, "abilities"), psabilities.YOURS)])
	psabilities.use(plugin.psAbilities)
	# How each ability went on this computer puts one that went badly behind one the words fit as well (2026-11-24).
	plugin.psAbilities.went = lambda: wentFor(plugin)
	plugin.psFacts = psfacts.Facts(folder, lambda *args, **options: psrun.program(*args, **options))
	for slug, wrong in plugin.psAbilities.problems.items():
		debuglog.log("powershell", f"The ability {slug} is not used: {' '.join(wrong)}")
	try:
		os.makedirs(folder, exist_ok=True)
		text = plugin.psAbilities.indexText()
		path = os.path.join(folder, psabilities.INDEX)
		try:
			with open(path, encoding="utf-8") as f:
				same = f.read() == text
		except OSError:
			same = False
		if not same:
			with open(path, "w", encoding="utf-8", newline="\n") as f:
				f.write(text)
	except OSError as e:
		debuglog.error("powershell", "The file of abilities by where they apply could not be written", e)
	try:
		plugin.psKeep.cleanWork()
		plugin.psPruned = plugin.psKeep.prune()
		if plugin.psPruned:
			debuglog.log("powershell", plugin.psPruned)
	except Exception as e:
		debuglog.error("powershell", "The folder for PowerShell runs could not be tidied at start", e)


def requestEnded(plugin):
	"""A request has ended: what a script left in the work folder goes, as the work sheet does."""
	keep = getattr(plugin, "psKeep", None)
	if keep is None:
		return
	try:
		keep.cleanWork()
	except Exception as e:
		debuglog.error("powershell", "The work folder for PowerShell could not be emptied", e)


def undoPs(plugin, change, confirm, mustAgree=None):
	"""Put back what a script changed (registered in plugin.undoers for claw/changes.PS). confirm raises where the
	user says no, which ends the step with nothing changed. The flow is made here where no script ran since NVDA started:
	found inside NVDA on 2026-11-25, "undo that" after NVDA had restarted said that the part that runs PowerShell was not
	ready, and the change stayed."""
	flow = getattr(plugin, "psFlow", None)
	if flow is None and mustAgree is not None:
		flow = flowFor(plugin, mustAgree)
	if flow is None:
		raise ToolError("The part of VisionClaw that runs PowerShell is not ready, so this was not put back. Nothing was changed.")
	try:
		return flow.undo(change, confirm)
	except OSError as e:
		raise ToolError(f"It could not be put back. {e}")


def ownFolders():
	"""The user's own folders by their names, as Windows keeps them: {name: path}."""
	try:
		return {name: folder for name, folder in computertools.userFolders().items() if folder}
	except Exception as e:
		debuglog.error("powershell", "The user's own folders could not be found", e)
		return {}


def whereUserIs(plugin, task, onMain):
	"""Where the user is, for the scope of abilities (claw/scope.py): the program in front and what the add-on
	found out for the router. What cannot be found out is left out, and then hides nothing."""
	facts = dict(getattr(task, "facts", None) or {})
	# Places plain code knows on this computer, for an ability's field that says `here:` (Phase 8): NVDA's
	# configuration folder, VisionClaw's own folders, where programs keep their settings.
	try:
		known = psabilities.computerFacts(
			getattr(getattr(globalVars, "appArgs", None), "configPath", "") or "", getattr(plugin, "dataDir", ""),
			getattr(plugin, "addonDir", ""))
	except Exception as e:
		debuglog.error("powershell", "The folders of NVDA and of VisionClaw could not be found", e)
		known = {}
	# The window and the control too, where the add-on can read them (plugin._clawWhere).
	gather = getattr(plugin, "_clawWhere", None)
	if gather is not None:
		try:
			return dict(known, **gather(facts))
		except Exception as e:
			debuglog.error("powershell", "Where the user is could not be read in full", e)
	app = ""
	try:
		from . import asktools
		app = (onMain(asktools.programNow).get("app") or "").lower()
	except Exception:
		app = ""
	return dict(known, **scope.where("" if app == "unknown" else app, facts, table=getattr(plugin, "appTypes", None)))


def toolsOf(plugin):
	"""What is on this computer and what can be downloaded (tooltools.py, claw/toolpacks.py)."""
	return tooltools.toolsFor(plugin)


def runnerFor(plugin, onMain, mustAgree):
	"""What takes a request to its answer through an ability, made once."""
	runner = getattr(plugin, "psRunner", None)
	if runner is not None:
		return runner
	state = {"task": None}

	def small():
		return bool(getattr(getattr(state["task"], "params", None), "oneByOne", False))

	def here():
		return whereUserIs(plugin, state["task"], onMain)

	def places():
		return psabilities.Places(ownFolders(), whereNow(plugin))

	doer = None
	if host.LINUX:
		from .onlinux import abilities as onLinux
		doer = onLinux.Doer(plugin, onMain, mustAgree, places)
	runner = plugin.psRunner = psabilities.Runner(
		plugin.psAbilities, lambda: flowFor(plugin, mustAgree), places,
		llm=lambda task: LLM(plugin.runtime, task) if getattr(plugin, "runtime", None) is not None else None,
		small=small, ask=lambda question, choices: plugin.clawAsk(question, choices),
		facts=None if host.LINUX else plugin.psFacts, here=here, role=VISION, linux=doer, tools=toolsOf(plugin), getTool=lambda task, tool, request, closest: tooltools.getTool(plugin, task, tool, request, closest))
	runner.state = state
	return runner


def loopFor(plugin, task, onMain, mustAgree):
	"""The iteration loop for one request (claw/psloop.py), handed what NVDA and the add-on have: the abilities'
	runner, the flow, the models, the model for hard cases, the work sheet, the scratchpad of where the user is, the
	lessons, and how each ability went."""
	runner = runnerFor(plugin, onMain, mustAgree)
	runner.state["task"] = task
	rt = getattr(plugin, "runtime", None)
	params = getattr(task, "params", None)
	oneModel = bool(getattr(params, "oneModel", False))
	try:
		oneModel = oneModel or bool(policy.isOneModel(rt))
	except Exception:
		pass
	try:
		canWrite = pswriter.mayWrite(rt.entry(CODER)) if rt is not None else False
	except Exception:
		canWrite = False
	request = str(getattr(task, "request", "") or "")

	def sheet(title, body):
		found = getattr(task, "sheet", None)
		if found is not None:
			found.section(title, body)

	def pad(line):
		# A line of VisionClaw's own on the learning scratchpad of where the user is, where the user lets it keep them.
		pads, where = getattr(plugin, "pads", None), getattr(task, "where", "")
		orchestrator = getattr(plugin, "orchestrator", None)
		if pads is None or not where or orchestrator is None or not orchestrator._learning():
			return
		pads.learn(where, line, scratchpad.BY_VISIONCLAW, f"\"{request}\"")

	def lesson(text):
		memory = getattr(getattr(plugin, "orchestrator", None), "memory", None)
		if memory is not None:
			memory.add(text, "powershell")

	def counted(key, good):
		wentFor(plugin).keep(key, good)

	def hard(why, work):
		from . import hardtools
		return hardtools.attempt(plugin, task, why, work)

	def notesFor(words):
		# What fits one piece's own words: the sentences of the skills chosen for this step, and what was written
		# down before on the scratchpad of the program in front. Only what fits; nothing where nothing does.
		found = []
		try:
			from .claw import skills
			guide = skills.stepGuide(task)
			if guide:
				found.append(str(guide))
		except Exception:
			pass
		try:
			from . import nvdatools
			lines = nvdatools.padLines(plugin, words)
			if lines:
				found.append(str(lines))
		except Exception:
			pass
		# The recall facade (claw/recall.py; Phase 8): lessons from earlier runs and the lines about this computer,
		# within the writer's budget and never in a private place. Built, and off until it is measured with a real
		# model on a set of its own (psloop.RECALL_ON): one more line in a small model's prompt is not free.
		if psloop.RECALL_ON:
			try:
				from .claw import recall as recallModule
				facade = getattr(getattr(plugin, "orchestrator", None), "recall", None)
				if facade is not None:
					given = facade.lines(
						recallModule.WRITER, words, program=getattr(task, "where", "") or "",
						small=bool(getattr(params, "oneByOne", False)), stores=(recallModule.PAD, recallModule.LESSON))
					if given:
						found.append("\n".join(line.labelled() for line in given))
			except Exception as e:
				debuglog.error("powershell", "The recall facade gave nothing for the script writer", e)
		return "\n".join(found)

	def ask(question, choices):
		return plugin.clawAsk(question, choices)

	return psloop.Loop(
		runner, lambda: flowFor(plugin, mustAgree),
		models=(lambda proxied: LLM(rt, proxied)) if rt is not None else None, lead=VISION, coder=CODER, params=params,
		canWrite=canWrite, small=bool(getattr(params, "oneByOne", False)), oneModel=oneModel, ask=ask, hard=hard,
		facts=getattr(plugin, "psFacts", None), notesFor=notesFor,
		hooks=psloop.Hooks(sheet=sheet, pad=pad, lesson=lesson, counted=counted, emit=getattr(task, "emit", None)),
		maxRounds=rounds(), stallOn=stallOn(), here=lambda: whereUserIs(plugin, task, onMain), tools=toolsOf(plugin))


def register(add, plugin, text, onMain, confirm, mustAgree, nameIn=None):
	"""Build the tools. add(name, description, fn, fields, **options) puts one into the registry it is for."""
	if getattr(plugin, "psKeep", None) is None:
		startUp(plugin)
	plugin.undoers[changes.PS] = lambda owner, change, confirm: undoPs(owner, change, confirm, mustAgree)
	if host.LINUX:
		from .onlinux import commands, doings
		add = commands.named(add)
		plugin.undoers[doings.KIND] = lambda owner, change, confirm: doings.undo(owner, change, confirm, mustAgree)
	asked = text("what the user asked for, in their own words", maxLength=300, auto=True)

	def attempt(task, script, said, lookOnly):
		flow = flowFor(plugin, mustAgree)
		pruned, plugin.psPruned = getattr(plugin, "psPruned", ""), ""
		outcome = flow.attempt(task, script, said or getattr(task, "request", ""), lookOnly=lookOnly)
		if outcome.kind == psflow.UNCHECKED:
			# Not checked is a failure of the step: nothing was run, and whoever handed the script over is told.
			raise ToolError(outcome.text, data={"category": outcome.category})
		words = outcome.text + (" " + pruned if pruned else "")
		return Result(
			words, dict(outcome.data, kind=outcome.kind, category=outcome.category), outcome.changed, outcome.made)

	def itself(task, said, lookOnly):
		"""On Linux: through an ability, chosen and filled in as on Windows and done by onlinux/abilities.py. Raises
		psabilities.NoAbility where none does it; then it is done on the command line (onlinux/commands.py)."""
		runner = runnerFor(plugin, onMain, mustAgree)
		runner.state["task"] = task
		try:
			words, data, changed, made = runner.run(task, said or getattr(task, "request", ""), lookOnly)
		except psabilities.NoAbility:
			raise
		except psabilities.AbilityError as e:
			if getattr(e, "tried", ""):
				wentFor(plugin).keep(e.tried, False)
			raise ToolError(str(e))
		finally:
			runner.state["task"] = None
		wentFor(plugin).keep(data["ability"], True)
		return Result(words, data, changed, made)

	def through(task, said, lookOnly, write=False):
		"""Through the loop (claw/psloop.py): an ability chosen, filled in and rendered by plain code; where none does
		it and the model may write PowerShell, a script written one piece at a time; tried again where it did not
		work, by the stop rules. Every script goes the flow's one way: checked, said, asked about, run."""
		if host.LINUX:
			return itself(task, said, lookOnly)
		loop = loopFor(plugin, task, onMain, mustAgree)
		runner = runnerFor(plugin, onMain, mustAgree)
		pruned, plugin.psPruned = getattr(plugin, "psPruned", ""), ""
		try:
			words, data, changed, made = loop.iterate(task, said or getattr(task, "request", ""), lookOnly, write)
		except psabilities.AbilityError as e:
			raise ToolError(str(e))
		finally:
			runner.state["task"] = None
		return Result(words + (" " + pruned if pruned else ""), data, changed, made)

	def handed(task, said):
		"""The script the user wrote out themselves: taken from their own words, and only from them. A text that
		is not in what the user said is never run, whoever wrote it into the form."""
		own = str(getattr(task, "request", "") or "")
		script = psforms.scriptOf(said) or psforms.scriptOf(own)
		plain = lambda value: " ".join(str(value).split())  # noqa: E731
		if not script or plain(script) not in plain(own + " " + (said if not own else "")):
			raise ToolError(
				"No script was handed over. To have VisionClaw run a script of your own, say: run this PowerShell, then a "
				"colon, then the script. It is checked, said in plain words and asked about first. Nothing was run.")
		return attempt(task, script, own or said, False)

	add("ps_look",
		"find something out on this computer through one of VisionClaw's abilities, which only looks: text in files, "
		"facts about files, folders, programs, services and Windows",
		lambda task, asked: through(task, asked, True), {"asked": asked},
		looks=True, title="Finding it out with a command", tell=VERBATIM)

	# The three that run a script that changes something read back what it made or changed (claw/psflow.py, _readBack):
	# files, folders, moves and registry values are looked at again; a process, a service, the clipboard and a setting are
	# not, and the answer says that VisionClaw did not check them.
	add("ps_do",
		"do something on this computer through one of VisionClaw's abilities that changes something, after saying "
		"what it changes and asking",
		lambda task, asked: through(task, asked, False), {"asked": asked},
		changes=True, title="Getting a command ready", tell=VERBATIM, readback=FILE)

	add("ps_write",
		"have a short PowerShell script written for something none of VisionClaw's abilities does, one small piece at "
		"a time, checked, said in plain words and asked about before it runs",
		lambda task, asked: through(task, asked, False, True), {"asked": asked},
		changes=True, title="Getting a PowerShell script written", tell=VERBATIM, readback=FILE)

	add("ps_run",
		"run a PowerShell script the user wrote out themselves, after plain code has said what it does and the user "
		"has said yes; a script that cannot be explained is not run",
		lambda task, asked: handed(task, asked), {"asked": asked}, changes=True, title="Checking your PowerShell script",
		tell=VERBATIM, readback=FILE)

	add("ps_abilities",
		"say what VisionClaw can do through a command on this computer",
		lambda task, asked: plugin.psAbilities.infoText(whereUserIs(plugin, task, onMain)), {"asked": asked},
		looks=True, title="Looking at what commands can do", tell=VERBATIM)

	add("ps_history",
		"say which PowerShell scripts VisionClaw ran, what each did and how it ended; the script itself on request",
		lambda task, asked: flowFor(plugin, mustAgree).historyText(asked or getattr(task, "request", "")),
		{"asked": asked}, looks=True, title="Looking at the PowerShell history", tell=VERBATIM)

	add("ps_forget",
		"delete the history of the last PowerShell run, or of all runs after a question",
		lambda task, asked: flowFor(plugin, mustAgree).forget(asked or getattr(task, "request", ""), confirm),
		{"asked": asked}, changes=True, title="Deleting PowerShell history", tell=VERBATIM, readback=FILE)

	def keepScript(task, name, asked):
		"""Checked before the step (the owner's rule of 2026-12-05; his "Give each its check" of 2026-12-12): the name is a
		field a model fills in, so it is held against the user's own words (nameIn, verify.nameGiven): the name they
		give is used whatever the model wrote. Where they give none, plain code makes the name from what the script was
		asked to do (psflow.nameForLast), and the question and the answer say so: a name a model wrote is never used.
		Called without the agent (nothing says which fields code filled in), it is as it was."""
		flow = flowFor(plugin, mustAgree)
		if getattr(task, "codeFilled", None) is None or nameIn is None:
			return flow.keepLast(name, confirm)
		given = nameIn(task, asked, name, verify.SCRIPT_NOUNS)
		if given:
			if pskeep.slug(given) != pskeep.slug(name):
				debuglog.log("verify", f"The user's words give the name {given!r}; the model wrote {name!r}. The user's name is used.")
			return flow.keepLast(given, confirm)
		made = flow.nameForLast()
		if not made:
			return flow.keepLast("", confirm)
		debuglog.log("verify", f"The user's own words give no name; the model wrote {name!r}. Plain code named the script {made!r} after what it was asked to do.")
		# Translators: Said at the start of the question before a PowerShell script is kept under a name VisionClaw made. {name} is the name.
		lead = _("Your request gives the script no name, so VisionClaw named it after what it was asked to do: {name}.").format(name=made)
		said = flow.keepLast(made, lambda question: confirm(f"{lead} {question}"))
		if said.startswith("Kept the script"):
			said += " Your request gave no name, so it is named after what the script was asked to do."
		return said

	add("ps_keep",
		"keep the script of the last PowerShell run under a name, with what it does in plain words",
		keepScript, {
			"name": text("the name to keep the script under", maxLength=60),
			"asked": asked,
		# Before the step: the name is the one the user's own words give, else plain code's (keepScript).
		}, changes=True, title="Keeping a PowerShell script", tell=VERBATIM, readback=FILE, precheck=WORDS)
