# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Tries VisionClaw's tools part from a terminal, without NVDA and without a model: what is on this computer, what
is closest to a tool that is not, and the question VisionClaw would ask before it downloads one. For developers,
and for whoever wants to hear the question before trusting VisionClaw with an install.

  python tools/tools_try.py --info                 what VisionClaw downloaded, what is here, what it can download
  python tools/tools_try.py --closest grep         whether grep is here, and what is closest where it is not
  python tools/tools_try.py --about tac            what a tool is for
  python tools/tools_try.py --question grep        the question VisionClaw would ask before the download, word for
                                                   word, and the command it would run after a yes; NOTHING IS RUN
  python tools/tools_try.py --get grep             THE REAL THING: asks the question on the terminal and, after you
                                                   type the number of a yes, has winget download and install it
  python tools/tools_try.py --remove coreutils     THE REAL THING: asks, and has winget uninstall what --get installed

Options: --data FOLDER, where the list tools.json is kept. For --get and --remove it must be given, so that what
was installed is written where it is found again: VisionClaw's own data folder, as
%APPDATA%\\nvda\\addons\\visionClaw\\data. For the others the default is a temporary folder that is removed.

--info, --closest, --about and --question only read: files, folders, the registry and, for --closest, what
PowerShell says it has (asked with VisionClaw's own fixed program, which only reads). Nothing is downloaded.

--get INSTALLS A PROGRAM FOR EVERY USER OF THIS COMPUTER, AS ADMINISTRATOR, after your yes. On a computer where
Windows gives administrator rights without asking, your answer here is the only question there is.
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
from visionClaw.claw import psalike, psfacts, toolpacks  # noqa: E402


class Task:
	def __init__(self, request):
		self.request, self.cancel = request, threading.Event()


def ask(question, choices):
	print()
	print(question)
	for number, choice in enumerate(choices, 1):
		print(f"  {number}. {choice}")
	try:
		typed = input("Type a number and press Enter (anything else means no): ").strip()
	except (EOFError, KeyboardInterrupt):
		return None
	return int(typed) - 1 if typed.isdigit() and 1 <= int(typed) <= len(choices) else None


def main():
	parser = argparse.ArgumentParser(description="Try VisionClaw's tools part from a terminal.")
	parser.add_argument("--info", action="store_true")
	parser.add_argument("--closest")
	parser.add_argument("--about")
	parser.add_argument("--question")
	parser.add_argument("--get")
	parser.add_argument("--remove")
	parser.add_argument("--data")
	options = parser.parse_args()
	real = bool(options.get or options.remove)
	if real and not options.data:
		sys.exit("For --get and --remove, say with --data where the list of tools is kept, so that what was installed is found again.")
	data = options.data or tempfile.mkdtemp(prefix="visionclaw-tools-try-")
	try:
		tools = toolpacks.Tools(os.path.join(data, toolpacks.FOLDER), run=lambda path, arguments, **more: psrun.native(path, arguments, **more))
		facts = psfacts.Facts(os.path.join(data, "powershell"), lambda *args, **more: psrun.program(*args, **more))
		if options.info:
			print(tools.infoText())
		if options.closest:
			print(tools.hereText(options.closest, facts))
		if options.about:
			print(tools.aboutText(options.about, facts))
		name = options.question or options.get
		if name:
			entry = toolpacks.packOf(name)
			if entry is None:
				print(psalike.said(tools.suggestion(name, facts)))
				print(f"VisionClaw downloads only what its own catalog holds, and that is {toolpacks.CATALOG[0]['name']}; {name} is not in it.")
				return
			wanted = psalike._bare(name) if psalike._bare(name) in entry["tools"] else ""
			winget = tools.winget()
			question = tools.question(entry, f"download {name}", wanted, facts, psrun.uacWords(), winget=bool(winget))
			choices = tools.choices(False)
			if options.question:
				print(question)
				for number, choice in enumerate(choices, 1):
					print(f"  {number}. {choice}")
				print()
				print("After a yes VisionClaw would run this, by its full path, with no shell:")
				print(f"  {winget or 'winget (not on this computer)'} {' '.join(tools.installArguments(entry))}")
				print("With the PATH chosen, the last argument would be: " + tools.installArguments(entry, True)[-1])
				print("Nothing was run.")
				return
			if tools.present(entry):
				print(f"{entry['name']} is on this computer already. Nothing was downloaded.")
				return
			problem = tools.roomProblem(entry) or ("" if winget else "winget is not on this computer. Nothing was downloaded.")
			if problem:
				print(problem)
				return
			index = ask(question, choices)
			choice = choices[index] if index is not None else choices[-1]
			if not choice.startswith("Yes"):
				print("You said no, so nothing was downloaded and nothing was changed.")
				return
			print("Waiting for winget; this can take a few minutes.")
			_worked, text = tools.install(entry, f"download {name}", "PATH" in choice, threading.Event())
			print(text)
		if options.remove:
			entry = toolpacks.packOf(options.remove)
			if entry is None:
				print(f"{options.remove} is nothing VisionClaw's catalog holds. Nothing was removed.")
				return
			if not tools.ours(entry):
				print(tools.remove(entry)[1])
				return
			if ask(tools.removeQuestion(entry), ["Yes, remove it", "No, leave it"]) != 0:
				print("You said no, so nothing was removed.")
				return
			print("Waiting for winget.")
			print(tools.remove(entry, threading.Event())[1])
	finally:
		if not options.data:
			shutil.rmtree(data, ignore_errors=True)


if __name__ == "__main__":
	main()
