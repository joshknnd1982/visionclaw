# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Tools that can be downloaded (claw/toolpacks.py), the closest similar tool or command (claw/psalike.py), and a
tool run without a shell for an ability (claw/psabilities.py, claw/psflow.attemptTool).

NOTHING IS INSTALLED, REMOVED OR DOWNLOADED HERE, AND WINGET IS NEVER CALLED. Windows is a stand-in (a made-up
registry, made-up folders, a made-up PATH), and so is the runner: where the test's "winget" is handed the install
command, the stand-in makes the made-up folder as the real installer would; where a "tool" is run, the stand-in
answers. The real computer is only ever asked what Python itself can read without starting anything.

THE CATALOG IS PINNED HERE. This test fails when the catalog, its one entry or its servers change: an entry is
added only with the owner's yes (CLAUDE.md, the seventh exception under "Local only"), and its values are a new
reading of winget's own list, never a guess.

  python tests/test_toolpacks.py
"""
import datetime
import json
import os
import re
import shutil
import tempfile
import threading

import harness  # noqa: F401
from visionClaw.claw import psabilities, psalike, pserrors, psflow, psforms, pskeep, toolpacks

BASE = tempfile.mkdtemp(prefix="visionclaw-tools-")
PF = r"C:\Program Files"
FOLDER = PF + r"\coreutils"
BIN = FOLDER + r"\bin"
WINGET = r"C:\Users\test\AppData\Local\Microsoft\WindowsApps\winget.exe"
WINDOWS = r"C:\Windows"


def check(condition, message):
	if not condition:
		raise AssertionError(message)


class Task:
	def __init__(self, request=""):
		self.request, self.cancel = request, threading.Event()


class Done:
	def __init__(self, out="", exit=0, ended="", err="", problem=""):
		self.out, self.err, self.exit, self.ended, self.problem = out, err, exit, ended, problem
		self.errors, self.seconds = [], 0.1

	@property
	def worked(self):
		return not self.ended and self.exit == 0

	def facts(self):
		return {"exit": self.exit, "ended": self.ended, "worked": self.worked}


class Windows(toolpacks.System):
	"""A made-up Windows: files, folders, a registry, a PATH. Nothing of the real computer is read."""

	def __init__(self):
		self.files = {WINGET: 100, WINDOWS + r"\System32\findstr.exe": 10, WINDOWS + r"\System32\where.exe": 10}
		self.registry = {}
		self.machine = [WINDOWS + r"\System32", WINDOWS]
		self.user = [r"C:\Users\test\AppData\Local\Microsoft\WindowsApps"]
		self.process = list(self.machine)
		self.free = 50 * 1024 * 1024 * 1024
		self.held = 0

	def env(self, name):
		return {"ProgramW6432": PF, "ProgramFiles": PF, "LOCALAPPDATA": r"C:\Users\test\AppData\Local", "SystemRoot": WINDOWS}.get(name, "")

	def isFile(self, path):
		return path in self.files

	def isDir(self, path):
		prefix = path.rstrip("\\") + "\\"
		# Only the made-up folders, and the test's own temporary folder: nothing of the real computer is looked at, so
		# the test gives the same answer whether or not the tools are really installed here.
		return any(name.startswith(prefix) for name in self.files) or (os.path.isdir(path) and (
			os.path.normcase(path).startswith(os.path.normcase(BASE)) or os.path.normcase(path).startswith(os.path.normcase(tempfile.gettempdir()))))

	def listDir(self, path):
		prefix = path.rstrip("\\") + "\\"
		return sorted({name[len(prefix):].split("\\")[0] for name in self.files if name.startswith(prefix)})

	def fileSize(self, path):
		return self.files.get(path, 0)

	def folderSize(self, path):
		return self.held

	def diskFree(self, path):
		return self.free

	def regValue(self, hive, key, name):
		return self.registry.get((hive, key, name))

	def regKey(self, hive, key):
		return any(found[:2] == (hive, key) for found in self.registry)

	def machinePath(self):
		return list(self.machine)

	def userPath(self):
		return list(self.user)

	def processPath(self):
		return list(self.process)


class Runner:
	"""Stands in for psrun.native. `winget install` makes the made-up folder the way the real installer would, as
	far as its script was read: one program, a name for every command in bin, the registry key with DefaultFind
	and DefaultSort, and bin on the system PATH only with the task addtopath. A tool answers with what the test
	gave it."""

	def __init__(self, system):
		self.system, self.calls = system, []
		self.fail = ""          # "" or what winget does instead: "refused", "stopped", "ignores-tasks"
		self.help = {"grep": "--fixed-strings --ignore-case --line-number --with-filename --regexp=PATTERN --max-count=NUM --binary-files=TYPE", "wc": "--lines --words --chars --bytes", "head": "--lines=NUM", "tail": "--lines=NUM", "sort": "--ignore-case --reverse --unique --numeric-sort --output=FILE"}
		self.answers = {}

	def __call__(self, path, arguments, cancel=None, timeout=60, **more):
		arguments = list(arguments)
		self.calls.append((path, arguments, timeout))
		check(os.path.isabs(path), "a program is run by its full path")
		check(all(isinstance(argument, str) for argument in arguments), "arguments are a list of texts")
		if path == WINGET and arguments[:1] == ["install"]:
			return self._install(arguments)
		if path == WINGET and arguments[:1] == ["uninstall"]:
			return self._uninstall()
		name = os.path.splitext(os.path.basename(path))[0]
		if arguments == ["--version"]:
			return Done(f"{name} (uutils coreutils) 0.13.0\n")
		if arguments == ["--help"]:
			return Done(f"Usage: {name} [OPTION]... [FILE]...\n{self.help.get(name, '')}\n")
		return self.answers.get(name, Done(""))

	def _install(self, arguments):
		if self.fail == "refused":
			return Done("Installer failed with exit code: 5\nThe requested operation requires elevation.", exit=1)
		if self.fail == "stopped":
			return Done("", exit=None, ended="stopped")
		tasks = next(argument for argument in arguments if argument.startswith("/MERGETASKS=")).split("=", 1)[1].split(",")
		on = {task for task in tasks if not task.startswith("!")}
		if self.fail == "ignores-tasks":
			on = {"addtopath", "corefind", "coresort"}
		system = self.system
		system.files[FOLDER + r"\coreutils.exe"] = 18 * 1024 * 1024
		for name in toolpacks.COMMANDS:
			system.files[BIN + "\\" + name + ".exe"] = 18 * 1024 * 1024
		# As the real installer did on 2026-11-20: bin held 79 programs, the 78 commands and the pack's own manager.
		system.files[BIN + r"\coreutils-manager.exe"] = 18 * 1024 * 1024
		system.files[BIN + r"\_why_is_this_700MB_.txt"] = 100
		key = r"SOFTWARE\Microsoft\coreutils"
		system.registry[("HKLM", key, "DefaultFind")] = 1 if "corefind" in on else 0
		system.registry[("HKLM", key, "DefaultSort")] = 1 if "coresort" in on else 0
		if "addtopath" in on:
			system.machine.insert(0, BIN)
		return Done("Found Coreutils for Windows [Microsoft.Coreutils] Version 2026.9.3\nSuccessfully installed\n")

	def _uninstall(self):
		system = self.system
		for name in [name for name in system.files if name.startswith(FOLDER + "\\")]:
			del system.files[name]
		# As at the first real removal: when winget returns, the uninstaller's own program is still in the folder. It
		# goes a moment later, which the stand-in for waiting does (settle).
		system.files[FOLDER + r"\unins000.exe"] = 1
		for found in [found for found in system.registry if found[1] == r"SOFTWARE\Microsoft\coreutils"]:
			del system.registry[found]
		system.machine = [part for part in system.machine if part != BIN]
		return Done("Successfully uninstalled\n")


def settle(system, after=2, waits=None):
	"""Stands in for waiting: nothing really waits. After `after` looks the uninstaller's own program is gone, as it
	was a few seconds after the first real removal; with after=None it never goes."""
	looks = [0]

	def wait(cancel, seconds):
		looks[0] += 1
		if waits is not None:
			waits.append(seconds)
		if after is not None and looks[0] >= after:
			system.files.pop(FOLDER + r"\unins000.exe", None)
		return True
	return wait


def make(day="2026-11-20", after=2, waits=None):
	folder = os.path.join(BASE, "data-" + str(len(os.listdir(BASE))), "tools")
	system = Windows()
	runner = Runner(system)
	clock = [datetime.datetime.fromisoformat(day + "T12:00:00").timestamp()]
	tools = toolpacks.Tools(folder, system=system, run=runner, clock=lambda: clock[0], wait=settle(system, after, waits))
	return tools, system, runner, clock


ENTRY = toolpacks.CATALOG[0]


def testCatalog():
	# Pinned: what the owner said yes to on 2026-11-20, and what was read that day.
	check([entry["id"] for entry in toolpacks.CATALOG] == ["microsoft-coreutils"], "the catalog holds only Microsoft Coreutils")
	check(toolpacks.HOSTS == ("github.com",) and toolpacks.ROUTES == ("winget",), "the servers and the routes are as the owner allowed")
	check(ENTRY["source"] == "Microsoft.Coreutils" and ENTRY["version"] == "2026.9.3", "the winget id and the version as read")
	check(ENTRY["sha256"] == "5600CAF3EA219274FEB3E8F8B626A80263EB5C41D531E36A0ACBC72CC670A229", "the installer's SHA-256 as read")
	check(ENTRY["url"] == "https://github.com/microsoft/coreutils/releases/download/v2026.9.3/coreutils-2026.9.3-x64.exe", "the address as read")
	check(ENTRY["size"] == 5152000 and ENTRY["licence"] == "the MIT License" and ENTRY["admin"] is True, "size, licence, administrator")
	check((ENTRY["pathTask"], ENTRY["otherTasks"]) == ("addtopath", ("corefind", "coresort")), "the installer's tasks as its script names them")
	check(ENTRY["uninstallKey"] == "{84814416-E113-451B-B34C-95A3B4A259A1}_is1", "the uninstall key from the installer's AppId")
	check(toolpacks.checkEntry(ENTRY) == [], "the entry passes its own checks")
	check(len(toolpacks.COMMANDS) == 78 and set(ENTRY["tools"]) == set(toolpacks.COMMANDS), "the 78 commands of the pack")
	# Corrected from the real install of 2026-11-20: the pack has paste and no la, unlike Microsoft's published list.
	check("paste" in toolpacks.COMMANDS and "la" not in toolpacks.COMMANDS, "the commands as the installed pack has them")
	# An entry that names another server, another route or a script is refused.
	for change, word in (
			({"url": "https://example.com/x.exe"}, "server"), ({"url": "http://github.com/x.exe"}, "server"), ({"route": "download"}, "route"),
			({"source": "Some Thing; calc"}, "winget id"), ({"sha256": "abc"}, "SHA-256"), ({"pathTask": "add to path"}, "task"),
			({"folder": "..\\Windows"}, "folder"), ({"version": ""}, "version")):
		check(any(word in sentence for sentence in toolpacks.checkEntry(dict(ENTRY, **change))), f"a changed {word} is refused")
	# Every class of the plan's Part 04 is met, and what deletes, runs other things or never ends is not run on a file.
	classes = {kind for kind, _says in toolpacks.COMMANDS.values()}
	check(classes == {toolpacks.READ, toolpacks.NEW, toolpacks.DELETE, toolpacks.RUNS, toolpacks.SYSTEM, toolpacks.ENDLESS}, "every class is met")
	for name in toolpacks.ON_FILE:
		check(toolpacks.COMMANDS[name][0] == toolpacks.READ, f"{name} is run on a file, so it must only read")
	for name in ("rm", "rmdir", "unlink", "xargs", "env", "find", "tee", "cp", "mv", "yes", "sleep", "date", "hostname", "split", "truncate", "touch"):
		check(name not in toolpacks.NATIVE, f"{name} is never run for an ability")
	check("--output=" not in toolpacks.NATIVE["sort"]["options"] and "-o" not in toolpacks.NATIVE["sort"]["options"], "sort is never told to write a file")
	for name, (kind, says) in toolpacks.COMMANDS.items():
		check(says and says[0].islower() and not says.endswith(".") and "`" not in says, f"{name}: what it does is a plain clause")
	print("  the catalog is the one entry the owner allowed, with the values read on 2026-11-20; a changed entry is refused")


def testResolve():
	tools, system, runner, _clock = make()
	check(tools.resolve("grep") is None, "grep is not here at first")
	found = tools.resolve("findstr")
	check(found is not None and found.how == "windows" and found.path == WINDOWS + r"\System32\findstr.exe", "findstr comes with Windows, by its full path")
	check(tools.resolve("findstr.exe").path == found.path and tools.resolve("FINDSTR").path == found.path, "with its ending, in capitals")
	# A folder that is only in the registry's PATH, not in this program's: a program started earlier does not see it.
	system.user.append(r"C:\Tools")
	system.files[r"C:\Tools\jq.exe"] = 5
	tools.forget()
	check(tools.resolve("jq").how == "path" and "did not come from VisionClaw" in tools.cameFrom(tools.resolve("jq")), "found through the registry's PATH")
	# Names that are no plain name are never looked for.
	for name in ("..\\..\\x", "a b", "", "x;y", "C:\\Windows\\System32\\cmd"):
		check(tools.resolve(name) is None, f"{name!r} is no tool's name")
	# A short name of PowerShell hides a tool; the resolver only ever gives full paths, so nothing is left to a shell.
	system.files[BIN + r"\sort.exe"] = 1
	system.files[FOLDER + r"\coreutils.exe"] = 1
	system.files[WINDOWS + r"\System32\sort.exe"] = 1
	tools.forget()
	check(tools.resolve("sort").path == BIN + r"\sort.exe" and tools.resolve("sort").how == "pack", "a pack's own folder comes before the PATH")
	print("  a tool is found by its full path: a pack's folder, then the PATH rebuilt from the registry; odd names are refused")


def testQuestion():
	tools, system, runner, _clock = make()
	uac = "Windows will not ask you again: on this computer it gives administrator rights without a question, so your answer here is the only one."
	question = tools.question(ENTRY, "use grep to find budget in my work folder", "grep", None, uac)
	for needed, what in (
			("You asked: use grep to find budget in my work folder", "the request, whole"),
			("grep is not on this computer", "what is missing"),
			("Select-String", "the closest that is here"),
			("Can VisionClaw use commands to download", "the owner's own words"),
			("Microsoft Coreutils for Windows", "the tool"),
			("78 tools", "how many"), ("2026.9.3", "the version"), ("the MIT License", "the licence"),
			("winget", "how it is fetched"), ("github.com", "where from"), ("4.9 MB", "its size"),
			("C:\\Program Files\\coreutils", "where it goes"), ("every user", "for whom"), ("administrator rights", "what it needs"),
			(uac, "whether Windows asks again"), ("list of installed programs", "what it adds"), ("registry", "the registry key"),
			("system PATH", "the PATH"), ("find and sort", "find and sort"), ("measured after the install", "the room it takes"),
			("remove coreutils", "how to remove it"), ("Nothing else on this computer is touched", "nothing else")):
		check(needed in question, f"the question says {what}")
	check("PowerShell profile here" in question, "no profile is changed where PowerShell 7 is not there")
	system.files[r"C:\Windows\pwsh.exe"] = 1
	tools.forget()
	check("PowerShell 7" in tools.question(ENTRY, "", "", None, uac), "where PowerShell 7 is there, its profile is named")
	check(tools.choices(True) == ["Yes, download and install it", "Yes, and also put its commands on the PATH", "No, use the closest that is already here", "No, do nothing"], "the answers offered")
	check(len(tools.choices(False)) == 3, "without something closest, three answers")
	for banned in ("click", "look at", "see the", "```", "**"):
		check(banned not in question, "nothing in the question needs sight or is Markdown")
	# The command line is plain code's, from the catalog entry and nothing else.
	check(tools.installArguments(ENTRY) == [
		"install", "--id", "Microsoft.Coreutils", "--exact", "--source", "winget", "--version", "2026.9.3", "--silent",
		"--accept-package-agreements", "--accept-source-agreements", "--disable-interactivity", "--custom",
		"/MERGETASKS=!addtopath,!corefind,!coresort"], "winget's arguments, every task named and off")
	check(tools.installArguments(ENTRY, True)[-1] == "/MERGETASKS=addtopath,!corefind,!coresort", "with the PATH chosen, find and sort still stay Windows' own")
	check(tools.removeArguments(ENTRY) == ["uninstall", "--id", "Microsoft.Coreutils", "--exact", "--silent", "--accept-source-agreements", "--disable-interactivity"], "the removal's arguments")
	print("  the question names the tool, why, the closest here, size, source, licence, every change and how to remove it")


def testInstallAndRemove():
	tools, system, runner, clock = make()
	before = list(system.machine)
	worked, text = tools.install(ENTRY, "download grep")
	check(worked, text)
	path, arguments, timeout = runner.calls[0]
	check(path == WINGET and arguments == tools.installArguments(ENTRY) and timeout == toolpacks.INSTALL_SECONDS, "winget by its full path, with the catalog's arguments")
	check(system.machine == before and "The system PATH is as it was" in text, "the system PATH was left alone, and that is said after looking")
	check("What find and sort mean in a command window is as it was" in text, "find and sort were left alone, read back from the registry")
	check("78 commands" in text and "grep (uutils coreutils) 0.13.0" in text and "18 MB" in text, "the commands counted, the first run's answer, the room measured")
	# The question before and the answer after give the same number (found inside NVDA on 2026-11-25: "78 tools", then
	# "79 commands", because the pack's own manager was counted as a command).
	asked = re.search(r"(\d+) tools, free", tools.question(ENTRY, "download grep", "grep", None, "")).group(1)
	said = re.search(r"with (\d+) commands", text).group(1)
	check(asked == said == "78", f"the question says {asked} tools and the answer {said} commands")
	check("coreutils-manager" not in tools.commands(ENTRY), "the pack's own manager is no command of it")
	check((BIN + r"\grep.exe", ["--version"], toolpacks.LOOK_SECONDS) in runner.calls, "the first run of a new tool only reads")
	found = tools.record(ENTRY["id"])
	check(found["state"] == "installed" and found["request"] == "download grep" and found["when"] == "2026-11-20", "the manifest: state, the request whole, the day")
	check(found["size"] == 18 * 1024 * 1024 and len(found["commands"]) == 78 and found["onPath"] is False and found["route"] == "winget", "the manifest: size as measured, commands as found")
	check(found["verified"]["grep"] and "--regexp=" in found["verified"]["grep"], "each option was looked for in the tool's own help")
	with open(tools.path, encoding="utf-8") as f:
		check(json.load(f)["tools"][0]["id"] == "microsoft-coreutils", "tools.json is on the disk")
	check(tools.resolve("grep").path == BIN + r"\grep.exe" and tools.ours(ENTRY), "grep is found now, by its full path")
	check(tools.install(ENTRY, "again")[0] is False, "it is not installed a second time")
	info = tools.infoText()
	for needed in ("VisionClaw installed one set of tools", "version 2026.9.3", "2026-11-20", "\"download grep\"", "78 commands", "18 MB", "No tool of it has been used yet", "not on the PATH", "remove coreutils"):
		check(needed in info, f"what was downloaded is said whole: {needed}")
	# Used: the day is kept. Sixty days later it is offered for removal, once, and never removed by itself.
	tools.used("grep")
	check(tools.record(ENTRY["id"])["lastUsed"] == "2026-11-20" and "last used on 2026-11-20" in tools.infoText(), "the last use is kept")
	check(tools.unused() == "", "used today: nothing is offered")
	clock[0] += 61 * 86400
	offer = tools.unused()
	check(offer.startswith("This is said once") and "61 days" in offer and "remove coreutils" in offer and "asks you first" in offer, "offered once after sixty days without use")
	check(tools.unused() == "" and tools.present(ENTRY), "said once, and nothing was removed")
	# Removing.
	question = tools.removeQuestion(ENTRY)
	check("Remove Microsoft Coreutils for Windows" in question and FOLDER in question and "78 commands" in question and "Nothing else is touched" in question, "the removal's question")
	worked, text = tools.remove(ENTRY)
	check(worked and "was removed" in text and "Nothing of it is left" in text, text)
	check(runner.calls[-1][:2] == (WINGET, tools.removeArguments(ENTRY)), "winget uninstalls it")
	check(not tools.present(ENTRY) and tools.resolve("grep") is None and tools.record(ENTRY["id"])["state"] == "removed", "gone, and the manifest says so")
	check("VisionClaw has not downloaded or installed any tool" in tools.infoText() and "It was removed again on" in tools.infoText(), "afterwards the list is empty and says it was removed")
	check(tools.remove(ENTRY)[0] is False, "nothing to remove a second time")
	# The folder goes a moment after winget returns (the first real removal, 2026-11-20): VisionClaw looks again before
	# it says that something was left; where the folder really stays, it says so, after a few seconds and no longer.
	waits = []
	tools, system, runner, _clock = make(after=3, waits=waits)
	tools.install(ENTRY, "download grep")
	worked, text = tools.remove(ENTRY)
	check(worked and "Nothing of it is left" in text and len(waits) == 3, f"looked again until the folder was gone: {text} {waits}")
	waits = []
	tools, system, runner, _clock = make(after=None, waits=waits)
	tools.install(ENTRY, "download grep")
	worked, text = tools.remove(ENTRY)
	check(worked and "The uninstaller left behind: the folder" in text, text)
	check(sum(waits) == toolpacks.SETTLE_SECONDS, f"and it stops looking after {toolpacks.SETTLE_SECONDS} seconds: {sum(waits)}")
	stopped = threading.Event()
	stopped.set()
	check(toolpacks._wait(stopped, 30) is False, "a wait ends at once when the request is stopped")
	print("  installed through the stand-in winget, read back, written to tools.json, used, offered once when unused, removed, read back")


def testNotAsAsked():
	# The user chose the PATH: it is put there, and said.
	tools, system, runner, _clock = make()
	worked, text = tools.install(ENTRY, "download grep", onPath=True)
	check(worked and BIN in system.machine and "on the system PATH now, as you chose" in text and tools.record(ENTRY["id"])["onPath"], "the PATH as the user chose")
	check("its folder on the system PATH" not in tools.remove(ENTRY)[1], "and taken off again by the uninstaller")
	# An installer that ignores the switch: said plainly, with how to undo it. Nothing is claimed that was not read back.
	tools, system, runner, _clock = make()
	runner.fail = "ignores-tasks"
	worked, text = tools.install(ENTRY, "download grep")
	check(worked and "although VisionClaw asked it not to" in text and "DefaultFind and DefaultSort" in text and "remove coreutils" in text, "what the installer did against the request is said")
	check("The system PATH is as it was" not in text, "never said to be unchanged where it changed")
	# Refused by Windows: nothing recorded, what winget said is passed on.
	tools, system, runner, _clock = make()
	runner.fail = "refused"
	worked, text = tools.install(ENTRY, "download grep")
	check(not worked and "was not installed" in text and "requires elevation" in text and "Nothing was written" in text, text)
	check(tools.record(ENTRY["id"]) is None and not os.path.isfile(tools.path), "a failed install leaves nothing in the manifest")
	check(len(runner.calls) == 1, "and winget is not tried again")
	# Stopped: said that an installer that already began may still finish, because VisionClaw cannot end it.
	tools, system, runner, _clock = make()
	runner.fail = "stopped"
	worked, text = tools.install(ENTRY, "download grep")
	check(not worked and "You stopped it" in text and "may still finish" in text, text)
	# No winget, no room, already there, not ours.
	tools, system, runner, _clock = make()
	del system.files[WINGET]
	check("winget" in tools.install(ENTRY, "x")[1] and not runner.calls, "without winget nothing is tried")
	tools, system, runner, _clock = make()
	system.free = 50 * 1024 * 1024
	check("free" in tools.roomProblem(ENTRY) and tools.install(ENTRY, "x")[0] is False and not runner.calls, "too little room: refused before anything is run")
	tools, system, runner, _clock = make()
	system.held = 600 * 1024 * 1024
	os.makedirs(tools.folder, exist_ok=True)
	check("more than the 500 MB" in tools.roomProblem(ENTRY), "the tools folder over its budget: said first")
	tools, system, runner, _clock = make()
	system.files[FOLDER + r"\coreutils.exe"] = 1
	system.files[BIN + r"\grep.exe"] = 1
	worked, text = tools.remove(ENTRY)
	check(not worked and "did not install it" in text and not runner.calls, "what VisionClaw did not install, it does not remove")
	check("VisionClaw did not install it" in tools.infoText() and "which was on this computer already" in tools.cameFrom(tools.resolve("grep")), "and says so")
	print("  the PATH only where chosen; an installer that ignores the switch is said; refused, stopped, no winget, no room, not ours")


def testWish():
	for request, job, tool in (
			("what tools did you download", "tools_info", ""), ("how much room do the tools you downloaded take up", "tools_info", ""),
			("download grep", "get_tool", "grep"), ("install microsoft coreutils", "get_tool", "coreutils"),
			("can you get grep for me", "get_tool", "grep"), ("download the tool called tac", "get_tool", "tac"),
			("remove grep", "remove_tool", "grep"), ("uninstall coreutils", "remove_tool", "coreutils"),
			("remove the tools you downloaded", "remove_tool", ""), ("take grep off my computer", "remove_tool", "grep")):
		found = toolpacks.wish(request)
		check(found is not None and found["job"] == job and found["tool"] == tool, f"{request!r} is {job} for {tool!r}, not {found}")
	for request in (
			"download the speech model", "remove the training material", "delete report.txt", "get the latest nvda developer guides",
			"how do i install grep on windows", "why is grep not on windows", "remove the notes on this program", "find the download button",
			"get more", "remove sort", "download find", "install the clock add-on", "what tools does nvda have for reading tables",
			"sort this column by date", "delete the first line", "get the date", "remove the link", "download this file", "get help",
			"remove everything you downloaded", "what can you download for me", "install this program", "delete tac.txt"):
		check(toolpacks.wish(request) is None, f"{request!r} asks for no tool: {toolpacks.wish(request)}")
	print("  what the words ask of tools is read by plain code, and an everyday word alone names no tool")


def testNative():
	abilities = psabilities.Abilities()
	check(not abilities.problems, f"every ability loads: {abilities.problems}")
	withTool = {ability.slug: ability for ability in abilities.all() if ability.native}
	check(set(withTool) == {"search-text", "search-in-file", "count-lines", "first-lines", "last-lines", "sorted-lines", "file-checksum", "tool-on-file"}, sorted(withTool))
	for ability in withTool.values():
		check(ability.looks and all(tool in toolpacks.NATIVE for tool in ability.needs), f"{ability.slug} names only tools VisionClaw runs, and only looks")
	# A text of the user's stands only after an option and an equals sign, so it is never read as an option.
	text = "-rf --output=C:\\x \"quoted\" 'single' $HOME `tick` ; & |"
	tool, args, options, places = psabilities.nativeArgs(withTool["search-text"], {"text": text, "paths": [r"C:\Users\t\Documents\a.txt", r"C:\Users\t\Documents\b c.txt"]})
	check(tool == "grep" and args[-3] == "--regexp=" + text and args[-2:] == places and "--regexp=" in options, "the text is one argument, behind its option")
	allowed = toolpacks.NATIVE["grep"]["options"]
	check(all(not argument.startswith("-") or argument in allowed or argument.split("=")[0] + "=" in allowed for argument in args), "every option is one VisionClaw allows")
	tool, args, _options, _places = psabilities.nativeArgs(withTool["file-checksum"], {"file": r"C:\Users\t\x.bin", "algorithm": "SHA384"})
	check((tool, args) == ("sha384sum", [r"C:\Users\t\x.bin"]), "the tool's name from the choice of checksum")
	tool, args, _options, _places = psabilities.nativeArgs(withTool["first-lines"], {"file": r"C:\Users\t\x.txt", "count": 7})
	check((tool, args) == ("head", ["--lines=7", r"C:\Users\t\x.txt"]), "a number behind its option")
	# What a native line may not be: each is refused when the ability is loaded.
	base = "---\nname: X\ndescription: Y.\ntype: text\nwhen: zzz\nparams:\n- text | string | words\n- file | file | the file\n- new | newfile | a new file\n{}\n---\n"
	for line, why in (
			("native: rm {file}", "no tool called rm"), ("native: sort --output={file} {file}", "does not allow"), ("native: grep {text} {file}", "right after an option"),
			("native: grep -e {text} {file}", "does not allow"), ("native: xargs {file}", "no tool called xargs"), ("native: find {file}", "no tool called find"),
			("native: tee {new}", "no tool called tee"), ("native: grep --regexp={text}{file}", "two fields"), ("native: {text} {file}", "names no tool"),
			("native: sort {file}\nrisk: FILES_NEW", "only looks")):
		wrong = psabilities.check(psabilities.parse(base.format(line), "x"))
		check(any(why in sentence for sentence in wrong), f"{line!r} is refused ({why}): {wrong}")
	# What a tool wrote is said as it is, with a full path said as the file's name.
	said = psabilities.saidNative(withTool["search-text"], "grep", Done(r"C:\Users\t\Documents\a.txt:3:the budget" + "\r\n" + r"C:\Users\t\Documents\b c.txt:9:Budget 2027" + "\n"), places, {"text": "budget"})
	check("grep wrote 2 lines:" in said and "a.txt:3:the budget" in said and "b c.txt:9:Budget 2027" in said and "C:\\Users" not in said, said)
	check(psabilities.saidNative(withTool["search-text"], "grep", Done(""), places, {"text": "budget"}) == "No line in those files has budget.", "nothing found is said in the ability's own words")
	print("  a native line names only allowed tools and options; the user's text can never be read as an option; output said as written")


class Flow:
	"""Stands in for claw/psflow.Flow where only a tool is run: the real attemptTool, with a stand-in for the asking,
	the history and the runner."""


def flowFor(runner, user, mode=psflow.EVERY):
	keep = pskeep.Keep(os.path.join(BASE, "ps-" + str(len(os.listdir(BASE)))))
	return psflow.Flow(
		keep, lambda: None, lambda *a, **k: None, lambda *a, **k: None, user, lambda question: True, mode=lambda: mode,
		native=lambda path, arguments, **options: runner(path, arguments, **options)), keep


def testToolRun():
	tools, system, runner, _clock = make()
	tools.install(ENTRY, "download grep")
	runner.answers["grep"] = Done("C:\\Users\\t\\a.txt:3:the budget\n")
	asked = []

	def user(question, labels):
		asked.append((question, labels))
		return user.answer(labels)
	user.answer = lambda labels: 0
	flow, keep = flowFor(runner, user)
	task = Task("use grep to find budget")
	path = tools.resolve("grep").path
	outcome = flow.attemptTool(task, path, ["--regexp=budget", r"C:\Users\t\a.txt"], task.request, "It runs grep, one of the tools of Microsoft Coreutils for Windows. It only looks.", tool="grep", quiet=(1,))
	check(outcome.ran and not outcome.category and outcome.done.out.startswith("C:\\Users"), "it ran after a yes")
	question, labels = asked[0]
	check("You asked: use grep to find budget" in question and "It only looks" in question and "60 seconds" in question and question.endswith("Run it?"), question)
	check(labels == ["Run it", "Run it, and whatever only looks for the rest of this request", "Read me the command first", "No"], labels)
	check(runner.calls[-1][:2] == (path, ["--regexp=budget", r"C:\Users\t\a.txt"]), "run by its full path with the list of arguments")
	check(len(keep.runs()) == 1, "written to the history like a script")
	# The command read on request; then a no: nothing runs.
	calls = len(runner.calls)
	answers = iter([2, 2])
	user.answer = lambda labels: labels.index("Read me the command first") if "Read me the command first" in labels else labels.index("No")
	outcome = flow.attemptTool(Task("x"), path, ["--regexp=a b", r"C:\x.txt"], "x", "It runs grep.", tool="grep")
	check(outcome.kind == psflow.DECLINED and len(runner.calls) == calls, "a no runs nothing")
	check("exactly as it would be run" in asked[-1][0] and '"--regexp=a b"' in asked[-1][0], "the command is read on request, as it would run")
	# grep ends with 1 where nothing matched: no failure. Another number is one.
	user.answer = lambda labels: 0
	runner.answers["grep"] = Done("", exit=1)
	check(not flow.attemptTool(Task("x"), path, ["--regexp=zzz", r"C:\x.txt"], "x", "It runs grep.", tool="grep", quiet=(1,)).category, "no line matched is no failure")
	runner.answers["grep"] = Done("", exit=2, err="grep: C:\\x.txt: No such file")
	failed = flow.attemptTool(Task("x"), path, ["--regexp=zzz", r"C:\x.txt"], "x", "It runs grep.", tool="grep", quiet=(1,))
	check(failed.category == pserrors.PROGRAM_FAILED and "ended with the number 2" in failed.text and "No such file" in failed.text, failed.text)
	runner.answers["grep"] = Done("", exit=None, ended="stopped")
	check("You stopped it" in flow.attemptTool(Task("x"), path, [], "x", "It runs grep.", tool="grep").text, "a stop is said")
	# "Only when it changes something": a tool that only looks is not asked about; a program from elsewhere always is.
	runner.answers["grep"] = Done("ok\n")
	flow, keep = flowFor(runner, user, psflow.CHANGES)
	count = len(asked)
	flow.attemptTool(Task("x"), path, [], "x", "It runs grep.", tool="grep")
	check(len(asked) == count, "not asked where the user chose that for what only looks")
	flow.attemptTool(Task("x"), r"C:\Tools\grep.exe", [], "x", "It runs grep, which did not come from VisionClaw.", tool="grep", always=True)
	check(len(asked) == count + 1 and "rest of this request" not in " ".join(asked[-1][1]), "a program from elsewhere is asked about every time")
	print("  a tool for an ability: said, asked, run by full path with a list of arguments, written to the history; a no runs nothing")


class Places:
	"""Stands in for psabilities.Places: one folder of the user's with two files."""

	def __init__(self, folder):
		self.folder = folder


