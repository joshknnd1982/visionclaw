# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Goose as the user meets it (goosetools.py, goosebridge.py), from the tool to the answer, with stand-ins for NVDA, winget,
the model, GitHub's program and Goose itself (the scripted one of tests/test_goose.py's protocol, which really writes its
files into a folder of the test's own). Git is the real one, only in that folder; without Git on the computer those parts
are left out and that is said. Nothing is installed, no window opens, nothing goes online."""
import contextlib
import io
import os
import shutil
import sys
import tempfile
import threading
import types

import harness
from visionClaw import psrun
from visionClaw.claw import changes, debuglog, gitjobs, goose, goosehome, gooserun, pscheck, psflow, tools
from visionClaw.claw import task as taskModule

folder = os.path.realpath(tempfile.mkdtemp(prefix="visionclaw-test-goosetools-"))
documents = os.path.join(folder, "Documents")
os.makedirs(documents)
conf = {"visionClaw": {"gooseShell": "powershell", "gooseAsk": "task", "gooseOffer": "ask", "reasoning": "auto"}}


def stand(name, **what):
	"""A module of the add-on's NVDA side, stood in for."""
	module = types.ModuleType(name)
	module.__dict__.update(what)
	sys.modules[name] = module
	if name.startswith("visionClaw."):
		setattr(sys.modules["visionClaw"], name.split(".", 1)[1], module)
	return module


saidNo = type("UserSaidNo", (Exception,), {})
stand("config", conf=conf)
stand("visionClaw.asktools", programNow=lambda: {"app": "notepad"})
stand("visionClaw.learnedtools", placeNow=lambda plugin: place)
stand("visionClaw.nvdatools", onMain=lambda fn, *args: fn(*args))
stand("visionClaw.computertools", userFolders=lambda: {"documents": documents}, frontNow=lambda: (1, "NVDA"),
	insideOwn=lambda path, folders: os.path.normcase(path).startswith(os.path.normcase(documents) + os.sep), watchFront=lambda before, onMain, cancel: (2, "Goose"))
stand("visionClaw.powershelltools", mode=lambda: psflow.EVERY, timeout=lambda: 30,
	flowFor=lambda plugin, agree: types.SimpleNamespace(attempt=lambda task, script, words: (scripts.append(script), types.SimpleNamespace(worked=True, text="The script ran."))[1]), whereNow=lambda plugin: pscheck.Where(cwd=documents, home=folder, own=[documents], env=psrun.childEnvironment()))
stand("visionClaw.tooltools", toolsFor=lambda plugin: types.SimpleNamespace(winget=lambda: "winget.exe"))
place = {"app": "notepad"}
scripts = []

from visionClaw import goosebridge, goosetools  # noqa: E402
from visionClaw.claw import acp  # noqa: E402

environ = {"LOCALAPPDATA": os.path.join(folder, "local"), "APPDATA": os.path.join(folder, "roaming")}
asked, answers, installs = [], [], []


