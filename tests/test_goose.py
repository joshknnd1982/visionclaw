# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The bridge to Goose as plain logic (docs/PLAN-goose.md): the pinned packages, what the words ask, how each thing Goose
wants to do is judged, its settings changed and put back, the protocol against a scripted stand-in for Goose, VisionClaw's
own tools and model on an address of this computer, one whole task. No Goose is started, nothing is installed, and nothing
goes online: every address is 127.0.0.1. PowerShell's own parser reads the commands; none is run."""
import contextlib
import http.client
import http.server
import io
import json
import concurrent.futures
import os
import queue
import shutil
import sys
import tempfile
import threading
import time
import types

import harness
from visionClaw import psrun
from visionClaw.claw import acp, goose, goosefork, goosehome, goosetask, languages, llm, mcpserve, modelrelay, planner, planning, pscheck, understand

folder = tempfile.mkdtemp(prefix="visionclaw-test-goose-")
PROJECT = os.path.join(os.path.realpath(folder), "Garden")
os.makedirs(PROJECT)


def put(name, text):
	with open(os.path.join(PROJECT, name), "w", encoding="utf-8", newline="\n") as f:
		f.write(text)


# --- The sources: another package, version, address or hash needs the owner's yes ---

def sources():
	pinned = {name: (p["source"], p["version"], p["url"], p["sha256"]) for name, p in goose.PACKAGES.items()}
	assert pinned == {
		"goose": ("AgenticAIFoundation.gooseDesktop", "1.64.0", "https://github.com/aaif-goose/goose/releases/download/v1.64.0/Goose-win32-x64-setup.exe",
			"0bda3a2351f9043c9e8799396290cfa4d5e2b19d978b1845ff2881ec91acaf96"),
		"git": ("Git.Git", "2.56.1.2", "https://github.com/git-for-windows/git/releases/download/v2.56.1.windows.2/Git-2.56.1.2-64-bit.exe",
			"4666c08263a3d9e2b2631cc27a4b4b4fac67ce9815470b8fe10219dc09bd8b1f"),
		"gh": ("GitHub.cli", "2.108.0", "https://github.com/cli/cli/releases/download/v2.108.0/gh_2.108.0_windows_amd64.msi",
			"1b2c948f86d2735862ba60198e206139b8e1ddfe26e88f14d8278da8495dfa5c")}, pinned
	for package in goose.PACKAGES.values():
		arguments = goose.installArguments(package)
		assert arguments[:3] == ["install", "--id", package["source"]] and "--exact" in arguments and package["version"] in arguments
		assert arguments[arguments.index("--source") + 1] == "winget" and "--override" not in arguments
	asked = goose.setupQuestion(goose.PACKAGES["goose"], gitHere=False)
	for fact in ("1.64.0", "156 MB", "Agentic AI Foundation", "Apache License 2.0", "600 MB", "models.dev", "newer version", "no other", "remove Goose", "Git"):
		assert fact in asked, (fact, asked)


# --- The words ---

def words():
	for said, job in (
			("set up goose", goose.SETUP), ("Please install Goose for me.", goose.SETUP), ("is goose installed", goose.INFO), ("what is goose", goose.INFO),
			("update goose", goose.UPDATE), ("remove goose", goose.REMOVE), ("open goose", goose.OPEN), ("start a coding project called Garden", goose.PROJECT),
			("ask Goose to write a program that says the time", goose.TASK), ("Have goose fix the timer in my Garden project", goose.TASK),
			("tell goose to continue", goose.TASK), ("write a small dice game with goose", goose.TASK), ("what did goose change", goose.CHANGES),
			("undo what goose did", goose.UNDO), ("bring back what I undid", goose.UNDO), ("keep what goose did", goose.KEEP),
			("publish my Garden project to GitHub", goose.PUBLISH)):
		found = goose.wish(said)
		assert found and found["job"] == job, (said, found)
		assert planner.hint(said) == job, (said, planner.hint(said))
		assert job in planner._SURE and job in planner._WHOLE, said
	for said in (
			"how do I cook a goose", "read me a mother goose rhyme", "what does a wild goose sound like", "is this a wild goose chase", "how do I use goose",
			"why did goose stop", "tell me about the canada goose", "open my project", "write a program", "write a calculator add-on for nvda", "undo that"):
		assert goose.wish(said) is None, (said, goose.wish(said))
	assert goose.wish("in my Garden project") is None and goose.projectIn("fix the timer in my Garden project") == "Garden"
	assert goose.wish("ask goose to write a timer, then add a sound to it")["what"] == "write a timer, then add a sound to it"
	assert planner.split(None, None, "ask goose to write a timer, then add a sound to it") == ["ask goose to write a timer, then add a sound to it"]
	# The user's own words reach Goose as they were said.
	grammar = understand.Grammar()
	text = "ask Goose to fire up a wee window that shows the volume"
	assert grammar.read(text).text == text, grammar.read(text).text
	# A coding request that names no tool: only where Goose is set up, and never against the user's choice.
	goose.setState(False)
	assert goose.jobOf("write me a small dice game") is None
	goose.setState(True, goose.ASK_ME)
	assert goose.unnamed("write me a small dice game")["unnamed"] and goose.unnamed("write an add-on that beeps") is None
	assert goose.unnamed("write a powershell script that lists files") is None
	for text in ("make a hotkey for the game", "write a note on this program", "make a skill for this game", "make a copy of the website", "how do I write a program"):
		assert goose.unnamed(text) is None, text
	goose.setState(True, goose.NAMED)
	assert goose.unnamed("write me a small dice game") is None
	# Nothing that was asked of VisionClaw before is taken: every known and evaluation request.
	# Also not where Goose is set up and a request that names no tool may go to it.
	# Nor where the user has projects whose programs can be run (claw/gooserun.py).
	goose.setState(True, goose.ASK_ME, ["Garden", "Dice Game", "Bird Song Quiz"])
	taken, looked = [], 0
	sets = os.path.join(harness.ROOT, "tests", "eval")
	for name in sorted(os.listdir(sets)):
		if not name.endswith(".json") or name.startswith(("results", "requests-cmd", "requests-intent", "requests-mean", "programs", "find-things", "attach-ways", "reader-scripts", "tools-github", "audio-games", "libraries-named", "requests-test")) or "goose" in name:
			continue
		with open(os.path.join(sets, name), encoding="utf-8") as f:
			for text in _texts(json.load(f)):
				looked += 1
				# A web page to be made is a program for Goose; those sets only said that it is not about the page in front.
				if goose.jobOf(text) and not (name.startswith("chat-front") and "web page about" in text):
					taken.append((name, text))
	goose.setState(False)
	assert looked > 3000 and not taken, (looked, taken[:12])


	# The two sets of requests about Goose, both run on 2026-12-21: 52 of 62 and, held out, 38 of 48 at their first run. "Run the tests in my Garden project" was no job when requests-goose-run was written, and is
	# one since 2026-12-24 (goose.TEST). The two sets about testing: 31 of 34 and, held out, 27 of 30 at their first run.
	import eval_goose
	for name, least in (("requests-goose", 62), ("requests-goose2", 39), ("requests-goose-run", 32), ("requests-goose-run2", 25), ("requests-test", 33), ("requests-test-held", 27)):
		right, count, missed = eval_goose.score(name)
		assert right >= least, (name, right, count, missed)
	# Running a finished program: a project of the user's by its name, and the words stay as they were said.
	goose.setState(True, goose.ASK_ME, ["Garden"])
	for text, project, file in (("run my garden program", "garden", ""), ("run spring.py in my Garden project", "Garden", "spring.py"), ("fire up the garden game", "garden", "")):
		found = goose.wish(text)
		assert found["job"] == goose.RUN and found["project"] == project and found["file"] == file, (text, found)
		assert planner.hint(text) == goose.RUN and grammar.read(text).text == text, (text, grammar.read(text).text)
	for text in ("run windows update", "what is in my Garden project", "delete my Garden project", "run disk cleanup"):
		# These are other jobs of VisionClaw's.
		assert goose.wish(text) is None, (text, goose.wish(text))
	# A part of a project's name, where it is that one's alone: found inside NVDA on 2026-12-23, when the program was opened as a file, by two models in 42 seconds.
	goose.setState(True, goose.ASK_ME, ["Talking countdown timer", "Dice game", "Garden", "Word count in books"])
	for text, project in (("run my countdown timer program.", "Talking countdown timer"), ("open my countdown timer", "Talking countdown timer"), ("run my dice program", "Dice game"), ("run my dice game", "Dice game"),
			("what does my countdown timer program say", "Talking countdown timer"), ("run my talking countdown timer program", "talking countdown timer"), ("play our dice game", "dice game"), ("run my garden program", "garden")):
		found = goose.wish(text)
		assert found and found["job"] == goose.RUN and found["project"].lower() == project.lower(), (text, found)
	assert goose.wish("install my countdown timer program")["project"].lower() == "talking countdown timer" and goose.wish("compile my dice program")["project"].lower() == "dice game"
	found = goose.unnamed("make my countdown timer program louder")
	assert found["project"] == "Talking countdown timer" and found["what"] == "make my countdown timer program louder", found
	# One word of several, words that are no part of the name one after the other, and a name that fits two projects: left as they are.
	for text in ("run my timer program", "run my talking timer program", "open my books app", "run my mail program", "run the countdown timer program", "start my backup program"):
		assert goose.wish(text) is None, (text, goose.wish(text))
	goose.setState(True, goose.ASK_ME, ["Talking countdown timer", "Kitchen countdown timer"])
	assert goose.wish("run my countdown timer program") is None and goose.wish("run my kitchen countdown timer program")["project"].lower() == "kitchen countdown timer"
	goose.setState(True, goose.ASK_ME)
	assert goose.wish("run my garden program") is None, "a project that is not there"
	goose.setState(False)


def _texts(found):
	if isinstance(found, str):
		yield found
	elif isinstance(found, dict):
		for value in found.values():
			yield from _texts(value)
	elif isinstance(found, list):
		for value in found:
			yield from _texts(value)


# --- What Goose wants to do ---

