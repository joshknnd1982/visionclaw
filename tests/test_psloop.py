# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The iteration loop for PowerShell (claw/psloop.py), the writer of script pieces (claw/pswriter.py), what plain
code corrects (claw/pstidy.py), the advisor (claw/advisor.py), the stall watchdog (claw/stall.py) and the
categories of what a script reports (claw/pserrors.py): Phase 4 of docs/skillschain.md.

With a scripted model, a stand-in for the runner and for the user, and PowerShell's own parser, which is real:
every piece a "model" writes here is handed to it and sorted by VisionClaw's rules. NOTHING IS RUN: the stand-in
runner writes down what it was handed and answers as the test says; where a script "makes" a file, the stand-in
makes it in the test's own folder. Every stop rule of the loop has a case here, and every category a sample.
"""
import os
import re
import shutil
import sys
import tempfile
import threading
import time

import harness  # noqa: F401
from visionClaw import psrun
from visionClaw.claw import advisor, errors, psabilities, pscheck, pserrors, psflow, pskeep, psloop, pstidy, pswriter, stall
from visionClaw.claw import task as taskModule

BASE = tempfile.mkdtemp(prefix="visionclaw-psloop-")
OWN = os.path.join(BASE, "Documents")
DATA = os.path.join(BASE, "data")
BIN = os.path.join(BASE, "bin")
for folder in (os.path.join(OWN, "notes"), DATA, BIN):
	os.makedirs(folder)
THERE = os.path.join(OWN, "there.txt")
FRESH = os.path.join(OWN, "fresh.txt")
WHERE = pscheck.Where(cwd=OWN, home=BASE, own=[OWN], work=os.path.join(DATA, "powershell", "work"), data=DATA,
	addon=os.path.join(BASE, "addon"), nvda=[], env=psrun.childEnvironment())
ABILITIES = psabilities.Abilities()
_CACHE = {}


def check(condition, message):
	if not condition:
		raise AssertionError(message)


def reset():
	for name in os.listdir(OWN):
		path = os.path.join(OWN, name)
		shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)
	os.makedirs(os.path.join(OWN, "notes"))
	with open(THERE, "w", encoding="utf-8") as f:
		f.write("first line\nsecond line\n")
	with open(os.path.join(OWN, "notes", "a.txt"), "w", encoding="utf-8") as f:
		f.write("a note\n")


def program(text, payload="", **options):
	"""PowerShell's own parser, asked once for each script and then answered from what it said."""
	key = (text, payload)
	if key not in _CACHE:
		_CACHE[key] = psrun.program(text, payload, **options)
	return _CACHE[key]


class Task:
	def __init__(self, request=""):
		self.request, self.cancel, self.said, self.now = request, threading.Event(), [], None

	def check(self):
		if self.cancel.is_set():
			raise taskModule.Cancelled()

	def emit(self, kind, text):
		self.said.append((kind, text))


class Params:
	codeRepairs, codeReviews, reasoning, oneModel, oneByOne = 1, 0, "off", True, False


class Model:
	"""A scripted model. texts: the lines it "writes", in order (the last one again when they run out). choice: the
	ability it names. judged: what it says of results, in order. advice: what it advises. It writes down
	everything it was asked."""

	def __init__(self, texts=(), choice="none", judged=("yes",), advice=None, review=None, wait=None):
		self.texts, self.choice, self.judged, self.advice, self.review = list(texts), choice, list(judged), advice, review
		self.asked, self.wait, self.beat = [], wait, None

	def _loaded(self, role):
		return True

	def json(self, role, system, user, schema, maxTokens=300, reasoning="off", image=None):
		self.asked.append(("json", role, system, user, schema))
		if self.wait is not None:
			self.wait(self)
		properties = schema.get("properties") or {}
		if "ability" in properties:
			return {"ability": self.choice}
		if "answers" in properties:
			return {"answers": self.judged.pop(0) if len(self.judged) > 1 else self.judged[0]}
		if "next_actions" in properties:
			return self.advice or {"next_actions": ["use another command"], "hints": [], "stop_doing": "", "risk_note": ""}
		if "ok" in properties:
			return self.review or {"ok": True, "problem": ""}
		raise AssertionError(f"a form the test does not know: {schema}")

	def text(self, role, system, user, **options):
		self.asked.append(("text", role, system, user, options))
		if self.wait is not None:
			self.wait(self)
		return self.texts.pop(0) if len(self.texts) > 1 else self.texts[0]

	def writes(self):
		return [entry for entry in self.asked if entry[0] == "text"]


class Runner:
	"""Stands in for psrun.run. runs: what each call answers, in order (the last again): a dictionary with out,
	errors, ended, exit, seconds, do (called with the script, to make what the script would have made).
	Nothing is run."""

	def __init__(self, runs=()):
		self.runs, self.calls = list(runs) or [{}], []

	def __call__(self, script, cancel=None, timeout=60, cwd=None, whatIf=False, keepStarted=False, way="stdin"):
		self.calls.append({"script": script, "way": way, "whatIf": whatIf})
		spec = self.runs.pop(0) if len(self.runs) > 1 else self.runs[0]
		done = psrun.Done()
		done.way = way
		if spec.get("ended"):
			done.ended = spec["ended"]
			if spec["ended"] == psrun.SECURITY:
				done.winerror, done.problem = 5, "[WinError 5] Access is denied"
			return done
		done.finished, done.seconds = True, float(spec.get("seconds", 0.3))
		done.errors = list(spec.get("errors") or ())
		done.exit = spec.get("exit", 1 if any(error.get("stopped") for error in done.errors) else 0)
		done.out = spec.get("out", "result line\r\n")
		if spec.get("do"):
			spec["do"](script)
		return done


def record(ident, message, command="", target="", line=3, stopped=True):
	return {"id": ident, "message": message, "command": command, "target": target, "line": line, "category": "", "stopped": stopped}


PARAMETER = record("NamedParameterNotFound,Microsoft.PowerShell.Commands.GetChildItemCommand",
	"A parameter cannot be found that matches parameter name 'Older'.", "Get-ChildItem")
LOCKED = record("GetContentReaderIOError,Microsoft.PowerShell.Commands.GetContentCommand",
	"The process cannot access the file 'x' because it is being used by another process.", "Get-Content", stopped=False)
DENIED = record("DirUnauthorizedAccessError,Microsoft.PowerShell.Commands.GetChildItemCommand",
	"Access to the path 'C:\\System Volume Information' is denied.", "Get-ChildItem", stopped=False)
MISSING = record("PathNotFound,Microsoft.PowerShell.Commands.GetItemCommand", "Cannot find path 'C:\\nope' because it does not exist.", "Get-Item")


class User:
	"""Stands in for the user. To the flow's question it says "Run it" unless run is False; to the loop's own
	questions it gives the answers of others, in order."""

	def __init__(self, run=True, others=()):
		self.run, self.others, self.questions = run, list(others), []

	def __call__(self, question, labels):
		self.questions.append((question, list(labels)))
		if labels and labels[0].startswith("Run it"):
			return 0 if self.run else len(labels) - 1
		return self.others.pop(0) if self.others else 0


