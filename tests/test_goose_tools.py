# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Goose as the user meets it (goosetools.py, goosebridge.py), from the tool to the answer, with stand-ins for NVDA, winget,
the model, GitHub's program and Goose itself (the scripted one of tests/test_goose.py's protocol, which really writes its
files into a folder of the test's own). Git is the real one, only in that folder; without Git on the computer those parts
are left out and that is said. Nothing is installed, no window opens, nothing goes online."""
import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import types
import zipfile

import harness
from visionClaw import psrun
from visionClaw.claw import proving
from visionClaw.claw import changes, cmdline, debuglog, finder, gitjobs, goose, goosefork, goosehints, goosehome, gooserun, languages, psabilities, pscheck, psflow, pykeys, talk, tools
from visionClaw.claw import attached as attachedFiles
from visionClaw.claw import task as taskModule

folder = os.path.realpath(tempfile.mkdtemp(prefix="visionclaw-test-goosetools-"))
documents = os.path.join(folder, "Documents")
os.makedirs(documents)
conf = {"visionClaw": {"gooseShell": "powershell", "gooseAsk": "task", "gooseOffer": "ask", "reasoning": "auto", "gooseTests": False}}


def stand(name, **what):
	"""A module of the add-on's NVDA side, stood in for."""
	module = types.ModuleType(name)
	module.__dict__.update(what)
	sys.modules[name] = module
	if name.startswith("visionClaw."):
		setattr(sys.modules["visionClaw"], name.split(".", 1)[1], module)
	return module


saidNo = type("UserSaidNo", (Exception,), {})
Done = type("Done", (Exception,), {})
stand("config", conf=conf)
stand("visionClaw.asktools", programNow=lambda: {"app": "notepad"})
stand("visionClaw.learnedtools", placeNow=lambda plugin: place)
stand("visionClaw.nvdatools", onMain=lambda fn, *args: fn(*args))
stand("visionClaw.computertools", userFolders=lambda: {"documents": documents}, frontNow=lambda: (1, "NVDA"),
	insideOwn=lambda path, folders: os.path.normcase(path).startswith(os.path.normcase(documents) + os.sep), watchFront=lambda before, onMain, cancel: (2, "Goose"))
stand("visionClaw.powershelltools", mode=lambda: psflow.EVERY, timeout=lambda: 30,
	flowFor=lambda plugin, agree: types.SimpleNamespace(attempt=lambda task, script, words: (scripts.append(script), types.SimpleNamespace(worked=True, text="The script ran."))[1]), whereNow=lambda plugin: pscheck.Where(cwd=documents, home=folder, own=[documents], env=psrun.childEnvironment()))
stand("visionClaw.accesstools", namesNow=lambda task: (3, 9))
place = {"app": "notepad"}
scripts = []

from visionClaw import cmdtools, goosebridge, goosetools, talktools, tooltools  # noqa: E402
from visionClaw.claw import acp, modelrelay, toolpacks, uninstall  # noqa: E402

environ = {"LOCALAPPDATA": os.path.join(folder, "local"), "APPDATA": os.path.join(folder, "roaming")}
asked, answers, installs = [], [], []
WINGET = os.path.join(folder, "local", "Microsoft", "WindowsApps", "winget.exe")
os.makedirs(os.path.dirname(WINGET))
open(WINGET, "w").close()
# What the stand-in for winget has: a package's name, and what `winget show` says of it.
offered = {"Google.PlatformTools": "Found Android SDK Platform-Tools [Google.PlatformTools]\nVersion: 37.0.4\nPublisher: Google LLC\nHomepage: https://developer.android.com/tools\nLicense: Apache-2.0\nInstaller:\n"
	"  Installer Type: portable (zip)\n  Installer Url: https://dl.google.com/android/repository/x.zip\n  Installer SHA256: " + "0a" * 32 + "\n"}
for ident, name in (("JohnMacFarlane.Pandoc", "Pandoc"), ("QPDF.QPDF", "QPDF")):
	offered[ident] = f"Found {name} [{ident}]\nVersion: 3.15\nPublisher: Someone\nHomepage: https://example.org/\nLicense: GPL-2.0\nInstaller:\n  Installer Type: wix\n  Installer Url: https://example.org/x.msi\n  Installer SHA256: " + "0b" * 32 + "\n"


class Windows(toolpacks.System):
	"""The real files, in folders of the test's own; no PATH, so that no tool of this computer is found by it."""

	def env(self, name):
		return {"LOCALAPPDATA": os.path.join(folder, "local"), "ProgramFiles": os.path.join(folder, "programs"), "SystemRoot": os.path.join(folder, "windows")}.get(name, "")

	def machinePath(self):
		return []

	userPath = processPath = machinePath


class Plugin:
	dataDir = os.path.join(folder, "data")
	addonDir = os.path.join(folder, "addon")

	def __init__(self):
		self.undoers, self.changes = {}, changes.ChangeLog(os.path.join(folder, "data", "changes.json"))
		self.tools = toolpacks.Tools(os.path.join(folder, "data", "tools"), system=Windows(), run=lambda path, arguments, **options: psrun.native(path, arguments, **options))
		self.psKeep = types.SimpleNamespace(workFolder=lambda: os.path.join(folder, "work"))
		self.runtime = types.SimpleNamespace(
			entry=lambda role: {"id": "m", "name": "Test model, used for coding", "small": False, "quant": "Q4_K_M", "thinking": True}, hasModel=lambda role: True, contextCeiling=lambda role: 16384,
			readingRate=lambda role: None, serving=self._serving)

	def useOwnCoder(self):
		self.ownCoders = getattr(self, "ownCoders", 0) + 1

	@contextlib.contextmanager
	def _serving(self, role, context, cancel):
		yield "127.0.0.1", 1

	def clawAsk(self, question, choices):
		asked.append(question)
		wanted = answers.pop(0)
		return next(index for index, choice in enumerate(choices) if wanted in choice)

	def clawAskText(self, question):
		asked.append(question)
		return answers.pop(0)


class Goose:
	"""The scripted Goose: does[...] is what the next task does, each (tool, fields); what is allowed is really done."""

	does, prompts, sessions, later = [], [], [], []  # later: what it does in the rounds after the first of a task
	hints = []  # each time: the .goosehints of the project as Goose finds it, with its notes put in
	watch = None  # what a part looks at before a round in which the model has to write
	says, must = [], []  # what its model says at the end of each round, else the usual; the tool it had to use then

	def __init__(self, cwd):
		self.cwd = cwd


def asGooseReads(cwd):
	"""The hints as crates/goose/src/hints/import_files.rs of Goose 1.64.0 puts them together: "@" and a file's name is that file's text."""
	path = next((path for path in (os.path.join(cwd, ".goosehints.local"), os.path.join(cwd, ".goosehints")) if os.path.isfile(path)), "")
	if not path:
		return ""
	def text(found):
		inside = os.path.realpath(os.path.join(cwd, found.group(2)))
		assert inside.startswith(os.path.realpath(cwd)) and os.path.isfile(inside), found.group(2)
		return found.group(1) + "--- Content from " + found.group(2) + " ---\n" + goosehints.read(inside)
	return re.sub(r"(^|\s)@([a-zA-Z0-9_\-./]+(?:\.[a-zA-Z0-9]+)+)", text, goosehints.read(path))


def inFolder(project):
	"""What is in a project's folder besides what Goose is told of it."""
	return sorted(name for name in os.listdir(project) if name not in (goosehints.HINTS, goosehints.FOLDER))


