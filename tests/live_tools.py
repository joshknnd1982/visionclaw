# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Runs command-line tools that are ALREADY ON THIS COMPUTER for VisionClaw's abilities, for real, the way a request
that names a tool runs them: by the tool's full path, with the list of arguments plain code built, with no shell,
through the flow (said, asked, run, written to the history). Every tool here only reads: it is given a file of
this script's own, in a temporary folder that stands for the user's own folders, and options that only read.

NOTHING IS INSTALLED, DOWNLOADED OR REMOVED, and winget is never called. A tool that is not on this computer is
skipped and said to be: nothing is fetched for it. Where the tools are Microsoft Coreutils (after an install the
owner said yes to), this also shows that the options VisionClaw gives them are their own.

  python -u tests/live_tools.py

Each line says which tool ran, where it is, how it got here, and whether what it wrote is what it must write.
"""
import hashlib
import os
import shutil
import sys
import tempfile
import threading

import harness  # noqa: F401
from visionClaw import psrun
from visionClaw.claw import psabilities, pscheck, psflow, pskeep, toolpacks

BASE = tempfile.mkdtemp(prefix="visionclaw-live-tools-")
OWN = os.path.join(BASE, "Documents")
WORK = os.path.join(OWN, "work")
os.makedirs(WORK)
REPORT = "first line\nthe budget is due in March\nthird -line \"quoted\" $HOME\nlast line\n"
with open(os.path.join(OWN, "report.txt"), "w", encoding="utf-8", newline="\n") as f:
	f.write(REPORT)
with open(os.path.join(WORK, "plan one.txt"), "w", encoding="utf-8", newline="\n") as f:
	f.write("nothing here\nBudget 2027 is --not-an-option\n")
with open(os.path.join(WORK, "notes.txt"), "w", encoding="utf-8", newline="\n") as f:
	f.write("no match in this one\n")
SHA = hashlib.sha256(REPORT.encode("utf-8")).hexdigest()


class Task:
	def __init__(self, request):
		self.request, self.cancel = request, threading.Event()


CASES = (
	# (the request, the tool, what must be in the answer, what must not be)
	("use grep to find the lines that mention budget in my work folder", "grep", ("plan one.txt:2:Budget 2027 is --not-an-option",), ("notes.txt",)),
	("use grep to find the lines that mention --not-an-option in my work folder", "grep", ("plan one.txt:2:",), ()),
	("use grep to find the lines that mention zebra in my work folder", "grep", ("No line in those files has zebra.",), ()),
	("run wc on report.txt", "wc", ("4", "report.txt"), ()),
	("use wc to count the lines in report.txt", "wc", ("4", "report.txt"), ()),
	("show me report.txt with the tac tool", "tac", ("last line\nthird -line \"quoted\" $HOME\nthe budget is due in March\nfirst line",), ()),
	("with sha256sum, what's the checksum of report.txt", "sha256sum", (SHA,), ()),
	("use the head tool to read the first 2 lines of report.txt", "head", ("first line\nthe budget is due in March",), ("third", "last line")),
	("with the tail tool, read the last line of report.txt", "tail", ("last line",), ("first line",)),
	("number the lines of report.txt with nl", "nl", ("1", "first line", "4", "last line"), ()),
)


def main():
	sys.stdout.reconfigure(errors="replace")
	asked = []

	def user(question, labels):
		asked.append(question)
		return 0   # "Run it": every tool here only reads a file of this script's own

	def getTool(task, tool, request, closest):
		return ("closest", "") if closest else ("nothing", "")   # never a download from here

	keep = pskeep.Keep(os.path.join(BASE, "powershell"))
	where = pscheck.Where(cwd=OWN, home=BASE, own=[OWN], work=os.path.join(BASE, "w"), data=os.path.join(BASE, "vcdata"), addon=os.path.join(BASE, "vcaddon"), nvda=[], env={})
	flow = psflow.Flow(
		keep, lambda: where, lambda *a, **k: None, lambda *a, **k: psrun.program(*a, **k), user, lambda question: True,
		native=lambda path, arguments, **options: psrun.native(path, arguments, **options))
	tools = toolpacks.Tools(os.path.join(BASE, "vcdata", "tools"), run=lambda path, arguments, **options: psrun.native(path, arguments, **options))
	runner = psabilities.Runner(psabilities.Abilities(), lambda: flow, lambda: psabilities.Places({"documents": OWN}, where), ask=user, tools=tools, getTool=getTool)
	good = ran = skipped = 0
	try:
		for request, tool, needed, banned in CASES:
			found = tools.resolve(tool)
			if found is None:
				skipped += 1
				print(f"skipped  {tool} is not on this computer: {request}")
				continue
			count = len(asked)
			try:
				text, data, _changed, _made = runner.run(Task(request), request, True)
			except psabilities.AbilityError as e:
				text, data = f"(not done: {e})", {}
			ran += 1
			byTool = data.get("how") == "native" and data.get("tool") == tool
			right = byTool and all(part in text for part in needed) and not any(part in text for part in banned)
			good += bool(right)
			print(f"{'right' if right else 'WRONG':>5}  {request}")
			print(f"       {tool} at {found.path} ({found.how}); asked {len(asked) - count} time(s); how: {data.get('how')}")
			if not right:
				print("       it said: " + text.replace("\n", " | "))
		print(f"\n{good} of {ran} tool runs gave what they must; {skipped} skipped because the tool is not on this computer.")
		print("Nothing was installed, downloaded or removed.")
	finally:
		shutil.rmtree(BASE, ignore_errors=True)


if __name__ == "__main__":
	main()