def testLadder():
	"""A request that names grep, from the words to the answer, with a stand-in for the question about a download."""
	own = os.path.join(BASE, "own", "Documents")
	work = os.path.join(own, "work")
	os.makedirs(work)
	with open(os.path.join(work, "plan.txt"), "w", encoding="utf-8") as f:
		f.write("first\nthe budget is due\n")
	with open(os.path.join(own, "report.txt"), "w", encoding="utf-8") as f:
		f.write("one\ntwo\n")
	from visionClaw.claw import pscheck
	tools, system, runner, _clock = make()
	abilities = psabilities.Abilities()
	asked, offered = [], []

	def user(question, labels):
		asked.append((question, labels))
		return 0
	flow, keep = flowFor(runner, user)
	answers = {"next": ("closest", "")}

	def getTool(task, tool, request, closest):
		offered.append((tool, request, closest))
		answer = answers["next"]
		if answer[0] == "installed":
			tools.install(ENTRY, request)
		elif answer[0] == "closest":
			tools.decline(ENTRY)
		return answer
	where = pscheck.Where(cwd=own, home=os.path.dirname(own), own=[own], work=os.path.join(BASE, "w"), data=os.path.join(BASE, "vcdata"), addon=os.path.join(BASE, "vcaddon"), nvda=[], env={})
	run = psabilities.Runner(
		abilities, lambda: flow, lambda: psabilities.Places({"documents": own}, where), ask=user, tools=tools, getTool=getTool)
	request = "use grep to find the lines that mention budget in my work folder"
	# 1. grep is not here; the user says: use the closest. VisionClaw's own search does it, and that is said.
	text, data, _changed, _made = run.run(Task(request), request, True)
	check(offered == [("grep", request, True)], "the pack that has grep is offered once, with the request whole")
	check(data["how"] == "pocket" and "the budget is due" in text and "grep is not on this computer, so VisionClaw's own tool did this instead" in text, text)
	check("download grep" in text and not runner.calls, "how to get it is said, and nothing was run or downloaded")
	# 2. Asked again: the question is not put again, because the user chose the closest; it is still said.
	text, data, _changed, _made = run.run(Task(request), request, True)
	check(len(offered) == 1 and "did this instead" in text, "not asked again for every request that names grep")
	# 3. The user says yes: installed by the stand-in, then grep itself is asked about and run.
	tools.data()["declined"].clear()
	answers["next"] = ("installed", "Microsoft Coreutils for Windows is installed.")
	runner.answers["grep"] = Done(os.path.join(work, "plan.txt") + ":2:the budget is due\n")
	text, data, _changed, _made = run.run(Task(request), request, True)
	check(data["how"] == "native" and data["tool"] == "grep", f"grep did it: {data}")
	check("grep wrote:" in text and "plan.txt:2:the budget is due" in text and "Microsoft Coreutils for Windows is installed." in text, text)
	path, arguments, _timeout = runner.calls[-1]
	check(path == BIN + r"\grep.exe" and arguments[-1] == os.path.join(work, "plan.txt") and "--regexp=budget" in arguments, f"by its full path, with plain code's arguments: {arguments}")
	check("It runs grep, one of the tools of Microsoft Coreutils for Windows" in asked[-1][0] and "It only looks" in asked[-1][0] and "to read" in asked[-1][0], asked[-1][0])
	check(tools.record(ENTRY["id"])["lastUsed"] == "2026-11-20", "its use is kept")
	# 4. Without naming a tool, VisionClaw's own search does it as before, and nothing is said about grep.
	plain = "find the lines that mention budget in my work folder"
	text, data, _changed, _made = run.run(Task(plain), plain, True)
	check(data["how"] == "pocket" and "grep" not in text, "the simplest way first: VisionClaw's own tool, no question")
	# 5. An option the installed tool's own help does not name is not used: VisionClaw's own tool does it, and says why.
	tools.record(ENTRY["id"])["verified"]["grep"] = ["--ignore-case"]
	text, data, _changed, _made = run.run(Task(request), request, True)
	check(data["how"] == "pocket" and "does not take the options" in text, text)
	tools.record(ENTRY["id"])["verified"]["grep"] = list(toolpacks.NATIVE["grep"]["options"])
	# 6. A tool run on one file, and one that is not here and that the user will not have downloaded.
	runner.answers["tac"] = Done("two\none\n")
	text, data, _changed, _made = run.run(Task("run tac on report.txt"), "run tac on report.txt", True)
	check(data.get("tool") == "tac" and "tac wrote 2 lines:" in text and runner.calls[-1][1] == [os.path.join(own, "report.txt")], text)
	tools.remove(ENTRY)
	answers["next"] = ("nothing", "")
	text, data, _changed, _made = run.run(Task("run tac on report.txt"), "run tac on report.txt", True)
	check("nothing was downloaded and nothing was run" in text, text)
	# 7. A tool that no pack has: said, with what is closest, and nothing is offered for download.
	system.files.pop(r"C:\Tools\jq.exe", None)
	count = len(offered)
	text, data, _changed, _made = run.run(Task("use jq to read the value of theme in prefs.json"), "what's the alternative to jq on this pc", True)
	check("jq is not on this computer" in text and "ConvertFrom-Json" in text and len(offered) == count, text)
	print("  a named tool: offered once, the closest used and said, installed and run after a yes, VisionClaw's own tool where none is named")