def judged():
	where = pscheck.Where(cwd=PROJECT, home=os.path.expanduser("~"), own=[PROJECT], env=psrun.childEnvironment())

	reports = {}

	def check(command):
		if command not in reports:
			reports[command] = pscheck.check(command, psrun.program, where)[1]
		return reports[command]

	def ahead(commands):
		"""PowerShell's parser is started once for each command: a few at a time, to be quick."""
		with concurrent.futures.ThreadPoolExecutor(4) as pool:
			list(pool.map(check, commands))
		return commands

	def judge(tool, given, **options):
		return goose.judge(tool, given, PROJECT, check, **options)

	put("app.py", "x = 1\ny = 2\n")
	made = judge("write", {"path": "new.py", "content": "a\nb\n"})
	assert made.answer == goose.ALLOW and made.step == "Goose is writing the new file new.py, 2 lines."
	edit = judge("edit", {"path": "app.py", "before": "x = 1", "after": "x = 3\nz = 4"}, everyChange=True)
	assert edit.answer == goose.ASK and "1 line taken out and 2 lines put in" in edit.question and not edit.noFirst
	for path in ("..\\out.txt", os.path.join(os.path.expanduser("~"), "x.txt"), "C:\\Windows\\x.txt"):
		found = judge("write", {"path": path, "content": "a"})
		assert found.answer == goose.ASK and found.noFirst and "outside your project folder" in found.question, path
	assert judge("write", {"path": ".git\\config", "content": "a"}).answer == goose.REFUSE
	assert judge("tree", {"path": "."}).answer == goose.ALLOW and judge("tree", {"path": "C:\\"}).answer == goose.ASK
	assert judge("read_image", {"path": "https://example.com/a.png"}).answer == goose.REFUSE
	put("AGENTS.md", "# a\n")
	assert judge("read_image", {"source": "AGENTS.md"}).step == "Goose is looking at the file AGENTS.md."
	assert judge("read_image", {"source": "a.PNG"}).step == "Goose is looking at the picture a.PNG."
	assert judge("visionclaw__tell_user", {"text": "hello"}).answer == goose.ALLOW
	assert judge("something_new", {"a": 1}).noFirst
	# Commands, read by PowerShell's own parser. A command that only looks is asked about unless the user chose otherwise.
	look = judge("shell", {"command": "Get-Content app.py"})
	assert look.answer == goose.ASK and look.looks and "reads the file app.py" in look.question and "changes nothing" in look.question
	assert judge("shell", {"command": "Get-Content app.py"}, looksToo=True).answer == goose.ALLOW
	assert judge("shell", {"command": "Get-Content C:\\Users\\nobody\\notes.txt"}, looksToo=True).answer == goose.ASK
	# What an agent asks first: which Python is here. It only looks (found inside NVDA on 2026-12-22, asked with No first).
	first = judge("shell", {"command": "Get-Content AGENTS.md; python --version; where.exe python"})
	assert first.answer == goose.ASK and first.looks and not first.noFirst and "says its version" in first.question, first.question
	change = judge("shell", {"command": "Set-Content notes.txt hello"}, looksToo=True)
	assert change.answer == goose.ASK and "puts this back too" in change.question
	for command in ("Remove-Item app.py", "taskkill /im nvda.exe /f", "Remove-Item -Recurse -Force C:\\"):
		found = judge("shell", {"command": command}, looksToo=True)
		assert found.answer == goose.REFUSE and found.why, command
	runs = judge("shell", {"command": "python app.py"}, looksToo=True)
	assert runs.answer == goose.ASK and runs.noFirst and "run app.py, a program in your project, with Python" in runs.question and runs.exact
	# Several of them one after the other, each said (found inside NVDA on 2026-12-22: "cannot explain", word for word).
	several = judge("shell", {"command": "python -m unittest -q 2>&1 | Select-Object -Last 20; python app.py; python app.py --as-of 2026-03-19"}, looksToo=True)
	assert several.noFirst and several.exact and several.question.startswith(
		"Goose wants to do 3 things, one after the other: run the project's tests with Python; run app.py, a program in your project, with Python; "
		"run app.py, a program in your project, with Python, given: --as-of 2026-03-19. VisionClaw cannot say"), several.question
	# A few lines of Python that try a part of the program: only what is certain is said of them (inside NVDA, 2026-12-24).
	put("us_holidays.py", "x = 1\n")
	for command, said in (
			("python -c \"import us_holidays; [print(d.strftime('%A'), n) for d, n in us_holidays.upcoming_holidays(6)]\"", "Goose is trying a part of us_holidays.py with a few lines of Python."),
			("python -c \"x = 3; print([x for x in range(x)])\"", "Goose is trying something out with a few lines of Python."), ("frob nothing at all", "Goose is running a command that VisionClaw cannot explain."),
			("python -m py_compile us_holidays.py; python -c \"import wx; print('wx ok')\"", "Goose is having Python check whether us_holidays.py is written correctly, and then is trying something out with a few lines of Python."),
			("python -m py_compile us_holidays.py; frob nothing", "Goose is running a command that VisionClaw cannot explain.")):
		found = goose.judge("shell", {"command": command}, PROJECT, free=True)
		assert found.answer == goose.ALLOW and found.step == said, (command, found.answer, found.step)
	os.remove(os.path.join(PROJECT, "us_holidays.py"))
	# A file of the project checked with one line of Python: "a command that VisionClaw cannot explain" was said of it inside NVDA (Qwen4 35B A3B, 2026-12-24).
	for command in (
			"python -c \"import py_compile; py_compile.compile('main.py', doraise=True); print('ok')\"", "python -c \"import ast; ast.parse(open('app.py', encoding='utf-8').read()); print('ok')\"",
			"py -3 -c 'import py_compile; py_compile.compile(\"app.py\")' 2>&1", "python -c \"import ast;ast.parse(open('app.py').read())\""):
		found = judge("shell", {"command": command}, looksToo=True)
		assert found.question.startswith("Goose wants to have Python check whether a file of the project is written correctly, without running it."), (command, found.question)
		assert judge("shell", {"command": command}, free=True).step == "Goose is about to have Python check whether a file of the project is written correctly, without running it.", command
	# Nothing else may stand in that line, and the file is one of the project's.
	for command in (
			"python -c \"import py_compile; py_compile.compile('main.py'); import os; os.system('x')\"", "python -c \"import py_compile; py_compile.compile('..\\\\other.py')\"",
			"python -c \"import ast; ast.parse(open('app.py').read()); print(open('x').read())\"", "python -c \"import py_compile; py_compile.compile('app.py')\"; Set-Content x.txt hi",
			"python -c \"import ast; ast.parse(open('app.py','w').read())\""):
		assert judge("shell", {"command": command}).question.startswith("VisionClaw cannot explain"), command
	# Which version of a library is here, asked with one line of Python: "a command that VisionClaw cannot explain" was said of the first of these inside NVDA (Qwen4 35B A3B, 2026-12-24).
	for command, start in (
			("Get-ChildItem; python -c \"import wx; print(wx.version())\"", "do 2 things, one after the other: run a command that only looks; have Python say which version of wx is on this computer"),
			("python -c 'import PIL; print(PIL.__version__)' 2>&1", "have Python say which version of PIL is on this computer"), ("py -3 -c \"import sys; print(sys.version)\"", "have Python say which version of itself is on this computer"),
			# Any other library is loaded for it, which runs what is in it, and that is what is said (holidays, inside NVDA, 2026-12-24).
			("python -c \"import holidays; print(holidays.__version__)\"", "have Python load the library holidays and say its version")):
		assert judge("shell", {"command": command}, looksToo=True).question.startswith(f"Goose wants to {start}."), (command, judge("shell", {"command": command}, looksToo=True).question)
		assert judge("shell", {"command": command}, free=True).step == f"Goose is about to {start}.", command
	# Nothing else in the line, nothing called a look that loads a library VisionClaw does not know, and none whose name is a file of the project: that one would be run.
	for command in (
			"python -c \"import wx; print(wx.version()); import os; os.remove('app.py')\"", "python -c \"import antigravity; print(antigravity.version)\"", "python -c \"import wx; print(open('app.py').read())\"",
			"python -c \"import wx; print(wx.version())\" > app.py", "python -c \"import wx; print(wx.version())\" | Set-Content app.py"):
		assert "which version" not in judge("shell", {"command": command}).question, command
	with open(os.path.join(PROJECT, "wx.py"), "w", encoding="utf-8") as f:
		f.write("print(1)\n")
	assert "which version" not in judge("shell", {"command": "python -c \"import wx; print(wx.version())\""}).question
	os.remove(os.path.join(PROJECT, "wx.py"))
	# A fixed text typed into a program of the project, as PowerShell writes a line's end, and several lines one after the other. "A command that VisionClaw cannot explain" was said of the first of these inside NVDA (Qwen4 35B A3B, 2026-12-24).
	for command, typed in (
			("\"Test`n\" | python app.py", "Test"), ("\"5`n3`n\" | python app.py", "5, then 3"), ("\"5`r`n\" | python app.py 2>&1", "5"), ("'Ann','y' | python app.py", "Ann, then y"),
			("@(\"Ann\", \"\") | python app.py", "Ann, then an empty line"), ("\"\" | python app.py", "an empty line"), ("Write-Output 'it''s me' | python app.py", "it's me")):
		found = judge("shell", {"command": command}, looksToo=True)
		assert found.noFirst and found.exact == command and found.question.startswith(f"Goose wants to run app.py, a program in your project, with Python, with this typed into it: {typed}. VisionClaw"), (command, found.question)
		assert judge("shell", {"command": command}, free=True).step == f"Goose is about to run app.py, a program in your project, with Python, with this typed into it: {typed}.", command
	for command in (
			"echo $env:X | python app.py", "echo 10 | python other.py", "echo 10 | python app.py | sort", "echo 10 | python app.py; del x", "\"$(del x)`n\" | python app.py", "\"a`0\" | python app.py",
			"\"a\",$b | python app.py", "@(del x) | python app.py", "\"a`n\" | python app.py > b.txt", "\"a`n\" | python app.py 2>&1 | Set-Content b.txt", "\"a`n\" | python -c \"import os\""):
		assert not goose.runsProject(command, PROJECT), command
	# Going to the project folder first, where Goose is already, is nothing to explain; going anywhere else is.
	for first in (f"cd {PROJECT}; ", f"Set-Location '{PROJECT}'; ", "cd .; "):
		there = judge("shell", {"command": first + "python -m unittest -q 2>&1 | Select-Object -Last 30"})
		assert there.noFirst and there.question.startswith("Goose wants to run the project's tests with Python."), (first, there.question)
	for first in ("cd ..; ", "cd C:\\Windows; ", "cd tests; ", "pushd ..; ", "popd; ", "Push-Location C:\\; ", "cd; ", "Set-Location $env:TEMP; "):
		assert judge("shell", {"command": first + "python app.py"}).question.startswith("VisionClaw cannot explain"), first
	mixed = judge("shell", {"command": "Get-Content app.py; python app.py"})
	assert mixed.noFirst and "run a command that only looks; run app.py" in mixed.question, mixed.question
	for command in ("python app.py; Set-Content x.txt hi", "python app.py; python -c \"a;b\"", "python app.py | Out-File x.txt", "Get-Content C:\\x.txt; python app.py", "python app.py; 'a; python app.py'"):
		assert judge("shell", {"command": command}).question.startswith("VisionClaw cannot explain"), command
	for command in ("cd ..; Set-Content x.txt hi", "python -c \"print(1)\"", "npm-not-known --all"):
		found = judge("shell", {"command": command}, looksToo=True)
		assert found.answer == goose.ASK and found.noFirst and found.question.startswith("VisionClaw cannot explain") and command in found.question, command
	# In a shell that is not PowerShell no command can be read, so each is asked about with No first.
	assert goose.judge("shell", {"command": "ls"}, PROJECT, None, psShell=False, looksToo=True).noFirst
	# The user lets Goose run by itself: every command its first real task asked about runs and is only said (2026-12-22).
	def free(command, **options):
		return judge("shell", {"command": command}, free=True, **options)

	for command in ahead((
			"Get-Content AGENTS.md; python --version; where.exe python", "python app.py", "Select-String -Path app.py -Pattern \"x [+-]\" ",
			"python -m unittest -q 2>&1 | Select-Object -Last 20; python app.py; python app.py --as-of 2026-03-19", "python -c \"print(1)\"",
			"Set-Content notes.txt hello", "Get-Content C:\\Users\\nobody\\notes.txt", "npm-not-known --format json", f"cd \"{PROJECT}\"; python -c \"print(1)\"")):
		found = free(command)
		assert found.answer == goose.ALLOW and found.step, (command, found.question)
	assert "with a few lines of Python" in free("python -c \"print(1)\"").step and "run app.py" in free("python app.py").step
	# What is refused stays refused; what is seen to reach beyond the project folder, or to last, is still asked about.
	for command in ("Remove-Item app.py", "taskkill /im nvda.exe /f", "Remove-Item -Recurse -Force C:\\"):
		assert free(command).answer == goose.REFUSE, command
	for command in ahead((
			"python -m pip install pygame", "python -c \"import shutil; shutil.rmtree('x')\"", "python -c \"import os; os.remove('x')\"", "python app.py C:\\Windows\\x.txt", "python app.py ..\\out.txt",
			"python -c \"open('C:/Users/nobody/x','w')\"", "npm-not-known $env:USERPROFILE\\x", "python app.py ~/x", "git push origin main",
			f"Set-Content \"{os.path.join(os.path.dirname(PROJECT), 'beyond.txt')}\" hello")):
		assert free(command).answer != goose.ALLOW, command
	assert "is asked about, because it says pip install" in free("python -m pip install pygame").question
	# Whatever installs, and what works on a phone or another computer: undoing the task puts none of it back (2026-12-22).
	for command in ("adb install app.apk", "adb -s 0123 uninstall com.example.app", "C:\\tools\\platform-tools\\adb.exe push a.txt /sdcard/", "adb reboot", "adb shell pm clear com.example.app",
			"fastboot flash boot boot.img", "ssh me@server ls", "scp a.txt me@server:", "brew install x", "python setup.py install", "adb.exe -d shell input tap 1 1"):
		# What the checker refuses, as it does ssh, stays refused; Git Bash, whose commands it cannot read, goes by the words.
		assert free(command).answer != goose.ALLOW and "undoing does not put back" in goose.reaches(command, PROJECT), (command, free(command).answer)
		found = goose.judge("shell", {"command": command}, PROJECT, None, psShell=False, free=True)
		assert found.answer == goose.ASK and "is asked about, because it says" in found.question, (command, found.question)
	for command in ("adb devices", "adb devices -l", "adb version", "python adb_list.py", "python installer_check.py", "git status --short"):
		assert "undoing does not put back" not in goose.reaches(command, PROJECT), command
	# What changes disks, Windows' settings, services, accounts or other programs is asked about also where the user lets commands run: found on
	# 2026-12-22, when "Format-Volume" ran without a question in a test, because no table of the checker names it. Only judged here, never run.
	for command in ("Format-Volume -DriveLetter Q", "Clear-Disk -Number 1", "Initialize-Disk 1", "Set-ExecutionPolicy Bypass", "Restart-Service x", "Disable-NetAdapter x", "net user bob /delete",
			"netsh advfirewall set allprofiles state off", "powercfg /h off", "taskkill /im nvda.exe", "New-LocalUser x", "Remove-Printer x", "wmic process call create x", "dd if=a of=b", "chkdsk C: /f",
			"Stop-Process -Name nvda", "icacls x /grant y", "bcdedit.exe /set x"):
		assert free(command).answer != goose.ALLOW and goose.reaches(command, PROJECT), (command, free(command).answer)
	for command in ("Get-ChildItem | Format-Table", "New-Item a.txt; python a.py", "Set-Content a.txt 1; node b.js", "netsh wlan show profiles", "powercfg /batteryreport", "ffmpeg -i a.wav b.mp3",
			"Rename-Item a b; python x.py", "Add-Type -AssemblyName x; python x.py", "adb shell getprop ro.product.model"):
		assert not goose.reaches(command, PROJECT), (command, goose.reaches(command, PROJECT))
	# Goose's file of a new project says which shell runs its commands, so that a model does not begin with bash's ways.
	for shell, says in ((goose.POWERSHELL, "Windows PowerShell, not in bash"), (goose.BASH, "in Git Bash"), (goose.CMD, "cmd, not in bash"), ("", "")):
		assert says in goose.agentsText("Garden", shell=shell) and ("never python3" in goose.agentsText("Garden", shell=shell)) == bool(says), shell
	for path in ("..\\out.txt", "C:\\Windows\\x.txt"):
		assert judge("write", {"path": path, "content": "a"}, free=True).answer == goose.ASK, path
	assert judge("write", {"path": ".git\\config", "content": "a"}, free=True).answer == goose.REFUSE
	assert judge("edit", {"path": "app.py", "before": "x", "after": "y"}, everyChange=True, free=True).answer == goose.ALLOW
	assert judge("something_new", {"a": 1}, free=True).answer == goose.ASK
	# Keys, clicks and windows brought to the front are asked about: the very command of the owner's run of 2026-12-22, 11:05.
	for command in ('$wshell = New-Object -ComObject WScript.Shell; $wshell.SendKeys("{ESC}"); Start-Sleep 1; $wshell.AppActivate($edge.Id)', "python -c \"import pyautogui; pyautogui.click()\""):
		found = judge("shell", {"command": command}, free=True)
		assert found.answer == goose.ASK and "land in your own work" in found.question, (command, found.answer, found.question)
	# In Git Bash no command can be read: its words alone decide.
	for command, answer in (("ls && ./build.sh", goose.ALLOW), ("sed -i 's/a/b/' app.py", goose.ALLOW), ("rm -rf build", goose.ASK), ("cat /c/Users/x", goose.ASK), ("curl https://a.b", goose.ASK)):
		assert goose.judge("shell", {"command": command}, PROJECT, None, psShell=False, free=True).answer == answer, command
	assert goosetask.choices(runs)[0] == goosetask.NO and goosetask.choices(look)[0] == goosetask.YES
	assert not any("always" in label.lower() for label in goosetask.LABELS.values())