class Plugin:
	dataDir = os.path.join(folder, "data")
	addonDir = os.path.join(folder, "addon")

	def __init__(self):
		self.undoers, self.changes = {}, changes.ChangeLog(os.path.join(folder, "data", "changes.json"))
		self.psKeep = types.SimpleNamespace(workFolder=lambda: os.path.join(folder, "work"))
		self.runtime = types.SimpleNamespace(
			entry=lambda role: {"id": "m", "name": "Test model, used for coding", "small": False, "quant": "Q4_K_M"}, hasModel=lambda role: True, contextCeiling=lambda role: 16384,
			readingRate=lambda role: None, serving=self._serving)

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

	does, prompts, sessions = [], [], []

	def __init__(self, cwd):
		self.cwd = cwd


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
			for number, (tool, given) in enumerate(Goose.does):
				call = {"toolCallId": str(number), "title": tool, "rawInput": given, "_meta": {"goose": {"toolCall": {"toolName": tool}}}}
				onUpdate(session, dict(call, sessionUpdate="tool_call"))
				answer = onRequest("session/request_permission", {"toolCall": call, "options": [
					{"optionId": "once", "kind": "allow_once"}, {"optionId": "no", "kind": "reject_once"}]})
				if answer["outcome"].get("optionId") == "once" and tool == "write":
					with open(os.path.join(made.cwd, given["path"]), "w", encoding="utf-8", newline="\n") as f:
						f.write(given["content"])
				if answer["outcome"].get("outcome") == "cancelled":
					return "cancelled"
			onUpdate(session, {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": "The game is ready. Run it with:\n\npython dice.py\n\nIt rolls once."}})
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


def native(path, arguments, cancel=None, timeout=None, **options):
	"""psrun.native: git really runs, in the test's folder; winget and Goose are stood in for."""
	program = goose.program(environ)
	if path == "winget.exe":
		installs.append(list(arguments))
		if arguments[0] == "install":
			os.makedirs(os.path.dirname(program), exist_ok=True)
			open(program, "w").close()
		else:
			shutil.rmtree(goose.folder(environ))
		return types.SimpleNamespace(out="", err="", exit=0, ended="")
	if path == program:
		return types.SimpleNamespace(out="1.64.0", err="", exit=0, ended="")
	if options.get("cwd") is None and list(arguments) == ["--version"] or os.path.basename(path).lower() == "python.exe":
		# A program of a project really runs, in the test's folder only.
		assert list(arguments) == ["--version"] or os.path.realpath(options["cwd"]).startswith(folder), (path, options)
		return realNative(path, arguments, cancel=cancel, timeout=timeout, **options)
	assert os.path.basename(path).lower() == "git.exe" and (
		os.path.realpath(options["cwd"]).startswith(folder) or "visionclaw-restore-" in options["cwd"]), (path, options.get("cwd"))
	return realNative(path, arguments, cancel=cancel, timeout=timeout, **options)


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


def ask(words, *said, does=()):
	"""One request: the job its words mean, run; the answers to the questions in order."""
	asked.clear()
	plugin.goose.refresh()
	answers[:] = said
	Goose.does = list(does)
	task = taskModule.Task(words)
	job = goose.jobOf(words)
	assert job, words
	worked, result = registry.call(task, job, {"asked": words})
	assert not answers, (words, "not asked for", answers, result)
	task.said = [text for _at, kind, text in task.log if kind == taskModule.TALK]
	return worked, result, task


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
		assert not worked and "has no program yet" in result, result
		first = put("roll.py", '"""Rolls one die."""\nimport shapes\nif __name__ == "__main__":\n\tprint("You rolled a six. \u00e9")\n')
		put("shapes.py", "SIDES = 6\n")
		put("test_roll.py", "print('no')\n")
		# A no runs nothing; the question says the file, the project, what it says of itself and what cannot be known.
		worked, result, _task = ask("run my dice game program", "No")
		assert "nothing was run" in result and "Run roll.py, the program of your project Dice Game? It says of itself: Rolls one die." in asked[0] and "cannot say for certain" in asked[0], (asked, result)
		worked, result, _task = ask("run my dice game program", "Yes, run it")
		assert worked and result == "roll.py says:\nYou rolled a six. \u00e9", result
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
			assert worked and "other.py is running." in result and "Enter closes the window" in result and starts[0][0][1] == "-c" and starts[0][1]["creationflags"] == goosetools.CREATE_NEW_CONSOLE, (result, starts)
			assert "waits for what you type" in asked[0]
			put("other.py", "import tkinter\ntkinter.Tk()\n")
			worked, result, _task = ask("run my dice game", "Yes, run it")
			assert worked and "Alt+Tab" in result and "-c" not in starts[1][0], (result, starts)
			child.poll, child.returncode, child.stderr = (lambda: 1), 1, io.BytesIO(b"ImportError: no screen\n")
			worked, result, _task = ask("run my dice game", "Yes, run it")
			assert not worked and "ImportError: no screen" in result and "went wrong" in result, result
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
	# Not here: a job for Goose brings the whole question of "set up Goose" (the owner, 2026-12-22: "Yes, offer it then"), with
	# what it is for said first. A no installs nothing and starts nothing.
	for words in ("ask Goose to write a dice game", "open goose"):
		worked, result, _task = ask(words, "no")
		assert "You said no" in result and not installs and not Goose.prompts and len(asked) == 1, (words, result)
		assert asked[0].startswith("Goose is not on this computer, and what you asked for needs it.") and "goes on with what you asked" in asked[0]
		assert goose.setupQuestion(goose.PACKAGES[goose.GOOSE], gitHere=have) in asked[0], asked[0]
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
		worked, result, _task = ask("remove goose", "yes")
		assert not os.path.isfile(goose.program(environ)), result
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
		assert worked and "Goose finished." in result and "1 new file: dice.py, 1 line." in result and "The game is ready. Run it with:\n\npython dice.py.\n\nIt rolls once." in result and "undo what Goose did" in result, result
		assert Goose.prompts[-1] == "write a dice game in my Dice Game project" and len(asked) == 2, (Goose.prompts, asked)
		assert "Dice Game" in asked[0] and "Test model" in asked[0] and "run dice.py, a program in your project" in asked[1]
		assert "Goose is writing the new file dice.py, 1 line." in task.said and any("did not allow it" in said for said in task.said), task.said
		assert "To run the program, say: run my Dice Game program." in result, result
		runPrograms(project)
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
		assert worked and "is as it was before that task" in result and sorted(os.listdir(project)) == [".git", "AGENTS.md"], result
		assert "dice.py, mine.txt: go away" in asked[0] and "mine.txt" in asked[0].split("changed the folder since")[1] and not plugin.changes.pending()
		worked, result, _task = ask("bring back what I undid", "yes")
		assert worked and sorted(os.listdir(project)) == [".git", "AGENTS.md", "dice.py", "mine.txt"], result
		with open(os.path.join(project, "AGENTS.md"), encoding="utf-8") as f:
			assert f.read() == agents
		worked, result, _task = ask("keep what goose did", "yes")
		assert worked and "is kept, under the name: write a dice game in my Dice Game project" in result, result

		# A no to the task: nothing is started. A new project from the words, chosen in the question.
		count = len(Goose.prompts)
		worked, result, _task = ask("ask Goose to add a sound in my Dice Game project", "no")
		assert "You said no" in result and len(Goose.prompts) == count
		worked, result, _task = ask("ask Goose to make a calculator that speaks", "A new project", "yes", does=[("write", {"path": "calc.py", "content": "1\n"})])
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
		worked, result, task = ask("ask Goose to fix it in my Dice Game project", "yes", does=[
			("write", {"path": "dice.py", "content": "3\n"}), ("shell", {"command": "python dice.py"}), ("shell", {"command": "Remove-Item dice.py"})])
		assert worked and len(asked) == 1 and "without asking, as you chose" in asked[0] and "every time before a command" not in asked[0], asked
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
		plugin.goose.home.environ = {"OneDrive": os.path.join(folder, "other"), "OneDriveConsumer": documents.upper()}
		worked, result, _task = ask("start a coding project called Cloudy", "no")
		assert "copies what is in it to Microsoft's servers" in asked[0], asked
		os.makedirs(os.path.join(documents, "Projects", "There"))
		worked, result, _task = ask("start a coding project called There", "no")
		assert "copies what is in it to Microsoft's servers" in asked[0], asked
		worked, result, _task = ask("ask Goose to make a timer that rings", "A new project", "no")
		assert "copies what is in it to Microsoft's servers" in asked[1], asked
		worked, result, _task = ask("ask Goose to add a sound in my Dice Game project", "no")
		assert "Microsoft" not in asked[0], asked
		plugin.goose.home.environ = {"OneDrive": documents + "2"}
		worked, result, _task = ask("start a coding project called Cloudy", "no")
		assert "Microsoft" not in asked[0], asked

		# VisionClaw's tools for Goose: they look or speak; nothing of the screen in a private place.
		task = taskModule.Task("t")
		plugin.clawScreen = types.SimpleNamespace(situation=lambda: "Window title: Shopping.")
		offered = {tool.name: tool for tool in plugin.goose.tools(task)}
		assert set(offered) == {"tell_user", "ask_user", "where_is_user", "check_accessibility", "look_at_screen", "nvda_lookup"}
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

		# Removed after a question; the projects stay.
		worked, result, _task = ask("remove goose", "yes")
		assert worked and "Goose is removed" in result and installs[-1][0] == "uninstall" and os.path.isdir(project) and not goose._state["ready"], result
	else:
		print("Git is not on this computer: the parts with a project were left out.")
finally:
	plugin.goose.close()
	psrun.native, psrun.childEnvironment = realNative, realChild

	shutil.rmtree(folder, onerror=writable)
print("OK")