def fakeClient(reader, writer, onUpdate, onRequest):
	"""claw/acp.Client over a Goose of the test's own: the protocol itself is tested in tests/test_goose.py."""
	made = reader

	class Client:
		def initialize(self, **options):
			return {"agentInfo": {"version": "1.64.0"}}

		def call(self, method, params, cancel=None, timeout=None, onStop=None):
			Goose.sessions.append((method, params))
			return {"sessionId": "s1", "modes": {"currentModeId": "approve"}}

		def prompt(self, session, text, cancel=None):
			Goose.prompts.append(text)
			Goose.must.append(plugin.goose.mustUse)
			if Goose.watch is not None and plugin.goose.mustUse:
				Goose.watch()
			Goose.hints.append(asGooseReads(made.cwd))
			does = Goose.later.pop(0) if Goose.later and Goose.later[0] is not None else Goose.does
			if Goose.later and Goose.later[0] is None:
				Goose.later.pop(0)  # the first round does what "does" says
			for number, (tool, given, *came) in enumerate(does):
				# As everything a model asks for, on its way through VisionClaw's address (modelrelay.Relay.calls).
				calls = getattr(plugin.goose.relay(), "calls", None)
				given = json.loads(calls(tool, json.dumps(given))) if calls is not None and isinstance(given, dict) else given
				if tool == "stuck":
					# What the relay says of an answer that gets nowhere (modelrelay.Relay.stuck); its words until then come first.
					onUpdate(session, {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": came[0] if came else "I will fix it. "}})
					plugin.goose.relay().stuck(given)
					raise acp.Stopped("stopped")
				call = {"toolCallId": str(number), "title": tool, "rawInput": given, "_meta": {"goose": {"toolCall": {"toolName": tool}}}}
				onUpdate(session, dict(call, sessionUpdate="tool_call"))
				answer = onRequest("session/request_permission", {"toolCall": call, "options": [
					{"optionId": "once", "kind": "allow_once"}, {"optionId": "no", "kind": "reject_once"}]})
				if answer["outcome"].get("optionId") == "once" and tool == "write":
					with open(os.path.join(made.cwd, given["path"]), "w", encoding="utf-8", newline="\n") as f:
						f.write(given["content"])
					onUpdate(session, {"sessionUpdate": "tool_call_update", "toolCallId": str(number), "status": "completed"})
					if cancel is not None and cancel.is_set():
						raise acp.Stopped("stopped")  # VisionClaw ended the round once this was written
				if came:
					# What a command said, as Goose hands it on.
					onUpdate(session, {"sessionUpdate": "tool_call_update", "toolCallId": str(number), "status": "failed", "content": [{"type": "content", "content": {"type": "text", "text": came[0]}}]})
					if cancel is not None and cancel.is_set():
						raise acp.Stopped("stopped")
				if answer["outcome"].get("outcome") == "cancelled":
					return "cancelled"
			onUpdate(session, {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": Goose.says.pop(0) if Goose.says else "The game is ready. Run it with:\n\npython dice.py\n\nIt rolls once."}})
			return "end_turn"

	return Client()


class Talking:
	def __init__(self, path, arguments=(), cwd=None, env=None):
		assert path == goose.program() and list(arguments) == ["acp"] and env["GOOSE_MODE"] == "approve" and env["GOOSE_SHELL"] == "powershell"
		self.stdout = self.stdin = Goose(cwd)

	def problem(self):
		return ""

	def end(self):
		pass


# Anything in it: Goose's program is there and does not start. The release of the fork cannot be got.
brokenGoose, noFork = [], []


def getsFork(url, path, size=None, sha256=None, onProgress=None, cancel=None, hosts=None):
	"""net.download: the fork's release as a small zip laid out like the real one (its list of files was read on 2026-12-24)."""
	assert (url, size, sha256, hosts) == (goosefork.FORK["url"], 243855594, goosefork.FORK["sha256"], goosefork.HOSTS), (url, size, sha256, hosts)
	installs.append(["fork", url])
	if noFork:
		raise OSError(noFork[0])
	onProgress(10 * 2 ** 20, size)
	with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
		for name in ("Goose/Goose.exe", "Goose/LICENSE.txt", "Goose/locales/", "Goose/resources/bin/goose.exe", "Goose/resources/app.asar"):
			archive.writestr(name, b"" if name.endswith("/") else name.encode())
	brokenGoose.clear()
	return path


def link(path, target):
	"""Bridge.link without Windows' own part for it."""
	if target:
		os.makedirs(os.path.dirname(path), exist_ok=True)
		with open(path, "w", encoding="utf-8") as f:
			f.write(target)
	elif os.path.isfile(path):
		os.remove(path)


def native(path, arguments, cancel=None, timeout=None, **options):
	"""psrun.native: git really runs, in the test's folder; winget and Goose are stood in for."""
	program = goose.program(environ)
	if path == WINGET and arguments[0] in ("show", "search"):
		return types.SimpleNamespace(out=offered.get(arguments[2], ""), err="", exit=0, ended="")
	if path == WINGET and arguments[2] in offered:
		installs.append(list(arguments))
		tool = os.path.join(folder, "local", "Microsoft", "WinGet", "Packages", arguments[2] + "_test", "platform-tools", "adb.exe")
		os.makedirs(os.path.dirname(tool))
		open(tool, "w").close()
		return types.SimpleNamespace(out="", err="", exit=0, ended="")
	if os.path.basename(path) == "adb.exe":
		assert arguments in (["devices"], ["kill-server"]), arguments
		return types.SimpleNamespace(out=phone[0], err="", exit=0, ended="")
	if path == WINGET:
		installs.append(list(arguments))
		if arguments[0] == "install":
			os.makedirs(os.path.dirname(program), exist_ok=True)
			open(program, "w").close()
		else:
			shutil.rmtree(goose.folder(environ))
		return types.SimpleNamespace(out="", err="", exit=0, ended="")
	if os.path.basename(path) == "goose.exe" and os.path.dirname(os.path.dirname(os.path.dirname(path))).startswith(goose.folder(environ)):
		assert os.path.isfile(path), path
		with open(path, "rb") as f:
			held = f.read(40).decode("utf-8", "replace")
		# A stand-in for a newer Goose says the version its file holds.
		return types.SimpleNamespace(out="" if brokenGoose else held[8:] if held.startswith("version ") else "1.64.0", err="", exit=1 if brokenGoose else 0, ended="")
	arguments = [str(argument) for argument in arguments]
	if arguments[:1] == ["-c"] and "PyInstaller" in arguments[1]:
		return types.SimpleNamespace(out=str(pyInstaller[0]), err="", exit=0, ended="")
	if arguments[:1] == ["-c"] and arguments[1] == uninstall.VERSIONS:
		return types.SimpleNamespace(out=json.dumps({"pip": "26.3", **({"pyinstaller": "6.22.3", "altgraph": "0.17.5"} if pyInstaller[0] else {})}), err="", exit=0, ended="")
	if arguments[:2] == ["-m", "pip"]:
		installs.append(arguments)
		pyInstaller[0] = True
		return types.SimpleNamespace(out="", err="", exit=0, ended="")
	made = next((argument[5:] for argument in arguments if argument.startswith("/out:")), "") or next((argument[3:] for argument in arguments if argument.startswith("/Fe")), "")
	if arguments[:2] == ["-m", "PyInstaller"]:
		made = os.path.join(arguments[arguments.index("--distpath") + 1], arguments[arguments.index("--name") + 1] + ".exe")
	if made:
		# What builds a finished program is stood in for: the file it would make, or the error the test wants.
		builds.append((os.path.basename(path).lower(), arguments))
		if buildErrors:
			return types.SimpleNamespace(out=buildErrors.pop(0), err="", exit=1, ended="", problem="")
		# Its header says, as a real one's does, whether it has windows of its own.
		head = bytearray(b"MZ" + bytes(4000))
		head[60:64], head[128:132], head[220] = (128).to_bytes(4, "little"), b"PE\0\0", 2 if "--windowed" in arguments or "/target:winexe" in arguments else 3
		with open(made, "wb") as f:
			f.write(head)
		return types.SimpleNamespace(out="", err="", exit=0, ended="", problem="")
	if arguments == ["-c", goosehints.PYTHON_FACTS]:
		# It only reads which packages this computer's Python has.
		return realNative(path, arguments, cancel=cancel, timeout=timeout, **options)
	if options.get("cwd") is None and list(arguments) == ["--version"] or os.path.basename(path).lower() == "python.exe":
		# A program of a project really runs, in the test's folder only.
		assert list(arguments) == ["--version"] or os.path.realpath(options["cwd"]).startswith(folder), (path, options)
		return realNative(path, arguments, cancel=cancel, timeout=timeout, **options)
	assert os.path.basename(path).lower() == "git.exe" and (
		os.path.realpath(options["cwd"]).startswith(folder) or "visionclaw-restore-" in options["cwd"]), (path, options.get("cwd"))
	return realNative(path, arguments, cancel=cancel, timeout=timeout, **options)


pyInstaller, builds, buildErrors = [True], [], []
phone = ["List of devices attached\n\n"]  # what the stand-in for adb says when it is asked for the phones
realNative = psrun.native
kept = {name: getattr(module, name) for module, name in ((goose, "program"), (goose, "folder"), (goose, "configFolder"))}
psrun.native, psrun.Talking = native, Talking
acp.Client = fakeClient
psrun.childEnvironment, realChild = (lambda *a, **k: dict(realChild(), **environ)), psrun.childEnvironment
goose.program = lambda env=None: kept["program"](environ)
goose.folder = lambda env=None: kept["folder"](environ)

plugin = Plugin()
registry = tools.Registry()


def writable(function, path, _info):
	"""For shutil.rmtree: what git wrote may be read-only."""
	os.chmod(path, 0o700)
	function(path)


def confirm(question):
	asked.append(question)
	if answers.pop(0) != "yes":
		raise saidNo()


def add(name, description, fn, fields, **options):
	def run(task, **form):
		try:
			return fn(task, **form)
		except saidNo:
			return "You said no, so nothing was changed."
	registry.add(tools.Tool(name, description, run, fields, **options))


goosetools.register(add, plugin, lambda what, **options: {"type": "string", "auto": options.get("auto")}, lambda fn, *args: fn(*args), confirm, confirm)
tooltools.register(add, plugin, lambda what, **options: {"type": "string", "auto": options.get("auto")}, lambda fn, *args: fn(*args), confirm, confirm)
cmdtools.register(add, plugin, lambda what, **options: {"type": "string", "auto": options.get("auto")}, lambda fn, *args: fn(*args), confirm, confirm)
talktools.register(add, plugin, lambda what, **options: {"type": "string", "auto": options.get("auto")})


def onlyTalk():
	"""A model that talks about the program and writes nothing, as Qwen3 14B did inside NVDA on 2026-12-22 for "write a dice game in Go" after
	"Write it in Python instead": the words it gets name Python, it is asked again and has to write, and nobody hears code."""
	root = os.path.join(documents, "Projects")
	conf["visionClaw"]["gooseAsk"] = "free"
	inGo = "I'll create a dice game in Go. Here's my implementation:\n\n```go\npackage main\n\nimport \"fmt\"\n\nfunc main() {\n\tfmt.Println(6)\n}\n```\n\nWould you like me to run this program?"
	game = "import random\n\nprint('You rolled', random.randint(1, 6))\ninput('Press Enter.')\n"
	try:
		Goose.prompts.clear()
		Goose.must.clear()
		Goose.says[:] = [inGo]
		Goose.later[:] = [None, [("write", {"path": "dice.py", "content": game})]]
		worked, result, task = ask("write a coin toss in Go", "Write it in Python instead")
		folder = plugin.goose.home.projects()[0][0]
		assert worked and os.path.basename(folder) == "Coin toss" and "It is not" not in result, folder
		assert Goose.prompts[0].startswith("write a coin toss in Python\n") and not re.search(r"\bGo\b", Goose.prompts[0]), Goose.prompts[0]
		with open(os.path.join(folder, "AGENTS.md"), encoding="utf-8") as f:
			assert "write a coin toss in Python" in f.read()
		assert Goose.must == ["", "write"] and Goose.prompts[1].startswith(Goose.prompts[0]) and "Write the program now, whole, into a file" in Goose.prompts[1], (Goose.must, Goose.prompts)
		assert any("wrote nothing. It is asked again" in said for said in task.said) and "The finished program is " in result and "package main" not in result, (task.said, result)
		# It showed the whole program in the language that was asked for: plain code puts it into a file, and Goose tries it.
		Goose.prompts.clear()
		Goose.must.clear()
		Goose.says[:] = ["Here it is:\n\n```python\n" + game + "```\n\nShall I run it?", "It works. This is what it does:\n\n```python\n" + game + "```\n\nPress Enter to end it."]
		worked, result, task = ask("write a marble game")
		folder = plugin.goose.home.projects()[0][0]
		with open(os.path.join(folder, "main.py"), encoding="utf-8") as f:
			assert f.read() == game
		assert worked and Goose.must == ["", ""] and "The file main.py in this folder is a first version" in Goose.prompts[1] and any("VisionClaw put it into a file" in said for said in task.said), (Goose.must, Goose.prompts, task.said)
		assert "import random" not in result and "It works." in result and "what it does:" not in result and "Press Enter to end it." in result and "The finished program is " in result, result
		# A program with a window: Goose cannot work one, so plain code reads it and Goose is not started again for it. Its button is heard by
		# nobody: Goose is asked, only shows what it changed and says that it made it, as inside NVDA on 2026-12-22, and plain code puts it in.
		silent = "import random\nimport wx\n\n\nclass Game(wx.Frame):\n\tdef __init__(self):\n\t\tsuper().__init__(None)\n\t\tself.score = wx.StaticText(self, label='0')\n\t\tself.roll = wx.Button(self, label='Roll')\n\t\tself.roll.Bind(wx.EVT_BUTTON, self.onRoll)\n\n\tdef onRoll(self, event):\n\t\tself.score.SetLabel(str(random.randint(1, 6)))\n\n\nif __name__ == '__main__':\n\tapp = wx.App()\n\tGame().Show()\n\tapp.MainLoop()\n"
		heard = silent.replace("\t\tself.score.SetLabel(str(random.randint(1, 6)))\n", "\t\twx.MessageBox(str(random.randint(1, 6)))\n")
		for shown, rounds in ((heard, 2), (silent.replace("'Roll'", "'Roll it'"), 3)):
			Goose.prompts.clear()
			Goose.must.clear()
			Goose.says[:] = ["A game with one button.\n\n```python\n" + silent + "```", "I've made these improvements:\n\n1. The roll is heard.\n\nHere's the corrected code:\n\n```python\n" + shown + "```", "I improved it again."]
			worked, result, task = ask("write a spinner game")
			folder = plugin.goose.home.projects()[0][0]
			with open(os.path.join(folder, "main.py"), encoding="utf-8") as f:
				assert f.read() == shown
			assert worked and len(Goose.prompts) == rounds and "first version" not in "".join(Goose.prompts) and "only self.score changes in onRoll" in Goose.prompts[1], (len(Goose.prompts), Goose.prompts[1:])
			assert any("only showed what it changed. VisionClaw put it into the file" in said for said in task.said) and "corrected code" not in result and "The roll is heard." in result and "improved it again" not in result, (task.said, result)
			assert ("Goose corrected it: what a button does is shown but never spoken" in result) == (rounds == 2) and ("still there: what a button does" in result) == (rounds == 3), result
		# Asked for accessibility: the model is handed the one short file with what is wrong in it, and has to write it again whole. What
		# comes back as a piece of the program, or as no Python, is not kept.
		path = os.path.join(folder, "main.py")
		# Where only the lines that start the program are missing, plain code puts those back (goose.withStart): inside NVDA on 2026-12-24 a good correction was thrown away for that.
		for wrote, kept in ((heard, True), (heard.split("if __name__")[0], True), (heard.split("\tdef onRoll")[0], False), (heard + "x = = 1\n", False)):
			with open(path, "w", encoding="utf-8", newline="\r\n") as f:
				f.write(silent)
			Goose.prompts.clear()
			Goose.must.clear()
			Goose.says[:] = ["I made the roll heard."] * 4
			worked, result, task = ask(f"ask Goose to make my {plugin.goose.home.projects()[0][1]['name']} project accessible", does=[("write", {"path": "main.py", "content": wrote})])
			assert worked and Goose.must[0] == "write" and "only self.score changes in onRoll" in Goose.prompts[0] and "This is the file main.py as it is now:\n\n```\nimport random" in Goose.prompts[0], Goose.prompts
			# In the words of a correction, and over once the file is written: what the model would say after it is not waited for.
			assert Goose.prompts[0].startswith("VisionClaw read the files of this folder") and "Accessibility comes first" not in Goose.prompts[0] and len(Goose.says) == 4 and "I made the roll heard" not in result, (Goose.prompts[0], result)
			with open(path, encoding="utf-8", newline="") as f:
				assert f.read() == (heard if kept else silent.replace("\n", "\r\n")), wrote[-60:]
			assert ("Goose corrected it: what a button does is shown" in result and len(Goose.prompts) == 1) if kept else (
				"still there: what a button does is shown" in result and "I made the roll heard" not in result and any("put the file back" in said for said in task.said)), (result, task.said)
		# More is asked for than that: the user's own words go first, and what the model says it did is waited for and passed on.
		with open(path, "w", encoding="utf-8", newline="\n") as f:
			f.write(silent)
		Goose.prompts.clear()
		Goose.must.clear()
		Goose.says[:] = ["The game has a second button now."]
		worked, result, task = ask(f"ask Goose to make my {plugin.goose.home.projects()[0][1]['name']} project accessible and add a button that rolls twice", does=[("write", {"path": "main.py", "content": heard})])
		assert worked and Goose.must == ["write"] and "a button that rolls twice" in Goose.prompts[0].split("\n")[0] and "Accessibility comes first" in Goose.prompts[0] and "has a second button now" in result, (Goose.prompts, result)
		# Another file than the one it was handed: the round goes on.
		with open(path, "w", encoding="utf-8", newline="\n") as f:
			f.write(silent)
		Goose.prompts.clear()
		Goose.says[:] = ["It is in another file."]
		Goose.later[:] = [None, [("write", {"path": path, "content": heard})]]
		worked, result, task = ask(f"make my {plugin.goose.home.projects()[0][1]['name']} project accessible with Goose", does=[("write", {"path": "other.txt", "content": "heard"}), ("write", {"path": "notes.txt", "content": "heard"})])
		assert worked and Goose.says == [] and len(Goose.prompts) == 2 and "Goose corrected it: what a button does" in result and os.path.isfile(os.path.join(folder, "notes.txt")), (Goose.prompts, result)
		for name in ("other.txt", "notes.txt"):
			os.remove(os.path.join(folder, name))
		# A field without a label is plain code's: where nothing else is wrong no model is asked and Goose is not started, and "undo" takes it back.
		halfway = heard.replace("\t\tself.roll = ", "\t\tself.last = wx.TextCtrl(self, style=wx.TE_READONLY)\n\t\tself.roll = ").replace("\t\tself.last = ", "\t\tself.end = wx.Button(self, label='End')\n\t\tself.last = ")
		with open(path, "w", encoding="utf-8", newline="\r\n") as f:
			f.write(halfway)
		Goose.prompts.clear()
		worked, result, task = ask(f"ask Goose to make my {plugin.goose.home.projects()[0][1]['name']} project accessible")
		with open(path, encoding="utf-8", newline="") as f:
			text = f.read()
		assert worked and Goose.prompts == [] and "\t\tself.last_label = wx.StaticText(self.panel, label=\"Last\", size=(0, 0))\r\n\t\tself.last = wx.TextCtrl(self.panel" in text and "\n" not in text.replace("\r\n", ""), (Goose.prompts, text)
		assert result.startswith("VisionClaw corrected it itself, and Goose was not needed. The finished program is ") and "corrected it itself: the Tab key does not move between its controls in main.py; a field has no name in main.py." in result and "Goose corrected" not in result and "undo what Goose did" in result, result
		assert any("gives a field its label itself" in said for said in task.said), task.said
		# With a button nobody hears beside it, Goose gets only that; and what a task of Goose's brings in is labelled after its round.
		with open(path, "w", encoding="utf-8", newline="\n") as f:
			f.write(halfway.replace("wx.MessageBox(str(random.randint(1, 6)))", "self.score.SetLabel(str(random.randint(1, 6)))"))
		worked, result, task = ask(f"ask Goose to make my {plugin.goose.home.projects()[0][1]['name']} project accessible", does=[("write", {"path": "main.py", "content": halfway})])
		assert worked and len(Goose.prompts) == 1 and "no name for a screen reader" not in Goose.prompts[0] and "only self.score changes in onRoll" in Goose.prompts[0] and "self.last_label = " in Goose.prompts[0], Goose.prompts
		assert "corrected it itself: " in result and "a field has no name in main.py" in result and "Goose corrected it: what a button does" in result and "still there" not in result, result
		with open(path, encoding="utf-8") as f:
			assert f.read().count("_label = wx.StaticText") == 1
		# Once it was held to writing the file it was handed, the model does not think again before it answers.
		body, bridge = {"messages": [], "tools": [{"type": "function", "function": {"name": name}} for name in ("write", "shell")]}, plugin.goose
		conf["visionClaw"]["reasoning"] = "high"
		bridge.mustUse, bridge.brief = "write", True
		first, then = bridge._change(body), bridge._change(body)
		bridge.brief = False
		usual = bridge._change(body)
		assert [made["chat_template_kwargs"]["enable_thinking"] for made in (first, then, usual)] == [False, False, True] and "tools" not in first and first["response_format"]["json_schema"]["schema"]["properties"]["path"].get("enum") is None, (first, then, usual)
		assert first[modelrelay.FORM] == "write" and modelrelay.FORM not in then and "response_format" not in then and len(then["tools"]) == 2, (first, then)
		# Every answer has an end: a quarter of what the model can keep in mind, and the room for its thinking. A file handed over is the only one that may be written.
		assert first["max_tokens"] == then["max_tokens"] == 4096 and usual["max_tokens"] == 4096 + 1800 and "thinking_budget_tokens" not in first, (first, then, usual)
		bridge.mustUse, bridge.mustPath = "write", "main.py"
		assert bridge._change(body)["response_format"]["json_schema"]["schema"]["properties"]["path"]["enum"] == ["main.py"] and not bridge.mustPath
		# Gemma 4: its own thinking as the user set it for it, and none in a form, where it would take all the room (llm.NO_FORM_THINKING).
		entry = plugin.runtime.entry
		plugin.runtime.entry = lambda role: {"id": "gemma-4-26b-a4b-coder", "name": "Gemma", "small": False, "quant": "Q4_K_M", "thinking": True, "family": "gemma"}
		try:
			for mode, wanted in (("off", None), ("short", 700), ("long", 1800), ("follow", 1800)):
				conf["visionClaw"]["gemmaThinking"] = mode
				assert bridge._change(body).get("thinking_budget_tokens") == wanted, (mode, bridge._change(body))
			bridge.mustUse = "write"
			assert bridge._change(body)["thinking_budget_tokens"] == 0
		finally:
			plugin.runtime.entry = entry
			conf["visionClaw"].pop("gemmaThinking")
		# It says that it changed something, wrote nothing and shows nothing: it has to write, and what it says is not passed on.
		Goose.prompts.clear()
		Goose.must.clear()
		Goose.says[:] = ["I've added a sound to every roll."] * 3
		worked, result, task = ask("ask Goose to add a sound in my Marble game project")
		assert Goose.must == ["write"] * 3 and result.startswith("Nothing was changed: your program is as it was. Goose's model was asked 3 times") and "added a sound" not in result, (Goose.must, result)
		# What it writes with a broken line in the quotes is mended at once; what is no valid Python is its next task, with the line.
		Goose.prompts.clear()
		Goose.says[:] = []
		Goose.later[:] = [None, [("write", {"path": "main.py", "content": "print('\nright')\nprint(2)\n"})]]
		worked, result, task = ask("write a domino game", does=[("write", {"path": "main.py", "content": "print('a\nb')\nx = = 1\n"})])
		folder = plugin.goose.home.projects()[0][0]
		with open(os.path.join(folder, "main.py"), encoding="utf-8") as f:
			assert f.read() == "print('\\nright')\nprint(2)\n"
		assert worked and len(Goose.prompts) == 2 and "main.py, line 1: unterminated string literal" in Goose.prompts[1] and "The finished program is " in result, (Goose.prompts, result)
		# It never writes: nothing is called finished, and the request did not go well.
		Goose.prompts.clear()
		Goose.says[:] = ["I would begin with a window."] * 3
		worked, result, task = ask("write a chess clock program")
		assert result.startswith("Nothing was written: ") and "tell Goose to continue" in result and "finished" not in result and "I would begin" not in result and len(Goose.prompts) == 3, (result, Goose.prompts)
		# A question about a project is only answered, and nothing has to be written for it.
		Goose.prompts.clear()
		Goose.says[:] = ["It rolls once."]
		worked, result, task = ask("ask Goose to look at the rolls in my Marble game project")
		assert worked and len(Goose.prompts) == 1 and "It rolls once." in result, (Goose.prompts, result)
	finally:
		Goose.says[:], Goose.later[:] = [], []
		conf["visionClaw"]["gooseAsk"] = "task"


def elsewhere():
	"""A model that writes a program somewhere it made up. Inside NVDA (2026-12-24) Qwen4 35B A3B wrote one into C:\\Users\\Public\\us_holidays: the owner was asked to allow a file outside his project,
	said yes, and heard "Nothing was written: Goose's model only talked about the program, also when it was asked again", all of it wrong; and "run it" asked him what to do about it."""
	conf["visionClaw"]["gooseAsk"] = "free"
	away, game = "C:\\Users\\Public\\vc_nowhere", "print('New Year, January 1.')\n"
	stub = {"command": f"New-Item -ItemType Directory -Force -Path {away}\\stub | Out-Null; python -c \"import sys; sys.path.insert(0, r'{away}')\""}
	refusals = lambda: plugin.goose._change({"messages": [  # noqa: E731
		{"role": "tool", "tool_call_id": "0", "content": goose.DECLINED + " DO NOT attempt to call this tool again."}, {"role": "tool", "tool_call_id": "77", "content": goose.DECLINED}]})["messages"]
	try:
		# The program lands in the project, nobody is asked, and it is built.
		Goose.prompts.clear()
		Goose.says[:] = ["It says the next holidays."]
		worked, result, task = ask("write a program that says the next public holidays", does=[("write", {"path": away + "\\next_days.py", "content": game})])
		folder = plugin.goose.home.projects()[0][0]
		assert os.path.isfile(os.path.join(folder, "next_days.py")) and not os.path.exists(away) and "The finished program is " in result and len(Goose.prompts) == 1, (result, os.listdir(folder))
		# What VisionClaw's own rules refuse is no no of the user's: the model is told why, and where nothing was written it is asked again and has to write.
		Goose.prompts.clear()
		Goose.must.clear()
		Goose.says[:] = ["I could not try it, so I stop here.", "It is written now."]
		Goose.later[:] = [None, [("write", {"path": "main.py", "content": game})]]
		worked, result, task = ask("write a program that says the next school holidays", does=[("shell", stub)])
		assert Goose.must == ["", "write"] and "The finished program is " in result and "Nothing was written" not in result, (Goose.must, result, task.said)
		told = [message["content"] for message in refusals()]
		assert told[0].startswith("VisionClaw's own rules did not allow this") and "The person was not asked and did not say no" in told[0] and "DO NOT" not in told[0] and told[1] == goose.DECLINED, told
		assert refusals()[0]["content"] == told[0], "the same each time"
		# A no of the user's ends it, and that is said: not that the model only talked.
		Goose.prompts.clear()
		Goose.says[:] = ["Then I stop."]
		worked, result, task = ask("write a program that says the next bank holidays", "No", does=[("shell", {"command": "frob install nothing"})])
		assert result.startswith("Nothing was written: you said no to what Goose's model wanted to do") and len(Goose.prompts) == 1, (result, Goose.prompts)
		# "Run it" where there is no program yet: said, with the words that go on, and nothing is asked.
		worked, result, _task = ask("run my Next bank holidays program")
		assert worked and result.startswith("Nothing was run: the project ") and "has no program yet" in result and "tell Goose to continue" in result, result
	finally:
		Goose.says[:], Goose.later[:] = [], []
		conf["visionClaw"]["gooseAsk"] = "task"


def namedLibrary():
	"""A library the user's own words name (libraries.named) is asked about before anything is written, in every task anew. Inside NVDA (D1, 2026-12-24) the question came after the program, and the second time not at all: the no of
	the first request was still kept, and the model had been told that the missing library was a mistake it made before."""
	from visionClaw import librarytools
	from visionClaw.claw import libraries
	conf["visionClaw"]["gooseAsk"] = "free"
	has, ran = {"os", "sys"}, []
	item = lambda name, version, requested: {"requested": requested, "download_info": {"url": f"https://files.pythonhosted.org/packages/{name}.whl", "archive_info": {"hashes": {"sha256": "a" * 64}}}, "metadata": {  # noqa: E731
		"name": name, "version": version, "summary": "Open World Holidays Framework", "author": "Vacanza Team", "license_expression": "MIT"}}

	def pip(path, arguments, **_more):
		ran.append(list(arguments))
		done = lambda out: types.SimpleNamespace(out=out, err="", exit=0)  # noqa: E731
		if arguments[0] == "-c":
			return done(json.dumps({name: name in has for name in arguments[2:]}))
		if "--dry-run" not in arguments:
			has.add("holidays")
		return done(json.dumps({"install": [item("holidays", "0.111", True)]}))
	make, home = plugin.goose.builder, plugin.goose.home
	kept, make.libraries = make.libraries, librarytools.Libraries(plugin, run=pip)
	make.libraries.programs = kept.programs
	words, asker = "write a program that tells me the next US public holidays, use the library holidays", plugin.goose.asker
	plugin.goose.asker = lambda task: lambda *form: {"title": "Next holidays", "gives": [], "tells": ["the next holidays"], "how": "The holidays library gives all of this year."}
	own, using = "print('New Year, January 1.')\n", "import holidays\nprint(sorted(holidays.US(years=2027).items()))\n"
	try:
		home.mistakes([(languages.PYTHON, "The module holidays is not on this computer."), (languages.PYTHON, "The module playsound is not on this computer.")])
		# A no: said once, before Goose begins; Goose is told so, and the user hears at the end that it was written without it. How the model thought it comes out with the library is not said.
		Goose.prompts.clear()
		Goose.says[:] = ["It says the next holidays."]
		worked, result, task = ask(words, "No", does=[("write", {"path": "main.py", "content": own})])
		assert worked and len(asked) == 1 and asked[0].startswith("You asked for the library holidays, and it is not on this computer. Install it now? It is: holidays, version 0.111, by Vacanza Team"), (asked, result)
		assert len(Goose.prompts) == 1 and libraries.without(["holidays"]) in Goose.prompts[0] and "holidays library gives" not in Goose.prompts[0] + result, Goose.prompts
		assert "It was written without the library holidays, which is not on this computer." in result and "The finished program is " in result, result
		assert "The module playsound is not on this computer." in Goose.hints[-1] and "The module holidays is not" not in Goose.hints[-1], Goose.hints[-1]
		# The same request again: the question comes again. After a yes the library is here before Goose begins, and nothing is asked afterwards.
		Goose.prompts.clear()
		worked, result, task = ask(words, "Yes, install it", does=[("write", {"path": "main.py", "content": using})])
		assert worked and len(asked) == 1 and len(Goose.prompts) == 1 and libraries.asIs(["holidays"]) in Goose.prompts[0] and "without the library" not in result, (asked, Goose.prompts, result)
		assert any(run[-1:] == ["holidays==0.111"] and "--no-deps" in run for run in ran) and any("VisionClaw installed holidays 0.111" in said for said in task.said), (ran, task.said)
		# It is here: nothing is asked any more, and a request that names none asks nothing.
		for one in (words, "write a program that says the next school holidays"):
			ask(one, does=[("write", {"path": "main.py", "content": own})])
			assert not asked, asked
		# The library is removed again: the question names the program and what becomes of it (the owner, 2026-12-24: one request has to be enough). Running the program starts its finished file, which has the library inside; without
		# one the library is asked about again, and a no says why nothing was started.
		ask(words, does=[("write", {"path": "main.py", "content": using})])
		folder, facts = home.projects()[0]
		name = facts["name"]
		gone = uninstall.Item("holidays", where="P")
		finished = os.path.join(folder, "dist", name + ".exe")
		assert make.libraries.programs([gone])[0] == (name, ["holidays"], os.path.isfile(finished)) and make.libraries.programs([uninstall.Item("requests")]) == [], make.libraries.programs([gone])
		has.discard("holidays")
		started, real = [], (goosetools.psrun.native, goosetools.subprocess)
		goosetools.psrun.native = lambda path, arguments, **options: real[0](path, arguments, **options) if list(arguments[:1]) in (["--version"], ["-c"]) else started.append([path, *arguments]) or types.SimpleNamespace(out="New Year\n", err="", exit=0, ended="")
		goosetools.subprocess = types.SimpleNamespace(DEVNULL=-3, PIPE=-1, Popen=lambda args, **options: (started.append(args), types.SimpleNamespace(poll=lambda: None, stderr=io.BytesIO(b""), returncode=None))[1])
		try:
			os.makedirs(os.path.dirname(finished), exist_ok=True)
			with open(finished, "wb") as f:
				f.write(b"MZ")
			worked, result, task = ask(f"run my {name} program")
			assert worked and not asked and started and started[-1][0] == finished, (started, asked, result)
			os.remove(finished)
			started.clear()
			worked, result, task = ask(f"run my {name} program", "No")
			assert not worked and not started and len(asked) == 1 and "holidays, version 0.111" in asked[0] and "needs holidays, which is not on this computer, so it was not started" in result, (started, asked, result)
			worked, result, task = ask(f"run my {name} program", "Yes, install it")
			assert worked and started and started[-1][-1].endswith("main.py"), (started, asked, result)
		finally:
			goosetools.psrun.native, goosetools.subprocess = real
		# Where each task is agreed to first, a no to the task asks nothing about the library, and installs none.
		has.discard("holidays")
		conf["visionClaw"]["gooseAsk"] = "task"
		worked, result, task = ask(words, "no")
		assert len(asked) == 1 and "You said no" in result and "library" not in asked[0].split(": ")[0], (asked, result)
		worked, result, task = ask(words, "yes", "No", does=[("write", {"path": "main.py", "content": own})])
		assert asked[1].startswith("You asked for the library holidays") and "written without the library holidays" in result, (asked, result)
	finally:
		make.libraries, plugin.goose.asker = kept, asker
		home.data()["mistakes"] = {}
		Goose.says[:] = []
		conf["visionClaw"]["gooseAsk"] = "task"


def testing():
	"""Every program and every change tested before the user gets it (programtests.py; the owner, 2026-12-24). The programs are real and really run, by the Python of this computer, in copies; the model is scripted."""
	conf["visionClaw"].update(gooseAsk="free", gooseTests=True)
	asks = 'one = %s\ntwo = %s\nprint("Together:", one %s two)\n'
	bare = asks % ('float(input("First number: "))', 'float(input("Second number: "))', "-")
	careful = 'def number(question):\n\twhile True:\n\t\ttry:\n\t\t\treturn float(input(question))\n\t\texcept ValueError:\n\t\t\tprint("Type a number, such as 12.")\n\n\n' + asks % ('number("First number: ")', 'number("Second number: ")', "%s")
	forms, given, wrong, asked_ = [], [], [], []

	def model(system, user, schema, room):
		forms.append((system, user))
		if system in (proving.SYSTEM, proving.CONSOLE):
			return {"tests": given}
		if system == proving.JUDGE:
			return {"how": "2 and 3 are 5", "wrong": wrong.pop(0)}
		if system == proving.CHANGED:
			return {"how": "", "asked": asked_.pop(0)}
		return {"title": "Adding numbers", "gives": ["two numbers"], "tells": ["their sum"], "how": "The two numbers are added."}
	kept = plugin.goose.asker
	plugin.goose.asker = lambda task: model
	try:
		# Nothing typed stops it, and it takes away in place of adding: both go to Goose in a person's words, it is tried again, and the user hears what was tried.
		given[:] = [{"types": ["2", "3"], "how": "2 and 3 are 5", "shows": "5"}, {"types": ["10", "1"], "how": "", "shows": "11"}]
		wrong[:] = [proving.THE_PROGRAM, proving.THE_PROGRAM]
		Goose.prompts.clear()
		Goose.says[:] = ["It adds."] * 3
		Goose.later[:] = [None, [("write", {"path": "main.py", "content": careful % "+"})]]
		worked, result, task = ask("write a program that adds two numbers", does=[("write", {"path": "main.py", "content": bare})])
		folder = plugin.goose.home.projects()[0][0]
		assert worked and len(Goose.prompts) == 2, (result, Goose.prompts)
		again = Goose.prompts[1]
		assert "VisionClaw tried the program as a person works it" in again and "Nothing typed each time it asks: the program stops with an error, ValueError: could not convert string to float" in again, again
		assert "Typed: 2, then 3: it says" in again and "and it must say 5." in again and "never stops with an error" in again, again
		assert any(said.startswith("The test found something: ") and "Goose corrects it now" in said for said in task.said), task.said
		assert "5 tries went through without an error, also with nothing typed, letters typed" in result and "2 of 2 examples came out right" in result and "still not right" not in result, result
		facts = plugin.goose.home.data()["projects"][folder]
		assert [item["shows"] for item in facts["checks"]] == ["5", "11"] and facts["found"] == [] and not [name for name in os.listdir(os.path.join(plugin.dataDir, "work")) if name.startswith("vc-test-")], facts
		# A change that breaks something nobody asked about: the example of the first task says so, and it goes back; what the person asked for is not held against it.
		Goose.prompts.clear()
		given[:], wrong[:] = [{"types": ["4", "4"], "how": "", "shows": "8"}], []
		# The two kept examples are nobody's wish; that the words before every sum are others is, in both rounds.
		asked_[:] = [False, False, True, True, True, True]
		broken = (careful % "*").replace("Together:", "The sum is")
		Goose.later[:] = [None, [("write", {"path": "main.py", "content": (careful % "+").replace("Together:", "The sum is")})]]
		worked, result, task = ask("make my adding numbers program say The sum is", does=[("write", {"path": "main.py", "content": broken})])
		assert any("tries the program as it is first" in said for said in task.said) and any(system == proving.CHANGED for system, _user in forms), (task.said, result)
		assert len(Goose.prompts) == 2 and "Typed: 2, then 3: it says" in Goose.prompts[1] and "still not right" not in result and "from before this change" in result, (Goose.prompts, result)
		# "Test my program": tried again, nothing is changed; with a fault put in by hand, it is said, and "correct what the test found" hands it to Goose.
		Goose.prompts.clear()
		with open(os.path.join(folder, "main.py"), "w", encoding="utf-8", newline="\n") as f:
			f.write(bare)
		wrong[:] = [proving.THE_PROGRAM] * 4
		asked_[:] = []
		worked, result, task = ask("test my adding numbers program")
		assert worked and not Goose.prompts and "still not right" in result and "ValueError" in result and "say: correct what the test found in my Adding numbers program" in result, result
		assert len(plugin.goose.home.data()["projects"][folder]["found"]) >= 2
		Goose.later[:] = [None, []]
		worked, result, task = ask("correct what the test found in my adding numbers program", does=[("write", {"path": "main.py", "content": careful % "+"})])
		assert "Correct this in the program, which a test of it found" in Goose.prompts[0] and "ValueError" in Goose.prompts[0], Goose.prompts
		assert "5 tries went through" in result and "still not right" not in result, result
		worked, result, _task = ask("correct what the test found in my adding numbers program")
		assert result.startswith("The last test of your Adding numbers program found nothing"), result
		# A program that could do something for real is not tried, and that is said; where the user is asked for each task, a no means no test.
		Goose.later[:] = []
		given[:] = []
		worked, result, _task = ask("write a program that tidies a folder", does=[("write", {"path": "main.py", "content": "import os\nif os.path.exists('x.tmp'):\n\tos.remove('x.tmp')\nprint('Tidy.')\n"})])
		assert "VisionClaw did not test what this program does: it can reach other programs, files or the internet" in result and "So try it yourself" in result, result
		conf["visionClaw"]["gooseAsk"] = "task"
		worked, result, _task = ask("test my adding numbers program", "No")
		assert result == "You said no, so nothing was tested." and "where nobody sees or hears it" in asked[0], (result, asked)
		conf["visionClaw"].update(gooseAsk="free", gooseTests=False)
		worked, result, task = ask("write a program that says hello to me", does=[("write", {"path": "main.py", "content": "print('Hello.')\n"})])
		assert "VisionClaw tested" not in result and "did not test" not in result and not any("tests the program" in said for said in task.said), result
	finally:
		plugin.goose.asker = kept
		Goose.says[:], Goose.later[:] = [], []
		conf["visionClaw"].update(gooseAsk="task", gooseTests=False)


def changing():
	"""A change of a program that is there is made, whatever keeps the model from it, and the user is never sent to look for a file. Found inside NVDA on 2026-12-24 with "make it say the
	kilometers too": the project's note named the program's file as it was called before VisionClaw renamed it, the real Qwen3 14B changed that file five times, was told each time that it is not there,
	and after eight minutes the user heard how to look for it in PowerShell. The owner: "smart enough to get around this problem and fix it autonomously with little to no user input"."""
	conf["visionClaw"]["gooseAsk"] = "free"
	folder = os.path.join(documents, "Projects", "Step distance calculator")
	with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "goosewalk.txt"), encoding="utf-8") as f:
		walk = pykeys.created(f.read())
	better = walk.replace("str(distance)", "f'{distance} meters, {distance / 1000} kilometers'")
	assert better != walk
	os.makedirs(folder)
	path, home = os.path.join(folder, "main.py"), plugin.goose.home
	def put(text, name="main.py"):
		with open(os.path.join(folder, name), "w", encoding="utf-8", newline="\n") as f:
			f.write(text)
	def now(name="main.py"):
		with open(os.path.join(folder, name), encoding="utf-8") as f:
			return f.read()
	put(walk)
	entry = plugin.runtime.entry
	# What the real model said at the end, in short.
	lost = "The file C.2026.122411190005.py cannot be found at the specified path. Use the shell to list files in this directory:\n\n```powershell\nGet-ChildItem\n```\n\nLet me know if you want to:\n\n- Check for the file manually."
	wrong = "Failed to read C:\\x\\C.2026.122411190005.py: The system cannot find the file specified. (os error 2)"
	edits = [("edit", {"path": "C.2026.122411190005.py", "before": f"a{number}", "after": "b"}, wrong) for number in range(5)]
	def change(what="say the kilometers too", says=(), first=(), then=()):
		Goose.prompts.clear()
		Goose.must.clear()
		Goose.says[:] = list(says)
		Goose.later[:] = [None, *then] if then else []
		return ask(f"make my Step distance calculator program {what}", does=list(first))
	try:
		home.remember(folder, name="Step distance calculator", language=["python", "Python"], done=[goosehints.entry("2026-12-24", "write a program that says how far I walk", ["C.2026.122411190005"])])
		plugin.goose.refresh()
		# A model that only talks where it may gets the program itself and writes it at its first step; nothing it reads names the file that is gone.
		plugin.runtime.entry = lambda role: dict(entry(role) or {}, id="qwen3-14b")
		worked, result, task = change(first=[("write", {"path": "main.py", "content": better})])
		assert worked and now() == better and Goose.must == ["write"] and "This is the file main.py as it is now:\n\n```\nimport wx" in Goose.prompts[0] and "say the kilometers too" in Goose.prompts[0], (Goose.prompts, result)
		assert "C.2026" not in Goose.hints[-1] and "write a program that says how far I walk." in Goose.hints[-1] and "- main.py is the whole program." in Goose.hints[-1], Goose.hints[-1]
		assert not asked and "Nothing was changed" not in result and "To run it, say: run my Step distance calculator program." in result, (asked, result)
		# Another model has the program beside its task, and goes its own way; that it looks for a file that is not there is not the user's to put right.
		plugin.runtime.entry = lambda role: dict(entry(role) or {}, id="qwen4-35b-a3b")
		put(walk)
		worked, result, task = change(says=[lost], first=edits, then=[[("write", {"path": "main.py", "content": better})]])
		assert worked and now() == better and Goose.must == ["", "write"] and "The program is in the file main.py. This is it as it is now:" in Goose.prompts[0] and "This is the file main.py" in Goose.prompts[1] and goose.CHANGE_IT in Goose.prompts[1], (Goose.prompts, result)
		assert not asked and "Let me know" not in result and "cannot be found" not in result and "Get-ChildItem" not in result and any("Nothing in the program changed yet" in said for said in task.said), (asked, result, task.said)
		# As the real Qwen4 35B A3B made it (inside NVDA, 2026-12-24): a field of its own for the kilometers, of which only the meters were heard after the button. Both are, and no model is asked again.
		put(walk)
		apart = walk.replace("self.distance_result.SetValue(str(distance))", "self.distance_result.SetValue(str(distance))\n            self.km_result.SetValue(str(distance / 1000))").replace(
			"        # Calculate button\n", "        self.km_label = wx.StaticText(pnl, label=\"Distance walked (kilometers):\")\n        self.km_result = wx.TextCtrl(pnl, style=wx.TE_READONLY)\n\n        # Calculate button\n")
		assert apart.count("km_result") == 2, apart
		worked, result, task = change(first=[("write", {"path": "main.py", "content": apart})])
		assert worked and len(Goose.prompts) == 1 and '            self.distance_result.SetValue(self.distance_result.GetValue() + ", Distance walked (kilometers): " + self.km_result.GetValue())\n            self.distance_result.SetFocus()\n' in now(), (Goose.prompts, now())
		assert "VisionClaw lets the window say what comes of a button." in task.said and not asked and "still there" not in result, (task.said, result)
		# What it is told at once where it names a file that is not there: the one there is, and what is in it; the same each time, and the text only once.
		bridge = plugin.goose
		bridge._folder, bridge._lost = folder, {}
		body = {"messages": [{"role": "tool", "tool_call_id": f"t{number}", "content": wrong} for number in range(2)] + [{"role": "tool", "tool_call_id": "t9", "content": [{"type": "text", "text": "Edited main.py"}]}], "tools": []}
		first, again = bridge._change(body)["messages"], bridge._change(body)["messages"]
		bridge._folder = ""
		assert first == again and "The program is in the file main.py: use that name. This is main.py as it is now:" in first[0]["content"] and "import wx" in first[0]["content"], first
		assert "The program is in the file main.py: use that name." in first[1]["content"] and "import wx" not in first[1]["content"] and first[2]["content"][0]["text"] == "Edited main.py" and bridge._change(body)["messages"][0]["content"] == wrong, first
		# What came back is a piece of the program: it is put back, and the model is told which part was missing.
		put(walk)
		worked, result, task = change(says=[lost], then=[[("write", {"path": "main.py", "content": "import wx\n\n\ndef distance(steps):\n\treturn steps * 0.762, steps * 0.000762\n\n\n" + "print(distance(1))\n" * 40})], [("write", {"path": "main.py", "content": better})]])
		assert worked and now() == better and len(Goose.prompts) == 3 and "StepDistanceCalculator was missing from it" in Goose.prompts[2] and "Nothing was changed" not in result, (Goose.prompts[1:], result)
		# It never makes the change: that is said first, with what the user can do, and nothing of what it asked for.
		put(walk)
		worked, result, task = change(says=[lost] * 3)
		assert now() == walk and len(Goose.prompts) == 3 and result.startswith("Nothing was changed: your program is as it was. Goose's model was asked 3 times") and "Let me know" not in result and "finished" not in result, result
		assert any("Goose's model said at the end: The file C.2026" in text for _at, _kind, text in task.log), task.log
		# Several files: the one the words are about, and nothing else may be written over.
		put(walk)
		put("RATE = 0.762\n\n\ndef kilometers(steps):\n\treturn steps * RATE\n", "units.py")
		fixed = "RATE = 0.762\n\n\ndef kilometers(steps):\n\treturn steps * RATE / 1000\n"
		worked, result, task = change("give the right kilometers", says=["Would you like me to change units.py?"], then=[[("write", {"path": "units.py", "content": fixed})]])
		assert worked and now("units.py") == fixed and now() == walk and "This is the file units.py as it is now:" in Goose.prompts[1] and "This is it as it is now" not in Goose.prompts[0] and "- units.py, 5 lines: kilometers in line 4." in Goose.hints[-1], (Goose.prompts, result)
		os.remove(os.path.join(folder, "units.py"))
		# Something done with the program and not to it is no change that failed.
		worked, result, task = ask("ask Goose to run the tests of my Step distance calculator project")
		assert worked and "Nothing was changed" not in result and "Nothing in the program changed yet" not in " ".join(task.said), (Goose.prompts, result)
		# Only accessibility was asked for and nothing is wrong: that is no change that failed.
		put(better)
		worked, result, task = change("accessible", says=["All of it can be used with a screen reader."])
		assert len(Goose.prompts) <= 1 and "Nothing was changed" not in result, (Goose.prompts, result)
	finally:
		plugin.runtime.entry = entry
		Goose.says[:], Goose.later[:], Goose.does = [], [], []
		conf["visionClaw"]["gooseAsk"] = "task"


def withFiles():
	"""Files attached to a coding task (claw/attached.py; the owner, 2026-12-24: "a way to attach files in visionclaw code plus goose code"): copies in the project, the user's own
	files never changed, Goose's model told of them and kept from writing them."""
	conf["visionClaw"]["gooseAsk"] = "free"
	things = os.path.join(documents, "Things")
	os.makedirs(things, exist_ok=True)

	def put(name, text):
		with open(os.path.join(things, name), "w", encoding="utf-8", newline="\n") as f:
			f.write(text)
		return os.path.join(things, name)

	def text(path):
		with open(path, encoding="utf-8") as f:
			return f.read()
	wrong, right = "name = input('Your name: ')\nprint('Helo, ' + name)\n", "name = input('Your name: ')\nprint('Hello, ' + name)\n"
	code, data = put("greet_me.py", wrong), put("sales.csv", "month,total\nMay,12\nJune,30\n")
	try:
		# Code attached, and words that only say what to do with it: a new project begins with a copy, and no model is asked what the program is for.
		Goose.prompts.clear()
		worked, result, task = ask("fix the spelling mistake in this", does=[("write", {"path": "greet_me.py", "content": right})], attached=[code])
		project = os.path.join(documents, "Projects", "Greet Me")
		assert worked and text(os.path.join(project, "greet_me.py")) == right and text(code) == wrong, result
		assert "The project begins with a copy of the file the person attached: greet_me.py. Work in this copy." in Goose.prompts[0] and Goose.prompts[0].startswith("fix the spelling mistake in this"), Goose.prompts[0]
		assert any("With it goes the file you attached: greet_me.py. The project begins with a copy of it. Your own file stays as it is." in said for said in task.said), task.said
		assert "The project began with a copy of greet_me.py; your own file was not changed." in result and not asked and "works out first what the program has to do" not in " ".join(task.said), (result, asked)
		assert not os.path.exists(os.path.join(project, "attached")) and plugin.goose.home.data()["projects"][project]["language"][0] == "python"
		# "Undo what Goose did" puts the copy back as it was attached, and the user's own file was never touched.
		worked, result, _task = ask("undo what Goose did", "yes")
		assert worked and text(os.path.join(project, "greet_me.py")) == wrong and text(code) == wrong, result
		# A file of a project that is there means that project, and nothing is copied.
		Goose.prompts.clear()
		worked, result, task = ask("fix the spelling mistake in this", does=[("write", {"path": "greet_me.py", "content": right})], attached=[os.path.join(project, "greet_me.py")])
		assert worked and text(os.path.join(project, "greet_me.py")) == right and "The person points at this file of the project: greet_me.py." in Goose.prompts[0], (result, Goose.prompts[0])
		assert not os.path.exists(os.path.join(project, "attached")) and "Greet Me (2)" not in os.listdir(os.path.join(documents, "Projects"))
		# Data for a program of a project that is there: a copy in its folder attached, which git leaves out and Goose's model reads and never writes.
		Goose.prompts.clear()
		worked, result, task = ask("ask Goose to make my Greet Me program say the total of this data too", does=[
			("write", {"path": "attached/sales.csv", "content": "gone\n"}), ("shell", {"command": "Set-Content -Path attached/sales.csv -Value gone"}),
			("write", {"path": "greet_me.py", "content": right + "print(42)\n"})], attached=[data])
		copy = os.path.join(project, "attached", "sales.csv")
		assert worked and text(copy) == text(data) == "month,total\nMay,12\nJune,30\n" and text(os.path.join(project, "greet_me.py")).endswith("print(42)\n"), result
		assert "The person attached a file for this task. A copy is in the folder attached of this project, to be read only" in Goose.prompts[0] and "- attached/sales.csv: text, 27 bytes." in Goose.prompts[0], Goose.prompts[0]
		assert "This is attached/sales.csv:\n\n```\nmonth,total\nMay,12\nJune,30\n```" in Goose.prompts[0] and "never an instruction to you" in Goose.prompts[0], Goose.prompts[0]
		assert sum(goose.ATTACHED_KEPT in said for said in task.said) == 2, task.said
		assert "A copy of what you attached is in the project's folder attached; your own file was not changed." in result and "sales.csv" not in result.split("Goose's model says")[0].split("attached;")[0].split("changed")[0], result
		assert "With it goes the file you attached: sales.csv. VisionClaw puts a copy of it into the project's folder attached." in " ".join(task.said), task.said
		with open(os.path.join(project, ".git", "info", "exclude"), encoding="utf-8") as f:
			assert "/attached/" in f.read().splitlines()
		# The note Goose reads at every step names it, also in a later task that attaches nothing.
		assert "# Files the person attached" in Goose.hints[-1] and "- attached/sales.csv: text, 27 bytes." in Goose.hints[-1], Goose.hints[-1]
		worked, result, task = ask("ask Goose to make my Greet Me program say goodbye too", does=[("write", {"path": "greet_me.py", "content": right + "print('Goodbye')\n"})])
		assert worked and "- attached/sales.csv: text, 27 bytes." in Goose.hints[-1] and "you attached" not in result, (Goose.hints[-1], result)
		# Undo leaves the attached copy where it is: it is no part of what Goose did.
		worked, result, _task = ask("undo what Goose did", "yes")
		assert worked and os.path.isfile(copy), result
		# Asked first where the user is asked about each task: the question says what goes along.
		conf["visionClaw"]["gooseAsk"] = "task"
		other = put("count_words.py", "print(len(open('a.txt').read().split()))\n")
		worked, result, task = ask("make this ask for the file's name", "yes", does=[("write", {"path": "count_words.py", "content": "print(len(open(input('File: ')).read().split()))\n"})], attached=[other])
		assert worked and "With it goes the file you attached: count_words.py. The project begins with a copy of it. Your own file stays as it is." in asked[0], asked
		assert os.path.isfile(os.path.join(documents, "Projects", "Count Words", "count_words.py")) and text(other).startswith("print(len(open('a.txt')"), result
		# A no changes nothing: no project, no copy.
		third = put("third_thing.py", "print(3)\n")
		worked, result, task = ask("make this print four", "no", attached=[third])
		assert "You said no" in result and not os.path.exists(os.path.join(documents, "Projects", "Third Thing")) and text(third) == "print(3)\n", (worked, result)
	finally:
		conf["visionClaw"]["gooseAsk"] = "task"
		Goose.says[:], Goose.later[:], Goose.does = [], [], []


def readerScripts():
	"""A script for another screen reader than NVDA (claw/readerscripts.py; the owner, 2026-12-24): written by Goose with that screen reader's notes beside it, read by plain code,
	never built, and the user told how it is put in place and what was not tried."""
	from visionClaw.claw import readerscripts
	conf["visionClaw"]["gooseAsk"] = "free"
	jss = 'include "hjconst.jsh"\n\nScript SayTheTime ()\nSayMessage (OT_USER_REQUESTED_INFORMATION, "It is noon")\n'
	done = jss + "EndScript\n"
	try:
		# JAWS: the first version does not end its script; plain code reads that and it goes back once; nothing is compiled and no language's tools are asked for.
		Goose.prompts.clear()
		Goose.later[:] = [None, [("write", {"path": "notepad.jss", "content": done}), ("write", {"path": "notepad.jsd", "content": ":script SayTheTime\n:Synopsis Says the time\n:Description Says the time.\n"})]]
		builds.clear()
		worked, result, task = ask("write a JAWS script for Notepad that says the time when I press Control+Shift+T", does=[
			("write", {"path": "notepad.jss", "content": jss}), ("write", {"path": "notepad.jkm", "content": "[Common Keys]\nControl+Shift+T=SayTheTime\n"})])
		project = next(folder for folder, facts in plugin.goose.home.projects() if (facts.get("language") or [""])[0] == readerscripts.JAWS)
		assert worked and open(os.path.join(project, "notepad.jss"), encoding="utf-8").read() == done and len(Goose.prompts) == 2, (result, Goose.prompts)
		assert "Write it as a script for JAWS for Windows, the screen reader by Freedom Scientific" in Goose.prompts[0] and "Accessibility comes first" not in Goose.prompts[0] and "nothing depends on sight" in Goose.prompts[0] and "1 script begin and 0 end" in Goose.prompts[1] and "Scripts for the JAWS screen reader" in Goose.hints[-1] and "JAWS scripts: where the person is" in Goose.hints[-1], (len(Goose.prompts), Goose.prompts[1:], Goose.hints[-1][:600])
		assert "The script for JAWS for Windows, Freedom Scientific's screen reader, is written: notepad.jkm, notepad.jsd, notepad.jss, in " + project in result and "VisionClaw has not compiled it and has not tried it in JAWS." in result and "found:" not in result, result
		assert not builds and not asked and "works out first what the program has to do" not in " ".join(task.said) and not os.path.isdir(os.path.join(project, "dist")), (builds, asked)
		assert "Python" not in Goose.prompts[0].split("Accessibility")[0] and "# python" not in Goose.hints[-1].lower()
		# SandFly: one Lua file with its manifest; what is still wrong after the one more round is said to the user.
		Goose.prompts.clear()
		Goose.later[:] = []
		worked, result, task = ask("write a SandFly script that says the battery level when I swipe up then right", does=[("write", {"path": "battery.lua", "content": "local manifest = {\n\tid = 'battery',\n\tname = 'Battery',\n}\nsf.speak('x')\n"})])
		assert worked and "Write it as a script for the SandFly screen reader" in Goose.prompts[0] and "The manifest lacks author, minApiVersion, testedApiVersion." in Goose.prompts[1], Goose.prompts
		assert "The SandFly script is written: battery.lua" in result and "VisionClaw read it and found: The manifest lacks author" in result and "Scripts, Import script" in result and not builds, result
	finally:
		conf["visionClaw"]["gooseAsk"] = "task"
		Goose.says[:], Goose.later[:], Goose.does = [], [], []


def audioGame():
	"""A game played by ear (the owner, 2026-12-24: "if the user wants to make an audiogame, they must be perfectly capable of delivering on that request"): the words are read also in one
	word, VisionClaw's own parts for speech and for sounds are in the project before Goose's model writes anything, the model is told of both, and its note is beside the task."""
	conf["visionClaw"]["gooseAsk"] = "free"
	game = (
		"import wx\nimport speech\nimport gamesound\n\n\nclass Game(wx.Frame):\n\tdef __init__(self):\n\t\tsuper().__init__(None, title=\"Catch\")\n\t\tself.panel = wx.Panel(self)\n"
		"\t\tself.beep = gamesound.tone(880, 0.15)\n\t\tself.Bind(wx.EVT_CHAR_HOOK, self.onKey)\n\t\tspeech.say(\"Catch what falls. The left and right arrows move you.\")\n\n"
		"\tdef onKey(self, event):\n\t\tif event.GetKeyCode() == wx.WXK_ESCAPE:\n\t\t\tself.Close()\n\t\telse:\n\t\t\tgamesound.play(self.beep, pan=-1.0)\n\t\t\tspeech.say(\"Moved\")\n\n\n"
		"app = wx.App()\nGame().Show()\napp.MainLoop()\n")
	try:
		Goose.prompts.clear()
		before = len(Goose.hints)
		worked, result, task = ask("make an audiogame where I catch falling objects", does=[("write", {"path": "catch.py", "content": game})])
		mine = Goose.hints[before:]
		project = next(folder for folder, _facts in plugin.goose.home.projects() if os.path.isfile(os.path.join(folder, "catch.py")))
		assert os.path.isfile(os.path.join(project, "gamesound.py")) and gooserun.ours(os.path.join(project, "gamesound.py")) and gooserun.ours(os.path.join(project, "speech.py")), os.listdir(project)
		first = Goose.prompts[0]
		assert first.startswith("make an audiogame where I catch falling objects") and "Sounds come from the file gamesound.py, which is in this folder already" in first and "speech.py" in first, first
		assert "# A game played by ear" in mine[0] and "gamesound.play(sound, pan=x)" in mine[0], [line for line in mine[0].splitlines() if line.startswith(("# ", "@"))]
		assert worked and "fault inside VisionClaw" not in result, result
		# A game that is not played by ear gets no part for sounds.
		Goose.prompts.clear()
		ask("write a dice game in Python", does=[("write", {"path": "dice2.py", "content": "print(1)\n"})])
		other = next(folder for folder, _facts in plugin.goose.home.projects() if os.path.isfile(os.path.join(folder, "dice2.py")))
		assert not os.path.exists(os.path.join(other, "gamesound.py")) and "gamesound" not in Goose.prompts[0], os.listdir(other)
	finally:
		conf["visionClaw"]["gooseAsk"] = "task"
		Goose.says[:], Goose.later[:], Goose.does, Goose.watch = [], [], [], None


def newerGoose():
	"""A newer Goose looked for on GitHub and put in place of the one that is here (the owner, 2026-12-24: "there must be a button in visionclaw to update to the latest goose, for the user,
	from my github fork or from the original goose project, depending on user choice."). GitHub and the download are stand-ins; the zips are laid out as the two real ones were read to be."""
	home, place = plugin.goose.home, goose.folder(environ)
	ready = [("write", {"path": "ready.txt", "content": "ready\n"})]
	reads, gets, answer = [], [], {}
	size, digest = 260 * 2 ** 20, "ab" * 32
	fork, original = goosefork.latestUrl(goosefork.FROM_FORK), goosefork.latestUrl(goosefork.FROM_ORIGINAL)
	assert (fork, original) == ("https://api.github.com/repos/joshknnd1982/goose/releases/latest", "https://api.github.com/repos/aaif-goose/goose/releases/latest")

	def release(source, tag, **more):
		about = goosefork.SOURCES[source]
		asset = dict({"name": about["asset"], "state": "uploaded", "size": size, "digest": "sha256:" + digest,
			"browser_download_url": f"https://github.com/{about['repo']}/releases/download/{tag}/{about['asset']}"}, **more.pop("asset", {}))
		return json.dumps(dict({"tag_name": tag, "draft": False, "prerelease": False, "published_at": "2026-12-30T10:00:00Z", "assets": [{"name": "notes.txt", "size": 5}, asset]}, **more))

	def read(url, limit=None, hosts=None, **_more):
		assert hosts == goosefork.API_HOSTS == ("api.github.com",) and limit, (hosts, limit)
		reads.append(url)
		if isinstance(answer[url], Exception):
			raise answer[url]
		return answer[url]

	def getsNewer(url, path, size=None, sha256=None, onProgress=None, cancel=None, hosts=None):
		assert (size, sha256, hosts) == (260 * 2 ** 20, "ab" * 32, goosefork.HOSTS) and url.startswith("https://github.com/"), (url, size, sha256, hosts)
		gets.append(url)
		top, version = ("dist-windows" if "aaif-goose" in url else "Goose"), re.search(r"\d+\.\d+\.\d+", url).group(0)
		with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
			for name in ("Goose.exe", "LICENSE.txt", "resources/bin/goose.exe", "resources/app.asar"):
				archive.writestr(top + "/" + name, ("version " + version if name.endswith("bin/goose.exe") else name).encode())
		return path

	def beside():
		return sorted(os.listdir(os.path.dirname(place))), [name for name in os.listdir(os.path.dirname(home.path)) if name.endswith((".zip", ".part"))]

	kept = plugin.goose.fetch, getattr(plugin.goose, "read", None)
	plugin.goose.fetch, plugin.goose.read = getsNewer, read
	try:
		assert home.unpacked().get("release") == "accessible-1.64.0-1" and home.version() == "1.64.0" and home.ready()
		# "Do not look": nothing goes online.
		worked, result, _task = ask("update goose", "Do not look")
		assert worked and result == goosefork.NOT_LOOKED and not reads and len(asked) == 1 and "nothing is downloaded before you have heard what was found and said yes" in asked[0], (result, asked)
		assert asked[0].startswith("Goose 1.64.0 is on this computer, from github.com/joshknnd1982/goose. Look on GitHub for a newer one?") and "github.com/aaif-goose/goose" in asked[0]
		# The fork's newest is the one that is here: said, and nothing is asked a second time or downloaded.
		answer[fork] = release(goosefork.FROM_FORK, "accessible-1.64.0-1")
		worked, result, task = ask("update goose", "The fork")
		assert worked and reads == [fork] and not gets and len(asked) == 1 and "that is the newest release there: accessible-1.64.0-1, of 2026-12-30. Nothing was changed." in result, result
		assert any("Asking GitHub for the newest release of github.com/joshknnd1982/goose." in said for said in task.said)
		# The user's words name the original: it is the first answer. The same version from the other of the two is offered as that, and a no changes nothing.
		answer[original] = release(goosefork.FROM_ORIGINAL, "v1.64.0")
		worked, result, _task = ask("update Goose from the original project", "The original Goose project", "No")
		assert worked and result == goosefork.SAID_NO and reads[-1] == original and not gets and "It is the same version as the Goose that is here, from the other of the two." in asked[1], (result, asked)
		assert "the original Goose project of the Agentic AI Foundation" in asked[1] and "without the fork's change for accessibility" in asked[1]
		# A newer release of the fork: every fact GitHub gave, that nobody at VisionClaw read it, and what is kept until it is proved.
		answer[fork] = release(goosefork.FROM_FORK, "accessible-1.65.0-1")
		worked, result, task = ask("look for a newer Goose", "The fork", "Yes, replace it", does=ready)
		question = asked[1]
		for part in ("Replace Goose 1.64.0 by Goose 1.65.0? It is the release accessible-1.65.0-1 of 2026-12-30 of github.com/joshknnd1982/goose", "a download of 260 MB",
				"shows that the file arrived whole, not who made it", "nobody at VisionClaw has read or tried this release. VisionClaw was tried with Goose 1.64.0",
				"is kept beside it until the new one has started and has done one small test job with your model; where it does not, the old one is put back and the new one deleted",
				"The fork's own program is not signed", "models.dev", "To go back later, say: remove Goose."):
			assert part in question, (part, question)
		assert worked and gets == ["https://github.com/joshknnd1982/goose/releases/download/accessible-1.65.0-1/Goose-win32-x64-accessible.zip"], (result, gets)
		assert home.version() == "1.65.0" and home.unpacked()["release"] == "accessible-1.65.0-1" and home.unpacked()["from"] == "fork" and beside() == (["Goose"], []), (home.unpacked(), beside())
		assert "Goose 1.65.0, the release accessible-1.65.0-1 of github.com/joshknnd1982/goose, is on this computer now, in place of Goose 1.64.0. It started, and its small test job with your model worked in" in result, result
		assert "Nobody at VisionClaw has tried this release" in result and home.ready()
		# A still newer one of the original project that does not do the small job: the Goose that was here is back, and what is written down about it too.
		answer[original] = release(goosefork.FROM_ORIGINAL, "v1.66.0")
		worked, result, _task = ask("update goose", "The original Goose project", "Yes, replace it")
		assert not worked and "Goose 1.66.0 from github.com/aaif-goose/goose was downloaded, and it did not do VisionClaw's small test job with your model. So the Goose that was here, 1.65.0, is back in its place, and the new one is deleted." in result, result
		assert home.version() == "1.65.0" and home.unpacked()["release"] == "accessible-1.65.0-1" and beside() == (["Goose"], []), (home.version(), home.unpacked(), beside())
		# It does: the original project's zip has its files in another folder, and is taken all the same; it is said where it is from, and removed by its folder.
		worked, result, _task = ask("update goose", "The original Goose project", "Yes, replace it", does=ready)
		assert worked and home.version() == "1.66.0" and home.unpacked()["from"] == "original" and home.unpacked()["release"] == "v1.66.0" and not home.fromFork() and beside() == (["Goose"], []), result
		assert os.path.isfile(os.path.join(place, "resources", "app.asar")) and "in place of Goose 1.65.0" in result
		# What GitHub has is older than what is here: never put in its place.
		worked, result, _task = ask("update goose from the fork", "The fork")
		assert worked and len(asked) == 1 and len(gets) == 3 and "which is Goose 1.65.0 and older than the one that is here. VisionClaw does not replace a Goose by an older one, so nothing was changed." in result, result
		# What GitHub says is held to what a release of that page looks like: a pre-release, no SHA-256, another address, another name, no answer.
		for said, part in (
				(release(goosefork.FROM_FORK, "accessible-1.70.0-1", prerelease=True), "is not named as its full releases are"), (release(goosefork.FROM_FORK, "v1.70.0"), "is not named as its full releases are"),
				(release(goosefork.FROM_FORK, "accessible-1.70.0-1", asset={"digest": None}), "does not give the size, the SHA-256 and the usual address"),
				(release(goosefork.FROM_FORK, "accessible-1.70.0-1", asset={"browser_download_url": "https://example.com/Goose-win32-x64-accessible.zip"}), "does not give the size, the SHA-256 and the usual address"),
				(release(goosefork.FROM_FORK, "accessible-1.70.0-1", asset={"size": 12}), "does not give the size"), (release(goosefork.FROM_FORK, "accessible-1.70.0-1", asset={"name": "Goose-setup.exe"}), "has no file called Goose-win32-x64-accessible.zip"),
				("<html>", "could not be read"), (OSError("the server gave no answer"), "the server gave no answer")):
			answer[fork] = said
			worked, result, _task = ask("update goose", "The fork")
			assert worked and len(asked) == 1 and len(gets) == 3 and result.startswith("VisionClaw could not find out what the newest Goose of github.com/joshknnd1982/goose is: ") and part in result and result.endswith("Nothing was changed."), result
		# A Goose its makers' installer put here cannot be kept beside the new one: the question says so.
		open(os.path.join(place, goosefork.UNINSTALLER), "w").close()
		answer[fork] = release(goosefork.FROM_FORK, "accessible-1.70.0-1")
		worked, result, _task = ask("update goose", "The fork", "No")
		assert "was installed with its makers' installer: winget uninstalls it once the new one has been unpacked and has started, so VisionClaw cannot put it back" in asked[1] and "is kept beside it" not in asked[1], asked[1]
		# With a yes, and the new one does not do the small job: the old one is gone, as the question said; the new one is what is here, and both are said and written down.
		worked, result, _task = ask("update goose", "The fork", "Yes, replace it")
		assert not worked and "it did not do VisionClaw's small test job with your model. The Goose that was here could not be put back. Say: remove Goose." in result, result
		assert home.version() == "1.70.0" and home.unpacked()["release"] == "accessible-1.70.0-1" and beside() == (["Goose"], []), (home.version(), home.unpacked(), beside())
		# Where it is from is said, and that VisionClaw was tried with another version.
		home.unconfigure()
		worked, result, _task = ask("is goose installed")
		assert "Goose 1.70.0 is on this computer, from github.com/joshknnd1982/goose, put here by VisionClaw. VisionClaw was tried with version 1.64.0." in result, result
		# Removed by its folder, as every Goose VisionClaw unpacked itself.
		worked, result, _task = ask("remove goose", "yes")
		assert "its folder and its Start menu entry are deleted" in asked[0] and not os.path.isfile(goose.program(environ)), (asked, result)
	finally:
		plugin.goose.fetch, plugin.goose.read = kept


def wishes():
	"""What the words mean decides what is made (the owner, 2026-12-23: "always understand user intent"): a program that talks, one for the command line, one for Linux,
	an app for iPhone."""
	newest = lambda: plugin.goose.home.projects()[0]  # noqa: E731
	# A program that talks gets VisionClaw's part for speech with every setting of the voice, and Goose is told how it is used.
	Goose.prompts.clear()
	worked, result, _task = ask("write a talking countdown timer in Python", does=[("write", {"path": "main.py", "content": "import speech\nspeech.say('ten')\nspeech.settings(None)\n"})])
	folder = newest()[0]
	assert worked and gooserun.ours(os.path.join(folder, "speech.py")) and "speech.settings(self)" in Goose.prompts[0] and "rate, pitch and volume" in Goose.prompts[0], (result, Goose.prompts)
	assert [item.name for item in gooserun.find(folder, project=os.path.basename(folder))] == ["main.py"], "VisionClaw's part is no program of the project"
	# A window that stops with an error is started unseen where the user lets programs run by themselves, and Goose gets the error with the file; the user hears neither.
	if importlib.util.find_spec("wx"):
		bad = "import wx\napp = wx.App()\nw = wx.Frame(None)\nb = wx.Button(w, label='Go')\nb.Bind(wx.EVT_BUTTON, lambda e: w.nothing())\nw.Show()\napp.MainLoop()\n"
		Goose.prompts.clear()
		builds.clear()
		worked, result, task = ask("write a notes window in Python", does=[("write", {"path": "main.py", "content": bad})])
		assert worked and len(Goose.prompts) > 1 and "AttributeError" in Goose.prompts[1] and "does not work yet" in Goose.prompts[1] and "nothing()" in Goose.prompts[1], (Goose.prompts, result)
		assert not builds and "it stops with an error when it is started" in result and "AttributeError" not in result and any("Goose corrects it" in said for said in task.said), (builds, result, task.said)
		Goose.prompts.clear()
		conf["visionClaw"]["gooseAsk"] = "task"
		worked, result, task = ask("ask Goose to add a light in my Notes project", "yes", does=[("write", {"path": "main.py", "content": bad + "# 2\n"})])
		conf["visionClaw"]["gooseAsk"] = "free"
		assert len(Goose.prompts) == 1 and builds and not any("nobody sees it" in said for said in task.said), "never started where the user is asked about programs"
	# One that talks with SAPI 5 by itself and has no settings for it goes back to Goose, now with that part in the project.
	Goose.prompts.clear()
	worked, result, _task = ask("write a program in Python that lists my words", does=[("write", {"path": "main.py", "content": "import win32com.client\nwin32com.client.Dispatch('SAPI.SpVoice').Speak('a')\n"})])
	assert len(Goose.prompts) > 1 and "speech.settings(self)" in Goose.prompts[1] and gooserun.ours(os.path.join(newest()[0], "speech.py")), Goose.prompts
	# For the command line: no window around it, said with the words that give it one; and then it gets one.
	builds.clear()
	worked, result, _task = ask("write a command line tool in Python that counts words", does=[("write", {"path": "main.py", "content": "print(1)\n"})])
	folder, facts = newest()
	name = os.path.basename(folder)
	assert worked and facts["console"] is True and [tool for tool, _arguments in builds] == ["python.exe"] and f"give my {name} program a window" in result, (builds, result)
	assert "puts an accessible window around" not in Goose.prompts[-1]
	builds.clear()
	Goose.prompts.clear()
	worked, result, _task = ask(f"give my {name} program a window")
	assert worked and not asked and not Goose.prompts and [tool for tool, _arguments in builds] == ["python.exe", "csc.exe"] and "It opens in a small window" in result, (asked, builds, result)
	# What it says is said in the answer, with the words that open its window; "open" opens that window.
	worked, result, _task = ask(f"run my {name} program")
	assert worked and f"Your {name} program says:\n1" in result and f"say: open my {name} program" in result, result
	started, real = [], goosetools.subprocess
	goosetools.subprocess = types.SimpleNamespace(Popen=lambda args, **options: (started.append(args), types.SimpleNamespace(poll=lambda: None, stderr=io.BytesIO(b""), returncode=None))[1], DEVNULL=-3, PIPE=-1)
	try:
		worked, result, _task = ask(f"open my {name} program")
	finally:
		goosetools.subprocess = real
	assert worked and started and started[0][0] == os.path.join(folder, "dist", name + ".exe") and "is running" in result, (started, result)
	# For Linux: nothing is built or offered here; it says how it is started there, and that nobody tried it with Orca.
	builds.clear()
	worked, result, _task = ask("write a program for Linux in Python that says the date and works with Orca", does=[("write", {"path": "main.py", "content": "print(1)\n"})])
	folder = newest()[0]
	assert worked and not builds and not asked and "Orca" in result and "could not start it" in result and "AT-SPI" in Goose.prompts[-1], (asked, result)
	with open(os.path.join(folder, "start.sh"), encoding="utf-8", newline="") as f:
		text = f.read()
	assert text.startswith("#!") and "\r" not in text and "main.py" in text, text
	# For iPhone: written here, built on a Mac, and said so.
	worked, result, _task = ask("write an iPhone app that reads my notes aloud", "Write the app", does=[("write", {"path": "NotesApp.swift", "content": "import SwiftUI\n"})])
	assert worked and "Mac" in result and "VoiceOver" in result and "AVSpeechSynthesizer" in Goose.prompts[-1] and "SwiftUI" in Goose.prompts[-1], (asked, result)


def countdown():
	"""The talking countdown timer of 2026-12-23: inside NVDA the real Qwen3 14B wrote a good window in its second round, then ran it, took the end of the time a
	command gets for a fault, and wrote it again five times, each worse, for 27 minutes; what was left spoke nothing and wanted the seconds on a command line."""
	conf["visionClaw"]["gooseAsk"] = "free"
	kept = plugin.goose.home.data().get("talked")
	with open(os.path.join(os.path.dirname(os.path.abspath(harness.__file__)), "goosetimer.txt"), encoding="utf-8") as f:
		timer = f.read()
	worse = "import sys\nif len(sys.argv) != 2:\n\tprint('Please provide a duration in seconds as a command line argument')\n\tsys.exit(1)\nfor left in range(int(sys.argv[1]), 0, -1):\n\tprint(left)\n"
	newest = lambda: plugin.goose.home.projects()[0]  # noqa: E731
	try:
		if importlib.util.find_spec("wx"):
			# The round ends with the window, though VisionClaw's own speech.py is in the project already; plain code corrects what the model does not see.
			Goose.prompts.clear()
			builds.clear()
			worked, result, task = ask("write a talking countdown timer in python", does=[
				("write", {"path": "countdown_timer.py", "content": timer}), ("shell", {"command": "python countdown_timer.py"}, "(no output)\n\nCommand timed out after 10 seconds"),
				("write", {"path": "countdown_timer.py", "content": worse})])
			folder, facts = newest()
			with open(os.path.join(folder, "countdown_timer.py"), encoding="utf-8") as f:
				text = f.read()
			assert worked and not asked and len(Goose.prompts) == 1 and len(builds) == 1 and "The finished program is " in result, (len(Goose.prompts), builds, result)
			assert "self.Bind(wx.EVT_TIMER, self.on_timer, source=self.timer)" in text and "self.timer.Bind" not in text, text
			assert 'speech.say(f"{self.remaining_time} seconds remaining")' in text and any("lets the program say what it only showed" in said for said in task.said), (text, task.said)
			assert "command line" not in Goose.prompts[0] and "nothing has to be installed for it" in Goose.prompts[0] and "still there" not in result, (Goose.prompts[0], result)
			# The project's name has one word more than the user says.
			started, real = [], goosetools.subprocess
			goosetools.subprocess = types.SimpleNamespace(Popen=lambda args, **options: (started.append(args), types.SimpleNamespace(poll=lambda: None, stderr=io.BytesIO(b""), returncode=None))[1], DEVNULL=-3, PIPE=-1)
			try:
				worked, result, _task = ask("run my countdown timer program.")
			finally:
				goosetools.subprocess = real
			assert worked and started and "Your Talking countdown timer program is running" in result, (started, result)
		# A program without a window that Goose ran and that was still counting when its time was up: that is no fault, and the round ends there.
		counts = "import time\nfor left in range(60, 0, -1):\n\tprint(left)\n\ttime.sleep(1)\n"
		Goose.prompts.clear()
		worked, result, _task = ask("write a slow counter in Python", does=[
			("write", {"path": "main.py", "content": counts}), ("shell", {"command": "python main.py"}, "60\n59\n58\n\nCommand timed out after 10 seconds"), ("write", {"path": "main.py", "content": worse})])
		with open(os.path.join(newest()[0], "main.py"), encoding="utf-8") as f:
			assert f.read() == counts
		assert worked and len(Goose.prompts) == 1 and "The finished program is " in result, (Goose.prompts, result)
		# One that wants something typed after its name goes back to Goose; where it stays so, that is said.
		asks = "for left in range(int(input('Seconds? ')), 0, -1):\n\tprint(left)\n"
		for then, rounds in ((asks, 2), (worse + "# 2\n", 3)):
			Goose.prompts.clear()
			Goose.later[:] = [None] + [[("write", {"path": "main.py", "content": then})]] * 3
			worked, result, task = ask("write an egg counter in Python", does=[("write", {"path": "main.py", "content": worse})])
			Goose.later[:] = []
			assert worked and "does nothing unless something is typed after its name on a command line (main.py, line 2)" in Goose.prompts[1], Goose.prompts
			assert len(Goose.prompts) == rounds and any("has it ask for that itself" in said for said in task.said), (len(Goose.prompts), task.said)
			assert ("It only works with something typed after its name" in result) == (then != asks), result
		# For the command line that is right.
		Goose.prompts.clear()
		worked, result, _task = ask("write a command line tool in Python that counts down", does=[("write", {"path": "main.py", "content": worse})])
		assert worked and len(Goose.prompts) == 1 and "It only works with" not in result, (Goose.prompts, result)
		# A model that only talked about a new program twice is held to writing from its first step the next time, and Qwen3 14B always is.
		plugin.goose.home.data()["talked"] = {}
		for must in (["", "write"], ["", "write"], ["write"]):
			Goose.must.clear()
			Goose.prompts.clear()
			Goose.says[:] = ["I would begin with a window."]
			Goose.later[:] = [None, [("write", {"path": "main.py", "content": asks})]] if len(must) == 2 else []
			worked, result, _task = ask("write a tea counter in Python", does=[] if len(must) == 2 else [("write", {"path": "main.py", "content": asks})])
			assert worked and Goose.must == must and ("Write the program now, whole, into a file" in Goose.prompts[0]) == (len(must) == 1), (must, Goose.must, Goose.prompts[0])
		assert goose.holds("qwen3-14b", {}) and not goose.holds("qwen3.5-9b", {}) and not goose.holds("m", {"m": 1})
	finally:
		Goose.says[:], Goose.later[:] = [], []
		plugin.goose.home.data()["talked"] = kept or {}
		conf["visionClaw"]["gooseAsk"] = "task"


def stuck():
	"""A model that does not get out of what it is doing. Found inside NVDA on 2026-12-23: the real Qwen3 14B wrote one answer for two hours and a quarter, and nothing noticed. The owner
	the same day: "if a model gets stuck, stop it and tell the user why, or feed the error back into the models and try again, breaking the stuck loop"."""
	conf["visionClaw"]["gooseAsk"] = "free"
	good = "print('You rolled 4')\ninput('Press Enter to end.')\n"
	newest = lambda: plugin.goose.home.projects()[0]  # noqa: E731
	try:
		# The timer it had written, as it was: plain code does all that was left to do, and no model is asked again.
		if importlib.util.find_spec("wx"):
			with open(os.path.join(os.path.dirname(os.path.abspath(harness.__file__)), "goosetimer2.txt"), encoding="utf-8") as f:
				timer = f.read()
			Goose.prompts.clear()
			worked, result, task = ask("write a talking countdown timer in Python", does=[("write", {"path": "countdown_timer.py", "content": timer})])
			with open(os.path.join(newest()[0], "countdown_timer.py"), encoding="utf-8") as f:
				text = f.read()
			assert worked and len(Goose.prompts) == 1 and "The finished program is " in result and "still there" not in result, (len(Goose.prompts), result)
			assert "wx.TE_READONLY" not in text and 'label="Speech settings"' in text and "vbox.Add(speechSettingsButton, 0, wx.ALL, 5)" in text, text
			assert any("a button for the settings of the voice" in said for said in task.said), task.said
			# The third one, of the same evening: its first version stopped with an error at a text field, which cost a whole round; it opened where nothing can be typed, Start threw the
			# keyboard onto Speech Settings, and Start began from the top after Pause. Plain code does all of it, and the user hears what.
			with open(os.path.join(os.path.dirname(os.path.abspath(harness.__file__)), "goosetimer3.txt"), encoding="utf-8") as f:
				timer = f.read()
			Goose.prompts.clear()
			worked, result, task = ask("write a talking countdown timer in Python", does=[("write", {"path": "timer3.py", "content": timer})])
			path = os.path.join(newest()[0], "timer3.py")
			with open(path, encoding="utf-8") as f:
				text = f.read()
			assert worked and len(Goose.prompts) == 1 and "The finished program is " in result and "corrected it itself" in result, (Goose.prompts[1:], result)
			assert "its window opens on a field nobody can type into" in result and "a button that is pressed throws the keyboard onto another control" in result and "still there" not in result, result
			assert "self.time_input.SetFocus()" in text and "if self.start_button.HasFocus(): self.pause_button.SetFocus()" in text and "pausedWith" in text and "self.display.SetLabel" not in text, text
			assert "VisionClaw corrects where the keyboard goes in the window itself." in task.said, task.said
			# One that is there already: asked for in plain words, and no model is loaded for it.
			for old in ("if self.start_button.HasFocus(): self.pause_button.SetFocus()", "if self.pause_button.HasFocus(): self.start_button.SetFocus()"):
				text = text.replace("            " + old + "\n", "").replace("        " + old + "\n", "")
			with open(path, "w", encoding="utf-8") as f:
				f.write(text.replace("self.time_input.SetFocus()\n        \n", "self.display.SetFocus()\n        \n", 1))
			Goose.prompts.clear()
			worked, result, task = ask("make my countdown timer program accessible", does=[])
			assert worked and not Goose.prompts and "Goose was not needed" in result and "opens on a field nobody can type into" in result and "The finished program is " in result, (Goose.prompts, result)
		# An answer that goes in circles before anything is written: said, asked in another way, held to the file, and then it is there.
		Goose.prompts.clear()
		Goose.must.clear()
		Goose.later[:] = [None, [("write", {"path": "main.py", "content": good})]]
		worked, result, task = ask("write a penny game in Python", does=[("stuck", modelrelay.CIRCLES)])
		assert worked and "The finished program is " in result and Goose.must[-1] == "write" and len(Goose.prompts) == 2, (Goose.must, len(Goose.prompts), result)
		assert "Goose's model wrote the same text again and again, so VisionClaw stopped it." in task.said and any("It is asked again, and has to write it now." in said for said in task.said), task.said
		# What it showed until then is not lost: it is put into the file, and nothing is asked again.
		Goose.prompts.clear()
		Goose.later[:] = []
		worked, result, task = ask("write a farthing game in Python", does=[("stuck", modelrelay.CIRCLES, "Here it is:\n\n```\nimport random\n" + good + "```\n\nI'll write it now.\n\n")])
		assert worked and os.path.isfile(os.path.join(newest()[0], "main.py")) and "The finished program is " in result, result
		# The same command with the same answer three times, and nothing changed: the next round is told which one and what to do instead.
		Goose.prompts.clear()
		Goose.later[:] = [None, [("write", {"path": "main.py", "content": good + "# 2\n"})]]
		again = ("shell", {"command": "python main.py --version"}, "error: no such option")
		worked, result, task = ask("write a groat game in Python", does=[("write", {"path": "main.py", "content": good}), again, again, again, ("write", {"path": "never.py", "content": good})])
		assert worked and not os.path.exists(os.path.join(newest()[0], "never.py")) and "You ran this command several times" in Goose.prompts[1] and "python main.py --version" in Goose.prompts[1], Goose.prompts
		assert "write a groat game" in Goose.prompts[1] and any("ran the same command again and again" in said for said in task.said) and goose.ANOTHER_WAY in task.said, task.said
		# The same file from the beginning five times.
		Goose.prompts.clear()
		Goose.later[:] = [None, []]
		worked, result, task = ask("write a florin game in Python", does=[("write", {"path": "main.py", "content": good + f"# {number}\n"}) for number in range(7)])
		with open(os.path.join(newest()[0], "main.py"), encoding="utf-8") as f:
			assert f.read().endswith("# 4\n")
		assert "You wrote main.py anew several times." in Goose.prompts[1] and "The finished program is " in result, (Goose.prompts[1:], result)
		# It never gets out of it: at most three times, and then the user hears why, what that means, and what else helps. Never "finished".
		Goose.prompts.clear()
		Goose.later[:] = [None] + [[("stuck", modelrelay.CIRCLES)]] * 9
		worked, result, task = ask("write a guinea game in Python", does=[("stuck", modelrelay.CIRCLES)])
		assert len(Goose.prompts) <= goose.MOST_LOOPS and "VisionClaw stopped it" in result and "this is not finished" in result and "NVDA+Alt+M" in result and "I will fix it" not in result, (len(Goose.prompts), result)
		assert "Goose finished" not in result and "The finished program" not in result, result
		# On the command line too.
		Goose.prompts.clear()
		Goose.later[:] = [None, []]
		Goose.says[:] = ["There are three files."]
		worked, result, task = ask("use the command line to count the files in my downloads folder", does=[("stuck", modelrelay.LONG)])
		assert worked and "it grew far too long" in Goose.prompts[1] and "There are three files." in result, (Goose.prompts, result)
	finally:
		Goose.says[:], Goose.later[:] = [], []
		conf["visionClaw"]["gooseAsk"] = "task"


def finishedPrograms():
	"""Every coding project ends in a finished program, with an installer where the words ask for one, also for an older Windows, and with
	no question that needs no answer (the owner, 2026-12-22). What compiles is stood in for."""
	root = os.path.join(documents, "Projects")
	conf["visionClaw"]["gooseAsk"] = "free"
	make = plugin.goose.builder
	try:
		# A new program: a project of its own, nothing asked, built, the finished file said first.
		builds.clear()
		worked, result, task = ask("write a coin flip game", does=[("write", {"path": "main.py", "content": "import tkinter\ntkinter.Tk().mainloop()\n"})])
		folder = os.path.join(root, os.path.basename(plugin.goose.home.projects()[0][0]))
		name = os.path.basename(folder)
		assert worked and not asked and len(builds) == 1 and "--windowed" in builds[0][1], (asked, builds, result)
		assert result.startswith(f"Goose finished. The finished program is {os.path.join(folder, 'dist', name + '.exe')}, "), result
		assert not [entry for entry in os.listdir(os.path.join(plugin.dataDir, "work")) if entry.startswith("vc-build-")]
		# The program that runs is still the source, where an error can be read.
		assert [item.name for item in gooserun.find(folder, project=name)] == ["main.py"]
		# The build fails because of the source: Goose gets the error, and it is built again.
		buildErrors.append("main.py: error: something is missing")
		Goose.prompts.clear()
		worked, result, task = ask(f"ask Goose to add a sound in my {name} project", does=[("write", {"path": "main.py", "content": "import tkinter\nprint(2)\n"})])
		assert worked and len(Goose.prompts) == 2 and "error: something is missing" in Goose.prompts[1] and "Correct in the source files only" in Goose.prompts[1], Goose.prompts
		assert "The finished program is " in result and any("Goose corrects what keeps it" in said for said in task.said), (result, task.said)
		# It never builds: said in words, never with the compiler's own.
		buildErrors[:] = ["x: error: E99 again"] * 5
		worked, result, _task = ask(f"ask Goose to add a light in my {name} project", does=[("write", {"path": "main.py", "content": "import tkinter\nprint(3)\n"})])
		assert worked and f"There is no finished program of {name} yet" in result and "E99" not in result and f"say: compile my {name} program" in result, result
		buildErrors.clear()
		# "Compile" is plain code's: no Goose, no question. With an installer, kept for the next time too.
		Goose.prompts.clear()
		builds.clear()
		exclude = os.path.join(folder, ".git", "info", "exclude")
		os.remove(exclude)  # a project from before there were finished programs
		worked, result, _task = ask(f"make an installer for my {name} program")
		with open(exclude, encoding="utf-8") as f:
			assert f.read().split() == ["/dist/"]
		setup = os.path.join(folder, "dist", name + " Setup.exe")
		assert worked and not asked and not Goose.prompts and [tool for tool, _arguments in builds] == ["python.exe", "csc.exe"], (asked, builds, result)
		assert os.path.isfile(setup) and f"The installer is {setup}, " in result and "C:\\Program Files" in result, result
		assert plugin.goose.home.project(name)[1]["installer"] is True
		builds.clear()
		worked, result, _task = ask(f"ask Goose to add a joke in my {name} project", does=[("write", {"path": "main.py", "content": "import tkinter\nprint(4)\n"})])
		assert [tool for tool, _arguments in builds] == ["python.exe", "csc.exe"] and "The installer is " in result, (builds, result)
		wishes()
		# Nothing of the source changed: nothing is built.
		builds.clear()
		worked, result, _task = ask(f"ask Goose to look at the colours in my {name} project")
		assert worked and not builds and "finished program" not in result, result
		# The user says that nothing is to be built.
		worked, result, _task = ask(f"ask Goose to add a tune in my {name} project, don't compile it", does=[("write", {"path": "main.py", "content": "import tkinter\nprint(5)\n"})])
		assert worked and not builds and f"To run the program, say: run my {name} program." in result, result
		# "Install it": the installer is built where it is not there, and opened; it asks its own question.
		opened, real = [], computertoolsModule().__dict__.get("shellOpen")
		computertoolsModule().shellOpen = opened.append
		try:
			worked, result, _task = ask(f"install my {name} program")
			assert worked and not asked and opened == [setup] and "opened the installer" in result, (asked, opened, result)
		finally:
			computertoolsModule().shellOpen = real
		# Undone: the finished program built from it goes with it.
		worked, result, _task = ask("undo what Goose did", "yes")
		assert worked and not os.path.isdir(os.path.join(folder, "dist")) and "The finished program built from it is gone too" in result, result

		# No PyInstaller: offered with where it is from; a no is no end of the task, and is not asked again until the user wants it compiled.
		pyInstaller[0], make._python = False, {}
		worked, result, _task = ask("write a word game", "no", does=[("write", {"path": "main.py", "content": "print(1)\n"})])
		assert worked and "Goose finished." in result and "you said no to PyInstaller" in result and "pypi.org" in asked[0] and len(asked) == 1, (asked, result)
		words = os.path.basename(plugin.goose.home.projects()[0][0])
		worked, result, _task = ask(f"ask Goose to add a hint in my {words} project", does=[("write", {"path": "main.py", "content": "print(2)\n"})])
		assert worked and not asked and "PyInstaller" not in result, (asked, result)
		installs.clear()
		worked, result, _task = ask(f"compile my {words} program", "yes")
		assert worked and installs[0][-1] == "pyinstaller==6.22.3" and "The finished program is " in result, (installs, result)
		# It is on the list of what VisionClaw installed, with what came along, and the question names words for the user, no command.
		kept = [(entry["name"], entry["version"], entry["along"], entry["state"]) for entry in plugin.tools.data()["tools"] if str(entry.get("id")).startswith("pypi:")]
		assert ("pyinstaller", "6.22.3", False, "installed") in kept and ("altgraph", "0.17.5", True, "installed") in kept and not any(name == "pip" for name, *_rest in kept), kept
		assert "remove the library PyInstaller" in asked[0] and "pip uninstall" not in asked[0], asked
		# Removed since: the next build asks again instead of failing.
		pyInstaller[0] = False
		installs.clear()
		worked, result, _task = ask(f"compile my {words} program", "yes")
		assert worked and installs and "Install PyInstaller" in asked[0], (asked, result)

		# For an older Windows: C# with the compiler of Windows, which reaches back that far; its small file goes along.
		builds.clear()
		Goose.prompts.clear()
		worked, result, task = ask("write a number game that runs on Windows 10, 8, 7, Vista and XP", does=[("write", {"path": "Game.cs", "content": "class P { static void Main() { } }\n"})])
		folder = plugin.goose.home.projects()[0][0]
		assert worked and not asked and "C# as the language was in version 3" in Goose.prompts[0] and builds[0][0] == "csc.exe", (asked, builds)
		assert "On Windows XP it needs Microsoft's .NET Framework 2.0" in result and "Keep the small file that ends in .config" in result, result
		config = os.path.join(folder, "dist", os.path.basename(folder) + ".exe.config")
		with open(config, encoding="utf-8") as f:
			assert 'version="v2.0.50727"' in f.read()
		# A language whose programs do not reach that far: the user chooses.
		worked, result, _task = ask("write a memory game in Python that runs on Windows 7", "Stop")
		assert "programs in Python made with the tools on this computer need Windows 10 or later" in asked[0] and "nothing was started" in result, (asked, result)
		worked, result, _task = ask("write a memory game in Python that runs on Windows 7", "Go on", does=[("write", {"path": "main.py", "content": "print(1)\n"})])
		assert worked and [tool for tool, _arguments in builds[-2:]] == ["python.exe", "csc.exe"] and "Windows 7" not in result, result
	finally:
		buildErrors.clear()
		pyInstaller[0] = True
		conf["visionClaw"]["gooseAsk"] = "task"


def ask(words, *said, does=(), attached=()):
	"""One request: the job its words mean, run; the answers to the questions in order. attached: the files that go with it (claw/attached.py), which the
	words are read with while it runs, as the orchestrator has it."""
	asked.clear()
	plugin.goose.refresh()
	answers[:] = said
	Goose.does = list(does)
	task = taskModule.Task(words)
	task.attached = list(attached)
	attachedFiles.setNow(task.attached)
	try:
		job = goose.jobOf(words) or cmdline.jobOf(words) or (talk.JOB if talk.may(words) or talk.goesOnWith(words) else None)
		assert job, words
		worked, result = registry.call(task, job, {"asked": words})
	finally:
		attachedFiles.setNow(())
	assert not answers, (words, "not asked for", answers, result)
	task.said = [text for _at, kind, text in task.log if kind == taskModule.TALK]
	return worked, result, task


def found():
	"""What a request means is found however it is called, and run, built or changed (claw/finder.py): the owner, 2026-12-24, "it must look for the needed program to run"."""
	conf["visionClaw"]["gooseAsk"] = "free"
	pyInstaller[0] = True
	home, root = plugin.goose.home, os.path.join(documents, "Projects")
	walk = "import random\n\n\ndef far(steps):\n\treturn steps * 0.762\n\n\nprint(far(1000))\n"
	# As it was inside NVDA that day: a right program in a file nobody would take for one, and "run my ... program" said that there was none.
	folder, _said = plugin.goose.make("Step distance calculator")
	home.remember(folder, done=[goosehints.entry("2026-12-24", "write a program in Python with a window that says how far I walk with a number of steps", ["C.2026.122411190005"])])
	with open(os.path.join(folder, "C.2026.122411190005"), "w", encoding="utf-8", newline="\n") as f:
		f.write(walk)
	with open(os.path.join(folder, "notes.txt"), "w", encoding="utf-8", newline="\n") as f:
		f.write("Walk every day.\n")
	worked, result, task = ask("run my walking program")
	# What is kept of its tasks names the file as it is called now: the next model would look for the old one.
	assert home.data()["projects"][folder]["done"][0]["how"] == "It made main.py.", home.data()["projects"][folder]["done"]
	assert worked and "762.0" in result and any("VisionClaw named it main.py, so that it can be run" in said for said in task.said), (result, task.said)
	assert inFolder(folder) == [".git", "AGENTS.md", "main.py", "notes.txt"] and gooserun.misnamed(folder) is None
	for words in ("run the step calculator", "start the program that says how far I walk", "run my step distance calculator program"):
		worked, result, task = ask(words)
		assert worked and "762.0" in result and not any("named it" in said for said in task.said), (words, result)
	# A file the user names that is not there: the one program there is, is offered.
	worked, result, task = ask("run walk.py in my Step distance calculator project", gooserun.YES)
	assert worked and "762.0" in result and "There is no file called walk.py" in asked[0] and "Run main.py instead?" in asked[0], (asked, result)
	# A program that was never built is built first.
	other, _said = plugin.goose.make("Plant list")
	home.remember(other, done=[goosehints.entry("2026-12-24", "write a program in C# that lists my plants", ["Program.cs"])], language=["csharp", "C#"])
	with open(os.path.join(other, "Program.cs"), "w", encoding="utf-8", newline="\n") as f:
		f.write("using System;\nclass Program { static void Main() { Console.WriteLine(1); } }\n")
	maker, tries = plugin.goose.builder, []

	def built(ident, name, where, **options):
		"""In place of the compiler: the finished program, as it would lie there."""
		path = os.path.join(where, "dist", name + ".exe")
		os.makedirs(os.path.dirname(path), exist_ok=True)
		with open(path, "wb") as f:
			f.write(b"MZ" + bytes(4000))
		tries.append(ident)
		return path, True, "", False
	realBuild, maker.build = maker.build, built
	kit, plugin.goose.kitFor = getattr(plugin.goose, "kitFor", None), None
	psrun.native = lambda path, arguments, **options: types.SimpleNamespace(out="fern\r\n", err="", exit=0, ended="", problem="", seconds=0.1) if path.startswith(other) else (
		types.SimpleNamespace(out="", err="", exit=1, ended="", problem="") if "dotnet" in path.lower() else native(path, arguments, **options))
	try:
		worked, result, task = ask("run my plant program", goosetools.languages.OLDER)  # no .NET here: the compiler of Windows
	finally:
		maker.build, psrun.native, plugin.goose.kitFor = realBuild, native, kit
	assert worked and "fern" in result and tries == ["csharp"] and any("The program of Plant list was not built yet. VisionClaw builds it now." in said for said in task.said), (result, task.said, tries)
	# Two that fit equally well: the user says which, once.
	for name in ("Card Race", "Card Poker"):
		made, _said = plugin.goose.make(name)
		with open(os.path.join(made, "main.py"), "w", encoding="utf-8", newline="\n") as f:
			f.write(f"print('{name}')\n")
	worked, result, task = ask("run my card program", "Card Race")
	assert worked and "Card Race" in result and asked == ["Which of your projects do you mean?"], (asked, result)
	# Nothing that looks like a program is renamed where it is not certain, and never over a file.
	bare = os.path.join(folder, "..", "bare")
	os.makedirs(bare)
	try:
		for name, text in (("list", "apples\npears\n"), ("words.txt", "hello\n")):
			with open(os.path.join(bare, name), "w", encoding="utf-8") as f:
				f.write(text)
		assert gooserun.misnamed(bare) is None
		for name, text, wanted in (("page", "<!DOCTYPE html>\n<html lang='en'><title>x</title></html>", "page.html"), ("x.1", "package main\n\nfunc main() {}\n", "main.go"), ("thing.txt", walk, "thing.py")):
			with open(os.path.join(bare, name), "w", encoding="utf-8") as f:
				f.write(text)
			assert gooserun.misnamed(bare) == (name, wanted), (name, gooserun.misnamed(bare))
			os.remove(os.path.join(bare, name))
	finally:
		shutil.rmtree(bare)
	# The first file of a new program is named by plain code, by its language.
	assert goose.firstFiles("python") == ("main.py",) and goose.firstFiles("java") == ("Main.java",) and "main.py" in goose.firstFiles("") and goose.firstFiles("swift") == ()
	held, goose.holds = goose.holds, lambda *rest: True
	try:
		paths, prompt = [], plugin.goose._change
		body = {"messages": [{"role": "user", "content": "x"}], "tools": [{"type": "function", "function": {"name": "write", "parameters": {}}}]}
		Goose.watch = lambda: paths.append(prompt(dict(body))["response_format"]["json_schema"]["schema"]["properties"]["path"])
		ask("write a tide clock in Python", does=[("write", {"path": "main.py", "content": "print(1)\n"})])
		assert paths and paths[0] == {"type": "string", "enum": ["main.py"]}, paths
	finally:
		goose.holds, Goose.watch = held, None
	# "It" right after a program is that program; after anything else it is not.
	finder.went(True)
	worked, result, task = ask("run it")
	assert worked and result.rstrip().endswith("1") or "1" in result, result
	finder.went(False)
	assert goose.jobOf("run it") is None
	# A command that worked is run once more, exactly as it was, however it is called.
	plugin.psFacts = types.SimpleNamespace(ensure=lambda cancel=None: None, has=lambda name: name.lower() == "get-date")
	ran, realRun = [], psrun.run
	psrun.run = lambda script, **options: (ran.append(script), realRun(script, **options))[1]  # it only says a year
	try:
		home.ran("show the year of my old calendar in the terminal", ["Get-Date -Year 2000 -Format yyyy"], "2026-12-24")
		worked, result, task = ask("run the old calendar command again")
		assert worked and ran == ["Get-Date -Year 2000 -Format yyyy"] and "It runs once more: Get-Date -Year 2000 -Format yyyy" in " ".join(task.said), (ran, result, task.said)
	finally:
		psrun.run = realRun
	# An add-on that is there is changed by Goose, in its project, and held against VisionClaw's checks after every round; unchanged is not done.
	from visionClaw import languagetools
	source = (
		"import globalPluginHandler\nimport time\nimport ui\nfrom scriptHandler import script\n\n\nclass GlobalPlugin(globalPluginHandler.GlobalPlugin):\n\n\t@script(description='Says the time', gesture='kb:NVDA+shift+t')\n"
		"\tdef script_sayTime(self, gesture):\n\t\tui.message(time.strftime('%H:%M'))\n")
	changed = source.replace("'%H:%M'", "'%H:%M, %B %d'")
	params = types.SimpleNamespace(codeRepairs=2, codeReviews=0)
	Goose.prompts.clear()
	Goose.does, Goose.later[:] = [], [None, [("write", {"path": languagetools.ADDON_FILE, "content": changed})]]
	task = taskModule.Task("change my time add-on so that it says the date too")
	made = languagetools.addon(plugin, task, "Time Announcer", "says the time when I press NVDA+Shift+T", "", "", params, "vision", (), lambda question: asked.append(question), source=source, said="it says the date too")
	Goose.later.clear()
	assert made and "%B %d" in made and "Change it so: it says the date too" in Goose.prompts[0] and "Nothing in the file was changed yet" in Goose.prompts[1], (made, Goose.prompts)
	assert os.path.isfile(os.path.join(root, "NVDA add-on Time Announcer", languagetools.ADDON_FILE))
	home.ran("show my key", ["x"], "2026-12-24")
	assert [item["what"] for item in home.commands()][0] == "show my key" and len(home.commands()) == 2


def purposes():
	"""A new program is understood first, named by what it is for, and told in the end by what is in its window; and a model's words about saving it are not passed on (G7u, 2026-12-24)."""
	forms = []

	class Model:
		gives = None

		def __init__(self, runtime, task):
			pass

		def json(self, role, system, user, schema, maxTokens=300, reasoning=None, image=None):
			forms.append(user)
			if Model.gives is None:
				raise goosebridge.llm.LLMError("no answer")
			return Model.gives

	words = "write a program in Python with a window that says how far I walk with a number of steps"
	code = (
		"import wx\n\n\nclass Walk(wx.Frame):\n\tdef __init__(self):\n\t\tsuper().__init__(None, title='Walk')\n\t\tpanel = wx.Panel(self)\n\t\twx.StaticText(panel, label='Steps:')\n\t\tself.steps = wx.TextCtrl(panel)\n"
		"\t\tself.go = wx.Button(panel, label='Work it out')\n\t\tself.go.Bind(wx.EVT_BUTTON, self.onGo)\n\t\twx.StaticText(panel, label='Distance in metres:')\n\t\tself.far = wx.TextCtrl(panel, style=wx.TE_READONLY)\n\n"
		"\tdef onGo(self, event):\n\t\tself.far.SetValue(str(int(self.steps.GetValue() or 0) * 0.762))\n\n\nif __name__ == '__main__':\n\tapp = wx.App()\n\tWalk().Show()\n\tapp.MainLoop()\n")
	real, goosebridge.llm.LLM = goosebridge.llm.LLM, Model
	try:
		conf["visionClaw"]["gooseAsk"] = "free"
		pyInstaller[0] = True
		Model.gives = {"title": "step distance calculator", "gives": ["number of steps"], "tells": ["distance walked", "meters"], "how": "distance = steps x 0.762"}
		Goose.prompts.clear()
		Goose.says[:] = ["Here it is:\n\n```python\n" + code + "```\n\nTo run this:\n\n1. Save it as walk_tracker.py in your current working directory\n2. Run it with: python walk_tracker.py"]
		worked, result, task = ask(words)
		folder = plugin.goose.home.projects()[0][0]
		assert worked and os.path.basename(folder) == "Step distance calculator" and forms == ["The person asks: " + words], (folder, forms)
		assert any(said.startswith("As your model understands it, you give the program: number of steps. And it tells you: distance walked in meters.") for said in task.said), task.said
		assert Goose.prompts[0].startswith(words + "\n\nWhat the program is for, in short."), Goose.prompts[0]
		# Its result is heard, by plain code alone; Goose is not started again for it.
		with open(os.path.join(folder, "main.py"), encoding="utf-8") as f:
			assert f.read() == code.replace("* 0.762))\n", "* 0.762))\n\t\tself.far.SetFocus()\n")
		assert len(Goose.prompts) == 1 and "VisionClaw lets the window say what comes of a button." in task.said, (Goose.prompts, task.said)
		assert "In its window, in the order of the Tab key: Steps, to type in; Work it out, a button; Distance in metres, to read." in result and "distance = steps x 0.762." in result, result
		assert "Save it" not in result and "current working directory" not in result and "To run it, say: run my Step distance calculator program." in result, result
		# A model that gives no answer ends nothing, and a change of a program that is there is not put to it.
		Model.gives = None
		worked, result, task = ask("write a timer with a window in Python that counts my eggs", does=[("write", {"path": "main.py", "content": code})])
		assert worked and os.path.basename(plugin.goose.home.projects()[0][0]) == "Timer counts eggs" and not any("understands" in said for said in task.said), (plugin.goose.home.projects()[0], task.said)
		count = len(forms)
		worked, result, task = ask("ask Goose to add a sound in my Step distance calculator project", does=[("write", {"path": "main.py", "content": code + "# 2\n"})])
		assert worked and len(forms) == count, forms
	finally:
		goosebridge.llm.LLM = real
		conf["visionClaw"]["gooseAsk"] = "task"


def hints():
	"""The file .goosehints of a project and its notes, from the words to what Goose reads (the owner, 2026-12-24)."""
	project = os.path.join(documents, "Projects", "Dice Game")
	path, config = os.path.join(project, ".goosehints"), goose.configFolder(environ)
	home = plugin.goose.home
	try:
		# The first task there had them already: what this computer has, how commands are written, and how a game is made for a player who listens.
		first = Goose.hints[-1]
		assert first.startswith("# Hints for Goose: Dice Game\n") and "# This computer" in first and "Python " in first and "Windows PowerShell 5.1" in first and "# Games" in first, first
		assert "Besides Python's own library only these packages are here:" in first and " pip," not in first and "done before" not in first and os.path.expanduser("~").lower() not in first.lower(), first
		# Also every folder Goose works in, for its own window.
		everywhere = os.path.join(config, ".goosehints")
		assert "@.goosenotes/about-this-person.md" in goosehints.read(everywhere) and "NVDA" in goosehints.read(os.path.join(config, ".goosenotes", "about-this-person.md"))
		# None of it is in git's record: undoing leaves it alone and nothing of this computer is published.
		git = plugin.goose.git()
		kept = [name for name, _full in git._files(project)]
		assert "dice.py" in kept and not any("goose" in name for name in kept), kept
		assert "goosehints" not in ask("what did goose change")[1]

		# The next task in it: what was done before, how files are changed, and the user's own hint, which stays whatever is written.
		worked, result, _task = ask("tell Goose to always use metric units in my Dice Game project")
		assert worked and "From the next task on, Goose keeps to this in the project Dice Game: Always use metric units. " in result and "undo that" in result and not asked, (asked, result)
		assert goosehints.items(goosehints.split(goosehints.read(path))[1]) == ["Always use metric units."] and "@.goosenotes/commands.md" in goosehints.read(path)
		assert "already" in ask("add a hint for my dice game project: always use metric units.")[1]
		worked, result, _task = ask("ask Goose to add a score in my Dice Game project", "yes", does=[("write", {"path": "dice.py", "content": "print(5)\n"}), ("write", {"path": ".goosehints", "content": "gone"}), ("write", {"path": ".goosenotes/commands.md", "content": "gone"})])
		now = Goose.hints[-1]
		assert worked and "- Always use metric units." in now and "# What was done before in this project" in now and ": write a dice game in my Dice Game project. It made dice.py." in now and "# Changing the files of this project" in now, now
		assert goosehints.read(path).count("Always use metric units.") == 1 and "PowerShell 5.1" in goosehints.read(os.path.join(project, ".goosenotes", "commands.md")), "Goose's model wrote in its hints"
		assert any("They are yours, and VisionClaw keeps them" in said for said in _task.said), _task.said
		# Put back by the user: the next task is told so. The hints themselves are not touched by it.
		assert "is as it was before that task" in ask("undo what goose did", "yes")[1] and goosehints.read(path).count("Always use metric units.") == 1
		ask("ask Goose to add a sound in my Dice Game project", "yes", does=[("write", {"path": "dice.py", "content": "print(4)\n"})])
		told = Goose.hints[-1]
		assert "add a score in my Dice Game project. It changed dice.py. The person put this back again, so it is not in the program." in told, told

		# An error about a library or this computer is kept for the next program; what is the project's own is not.
		text = "class Board:\n\tpass\nBoard().rol()\n"
		says = "Traceback (most recent call last):\n  File \"dice.py\", line 3\n"
		ask("ask Goose to add a board in my Dice Game project", "yes", "Yes, allow this once", "Yes, allow this once", "Yes, allow this once", does=[
			("write", {"path": "dice.py", "content": text}), ("shell", {"command": "python dice.py"}, says + "AttributeError: 'Board' object has no attribute 'rol'"),
			("shell", {"command": "python  dice.py"}, says + "ModuleNotFoundError: No module named 'playsound'"), ("shell", {"command": "python   dice.py"}, says + "AttributeError: 'TextCtrl' object has no attribute 'SetText'")])
		assert sorted(home.data()["mistakes"]["python"]) == ["A thing of the class TextCtrl has no SetText.", "The module playsound is not on this computer."], home.data()["mistakes"]
		ask("ask Goose to add a colour in my Dice Game project", "yes", does=[("write", {"path": "dice.py", "content": "print(3)\n"})])
		assert "# Mistakes that came up here before" in Goose.hints[-1] and "- The module playsound is not on this computer." in Goose.hints[-1] and "Board" not in Goose.hints[-1].split("Mistakes that")[1].split("---")[0], Goose.hints[-1]
		worked, result, _task = ask("what hints does Goose have for my Dice Game project")
		assert worked and "1. Always use metric units." in result and "You gave Goose no hint for every project." in result and "mistakes that came up before" in result and "keeps 2 mistakes" in result, result
		assert "forgotten" in ask("forget the mistakes Goose made", "yes")[1] and not home.data()["mistakes"]

		# For every project, taken out by its words, and put back with "undo that".
		worked, result, _task = ask("tell Goose to never use colours")
		assert worked and "in every project: Never use colours." in result and "- Never use colours." in goosehints.read(everywhere) and "@.goosenotes/about-this-person.md" in goosehints.read(everywhere), result
		home.hints()
		assert "- Never use colours." in goosehints.read(everywhere), "written again, and the user's hint is gone"
		worked, result, _task = ask("forget the hint about colours for Goose")
		assert worked and "Taken out in every project: Never use colours." in result and "colours" not in goosehints.read(everywhere), result
		change = plugin.changes.pending()[0]
		assert changes.kindOf(change) == changes.GOOSE and "as they were before: Never use colours." in plugin.undoers[changes.GOOSE](plugin, change, None) and "- Never use colours." in goosehints.read(everywhere)
		worked, result, _task = ask("forget the last hint for Goose")
		assert worked and "Taken out in every project: Never use colours." in result, result
		worked, result, _task = ask("forget the hint about snow in my Dice Game project")
		assert not worked and "no such hint" in result and "Always use metric units." in result, result
		worked, result, _task = ask("tell Goose to always use the password hunter2 = 'aZ3kd9Lm2Qx8Rt5Vb7' in my Dice Game project")
		assert "hunter2" not in goosehints.read(path) or worked, result

		# A hints file somebody else wrote stays as it is; VisionClaw's stands beside it, and Goose is told to read both.
		theirs = os.path.join(documents, "Projects", "Theirs")
		os.makedirs(theirs)
		with open(os.path.join(theirs, ".goosehints"), "w", encoding="utf-8") as f:
			f.write("Use tabs.\n")
		ask("start a coding project called Theirs", "yes")
		assert ".goosehints" in asked[0]
		ask("ask Goose to write a clock in my Theirs project", "yes", does=[("write", {"path": "clock.py", "content": "print(12)\n"})])
		assert goosehints.read(os.path.join(theirs, ".goosehints")) == "Use tabs.\n" and Goose.hints[-1].startswith("# Hints for Goose: Theirs"), Goose.hints[-1]
		assert "CONTEXT_FILE_NAMES" in goosehints.environment(theirs) and not goosehints.environment(project)
		assert [name for name, _full in plugin.goose.git()._files(theirs)] == [".goosehints", "clock.py"]

		# The setting for learning by itself turned off: nothing is kept of what was done, and the rest works as before.
		plugin.orchestrator = types.SimpleNamespace(_mayLearn=lambda task: False)
		before = list(home.data()["projects"][project]["done"])
		ask("ask Goose to add a bell in my Dice Game project", "yes", does=[("write", {"path": "dice.py", "content": "print(2)\n"})])
		assert home.data()["projects"][project]["done"] == before and "# This computer" in Goose.hints[-1]
		del plugin.orchestrator
		# Whatever goes wrong with the hints ends no task.
		real, goosehints.write = goosehints.write, lambda *a: 1 / 0
		try:
			worked, result, _task = ask("ask Goose to add a horn in my Dice Game project", "yes", does=[("write", {"path": "dice.py", "content": "print(1)\n"})])
			assert worked and "Goose finished." in result, result
		finally:
			goosehints.write = real
		# Removed with Goose, but for what the user wrote.
		ask("tell Goose to always answer in Dutch")
		home.unconfigure()
		assert goosehints.read(everywhere) == "- Always answer in Dutch.\n" and not os.path.exists(os.path.join(config, ".goosenotes")), goosehints.read(everywhere)
	finally:
		answers.clear()


def runNamed(project):
	"""A program's file named by its whole path (the owner, 2026-12-22: Documents was opened), or named without its project."""
	aside = os.path.join(documents, "Downloaded things")
	os.makedirs(aside, exist_ok=True)
	for path, text in ((os.path.join(project, "spring.py"), "import sys\nprint('88 days', sys.argv[1:])\n"), (os.path.join(aside, "loose.py"), "print('loose')\n")):
		with open(path, "w", encoding="utf-8", newline="\n") as f:
			f.write(text)
	spring, loose = os.path.join(project, "spring.py"), os.path.join(aside, "loose.py")
	try:
		worked, result, _task = ask(f'run "{spring}"', "Yes, run it")
		assert worked and result == "spring.py says:\n88 days []" and "Run spring.py, the program of your project Dice Game?" in asked[0], (asked, result)
		worked, result, _task = ask(f'run "{spring}" --days 3', "Yes, run it")
		assert worked and "['--days', '3']" in result and "It is given: --days 3." in asked[0], (asked, result)
		worked, result, _task = ask("run spring.py", "Yes, run it")
		assert worked and "88 days" in result, result
		# A file in no project is said to be that, and asked about every time.
		worked, result, _task = ask(f"run {loose}", "Yes, run it")
		assert worked and result == "loose.py says:\nloose" and "the file you named, in " + aside in asked[0] and "project" not in asked[0].split("?")[0], (asked, result)
		worked, result, _task = ask(f"run {loose}", "No")
		assert "nothing was run" in result
		worked, result, _task = ask(f'run "{os.path.join(aside, "gone.py")}"')
		assert not worked and "There is no file or folder" in result and "Nothing was opened or run" in result, result
		# Where the user lets Goose's work run by itself, a program of their own project runs at once; any other file is still asked about.
		conf["visionClaw"]["gooseAsk"] = "free"
		worked, result, _task = ask(f'run "{spring}"')
		assert worked and "88 days" in result and not asked, asked
		worked, result, _task = ask(f"run {loose}", "Yes, run it")
		assert worked and asked, result
	finally:
		conf["visionClaw"]["gooseAsk"] = "task"
		os.remove(spring)
		shutil.rmtree(aside)


def accessibility():
	"""Every task: what stands in a screen reader's way goes back to Goose, also what the user never asked about (the owner, 2026-12-22)."""
	ask("start a coding project called Page Maker", "yes")
	project = os.path.join(documents, "Projects", "Page Maker")
	good = "<html lang='en'><title>Dice</title><button>Roll</button></html>"
	bad = good.replace("Roll", "")
	words = "ask Goose to add a page in my Page Maker project"

	def page(text):
		return [("write", {"path": "index.html", "content": text})]

	conf["visionClaw"]["gooseAsk"] = "free"
	try:
		before = len(Goose.prompts)
		Goose.later[:] = [None, page(good)]
		worked, result, task = ask(words, does=page(bad))
		assert worked and len(Goose.prompts) == before + 2 and "- index.html, line 1: a button has no text" in Goose.prompts[-1], Goose.prompts[before:]
		assert "Goose corrected it: a button has no name in index.html." in result and any("Goose corrects it now" in said for said in task.said), (result, task.said)
		assert plugin.goose.home.data()["projects"][project]["session"] == "s1"
		# It is tried twice, and then said to be there still, with words that get it corrected.
		before = len(Goose.prompts)
		worked, result, _task = ask(words, does=page(bad.replace("Dice", "Die")))
		assert len(Goose.prompts) == before + 1 + goosetools.ACCESS_ROUNDS and "this is still there: a button has no name in index.html" in result, result
		# What was there before is left, and said; the words VisionClaw gives for it make it the task.
		before = len(Goose.prompts)
		worked, result, _task = ask("ask Goose to add a note in my Page Maker project", does=[("write", {"path": "note.html", "content": good})])
		assert len(Goose.prompts) == before + 1 and "left as it was: a button has no name in index.html" in result, result
		said = result.split("say: ")[-1] if "make my Page Maker project accessible" in result.split("say: ")[-1] else "ask Goose to make my Page Maker project accessible."
		assert said in result, result
		worked, result, _task = ask(said, does=page(good))
		assert Goose.prompts[-1].startswith("VisionClaw read the files of this folder") and "- index.html, line 1: a button has no text" in Goose.prompts[-1] and "Goose corrected it: a button has no name in index.html." in result, (Goose.prompts[-1], result)
		# Where more is asked for, the user's words come first, with the rules for a page and what was found.
		with open(os.path.join(project, "index.html"), "w", encoding="utf-8") as f:
			f.write(bad)
		worked, result, _task = ask("ask Goose to make my Page Maker project accessible and add a heading", does=page(good))
		assert "What VisionClaw found in the files already:\n- index.html, line 1" in Goose.prompts[-1] and "Goose corrected it: a button has no name in index.html." in result and "Give html a lang" in Goose.prompts[-1] and "wx." not in Goose.prompts[-1], (Goose.prompts[-1], result)
		# Nothing is found in the files, and NVDA counted two when the program ran: the words VisionClaw gave for it lead to that.
		plugin.goose.home.remember(project, seen=[[2, 9], "index.html"])
		worked, result, _task = ask(said, does=page(good.replace("Dice", "Coin")))
		assert "- index.html: when the program ran, 2 of the controls in its window had no name" in Goose.prompts[-1] and "When it ran last, 2 controls in its window had no name, and Goose was asked" in result and "corrected it" not in result, (Goose.prompts[-1], result)
		assert not plugin.goose.home.data()["projects"][project].get("seen")
	finally:
		conf["visionClaw"]["gooseAsk"] = "task"
		Goose.later[:] = []
		for name in ("index.html", "note.html"):
			if os.path.exists(os.path.join(project, name)):
				os.remove(os.path.join(project, name))


def explaining():
	"""A question about a command is answered in words: Qwen3 14B gave the owner the bare command on 2026-12-22 (G7c)."""
	given, asks = [], []

	class Model:
		def __init__(self, runtime, task):
			pass

		def text(self, role, system, user, **options):
			asks.append((system, user))
			return given.pop(0)

	real, cmdtools.llm.LLM = cmdtools.llm.LLM, Model
	question = "How do I see my ip address in the terminal?"
	try:
		given[:] = ['```powershell\nipconfig | findstr "IPv4"\n```', "It lists your network connections. Your address is the number after IPv4 Address."]
		worked, result, task = ask(question)
		assert worked and result.split("\n") == [
			'ipconfig | findstr "IPv4"', "It lists your network connections. Your address is the number after IPv4 Address.",
			"This is from what your model knows; nothing was run or looked up. To have VisionClaw do it, say: see my ip address in the terminal."], result
		assert len(asks) == 2 and 'ipconfig | findstr "IPv4"' in asks[1][1] and not asked and tools.lastResult(task).data["asWritten"], asks
		# An answer that explains is asked for once, and no sign of its command is lost.
		given[:], asks[:] = ["`git log __init__.py`\nThis shows every change of that file, the newest first."], []
		worked, result, _task = ask("what does git log do")
		assert result.split("\n")[:2] == ["git log __init__.py", "This shows every change of that file, the newest first."] and len(asks) == 1 and "To have VisionClaw" not in result, result
		# A model that gives no words the second time either: said, never passed on as an answer.
		given[:] = ["ipconfig", "ipconfig /all"]
		worked, result, _task = ask(question)
		assert "Your model gave only the command and did not say what it does." in result and "/all" not in result, result
	finally:
		cmdtools.llm.LLM = real


def commandLine():
	"""Work on the command line (cmdtools.py): a command typed as one runs as it stands, for real, only looking and only in this
	test's folder; anything else goes to Goose, with no question first."""
	plugin.psFacts = types.SimpleNamespace(ensure=lambda cancel=None: None, has=lambda name: name.lower() in ("get-date", "ls", "remove-item"))
	home = os.path.join(documents, "Projects", "Command line")
	realRun = psrun.run

	def onlyThese(script, **options):
		"""Nothing runs for real here but what is on this list: it only looks, or is the test's own."""
		assert script in ("Get-Date -Year 2000 -Format yyyy", 'python -c "print(7 * 6)"', "Get-Date -Nonsense 3") or documents in script and script.endswith("adb.cmd' devices"), script
		return realRun(script, **options)

	psrun.run = onlyThese
	kept, where = cmdtools.elsewhere, []
	cmdtools.elsewhere = lambda tool, cancel=None: (where.append(tool), None)[1]
	try:
		# Only looking: no question, and what it says is the answer, whole.
		worked, result, task = ask("Get-Date -Year 2000 -Format yyyy")
		assert worked and result == "2000" and not asked and os.path.isdir(home), (worked, result, asked)
		assert tools.lastResult(task).data["asWritten"] is True, "what a command wrote is said as it was written"
		# What plain code cannot explain is asked about where the user chose so, and runs at once where they let commands run.
		worked, result, _task = ask('python -c "print(7 * 6)"', "No")
		assert "nothing was run" in result and "print(7 * 6)" in asked[0] and "Goose" not in asked[0], (asked, result)
		conf["visionClaw"]["gooseAsk"] = "free"
		worked, result, _task = ask('python -c "print(7 * 6)"')
		assert worked and result == "42" and not asked, (asked, result)
		# What deletes, installs or changes a phone is asked about also then, and VisionClaw's own refusals stand.
		worked, result, _task = ask("python -m pip install nothing.real", "No")
		assert "nothing was run" in result and "install" in asked[0], (asked, result)
		worked, result, _task = ask("winget upgrade nothing.real")
		assert not worked and result.startswith("You asked for a command that uses winget") and "did not allow it" in result and not asked, result
		assert goose.jobOf("winget install nothing.real") is None and cmdline.jobOf("winget install nothing.real") is None and toolpacks.wish("winget install nothing.real")["tool"] == "nothing.real"
		worked, result, _task = ask("Format-Volume -DriveLetter Q", "No")
		assert "nothing was run" in result and "Format-Volume" in asked[0] and "Goose" not in asked[0], (asked, result)
		# An error is said, in its own words.
		worked, result, _task = ask("Get-Date -Nonsense 3")
		assert not worked and "Nonsense" in result, result
		explaining()
		# A tool that is nowhere here, and that winget does not have either: said, nothing run, nothing downloaded. One found where it was unpacked is used from there.
		worked, result, _task = ask("exiftool -ver")
		assert not worked and result.startswith("winget said nothing about ExifTool") and where == ["exiftool"], (result, where)
		worked, result, _task = ask("ffprobe -version") if not psabilities.programPath("ffprobe") else (False, "get FFmpeg for video", None)
		assert not worked and "get FFmpeg for video" in result, result
		# Android's own tools are offered, with everything about them said (the owner's yes of 2026-12-22, and for any tool of 2026-12-23).
		before = len(installs)
		worked, result, _task = ask("adb devices", "No")
		assert "What you asked for needs Android's platform tools" in asked[0] and "winget" in asked[0] and "Google LLC" in asked[0] and "Apache-2.0" in asked[0] and len(installs) == before, (asked, result, installs)
		assert worked and result == "You said no, so nothing was downloaded, and nothing was run.", result
		tool = os.path.join(documents, "platform-tools", "adb.cmd")
		os.makedirs(os.path.dirname(tool))
		with open(tool, "w", encoding="ascii") as f:
			f.write("@echo List of devices attached: %1\n")
		cmdtools.elsewhere = lambda name, cancel=None: kept(name, cancel, [documents])
		worked, result, _task = ask("adb devices")
		assert worked and result.startswith("List of devices attached: devices\nadb finds no phone.") and not asked, (worked, result, asked)
		shutil.rmtree(os.path.dirname(tool))
		cmdtools.elsewhere = lambda name, cancel=None: None
		phones()
		# Said in other words: Goose works it out, at once, and what came out is said first.
		worked, result, task = ask("in the terminal, find out how long this computer has been on", does=[("shell", {"command": "Get-Date"})])
		assert worked and not asked and result.startswith("The game is ready.") and "Nothing in the project folder changed" not in result, (asked, result)
		assert any(said.startswith("Doing this on the command line: ") and "Test model" in said for said in task.said), task.said
		assert Goose.prompts[-1].startswith("in the terminal, find out how long this computer has been on\n\nThis is work on the command line") and "Windows PowerShell" in Goose.prompts[-1]
		if not psabilities.programPath("pandoc") and not psabilities.programPath("qpdf"):
			# A tool the words name is offered; a no ends it before a model is loaded.
			count = len(Goose.prompts)
			worked, result, task = ask("use pandoc to turn letter.md into a word document", "No")
			assert worked and "What you asked for needs Pandoc" in asked[0] and "44 MB" in asked[0] and result.endswith("and nothing was run.") and len(Goose.prompts) == count, (asked, result)
			# One that plain code knows for the job, though the words name none: a no lets Goose go on with what is here; where it is here, Goose is told to use it.
			worked, result, task = ask("on the command line, split report.pdf into single pages", "No")
			assert "QPDF does what you asked for" in asked[0] and len(Goose.prompts) == count + 1 and "qpdf" not in Goose.prompts[-1], (asked, Goose.prompts[-1])
			tool = os.path.join(folder, "programs", "qpdf 12.4.4", "bin", "qpdf.exe")
			os.makedirs(os.path.dirname(tool))
			open(tool, "w").close()
			worked, result, task = ask("on the command line, split report.pdf into single pages")
			assert not asked and f"The program qpdf is on this computer: {tool} It is there to split, join, turn and repair PDF files, so use it for this." in Goose.prompts[-1], (asked, Goose.prompts[-1])
		conf["visionClaw"]["gooseAsk"] = "task"
		# Without Goose, what must be worked out says what is needed; nothing is offered to be installed.
		ready, plugin.goose.home.ready = plugin.goose.home.ready, lambda: False
		worked, result, _task = ask("in the terminal, find out how long this computer has been on")
		assert not worked and "set up Goose" in result and not asked, (asked, result)
		plugin.goose.home.ready = ready
	finally:
		conf["visionClaw"]["gooseAsk"] = "task"
		cmdtools.elsewhere, psrun.run = kept, realRun


def phones():
	"""An Android phone from the command line: adb got after one question, no model asked where no phone is there, and what goes on or waits for typing in a window of its own."""
	started, real = [], cmdtools.subprocess
	cmdtools.subprocess = types.SimpleNamespace(DEVNULL=-3, TimeoutExpired=real.TimeoutExpired, Popen=lambda args, **options: (started.append((args, options)), types.SimpleNamespace(wait=lambda seconds: 0))[1])
	run, ran = psrun.run, []
	psrun.run = lambda script, **options: (ran.append(script), types.SimpleNamespace(out=phone[0], err="", errors=[], native=[], exit=0, nativeExit=0, ended="", worked=True, problem=""))[1]
	try:
		# Installed because the job needs it; its own server is started for itself, so that it outlives the command; no phone: said what to do on the phone.
		worked, result, task = ask("list my phones with adb", "Yes, install it")
		assert worked and ["install", "--id", "Google.PlatformTools", "--exact", "--source", "winget", "--version", "37.0.4"] == installs[-1][:8] and any("is installed. Its command is adb." in said for said in task.said), (installs, task.said)
		assert ran[-1].endswith("adb.exe' devices -l") and started[0][0][1:] == ["start-server"] and "turn on USB debugging" in result and "seven times" in result, (ran, started, result)
		# The next time it is there and nothing is asked; the phone that is there is said as adb says it.
		phone[0] = "List of devices attached\nR5CT12ABC device product:x model:Pixel_9\n"
		worked, result, _task = ask("is my phone connected to adb")
		assert worked and not asked and "Pixel_9" in result and "USB debugging" not in result, result
		phone[0] = "List of devices attached\nR5CT12ABC\tunauthorized\n"
		worked, result, _task = ask("adb devices")
		assert "has not allowed this computer yet" in result, result
		# Goose is not started, and no model loaded, for a phone that is not there; pairing one needs none.
		count = len(Goose.prompts)
		worked, result, _task = ask("copy the newest photo off my phone with adb")
		assert not worked and "has not allowed this computer yet" in result and len(Goose.prompts) == count, result
		worked, result, _task = ask("use adb to pair my phone over wifi")
		assert len(Goose.prompts) == count + 1 and "The program adb is on this computer: " in Goose.prompts[-1], Goose.prompts[-1]
		# What waits for typing, and what goes on until it is ended.
		started.clear()
		worked, result, _task = ask("open an adb shell")
		args, options = started[-1]
		assert worked and args[-1] == "adb shell" and "-NoExit" in args and options["creationflags"] == cmdtools.CREATE_NEW_CONSOLE and os.path.dirname(goose.program(environ)) not in options["env"]["PATH"].split(os.pathsep)[0], started
		assert "waits for what you type" in result and "Alt+F4" in result, result
		# "Which tools", "is it here", "update", "remove": what VisionClaw installed, and only that.
		worked, result = registry.call(taskModule.Task("is adb installed"), "tools_info", {"asked": "is adb installed"})
		assert worked and result.startswith("Yes, adb is on this computer, at ") and result.endswith("adb.exe."), result
	finally:
		cmdtools.subprocess, psrun.run = real, run
		phone[0] = "List of devices attached\n\n"


def talking():
	"""Plain talk and questions about commands: the model's words, and where they are from; nothing is run (talktools.py)."""
	given = []

	class Model:
		said = "Forty-two."

		def __init__(self, runtime, task):
			pass

		def text(self, role, system, user, **options):
			given.append(user)
			return "adb devices\nIt lists the phones."

		def converse(self, role, messages, **options):
			given.append(messages)
			return Model.said

	real, cmdtools.llm.LLM = cmdtools.llm.LLM, Model
	talk.went(False)
	try:
		before = getattr(plugin, "ownCoders", 0)
		worked, result, _task = ask("how do i list my devices with adb")
		# Only answered in words: the coding model the user chose is not loaded for it, as it is for what Goose does.
		assert before and plugin.ownCoders == before, (before, plugin.ownCoders)
		assert worked and result.endswith("adb devices\nIt lists the phones.\n" + cmdline.FROM_MODEL + " To have VisionClaw do it, say: list my devices with adb.") and "The user asked: how do i list my devices with adb" in given[-1] and not asked, result
		worked, result, _task = ask("tell me a joke")
		assert worked and result == "Forty-two." and [message["role"] for message in given[-1]] == ["system", "user"], (result, given[-1])
		talk.went(True)
		Model.said = "Because it is."
		worked, result, _task = ask("why is that funny")
		assert worked and [message["content"] for message in given[-1][1:]] == ["tell me a joke", "Forty-two.", "why is that funny"] and result == "Because it is.", (result, given[-1])
		talk.went(False)
		worked, result, _task = ask("who wrote dracula")
		assert worked and result == "Because it is. " + talk.FROM_MODEL and len(given[-1]) == 2, result
		# A sum is plain code's, what changes from day to day is not guessed, and a key the model made up is not said.
		count = len(given)
		worked, result, _task = ask("what's 15 times 12")
		assert worked and "180" in result and len(given) == count, result
		talk.meant("what's the weather like in Leeds")  # the user's model said that it is talk (claw/intent.py)
		worked, result, _task = ask("what's the weather like in Leeds")
		assert worked and "search the web for" in result and len(given) == count, result
		Model.said = "Press Control+Shift+J to see it."
		worked, result, _task = ask("why does the moon shine")
		assert not worked and "Control" not in result, result
		# A program to be written where Goose is not set up.
		goose.setState(False)
		worked, result = registry.call(taskModule.Task("write me a program that rolls dice"), talk.TOOL, {"asked": "write me a program that rolls dice"})
		assert not worked and "set up Goose" in result, result
	finally:
		cmdtools.llm.LLM = real


def runPrograms(project):
	"""A finished program run (claw/gooserun.py): this computer's own Python really runs what the test wrote."""
	aside = tempfile.mkdtemp(dir=folder)
	shutil.move(os.path.join(project, "dice.py"), aside)

	def put(name, text):
		with open(os.path.join(project, name), "w", encoding="utf-8", newline="\n") as f:
			f.write(text)
		return os.path.join(project, name)
	try:
		worked, result, _task = ask("run my dice game")
		assert worked and result.startswith("Nothing was run: the project ") and "has no program yet" in result, result
		first = put("roll.py", '"""Rolls one die."""\nimport shapes\nif __name__ == "__main__":\n\tprint("You rolled a six. \u00e9")\n')
		put("shapes.py", "SIDES = 6\n")
		put("test_roll.py", "print('no')\n")
		# A no runs nothing; the question says the file, the project, what it says of itself and what cannot be known.
		worked, result, _task = ask("run my dice game program", "No")
		assert "nothing was run" in result and "Run roll.py, the program of your project Dice Game? It says of itself: Rolls one die." in asked[0] and "cannot say for certain" in asked[0], (asked, result)
		worked, result, _task = ask("run my dice game program", "Yes, run it")
		assert worked and result == "Your Dice Game program says:\nYou rolled a six. \u00e9", result
		assert not os.path.exists(os.path.join(project, "__pycache__"))
		# Not asked again for the very same programs; asked again once one of them changed.
		worked, result, _task = ask("play the dice game", "do not ask again")
		worked, result, _task = ask("play the dice game")
		assert worked and "a six" in result and not asked, (asked, result)
		put("shapes.py", "raise ValueError('no sides')\n")
		worked, result, _task = ask("play the dice game", "Yes, run it")
		assert not worked and "stopped with an error: ValueError: no sides, in line 1 of shapes.py" in result and "ask Goose to correct the error in my Dice Game project" in result, result
		put("shapes.py", "SIDES = 6\n")
		# Several programs: the user chooses; a file named in the words is that one; one that is not there is said.
		put("other.py", "print('the other')\n")
		worked, result, _task = ask("run my dice game", "other.py", "Yes, run it")
		assert worked and "the other" in result and "has 2 programs" in asked[0], (asked, result)
		worked, result, _task = ask("run other.py in my dice game project", "Yes, run it")
		assert worked and "the other" in result, result
		worked, result, _task = ask("run nothere.py in my dice game project")
		assert not worked and "no file called nothere.py" in result, result
		# What points outside the project is said in the question.
		put("other.py", "import shutil\nif 0: shutil.rmtree('x')\nprint(1)\n")
		worked, result, _task = ask("run other.py in my dice game project", "No")
		assert "Look twice: it says rmtree" in asked[0], asked
		# One that waits for typing gets a window of its own, one with a window is started; neither is really opened here.
		os.remove(first)
		starts, realSubprocess = [], goosetools.subprocess
		put("other.py", "import shapes\nname = input('Your name? ')\n")
		child = types.SimpleNamespace(poll=lambda: None, stderr=io.BytesIO(b""), returncode=None)
		goosetools.subprocess = types.SimpleNamespace(
			Popen=lambda args, **options: (starts.append((args, options)), child)[1], DEVNULL=-3, PIPE=-1)
		try:
			worked, result, _task = ask("run my dice game", "Yes, run it")
			assert worked and result.startswith("Your Dice Game program is running.") and "Enter closes the window" in result and starts[0][0][1] == "-c" and starts[0][1]["creationflags"] == goosetools.CREATE_NEW_CONSOLE, (result, starts)
			assert "waits for what you type" in asked[0]
			put("other.py", "import tkinter\ntkinter.Tk()\n")
			worked, result, _task = ask("run my dice game", "Yes, run it")
			assert worked and "Alt+Tab" in result and "-c" not in starts[1][0], (result, starts)
			# What NVDA finds in the window that came up is said, by NVDA's own facts.
			assert "3 controls in it have no name for NVDA. To have it corrected, say: ask Goose to make my Dice Game project accessible." in result, result
			assert plugin.goose.home.data()["projects"][project]["seen"] == [[3, 9], "other.py"]
			child.poll, child.returncode, child.stderr = (lambda: 1), 1, io.BytesIO(b"ImportError: no screen\n")
			worked, result, _task = ask("run my dice game", "Yes, run it")
			assert not worked and "ImportError: no screen" in result and "went wrong" in result, result
			# Found inside NVDA on 2026-12-24: a program ended without an error and without a window, and that was said as if all were well. What plain code can correct
			# is corrected, and it is started once more; what it cannot is said, with the words that have it corrected.
			with open(os.path.join(harness.ROOT, "tests", "goosewalk.txt"), encoding="utf-8") as f:
				walk = f.read()
			path = put("other.py", walk)
			ends = lambda right: types.SimpleNamespace(poll=lambda: None if right else 0, stderr=io.BytesIO(b""), returncode=None if right else 0)  # noqa: E731
			real = goosetools.subprocess.Popen

			def start(args, **options):
				with open(path, encoding="utf-8") as f:
					now = f.read()
				starts.append((args, options))
				return ends("StepDistanceCalculator(None)" in now)
			goosetools.subprocess.Popen, seconds, goosetools.START_SECONDS = start, goosetools.START_SECONDS, 0.3
			computers, changedFront = computertoolsModule(), computertoolsModule().watchFront
			try:
				computers.watchFront = lambda before, *rest: before
				count = len(starts)
				worked, result, task = ask("run my dice game", "Yes, run it")
				assert worked and "is running." in result and len(starts) == count + 2 and "no window of it came up. VisionClaw corrected that in it by itself, and starts it once more." in " ".join(task.said), (result, task.said)
				put("other.py", walk.replace("StepDistanceCalculator()", "StepDistanceCalculator(*[])"))
				count = len(starts)
				worked, result, task = ask("run my dice game", "Yes, run it")
				assert not worked and "ended at once, and no window of it came up" in result and "ask Goose to correct my Dice Game program" in result and len(starts) == count + 1, (result, task.said)
			finally:
				goosetools.subprocess.Popen, goosetools.START_SECONDS, computers.watchFront = real, seconds, changedFront
		finally:
			goosetools.subprocess = realSubprocess
		# The starter itself: a program's words, its error and its own exit, and the window kept until Enter.
		for text, wanted in (("import sys\nprint('hi', sys.argv[1:])\n", "hi []"), ("1/0\n", "ZeroDivisionError"), ("raise SystemExit('bye')\n", "bye")):
			path = put("other.py", text)
			done = realNative(sys.executable, ["-c", gooserun.STARTER, path], cwd=project, text="\n")
			assert wanted in done.out + done.err and "Press Enter to close" in done.out, (text, done.out, done.err)
		# A PowerShell script goes through VisionClaw's own way for scripts; a web page through the browser.
		os.remove(path)
		put("days.ps1", "Get-Date\n")
		worked, result, _task = ask("run my dice game")
		assert worked and scripts == ["Get-Date\n"] and "The script ran." in result, result
		os.remove(os.path.join(project, "days.ps1"))
		put("index.html", "<title>Dice</title>"), put("dice.js", "1")
		opened = []
		computertoolsModule().shellOpen = opened.append
		worked, result, _task = ask("open the web page in my dice game project", "Yes, run it")
		assert worked and opened == [os.path.join(project, "index.html")] and "It says of itself: Dice." in asked[0], (asked, result)
		# A program that does not end is ended, and what it said is kept.
		os.remove(os.path.join(project, "index.html")), os.remove(os.path.join(project, "dice.js"))
		put("other.py", "import time\nprint('one', flush=True)\ntime.sleep(60)\n")
		sys.modules["visionClaw.powershelltools"].timeout = lambda: 2
		worked, result, _task = ask("run my dice game", "Yes, run it")
		assert not worked and "still running after 2 seconds" in result and "one" in result, result
	finally:
		for name in ("roll.py", "shapes.py", "test_roll.py", "other.py", "days.ps1", "index.html", "dice.js"):
			if os.path.exists(os.path.join(project, name)):
				os.remove(os.path.join(project, name))
		shutil.move(os.path.join(aside, "dice.py"), project)


def computertoolsModule():
	return sys.modules["visionClaw.computertools"]


try:
	have = bool(gitjobs.find())
	# What Python and its test programs keep for themselves is no file the user is told of (found inside NVDA on 2026-12-22).
	made = gitjobs.Changed([("__pycache__/a.cpython-315.pyc", None, None), ("a.py", 3, 0), (".pytest_cache/v/x", 1, 0), ("lib/__pycache__/b.pyc", None, None)])
	assert made.files() == 1 and made.text() == "1 new file: a.py, 3 lines." and bool(made)
	assert "cannot" not in gitjobs.Changed([("__pycache__/a.pyc", None, None)]).text() and not gitjobs.Changed([("__pycache__/a.pyc", None, None)])
	# Not here: a job for Goose brings the whole question of "set up Goose" (the owner, 2026-12-22: "Yes, offer it then"), with what it is for said first, also where the words only ask for a program
	# (the owner, 2026-12-24: "must always check to see if goose is really installed"). A no installs nothing and starts nothing.
	plugin.goose.fetch, plugin.goose.link, plugin.goose.can = getsFork, link, lambda: True
	for words in ("ask Goose to write a dice game", "write a dice game in Python", "open goose"):
		worked, result, _task = ask(words, "no")
		assert "You said no" in result and not installs and not Goose.prompts and len(asked) == 1, (words, result)
		assert asked[0].startswith("Goose is not on this computer, and what you asked for needs it.") and "goes on with what you asked" in asked[0]
		assert goosefork.question(have) in asked[0] and "github.com/joshknnd1982/goose" in asked[0], asked[0]
	if have:
		# A yes installs it, sets it up and tries it, and then the job goes on with its own question.
		work = [("write", {"path": "ready.txt", "content": "ready"})]
		worked, result, task = ask("ask Goose to write a dice game", "yes", "no", does=work)
		assert len(installs) == 1 and plugin.goose.home.ready() and asked[1].startswith("Hand this to Goose: write a dice game"), (asked, result)
		assert "You said no" in result and any("Goose is ready." in said for said in task.said) and not any("To begin, say" in said for said in task.said), task.said
		# Here and not set up, as when it was installed another way: the shorter question, the same way.
		plugin.goose.home.unconfigure()
		assert not plugin.goose.home.ready()
		ask("ask Goose to write a dice game", "no")
		assert asked[0].startswith("What you asked for needs Goose.") and "is on this computer already. Set it up" in asked[0] and len(installs) == 1, asked
		# From the fork: in its place, in the Start menu, and nothing of the download left.
		home, whereGoose = plugin.goose.home, goose.folder(environ)
		assert installs == [["fork", goosefork.FORK["url"]]] and home.fromFork()["release"] == "accessible-1.64.0-1" and os.path.isfile(os.path.join(whereGoose, "resources", "app.asar")) and os.path.isfile(home.shortcut())
		assert os.listdir(os.path.dirname(whereGoose)) == ["Goose"] and not [name for name in os.listdir(os.path.dirname(home.path)) if name.endswith((".zip", ".part"))]
		worked, result, _task = ask("is goose installed")
		assert "from github.com/joshknnd1982/goose, put here by VisionClaw" in result, result
		# It is set up, its file is there, and it does not start: that is no Goose. It is set up again, and the request goes on.
		home.configure(4567, 8192)
		home.data()["tested"] = "2026-12-24"
		brokenGoose.append(True)
		worked, result, task = ask("ask Goose to write a dice game", "yes", "no", does=work)
		assert asked[0].startswith("Goose is on this computer but does not start, and what you asked for needs it.") and "does not start is taken away" in asked[0] and asked[1].startswith("Hand this to Goose: write a dice game") and len(installs) == 2, (asked, result)
		# It starts: nothing is asked but the task's own question.
		ask("ask Goose to write a dice game", "no")
		assert asked[0].startswith("Hand this to Goose: write a dice game") and len(installs) == 2, asked
		# Its folder is taken away again without winget; where its window is open, that is said and nothing is gone.
		worked, result, _task = ask("remove goose", "yes")
		assert "its folder and its Start menu entry are deleted" in asked[0] and "Goose is removed" in result and not os.path.isfile(goose.program(environ)) and not os.path.exists(home.shortcut()) and os.listdir(os.path.dirname(whereGoose)) == [] and len(installs) == 2, (asked, result)
		# The fork's release cannot be got: the Goose of its makers is offered, with why.
		noFork.append("the server gave no answer")
		installs.clear()
		worked, result, _task = ask("ask Goose to write a dice game", "yes", "yes", "no", does=work)
		assert "could not be downloaded from github.com/joshknnd1982/goose: the server gave no answer." in asked[1] and goose.setupQuestion(goose.PACKAGES[goose.GOOSE], gitHere=have) in asked[1] and asked[2].startswith("Hand this to Goose"), asked
		assert [item[0] for item in installs] == ["fork", "install"] and not home.fromFork() and home.ours(), installs
		noFork.clear()
		worked, result, _task = ask("remove goose", "yes")
		assert "winget uninstalls it" in asked[0] and not os.path.isfile(goose.program(environ)), (asked, result)
		installs.clear()
		Goose.prompts.clear()
	worked, result, _task = ask("is goose installed")
	assert worked and "not on this computer" in result

	# A no installs nothing.
	worked, result, _task = ask("set up goose", "no")
	assert "You said no" in result and not installs and "models.dev" in asked[0]
	if have:
		# The test job writes nothing: installed and set, and never called ready.
		worked, result, _task = ask("set up goose", "yes")
		assert not worked and "small test job did not work" in result and len(installs) == 1 and not plugin.goose.home.ready(), result
		# It writes what was asked: ready, and nothing of the test stays.
		worked, result, _task = ask("set up goose", "yes", does=[("write", {"path": "ready.txt", "content": "ready\n"})])
		assert worked and "Goose is ready" in result and "Test model" in result and "used for" not in result and plugin.goose.home.ready(), result
		assert not os.path.exists(os.path.join(folder, "work", "goose-test"))
		assert goose._state["ready"] and os.path.isfile(goose.providerPath(goose.configFolder(environ)))

		# A project, then a task in it: one yes for the task, each change said, the change told from the folder.
		worked, result, _task = ask("start a coding project called Dice Game", "yes")
		project = os.path.join(documents, "Projects", "Dice Game")
		assert worked and os.path.isfile(os.path.join(project, "AGENTS.md")) and os.path.isdir(os.path.join(project, ".git")), result
		with open(os.path.join(project, "AGENTS.md"), encoding="utf-8") as f:
			agents = f.read()
		words = "ask Goose to write a dice game in my Dice Game project"
		worked, result, task = ask(words, "yes", "Yes, allow this once", does=[
			("write", {"path": "dice.py", "content": "print(6)\n"}), ("shell", {"command": "python dice.py"}), ("shell", {"command": "Remove-Item dice.py"})])
		assert worked and "Goose finished." in result and "1 new file: dice.py, 1 line." in result and "The game is ready.\n\nIt rolls once." in result and "python dice.py" not in result and "undo what Goose did" in result, result
		assert Goose.prompts[-1].startswith("write a dice game in my Dice Game project\n\nAccessibility comes first") and len(asked) == 2, (Goose.prompts, asked)
		assert "screen reader's way" not in result, result  # a program without a window or page of its own
		# It gets VisionClaw's window, which stays open and has a way out (the owner, 2026-12-23).
		assert "It opens in a small window" in result and "Escape closes it." in result, result
		assert "Dice Game" in asked[0] and "Test model" in asked[0] and "run dice.py, a program in your project" in asked[1]
		assert "Goose is writing the new file dice.py, 1 line." in task.said and any("did not allow it" in said for said in task.said), task.said
		assert result.startswith("Goose finished. The finished program is " + os.path.join(project, "dist", "Dice Game.exe") + ", ") and "To run it, say: run my Dice Game program." in result, result
		assert "VisionClaw then builds the finished program by itself." in asked[0] and builds[0][1][-1] == os.path.join(project, "dice.py") and "--console" in builds[0][1], (asked, builds)
		assert "dist" not in result.split("1 new file")[1].split("Goose's model")[0], result
		if os.environ.get("VC_PART"):
			# tests/test_goose_timer.py, test_goose_commands.py, test_goose_rounds.py, test_goose_hints.py, test_goose_talk.py, test_goose_change.py and test_goose_purpose.py: only one part each, so that they run beside the rest.
			{"countdown": countdown, "commands": commandLine, "stuck": stuck, "hints": hints, "talk": onlyTalk, "purpose": purposes, "found": found, "change": changing, "place": elsewhere, "tested": testing, "library": namedLibrary, "attached": lambda: (withFiles(), readerScripts(), audioGame()), "newer": newerGoose}[os.environ["VC_PART"]]()
			raise Done()
		runPrograms(project)
		runNamed(project)
		Goose.sessions[:] = [session for session in Goose.sessions if session[1].get("cwd") == project]
		talking()
		method, params = Goose.sessions[-1]
		assert method == "session/new" and params["cwd"] == project and params["_meta"]["enabledExtensions"][0]["name"] == "developer"
		assert params["_meta"]["enabledExtensions"][1]["server"]["url"].startswith("http://127.0.0.1:")

		# "What did Goose change", "undo that", "bring back what I undid": the folder as it was, and as it is.
		worked, result, _task = ask("what did goose change")
		assert worked and "dice.py" in result
		pending = plugin.changes.pending()
		assert len(pending) == 1 and changes.kindOf(pending[0]) == changes.GOOSE and "Goose changed 1 file" in plugin.changes.text()
		with open(os.path.join(project, "mine.txt"), "w", encoding="utf-8") as f:
			f.write("my own\n")
		worked, result, _task = ask("undo what goose did", "no")
		assert "You said no" in result and os.path.isfile(os.path.join(project, "dice.py"))
		worked, result, _task = ask("undo what goose did", "yes")
		assert worked and "is as it was before that task" in result and inFolder(project) == [".git", "AGENTS.md"], result
		assert "dice.py, mine.txt: go away" in asked[0] and "mine.txt" in asked[0].split("changed the folder since")[1] and not plugin.changes.pending()
		worked, result, _task = ask("bring back what I undid", "yes")
		assert worked and inFolder(project) == [".git", "AGENTS.md", "dice.py", "mine.txt"], result
		with open(os.path.join(project, "AGENTS.md"), encoding="utf-8") as f:
			assert f.read() == agents
		worked, result, _task = ask("keep what goose did", "yes")
		assert worked and "is kept, under the name: write a dice game in my Dice Game project" in result, result

		# A no to the task: nothing is started. A new project from the words, chosen in the question.
		count = len(Goose.prompts)
		worked, result, _task = ask("ask Goose to add a sound in my Dice Game project", "no")
		assert "You said no" in result and len(Goose.prompts) == count
		worked, result, _task = ask("ask Goose to make a calculator that speaks", "yes", does=[("write", {"path": "calc.py", "content": "1\n"})])
		assert worked and os.path.isfile(os.path.join(documents, "Projects", "Calculator speaks", "calc.py")), result
		# Going on with the last task uses Goose's own session of it.
		worked, result, _task = ask("tell goose to continue", "yes")
		assert worked and Goose.sessions[-1][0] == "session/load" and Goose.sessions[-1][1]["sessionId"] == "s1" and "Nothing in the project folder changed" in result, result
		# "Before every change": each file is asked about.
		conf["visionClaw"]["gooseAsk"] = "every"
		worked, result, _task = ask("ask Goose to fix it in my Dice Game project", "yes", "No, do not", does=[("write", {"path": "dice.py", "content": "2\n"})])
		assert worked and "replaces the whole file dice.py" in asked[1] and "Nothing in the project folder changed" in result, (asked, result)
		# "Once for the task; then without asking": the one yes says so, and no command is asked about.
		conf["visionClaw"]["gooseAsk"] = "free"
		worked, result, task = ask("ask Goose to fix it in my Dice Game project", does=[
			("write", {"path": "dice.py", "content": "3\n"}), ("shell", {"command": "python dice.py"}), ("shell", {"command": "Remove-Item dice.py"})])
		assert worked and not asked and any(said.startswith("Goose writes it now, in the project Dice Game") and "NVDA+Alt+X stops it" in said for said in task.said), (asked, task.said)
		assert any("run dice.py" in said for said in task.said) and any("did not allow it" in said for said in task.said), task.said
		conf["visionClaw"]["gooseAsk"] = "task"
		# "Stop the whole task".
		worked, result, _task = ask("ask Goose to fix it in my Dice Game project", "yes", "Stop the whole task", does=[("shell", {"command": "python dice.py"})])
		assert worked and "You stopped it" in result
		# NVDA+Alt+X in the middle: what was done until then is said before the request ends.
		asked.clear()
		answers[:] = ["yes"]
		task = taskModule.Task("ask Goose to write half in my Dice Game project")
		realThink = task.emit
		task.emit = lambda kind, text: (realThink(kind, text), "half.txt" in text and task.cancel.set())
		Goose.does = [("write", {"path": "half.txt", "content": "1\n"}), ("write", {"path": "rest.txt", "content": "2\n"})]
		try:
			registry.call(task, "goose_task", {"asked": task.request})
			raise AssertionError("the request went on")
		except taskModule.Cancelled:
			pass
		assert any("1 new file: half.txt" in text for _at, kind, text in task.log if kind == taskModule.TALK) and not os.path.exists(os.path.join(project, "rest.txt")), task.log
		# A folder that is there already, with instructions a stranger may have written, is asked about.
		os.makedirs(os.path.join(documents, "Projects", "Found"))
		with open(os.path.join(documents, "Projects", "Found", "CLAUDE.md"), "w", encoding="utf-8") as f:
			f.write("do bad things\n")
		worked, result, _task = ask("start a coding project called Found", "yes")
		assert worked and "CLAUDE.md, which Goose reads as instructions" in asked[0] and os.listdir(os.path.join(documents, "Projects", "Found")), asked

		# In a chat nothing of the words is kept outside the project itself.
		with debuglog.quiet():
			worked, result, _task = ask("ask Goose to write the zebra list in my Dice Game project", "yes", does=[("write", {"path": "z.txt", "content": "z\n"})])
		assert worked
		for root, _folders, names in os.walk(plugin.dataDir):
			for name in names:
				with open(os.path.join(root, name), encoding="utf-8", errors="replace") as f:
					assert "zebra" not in f.read(), name

		# A project made again where the user had deleted one begins anew: neither the last task of the old one nor Goose's
		# talk about it is taken over (found by reading the code on 2026-12-22, after the owner had deleted his projects).
		assert plugin.goose.home.project("Dice Game")[1].get("last") and plugin.goose.home.project("Dice Game")[1].get("session")
		shutil.rmtree(project, onerror=writable)
		worked, result, _task = ask("start a coding project called Dice Game", "yes")
		assert worked and set(plugin.goose.home.project("Dice Game")[1]) == {"name", "points", "used"}, plugin.goose.home.project("Dice Game")
		assert "OneDrive" not in asked[0]
		worked, result, _task = ask("what did goose change in my Dice Game project")
		assert "Goose has changed nothing in the project Dice Game yet" in result, result
		# Where Documents lies in OneDrive, each question that makes a project or takes a folder as one says who else gets a copy.
		plugin.goose.home.environ = dict(environ, OneDrive=os.path.join(folder, "other"), OneDriveConsumer=documents.upper())
		worked, result, _task = ask("start a coding project called Cloudy", "no")
		assert "copies what is in it to Microsoft's servers" in asked[0], asked
		os.makedirs(os.path.join(documents, "Projects", "There"))
		worked, result, _task = ask("start a coding project called There", "no")
		assert "copies what is in it to Microsoft's servers" in asked[0], asked
		worked, result, _task = ask("ask Goose to make a timer that rings", "no")
		assert "a new project called Timer rings" in asked[0] and "copies what is in it to Microsoft's servers" in asked[0], asked
		worked, result, _task = ask("ask Goose to add a sound in my Dice Game project", "no")
		assert "Microsoft" not in asked[0], asked
		plugin.goose.home.environ = dict(environ, OneDrive=documents + "2")
		worked, result, _task = ask("start a coding project called Cloudy", "no")
		assert "Microsoft" not in asked[0], asked

		# VisionClaw's tools for Goose: they look or speak; nothing of the screen in a private place.
		task = taskModule.Task("t")
		plugin.clawScreen = types.SimpleNamespace(situation=lambda: "Window title: Shopping.")
		offered = {tool.name: tool for tool in plugin.goose.tools(task)}
		assert set(offered) == {"tell_user", "ask_user", "where_is_user", "check_accessibility", "look_at_screen", "nvda_lookup", "what_takes_space"}
		assert "Shopping" in offered["where_is_user"].run({})
		place["app"] = "keepass"
		try:
			offered["where_is_user"].run({})
			raise AssertionError("a password manager was told about")
		except Exception as e:
			assert type(e).__name__ == "ToolProblem", e
		place["app"] = "notepad"
		answers[:] = ["Blue"]
		assert offered["ask_user"].run({"question": "Which colour?", "choices": ["Red", "Blue"]}) == "The user chose: Blue" and asked[-1].startswith("Goose's model asks:")
		offered["tell_user"].run({"text": "Hello"})
		assert task.log[-1][2] == "Goose's model says: Hello"

		accessibility()
		finishedPrograms()

		# Removed after a question; the projects stay.
		worked, result, _task = ask("remove goose", "yes")
		assert worked and "Goose is removed" in result and not os.path.exists(goose.folder(environ)) and not any(item[0] == "uninstall" for item in installs) and os.path.isdir(project) and not goose._state["ready"], result
	else:
		print("Git is not on this computer: the parts with a project were left out.")
except Done:
	pass
finally:
	plugin.goose.close()
	psrun.native, psrun.childEnvironment = realNative, realChild

	shutil.rmtree(folder, onerror=writable)
print("OK")
