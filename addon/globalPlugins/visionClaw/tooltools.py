# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - tools that can be downloaded, as the user meets them (docs/skillschain.md, Part 04; Phase 5 of the
# plan). The owner said on 2026-11-20: "If tools can't be found, user must always be asked 'can visionclaw use
# commands to download needed tools such as grep and many others?' must keep track of what tools are downloaded and
# have ability to delete tools. Must never intentionally clutter user's pc storage."
#
#   tools_info   say what VisionClaw downloaded or installed, how much room it takes, when it was last used, what
#                was here already, and what it can download; only looks
#   get_tool     download and install a tool pack of VisionClaw's own catalog, or any command-line tool the user names that winget has
#                (claw/anytool.py; the owner, 2026-12-23: "Any tool in winget"), after a question that names the tool, its maker, version
#                and licence, where it comes from, what it changes on the computer and how to remove it; or update one of those
#   remove_tool  remove a tool or tool pack VisionClaw installed, after a question
#
# The work is in claw/toolpacks.py (the catalog, finding what is here, the question, the manifest tools.json,
# installing and removing through winget and reading back what really happened) and claw/psalike.py (the closest
# similar tool or command). This file hands them what NVDA has: the asking, the board of jobs, the runner, and what
# Windows will do about administrator rights.
#
# Nothing here downloads or installs by itself: never at start-up, never after an error, never because a model or
# a fetched text named a tool. The command line is built by plain code from the catalog entry and from nothing
# else, or from what winget says of the tool, and is run by its full path with a list of arguments and no shell (psrun.native). The question is asked
# whatever the settings say, with the user's own choice of answers; a no downloads nothing.

import os

import config

from . import psrun
from .claw import anytool, busy, debuglog, gittool, host, libraries, llm, policy, prompts, psalike, revtools, scrub, toolpacks, uninstall
from .claw.task import Cancelled, TALK
from .claw.tools import STATE, VERBATIM, ToolError

if host.LINUX:
	from .onlinux import archives, nixtools

BUDGETS = (250, 500, 1000)


def budget():
	"""How many megabytes VisionClaw's own tools folder may hold, as the user set it; 500 unless they chose otherwise."""
	try:
		found = int(config.conf["visionClaw"]["toolsBudget"])
	except Exception:
		found = toolpacks.BUDGET_MB
	return found if found in BUDGETS else toolpacks.BUDGET_MB


def startUp(plugin):
	"""When VisionClaw starts: the tools it knows about, with the list of what it downloaded. Nothing is run and
	nothing is looked for yet; what is on the computer is looked at when a request needs it."""
	plugin.tools = toolpacks.Tools(
		os.path.join(plugin.dataDir, toolpacks.FOLDER),
		run=lambda path, arguments, **options: psrun.native(path, arguments, **options), budget=budget)
	anytool.shelf(plugin.tools).tell()
	# What VisionClaw installed and did not remove, for every request that wants some of it gone (claw/uninstall.py).
	uninstall.setSource(lambda: uninstall.read(plugin.tools.data()["tools"], libraries.PREFIX, lambda name: (libraries.importOf(name),)))
	# What a download from GitHub that was cut short left in VisionClaw's own tools folder.
	gittool.Shelf(plugin.tools).clean()


def gitShelfFor(plugin):
	"""The tools that came from GitHub releases pages (claw/gittool.py), with the ways that go online: GitHub's API read as text from its fixed servers, a file
	downloaded and held against its size and SHA-256, a zip unpacked with nothing leading outside its folder."""
	from . import net

	def fetch(url, limit):
		return net.fetchText(url, limit=limit, hosts=gittool.HOSTS)
	return gittool.Shelf(toolsFor(plugin), fetch=fetch, download=net.download, unpack=archives.unpack if host.LINUX else revtools._unpack)


