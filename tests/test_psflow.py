# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""One PowerShell script from being handed over to having run, with the user's final say (claw/psflow.py), and
what is kept of runs (claw/pskeep.py): checked, sorted, asked, backed up, run, read back, recorded, undone.

THE RUNNER IS A STAND-IN: no script is run here. Where a script would make or change a file, the stand-in does
that in the test's own temporary folder, so that reading back, the list of changes and "undo that" can be
tested. The registry is a stand-in too. PowerShell's own parser is asked for real, which runs nothing.
Skipped with a clear message where Windows PowerShell is not on the computer.

  python tests/test_psflow.py
"""
import json
import os
import shutil
import sys
import tempfile
import threading
import time

import harness  # noqa: F401
from visionClaw import psrun
from visionClaw.claw import busy, changes, pscheck, psdescribe, pserrors, psflow, pskeep, scrub

BASE = tempfile.mkdtemp(prefix="visionclaw-psflow-")
OWN = os.path.join(BASE, "Documents")
DATA = os.path.join(BASE, "data")
os.makedirs(OWN)
THERE = os.path.join(OWN, "there.txt")
NEW = os.path.join(OWN, "new.txt")
MOVED = os.path.join(OWN, "moved.txt")

LOOKS = "Get-Date"
LOOKS_TOO = "Get-Process | Select-Object -First 1 Name"
MAKES = "Set-Content -Path new.txt -Value 'hello'"
ADDS = "Add-Content there.txt 'more'"
MOVES = "Move-Item there.txt moved.txt"
DELETES = "Remove-Item there.txt"
BROKEN = "Get-Date && Get-Date"
REGISTRY = r"Set-ItemProperty -Path HKCU:\Software\VisionClawTest -Name Flag -Value 1"
STOPS = "Stop-Process -Name notepad"
SECRET = "Get-Content there.txt"
LONG = "Get-Date; " + "'" + "x" * 2100 + "'"
ALL = [LOOKS, LOOKS_TOO, MAKES, ADDS, MOVES, DELETES, BROKEN, REGISTRY, STOPS, SECRET, LONG]


def check(condition, message):
	if not condition:
		raise AssertionError(message)


def reset():
	for name in os.listdir(OWN):
		path = os.path.join(OWN, name)
		shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)
	with open(THERE, "w", encoding="utf-8") as f:
		f.write("first line\n")


class Task:
	def __init__(self, request=""):
		self.request, self.cancel = request, threading.Event()


class Parser:
	"""PowerShell's own parser, asked once for all the scripts of this test and then answered from what it said."""

	def __init__(self):
		reset()
		self.facts = {}
		self.asked = 0
		self.fail = ""

	def fill(self, where):
		for script, facts in zip(ALL, pscheck.parseMany(ALL, psrun.program)):
			check(facts.get("failed") is None, f"the parser read {script!r}")
			self.facts[script] = facts

	def __call__(self, program, payload, cancel=None, timeout=0):
		self.asked += 1
		done = psrun.Done()
		if self.fail:
			done.ended, done.problem = self.fail, "Windows PowerShell is not on this computer."
			return done
		check(program == pscheck.CHECK_PROGRAM, "the checker's own fixed program is used, as it is")
		check(payload in self.facts, f"the test parsed {payload!r} beforehand")
		done.out = json.dumps(self.facts[payload])
		return done


class Runner:
	"""Stands in for psrun.run: writes down what it was asked to run and does, in the test's folder, what the
	script would have done. Nothing is run."""

	def __init__(self, registry):
		self.calls = []
		self.registry = registry
		self.security = 0     # how many of the next tries Windows security stops
		self.output = "out\r\n"
		self.before = None    # called with the call before anything is done, to look at the state

	def __call__(self, script, cancel=None, timeout=60, cwd=None, whatIf=False, keepStarted=False, way="stdin"):
		call = {"script": script, "timeout": timeout, "cwd": cwd, "whatIf": whatIf, "keepStarted": keepStarted, "way": way}
		self.calls.append(call)
		if self.before is not None:
			self.before(call)
		done = psrun.Done()
		done.way = way
		if cancel is not None and cancel.is_set():
			done.ended = psrun.STOPPED
			return done
		if self.security:
			self.security -= 1
			done.ended, done.winerror, done.problem = psrun.SECURITY, 5, "[WinError 5] Access is denied"
			return done
		done.finished, done.exit, done.seconds = True, 0, 0.3
		if whatIf:
			done.out = "What if: Performing the operation \"Set Content\" on target \"Path: " + NEW + "\".\r\n"
			return done
		done.out = self.output
		if script == MAKES:
			with open(NEW, "w", encoding="utf-8") as f:
				f.write("hello\n")
		elif script == ADDS:
			with open(THERE, "a", encoding="utf-8") as f:
				f.write("more\n")
		elif script == MOVES:
			os.rename(THERE, MOVED)
		elif script == REGISTRY:
			self.registry.values[("HKCU", "Software\\VisionClawTest", "Flag")] = {"existed": True, "value": 1, "type": 4}
		return done