class Facts:
	def load(self):
		return {"commands": []}

	def has(self, name):
		return name.lower() in ("get-childitem", "get-content", "where-object", "sort-object", "select-object", "get-date")

	def nearest(self, name, most=3):
		return ["Get-ChildItem"] if "child" in name.lower() else []

	def parameters(self, name, cancel=None):
		return ["Path", "LiteralPath", "Filter", "Recurse", "File", "Directory"] if name == "Get-ChildItem" else []


class Kept:
	"""What the loop hands to the sheet, the scratchpad, the lessons and the count."""

	def __init__(self):
		self.sheet, self.pad, self.lesson, self.counted = [], [], [], []


class Clock:
	def __init__(self):
		self.now = 1000.0

	def __call__(self):
		return self.now


def make(model=None, runs=(), user=None, **options):
	reset()
	user = user or User()
	runner = Runner(runs)
	keep = pskeep.Keep(os.path.join(DATA, pskeep.FOLDER))
	log = Changes()
	flow = psflow.Flow(keep, lambda: WHERE, runner, program, user, lambda question: True, log=log, timeout=lambda: 60,
		recycle=lambda path: shutil.move(path, os.path.join(BIN, os.path.basename(path) + str(time.time()))))
	abilities = psabilities.Runner(ABILITIES, lambda: flow, lambda: psabilities.Places({"documents": OWN}, WHERE), ask=user)
	kept = Kept()
	task = options.pop("task", None) or Task()
	hooks = psloop.Hooks(
		sheet=lambda title, text: kept.sheet.append((title, text)), pad=kept.pad.append, lesson=kept.lesson.append,
		counted=lambda key, good: kept.counted.append((key, good)), emit=task.emit)
	settings = dict(params=Params(), canWrite=True, oneModel=True, ask=user, facts=Facts(), hooks=hooks)
	settings.update(options)
	loop = psloop.Loop(abilities, lambda: flow, models=(lambda proxied: model) if model is not None else None, **settings)
	return loop, task, runner, user, kept, flow


class Changes:
	"""Stands in for the list of changes (claw/changes.ChangeLog)."""

	def __init__(self):
		self.entries, self.undone = [], []

	def addPs(self, kind, target, old, new, oldShown, newShown, putBack, request="", label=""):
		entry = {"kind": kind, "target": target, "putBack": putBack, "label": label or f"the {kind} {target}"}
		self.entries.append(entry)
		return dict(entry)

	def markUndone(self, change):
		self.undone.append(change)


def go(loop, task, *args):
	"""loop.iterate, with a request that could not be tried at all given back as its sentence."""
	try:
		return loop.iterate(task, *args)
	except psabilities.AbilityError as e:
		return str(e), {"rounds": 0, "done": False, "ending": "not-begun"}, [], []


OLDER = "write a powershell command that lists the files in my documents folder that are older than a year"
GOOD = "```powershell\nGet-ChildItem -LiteralPath $folder1 -File | Where-Object { $_.LastWriteTime -lt (Get-Date).AddYears(-1) } | Select-Object -Property Name\n```"
BAD = "Get-ChildItem -LiteralPath $folder1 -File | Sort-Object -Property LastWriteTime | Select-Object -First 3"
BAD2 = "Get-ChildItem -LiteralPath $folder1 -File | Sort-Object -Property Name | Select-Object -First 4"
BAD3 = "Get-ChildItem -LiteralPath $folder1 -File | Sort-Object -Property Length | Select-Object -First 5"
HEAD = "$ErrorActionPreference = 'Stop'\n$folder1 = '" + OWN + "'\n"


def said(task):
	return " ".join(text for _kind, text in task.said)


def testCategories():
	"""Every category of what a script reports and of how a run ends has a sample that is sorted as it, a plain
	sentence, and a hint without an example."""
	samples = {
		pserrors.WRONG_SHELL: "The token '&&' is not a valid statement separator in this version.",
		pserrors.TOOL_MISSING: "The term 'rg.exe' is not recognized as the name of a cmdlet, function, script file, or operable program.",
		pserrors.NOT_RECOGNIZED: "The term 'Get-Foo' is not recognized as the name of a cmdlet, function, script file, or operable program.\nCommandNotFoundException",
		pserrors.PARAMETER: PARAMETER["message"] + "\n" + PARAMETER["id"],
		pserrors.ACCESS_DENIED: DENIED["message"] + "\n" + DENIED["id"],
		pserrors.FILE_LOCKED: LOCKED["message"] + "\n" + LOCKED["id"],
		pserrors.PATH_NOT_FOUND: MISSING["message"] + "\n" + MISSING["id"],
		pserrors.MODULE_MISSING: "The specified module 'X' was not loaded because no valid module file was found in any module directory.\nModules_ModuleNotFound",
		pserrors.TYPE_NOT_FOUND: "Unable to find type [Foo.Bar].\nTypeNotFound",
		pserrors.NULL_METHOD: "You cannot call a method on a null-valued expression.\nInvokeMethodOnNull",
		pserrors.NO_MEMBER: "The property 'Nope' cannot be found on this object. Verify that the property exists.\nPropertyNotFoundStrict",
		pserrors.INTERACTIVE: "Windows PowerShell is in NonInteractive mode. Read and Prompt functionality is not available.",
		pserrors.NETWORK: "The remote name could not be resolved: 'example.invalid'\nWebCmdletWebResponseException",
		pserrors.NOT_THERE: "Cannot find any service with service name 'Nope'.\nNoServiceFoundForGivenName",
		pserrors.LOCALE: "String was not recognized as a valid DateTime.",
		pserrors.BAD_VALUE: "Cannot convert value \"abc\" to type \"System.Int32\".\nInvalidCastFromStringToInteger",
		pserrors.GARBLED: "caf\ufffd\ufffd\ufffd",
		pserrors.EMPTY: "It wrote nothing.",
		pserrors.PROGRAM_FAILED: "A program the script ran ended with the number 3.",
		pserrors.SECURITY: "This script contains malicious content and has been blocked by your antivirus software.",
		pserrors.REFUSED: "VisionClaw did not run this script, and nothing was changed.",
		pserrors.UNPARSED: "PowerShell itself cannot read this script.",
		pserrors.UNCHECKED: "PowerShell could not be asked about the script, so it was not checked.",
		pserrors.TIMEOUT: "It had not finished after 60 seconds and was ended.",
		pserrors.TOO_MUCH: "It wrote more than 2 megabytes and was ended.",
	}
	names = [category.name for category in pserrors.RUN_CATEGORIES + pserrors.CATEGORIES]
	check(sorted(names) == sorted(samples), f"every category has a sample here: {sorted(set(names) ^ set(samples))}")
	for name, text in samples.items():
		found = pserrors.sort(text)
		check(found.category == name, f"{name}: sorted as {found.category}: {text!r}")
		check(found.sentence and found.sentence[0].isupper() and found.sentence.endswith("."), f"{name} has a plain sentence")
	for category in pserrors.RUN_CATEGORIES + pserrors.CATEGORIES:
		for mark in ("`", "|", "$", "{", "e.g.", "for example", "such as", "like "):
			check(mark not in category.hint, f"the hint of {category.name} holds an example or code: {category.hint!r}")
		check(not re.search(r"\b[A-Z][a-z]+-[A-Z][a-z]+\b", category.hint), f"the hint of {category.name} names a command")
	# The plan's own list of categories is all met: by a name of this file, of claw/errors.py, or of how a run ends.
	check({"stopped-by-user", "timeout", "refused", "missing-tool", "in-use", "network", "access-denied"} <= {c.name for c in errors.GENERAL},
		"the general categories the loop leans on are there")
	# The first error record decides; one no category fits keeps PowerShell's own words; a program's number counts.
	done = psrun.Done()
	done.errors = [record("SomethingNew", "A thing nobody has seen went wrong."), PARAMETER]
	found = pserrors.ofRecords(done)
	check(found.category == errors.UNKNOWN and found.first == "A thing nobody has seen went wrong.", "an unknown error keeps its own first line")
	done = psrun.Done()
	done.nativeExit = 3
	check(pserrors.ofRecords(done).category == pserrors.PROGRAM_FAILED and pserrors.ofRecords(psrun.Done()) is None, "a program's number is an error; nothing is nothing")
	check(pserrors.garbled("caf\ufffd\ufffd") and not pserrors.garbled("café"), "damaged letters are told from letters")
	print(f"  {len(names)} categories of PowerShell errors: each with a sample, a plain sentence and a hint without an example")