# --- Goose's settings ---

def settings():
	for text in ("", "GOOSE_MODE: auto\nextensions:\n  a:\n    enabled: true\n", "# mine\nactive_provider: other\nproviders:\n  other:\n    enabled: true\n", "x: 1"):
		changed, before = goose.withSettings(text, goosehome.MODEL)
		assert "GOOSE_MODE: approve\n" in changed and "active_provider: visionclaw\n" in changed and "GOOSE_TELEMETRY_ENABLED: false" in changed
		again, _before = goose.withSettings(changed, goosehome.MODEL)
		assert again == changed
		back, left = goose.withoutSettings(changed, before, goosehome.MODEL)
		assert back.strip() == text.strip() and not left, (text, back)
	changed, before = goose.withSettings("", goosehome.MODEL)
	_back, left = goose.withoutSettings(changed.replace("GOOSE_MODE: approve", "GOOSE_MODE: chat"), before, goosehome.MODEL)
	assert left == ["GOOSE_MODE"]
	env = goose.environment({"PATH": "p", "OPENAI_API_KEY": "sk", "GITHUB_TOKEN": "t", "GOOSE_MODE": "auto", "GOOSE_PROVIDER": "openai"}, "m")
	assert env["GOOSE_MODE"] == "approve" and env["GOOSE_PROVIDER"] == "visionclaw" and "OPENAI_API_KEY" not in env and "GITHUB_TOKEN" not in env
	assert env["PYTHONUNBUFFERED"] == "1", "what a program printed before its time was up is shown"
	# What Goose's shell really wrote on 2026-12-23, which the real Qwen3 14B took for a fault of its program, five times over.
	still, typed = "(no output)\n\nCommand timed out after 10 seconds", 'Traceback (most recent call last):\n  File "a.py", line 8, in main\n    x = input("Enter time in seconds: ")\nEOFError: EOF when reading a line\nEnter time in seconds: \n\nCommand exited with code 1'
	body = {"messages": [{"role": "user", "content": still}, {"role": "tool", "tool_call_id": "1", "content": still}, {"role": "tool", "content": [{"type": "text", "text": typed}]}, {"role": "tool", "content": "Created a.py (3 lines)"}], "tools": []}
	made = goose.question(body, True, 500)["messages"]
	assert made[0] == body["messages"][0] and made[3] == body["messages"][3] and made[1]["content"] == still + "\n\n" + goose.STILL_RAN and made[1]["tool_call_id"] == "1", made
	assert made[2]["content"][0]["text"].startswith(typed) and goose.NO_TYPING in made[2]["content"][0]["text"] and goose.explained(dict(body, messages=made))["messages"] == made, "said once"
	assert goose.stillRan(still) and not goose.stillRan("Traceback (most recent call last):\n  x\n\nCommand timed out after 10 seconds") and not goose.stillRan("The timer timed out after 10 seconds")
	# A version that asks for its number is shorter than the one that read it from the command line; of a longer program such a piece is not kept.
	counted = "import sys\nif len(sys.argv) != 2:\n\tprint('a number is needed')\n\tsys.exit(1)\nfor left in range(int(sys.argv[1]), 0, -1):\n\tprint(left)\n"
	asking = "for left in range(int(input('Seconds? ')), 0, -1):\n\tprint(left)\n"
	assert goose.wholeVersion("main.py", counted, asking) and not goose.wholeVersion("main.py", counted + "print(1)\n" * 9, asking) and not goose.wholeVersion("main.py", counted, "") and not goose.wholeVersion("main.js", counted, asking)
	assert goose.holds("qwen3-14b", {}) and goose.holds("m", {"m": 2}) and not goose.holds("m", {"m": 1}) and not goose.holds("qwen3.5-9b", None)
	# How a program is started from a command line is not passed on: the words of that day.
	answer = (
		"The script is now correctly written to use standard console output with immediate flushing. To use it:\n\n1. Open a terminal window\n2. Navigate to the project folder\n3. Run the command: `python countdown_timer.py 10` (replace 10 with your "
		"desired duration)\n\nThe script will:\n- Print countdown updates to the console\n- Work with any standard terminal that supports accessibility features\n\nIf you still don't see output, please check:\n1. That your terminal is properly "
		"configured for accessibility\n2. That the script has execute permissions\n3. That Python is properly installed in your environment\n\nThe final script is now complete.")
	assert goose.withoutCommands(answer) == (
		"The script is now correctly written to use standard console output with immediate flushing.\n\nThe script will:\n- Print countdown updates to the console\n\nThe final script is now complete."), goose.withoutCommands(answer)
	for text in ("It counts down and says:\n\n- each number\n- the end", "Two things changed: the score, and the sound.", "It keeps this:", ""):
		assert goose.withoutCommands(text) == text, text
	# Nor what it says of the checks that come after it, which are over when the user hears it (Qwen4 35B A3B, inside NVDA, 2026-12-24).
	assert goose.withoutCommands("A \"Show again\" button refreshes the list. The window is ready for VisionClaw to open, and I'll fix anything the accessibility check finds.") == "A \"Show again\" button refreshes the list."
	for text in ("If you want it shorter, tell me and I'll change it.", "It opens a window. The list says what VisionClaw is.", "I'll fix the spelling next time you ask."):
		assert goose.withoutCommands(text) == text, text
	# The two sentences of the standing text that said the opposite of each other: open the window to check it, and never open one.
	assert "for you afterwards" in " ".join(goose.agentsText("Garden").split()) and "Before the work is called done, check a window" not in goose.agentsText("Garden")
	provider = json.loads(goose.providerText(5000, "k", "m", 8192))
	assert provider["base_url"].startswith("http://127.0.0.1:5000/") and provider["requires_auth"] is False