class FakeRegistry:
	"""Stands in for the registry, so that no test reads or writes the real one."""

	def __init__(self):
		self.values = {}

	def read(self, hive, key, name):
		return dict(self.values.get((hive, key, name)) or {"existed": False, "value": None, "type": 0})

	def restore(self, hive, key, name, old):
		if old.get("existed"):
			self.values[(hive, key, name)] = dict(old)
		else:
			self.values.pop((hive, key, name), None)


class Board:
	def __init__(self):
		self.begun, self.ended = [], []

	def begin(self, doing, activity="", cancel=None, doneText=""):
		self.begun.append((doing, activity, cancel))
		return len(self.begun)

	def end(self, job, said=True):
		self.ended.append(job)


class User:
	"""Answers the questions by their labels, and writes every question down."""

	def __init__(self):
		self.questions, self.answers, self.agreed, self.confirmed = [], [], [], []
		self.yes = True

	def say(self, *labels):
		self.answers.extend(labels)

	def ask(self, question, labels):
		self.questions.append((question, list(labels)))
		check(self.answers, f"the test did not expect to be asked: {question[:200]}")
		answer = self.answers.pop(0)
		check(answer in labels, f"{answer!r} is not offered among {labels}")
		return labels.index(answer)

	def agree(self, question):
		self.agreed.append(question)
		return self.yes

	def confirm(self, question):
		self.confirmed.append(question)
		if not self.yes:
			raise RuntimeError("the user said no")


RUN = psdescribe.LABELS[psdescribe.RUN]
RUN_LOOKING = psdescribe.LABELS[psdescribe.RUN_LOOKING]
PREVIEW = psdescribe.LABELS[psdescribe.PREVIEW]
READ = psdescribe.LABELS[psdescribe.READ_SCRIPT]
NO = psdescribe.LABELS[psdescribe.NO]
PARSER = Parser()


def make(mode=psflow.EVERY, recycle=None, keep=None):
	reset()
	root = tempfile.mkdtemp(prefix="flow-", dir=BASE)
	registry = FakeRegistry()
	runner, user, board = Runner(registry), User(), Board()
	log = changes.ChangeLog(os.path.join(root, "changes.json"))
	keep = (keep or pskeep.Keep)(os.path.join(root, "powershell"))
	where = lambda: pscheck.Where(  # noqa: E731
		cwd=OWN, home=os.path.expanduser("~"), own=[OWN], work=keep.workFolder(), data=root, addon=os.path.join(BASE, "addon"),
		nvda=[os.path.join(BASE, "nvda")], env=psrun.childEnvironment())
	flow = psflow.Flow(
		keep, where, runner, PARSER, user.ask, user.agree, log=log, board=board, timeout=lambda: 30, mode=lambda: mode,
		recycle=recycle, registry=registry)
	return flow, runner, user, log, keep, board