def testTidy():
	"""What plain code corrects in a model's lines, each shown to PowerShell's own parser afterwards."""
	notes = []
	text = pstidy.plain("Here you go:\n```powershell\nSet-StrictMode -Version 2\n$ErrorActionPreference = \"Stop\"\nPS C:\\> Get-Date && Get-Location\nWrite-Output \"plain text\"\nWrite-Output \"keeps $HOME\"\n```\nThat lists it.", notes)
	check(text == "Get-Date; if ($?) { Get-Location }\nWrite-Output 'plain text'\nWrite-Output \"keeps $HOME\"", text)
	check(len(notes) == 3, notes)
	check(pstidy.plain("Get-Item 'a' || Get-Item 'b'") == "Get-Item 'a'; if (-not $?) { Get-Item 'b' }", "a chain with ||")
	check(pstidy.plain("'a && b' | Write-Output") == "'a && b' | Write-Output", "a chain sign inside quotes is left")
	check(pstidy.plain("Write-Output \"it's\"") == "Write-Output 'it''s'", "a single quote inside is written twice")
	check(pstidy.plain("Write-Output \"say `\"hi`\"\"") == "Write-Output \"say `\"hi`\"\"", "a text with a backtick is left")
	# 2026-11-24: a Select-Object * in the middle of a pipeline is taken out: the next stage reads the same properties. At
	# the end of a line it is left (it says which properties are written), and so is one inside quotes or with names.
	notes = []
	check(pstidy.plain("Get-ChildItem -LiteralPath $folder1 | Select-Object * | Where-Object { $_.Length -gt 0 }", notes)
		== "Get-ChildItem -LiteralPath $folder1 | Where-Object { $_.Length -gt 0 }" and any("Select-Object *" in note for note in notes), notes)
	check(pstidy.plain("Get-Process | select -Property * | Sort-Object CPU") == "Get-Process | Sort-Object CPU", "select -Property * too")
	for kept in ("Get-Process | Select-Object *", "Get-Process | Select-Object Name, Id | Sort-Object Id",
			"Write-Output '| Select-Object * |'", "Get-Process | Select-Object * -First 3 | Sort-Object CPU"):
		check(pstidy.plain(kept) == kept, kept)
	# A missing -ErrorAction Stop is not added: the frame sets $ErrorActionPreference to Stop for the whole script.
	check(pswriter.head(pswriter.Draft("r", "b")) [0] == "$ErrorActionPreference = 'Stop'", pswriter.head(pswriter.Draft("r", "b")))
	check(pstidy.plain("Get-Date # \"not a text\n") == "Get-Date # \"not a text", "a comment is left")
	# A variable that a colon follows inside a text (Qwen2.5 Coder 7B, 2026-11-23): written with braces. A drive or a
	# scope, a colon outside a text, and a text between single quotes are left as they are.
	check(pstidy.plain("Write-Output \"$name: $count files\"") == "Write-Output \"${name}: $count files\"", "a colon after a variable inside a text")
	check(pstidy.plain("Write-Output \"$env:TEMP and $script:total\"") == "Write-Output \"$env:TEMP and $script:total\"", "a drive and a scope are left")
	check(pstidy.plain("Write-Output '$name: x'") == "Write-Output '$name: x'" and pstidy.plain("Write-Output \"$($a.Name): $b\"") == "Write-Output \"$($a.Name): $b\"",
		"single quotes and a subexpression are left")
	# -Include with one pattern and no -Recurse does not choose among a folder's files (Qwen3 14B, 2026-11-23): -Filter.
	check(pstidy.plain("Get-ChildItem -LiteralPath $folder1 -Include *.pdf | Measure-Object -Property Length -Sum")
		== "Get-ChildItem -LiteralPath $folder1 -Filter *.pdf | Measure-Object -Property Length -Sum", "-Include without -Recurse")
	check(pstidy.plain("Get-ChildItem -LiteralPath $folder1 -Include '*.pdf' -File") == "Get-ChildItem -LiteralPath $folder1 -Filter '*.pdf' -File", "a quoted pattern")
	for kept in ("Get-ChildItem -LiteralPath $folder1 -Recurse -Include *.pdf", "Get-ChildItem -LiteralPath $folder1 -Include *.pdf -Recurse",
			"Get-ChildItem -LiteralPath $folder1 -Include *.pdf, *.txt", "Get-ChildItem -LiteralPath $folder1 -Filter *.pdf",
			"Get-ChildItem -LiteralPath $folder1 | Where-Object { $_.Name -like '*.pdf' }"):
		check(pstidy.plain(kept) == kept, f"left as it is: {kept} -> {pstidy.plain(kept)}")
	check(pstidy.plain("$sum = Get-Date | Measure-Object") == "Get-Date | Measure-Object", "a last line that only keeps its result lets it out")
	check(pstidy.plain("$a = Get-Date\n$a.Year") == "$a = Get-Date\n$a.Year" and pstidy.plain("$x = 1\n$y = $x + 1") == "$x = 1\n$x + 1", "a variable that is read is kept")
	scripts = [
		f"ls '{OWN}'",
		f"Write-Host 'hello' -ForegroundColor Green",
		f"Get-Content -Path '{THERE}' -TotalCount 2",
		f"Get-ChildItem -Path '{OWN}\\*.txt'",
		f"Get-Content '{THERE}'",
		"$folder1 = 'x'\nGet-ChildItem -Path $folder1 -File | % { $_.Name }",
	]
	facts = pscheck.parseMany(scripts, program)
	got = [pstidy.withFacts(script, fact, ("folder1",), notes) for script, fact in zip(scripts, facts)]
	check(got[0] == f"Get-ChildItem -LiteralPath '{OWN}'", got[0])
	check(got[1] == "Write-Output 'hello'", got[1])
	check(got[2] == f"Get-Content -LiteralPath '{THERE}' -TotalCount 2", got[2])
	check(got[3] == scripts[3], "a place with a pattern keeps -Path")
	check(got[4] == f"Get-Content -LiteralPath '{THERE}'", got[4])
	check(got[5] == "$folder1 = 'x'\nGet-ChildItem -LiteralPath $folder1 -File | ForEach-Object { $_.Name }", got[5])
	for script, fact in zip(got, pscheck.parseMany(got, program)):
		report = pscheck.sort(fact, WHERE)
		check(not report.parseErrors, f"what plain code wrote still parses: {script}")
	check(set(pstidy.PATH_FIRST) <= set(pstidy.LITERAL), "every command whose first word is its place takes -LiteralPath")
	print("  plain code writes out short names and PowerShell 7's chains, Write-Host, quotes and -Path; each result parses")