# --- What VisionClaw keeps, with a stand-in for winget ---

class Winget:
	"""Stands in for psrun.native: writes down what would run, and makes or takes away Goose's program in a made-up place."""

	def __init__(self, environ):
		self.environ, self.ran, self.works = environ, [], True

	def __call__(self, path, arguments, cancel=None, timeout=None, **options):
		self.ran.append(list(arguments))
		program = goose.program(self.environ)
		if arguments[0] == "install" and self.works:
			os.makedirs(os.path.dirname(program))
			open(program, "w").close()
		if arguments[0] == "uninstall" and self.works:
			shutil.rmtree(goose.folder(self.environ))
		return types.SimpleNamespace(out="goose 1.64.0" if arguments == ["--version"] else "No package found", err="", exit=0, ended="")


def kept():
	environ = {"LOCALAPPDATA": os.path.join(folder, "local"), "APPDATA": os.path.join(folder, "roaming")}
	winget = Winget(environ)
	home = goosehome.Home(os.path.join(folder, "data"), winget, lambda: "winget.exe", environ)
	assert not home.present() and not home.ready() and home.version() == ""
	assert home.install({"id": "other", "source": "Some.Thing"}, home.present)[0] is False and not winget.ran
	winget.works = False
	worked, said = home.install(goose.PACKAGES["goose"], home.present)
	assert not worked and "was not installed" in said and not home.ours()
	winget.works = True
	worked, said = home.install(goose.PACKAGES["goose"], home.present)
	assert worked and home.ours() and home.version() == "1.64.0"
	config = goose.configFolder(environ)
	os.makedirs(config)
	with open(os.path.join(config, "config.yaml"), "w", encoding="utf-8", newline="") as f:
		f.write("GOOSE_MODE: auto\nmine: 1\n")
	home.configure(4567, 8192)
	home.data()["tested"] = "2026-12-21"
	home.save()
	assert home.ready()
	# Another VisionClaw reads the same record, and the key does not change.
	other = goosehome.Home(os.path.join(folder, "data"), winget, lambda: "winget.exe", environ)
	assert other.ready() and other.key() == home.key() and len(home.key()) > 30
	home.point(4568, 8192)
	with open(goose.providerPath(config), encoding="utf-8") as f:
		assert ":4568/" in f.read()
	home.remember(PROJECT, name="Garden")
	assert home.project("garden")[0] == PROJECT and home.project("shed") is None
	said = home.remove()
	assert "Goose is removed" in said and not home.present() and not home.ready() and home.projects()
	with open(os.path.join(config, "config.yaml"), encoding="utf-8") as f:
		assert f.read() == "GOOSE_MODE: auto\nmine: 1\n"
	assert not os.path.exists(goose.providerPath(config))
	assert goosehome.nameFrom("write a program called greet.py that prints Hello") == "greet" and goosehome.nameFrom("make a dice roller") == "Dice roller"


# --- The protocol, against a scripted stand-in for Goose ---

class Pipe(io.RawIOBase):
	"""One end writes lines, the other reads them, waiting."""

	def __init__(self):
		super().__init__()
		self._queue, self._rest = queue.Queue(), b""

	def writable(self):
		return True

	def readable(self):
		return True

	def write(self, data):
		self._queue.put(bytes(data))
		return len(data)

	def readline(self, _size=-1):
		while b"\n" not in self._rest:
			data = self._queue.get()
			if data is None:
				rest, self._rest = self._rest, b""
				return rest
			self._rest += data
		line, _newline, self._rest = self._rest.partition(b"\n")
		return line + b"\n"

	def end(self):
		self._queue.put(None)


class FakeGoose:
	"""Speaks the protocol as Goose 1.64.0 did on 2026-12-21. does: the tool calls it makes, as (tool, fields); asks:
	whether it asks before each; mode: the mode it says it is in."""

	def __init__(self, does, asks=True, mode="approve", setsMode=True, last="It works now.", error=None, thoughts=()):
		self.thoughts = thoughts
		self.stdin, self.stdout = Pipe(), Pipe()
		self.does, self.asks, self.mode, self.setsMode, self.last, self.error = does, asks, mode, setsMode, last, error
		self.answers, self.asked, self.ended = [], [], False
		threading.Thread(target=self._run, daemon=True).start()

	def problem(self):
		return ""

	def end(self):
		self.ended = True
		self.stdin.end()
		self.stdout.end()

	def _say(self, message):
		self.stdout.write(json.dumps(dict(message, jsonrpc="2.0")).encode("utf-8") + b"\n")

	def _update(self, update):
		self._say({"method": "session/update", "params": {"sessionId": "s1", "update": update}})

	def _run(self):
		while True:
			line = self.stdin.readline()
			if not line:
				return
			message = json.loads(line)
			method, ident = message.get("method"), message.get("id")
			self.asked.append((method, message.get("params")))
			if method == "initialize":
				self._say({"id": ident, "result": {"protocolVersion": 1, "agentInfo": {"name": "goose", "version": "1.64.0"}}})
			elif method in ("session/new", "session/load"):
				self._say({"id": ident, "result": {"sessionId": "s1", "modes": {"currentModeId": self.mode, "availableModes": []}}})
			elif method == "session/set_mode":
				if self.setsMode:
					self.mode = message["params"]["modeId"]
				self._say({"id": ident, "result": {}})
			elif method == "session/prompt":
				threading.Thread(target=self._work, args=(ident,), daemon=True).start()
			elif method is None:
				self.answers.append(message.get("result"))
				self._answered.set()

	def _work(self, ident):
		self._answered = threading.Event()
		for word in self.thoughts:
			self._update({"sessionUpdate": "agent_thought_chunk", "content": {"type": "text", "text": word}})
		for number, (tool, given) in enumerate(self.does):
			call = {"toolCallId": f"c{number}", "title": tool, "rawInput": given, "_meta": {"goose": {"toolCall": {"toolName": tool}}}}
			self._update(dict(call, sessionUpdate="tool_call", status="pending"))
			if self.asks:
				self._answered.clear()
				self._say({"id": 100 + number, "method": "session/request_permission", "params": {"sessionId": "s1", "toolCall": {"toolCallId": f"c{number}", "rawInput": given, "title": tool}, "options": [
					{"optionId": "always", "name": "Always", "kind": "allow_always"}, {"optionId": "once", "name": "Once", "kind": "allow_once"}, {"optionId": "no", "name": "No", "kind": "reject_once"}]}})
				if not self._answered.wait(5):
					return
				if self.answers[-1]["outcome"].get("outcome") == "cancelled":
					self._say({"id": ident, "result": {"stopReason": "cancelled"}})
					return
			self._update({"sessionUpdate": "tool_call_update", "toolCallId": f"c{number}", "status": "completed"})
		if self.error:
			self._say({"id": ident, "error": {"code": -32603, "message": self.error}})
			return
		self._update({"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": self.last}})
		self._say({"id": ident, "result": {"stopReason": "end_turn"}})


def task(fake, picks=(), cancel=None, **options):
	picks, questions, steps = list(picks), [], []

	def ask(question, labels):
		questions.append(question)
		wanted = picks.pop(0) if picks else goosetask.NO
		return None if wanted is None else labels.index(goosetask.LABELS[wanted])

	out = goosetask.Run(PROJECT, lambda: fake, ask, say=steps.append, **options).go("make it work", cancel, {}, timeout=5)
	assert fake.ended
	return out, questions, steps


def chosen(fake):
	return [(answer["outcome"].get("optionId") or answer["outcome"]["outcome"]) for answer in fake.answers]