def testLooks():
	flow, runner, user, log, keep, board = make()
	user.say(RUN)
	outcome = flow.attempt(Task(), LOOKS, "what is the date")
	question, labels = user.questions[0]
	check(question.startswith("VisionClaw wants to run a PowerShell script. You asked: what is the date."), f"the question begins with what will happen: {question}")
	check("It only looks: it reads the date and time. It changes nothing." in question and "after 30 seconds" in question, "what it does is said in plain words")
	check(labels == [RUN, RUN_LOOKING, READ, NO], f"the answers offered for a script that only looks: {labels}")
	check(len(runner.calls) == 1 and runner.calls[0]["script"] == LOOKS and runner.calls[0]["timeout"] == 30 and runner.calls[0]["cwd"] == OWN, "it ran once, exactly as it was handed over")
	check(outcome.ran and outcome.worked and outcome.text == "The script ran and reported no error. It wrote:\nout", f"what happened is said: {outcome.text!r}")
	check(len(outcome.data["sha256"]) == 64 and outcome.data["answer"] == RUN and outcome.data["risk"] == "READ", "the facts are beside the sentence")
	check(not log.pending(), "a script that only looks records no change")
	check(board.begun[0][0] == busy.POWERSHELL and board.ended == [1], "the run was a job that says how far it is, and it was ended")
	text = keep.read(outcome.run)
	for part in ("You asked: what is the date", "Your answer: Run it", "```powershell\nGet-Date\n```", "It only looks", "## What it wrote", "out"):
		check(part in text, f"the history has {part!r}")
	# No.
	flow, runner, user, log, keep, board = make()
	user.say(NO)
	outcome = flow.attempt(Task(), LOOKS, "what is the date")
	check(outcome.kind == psflow.DECLINED and not runner.calls and not keep.runs(), "after a no nothing runs and nothing is kept")
	check(outcome.text == "You said no, so the script was not run and nothing was changed.", "a no is said plainly")
	# Read me the exact script: read, then asked again without that choice.
	flow, runner, user, log, keep, board = make()
	user.say(READ, RUN)
	flow.attempt(Task(), LOOKS, "x")
	check(user.questions[1][0].startswith("The exact script, one line:\nGet-Date\n\nVisionClaw wants to run"), f"the script is read as it is, then the question again: {user.questions[1][0][:80]!r}")
	check(user.questions[1][1] == [RUN, RUN_LOOKING, NO] and len(runner.calls) == 1, "the choice that was taken is not offered again")
	print("  a script that only looks: asked in plain words, run once as it is, a no runs nothing, the exact script on request")


def testMakes():
	recycled = []
	# The stand-in for the Recycle Bin takes the file away, as Windows would; the read-back looks that it is gone.
	flow, runner, user, log, keep, board = make(recycle=lambda path: recycled.append(path) or os.remove(path))
	user.say(PREVIEW, RUN)
	outcome = flow.attempt(Task(), MAKES, "make a file new.txt that says hello")
	question, labels = user.questions[0]
	check(f"It changes one thing: it makes the file {NEW}." in question, f"the file is named in the question: {question}")
	check("VisionClaw can put all of this back afterwards" in question and labels == [RUN, PREVIEW, READ, NO], f"it can be put back, and previewed: {labels}")
	check(runner.calls[0]["whatIf"] and not runner.calls[1]["whatIf"], "first what it would do, then for real")
	check(user.questions[1][0].startswith("This is what PowerShell says it would do; nothing was changed:\nWhat if:"), "what it would do is read before the question is asked again")
	check(user.questions[1][1] == [RUN, READ, NO], "the preview is not offered twice")
	check(outcome.changed == [f"It made the file {NEW}"] and outcome.made == [NEW], f"what really changed: {outcome.changed}")
	check(f"What changed: It made the file {NEW}. To put it back, say: undo that." in outcome.text, f"the answer says what changed and how to undo it: {outcome.text}")
	pending = log.pending()
	check(len(pending) == 1 and changes.kindOf(pending[0]) == changes.PS and pending[0]["putBack"] == {"how": "made", "path": NEW}, f"the change is recorded: {pending}")
	check(pending[0]["request"] == "make a file new.txt that says hello", "with the request that asked for it")
	said = flow.undo(pending[0], user.confirm)
	check("Recycle Bin" in user.confirmed[0] and recycled == [NEW] and said == f"Moved the file {NEW} to the Recycle Bin.", f"undone through the Recycle Bin after a question: {said}")
	check(not log.pending(), "the change is marked as put back")
	# Without a Recycle Bin to use, the file is kept aside, never deleted.
	flow, runner, user, log, keep, board = make()
	user.say(RUN)
	flow.attempt(Task(), MAKES, "x")
	flow.undo(log.pending()[0], user.confirm)
	aside = [name for folder, _folders, names in os.walk(keep.backups) for name in names if name.endswith("new.txt")]
	check(not os.path.exists(NEW) and len(aside) == 1, "taken away again and kept aside, not deleted")
	# The script said it worked, and nothing was made: said so, and nothing is recorded.
	flow, runner, user, log, keep, board = make()
	user.say(RUN)
	outcome = flow.attempt(Task(), LOOKS, "x")
	runner2 = Runner(FakeRegistry())
	flow.run = lambda *a, **k: Runner.__call__(runner2, LOOKS, **{key: value for key, value in k.items()})
	user.say(RUN)
	outcome = flow.attempt(Task(), MAKES, "x")
	check("Nothing that the script was to change has changed." in outcome.text and not log.pending(), f"what did not happen is not claimed: {outcome.text}")
	print("  a script that makes a file: named in the question, previewed, read back, recorded, undone, never deleted")