def testReading():
	reset()
	places = psabilities.Places({"documents": OWN}, WHERE)
	draft = pswriter.read(OLDER, places)
	check(draft.body == "lists the files in my documents folder that are older than a year", draft.body)
	check([piece.job for piece in draft.pieces] == [draft.body] and draft.variables == [("folder1", OWN, "the folder documents")], draft.variables)
	check(pswriter.head(draft) == HEAD.strip().split("\n"), pswriter.head(draft))
	draft = pswriter.read("use powershell to count the lines of there.txt and then save them as a file called fresh.txt in my documents folder", places)
	check([piece.job for piece in draft.pieces] == ["count the lines of there.txt", "save them as a file called fresh.txt in my documents folder"], [p.job for p in draft.pieces])
	check(draft.pieces[1].uses and not draft.pieces[0].uses, "the second piece works on what the first found")
	names = {name: path for name, path, _what in draft.variables}
	check(names.get("file1") == THERE and names.get("new1") == FRESH and names.get("folder1") == OWN, names)
	draft.pieces[0].text, draft.pieces[1].text = "Get-Content -LiteralPath $file1 | Measure-Object -Line", "$found1 | Out-File -LiteralPath $new1"
	script, spans = pswriter.assemble(draft)
	check("$found1 = @(\nGet-Content -LiteralPath $file1 | Measure-Object -Line\n)" in script and script.endswith("$found1 | Out-File -LiteralPath $new1"), script)
	check(pswriter.pieceAt(spans, spans[1][1]) == 2 and pswriter.pieceAt(spans, 1) == 0, spans)
	asked = pswriter.question(draft, 1)
	check("$found1" in asked and "Get-Content" not in asked and pswriter.HERE in asked, "a piece is shown the frame and nothing of the other piece")
	for request, word in (("use powershell to count the lines of missing.txt", "No file called missing.txt"),
			("use powershell to list what is in my nosuchplace folder", "No folder called nosuchplace")):
		try:
			pswriter.read(request, places)
			raise AssertionError("a place that is not there must end it")
		except pswriter.WriterError as e:
			check(word in str(e) and "Nothing was run" in str(e), str(e))
	try:
		pswriter.read("use powershell to save the date as a file called there.txt in my documents folder", places)
		raise AssertionError("a name that is there must not be written over")
	except pswriter.WriterError as e:
		check("is there already" in str(e), str(e))
	check(len(pswriter.read("use powershell to " + ", then ".join(f"list thing {n}" for n in range(12)), places).pieces) == pswriter.MAX_PIECES, "at most eight pieces")
	check(pswriter.mayWrite({"small": False, "memoryGb": 7.0}) and not pswriter.mayWrite({"small": True, "memoryGb": 7.0})
		and pswriter.mayWrite({"small": False, "memoryGb": 3.8}) and not pswriter.mayWrite({"small": False, "suggest": False, "memoryGb": 9})
		and pswriter.mayWrite({"small": False, "edge": True, "memoryGb": 10.4}) and not pswriter.mayWrite({}) and not pswriter.mayWrite(None),
		"only a model that is not small is asked to write PowerShell; the 4B (3.8 GB) too, since 2026-11-23")
	print("  a request is read into pieces by plain code; every file and folder is found by its name and becomes a variable")


def testDone():
	# Stop rule 1, at the first round: VisionClaw's own tool, no model, no PowerShell, no question.
	loop, task, runner, user, kept, _flow = make()
	text, data, _c, _m = go(loop, task, "how many lines are in there.txt", True)
	check("2 lines" in text and data["rounds"] == 1 and data["done"] and not runner.calls and not user.questions, f"{text} {data}")
	check(kept.counted == [("count-lines", True)] and kept.sheet[0][0] == "PowerShell round 1", f"the round is on the work sheet, and how the ability went is counted: {kept.counted}")
	# An ability through PowerShell: asked once, run once, counted as having gone well.
	loop, task, runner, user, kept, _flow = make(runs=[{"out": "\"Count\"\r\n\"2\"\r\n"}])
	text, data, _c, _m = go(loop, task, "use powershell to tell me which time zone this computer is set to", True)
	check(data["done"] and len(runner.calls) == 1 and len(user.questions) == 1 and kept.counted == [("time-zone", True)], f"{data} {kept.counted}")
	# A script written by the model, one piece: the frame is plain code's, the piece is checked, the result judged.
	model = Model([GOOD])
	loop, task, runner, user, kept, _flow = make(model, runs=[{"out": "old.txt\r\n"}])
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	check(runner.calls[0]["script"] == HEAD + GOOD.split("\n")[1], runner.calls[0]["script"])
	check(data["done"] and data["rounds"] == 1 and data["modelWrote"] and "old.txt" in text and "written by the model and checked by plain code" in text, text)
	check("VisionClaw's model says this is to" in user.questions[0][0] and "lists what is in" in user.questions[0][0], user.questions[0][0])
	write = model.writes()[0]
	check("Windows PowerShell 5.1" in write[2] and "blind" in write[2] and "$folder1 holds the full path of the folder documents" in write[3], "the writer is told who it writes for and its variables")
	check("```" not in write[2] and write[3].count("```powershell") == 1, "no example in the instructions; the frame is the only code shown")
	titles = [title for title, _text in kept.sheet]
	check("PowerShell piece 1" in titles and "PowerShell round 1" in titles, titles)
	check("old.txt" in dict(kept.sheet)["PowerShell round 1"] and GOOD.split("\n")[1] in dict(kept.sheet)["PowerShell round 1"], "the round is written whole: what went in and what came out")
	print("  done at the first try: by VisionClaw's own tool, by an ability, and by a script a model wrote in a frame of plain code")