def tasks():
	fake = FakeGoose([("write", {"path": "a.py", "content": "a\n"}), ("shell", {"command": "do it"}), ("write", {"path": ".git\\x", "content": "a"})])
	out, questions, steps = task(fake, [goosetask.YES])
	assert out.finished and out.answer == "It works now." and chosen(fake) == ["once", "once", "no"], (vars(out), chosen(fake))
	assert len(questions) == 1 and "word for word: do it" in questions[0] and steps[0].startswith("Goose is writing the new file a.py")
	assert ("session/prompt", "make it work") == (fake.asked[-1][0] if fake.asked[-1][0] else "session/prompt", next(p["prompt"][0]["text"] for m, p in fake.asked if m == "session/prompt"))
	# The model's thoughts come a word at a time and are handed on a paragraph at a time, whole, before what follows them
	# (found inside NVDA on 2026-12-22: a line for every word); also where the task failed.
	words = ["The", " user", " wants", " a file.", "\n", "\nI", " write", " it."]
	for fake in (FakeGoose([("write", {"path": "a.py", "content": "a\n"})], thoughts=words), FakeGoose([], error="broken", thoughts=words)):
		seen = []
		task(fake, think=seen.append)
		assert seen == ["The user wants a file.", "I write it."], seen
	# After a tool has ended the model works on in silence: what is said then is that, not the tool that ended (found inside NVDA
	# on 2026-12-22: "Goose is running a command" for four minutes of thinking).
	doing = []
	task(FakeGoose([("write", {"path": "a.py", "content": "a\n"})]), doing=doing.append)
	assert doing == [goosetask.WORKING], doing
	# A no goes back as a no; a question left without an answer is a no; the command is read out when asked for.
	fake = FakeGoose([("shell", {"command": "do it"}), ("shell", {"command": "do it"})])
	out, questions, _steps = task(fake, [None, goosetask.NO])
	assert chosen(fake) == ["no", "no"] and out.declined == 2 and len(questions) == 1, "the same thing after a no is not put to the user again"
	# Found with Qwen3 14B on 2026-12-22: it asked for one command 31 times after the first no. The third time after a no ends the task.
	fake = FakeGoose([("shell", {"command": "do it"})] * 9)
	out, questions, _steps = task(fake, [goosetask.NO])
	assert out.reason == "repeats" and len(questions) == 1 and "again and again after your no" in goose.ended(out.reason), (out.reason, questions)
	# A round that ends once a file was changed, so that plain code looks at it first.
	fake = FakeGoose([("write", {"path": "b.txt", "content": "a"}), ("write", {"path": "a.py", "content": "a"}), ("write", {"path": "c.py", "content": "a"})])
	out, _questions, _steps = task(fake, enough=lambda tool, given, done, said: done and tool == "write" and given["path"] == "a.py")
	assert out.reason == "enough" and out.used == {"write": 2} and goose.ended(out.reason) == "Goose finished.", (out.reason, out.used)
	# A task in rounds: what each did is counted together, and a round the user stopped is the last.
	outs, asks = [goosetask.Outcome() for _one in range(3)], iter(["more", "and more"])
	for number, one in enumerate(outs):
		one.reason, one.asked, one.used, one.steps = ("max_tokens", acp.END_TURN, acp.CANCELLED)[number], 1, {"shell": 1}, [str(number)]
	given, left = [], list(outs)
	last = goosetask.rounds(lambda what: (given.append(what), left.pop(0))[1], "first", lambda: next(asks))
	assert last is outs[2] and given == ["first", "more", "and more"] and last.asked == 3 and last.used == {"shell": 3} and last.steps == ["0", "1", "2"], vars(last)
	assert goosetask.rounds(lambda what: outs[1], "first", lambda: "") is outs[1]
	put("app.py", "x = 1\n")
	# A fixed text typed into a program of the project is said, not "cannot explain".
	assert goose.runsProject("echo \"10\" | python app.py", PROJECT).endswith("with this typed into it: 10")
	for command in ("echo $env:X | python app.py", "echo 10 | python other.py", "echo 10 | python app.py | sort", "echo 10 | python app.py; del x"):
		assert not goose.runsProject(command, PROJECT), command
	fake = FakeGoose([("shell", {"command": "python app.py"})])
	out, questions, _steps = task(fake, [goosetask.READ, goosetask.YES])
	assert "word for word: python app.py" in questions[1] and chosen(fake) == ["once"]
	# Goose let run by itself: no question, each step said, and the command kept word for word to be read afterwards.
	fake, kept = FakeGoose([("shell", {"command": "do it"}), ("shell", {"command": "python app.py"}), ("shell", {"command": "rm -rf x"})]), []
	out, questions, steps = task(fake, [goosetask.NO], free=True, note=kept.append)
	assert chosen(fake) == ["once", "once", "no"] and len(questions) == 1 and "rm -rf x" in questions[0] and len(steps) == 2, (questions, steps)
	assert kept == ["Goose ran, word for word: do it", "Goose ran, word for word: python app.py"], kept
	# "Stop the whole task" ends it, and so does the user's own stop.
	out, _questions, _steps = task(FakeGoose([("shell", {"command": "do it"}), ("write", {"path": "b", "content": ""})]), [goosetask.STOP])
	assert out.reason == "cancelled" and not out.used
	stop = threading.Event()
	stop.set()
	assert task(FakeGoose([]), cancel=stop)[0].reason == "cancelled"
	# Goose in its own automatic mode is put into the asking one; where it does not go there, no task begins.
	fake = FakeGoose([], mode="auto")
	assert task(fake)[0].finished and any(method == "session/set_mode" for method, _p in fake.asked)
	fake = FakeGoose([("write", {"path": "a.py", "content": ""})], mode="auto", setsMode=False)
	out, _questions, _steps = task(fake)
	assert out.reason == "mode" and not any(method == "session/prompt" for method, _p in fake.asked)
	# A tool used without asking: the task is stopped.
	assert task(FakeGoose([("write", {"path": "a.py", "content": ""})], asks=False))[0].reason == "mode"
	assert task(FakeGoose([], error="I've reached the maximum number of actions I can do"))[0].reason == "turns"
	assert acp.answer({"options": [{"optionId": "a", "kind": "allow_always"}]}, True) == acp.cancelled()


# --- VisionClaw's tools and its model, on addresses of this computer ---

def _post(port, path, body, headers, wait=0):
	conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
	if wait:
		# What is asked comes a moment after the headers, as on a busy computer.
		data = json.dumps(body).encode()
		conn.putrequest("POST", path)
		for name, value in dict({"Content-Type": "application/json", "Content-Length": str(len(data))}, **headers).items():
			conn.putheader(name, value)
		conn.endheaders()
		time.sleep(wait)
		conn.send(data)
		time.sleep(wait)
	else:
		conn.request("POST", path, json.dumps(body), dict({"Content-Type": "application/json"}, **headers))
	answer = conn.getresponse()
	data = answer.read()
	conn.close()
	return answer.status, data