def testChanges():
	flow, runner, user, log, keep, board = make()
	seen = {}

	def before(call):
		copies = [os.path.join(folder, name) for folder, _folders, names in os.walk(keep.backups) for name in names if name.endswith("there.txt")]
		seen["copies"] = len(copies)
		seen["text"] = open(copies[0], encoding="utf-8").read() if copies else ""

	runner.before = before
	user.say(RUN)
	outcome = flow.attempt(Task(), ADDS, "add a line to there.txt")
	question = user.questions[0][0]
	check(f"It changes one thing: it adds to the end of the file {THERE}." in question, f"the file is named: {question}")
	check("keeps a copy of one file that would be changed, for 14 days" in question, "the copy is said in the question")
	check(seen == {"copies": 1, "text": "first line\n"}, f"the copy was made before the script ran: {seen}")
	check(open(THERE, encoding="utf-8").read() == "first line\nmore\n" and outcome.changed == [f"It changed the file {THERE}"], "the change is read back")
	change = log.pending()[0]
	said = flow.undo(change, user.confirm)
	check(open(THERE, encoding="utf-8").read() == "first line\n" and "as it was before the script ran" in said, f"put back from the copy: {said}")
	check("What is in it now is kept" in user.confirmed[0], "the question says that nothing is lost")
	aside = [name for folder, _folders, names in os.walk(keep.backups) for name in names if name.startswith("aside-")]
	check(len(aside) == 1, "what was in the file before it was put back is kept aside")
	# A move, and back.
	flow, runner, user, log, keep, board = make()
	user.say(RUN)
	outcome = flow.attempt(Task(), MOVES, "x")
	check(outcome.changed == [f"It moved {THERE} to {MOVED}"] and os.path.exists(MOVED), f"a move is read back: {outcome.changed}")
	flow.undo(log.pending()[0], user.confirm)
	check(os.path.exists(THERE) and not os.path.exists(MOVED), "moved back")
	# The registry: the value before is read first, and put back.
	flow, runner, user, log, keep, board = make()
	user.say(RUN)
	outcome = flow.attempt(Task(), REGISTRY, "x")
	check("from not there to 1" in outcome.changed[0], f"the registry value before and after: {outcome.changed}")
	flow.undo(log.pending()[0], user.confirm)
	check(not runner.registry.values and "not there" in user.confirmed[-1], "a value that was not there is taken away again")
	# Read back (CLAUDE.md, "One small thing, then check it"): what was put back is looked at again; where it is not as it was,
	# that is said and the change stays on the list.
	flow, runner, user, log, keep, board = make()
	user.say(RUN)
	flow.attempt(Task(), REGISTRY, "x")
	runner.registry.restore = lambda *args: None
	said = flow.undo(log.pending()[0], user.confirm)
	check("read again" in said and "Put" not in said[:4] and log.pending(), f"a registry value that was not put back: {said}")
	flow, runner, user, log, keep, board = make()
	user.say(RUN)
	flow.attempt(Task(), MOVES, "x")
	realMove = psflow.shutil.move
	psflow.shutil.move = lambda source, target: None
	try:
		said = flow.undo(log.pending()[0], user.confirm)
	finally:
		psflow.shutil.move = realMove
	check("looked at again" in said and "Moved it back" not in said and log.pending(), f"a move that did not happen: {said}")
	flow.undo(log.pending()[0], user.confirm)
	# What cannot be put back is said to be so, before and after.
	flow, runner, user, log, keep, board = make()
	user.say(RUN)
	outcome = flow.attempt(Task(), STOPS, "x")
	check("VisionClaw cannot put this back afterwards." in user.questions[0][0], "said in the question")
	check("VisionClaw did not check and cannot put back: it ends the program notepad" in outcome.text and not log.pending(), f"and after: {outcome.text}")
	# A file too large to copy: the user decides, by the file's name.
	class Small(pskeep.Keep):
		def backup(self, run, paths, mostBytes=5, skip=()):
			return pskeep.Keep.backup(self, run, paths, mostBytes, skip)

	flow, runner, user, log, keep, board = make(keep=Small)
	user.yes = False
	user.say(RUN)
	outcome = flow.attempt(Task(), ADDS, "x")
	check(not runner.calls and THERE in user.agreed[0] and "cannot put that file back" in user.agreed[0], "asked by the file's name whether to go on without a copy")
	check(outcome.kind == psflow.DECLINED and open(THERE, encoding="utf-8").read() == "first line\n", "a no there runs nothing")
	flow, runner, user, log, keep, board = make(keep=Small)
	user.say(RUN)
	outcome = flow.attempt(Task(), ADDS, "x")
	check(len(runner.calls) == 1 and "no copy of it was kept, as you chose" in outcome.text and not log.pending(), f"a yes runs it without a copy, and says so: {outcome.text}")
	print("  a script that changes: copied first, read back, put back from the copy; a move; a registry value; what cannot be put back; a file too large")