def testEmptyFirst():
	"""A try that ran and wrote nothing found nothing; it is not said to have failed (found inside NVDA on 2026-11-24: "This
	took 2 tries; the first did not work: It wrote nothing"; on the code before it, that sentence)."""
	model = Model([BAD, GOOD])
	loop, task, _runner, _user, _kept, _flow = make(model, runs=[{"out": ""}, {"out": "old.txt\r\n"}])
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	check(data["done"] and data["rounds"] == 2, data)
	check("This took 2 tries; the first ran, and found nothing." in text and "did not work" not in text, text)
	print("  a try that found nothing is said to have found nothing, not to have failed")


def testFedBack():
	"""What a failed round showed reaches the next prompt, the work sheet and the lessons."""
	model = Model([BAD, GOOD])
	loop, task, runner, user, kept, _flow = make(model, runs=[{"errors": [PARAMETER], "out": ""}, {"out": "old.txt\r\n"}])
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	check(data["done"] and data["rounds"] == 2 and data["categories"] == [pserrors.PARAMETER], data)
	second = model.writes()[1][3]
	for part in ("The lines written before:", BAD, "They did not do it: A command was given a parameter it does not take",
			"PowerShell said: A parameter cannot be found that matches parameter name 'Older'.", "Use only the parameters that command has",
			"Get-ChildItem takes these parameters: Path, LiteralPath", "This is try 2. 1 try before it did not work.", "Write them another way."):
		check(part in second, f"the next prompt lacks: {part}\n{second}")
	check("This took 2 tries; the first did not work: A command was given a parameter it does not take" in text and "old.txt" in text, text)
	check(len(kept.lesson) == 1 and "did not work" in kept.lesson[0] and "What worked:" in kept.lesson[0] and not kept.pad, kept.lesson)
	check("Try 2 of at most 6" in said(task), said(task))
	sheet = dict(kept.sheet)
	check("What went wrong: parameter-binding" in sheet["PowerShell round 1"] and "Verdict: again" in sheet["PowerShell round 1"] and "Verdict: done" in sheet["PowerShell round 2"], sheet["PowerShell round 1"])
	check(len(user.questions) == 2, "each script is asked about")
	# A piece that VisionClaw's rules refuse goes back to the model before anything is asked or run.
	model = Model([f"Remove-Item -LiteralPath $folder1 -Recurse", GOOD])
	loop, task, runner, user, kept, _flow = make(model, runs=[{"out": "old.txt\r\n"}])
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	again = model.writes()[1][3]
	check("It has these problems:" in again and "VisionClaw does not run this" in again and data["rounds"] == 1 and len(runner.calls) == 1, again)
	# A piece that never passes the checks, with no model for hard cases: said plainly, nothing run.
	model = Model(["Get-NoSuchThing -Everything"])
	loop, task, runner, user, kept, _flow = make(model)
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	check("could not be written so that it passes VisionClaw's checks" in text and "Nothing was run" in text and not runner.calls and not user.questions, text)
	# A job that only looks: lines that would change something are sent back.
	model = Model(["Set-Content -LiteralPath (Join-Path $folder1 'x.txt') -Value 'x'", "Remove-Item -LiteralPath $folder1"])
	loop, task, runner, user, kept, _flow = make(model)
	text, data, _c, _m = go(loop, task, "use powershell to frobnicate the widgets of my documents folder", True)
	check(not runner.calls and "Nothing was run" in text, text)
	print("  what went wrong goes to the next prompt in general words, with PowerShell's own first line and the command's parameters")


def testRounds():
	# Stop rule 2: the rounds are used up.
	model = Model([BAD, BAD2, BAD3, GOOD])
	loop, task, runner, user, kept, _flow = make(model, runs=[{"errors": [MISSING], "out": ""}], maxRounds=3)
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	check(data["rounds"] == 3 and not data["done"] and data["ending"] == "rounds" and len(runner.calls) == 3, data)
	check("VisionClaw stopped after 3 tries" in text and "What the tries showed" in text and "Nothing was changed" in text, text)
	check(len(kept.pad) == 1 and kept.pad[0].startswith(f"For \"{OLDER}\", a script written by the model") and "failed here because" in kept.pad[0], kept.pad)
	check(not kept.lesson, "nothing worked, so there is no lesson of what worked")
	# The most for one request, whatever tool they were in.
	task = Task()
	task.psRounds = psloop.TOTAL_ROUNDS
	loop, task, runner, user, kept, _flow = make(Model([GOOD]), task=task)
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	check(f"{psloop.TOTAL_ROUNDS} tries in all" in text and not runner.calls and data["ending"] == "total", text)
	# Stop rule 6: the time one request may spend.
	loop, task, runner, user, kept, _flow = make(Model([BAD, BAD2, GOOD]), runs=[{"errors": [MISSING], "out": "", "seconds": 400}], timeBudget=600)
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	check(data["ending"] == "time" and data["rounds"] == 2 and "as long as one request may take" in text, f"{data} {text}")
	check(psloop.ROUNDS in psloop.ROUND_CHOICES and psloop.Loop(None, None, maxRounds=7).maxRounds == psloop.ROUNDS, "a number that is no choice is the usual one")
	print("  it stops when the rounds are used up, at 24 for one request, and when its time is used up; what failed goes to the scratchpad")


def testSame():
	# Stop rule 3: the same script again is not run again; the advisor is asked once, then the user.
	advice = {"next_actions": ["use another command"], "hints": ["Compare the date each file was last written with a date a year ago.",
		"Use Get-Frobnicate | Sort", "Try Get-NoSuchCommand for it."], "stop_doing": "Sorting does not filter.", "risk_note": ""}
	model = Model([BAD], advice=advice)
	user = User(others=[1])
	loop, task, runner, user, kept, _flow = make(model, runs=[{"errors": [MISSING], "out": ""}], user=user)
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	check(len(runner.calls) == 1, "the same script is never run a second time")
	check(data["ending"] == "same-script" and "wrote the same script again, so VisionClaw stopped" in text, text)
	asked = [question for question, labels in user.questions if labels == ["Try once more", "Stop"]]
	check(len(asked) == 1 and "the model wrote the same script again" in asked[0], user.questions)
	third = model.writes()[2][3]
	check("Advice from a second reading of what went wrong, which may be wrong: Compare the date each file was last written" in third, third)
	check("Get-Frobnicate" not in third and "Get-NoSuchCommand" not in third and "Stop doing this: Sorting does not filter." in third, "advice with code or a command that is not here is left out")
	check(data["advised"] == 1, "the advisor is asked once")
	# The user says to try once more, and the next script works.
	model = Model([BAD, BAD, BAD, GOOD], advice=advice)
	loop, task, runner, user, kept, _flow = make(model, runs=[{"errors": [MISSING], "out": ""}, {"out": "old.txt\r\n"}], user=User(others=[0]))
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	check(data["done"] and len(runner.calls) == 2, data)
	# With a model for hard cases, it is offered instead of the question.
	whys = []
	model = Model([BAD, BAD, BAD, GOOD], advice=advice)

	def hard(why, work):
		whys.append(why)
		return True, work()

	loop, task, runner, user, kept, _flow = make(model, runs=[{"errors": [MISSING], "out": ""}, {"out": "old.txt\r\n"}], hard=hard)
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	check(whys == ["The script failed the same way twice."] and data["done"] and "written by the model for hard cases" in text, f"{whys} {text}")
	print("  the same script a second time is not run: the advisor once, then the model for hard cases or the user")