def served():
	said = []
	server = mcpserve.Server((mcpserve.Tool("tell_user", "Say it", {"text": {"type": "string"}}, lambda form: said.append(form["text"]) or "heard", ("text",)),))
	try:
		address = server.mcpServer()
		headers = {header["name"]: header["value"] for header in address["headers"]}
		port = int(address["url"].split(":")[2].split("/")[0])
		assert address["url"].startswith("http://127.0.0.1:")
		call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "tell_user", "arguments": {"text": "hi"}}}
		assert _post(port, "/mcp", call, {})[0] == 401 and _post(port, "/mcp", call, {}, wait=0.2)[0] == 401 and _post(port, "/other", call, headers, wait=0.2)[0] == 404 and not said
		assert _post(port, "/mcp", call, dict(headers, Origin="http://example.com"))[0] == 403 and not said
		status, data = _post(port, "/mcp", call, headers)
		assert status == 200 and b"heard" in data and said == ["hi"]
		status, data = _post(port, "/mcp", dict(call, params={"name": "tell_user", "arguments": {}}), headers)
		assert b"missing" in data and said == ["hi"]
		assert b"tell_user" in _post(port, "/mcp", {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, headers)[1]
	finally:
		server.close()


def thinking():
	# The model's own thinking has the room it has everywhere in VisionClaw. Found inside NVDA on 2026-12-22: without a limit it
	# thought 6,500 tokens before the first file and filled its whole context within ten questions.
	body = {"messages": [], "chat_template_kwargs": {"a": 1}}
	assert goose.question(body, True, 700) == dict(body, chat_template_kwargs={"a": 1, "enable_thinking": True}, thinking_budget_tokens=700)
	assert goose.question(body, False, 700) == dict(body, chat_template_kwargs={"a": 1, "enable_thinking": False})
	# After an answer that only talked: the file is asked for as a form, without thinking first (tests/test_goose_stuck.py has the rest).
	tools = [{"type": "function", "function": {"name": name}} for name in ("developer__shell", "developer__write", "tell_user")]
	made = goose.onlyTool(goose.question(dict(body, tools=tools), True, 700), goose.WRITE)
	assert made[modelrelay.FORM] == "developer__write" and "tools" not in made and made["response_format"]["json_schema"]["strict"] and "thinking_budget_tokens" not in made and made["chat_template_kwargs"]["enable_thinking"] is False, made
	assert goose.onlyTool(dict(body, tools=tools[:1]), goose.WRITE) == dict(body, tools=tools[:1])
	# A line break where the model meant the sign for one: joined by plain code, and only where all of it is valid afterwards.
	assert goose.mended('def menu():\n\tprint("\n1: Roll\n2: Quit")\n\tx = input(f"\nYour choice {1}: ")\n') == 'def menu():\n\tprint("\\n1: Roll\\n2: Quit")\n\tx = input(f"\\nYour choice {1}: ")\n'
	assert goose.mended("def a():\n\tprint(1)}\n\nif a:\n\ta())\n") == "def a():\n\tprint(1)\n\nif a:\n\ta()\n" and goose.mended("\u00e9 = '\u00fc'}  \n") == "\u00e9 = '\u00fc'\n"
	# A bracket inside a line, or one of the wrong kind, says nothing certain about what was meant.
	assert goose.mended("a = 1) + 2\n") is None and goose.mended("print((1}\n") is None and goose.mended("a = 1}\nb = = 2\n") is None
	assert goose.mended('print("a")\n') is None and goose.mended("print('it\nis')\nx = (\n") is None and goose.mended('print("abc') is None and goose.mended('x = """a\nb"""\n') is None
	place = tempfile.mkdtemp()
	try:
		os.makedirs(os.path.join(place, "in"))
		for name in ("in/a.py", "b.py", "in/c.txt"):
			with open(os.path.join(place, name), "w", encoding="utf-8", newline="") as f:
				f.write("print('a\nb')\n")
		inside = os.path.join(place, "in")
		assert goose.mend(inside, {"path": "a.py"}) and not goose.mend(inside, {"path": "a.py"}) and not goose.mend(inside, {"path": "../b.py"}) and not goose.mend(inside, {"path": "c.txt"}) and not goose.mend(inside, {"path": "none.py"}) and not goose.mend(inside, None)
		with open(os.path.join(inside, "a.py"), encoding="utf-8") as f:
			assert f.read() == "print('a\\nb')\n"
	finally:
		shutil.rmtree(place, ignore_errors=True)
	# Code in an answer is found and never said; a command or two is no code.
	shown = "Here:\n\n```go\npackage main\n\nfunc main() {\n\tx()\n}\n```\n\nRun it with:\n\n```\ngo run .\n```\n"
	assert [word for word, _text in goose.codeIn(shown)] == ["go"] and goose.spoken(shown) == "Run it with:\n\n```\ngo run .\n```"
	assert goose.shownFile(shown, languages.GO)[0] == "main.go" and goose.shownFile(shown, languages.PYTHON) is None and goose.shownFile("```python\na = (\nb\nc\nd\n```", languages.PYTHON) is None
	# A new version of the one file, shown and not written; a piece of it, or one with something left out, is none.
	old = "import wx\n\nclass Game:\n\tdef roll(self):\n\t\tself.label.SetLabel('4')\n\nif __name__ == '__main__':\n\tGame()\n"
	new = old.replace("self.label.SetLabel('4')", "self.field.SetValue('4')\n\t\tself.field.SetFocus()")
	told = "I've analyzed the code and made these improvements:\n\n1. Named it.\n\nHere's the corrected code:\n\n```python\n{}```\n\nIt speaks now."
	assert goose.spoken(told.format(new)) == "I've analyzed the code and made these improvements:\n\n1. Named it.\n\nIt speaks now." and goose.spoken("It has two buttons. Here is the code:\n```python\n" + new + "```") == "It has two buttons."
	assert goose.replacing(told.format(new), "", {"main.py": old}) == ("main.py", new) and goose.newCode(told.format(old), "", {"main.py": old}) == [] and goose.newCode(told.format(new), languages.GO, {"main.py": old}) == []
	for piece in ("def roll(self):\n\tself.field.SetValue('4')\n\tself.field.SetFocus()\n", new.replace("import wx", "# ... the imports are as before"), new.replace("class Game", "class Other"), new.split("if __name__")[0], new + "x = = 1\n"):
		assert goose.replacing(told.format(piece), "", {"main.py": old}) is None and goose.newCode(told.format(piece), "", {"main.py": old}), piece
	assert goose.replacing(told.format(new), "", {"main.py": old, "b.py": "x = 1\n"}) is None and goose.newCode("It prints:\n\n```\nYou rolled 4\nYou rolled 2\nBye\n```", "", {"main.py": old}) == []
	for text in (told, "I added a sound.", "I have now fixed the error.", "The labels have been improved."):
		assert goose.claims(text), text
	for text in ("It works. Press Enter to end it.", "The game rolls a die.", "I ran it and it works.", "I would begin with a window."):
		assert not goose.claims(text), text
	assert goose.changes("add a score") and goose.changes("write a dice game") and not goose.changes("explain the game") and not goose.changes("how does it roll")
	assert llm.thinkRoom(llm.MEDIUM) == 700 and llm.thinkRoom(llm.HIGH) == 1800 and llm.thinkRoom(llm.LOW) == llm.thinkRoom("auto") == 0


def relayed():
	seen = []

	class Engine(http.server.BaseHTTPRequestHandler):
		def log_message(self, *args):
			pass

		def do_POST(self):
			seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
			self.send_response(200)
			self.send_header("Content-Type", "text/event-stream")
			self.end_headers()
			for piece in (b"data: one\n\n", b"data: [DONE]\n\n"):
				self.wfile.write(piece)
				self.wfile.flush()

	engine = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Engine)
	threading.Thread(target=engine.serve_forever, daemon=True).start()
	inside = []

	@contextlib.contextmanager
	def use(_cancel):
		inside.append("in")
		try:
			yield "127.0.0.1", engine.server_address[1]
		finally:
			inside.append("out")

	relay = modelrelay.Relay(use, "secret", change=lambda body: goose.question(body, think=False))
	try:
		question = {"model": "m", "messages": [{"role": "user", "content": "hello"}], "stream": True}
		assert _post(relay.port, modelrelay.PATH, question, {})[0] == 403 and not seen
		assert _post(relay.port, modelrelay.PATH, question, {modelrelay.HEADER: "secret", "Origin": "http://x"})[0] == 403 and not seen
		status, data = _post(relay.port, modelrelay.PATH, question, {modelrelay.HEADER: "secret"})
		assert status == 200 and b"data: one" in data and b"[DONE]" in data, (status, data)
		assert seen[0]["messages"] == question["messages"] and seen[0]["chat_template_kwargs"] == {"enable_thinking": False}
		assert inside == ["in", "out"] and relay.asked == 1
		# The question is taken off the line before it is refused: else Windows breaks the answer off (once in the tests, on 2026-12-23).
		assert _post(relay.port, "/v1/embeddings", question, {modelrelay.HEADER: "secret"}, wait=0.2)[0] == 404
	finally:
		relay.close()
		engine.shutdown()
		engine.server_close()

	# Tried with llama.cpp only: with another engine Goose is told so, and the question is not sent (runtime.serving).
	from visionClaw.claw import enginekinds, runtime
	for ident, wanted in ((enginekinds.LLAMA_ID, True), (enginekinds.JANAS_ID, False)):
		stand = types.SimpleNamespace(
			ensure=lambda role, context, cancel, ident=ident: types.SimpleNamespace(kind=enginekinds.kind(ident), port=1), _use=lambda slot: contextlib.nullcontext(), _slot=lambda role: role)
		try:
			with contextlib.contextmanager(runtime.ModelRuntime.serving.__wrapped__)(stand, "vision") as place:
				assert wanted and place == ("127.0.0.1", 1)
		except RuntimeError as e:
			assert not wanted and "llama.cpp" in str(e)

	@contextlib.contextmanager
	def broken(_cancel):
		raise RuntimeError("no model")
		yield

	relay = modelrelay.Relay(broken, "secret")
	try:
		status, data = _post(relay.port, modelrelay.PATH, {"messages": []}, {modelrelay.HEADER: "secret"})
		assert status >= 500 and relay.problem, (status, data)
	finally:
		relay.close()


def madeUp():
	"""A program written into a folder the model made up belongs into the project. Inside NVDA (2026-12-24) Qwen4 35B A3B wrote one into C:\\Users\\Public\\us_holidays, and the owner was asked to allow it."""
	from visionClaw.claw import madeup
	words = "write a program in Python that says the next five public holidays in the United States, using the library holidays"
	places = madeup.Places(PROJECT, words)
	put = lambda tool, **given: places.put(tool, given)  # noqa: E731
	away = "C:\\Users\\Public\\vc_nowhere"
	assert put("shell", command=f"dir {away}") is None and put("write", path="main.py", content="x") is None and put("write", path=os.path.join(PROJECT, "a", "b.py"), content="x") is None
	assert put("write", path=away + "\\us_holidays.py", content="x") == {"path": "us_holidays.py", "content": "x"}
	# The same folder is the project in everything after it: other files, an edit, a look, and commands, however the path is written.
	assert put("write", path=away + "/test/holidays.py", content="y")["path"] == os.path.join("test", "holidays.py") and put("write", path=away + "\\README.md", content="z")["path"] == "README.md"
	assert put("edit", path=away + "\\us_holidays.py", before="x", after="y")["path"] == "us_holidays.py" and put("tree", path=away)["path"] == "."
	for command, made in (
			(f"New-Item -ItemType Directory -Force -Path {away}\\stub | Out-Null", "New-Item -ItemType Directory -Force -Path .\\stub | Out-Null"),
			(f"python -c \"import sys; sys.path.insert(0, r'{away}'); import us_holidays\"", "python -c \"import sys; sys.path.insert(0, r'.'); import us_holidays\""),
			("python -c \"open('C:\\\\Users\\\\Public\\\\vc_nowhere\\\\a.txt')\"", "python -c \"open('.\\\\a.txt')\""), ("cd /c/users/public/vc_nowhere && ls", "cd . && ls"), ("python C:/Users/Public/vc_nowhere/us_holidays.py", "python ./us_holidays.py")):
		assert put("shell", command=command) == {"command": made}, (command, put("shell", command=command))
	assert put("shell", command=f"dir {away}2") is None and put("shell", command="dir C:\\Users\\Public") is None
	# A file straight in a folder that is there: that file alone, and nothing else in the folder.
	places = madeup.Places(PROJECT, words)
	assert put("write", path="C:\\Windows\\vc_main.py", content="x")["path"] == "vc_main.py" and put("write", path="C:\\Windows\\notes.txt", content="x") is None
	assert put("shell", command="python C:\\Windows\\vc_main.py; dir C:\\Windows") == {"command": "python vc_main.py; dir C:\\Windows"}
	# What the user names is theirs to say and is asked about as before; so is what is no program, a file that is there, and a change outside.
	home = os.path.expanduser("~")
	for said, path in (
			("write a program into C:\\code\\vc_new that counts", "C:\\code\\vc_new\\main.py"), ("write a program and put it on my desktop", os.path.join(home, "Desktop", "vc_x.py")),
			("write a program in Python", "C:\\Windows\\vc_list.txt"), ("write a program in Python", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "README.md")),
			("change my program " + os.path.abspath(__file__), os.path.abspath(__file__))):
		places = madeup.Places(PROJECT, said)
		assert put("write", path=path, content="x") is None and not places.found, (said, path)
	# A program that is there, in a place nobody named, is left as it is: the folder that the first try had made was still there for the second one.
	places = madeup.Places(PROJECT, words)
	assert put("write", path=os.path.abspath(__file__), content="x")["path"] == "test_goose.py" and put("shell", command=f"python {os.path.abspath(__file__)}") == {"command": "python test_goose.py"}
	# With a name of the user that the model made up (Qwen3 14B, the same day): the project's own folder in it, or the one the file is in.
	for path, made in (
			("C:\\Users\\vcnobody\\Documents\\Projects\\" + os.path.basename(PROJECT) + "\\src\\main.py", os.path.join("src", "main.py")), ("C:\\Users\\vcnobody\\Projects\\dice\\main.py", "main.py"),
			("C:\\Users\\vcnobody\\dice\\src\\main.py", os.path.join("src", "main.py"))):
		places = madeup.Places(PROJECT, words)
		assert put("write", path=path, content="x")["path"] == made, (path, places.found)
	places = madeup.Places(PROJECT, words)
	assert put("write", path=away + "\\data\\days.json", content="{}")["path"] == os.path.join("data", "days.json"), "a folder that is not there was made up, whatever comes first"
	places = madeup.Places(PROJECT, words)
	assert put("edit", path=away + "\\a.py", before="x", after="y") is None and places.calls("write", "{no json") == "{no json"
	assert json.loads(places.calls("write", json.dumps({"path": away + "\\\u00e4.py", "content": "\u00e4\n"}))) == {"path": "\u00e4.py", "content": "\u00e4\n"}