def testNotRun():
	flow, runner, user, log, keep, board = make()
	outcome = flow.attempt(Task(), DELETES, "delete there.txt")
	check(outcome.kind == psflow.REFUSED and not user.questions and not runner.calls and os.path.exists(THERE), "a refused script is not asked about and not run")
	check(outcome.text.startswith("VisionClaw did not run this script, and nothing was changed.") and "Recycle Bin" in outcome.text, f"the refusal says why and what to do instead: {outcome.text}")
	check(outcome.category == pserrors.REFUSED and outcome.data["refusals"][0][0] == "FILES_DELETE", "with its category and class")
	check(pserrors.sort(outcome.text).category == pserrors.REFUSED, "the text is sorted as a refusal by a rule")
	outcome = flow.attempt(Task(), BROKEN, "x")
	check(outcome.kind == psflow.UNPARSED and outcome.text.startswith("PowerShell itself cannot read this script") and not runner.calls, "a script PowerShell cannot read is not run")
	check(pserrors.sort(outcome.text).category == pserrors.UNPARSED, "and is sorted as one that does not parse")
	check(flow.attempt(Task(), "  ", "x").kind == psflow.UNPARSED, "an empty script is no script")
	PARSER.fail = "no-start"
	try:
		outcome = flow.attempt(Task(), LOOKS, "x")
	finally:
		PARSER.fail = ""
	check(outcome.kind == psflow.UNCHECKED and "not checked and nothing was run" in outcome.text and not runner.calls and not user.questions, f"what cannot be checked is not run: {outcome.text}")
	outcome = flow.attempt(Task(), MAKES, "x", lookOnly=True)
	check(outcome.kind == psflow.REFUSED and not user.questions and not runner.calls and "does more than look" in outcome.text, "a script that changes something is not run as one that only looks")
	check(not keep.runs() and not log.pending(), "nothing of these is in the history or the list of changes")
	print("  not run: a refused script, one that does not parse, one that could not be checked, one that changes where only looking was asked")


def testSayAndGrant():
	# The user chose "only when it changes something": a script proven to only look is not asked about.
	flow, runner, user, log, keep, board = make(mode=psflow.CHANGES)
	outcome = flow.attempt(Task(), LOOKS, "x")
	check(outcome.ran and not user.questions and outcome.data["answer"] == "not asked: it only looks", "with that setting a script that only looks runs without a question")
	user.say(RUN)
	flow.attempt(Task(), MAKES, "x")
	check(len(user.questions) == 1, "and one that changes something is still asked about")
	# The default: every script. Carrying on is for this request and for scripts that only look.
	flow, runner, user, log, keep, board = make()
	task = Task()
	user.say(RUN_LOOKING)
	flow.attempt(task, LOOKS, "x")
	flow.attempt(task, LOOKS_TOO, "x")
	check(len(user.questions) == 1 and len(runner.calls) == 2, "after carrying on, the next script that only looks is not asked about")
	user.say(RUN)
	flow.attempt(task, MAKES, "x")
	check(len(user.questions) == 2 and PREVIEW in user.questions[1][1], "a script that changes something is asked about all the same")
	user.say(NO)
	flow.attempt(Task(), LOOKS, "x")
	check(len(user.questions) == 3, "and the next request is asked again")
	print("  the setting \"only when it changes something\", and carrying on with what only looks for one request")