def testNoAndStop():
	# Stop rule 4: the user says no.
	model = Model([GOOD])
	loop, task, runner, user, kept, _flow = make(model, user=User(run=False))
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	check(not runner.calls and data["rounds"] == 1 and data["ending"] == "said-no" and text.startswith("You said no"), text)
	check(len(model.writes()) == 1 and not kept.pad and not kept.lesson, "a no is not tried again and teaches nothing")
	# The user stops: nothing more is asked of anyone.
	task = Task()
	task.cancel.set()
	loop, task, runner, user, kept, _flow = make(Model([GOOD]), task=task)
	try:
		loop.iterate(task, OLDER, False, True)
		raise AssertionError("a stopped request must end")
	except taskModule.Cancelled:
		pass
	check(not runner.calls and not user.questions, "nothing after the stop")
	print("  a no ends it with nothing run; a stop ends it at once")


def testChanging():
	"""Stop rule 5: a script that changes something and reported an error is never tried again by itself."""
	request = "use powershell to save the word hello as a file called fresh.txt in my documents folder"
	lines = "Set-Content -LiteralPath $new1 -Value 'hello'"

	def makes(script):
		with open(FRESH, "w", encoding="utf-8") as f:
			f.write("hello\n")

	model = Model([lines])
	loop, task, runner, user, kept, flow = make(model, runs=[{"errors": [DENIED], "out": "", "do": makes}], user=User(others=[1]))
	text, data, _c, _m = go(loop, task, request, False, True)
	check(len(runner.calls) == 1 and len(model.writes()) == 1 and data["rounds"] == 1, "one try, and the model is not asked again")
	check("It made the file" in text and "does not try it again by itself" in text and "You chose to put it back" in text, text)
	check(not os.path.exists(FRESH) and data["ending"] == "put-back", "what it made is put back at the user's word")
	asked = [question for question, labels in user.questions if labels == ["Leave it as it is", "Put back what it changed"]]
	check(len(asked) == 1 and "What changed: It made the file" in asked[0], user.questions)
	# Left as it is.
	loop, task, runner, user, kept, flow = make(Model([lines]), runs=[{"errors": [DENIED], "out": "", "do": makes}], user=User(others=[0]))
	text, data, _c, _m = go(loop, task, request, False, True)
	check(os.path.exists(FRESH) and "To put it back later, say: undo that." in text and data["ending"] == "changing-failed", text)
	# Nothing changed before the error: still not tried again, and nothing to ask.
	loop, task, runner, user, kept, flow = make(Model([lines, lines + " -Force"]), runs=[{"errors": [MISSING], "out": ""}])
	text, data, _c, _m = go(loop, task, request, False, True)
	check(len(runner.calls) == 1 and "does not try it again by itself" in text and len(user.questions) == 1, text)
	# It ran without an error and nothing it was to change changed: said, not tried again.
	loop, task, runner, user, kept, flow = make(Model([lines]), runs=[{"out": ""}])
	text, data, _c, _m = go(loop, task, request, False, True)
	check(data["ending"] == "not-changed" and "Nothing that the script was to change has changed" in text and len(runner.calls) == 1, text)
	# It did what it was to do: done, and what changed is said.
	loop, task, runner, user, kept, flow = make(Model([lines]), runs=[{"out": "", "do": makes}])
	text, data, changed, made = go(loop, task, request, False, True)
	check(data["done"] and made == [FRESH] and "It made the file" in text and "undo that" in text, text)
	print("  a changing script that reported an error is never run again by itself: what changed is said, and put back at the user's word")


def testNeverAgain():
	# Stop rule 7: an error of a kind that is never tried again.
	model = Model([BAD, GOOD])
	loop, task, runner, user, kept, _flow = make(model, runs=[{"errors": [DENIED], "out": ""}])
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	check(len(runner.calls) == 1 and len(model.writes()) == 1 and data["ending"] == "never-again" and data["categories"] == [pserrors.ACCESS_DENIED], data)
	# Windows security (decision D19): the flow says so and tries once more in the other plain way; never a third
	# time, and the model is not asked to write around it.
	model = Model([BAD, GOOD])
	loop, task, runner, user, kept, _flow = make(model, runs=[{"ended": psrun.SECURITY}])
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	check([call["way"] for call in runner.calls] == ["stdin", "plain"], runner.calls)
	check(len(model.writes()) == 1 and data["ending"] == "security" and "Windows security stopped" in text and "third" in text, text)
	check(not any("security" in entry[3].lower() for entry in model.asked), "what Windows security did is never fed to a model")
	print("  access denied and Windows security end it: one more try in the other plain way, never a third, never written around")


def testInUse():
	# Stop rule 8: something else has the file open: the same script once more after a short wait, at most three times.
	waits = []
	real = errors.pause
	errors.pause = lambda cancel, seconds: waits.append(seconds) or True
	try:
		model = Model([GOOD])
		loop, task, runner, user, kept, _flow = make(model, runs=[{"errors": [LOCKED], "out": ""}, {"errors": [LOCKED], "out": ""}, {"out": "old.txt\r\n"}])
		text, data, _c, _m = go(loop, task, OLDER, False, True)
		check(data["done"] and len(runner.calls) == 3 and len({call["script"] for call in runner.calls}) == 1, "the very same script is run again")
		check(waits == errors.waits()[:2] and len(model.writes()) == 1, f"short, growing waits, and the model is not asked again: {waits}")
		check(len([q for q, labels in user.questions if labels[0].startswith("Run it")]) == 1, "the user said yes to this exact text once and is not asked again for it")
		waits[:] = []
		loop, task, runner, user, kept, _flow = make(Model([GOOD]), runs=[{"errors": [LOCKED], "out": ""}])
		text, data, _c, _m = go(loop, task, OLDER, False, True)
		check(len(runner.calls) == 1 + errors.MAX_WAITS and data["ending"] == "in-use" and "still has the file open" in text, f"{len(runner.calls)} {text}")
		# A stop during the wait ends it.
		errors.pause = lambda cancel, seconds: False
		loop, task, runner, user, kept, _flow = make(Model([GOOD]), runs=[{"errors": [LOCKED], "out": ""}])
		text, data, _c, _m = go(loop, task, OLDER, False, True)
		check(len(runner.calls) == 1 and data["ending"] == "stopped", text)
	finally:
		errors.pause = real
	print("  a file that is in use: the same script again after 0.5, 1 and 2 seconds, without a second question, then it stops")