def getGit(plugin, task, wish, request=""):
	"""A command-line tool got from its GitHub releases page after a question (claw/gittool.py). Only a repository the user's own words name, or one found by the
	tool's own name that the user then chose. Returns the sentences."""
	import platform
	import shutil
	shelf = gitShelfFor(plugin)
	repo, name = wish.get("repo") or "", wish.get("tool") or ""
	task.emit(TALK, gittool.looking(repo or name))
	try:
		if not repo:
			found = shelf.search(name)
			if not found:
				raise ToolError(gittool.nothing(name))
			# Also where there is one: the user says that this repository is the tool they mean.
			question, choices = gittool.pick(name, found)
			index = plugin.clawAsk(question, choices)
			if index is None or not 0 <= index < len(found):
				raise ToolError("You chose none, so nothing was downloaded.")
			repo = found[index]["repo"]
		files = shelf.look(repo, gittool.archOf(platform.machine()))
	except gittool.GitError as e:
		raise ToolError(str(e))
	facts = files[0]
	if len(files) > 1:
		index = plugin.clawAsk(
			f"Release {facts['version']} of {facts['repo']} has {len(files)} files for this kind of computer. Which one?", [f"{one['file']}, {gittool.sizeSaid(one['size'])}" for one in files] + [gittool.NONE])
		if index is None or not 0 <= index < len(files):
			raise ToolError("You chose none, so nothing was downloaded.")
		facts = files[index]
	entry = shelf.oursOf(facts["repo"])
	old = str(entry.get("version") or "") if entry is not None else ""
	if old and old == facts["version"]:
		return gittool.newest(facts["name"], old)
	try:
		os.makedirs(shelf.root, exist_ok=True)
		free = shutil.disk_usage(shelf.root).free
	except OSError:
		free = None
	if free is not None and free < 4 * facts["size"] + toolpacks.NEEDS_FREE_MB * 2 ** 20:
		raise ToolError(f"There is too little room on the drive of VisionClaw's data for {facts['name']}. Nothing was downloaded.")
	if plugin.clawAsk(gittool.question(facts, old, shelf.folderOf(facts["repo"])), [gittool.UPDATE if old else gittool.YES, gittool.NO]) != 0:
		raise ToolError("You said no, so nothing was downloaded.")
	worked, told = _job(
		plugin, task, busy.INSTALL.format(what=facts["name"]), "Downloading it from GitHub",
		lambda: shelf.install(facts, scrub.request(request), task.cancel))
	anytool.shelf(shelf.tools).tell()
	if not worked:
		raise ToolError(told)
	return told


def toolsFor(plugin):
	if getattr(plugin, "tools", None) is None:
		startUp(plugin)
	return plugin.tools


def _facts(plugin):
	return getattr(plugin, "psFacts", None)


def _job(plugin, task, doing, activity, work):
	"""Do work() as a job that says how far it is and can be stopped."""
	board = getattr(plugin, "board", None)
	job = board.begin(doing, activity, cancel=getattr(task, "cancel", None)) if board is not None else None
	try:
		return work()
	finally:
		if job is not None:
			board.end(job, said=False)


def offerAndInstall(plugin, task, entry, request, wanted="", closest=False):
	"""The question before a pack is downloaded, and the install after a yes. Returns (answer, sentences for the
	user): answer is "installed", "closest" (use what is here), "nothing" or "failed". Asked whatever the settings
	say, with the answers the user can choose among."""
	tools = toolsFor(plugin)
	tools.forget()
	if tools.present(entry):
		return "installed", f"{entry['name']} is on this computer already."
	room = tools.roomProblem(entry)
	if room:
		return "failed", room
	winget = tools.winget()
	try:
		uac = psrun.uacWords()
	except Exception as e:
		debuglog.error("tools", "What Windows does about administrator rights could not be read", e)
		uac = "Whether Windows will ask you again about that could not be found out."
	question = tools.question(entry, request, wanted, _facts(plugin), uac, winget=bool(winget))
	if not winget:
		return "failed", (
			f"winget, Windows' own package manager, is not on this computer, and it is the only way VisionClaw installs "
			f"{entry['name']}. Nothing was downloaded.")
	choices = tools.choices(closest)
	index = plugin.clawAsk(question, choices)
	choice = choices[index] if index is not None and 0 <= index < len(choices) else choices[-1]
	debuglog.log("tools", f"The user's answer about downloading {entry['id']}: {choice}")
	if choice.startswith("No, use"):
		tools.decline(entry)
		return "closest", ""
	if not choice.startswith("Yes"):
		return "nothing", "You said no, so nothing was downloaded and nothing was changed."
	onPath = "PATH" in choice
	worked, text = _job(
		plugin, task, busy.INSTALL.format(what=entry["name"]),
		"Waiting for winget to download and install it; that can take a few minutes",
		lambda: tools.install(entry, request, onPath, getattr(task, "cancel", None)))
	return ("installed" if worked else "failed"), text