def testSecurity():
	# Windows security stops the first try: once more in the other plain way, said, and never a third.
	flow, runner, user, log, keep, board = make()
	runner.security = 1
	user.say(RUN)
	outcome = flow.attempt(Task(), LOOKS, "x")
	check([call["way"] for call in runner.calls] == ["stdin", "plain"], f"one more try in the other plain way: {runner.calls}")
	check(runner.calls[0]["script"] == runner.calls[1]["script"] == LOOKS, "with the same script, unchanged")
	check(outcome.text.startswith("Windows security stopped the first try before anything ran. VisionClaw tried once more"), f"said: {outcome.text}")
	check(outcome.worked and len(user.questions) == 1, "and no new question for the same script")
	flow, runner, user, log, keep, board = make()
	runner.security = 5
	user.say(RUN)
	outcome = flow.attempt(Task(), LOOKS, "x")
	check(len(runner.calls) == 2, f"never a third try: {len(runner.calls)}")
	check("Windows security stopped that too, so VisionClaw stopped." in outcome.text and outcome.category == pserrors.SECURITY, f"said, with its category: {outcome.text}")
	check(pserrors.sort(psdescribe.after(outcome.done)).category == pserrors.SECURITY, "the text is sorted as stopped by Windows security")
	flow, runner, user, log, keep, board = make()
	runner.security = 5
	user.say(RUN)
	outcome = flow.attempt(Task(), LONG, "x")
	check(len(runner.calls) == 1 and "never changes a script to get past a block" in outcome.text, "a script too long to be written out plainly is not tried again")
	# An ordinary failure is not tried again.
	done = psrun.Done()
	done.finished, done.exit, done.errors = True, 0, [{"message": "Cannot find path", "id": "PathNotFound"}]
	check(not pserrors.blocked(done) and not pserrors.second(done, LOOKS, 1, 2000), "an error of the script itself is no block")
	done = psrun.Done()
	done.finished, done.exit, done.errors = True, 1, [{"message": "This script contains malicious content and has been blocked by your antivirus software.", "id": "ScriptContainedMaliciousContent"}]
	check(pserrors.blocked(done) and pserrors.second(done, LOOKS, 1, 2000) and not pserrors.second(done, LOOKS, 2, 2000), "a script PowerShell refuses as a whole is a block, tried again once")
	done.out = "something"
	check(not pserrors.blocked(done), "once anything ran, it is not tried again")
	# Stopping.
	flow, runner, user, log, keep, board = make()
	task = Task()
	task.cancel.set()
	user.say(RUN)
	outcome = flow.attempt(task, LOOKS, "x")
	check("was stopped" in outcome.text and outcome.category == "stopped-by-user" and board.begun[0][2] is task.cancel, f"a stop is passed to the run and said: {outcome.text}")
	print("  Windows security: one more try in the other plain way, never a third, none for a long script; a stop")