def searched(runner):
	"""Whether grep was run for a search: its own check at an install (--version, --help) is no search."""
	return any(str(call[0]).lower().endswith("grep.exe") and any(str(a).startswith("--regexp=") for a in call[1]) for call in runner.calls)


def testManyFiles():
	"""A folder with more files than are handed to a tool or PowerShell by name (psforms.MAX_FILES). Found on 2026-11-24
	inside NVDA: "use grep to find the lines that mention budget in my documents folder" ended before grep was asked
	about, with a sentence about PowerShell the user had not said, and was tried again six times. Now grep is asked
	about as for any folder, VisionClaw's own tool walks the folder, and only a way that needs every file named says so."""
	own = os.path.join(BASE, "many", "Documents")
	os.makedirs(own)
	for number in range(psforms.MAX_FILES + 5):
		with open(os.path.join(own, f"note{number}.txt"), "w", encoding="utf-8") as f:
			f.write("the budget is due\n" if number == 7 else "nothing here\n")
	from visionClaw.claw import pscheck
	tools, system, runner, _clock = make()
	abilities = psabilities.Abilities()
	asked, offered = [], []

	def user(question, labels):
		asked.append((question, labels))
		return 0
	flow, keep = flowFor(runner, user)
	answers = {"next": ("closest", "")}

	def getTool(task, tool, request, closest):
		offered.append((tool, request, closest))
		answer = answers["next"]
		if answer[0] == "installed":
			tools.install(ENTRY, request)
		elif answer[0] == "closest":
			tools.decline(ENTRY)
		return answer
	where = pscheck.Where(cwd=own, home=os.path.dirname(own), own=[own], work=os.path.join(BASE, "w2"), data=os.path.join(BASE, "vcdata2"), addon=os.path.join(BASE, "vcaddon2"), nvda=[], env={})
	run = psabilities.Runner(
		abilities, lambda: flow, lambda: psabilities.Places({"documents": own}, where), ask=user, tools=tools, getTool=getTool)
	request = "use grep to find the lines that mention budget in my documents folder"
	# 1. grep is not here: asked about, as for a small folder; the closest is VisionClaw's own tool, which walks the folder.
	text, data, _changed, _made = run.run(Task(request), request, True)
	check(offered == [("grep", request, True)], f"grep is asked about whatever the folder's size: {offered}")
	check(data["how"] == "pocket" and "the budget is due" in text and "VisionClaw's own tool did this instead" in text, text)
	check("PowerShell" not in text and not runner.calls, "nothing about PowerShell, which the user did not name, and nothing run")
	# 2. grep is here: it would be handed every file by name, which are too many; VisionClaw's own tool does it and says why.
	tools.data()["declined"].clear()
	answers["next"] = ("installed", "Microsoft Coreutils for Windows is installed.")
	text, data, _changed, _made = run.run(Task(request), request, True)
	check(data["how"] == "pocket" and "the budget is due" in text, text)
	check(f"more than {psforms.MAX_FILES} such files" in text and "more than grep is handed by name at once" in text and "own tool did this instead" in text, text)
	check(not searched(runner), f"grep is not run with too many files to name: {runner.calls}")
	# 3. Without a tool named: VisionClaw's own tool, as before, with nothing said about the number of files.
	plain = "find the lines that mention budget in my documents folder"
	text, data, _changed, _made = run.run(Task(plain), plain, True)
	check(data["how"] == "pocket" and "the budget is due" in text and "more than" not in text, text)
	# 4. With PowerShell named: PowerShell would be handed every file by name; that is said, and nothing is run.
	said = "use powershell to find the lines that mention budget in my documents folder"
	try:
		run.run(Task(said), said, True)
		check(False, "PowerShell is not handed more files than it is handed by name")
	except psabilities.AbilityError as e:
		check(f"more than {psforms.MAX_FILES} such files" in str(e) and "Ask without the word PowerShell" in str(e) and "Nothing was run." in str(e), str(e))
	check(not searched(runner) and not keep.runs(), "nothing was run")
	print("  a folder with too many files to name: grep still asked about, VisionClaw's own tool walks it, a way that names files says so")


