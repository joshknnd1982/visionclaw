# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""What a PowerShell script does, in plain words (claw/psdescribe.py): the question the user is asked, the
refusal, what happened after a run. Made only from the checker's report, never from a model. Plain Python:
the reports are put together by the test, so no PowerShell is needed and nothing runs.

  python tests/test_psdescribe.py
"""
import re
import sys

import harness  # noqa: F401
from visionClaw import psrun
from visionClaw.claw import pscheck, psdescribe
from visionClaw.claw import psrules as R

# Words that only a sighted person can follow, which no sentence for the user may have.
SIGHTED = re.compile(
	r"\b(?:click|as you can see|look at the|shown in (?:red|green|blue)|the (?:red|green|blue|grey|gray) |see below|see above|"
	r"at the top right|hover)\b", re.IGNORECASE)


def check(condition, message):
	if not condition:
		raise AssertionError(message)


def report(looks=(), changes=(), opens=(), notes=(), refusals=(), classes=(), backups=(), errors=(), previews=False):
	found = pscheck.Report()
	found.looks, found.opens, found.notes = list(looks), list(opens), list(notes)
	found.changes = [dict(change) for change in changes]
	found.refusals = list(refusals)
	found.classes = set(classes) or ({R.READ} if not changes and not opens else {R.FILES_NEW})
	found.backups, found.parseErrors, found.previews = list(backups), list(errors), previews
	return found


def forEar(text, what):
	check(text and not SIGHTED.search(text), f"{what} needs sight: {text!r}")
	check("```" not in text and "**" not in text and not re.search(r"^#+ ", text, re.MULTILINE), f"{what} has Markdown: {text!r}")
	check("  " not in text.replace("\n", " ").strip() or "\n" in text, f"{what} has stray spaces: {text!r}")


def testClasses():
	for cls in R.CLASSES:
		words = psdescribe.classWords(cls)
		forEar(words, f"the words for {cls}")
	for cls in R.REFUSED | {R.NVDA, R.VISIONCLAW_OWN, R.FILES_NEW, R.FILES_CHANGE, R.REGISTRY_WRITE, R.PROCESS_STOP, R.SERVICE}:
		refused = report(refusals=[(cls, "does the thing that was found", R.WHY[cls])], classes=[cls])
		text = psdescribe.refusal(refused)
		forEar(text, f"the refusal for {cls}")
		check(text.startswith("VisionClaw did not run this script, and nothing was changed."), f"the refusal for {cls} starts with what happened")
		check("It does the thing that was found." in text and R.WHY[cls] in text, f"the refusal for {cls} says what was found and why")
	print(f"  every one of the {len(R.CLASSES)} classes has words, and every refused one a sentence that says why")


def testQuestion():
	looking = report(looks=["reads the date and time", "lists the programs that are running"])
	text = psdescribe.question(looking, "what time is it and what is running", 60)
	check(text.startswith("VisionClaw wants to run a PowerShell script. You asked: what time is it and what is running."), "the question begins with what will happen and the request")
	check("It only looks: it reads the date and time; and it lists the programs that are running. It changes nothing." in text, f"a script that only looks is said so: {text}")
	check("It is ended if it has not finished after 60 seconds." in text and text.endswith("Run it?"), "the time and the question are there")
	forEar(text, "the question for a script that only looks")
	check(psdescribe.choices(looking) == [psdescribe.RUN, psdescribe.READ_SCRIPT, psdescribe.NO], "three answers")
	looking.classes = {R.READ}
	check(psdescribe.choices(looking, mayGrant=True) == [
		psdescribe.RUN, psdescribe.RUN_LOOKING, psdescribe.READ_SCRIPT, psdescribe.NO], "carrying on is offered for a script that only looks")

	changing = report(
		looks=["reads C:\\Users\\x\\Documents\\a.txt"],
		changes=[
			{"kind": "file-new", "say": "makes the file C:\\Users\\x\\Documents\\new.txt", "putBack": True},
			{"kind": "file-change", "say": "replaces what is in the file C:\\Users\\x\\Documents\\old.txt", "putBack": True}],
		backups=["C:\\Users\\x\\Documents\\old.txt"], classes=[R.FILES_NEW, R.FILES_CHANGE, R.READ], previews=True)
	text = psdescribe.question(changing, "make new.txt and overwrite old.txt", 120)
	check("It changes 2 things: it makes the file C:\\Users\\x\\Documents\\new.txt; and it replaces what is in the file C:\\Users\\x\\Documents\\old.txt." in text, f"every file is named: {text}")
	check(text.index("It changes 2 things") < text.index("It looks at one thing"), "what it changes is said before what it looks at")
	check("VisionClaw can put all of this back afterwards: say \"undo that\"." in text, "whether it can be put back is said")
	check("keeps a copy of one file that would be changed, for 14 days" in text, "the copy made first is said")
	check(psdescribe.choices(changing, mayGrant=True) == [
		psdescribe.RUN, psdescribe.PREVIEW, psdescribe.READ_SCRIPT, psdescribe.NO], "a script that changes something is never carried on with, and can be previewed")
	check(psdescribe.choices(changing, previewed=True, read=True) == [psdescribe.RUN, psdescribe.NO], "a choice that was taken is not offered again")
	forEar(text, "the question for a script that changes files")

	opening = report(opens=["starts the program C:\\Windows\\system32\\notepad.exe"], classes=[R.PROCESS_START])
	text = psdescribe.question(opening, "open notepad")
	check("It starts the program C:\\Windows\\system32\\notepad.exe. A window may open and the keyboard focus will move there." in text, f"a program that is started is said, with the focus: {text}")

	lost = report(
		changes=[
			{"kind": "process-stop", "say": "ends the program notepad; what was not saved in it is lost", "putBack": False},
			{"kind": "file-new", "say": "makes the file C:\\a.txt", "putBack": True}], classes=[R.PROCESS_STOP, R.FILES_NEW])
	text = psdescribe.question(lost)
	check("VisionClaw can put back one of these afterwards and cannot put back one of them: where it ends the program notepad" in text, f"what cannot be put back is named: {text}")
	none = report(changes=[{"kind": "setting", "say": "changes the time zone", "putBack": False}], classes=[R.SETTINGS])
	check("VisionClaw cannot put this back afterwards." in psdescribe.question(none), "nothing that can be put back is said so")

	# A long list is said with its count first, and then whole: nothing is left out for its length.
	many = report(changes=[{"kind": "file-new", "say": f"makes the file C:\\Users\\x\\Documents\\file{n}.txt", "putBack": True} for n in range(40)])
	text = psdescribe.question(many)
	check("It changes 40 things:" in text and all(f"file{n}.txt" in text for n in range(40)), "a long list is counted first and then said whole")
	check("more" not in text.split("It changes 40 things:")[1].split(".")[0], "nothing of the list is left out")

	model = psdescribe.question(looking, "x", model="find out the time")
	check("VisionClaw's model says this is to find out the time. A model can be wrong" in model and "It only looks" in model, "a model's sentence is said to be a model's and never replaces the facts")
	admin = psdescribe.question(looking, "x", admin="It runs as administrator. " + psrun.uacWords({"on": True, "admin": 0, "user": 3, "asks": False}))
	check("It runs as administrator. Windows will not ask you again" in admin, "a step as administrator would say so and whether Windows asks again")
	print("  the question: a script that only looks, one that changes files, one that opens a program, what can be put back, a list of 40 said whole")


def testRefusalAndScript():
	text = psdescribe.refusal(report(errors=["Line 1: The token '&&' is not a valid statement separator in this version."]))
	check(text.startswith("PowerShell itself cannot read this script, so nothing was run.") and "&&" in text, "a parse error is said in PowerShell's own words")
	two = report(refusals=[
		(R.FILES_DELETE, "deletes there.txt: rm there.txt", R.WHY[R.FILES_DELETE]),
		(R.FILES_DELETE, "deletes other.txt: rm other.txt", R.WHY[R.FILES_DELETE]),
		(R.NETWORK, "fetches something from the internet: curl x", R.WHY[R.NETWORK])], classes=[R.FILES_DELETE, R.NETWORK])
	text = psdescribe.refusal(two)
	check(text.count(R.WHY[R.FILES_DELETE]) == 1 and "It deletes there.txt" in text and "It deletes other.txt" in text and R.WHY[R.NETWORK] in text, f"each thing is named and each reason is said once: {text}")
	check("Recycle Bin" in text, "the refusal says what the user can do instead")
	check(psdescribe.refusal(report()) == "", "a script that may run has no refusal")
	script = "Get-Date\nGet-Process"
	check(psdescribe.scriptText(script) == "The exact script, 2 lines:\nGet-Date\nGet-Process", "the script is read out as it is, with its length first")
	print("  the refusal names each thing and says each reason once; the exact script is read as it is")


def testAfter():
	done = psrun.Done()
	done.finished, done.exit, done.out = True, 0, "2026\r\n"
	text = psdescribe.after(done)
	check(text == "The script ran and reported no error. It wrote:\n2026", f"a run that worked: {text!r}")
	done = psrun.Done()
	done.finished, done.exit = True, 0
	check(psdescribe.after(done) == "The script ran and reported no error. It wrote nothing.", "a run that wrote nothing says so")
	done = psrun.Done()
	done.finished, done.exit, done.out = True, 0, "after\r\n"
	done.errors = [{"message": "Cannot find path 'C:\\x' because it does not exist.", "command": "Get-Item", "line": 1}]
	done.warnings = ["careful"]
	text = psdescribe.after(done)
	check(text.startswith("The script ran, and something went wrong. It reported one error: Cannot find path 'C:\\x' because it does not exist (Get-Item, line 1)."), f"an error is said whole with its command: {text!r}")
	check("It gave one warning: careful." in text and text.endswith("It wrote:\nafter"), "warnings and output follow")
	for ended, words in (
			(psrun.STOPPED, "was stopped, and everything it had started was ended with it"),
			(psrun.TIMED_OUT, "had not finished after 30 seconds and was ended"),
			(psrun.TOO_MUCH, "wrote more than the 2 megabytes and was ended"),
			(psrun.SECURITY, "Windows security did not let PowerShell start, so nothing was run"),
			(psrun.NO_START, "could not be started, so nothing was run")):
		done = psrun.Done()
		done.ended = ended
		text = psdescribe.after(done, seconds=30, mostOutput=2 * 1024 * 1024)
		check(words in text, f"ended {ended}: {text!r}")
		forEar(text, f"what is said after a run that ended {ended}")
	done = psrun.Done()
	done.exit, done.out = 7, "x\r\n"
	check("ended itself with the number 7, which usually says that something went wrong" in psdescribe.after(done), "its own exit number is said")
	done = psrun.Done()
	done.finished, done.exit, done.nativeExit, done.native = True, 0, 3, ["err  "]
	text = psdescribe.after(done)
	check("A program it ran ended with the number 3" in text and "wrote this to its error output: err." in text, f"a program's own failure is said: {text!r}")
	long = "line\r\n" * 5000
	done = psrun.Done()
	done.finished, done.exit, done.out = True, 0, long
	check(psdescribe.after(done).endswith(long.strip("\r\n")), "what it wrote is given whole, however long")
	print("  after a run: worked, errors with their commands, warnings, each way of being ended, long output whole")


def main():
	print("PowerShell in plain words")
	testClasses()
	testQuestion()
	testRefusalAndScript()
	testAfter()
	print("OK")


if __name__ == "__main__":
	sys.exit(main())