def testHistory():
	flow, runner, user, log, keep, board = make()
	check(flow.historyText("what did you run") == "VisionClaw has not run any PowerShell script, or its history was deleted.", "no history is said so")
	runner.output = "password = \"hunter2secret9\"\r\nplain line\r\n"
	user.say(RUN)
	outcome = flow.attempt(Task(), SECRET, "read there.txt")
	check("hunter2secret9" in outcome.text, "what the user is told is whole")
	text = keep.read(outcome.run)
	check("hunter2secret9" not in text and scrub.HIDDEN in text and "VisionClaw hid one thing here" in text, "what looks like a secret is not written to the history, and the file says so")
	runner.output = "out\r\n"
	user.say(RUN)
	flow.attempt(Task(), LOOKS, "what is the date")
	said = flow.historyText("what did you run")
	check(said.startswith("The last PowerShell run was on ") and "You asked: what is the date" in said and "It only looks" in said, f"the last run in words: {said}")
	check("The exact script" not in said and "kept; ask for the list" in said, "the script is not read out unasked")
	check("The exact script, one line:\nGet-Date" in flow.historyText("read me the script you ran"), "the script itself on request")
	check("What it wrote: out" in flow.historyText("what did it write"), "what it wrote on request")
	listed = flow.historyText("list all the scripts")
	check(listed.startswith("VisionClaw has the history of 2 PowerShell runs") and "1. On " in listed and "2. On " in listed and "read there.txt" in listed, f"the list: {listed}")
	check(flow.keepLast("  ", user.confirm).startswith("A kept script needs a name"), "a kept script needs a name")
	# A name made by plain code from what a script was asked to do: its first telling words, free among the kept ones,
	# and nothing that looks like a secret.
	check(pskeep.nameFrom("with powershell, list the services that are running") == "list-services-running", pskeep.nameFrom("with powershell, list the services that are running"))
	check(pskeep.nameFrom("what is the date", ["date"]) == "date-2" and pskeep.nameFrom("", []) == "script", "a taken name gets a number; no words give script")
	check("hunter2" not in pskeep.nameFrom("sign in with password: hunter2 and list files"), pskeep.nameFrom("sign in with password: hunter2 and list files"))
	check(flow.nameForLast() == "date", f"the newest run's own request names it: {flow.nameForLast()}")
	said = flow.keepLast("Date Check", user.confirm)
	check(said.startswith("Kept the script under the name date-check") and keep.kept() == ["date-check"] and keep.keptScript("date-check") == LOOKS, said)
	check("checked and asked about again every time" in user.confirmed[-1], "keeping is asked about, and says that it is checked again")
	check("kept already" in flow.keepLast("date check", user.confirm) and keep.keptScript("date-check") == LOOKS, "a kept script is never overwritten")
	about = open(os.path.join(keep.scripts, "date-check", "ABOUT.md"), encoding="utf-8").read()
	check("It only looks" in about and "You asked: what is the date" in about, "what it does in plain words is kept beside it")
	# Where a file cannot be deleted, that is said and nothing is said to be deleted (the audit of 2026-11-23: "Deleted" was
	# said without looking at the disk). The history is read again after the delete.
	realRemove = os.remove

	def refuseRemove(path, *args, **options):
		raise PermissionError("the file is in use")

	os.remove = refuseRemove
	try:
		said = flow.forget("forget the last run", user.confirm)
		check("could not be deleted" in said and "still there" in said and "Deleted the history" not in said and len(keep.runs()) == 2, said)
		said = flow.forget("forget all of it", user.confirm)
		check("could not be deleted" in said and "still there" in said and "Deleted the history of 2" not in said and len(keep.runs()) == 2, said)
	finally:
		os.remove = realRemove
	# A kept script that cannot be read back is not said to be kept.
	realKept = keep.keptScript
	keep.keptScript = lambda name: None
	try:
		said = flow.keepLast("Second Name", user.confirm)
		check("could not be read back" in said and not said.startswith("Kept the script"), said)
	finally:
		keep.keptScript = realKept
	said = flow.forget("forget the last run", user.confirm)
	check(said.startswith("Deleted the history of the last PowerShell run") and len(keep.runs()) == 1 and "cannot be undone" in user.confirmed[-1], said)
	user.yes = False
	check(flow.forget("forget all of it", user.confirm) == "You said no, so the history was left as it is." and len(keep.runs()) == 1, "all of it is always asked about")
	user.yes = True
	check(flow.forget("forget all of it", user.confirm) == "Deleted the history of 1 PowerShell runs." and not keep.runs(), "and deleted after a yes")
	check(flow.forget("forget it", user.confirm) == "There is no PowerShell history to forget.", "nothing to forget is said so")
	print("  the history: in words, the script and the output on request, the list, a kept script, forgetting; a secret is not written")


