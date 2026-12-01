# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Tries VisionClaw's PowerShell flow from a terminal, without NVDA and without a model: a script is checked with
PowerShell's own parser, said in plain words, asked about, and run only after a yes. For developers, and for
whoever wants to hear what VisionClaw would say about a script before trusting it with one.

  python tools/ps_try.py "Get-Date"                       say what it does, ask, run after a yes
  python tools/ps_try.py --check "Remove-Item notes.txt"  only say what it does; nothing runs
  python tools/ps_try.py --file my-script.txt             the script from a text file
  python tools/ps_try.py --answers preview,no "Set-Content a.txt hi"
                                                          answers given beforehand, in order: run, looking,
                                                          preview, read, no
  python tools/ps_try.py --ask "how many lines are in report.txt"
                                                          a request in plain words, done through one of VisionClaw's
                                                          abilities, as inside VisionClaw but without a model: plain
                                                          code alone reads the words. VisionClaw's own tools read
                                                          files in your own folders; what goes through PowerShell
                                                          is asked about first

Options: --cwd FOLDER (where the script works; default: your Documents), --own FOLDER (may be given more than
once; default: your Documents, Desktop, Downloads, Music, Pictures and Videos), --data FOLDER (where the history
and the copies of changed files are kept; default: a temporary folder that is removed at the end),
--timeout SECONDS (30, 60, 120 or 300), --mode every|changes.

THIS RUNS REAL POWERSHELL after your yes. The same rules hold as inside VisionClaw: a script that cannot be
explained is not run, nothing is deleted for good, nothing goes online, nothing runs as administrator.
"""
import argparse
import os
import shutil
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tests"))
import harness  # noqa: E402,F401
from visionClaw import psrun  # noqa: E402
from visionClaw.claw import changes, pscheck, psdescribe, psflow, pskeep  # noqa: E402

ANSWERS = {
	"run": psdescribe.RUN, "looking": psdescribe.RUN_LOOKING, "preview": psdescribe.PREVIEW, "read": psdescribe.READ_SCRIPT,
	"no": psdescribe.NO}


class Task:
	def __init__(self, request):
		self.request, self.cancel = request, threading.Event()


def main():
	parser = argparse.ArgumentParser(description="Try VisionClaw's PowerShell flow from a terminal.")
	parser.add_argument("script", nargs="?", default="")
	parser.add_argument("--file")
	parser.add_argument("--check", action="store_true")
	parser.add_argument("--answers", default="")
	parser.add_argument("--cwd")
	parser.add_argument("--own", action="append")
	parser.add_argument("--data")
	parser.add_argument("--timeout", type=int, default=psrun.TIMEOUT, choices=psrun.TIMEOUTS)
	parser.add_argument("--mode", default=psflow.EVERY, choices=(psflow.EVERY, psflow.CHANGES))
	parser.add_argument("--asked", default="")
	parser.add_argument("--ask", default="")
	options = parser.parse_args()
	script = options.script or ("-" if options.ask else "")
	if options.file:
		with open(options.file, encoding="utf-8-sig") as f:
			script = f.read()
	if not script.strip():
		parser.error("give a script, or --file with a text file that holds one")
	if psrun.powershellPath() is None:
		sys.exit("Windows PowerShell is not on this computer.")
	home = os.path.expanduser("~")
	own = options.own or [
		folder for folder in (os.path.join(home, name) for name in ("Documents", "Desktop", "Downloads", "Music", "Pictures", "Videos"))
		if os.path.isdir(folder)]
	cwd = options.cwd or (own[0] if own else home)
	temporary = None if options.data else tempfile.mkdtemp(prefix="visionclaw-ps-try-")
	data = options.data or temporary
	keep = pskeep.Keep(os.path.join(data, pskeep.FOLDER))
	answers = [ANSWERS[name.strip().lower()] for name in options.answers.split(",") if name.strip()]

	def where():
		return pscheck.Where(
			cwd=cwd, home=home, own=own, work=keep.workFolder(), data=data, addon=os.path.join(os.path.dirname(HERE), "addon"),
			nvda=[os.path.join(os.environ.get("APPDATA", ""), "nvda")], env=psrun.childEnvironment())

	def ask(question, labels):
		print()
		print(question)
		for number, label in enumerate(labels, 1):
			print(f"  {number}. {label}")
		if answers:
			wanted = psdescribe.LABELS[answers.pop(0)]
			if wanted not in labels:
				print(f"(The answer given beforehand, \"{wanted}\", is not offered here: taken as no.)")
				return len(labels) - 1
			print(f"(Answered beforehand: {wanted})")
			return labels.index(wanted)
		while True:
			typed = input("Type the number of your answer and press Enter: ").strip()
			if typed.isdigit() and 1 <= int(typed) <= len(labels):
				return int(typed) - 1

	def agree(question):
		print()
		print(question)
		if answers:
			return answers.pop(0) != psdescribe.NO
		return input("Type yes or no and press Enter: ").strip().lower() in ("y", "yes")

	flow = psflow.Flow(
		keep, where, psrun.run, psrun.program, ask, agree, log=changes.ChangeLog(os.path.join(data, "changes.json")),
		timeout=lambda: options.timeout, mode=lambda: options.mode, plainMost=psrun.PLAIN_MOST, mostOutput=psrun.MAX_OUTPUT)
	try:
		if options.ask:
			# A request in plain words, through an ability. No model here: where plain code cannot tell which ability
			# is meant or what a field is, it says what is missing.
			from visionClaw.claw import psabilities, psfacts  # noqa: E402
			named = {os.path.basename(folder).lower(): folder for folder in own}
			facts = psfacts.Facts(os.path.join(data, pskeep.FOLDER), psrun.program)
			runner = psabilities.Runner(
				psabilities.Abilities(), lambda: flow, lambda: psabilities.Places(named, where()), llm=None, ask=ask, facts=facts)
			found = psabilities.wish(options.ask)
			print("Read from your words: " + (
				f"the job {found['job']}" + (f", the ability {found['ability']}" if found["ability"] else "") if found
				else "no PowerShell job; inside VisionClaw this request would go to another kind of job. Tried as an ability anyway."))
			try:
				words, facts_, changed, made = runner.run(Task(options.ask), options.ask)
			except psabilities.AbilityError as e:
				sys.exit(str(e))
			print()
			print(words)
			print(f"\n(Done by: {facts_.get('how', 'nothing')}; abilities: {', '.join(facts_.get('links', []))}.)")
			return
		if options.check:
			try:
				_facts, report = flow.check(script)
			except pscheck.CheckFailed as e:
				sys.exit(str(e))
			print(f"Classes: {', '.join(sorted(report.classes))}. The most serious: {report.risk} ({psdescribe.classWords(report.risk)}).")
			if report.runs:
				print("It may run after a yes. " + psdescribe.whole(report, options.timeout, pskeep.BACKUP_DAYS))
				print("It is proven to only look." if report.readOnly else "It does more than look.")
			else:
				print(psdescribe.refusal(report))
			print("Nothing was run.")
			return
		outcome = flow.attempt(Task(options.asked or "(tried from a terminal)"), script, options.asked)
		print()
		print(outcome.text)
		if outcome.run and options.data:
			print(f"The history of this run is in {os.path.join(keep.history, outcome.run + '.md')}.")
	finally:
		if temporary:
			shutil.rmtree(temporary, ignore_errors=True)


if __name__ == "__main__":
	main()