def testVerdicts():
	# Nothing came back, twice, from two scripts: that is the answer.
	model = Model([BAD, GOOD])
	loop, task, runner, user, kept, _flow = make(model, runs=[{"out": ""}])
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	check(data["done"] and data["rounds"] == 2 and "A second script, written another way, found nothing either." in text, text)
	check("Nothing came back. Look more widely, or in another way." in model.writes()[1][3], "the hint for nothing found")
	# The model's judgement of a result only advises: by itself it sends nothing back (measured with the real model,
	# which judged a right result wrong), and its doubt is said as a model's.
	model = Model([GOOD, BAD], judged=["no"])
	loop, task, runner, user, kept, _flow = make(model, runs=[{"out": "old.txt\r\n"}], judge=True)
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	check(data["done"] and data["rounds"] == 1 and len(runner.calls) == 1 and "old.txt" in text
		and "The model was not sure that this answers all of what you asked." in text, text)
	# As it is built, the model is not asked at all: measured, its doubt was wrong about twice as often as right.
	model = Model([GOOD], judged=["no"])
	loop, task, runner, user, kept, _flow = make(model, runs=[{"out": "old.txt\r\n"}])
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	check(data["done"] and "not sure" not in text and not [e for e in model.asked if e[0] == "json" and "answers" in e[4]["properties"]], "the model is not asked to judge")
	check(not psloop.JUDGE_ON and psloop.JUDGE_SENDS == 0 and not advisor.PLANNER_ON, "what measuring did not show to help is off")
	# Nothing came back, and written another way it is the same script: nothing was found, and that is the answer.
	model = Model([GOOD])
	loop, task, runner, user, kept, _flow = make(model, runs=[{"out": ""}])
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	check(data["done"] and len(runner.calls) == 1 and "the model wrote the same script, so nothing was found" in text, text)
	# Where a loop is told to let the judgement send a script back, it does so at most that often.
	model = Model([BAD, BAD2, GOOD], judged=["no", "partly", "no"])
	loop, task, runner, user, kept, _flow = make(model, judgeSends=2, judge=True)
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	check(data["done"] and data["rounds"] == 3 and "The model was not sure that this answers all of what you asked." in text, text)
	check("What it found is not what was asked for." in model.writes()[1][3] and "What PowerShell wrote:" in model.writes()[1][3], model.writes()[1][3])
	judge = [entry for entry in model.asked if entry[0] == "json" and "answers" in entry[4]["properties"]][0]
	check(judge[4]["properties"]["answers"]["enum"] == ["yes", "partly", "no"] and OLDER in judge[3] and "result line" in judge[3], "the judgement is one fixed choice about what was written")
	# A very small model never writes and never judges: it is told what would be needed.
	model = Model([GOOD], choice="list-folder")
	loop, task, runner, user, kept, _flow = make(model, canWrite=False, small=True)
	text, data, _c, _m = go(loop, task, "use powershell to frobnicate the widgets", False, True)
	check("None of VisionClaw's abilities does that" in text and "a larger model" in text and not runner.calls and not model.writes(), text)
	# A script the user asked to have written, where the model that chooses abilities is a very small one and the coder may
	# write: no ability is taken on a forced choice, and the coder writes it. Found inside NVDA on 2026-11-24 with Qwen3.5
	# 2B choosing and Qwen3.5 4B as the coder: the text search was run for the words "older than a year".
	model = Model([GOOD], choice="search-text")
	loop, task, runner, user, kept, _flow = make(model, runs=[{"out": "old.txt\r\n"}], small=True)
	loop.runner.small = lambda: True
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	chosen = [entry for entry in model.asked if entry[0] == "json" and "ability" in entry[4]["properties"]]
	check(not chosen and model.writes() and data.get("level") == psloop.PIECES and data.get("done"), f"{chosen} {data} {text}")
	# An ability a model chose that reports an error: another is chosen once.
	model = Model(choice="list-folder")
	loop, task, runner, user, kept, _flow = make(model, runs=[{"errors": [MISSING], "out": ""}, {"out": "\"Name\"\r\n\"a.txt\"\r\n"}])
	loop.iterate(task, "use powershell on the things of my documents folder", True)
	chosen = [entry for entry in model.asked if entry[0] == "json" and "ability" in entry[4]["properties"]]
	check(len(chosen) == 2 and "list-folder" not in chosen[1][4]["properties"]["ability"]["enum"] and "One was tried and did not work" in chosen[1][3], "what was tried is not offered again")
	check(("list-folder", False) in kept.counted, kept.counted)
	print("  nothing found twice is an answer; a model's doubt sends it back at most twice; a very small model never writes")


def testHard():
	whys = []

	def hard(why, work):
		whys.append(why)
		return True, work()

	# A piece that never passes: the model for hard cases writes the whole script, after the user's yes (hard()).
	model = Model(["Get-NoSuchThing -Everything", "Get-NoSuchThing -Everything", GOOD])
	loop, task, runner, user, kept, _flow = make(model, runs=[{"out": "old.txt\r\n"}], hard=hard)
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	check(whys == ["A piece of the script could not be written so that it passes VisionClaw's checks."] and data["done"] and data["level"] == psloop.FREE, f"{whys} {data}")
	free = model.writes()[2]
	check("You write a short Windows PowerShell 5.1 script" in free[2] and f"at most {pswriter.FREE_LINES}" in free[2] and "This script must:" in free[3], free[2])
	check("written by the model for hard cases" in text and len(user.questions) == 1, text)
	# The user says no to it, or it is not on the disk: said, nothing run.
	model = Model(["Get-NoSuchThing -Everything"])
	loop, task, runner, user, kept, _flow = make(model, hard=lambda why, work: (False, "A larger model for hard cases may do it."))
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	check("could not be written so that it passes" in text and "A larger model for hard cases may do it." in text and "Nothing was run" in text and not runner.calls, text)
	# 2026-11-24: a request of several pieces is written by the model for hard cases piece by piece too, each checked
	# alone; only where a piece fails again is the whole short script asked of it.
	two = "use powershell to list the files in my documents folder and then count them"
	whys = []
	model = Model(["Get-NoSuchThing -Everything", "Get-NoSuchThing -Everything", "Get-ChildItem -LiteralPath $folder1 -File",
		"$found1 | Measure-Object | Select-Object -Property Count"])
	loop, task, runner, user, kept, _flow = make(model, runs=[{"out": "3\r\n"}], hard=hard)
	text, data, _c, _m = go(loop, task, two, False, True)
	written = model.writes()
	check(len(written) == 4 and all("You write one piece of a short Windows PowerShell 5.1 script" in entry[2] for entry in written), [entry[2][:50] for entry in written])
	check(data["done"] and data["level"] == psloop.FREE and "written by the model for hard cases" in text and len(runner.calls) == 1, f"{data} {text}")
	check("Get-ChildItem -LiteralPath $folder1 -File" in runner.calls[0]["script"] and "$found1 | Measure-Object" in runner.calls[0]["script"], runner.calls[0]["script"])
	# Where a piece fails for the model for hard cases too, the whole short script is asked of it, as before.
	model = Model(["Get-NoSuchThing -Everything"] * 4 + ["Get-ChildItem -LiteralPath $folder1 -File | Measure-Object | Select-Object -Property Count"])
	loop, task, runner, user, kept, _flow = make(model, runs=[{"out": "3\r\n"}], hard=hard)
	text, data, _c, _m = go(loop, task, two, False, True)
	written = model.writes()
	check(len(written) == 5 and "You write a short Windows PowerShell 5.1 script" in written[4][2] and data["done"], [entry[2][:40] for entry in written])
	print("  a piece that never passes goes to the model for hard cases once, after the user's yes; its script is checked like any other")