def testLimits():
	keep = pskeep.Keep(os.path.join(tempfile.mkdtemp(prefix="keep-", dir=BASE), "powershell"))
	facts = {"exit": 0, "ended": "", "finished": True, "seconds": 0.1, "errors": [], "warnings": [], "native": [], "way": "stdin"}
	now = time.time()
	runs = [keep.newRun(now + second) for second in range(55)]
	check(len(set(runs)) == 55 and runs == sorted(runs), "every run has a name of its own, in order")
	for run in runs:
		check(keep.write(run, "asked", "Get-Date", "It only looks.", "Run it", facts, "out"), "the history file is written")
	check(keep.pruneHistory() == 5 and len(keep.runs()) == pskeep.HISTORY_RUNS and keep.runs()[0][0] == runs[-1], "the newest 50 runs are kept")
	check(keep.pruneHistory(mostBytes=1) == 50 and not keep.runs(), "and no more than the size allows")
	big = "x" * (pskeep.KEEP_OUTPUT + 5000)
	path = keep.write(keep.newRun(), "asked", "Get-Date", "words", "Run it", facts, "START" + big + "END")
	text = open(path, encoding="utf-8").read()
	check("START" in text and "END" in text and "were left out of this file" in text and len(text) < pskeep.KEEP_OUTPUT + 4000, "long output is kept from both ends, and the file says what is left out")
	fenced = keep.write(keep.newRun(), "asked", "'```'", "words", "Run it", facts, "```\nx")
	check(keep.facts(os.path.basename(fenced)[:-3])["script"] == "'```'", "a script with backticks in it is read back whole")
	# Backups: by age and by size, VisionClaw's own files only.
	source = os.path.join(BASE, "source.txt")
	with open(source, "w", encoding="utf-8") as f:
		f.write("content")
	old, new = keep.newRun(now - 100), keep.newRun(now + 100)
	check(keep.backup(old, [source])[source].endswith("source.txt") and keep.backup(new, [source]), "copies are made by run")
	past = now - (pskeep.BACKUP_DAYS + 1) * 86400
	os.utime(os.path.join(keep.backups, old), (past, past))
	check(keep.pruneBackups()[0] == 1 and os.listdir(keep.backups) == [new], "a backup older than its days goes")
	check(keep.pruneBackups(mostBytes=1)[0] == 1 and not os.listdir(keep.backups), "and what is beyond the size")
	check(os.path.exists(source), "the user's own file is never touched by pruning")
	try:
		keep.backup(keep.newRun(), [source], mostBytes=3)
		raise AssertionError("a file that does not fit must be said to be too big")
	except pskeep.TooBig as e:
		check(e.path == source and e.size == 7, "the file and its size are named")
	check(keep.backup(keep.newRun(), [source], mostBytes=3, skip=[source]) == {}, "a file the user chose to go without is skipped")
	for run in range(3):
		keep.write(keep.newRun(now + 500 + run), "a", "b", "c", "d", facts, "e")
	said = ""
	keep.pruneHistory(most=1)
	keep.backup(old, [source])
	os.utime(os.path.join(keep.backups, old), (past, past))
	for run in range(60):
		keep.write(keep.newRun(now + 1000 + run), "a", "b", "c", "d", facts, "e")
	said = keep.prune()
	check(said.startswith("VisionClaw took away the history of") and "older backup folder" in said and "of its own" in said, f"pruning is said: {said!r}")
	check(keep.prune() == "", "and nothing is said where nothing went")
	work = keep.workFolder()
	with open(os.path.join(work, "left.txt"), "w") as f:
		f.write("x")
	os.makedirs(os.path.join(work, "folder"))
	check(keep.cleanWork() == 2 and os.listdir(work) == [], "what a script left in the work folder goes")
	check(pskeep.megabytes(500) == "500 bytes" and pskeep.megabytes(2048) == "2 kilobytes" and pskeep.megabytes(3 * 1024 * 1024) == "3.0 megabytes", "sizes are said in words")
	check(set(keep.sizes()) == {"history", "backups", "work", "scripts"}, "how much room each part takes can be asked")
	print("  the limits: 50 runs, the size, long output kept from both ends, backups by age and size, the work folder emptied, pruning said")


def main():
	print("PowerShell with the user's final say: the flow, and what is kept")
	try:
		testLimits()
		if psrun.powershellPath() is None:
			print("  SKIPPED: Windows PowerShell is not on this computer, so its parser could not be asked.")
			print("OK")
			return
		PARSER.fill(None)
		testLooks()
		testMakes()
		testChanges()
		testNotRun()
		testSayAndGrant()
		testSecurity()
		testHistory()
	finally:
		shutil.rmtree(BASE, ignore_errors=True)
	print("OK")


if __name__ == "__main__":
	sys.exit(main())