def testLoopWords():
	"""A tool a script names that is not here: sorted as a missing tool, the writer told what does the same job on
	this computer, and at the end one sentence on what could bring it. Nothing is downloaded for a tool a model named."""
	import types
	from visionClaw.claw import errors, psloop, pswriter
	done = types.SimpleNamespace(errors=[{
		"message": "The term 'grep' is not recognized as the name of a cmdlet, function, script file, or operable program.",
		"id": "CommandNotFoundException", "category": "ObjectNotFound", "target": "grep"}], nativeExit=None)
	found = pserrors.ofRecords(done)
	check(found.category == pserrors.TOOL_MISSING and found.next == errors.OTHER_WAY, f"a tool's bare name is a missing tool: {found}")
	done.errors[0].update(message="The term 'Get-DiskSpace' is not recognized as the name of a cmdlet.", target="Get-DiskSpace")
	check(pserrors.ofRecords(done).category == pserrors.NOT_RECOGNIZED, "a misspelled command stays a command that is not there")
	for category in (pserrors.TOOL_MISSING, pserrors.NOT_RECOGNIZED):
		hint = errors.named(category, pserrors.RUN_CATEGORIES).hint
		check("grep" not in hint and "Select-String" not in hint and "`" not in hint, "the category's own hint holds no example")
	import test_psalike
	writer = pswriter.Writer(None, "coder", "vision", None, None, facts=test_psalike.FACTS)
	check(writer._nearest("grep") == " grep is not on this computer. What does the same job here: Select-String, findstr.", writer._nearest("grep"))
	check("Get-Disk" in writer._nearest("Get-DiskSpace"), "a made-up command still gets its nearest names")
	tools, system, runner, _clock = make()
	round_ = psloop.Round(1)
	round_.category, round_.records = pserrors.TOOL_MISSING, [{"target": "grep.exe"}]
	state = types.SimpleNamespace(loop=types.SimpleNamespace(tools=tools), rounds=[round_])
	said = psloop._State._toolOffer(state)
	check("grep is not on this computer" in said and "Microsoft Coreutils for Windows" in said and "after it has asked you" in said and "download grep" in said, said)
	check(not runner.calls, "nothing is downloaded because a model named a tool")
	tools.install(ENTRY, "download grep")
	check(psloop._State._toolOffer(state) == "", "nothing is offered where the pack is here")
	round_.records = [{"target": "frobnicate"}]
	check(psloop._State._toolOffer(state) == "", "nothing is offered for a name no pack has")
	print("  a script that names a missing tool: sorted as that, the writer told what does the job here, the download only named")


def main():
	try:
		testLoopWords()
		testCatalog()
		testResolve()
		testQuestion()
		testInstallAndRemove()
		testNotAsAsked()
		testWish()
		testNative()
		testToolRun()
		testLadder()
		testManyFiles()
	finally:
		shutil.rmtree(BASE, ignore_errors=True)
	print("OK")


if __name__ == "__main__":
	main()