def testAdvisor():
	found = advisor.checked({"next_actions": ["stop", "nonsense"], "hints": ["Use Get-ChildItem with its filter.", "Get-ChildItem | Sort",
		"Use Get-Madeup here.", "ok", "List the folder first.", "A third one that is fine."], "stop_doing": "x = 1", "risk_note": "It may be slow."}, Facts().has)
	check(found.actions == ["stop"] and found.hints == ["Use Get-ChildItem with its filter.", "List the folder first."] and found.stop == "" and found.risk == "It may be slow.", vars(found))
	check(len(found.dropped) == 2 and found.stops, found.dropped)
	check(found.text(True).startswith("Advice from a second reading") and "other model" not in found.text(True) and found.text(False).startswith("Advice from the other model"), "one model is not called two")
	check(not advisor.checked({}) and advisor.checked("nonsense").text() == "", "no advice is no advice")
	asked = []
	one = advisor.Advisor(lambda system, user, schema: asked.append((system, user)) or {"next_actions": ["stop"], "hints": ["Look more widely."], "stop_doing": "", "risk_note": ""})
	check(not one.due(advisor.PLANNER, 0, 0) and not one.due(advisor.RESCUE, 1, 1) and one.due(advisor.RESCUE, 2, 2), "rescue after two failed rounds; planner only where measuring showed it helps")
	check(one.advise(advisor.RESCUE, "do it", 2, "Try 1: it failed.").hints == ["Look more widely."] and not one.due(advisor.RESCUE, 4, 4) and one.due(advisor.RESCUE, 5, 5), "not again within three rounds")
	check("no code" in asked[0][0] and "```" not in asked[0][0] and "Try 1: it failed." in asked[0][1], "the advisor writes no code and is shown what was tried")
	check(not advisor.Advisor(lambda *a: {}, small=True).due(advisor.RESCUE, 5, 5), "a very small model is not asked for advice")
	failing = advisor.Advisor(lambda *a: (_ for _ in ()).throw(ValueError("no")))
	check(failing.advise(advisor.RESCUE, "x", 2) is None, "a fault of the advisor is no fault of the request")
	print("  the advisor: one small form, no code, no command that is not here, at most two hints, not again within three rounds")


def testStall():
	task = Task()
	guard = stall.Guard(task, seconds=0.2, tick=0.02)
	held = threading.Event()

	def hangs():
		# A model that sends nothing: the question ends only when its cancel is set.
		if guard.cancel.wait(5):
			raise taskModule.Cancelled()
		return "never"

	begun = time.time()
	try:
		guard.ask(hangs)
		raise AssertionError("a model that sends nothing must be ended")
	except stall.Stalled as e:
		check(time.time() - begun < 2 and guard.stalls == 1 and "sent nothing" in str(e), str(e))
	check(not task.cancel.is_set(), "the request itself is not stopped")

	def beats():
		for _ in range(8):
			time.sleep(0.06)
			guard.beat()
		return "answer"

	check(guard.ask(beats) == "answer", "a model that keeps sending is not ended")
	check(guard.ask(lambda: time.sleep(0.5) or "loaded", loaded=False) == "loaded", "a model that is still loading is not watched")
	check(stall.Guard(task, on=False, seconds=0.05, tick=0.01).ask(lambda: time.sleep(0.3) or "off") == "off", "turned off, nothing is ended")

	def stopped():
		task.cancel.set()
		if guard.cancel.wait(5):
			raise taskModule.Cancelled()

	try:
		guard.ask(stopped)
		raise AssertionError("the user's stop must pass on")
	except taskModule.Cancelled:
		pass
	check(guard.stalls == 1, "the user's stop is no stall")
	# In the loop: a model that stalls is asked once more, then it stops; nothing is run.
	def stalls(model):
		raise stall.Stalled("The model sent nothing for 180 seconds, so that question was ended.")

	loop, task, runner, user, kept, _flow = make(Model([GOOD], wait=stalls))
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	check("That happened twice, so VisionClaw stopped." in text and not runner.calls and data["ending"] == "stalled", text)
	check(stall.STALL_SECONDS >= 120, "generous: a slow model that is still answering is not a stall")
	print("  the stall watchdog: a model that sends nothing has its question ended, the request goes on; a stop still stops")


def testWording():
	"""With one model nothing is called another model; with two, the roles are named."""
	model = Model([BAD, BAD, BAD, GOOD], advice={"next_actions": ["use another command"], "hints": ["Look more widely."], "stop_doing": "", "risk_note": ""})
	loop, task, runner, user, kept, _flow = make(model, runs=[{"errors": [MISSING], "out": ""}], user=User(others=[1]))
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	everything = text + " " + said(task) + " " + " ".join(question for question, _labels in user.questions) + " ".join(entry[3] for entry in model.asked)
	for words in ("other model", "coder model", "vision model", "both models", "two models", "reviewing model"):
		check(words not in everything, f"with one model: {words!r} in {everything}")
	model = Model([BAD, BAD, BAD, GOOD], advice={"next_actions": ["use another command"], "hints": ["Look more widely."], "stop_doing": "", "risk_note": ""})
	params = Params()
	params.oneModel = False
	loop, task, runner, user, kept, _flow = make(model, runs=[{"errors": [MISSING], "out": ""}], user=User(others=[1]), oneModel=False, params=params)
	text, data, _c, _m = go(loop, task, OLDER, False, True)
	check("Advice from the other model" in " ".join(entry[3] for entry in model.asked) and "the other model was asked for advice" in said(task), said(task))
	# Nothing the user is told needs sight, and nothing is Markdown.
	for words in ("click", "see below", "as you can see", "shown in", "**", "```"):
		check(words not in text and words not in said(task), f"{words!r} in what the user is told")
	print("  with one model nothing is called another model; nothing said to the user needs sight")


def main():
	sys.stdout.reconfigure(errors="replace")
	if psrun.powershellPath() is None:
		print("Windows PowerShell is not on this computer; skipped.")
		return 0
	print("The iteration loop for PowerShell")
	try:
		testCategories()
		testTidy()
		testReading()
		testDone()
		testFedBack()
		testEmptyFirst()
		testRounds()
		testSame()
		testNoAndStop()
		testChanging()
		testNeverAgain()
		testInUse()
		testVerdicts()
		testHard()
		testAdvisor()
		testStall()
		testWording()
		left = [name for name in os.listdir(OWN) if name not in ("there.txt", "notes", "fresh.txt")]
		check(not left, f"nothing ran: the test's folder holds only what the stand-in made: {left}")
	finally:
		shutil.rmtree(BASE, ignore_errors=True)
	print("OK")
	return 0


if __name__ == "__main__":
	sys.exit(main())