def getTool(plugin, task, tool, request, closest):
	"""For an ability that names a tool which is not here (claw/psabilities.Runner): the pack that has it is offered.
	Returns (answer, a sentence to say besides)."""
	entry = toolpacks.packOf(tool)
	if entry is None:
		return "closest", ""
	return offerAndInstall(plugin, task, entry, request, tool, closest)


# --- Any tool the user names, through winget (claw/anytool.py) ---

def shelfFor(plugin):
	return anytool.shelf(toolsFor(plugin))


def getAny(plugin, task, name, request="", why="", update=False, guess=False):
	"""One command-line tool by its name: looked for here, then asked about with what winget says of it, and installed or updated after a yes. why: said first, where a
	job needs it. guess: only the word install pointed at a tool. Returns (its program's path or None, what is said)."""
	shelf, tool = shelfFor(plugin), anytool.known(name)
	if host.LINUX:
		return nixtools.get(plugin, task, shelf, name, request, why, update, guess, lambda what, work: _job(
			plugin, task, busy.INSTALL.format(what=what), "Waiting for Nix to download and install it; that can take a few minutes", work))
	said = tool.name if tool is not None else name
	path = shelf.find(name, tool)
	entry = shelf.oursOf(name)
	if path and not update:
		return path, anytool.here(said, path)
	if path and entry is None:
		return path, anytool.notOurs(said, path)
	if not shelf.tools.winget():
		raise ToolError(anytool.NO_WINGET)
	task.emit(TALK, anytool.asking(said))
	facts = shelf.facts(tool.source if tool is not None else name, task.cancel) if tool is not None or anytool.isIdent(name) else None
	if facts is None and tool is None:
		sure, near = anytool.fitting(shelf.search(name, task.cancel), name)
		task.check()
		if not sure and (guess or not near):
			raise ToolError(anytool.nothing(name))
		if len(sure) == 1:
			row = sure[0]
		else:
			question, choices = anytool.pick(name, sure, near)
			index = plugin.clawAsk(question, choices)
			if index is None or not 0 <= index < len(choices) - 1:
				return None, "You chose none of them, so nothing was downloaded."
			row = (sure or near)[index]
		facts = shelf.facts(row["id"], task.cancel)
		if facts is not None:
			facts["name"] = row["name"]
	task.check()
	if facts is None:
		raise ToolError(anytool.noFacts(said))
	if guess and not facts["line"]:
		raise ToolError(anytool.noTool(facts))
	old = str((entry or {}).get("version") or "") if path else ""
	if old and old == facts["version"]:
		return path, anytool.newest(said, old)
	room = shelf.tools.system.diskFree(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"))
	if room is not None and room < (toolpacks.NEEDS_FREE_MB + 3 * (tool.mb if tool is not None else 0)) * 1024 * 1024:
		raise ToolError(f"The drive Windows keeps programs on has only {toolpacks.megabytes(room)} free, so nothing was downloaded.")
	uac = ""
	if "portable" not in facts["type"].lower():
		try:
			uac = psrun.uacWords()
		except Exception as e:
			debuglog.error("tools", "What Windows does about administrator rights could not be read", e)
	if plugin.clawAsk(anytool.question(facts, tool, why, uac, old), [anytool.UPDATE if old else anytool.YES, anytool.NO]) != 0:
		return None, anytool.SAID_NO
	worked, told = _job(
		plugin, task, busy.INSTALL.format(what=said), "Waiting for winget to download and install it; that can take a few minutes",
		lambda: shelf.install(facts, tool, scrub.request(request), task.cancel, bool(old)))
	if not worked:
		raise ToolError(told)
	return shelf.find(anytool.called(facts, tool), tool), told


def forCommand(plugin, task, name, request):
	"""A tool a job on the command line needs and that is not here: offered, and its path afterwards. A no ends the job, and nothing is run."""
	tool = anytool.known(name)
	path, told = getAny(plugin, task, name, request, why=anytool.needs(tool.name if tool is not None else name))
	if not path:
		raise ToolError(told.rstrip(".") + ", and nothing was run.")
	task.emit(TALK, told)
	return path


def removeAny(plugin, task, name, mustAgree):
	"""One tool that VisionClaw installed through winget removed after a question; None where it is none of those."""
	shelf = shelfFor(plugin)
	entry = shelf.oursOf(name)
	fromGit = gitShelfFor(plugin)
	own = fromGit.oursOf(name) if entry is None else None
	if own is not None:
		# One that came from a GitHub releases page: its folder in VisionClaw's own tools folder is deleted (claw/gittool.py).
		mustAgree(fromGit.removeQuestion(own))
		told = _job(plugin, task, f"removing {own['name']}", "Deleting its folder", lambda: fromGit.remove(own, task.cancel))[1]
		anytool.shelf(shelf.tools).tell()
		return told
	if entry is None:
		path, tool = shelf.find(name), anytool.known(name)
		return anytool.notOurs(tool.name if tool is not None else name, path) + " Nothing was removed." if path else None
	mustAgree(shelf.removeQuestion(entry))
	if "adb" in (entry.get("commands") or ()) and entry.get("path"):
		# Its own server would keep the files in use.
		psrun.native(entry["path"], ["kill-server"], cancel=task.cancel, timeout=15)
	return _job(plugin, task, f"removing {entry['name']}", "Waiting for Nix to remove it" if host.LINUX else "Waiting for winget to uninstall it", lambda: shelf.remove(entry, task.cancel))[1]


def _theirTools(plugin):
	"""Every command-line tool VisionClaw installed and that is still here, as Items: through winget, from GitHub, the pack of its catalog, and those that take a program apart."""
	from . import taketools
	tools, kit = toolsFor(plugin), taketools.kitFor(plugin)
	one = lambda name, entry, way: uninstall.Item(name, uninstall.TOOL, version=entry.get("version", ""), when=entry.get("when", ""), data=(way, entry))  # noqa: E731
	return (
		[one(entry["name"], entry, "any") for entry in (*shelfFor(plugin).ours(), *gitShelfFor(plugin).ours())]
		+ [one(entry["name"], dict(tools.record(entry["id"]) or {}, entry=entry), "pack") for entry in toolpacks.CATALOG if tools.ours(entry)]
		+ [one(revtools.CATALOG[ident]["name"], {"ident": ident}, "apart") for ident in revtools.CATALOG if kit.ours(ident)])


def _toolAway(plugin, task, item):
	"""One tool removed after the yes for all of it. The sentence that says what became of it."""
	from . import taketools
	agreed = lambda *_question, **_options: None  # noqa: E731
	way, entry = item.data
	if way == "any":
		return removeAny(plugin, task, entry["name"], agreed)
	if way == "apart":
		return taketools.kitFor(plugin).remove(entry["ident"])[1]
	return _job(plugin, task, f"removing {item.name}", "Waiting for winget to uninstall it", lambda: toolsFor(plugin).remove(entry["entry"], getattr(task, "cancel", None)))[1]


def goAway(plugin, task, wanted, tools=()):
	"""What VisionClaw installed goes again: the libraries with everything that came along and nothing else needs, and tools, all of it after one question and in one step."""
	from . import librarytools
	own = getattr(getattr(getattr(plugin, "goose", None), "builder", None), "libraries", None) or librarytools.Libraries(plugin)
	cancel = getattr(task, "cancel", None)
	made = own.plan(wanted, cancel) if wanted else uninstall.Plan([])
	ours = {uninstall.plain(item.name) for item in uninstall.items(uninstall.LIBRARY)}
	needing = [name for name, _item in made.breaks if name in ours]
	choices = ["Yes, remove " + ("it" if len(made.gone) + len(tools) == 1 else "all of it"), "No"]
	if needing:
		# A library that came along with another, named alone: what needs it can go with it.
		choices = [f"Yes, and {uninstall.listed(dict.fromkeys(needing))} too", f"Yes, only {uninstall.listed(item.name for item in made.gone)}", "No"]
	index = plugin.clawAsk(uninstall.question(made, own.programs(made.gone) if made.gone else (), tools), choices)
	if index is None or not 0 <= index < len(choices) - 1:
		return "You said no, so nothing was removed."
	if needing and index == 0:
		made = own.plan(wanted, cancel, needing=True)
	gone, left = _job(plugin, task, "removing Python libraries", "Waiting for pip to remove them", lambda: own.uninstall(made.gone, cancel)) if made.gone else ([], [])
	said = [uninstall.result(gone, left)] if made.gone else []
	for item in tools:
		task.check()
		said.append(_toolAway(plugin, task, item) or f"{item.name} is no longer here.")
	return " ".join(part for part in said if part)


def _chosen(plugin, task, words, there):
	"""Which of the installed things words mean that plain code could not read: the user's model chooses among the real list; a model that is too small, or none, is not asked, and then the user chooses."""
	if (plugin.runtime.entry(policy.LEAD) or {}).get("suggest") is not False:
		try:
			system, user, schema = uninstall.form(words, there)
			found = uninstall.chosen(llm.LLM(plugin.runtime, task).json(policy.LEAD, prompts.IDENTITY + " " + system, user, schema, maxTokens=60), there)
			debuglog.log("tools", f"Asked which of what is installed the words mean, the model chose: {found}")
			return found
		except Cancelled:
			raise
		except Exception as e:
			debuglog.log("tools", f"The model could not choose what is to be removed: {e}")
	first = [item for item in there if not item.along] or there
	choices = [f"{item.name}, {'a Python library' if item.kind == uninstall.LIBRARY else 'a tool'}" for item in first] + (["All of them"] if len(first) > 1 else []) + ["None"]
	index = plugin.clawAsk("Which of what VisionClaw installed do you want to remove?", choices)
	if index is None or not 0 <= index < len(choices) - 1:
		return []
	return [first[index]] if index < len(first) else first


def away(plugin, task, meant, words):
	"""A request that wants something gone of what VisionClaw installed, carried out. meant: claw/uninstall.wish, or None where only a model can say what the words mean."""
	there = uninstall.items(uninstall.LIBRARY)
	tools = _theirTools(plugin) if meant is None or meant.scope == uninstall.EVERYTHING else []
	if meant is None or meant.scope == uninstall.OPEN:
		found = _chosen(plugin, task, words, there + tools) if there or tools else []
		if not found:
			return uninstall.NONE_MEANT if there or tools else uninstall.NOTHING
		wanted, tools = [item for item in found if item.kind == uninstall.LIBRARY], [item for item in found if item.kind == uninstall.TOOL]
	elif meant.scope == uninstall.NAMES:
		wanted, tools = [item for item in there if item.name in meant.names], []
	else:
		wanted = there
	if not wanted and not tools:
		return uninstall.NOTHING if meant is not None and meant.scope != uninstall.EVERYTHING else "VisionClaw has installed no library and no tool on this computer, so there is nothing to remove."
	return goAway(plugin, task, wanted, tools)


def register(add, plugin, text, onMain, confirm, mustAgree):
	"""Build the tools. add(name, description, fn, fields, **options) puts one into the registry it is for."""
	from . import taketools
	toolsFor(plugin)
	asked = text("what the user asked for, in their own words", maxLength=300, auto=True)

	def info(task, asked):
		tools, shelf = toolsFor(plugin), shelfFor(plugin)
		tools.forget()
		if (toolpacks.wish(str(asked or getattr(task, "request", "") or "")) or {}).get("libraries"):
			# "Which Python libraries did you install": those, and nothing more.
			return libraries.Shelf(tools).infoText()
		wish = anytool.wish(str(asked or getattr(task, "request", "") or ""))
		if wish is not None and wish["job"] == toolpacks.TOOLS_INFO:
			# "Is adb installed": that tool, and nothing more.
			said = []
			for name in wish["tools"]:
				path = shelf.find(name)
				said.append(f"Yes, {name} is on this computer, at {path}." if path else "No, " + anytool.notHere(name))
			return " ".join(said)
		if host.LINUX:
			return "\n".join((shelf.infoText(), tools.infoText(), gitShelfFor(plugin).infoText(), libraries.Shelf(tools).infoText(), taketools.kitFor(plugin).infoText()))
		return "\n".join((
			tools.infoText(asked or getattr(task, "request", "")), shelf.infoText(), gitShelfFor(plugin).infoText(), libraries.Shelf(tools).infoText(), taketools.kitFor(plugin).infoText()))

	def get(task, asked):
		tools = toolsFor(plugin)
		request = str(asked or getattr(task, "request", "") or "")
		wish = toolpacks.wish(request) or toolpacks.wish(str(getattr(task, "request", "") or ""))
		if (wish or {}).get("github"):
			# From its GitHub releases page, as the user's own words ask (claw/gittool.py).
			return getGit(plugin, task, wish, request)
		name = (wish or {}).get("tool") or psalike.mentioned(request) or ""
		if not name:
			raise ToolError("Which tool? Say its name, as in: download grep. Nothing was downloaded.")
		if (wish or {}).get("tools"):
			said = []
			for one in wish["tools"]:
				# Where it does not come: what does the same job and is here already.
				closest = psalike.said(tools.suggestion(one, _facts(plugin))) if psalike.familyOf(one)[0] is not None else ""
				try:
					path, told = getAny(plugin, task, one, request, update=wish["update"], guess=wish["guess"])
				except ToolError as e:
					raise ToolError(" ".join(part for part in said + [str(e), closest] if part))
				said.append(told if path or not closest else told + " " + closest)
			return "\n".join(said)
		if name in revtools.CATALOG:
			return getForApart(task, name, request)
		entry = toolpacks.packOf(name)
		tools.forget()
		if entry is None:
			# In no pack: what is closest and here is said, and winget is asked about it.
			found = "" if shelfFor(plugin).find(name) else psalike.said(tools.suggestion(name, _facts(plugin)))
			try:
				return getAny(plugin, task, name, request, why=found)[1]
			except ToolError as e:
				raise ToolError(" ".join(part for part in (str(e), found) if part))
		wanted = name if name in entry["tools"] else ""
		if tools.present(entry):
			where = tools.resolve(wanted) if wanted else None
			return (
				f"{entry['name']} is on this computer already" + (f", and {wanted} with it, at {where.path}" if where else "")
				+ ". " + ("VisionClaw installed it." if tools.ours(entry) else "VisionClaw did not install it; it uses its tools where you name one.")
				+ " Nothing was downloaded.")
		answer, said = offerAndInstall(plugin, task, entry, request, wanted, closest=False)
		if answer == "installed" and wanted:
			said += f" To use it, name it in what you ask, as in: use {wanted} to find the lines that mention a word in my documents folder." if wanted == "grep" else ""
		return said

	def getForApart(task, ident, request):
		"""One of the tools that take a program apart (claw/revtools.py), asked for by name; Ghidra brings the Java it needs."""
		kit = taketools.kitFor(plugin)
		wanted = [revtools.GHIDRA, revtools.JAVA] if ident == revtools.GHIDRA else [ident]
		missing = kit.missing(wanted, task.cancel)
		if not missing:
			return f"{revtools.CATALOG[ident]['name']} is on this computer already, at {kit.find(ident, task.cancel)}. Nothing was downloaded."
		if kit.room(missing):
			raise ToolError(kit.room(missing))
		if plugin.clawAsk(revtools.question(missing, [one for one in wanted if one not in missing]), ["Yes, download " + ("it" if len(missing) == 1 else "them"), "No"]) != 0:
			return "You said no, so nothing was downloaded."
		taketools.fetch(plugin, task, missing, request)
		return f"{revtools.CATALOG[ident]['name']} is ready. To use it, say: decompile, and the name of a program's file."

	def remove(task, asked):
		tools = toolsFor(plugin)
		request = str(asked or getattr(task, "request", "") or "")
		wish = toolpacks.wish(request) or toolpacks.wish(str(getattr(task, "request", "") or "")) or {}
		name = wish.get("tool") or ""
		tools.forget()
		if wish.get("away") is not None:
			return away(plugin, task, wish["away"], request)
		if not wish and (uninstall.maybe(request) or uninstall.maybe(getattr(task, "request", ""))):
			return away(plugin, task, None, request)
		if wish.get("library"):
			return f"VisionClaw did not install a Python library called {wish['library']}, so it does not remove it. Nothing was removed."
		several = _theirTools(plugin) if wish.get("all") or not name and not wish.get("tools") else []
		if len(several) > 1:
			# "Remove the tools you downloaded": one question for all of them.
			return goAway(plugin, task, [], several)
		if wish.get("tools"):
			return "\n".join(removeAny(plugin, task, one, mustAgree) or f"{one} is not on this computer, and VisionClaw did not install it. Nothing was removed." for one in wish["tools"])
		kit, apart = taketools.kitFor(plugin), []
		if name in revtools.CATALOG or wish.get("all") or not name:
			apart = [name] if name in revtools.CATALOG else [ident for ident in revtools.CATALOG if kit.ours(ident)]
			for number, ident in enumerate(apart):
				if kit.ours(ident):
					mustAgree(f"Remove {revtools.CATALOG[ident]['name']}? VisionClaw downloaded it. " + ("Nix takes it out of your profile" if host.LINUX else f"Its folder, {revtools.megabytes(revtools.CATALOG[ident]['unpacked'])}, is deleted") + ". You can have it downloaded again any time.")
				apart[number] = kit.remove(ident)[1]
			if name in revtools.CATALOG:
				return " ".join(apart)
		if wish.get("all") or not name:
			ours = [entry for entry in toolpacks.CATALOG if tools.ours(entry)]
			apart += [removeAny(plugin, task, entry["source"], mustAgree) for entry in shelfFor(plugin).ours()]
			if not ours and apart:
				return " ".join(apart)
			if not ours:
				return "VisionClaw has not downloaded or installed any tool on this computer, so there is nothing to remove."
			entries = ours
		else:
			entry = toolpacks.packOf(name)
			if entry is None:
				found = tools.resolve(name)
				if shelfFor(plugin).oursOf(name):
					return removeAny(plugin, task, name, mustAgree)
				return (
					(f"{name} is on this computer, at {found.path}, but it did not come from VisionClaw, so VisionClaw does not remove it."
						if found else f"{name} is not on this computer, and VisionClaw did not download it.") + " Nothing was removed.")
			entries = [entry]
		said = list(apart)
		for entry in entries:
			if not tools.ours(entry):
				said.append(tools.remove(entry)[1])
				continue
			question = tools.removeQuestion(entry)
			if name and name in entry["tools"]:
				question = (
					f"{name} is one of the {len(entry['tools'])} tools of {entry['name']}, which are one program: removing it "
					"removes all of them. " + question)
			mustAgree(question)
			_worked, text = _job(
				plugin, task, f"removing {entry['name']}", "Waiting for winget to uninstall it",
				lambda entry=entry: tools.remove(entry, getattr(task, "cancel", None)))
			said.append(text)
		return " ".join(said)

	add("tools_info",
		"say which command-line tools VisionClaw downloaded or installed, how much room they take, when each was last "
		"used, and which it can download",
		info, {"asked": asked}, looks=True, title="Looking at the tools VisionClaw downloaded", tell=VERBATIM)

	add("get_tool",
		"download and install a command-line tool such as grep from VisionClaw's own catalog, after a question that says "
		"what it is, where it comes from, what it changes on the computer and how to remove it",
		get, {"asked": asked}, changes=True, title="Getting ready to ask about a download", tell=VERBATIM, readback=STATE)

	add("remove_tool",
		"remove a command-line tool that VisionClaw downloaded or installed, after a question",
		remove, {"asked": asked}, changes=True, title="Looking at the tool to remove", tell=VERBATIM, readback=STATE)