def callsPutRight():
	"""The same on the way from the model to Goose, a piece at a time: the fields of a tool are kept until they are whole, and something keeps coming meanwhile."""
	from visionClaw.claw import madeup
	fields = json.dumps({"path": "C:\\Users\\Public\\vc_nowhere\\main.py", "content": "print('one')\n" * 30})
	pieces = [fields[at:at + 40] for at in range(0, len(fields), 40)]
	piece = lambda delta, why=None: {"id": "a", "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": delta, "finish_reason": why}]}  # noqa: E731
	call = lambda number, **function: piece({"tool_calls": [dict({"index": number, "function": function}, **({"id": f"call_{number}", "type": "function"} if "name" in function else {}))]})  # noqa: E731
	for ending in ("tool_calls", "length", None):
		sent = [piece({"content": "Now I write it."}), call(0, name="write", arguments=pieces[0])] + [call(0, arguments=text) for text in pieces[1:]] + [
			call(1, name="shell", arguments='{"command": "python C:/Users/Public/vc_nowhere/main.py"}')] + ([piece({}, ending)] if ending else [])
		answer = io.BytesIO(b"".join(b"data: " + json.dumps(one).encode() + b"\n\n" for one in sent) + b"data: [DONE]\n\n")
		relay = modelrelay.Relay(None, "secret")
		try:
			relay.calls = madeup.Places(PROJECT, "write a program").calls
			out = io.BytesIO()
			# The round is ended by VisionClaw while the answer still comes: what the answer began with holds to its end.
			relay.writes = lambda _characters, relay=relay: setattr(relay, "calls", None)
			relay._stream(answer, out, "")
		finally:
			relay.close()
		got = [json.loads(line[6:]) for line in out.getvalue().decode().splitlines() if line.startswith("data: {")]
		texts, names = {}, {}
		for one in got:
			for part in one["choices"][0]["delta"].get("tool_calls") or ():
				texts[part["index"]] = texts.get(part["index"], "") + (part["function"].get("arguments") or "")
				names.setdefault(part["index"], part["function"].get("name"))
		assert names == {0: "write", 1: "shell"} and len(got) >= len(sent) and b"[DONE]" in out.getvalue(), (ending, names)
		if ending == "length":
			assert texts[0] == fields, "what was cut off is not touched"
		else:
			assert json.loads(texts[0])["path"] == "main.py" and json.loads(texts[0])["content"].count("one") == 30 and json.loads(texts[1]) == {"command": "python ./main.py"}, (ending, texts)
		assert not ending or got[-1]["choices"][0]["finish_reason"] == ending
	# A whole answer, not in pieces.
	whole = {"choices": [{"message": {"content": None, "tool_calls": [{"id": "x", "type": "function", "function": {"name": "write", "arguments": fields}}]}, "finish_reason": "tool_calls"}]}
	made = json.loads(modelrelay.callsIn(json.dumps(whole).encode(), madeup.Places(PROJECT, "write a program").calls))
	assert json.loads(made["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"])["path"] == "main.py" and modelrelay.callsIn(b"no json", lambda *a: 1 / 0) == b"no json"


def longPaths():
	"""A Goose built from newer source names every file with Windows' prefix for long paths (found on 2026-12-24 with a build of the owner's fork, where each file of the project was then
	taken for one outside it and asked about): it is the same place, inside the project or not."""
	base = tempfile.mkdtemp(prefix="vc-prefix-")
	try:
		project = os.path.join(base, "Dice game")
		os.makedirs(project)
		open(os.path.join(project, "there.py"), "w").close()
		real = os.path.realpath(project)
		for name in ("dice.py", "there.py", os.path.join("sub", "new.py")):
			assert goose.placed("\\\\?\\" + os.path.join(real, name), project) == goose.placed(os.path.join(project, name), project) == (os.path.join(real, name), True, name), name
		assert goose.placed("\\\\?\\C:\\Windows\\win.ini", project)[1:] == (False, "C:\\Windows\\win.ini")
		assert goose._withoutPrefix("\\\\?\\UNC\\server\\share\\a.txt") == "\\\\server\\share\\a.txt" and goose._withoutPrefix("\\\\?\\Volume{1}\\a") == "\\\\?\\Volume{1}\\a" and goose._withoutPrefix("dice.py") == "dice.py"
		# So a new file of the project passes as one of the project's, and is said by its name.
		judged = goose.judge(goose.WRITE, {"path": "\\\\?\\" + os.path.join(real, "dice.py"), "content": "print(1)\n"}, project, check=None)
		assert judged.answer == goose.ALLOW and judged.step == "Goose is writing the new file dice.py, 1 line.", (judged.answer, judged.step)
		# And a file it wrote is mended where it is, also named that way.
		with open(os.path.join(project, "dice.py"), "w", encoding="utf-8", newline="") as f:
			f.write("print('\nYou rolled')\n".replace("\\n", "\n"))
		assert goose.mend(project, {"path": "\\\\?\\" + os.path.join(real, "dice.py")}) and compile(open(os.path.join(project, "dice.py"), encoding="utf-8").read(), "dice.py", "exec")
	finally:
		shutil.rmtree(base)


# How many of the 12 held-out wordings about a newer Goose were read as written at their first run, on 2026-12-24.
UPDATE_HELD_AT_FIRST = 12


def newer():
	"""A newer Goose looked for on GitHub, from the fork or the original project (the owner, 2026-12-24): the two pages and the one server that may be asked, what a release there must look
	like, how it stands to the Goose that is here, and the old one kept until the new one is proved. This fails when a source, its file or a server changes."""
	import json
	import zipfile
	assert goosefork.SOURCES == {
		"fork": {"repo": "joshknnd1982/goose", "asset": "Goose-win32-x64-accessible.zip", "tag": r"accessible-(\d+(?:\.\d+){1,3})-(\d+)",
			"called": "the fork of Josh Kennedy, who makes VisionClaw, which puts accessibility first"},
		"original": {"repo": "aaif-goose/goose", "asset": "Goose-win32-x64.zip", "tag": r"v(\d+(?:\.\d+){1,3})", "called": "the original Goose project of the Agentic AI Foundation"}}
	assert goosefork.API_HOSTS == ("api.github.com",) and goosefork.TOPS == ("Goose", "dist-windows") and goosefork.latestUrl("original") == "https://api.github.com/repos/aaif-goose/goose/releases/latest"

	def said(source, tag, **more):
		about = goosefork.SOURCES[source]
		return json.dumps(dict({"tag_name": tag, "published_at": "2026-12-17T17:58:54Z", "assets": [{
			"name": about["asset"], "size": 237395743, "digest": "sha256:59e7e5483018217b337b8ecae84fce885b258c4c5a4886634e824ad1a1e39831",
			"browser_download_url": f"https://github.com/{about['repo']}/releases/download/{tag}/{about['asset']}"}]}, **more))

	# As GitHub's own answers were on 2026-12-24.
	found = goosefork.newest(said("original", "v1.64.0"), "original")
	assert found == {"from": "original", "source": "aaif-goose/goose", "release": "v1.64.0", "version": "1.64.0", "build": 0, "size": 237395743,
		"sha256": "59e7e5483018217b337b8ecae84fce885b258c4c5a4886634e824ad1a1e39831", "url": "https://github.com/aaif-goose/goose/releases/download/v1.64.0/Goose-win32-x64.zip", "published": "2026-12-17"}, found
	fork = goosefork.newest(said("fork", "accessible-1.64.0-2"), "fork")
	assert (fork["version"], fork["build"], fork["from"]) == ("1.64.0", 2, "fork")
	for text, source in ((said("original", "v1.65.0-rc1"), "original"), (said("original", "v1.65.0", draft=True), "original"), (said("fork", "v1.64.0"), "fork"), (said("original", "accessible-1.64.0-1"), "original"), ("[]", "fork"), ("", "fork")):
		try:
			goosefork.newest(text, source)
			raise AssertionError(text)
		except goosefork.ForkError:
			pass
	# Against the Goose that is here: its version first, then where it is from, then the fork's own count.
	here = {"version": "1.64.0", "release": "accessible-1.64.0-1", "from": "fork"}
	for release, source, version, kept, wanted in (
			("accessible-1.64.0-1", "fork", "1.64.0", here, goosefork.SAME), ("accessible-1.64.0-2", "fork", "1.64.0", here, goosefork.NEWER), ("accessible-1.65.0-1", "fork", "1.64.0", here, goosefork.NEWER),
			("accessible-1.63.0-4", "fork", "1.64.0", here, goosefork.OLDER), ("v1.64.0", "original", "1.64.0", here, goosefork.OTHER), ("v1.64.0", "original", "1.64.0", {}, goosefork.SAME),
			("accessible-1.64.0-1", "fork", "1.64.0", {}, goosefork.OTHER), ("v1.64.1", "original", "1.64.0", here, goosefork.NEWER), ("v1.9.0", "original", "1.64.0", {}, goosefork.OLDER),
			("v1.64.0", "original", "", {}, goosefork.NEWER), ("v1.64.0", "original", "1.64.0", {"from": "original", "release": "v1.64.0"}, goosefork.SAME)):
		assert goosefork.against(goosefork.newest(said(source, release), source), version, kept) == wanted, (release, version, kept)
	# The wordings, written before the code was changed: the development set whole, the held-out one no worse than at its first run.
	with open(os.path.join(harness.ROOT, "tests", "eval", "goose-update.json"), encoding="utf-8") as f:
		wordings = json.load(f)["wordings"]
	goose.setState(True, goose.ASK_ME, [("C:/p/Garden", {"name": "Garden"}), ("C:/p/Dice", {"name": "Dice"})])
	try:
		right = {"dev": 0, "held": 0}
		for item in wordings:
			job = "update" if goose.jobOf(item["say"]) == goose.UPDATE else "none"
			right[item["set"]] += job == item["job"] and (job != "update" or (goosefork.sourceSaid(item["say"]) or "none") == item["source"])
		assert right["dev"] == sum(item["set"] == "dev" for item in wordings) and right["held"] >= UPDATE_HELD_AT_FIRST, right
	finally:
		goose.setState(False)
	assert goosefork.sourceSaid("update Goose from the fork or the original") == "" and goosefork.sourceSaid("update Goose") == ""
	# The original project's zip has its files in another folder; two folders in one zip, or another folder, are refused.
	base = tempfile.mkdtemp(prefix="vc-newer-")
	path, place = os.path.join(base, "g.zip"), os.path.join(base, "Goose")
	for tops, fine in ((("dist-windows",), True), (("Goose", "dist-windows"), False), (("goose-new",), False)):
		with zipfile.ZipFile(path, "w") as archive:
			for top in tops:
				archive.writestr(top + "/resources/bin/goose.exe", b"new")
				archive.writestr(top + "/Goose.exe", b"window")
		shutil.rmtree(place + goosefork.NEW, ignore_errors=True)
		try:
			goosefork.unpack(path, place + goosefork.NEW)
			assert fine and os.path.isfile(os.path.join(place + goosefork.NEW, goosefork.PROGRAM)), tops
		except goosefork.ForkError:
			assert not fine, tops
	# Kept beside the new one, put back, or let go: only folders of VisionClaw's own names beside Goose's.
	shutil.rmtree(place + goosefork.NEW, ignore_errors=True)
	for folder, held in ((place, "old"), (place + goosefork.NEW, "new")):
		os.makedirs(folder)
		with open(os.path.join(folder, "which.txt"), "w") as f:
			f.write(held)
	which = lambda: open(os.path.join(place, "which.txt")).read()  # noqa: E731
	goosefork.put(place + goosefork.NEW, place, keep=True)
	assert which() == "new" and os.path.isdir(place + goosefork.OLD) and goosefork.folderBytes(place) == 3
	assert goosefork.back(place) and which() == "old" and sorted(os.listdir(base)) == ["Goose", "g.zip"] and not goosefork.back(place)
	os.makedirs(place + goosefork.NEW)
	goosefork.put(place + goosefork.NEW, place, keep=True)
	goosefork.dropOld(place)
	assert sorted(os.listdir(base)) == ["Goose", "g.zip"] and not os.path.exists(os.path.join(place, "which.txt"))
	shutil.rmtree(base)
	# The questions: what is here, both pages, and that nothing is downloaded before a second yes; the facts of the release, and that nobody at VisionClaw read it.
	look = goosefork.lookQuestion("1.64.0", here)
	assert look.startswith("Goose 1.64.0 is on this computer, from github.com/joshknnd1982/goose. Look on GitHub for a newer one?") and "nothing is sent but the request" in look and "github.com/aaif-goose/goose" in look
	asked = goosefork.updateQuestion(found, "1.63.0", {}, goosefork.NEWER, "C:\\Goose", "1.64.0", 606766238, byInstaller=True, tests=False)
	assert "Replace Goose 1.63.0 by Goose 1.64.0? It is the release v1.64.0 of 2026-12-17 of github.com/aaif-goose/goose" in asked and "a download of 226 MB" in asked and "the one there now takes 579 MB" in asked, asked
	assert "nobody at VisionClaw has read or tried this release" in asked and "winget uninstalls it once the new one has been unpacked and has started, so VisionClaw cannot put it back" in asked and "not who made it" in asked


def forked():
	"""Goose from the owner's fork: the one file that may be downloaded, what is taken out of it, and how it is put in Goose's place."""
	import zipfile
	fork = goosefork.FORK
	assert (fork["url"], fork["size"], fork["sha256"], fork["version"]) == (
		"https://github.com/joshknnd1982/goose/releases/download/accessible-1.64.0-1/Goose-win32-x64-accessible.zip", 243855594, "b7dbc17270ffb4fa12f193e07944ffede45e8c35a49d289bdb0f1292b93b9f14", "1.64.0")
	assert goosefork.HOSTS == ("github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com")
	asked = goosefork.question(gitHere=False, broken=True)
	for fact in ("1.64.0", "github.com/joshknnd1982/goose", "233 MB", "579 MB", "screen reader", "Apache License 2.0", "not signed", "does not start is taken away", "models.dev", "no other", "remove Goose", "Git"):
		assert fact in asked, (fact, asked)
	base = os.path.join(folder, "forked")
	os.makedirs(base)
	path, new, place = os.path.join(base, "g.zip"), os.path.join(base, "Goose" + goosefork.NEW), os.path.join(base, "Goose")
	def packed(*names):
		with zipfile.ZipFile(path, "w") as archive:
			for name in names:
				archive.writestr(name, name)
	program = "Goose/resources/bin/goose.exe"
	for bad in ("other.txt", "Goose/../x", "../Goose/x", "Goose/C:/x", "Goose/x:y"):
		packed(program, bad)
		try:
			goosefork.unpack(path, new)
			raise AssertionError(bad)
		except goosefork.ForkError:
			assert not os.path.exists(new), bad
	packed("Goose/readme.txt")
	try:
		goosefork.unpack(path, new)
		raise AssertionError("no program in it")
	except goosefork.ForkError:
		pass
	packed(program, "Goose/Goose.exe", "Goose/locales/en.pak")
	told = []
	goosefork.unpack(path, new, None, lambda done, whole: told.append((done, whole)))
	assert told[-1][0] == told[-1][1] and os.path.isfile(os.path.join(new, "locales", "en.pak"))
	# What was there goes only once the new one is in its place; where it is in use, all stays as it was.
	os.makedirs(place)
	with open(os.path.join(place, "old.txt"), "w") as held:
		kept, goosefork.HOLD_SECONDS = goosefork.HOLD_SECONDS, 0.1
		try:
			goosefork.put(new, place)
			raise AssertionError("it was in use")
		except goosefork.ForkError as e:
			assert "Close Goose's window" in str(e) and os.path.isfile(os.path.join(place, "old.txt")) and os.path.isdir(new)
		finally:
			goosefork.HOLD_SECONDS = kept
		held.write("x")
	goosefork.put(new, place)
	assert os.path.isfile(os.path.join(place, goosefork.PROGRAM)) and not os.path.exists(os.path.join(place, "old.txt")) and sorted(os.listdir(base)) == ["Goose", "g.zip"]
	stop = threading.Event()
	stop.set()
	try:
		goosefork.unpack(path, new, stop)
		raise AssertionError("it was stopped")
	except goosefork.Stopped:
		pass
	goosefork.takeAway(place)
	assert not os.path.exists(place) and not os.path.exists(place + goosefork.OLD)
	shutil.rmtree(base)
	newer()
	longPaths()
	# A request for a program goes to Goose also where it is missing and can be set up here, unless the user chose that only naming it counts.
	for ready, can, offer, wanted in ((True, False, goose.ASK_ME, True), (False, True, goose.ASK_ME, True), (False, False, goose.ASK_ME, False), (False, True, goose.NAMED, False)):
		goose.setState(ready, offer, can=can)
		assert (goose.jobOf("write a dice game in Python") == goose.TASK) == wanted and goose.takes() == wanted, (ready, can, offer)
	goose.setState(False)


def changed():
	"""A change of a program that is there: what asks for one, which file it is about, and what a model is told that looked for a file that is not there. Found inside NVDA on 2026-12-24."""
	for what in ("make it say the kilometers too", "it crashes when I press Calculate", "the sound is too loud", "add a high score to my snake project", "run it and fix what fails", "i want it to speak faster"):
		assert goose.toBeChanged(what), what
	for what in ("run the tests", "why does it crash", "test it", "look at the rolls in it", "explain how it keeps the score", "publish it", "how do I add a score", "build it"):
		assert not goose.toBeChanged(what), what
	for what, inIt in (("add a hint button", True), ("say it in weeks too", True), ("write tests for it", False), ("add a readme", False), ("put the words into a separate file", False), ("write it in C#", False), ("make the profile page bigger", True)):
		assert goose.inItsFile(what) == inIt, what
	texts = {"new.py": "print(1)\n", "score.py": "def highScore():\n\tpass\n", "sound.py": "def beep():\n\tpass\n"}
	assert goose.likely("show the high score first", texts) == "score.py" and goose.likely("beep when a sound ends", texts) == "sound.py" and goose.likely("make it nicer", texts) == "new.py" and goose.likely("x", {}) == ""
	assert "```\nprint(1)\n```" in goose.isNow({"new.py": "print(1)\n"}) and goose.isNow(texts) == goose.isNow({}) == goose.isNow({"a.py": "x = 1\n" * 4000}) == "" and "new.py, score.py, sound.py. Read" in goose.theFiles(texts)
	# What Goose and PowerShell say where a file is not there; a program that misses a file of its own data is not meant, nor what was found.
	told = lambda text: goose.explained({"messages": [{"role": "tool", "tool_call_id": "a", "content": text}]}, lambda ident: f"told {ident}")["messages"][0]["content"].endswith("\n\ntold a")  # noqa: E731
	assert told("Failed to read C:\\p\\C.2026.py: The system cannot find the file specified. (os error 2)") and told("Get-Content : Cannot find path 'C:\\p\\a.py' because it does not exist.") and told(
		"python: can't open file 'C:\\p\\a.py': [Errno 2] No such file or directory")
	assert not told("FileNotFoundError: [Errno 2] No such file or directory: 'scores.json'") and not told("Edited a.py (1 lines -> 2 lines)")
	assert goose.explained({"messages": [{"role": "tool", "content": "Failed to read a.py: The system cannot find the file specified."}]})["messages"][0]["content"].endswith("specified.")
	assert "a.py, src/b.py. Use one of these names" in goose.filesHere({"a.py": "x", "src\\b.py": "y"}) and "no program file in this folder yet" in goose.filesHere({}) and "x = 1" not in goose.filesHere({"a.py": "x = 1"}, whole=False)
	# What the real model said at the end, and others: the user is not sent to look for anything.
	for answer in ("The file C.2026.122411190005.py cannot be found at the specified path.", "Let me know if you want to check for the file manually.", "Would you like me to add it?", "Please check that wxPython is there."):
		assert goose.handsBack(answer), answer
	for answer in ("It already says the kilometers, in the second field.", "I found no error in it: the file is read when it opens."):
		assert not goose.handsBack(answer), answer
	one = "def far():\n\tpass\n\n\nclass Window:\n\tpass\n"
	assert goose.lostParts("a.py", one, "def far():\n\tpass\n").endswith("put back: Window was missing from it.") and goose.lostParts("a.py", one, "x = 1").endswith("Window, far were missing from it.") and goose.lostParts("a.py", one, "x = (").endswith("put back.")
	assert goose.unchanged(1).startswith("Nothing was changed: your program is as it was. Goose's model was asked once and") and "asked 3 times" in goose.unchanged(3) and planning.outcome(types.SimpleNamespace(steps=[types.SimpleNamespace(result=goose.unchanged(2), status="done")])) is False


try:
	# python tests/test_goose.py judged tasks: only the parts named, for working on one of them. Without a name, every part.
	for part in (sources, words, judged, settings, kept, tasks, served, thinking, relayed, madeUp, callsPutRight, forked, changed):
		if sys.argv[1:] and part.__name__ not in sys.argv[1:]:
			continue
		part()
		print(f"{part.__name__}: OK")
finally:
	shutil.rmtree(folder, ignore_errors=True)
print("OK")
