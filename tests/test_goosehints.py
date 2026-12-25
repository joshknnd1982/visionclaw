# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The file .goosehints and the notes beside it as plain logic (claw/goosehints.py): the user's own words are never lost, the notes VisionClaw brings, what
is on the computer, what was done, what went wrong, and the words that ask for a hint. No model, no Goose; only files in a folder of the test's own."""
import json
import os
import re
import shutil
import sys
import tempfile
import time

import harness
from visionClaw.claw import building, goose, goosehints as h, languages as L, planner, reading

# How Goose 1.64.0 finds a file to put in (crates/goose/src/hints/import_files.rs, FILE_REFERENCE_REGEX).
IMPORT = re.compile(r"(?:^|\s)@([a-zA-Z0-9_\-./]+(?:\.[a-zA-Z0-9]+)+|[A-Z][a-zA-Z0-9_\-]*|[a-zA-Z0-9_\-./]*[./][a-zA-Z0-9_\-./]*)")


def file():
	first = h.compose("Garden", "", ("commands", "python"), ("done-before",))
	assert first.startswith("# Hints for Goose: Garden\n") and h.isOurs(first) and h.split(first) == ("", ""), first
	assert IMPORT.findall(first) == [".goosenotes/commands.md", ".goosenotes/python.md"] and h.notesIn(first) == (["commands", "python"], ["done-before"]), first
	# Written again for the next task: the same, and another list.
	assert h.compose("Garden", first, ("commands", "python"), ("done-before",)) == first
	# The user's words, wherever they put them: under their heading, above it, behind VisionClaw's part, with a heading of their own.
	mine = first.replace("## Your own hints\n", "## Your own hints\n\n- Use metric units.\nThe seeds come from my sister.\n")
	mine = mine.replace("## Your own hints", "Read this first.\n\n## Your own hints") + "\nNever use red.\n"
	again = h.compose("Garden", mine, ("rust",))
	for words in ("Read this first.", "- Use metric units.", "The seeds come from my sister.", "Never use red."):
		assert again.count(words) == 1, (words, again)
	assert h.compose("Garden", again, ("rust",)) == again and "commands" not in again and h.items(h.split(again)[1]) == ["Use metric units.", "The seeds come from my sister.", "Never use red."], again
	# One more, the same one again, and taken out by its words, as the last one, and all of them.
	more = h.withHint(again, "Always say the month.", "Garden")
	assert h.notesIn(more) == (["rust"], []) and h.items(h.split(more)[1])[-1] == "Always say the month." and h.withHint(more, "always say the MONTH.", "Garden") is None
	left, gone = h.withoutHints(more, "the hint about units", "Garden")
	assert gone == ["Use metric units."] and "sister" in left and "Read this first." in left and h.notesIn(left) == (["rust"], []), (left, gone)
	assert h.withoutHints(more, "last")[1] == ["Always say the month."] and h.withoutHints(more, "snow") == (more, [])
	none, gone = h.withoutHints(more, "all", "Garden")
	assert len(gone) == 4 and h.items(h.split(none)[1]) == [] and "Read this first." in none
	# A file with no words of VisionClaw's is somebody else's.
	assert not h.isOurs("Use tabs.\n") and h.split("Use tabs.\n") == ("Use tabs.", "")
	everywhere = h.compose("", "Use tabs.\n", (h.EVERYWHERE,))
	assert everywhere.startswith("Use tabs.\n\n## Your own hints\n") and h.compose("", everywhere, (h.EVERYWHERE,)) == everywhere, everywhere


def onDisk(folder):
	project = os.path.join(folder, "Garden")
	os.makedirs(project)
	notes = [("commands", h.shipped("commands")), (h.COMPUTER, h.computer()), (h.DONE, ""), ("python", h.shipped("python")), ("game", h.shipped("game"))]
	now, later = h.write(project, "Garden", notes, 1100)
	assert now == ["commands", h.COMPUTER] and later == ["python", "game"], (now, later)
	at = os.path.join(project, ".goosenotes")
	assert sorted(os.listdir(at)) == ["commands.md", "game.md", "python.md", "this-computer.md"] and sorted(os.listdir(project)) == [".goosehints", ".goosenotes"]
	with open(os.path.join(at, "mine.md"), "w") as f:
		f.write("my own note\n")
	before = os.stat(os.path.join(at, "commands.md")).st_mtime_ns
	assert h.write(project, "Garden", notes[:2], 5000) == (["commands", h.COMPUTER], []), "the notes of the task before are gone and the user's own stays"
	assert sorted(os.listdir(at)) == ["commands.md", "mine.md", "this-computer.md"] and os.stat(os.path.join(at, "commands.md")).st_mtime_ns == before
	# They are no work of Goose's, and its model does not write in them.
	assert building.stateOf(project) == {}
	for name in (".goosehints", ".goosenotes/commands.md", ".goosehints.local", ".GooseHints"):
		for tool in (goose.WRITE, goose.EDIT):
			judged = goose.judge(tool, {"path": name, "content": "x", "before": "a", "after": "b"}, project, free=True)
			assert judged.answer == goose.REFUSE and "They are yours" in judged.why, (name, judged.answer)
	assert goose.judge(goose.WRITE, {"path": "docs/.goosehints", "content": "x"}, project).answer == goose.ALLOW
	assert h.environment(project) == {} and h.leftOut(project) == ["/.goosenotes/", "/.goosehints"]
	h.clear(project)
	assert sorted(os.listdir(project)) == [".goosenotes"] and os.listdir(at) == ["mine.md"]
	# Somebody else's file of that name stays, and Goose is told of the second name in the way it reads one.
	with open(os.path.join(project, ".goosehints"), "w") as f:
		f.write("Use tabs.\n")
	h.write(project, "Garden", notes[:1], 5000)
	assert h.read(os.path.join(project, ".goosehints")) == "Use tabs.\n" and json.loads(h.environment(project)["CONTEXT_FILE_NAMES"]) == [".goosehints", "AGENTS.md", ".goosehints.local"]
	assert h.leftOut(project) == ["/.goosenotes/", "/.goosehints.local"]
	# A file saved by Notepad, with its mark at the start and Windows' ends of lines, is read like any other.
	path = os.path.join(project, ".goosehints.local")
	text = h.withHint(h.read(path), "Use metric units.", "Garden")
	with open(path, "w", encoding="utf-8-sig", newline="\r\n") as f:
		f.write(text)
	h.write(project, "Garden", notes[:1], 5000)
	assert h.items(h.split(h.read(path))[1]) == ["Use metric units."] and h.read(path).count("# Hints for Goose") == 1


def brought():
	"""The notes VisionClaw brings: short, plain, and none of them can be taken for a file to be put in."""
	names = [name[:-3] for name in os.listdir(h.SHIPPED)]
	known = {h.COMMANDS, h.CHANGING, h.GAME, h.AUDIO, h.KEEPING, h.WINDOW} | {name for group in h._FOR.values() for name in group}
	assert set(names) == known and not set(names) & set(h.MADE) and set(names) | set(h.MADE) == set(h._ORDER) and all(name in h._PLAIN for name in h._ORDER), set(names) ^ known
	for name in names:
		text = h.shipped(name)
		assert text.startswith("# ") and len(text) <= (1700 if name == h.WINDOW else 1200) and text.isascii() and "```" not in text and not IMPORT.search(text), name
		assert all(line.startswith(("# ", "- ")) or not line for line in text.splitlines()), name
	assert not IMPORT.search(h.everywhere()) and "NVDA" in h.everywhere() and len(h.everywhere()) < 900
	choose = h.choose
	assert choose("", "write a dice game", wx=True) == ["commands", "python-window", "python", "game"]
	assert choose(L.PYTHON, "write a tool for the command line", console=True, wx=True) == ["commands", "python"]
	assert choose(L.PYTHON, "add a list that is saved", ("import wx\n",), wx=True, fresh=False) == ["commands", "python-window", "changing-files", "python", "keeping-data"]
	assert choose(L.PYTHON, "fix the sum", ("print(1)\n",), wx=True, fresh=False) == ["commands", "changing-files", "python"]
	assert choose(L.RUST, "write a quiz") == ["commands", "rust", "game"] and choose(L.WEB, "a page with my notes") == ["commands", "web-page"]
	assert choose(L.CSHARP, "write a clock", linux="only") == ["commands"] and choose("", "copy a video", coding=False) == ["commands"] and choose("", "x", coding=False, powershell=False) == []
	# How much of it: what the model holds, and how fast it reads here.
	assert reading.gooseNotes(16384) == reading.GOOSE_NOTES and reading.gooseNotes(8192) < reading.GOOSE_NOTES and reading.gooseNotes(32768, 2.6) == reading.GOOSE_NOTES
	assert reading.gooseNotes(32768, 8.0) == 2500 and reading.gooseNotes(32768, 60.0) == reading.GOOSE_NOTES_LEAST
	assert sum(len(h.shipped(name)) for name in ("commands", "python-window", "python", "game")) + 900 < reading.GOOSE_NOTES


def made():
	"""What plain code writes of this computer, the project and what came before."""
	text = h.computer(("3.15.2", {"wxPython": "4.3.2", "pip": "26", "numpy": "3", "Pillow": "12", "pytest_x": "1"}, ["imp", "cgi"]), "python", "Windows 11")
	assert "Python 3.15.2 is started with the word python." in text and "numpy, Pillow (import PIL), pytest_x, wxPython 4.3.2 (import wx)." in text and "pip" not in text and "modules imp, cgi." in text, text
	assert "No package is here" in h.computer(("3.13.1", {"pip": "1"}, [])) and "and 5 more" in h.computer(("3.13", {f"p{number}": "1" for number in range(45)}, []))
	# The program that asks Python runs, and says what this very Python says.
	import subprocess
	version, packages, gone = json.loads(subprocess.run([sys.executable, "-c", h.PYTHON_FACTS], capture_output=True, text=True, timeout=60).stdout)
	assert version == sys.version.split()[0] and isinstance(packages, dict) and all(name not in sys.stdlib_module_names for name in gone)
	# Which files there are: for several, or a long one.
	window = "import wx\n\n\nclass Timer(wx.Frame):\n\tdef __init__(self):\n\t\tpass\n\n\tdef onStart(self, event):\n\t\tpass\n\n\ndef main():\n\tpass\n"
	# One short file is only named: until 2026-12-24 nothing told a model its name, and it looked for one that was gone.
	assert h.files({"timer.py": window}).endswith("\n\n- timer.py is the whole program.") and h.files({}) == ""
	text = h.files({"timer.py": window, "src/a.rs": "pub fn roll() {}\nstruct Die;\n", "B.cs": "public class Board { }\n", "a.go": "func (d Die) Roll() int {\n}\n", "x.js": "export function go() {}\n",
		"m.c": "#include <stdio.h>\nstatic int add(int a, int b)\n{\n}\nint main(void) {\n}\n", "s.ps1": "function Get-Seed {\n}\n", "broken.py": "def (\n"}, ["speech.py"])
	for line in ("- timer.py, 13 lines: class Timer in line 4, Timer.__init__ in line 5, Timer.onStart in line 8, main in line 12.", "roll in line 1, Die in line 2.", "Board in line 1.", "Roll in line 1.", "go in line 1.",
			"add in line 2, main in line 5.", "Get-Seed in line 1.", "- broken.py, 1 line.", "- speech.py is VisionClaw's own part. Leave it as it is."):
		assert line in text, (line, text)
	# What was done: the newest first, the user's words whole, and what does not fit is said to be left out.
	# A file that got another name, or is gone, is not named as if it were there.
	old = h.entry("2026-12-24", "write a walk", ["C.2026.122411190005", "a.py"], ["b.py"], ["c.py"])
	assert h.renamed([old], "C.2026.122411190005", "main.py")[0]["how"] == "It made main.py, a.py. It changed b.py. It took away c.py." and h.renamed([old], "a.p", "x")[0] == old and h.renamed(None, "a", "b") == []
	assert h.still(old["how"], lambda name: name in ("a.py", "b.py")) == "It made a.py. It changed b.py. It took away c.py." and h.still(old["how"], lambda name: False) == "It took away c.py." and h.still("No file was changed.", lambda name: False) == "No file was changed."
	assert "write a walk. It took away c.py." in h.done([old], there=lambda name: False) and "C.2026.122411190005" in h.done([old])
	first, second = h.entry("2026-12-23", "write a timer.", ["timer.py"]), h.entry("2026-12-24", "add a bell", (), ["timer.py"])
	second["undone"] = True
	text = h.done([first, second])
	assert text.index("add a bell. It changed timer.py. The person put this back again") < text.index("write a timer. It made timer.py."), text
	long = h.entry("2026-12-22", "word " * 300)
	assert "word" not in h.done([long, first]) and "- 1 earlier task not told here." in h.done([long, first]) and h.done([]) == h.done([long]) == ""


def errors():
	"""An error is kept as a fact about a library or this computer, never as something of the project's own."""
	own = h.ownNames({"game.py": "class Board:\n\tdef roll(self):\n\t\tpass\n\ndef start():\n\tpass\n"})
	assert {"game", "Board", "roll", "start"} <= own
	for ident, said, wanted in (
			(L.PYTHON, "Traceback\nModuleNotFoundError: No module named 'playsound'\n", "The module playsound is not on this computer."),
			(L.PYTHON, "AttributeError: module 'wx' has no attribute 'NumberEntry'", "The module wx has no NumberEntry."),
			(L.PYTHON, "AttributeError: 'TextCtrl' object has no attribute 'SetText'. Did you mean: 'SetHint'?", "A thing of the class TextCtrl has no SetText."),
			(L.PYTHON, "TypeError: SpinCtrl.__init__() got an unexpected keyword argument 'maximum'", "SpinCtrl.__init__ takes no argument called maximum."),
			(L.PYTHON, "TypeError: StaticText(): arguments did not match any overloaded call:\n  overload 1", "StaticText was called with arguments of a kind it does not take."),
			(L.PYTHON, "TypeError: TextCtrl(): arguments did not match any overloaded call:\n  overload 1: too many arguments\n  overload 2: 'readonly' is not a valid keyword argument", "TextCtrl takes no argument called readonly."),
			(L.PYTHON, "TypeError: TextEntry.SetValue(): argument 1 has unexpected type 'int'", "TextEntry.SetValue does not take a value of the kind int as its argument 1."),
			(L.PYTHON, "wx._core.wxAssertionError: C++ assertion \"Assert failure\" failed at ..\\..\\src\\common\\textcmn.cpp(947) in SetLabel(): Use SetValue() or ChangeValue() instead.", "wxPython stopped a program in SetLabel: Use SetValue() or ChangeValue() instead."),
			(L.CSHARP, "a.cs(3,7): error CS0246: The type or namespace name 'Newtonsoft' could not be found", "C# has no type or namespace called Newtonsoft here."),
			(L.CSHARP, "a.cs(9,3): error CS0117: 'Console' does not contain a definition for 'WriteLn'", "Console has no WriteLn."),
			(L.RUST, "error[E0432]: unresolved import `rand`\n", "There is no crate rand here: only Rust's own library is."),
			(L.GO, "main.go:4:2: no required module provides package github.com/faiface/beep; to add it:", "The Go package github.com/faiface/beep is not here."),
			(L.NODE, "Error: Cannot find module 'inquirer'\nRequire stack:", "The Node.js package inquirer is not here."),
			(L.JAVA, "A.java:1: error: package com.google.gson does not exist", "The Java package com.google.gson is not here."),
			(L.C, "a.c(1): fatal error C1083: Cannot open include file: 'curses.h': No such file or directory", "The header curses.h is not here.")):
		assert h.mistakes(said, own) == [(ident, wanted)], (said, h.mistakes(said, own))
	for said in ("AttributeError: 'Board' object has no attribute 'rol'", "AttributeError: module 'game' has no attribute 'x'", "AttributeError: 'NoneType' object has no attribute 'x'", "NameError: name 'score' is not defined", "ZeroDivisionError: division by zero",
			"FileNotFoundError: [Errno 2] No such file or directory: 'C:\\\\Users\\\\a\\\\b.txt'", "It works.", ""):
		assert h.mistakes(said, own) == [], (said, h.mistakes(said, own))
	kept = {}
	assert not h.keepMistakes(kept, [], 1) and h.mistakesNote(kept, L.PYTHON) == ""
	for number in range(60):
		h.keepMistakes(kept, [(L.PYTHON, f"The module m{number} is not on this computer.")], number)
	h.keepMistakes(kept, [(L.PYTHON, "The module m30 is not on this computer."), (L.C, "The header a.h is not here.")], 70)
	assert len(kept[L.PYTHON]) == h.MAX_MISTAKES and "m0 " not in str(kept)
	note = h.mistakesNote(kept, "")
	# A library the words ask for, or that is here by now, is no mistake: told so, the model wrote its way around it (inside NVDA, 2026-12-24).
	there = {L.PYTHON: {"The module holidays is not on this computer.": [2, 1], "The module bs4 is not on this computer.": [1, 1], "The module wx has no NumberEntry.": [1, 1]}}
	assert h.mistakesNote(there, L.PYTHON).count("\n- ") == 3 and "holidays" not in h.mistakesNote(there, L.PYTHON, "use the library holidays") and "bs4" in h.mistakesNote(there, L.PYTHON, "use the library holidays")
	assert "bs4" not in h.mistakesNote(there, L.PYTHON, "with beautifulsoup4") and "bs4" not in h.mistakesNote(there, L.PYTHON, "", {"beautifulsoup4": "4.14"}) and "NumberEntry" in h.mistakesNote(there, L.PYTHON, "wx", {"wxPython": "4"})
	assert note.count("\n- ") == h.MISTAKES_TOLD and note.index("m30") < note.index("m59") and "a.h" not in note and "a.h" in h.mistakesNote(kept, L.CPP), note


def words():
	with open(os.path.join(harness.ROOT, "tests", "eval", "requests-goosehints.json"), encoding="utf-8") as f:
		cases = [(item["request"], item["do"], item["project"]) for item in json.load(f)["requests"]]
	# This one is about what VisionClaw learned (claw/learnrules.py), so it stands here and not among the requests that are not.
	cases += [("forget what you learned about my garden project", "", ""), ("forget the hint about metric units", "forget", ""), ("forget the hints of the lesson", "", ""), ("forget what I said about units", "", "")]
	goose.setState(True, goose.ASK_ME, ["Garden", "Dice game", "Talking countdown timer"])
	try:
		wrong = []
		for text, do, project in cases:
			found = goose.wish(text) or {}
			got = (found.get("do", ""), found.get("project", "") if found.get("do") else "")
			job = {"": None, "read": goose.HINTS}.get(do, goose.HINT)
			if got != (do, project) or job and planner.hint(text) != job or not job and planner.hint(text) in (goose.HINT, goose.HINTS):
				wrong.append((text, got, planner.hint(text)))
		print(f"{len(cases) - len(wrong)} of {len(cases)} wordings")
		for item in wrong:
			print("  ", item)
		assert len(wrong) <= int(os.environ.get("VC_MAY", "0")), wrong
		# The user's own words, as they said them, without where they are for.
		for text, what in (("tell goose to always use metric units in my Garden project", "Always use metric units."), ("from now on goose should write the comments in German", "Write the comments in German."),
				("tell goose to use British spelling from now on", "Use British spelling."), ("add a hint to my garden project: seeds, not plants!", "Seeds, not plants."), ("tell goose to remember that my friends use Windows 10", "My friends use Windows 10.")):
			assert goose.wish(text)["what"] == what, (text, goose.wish(text))
		assert goose.HINT in planner._SURE and goose.HINTS in planner._SURE and goose.handsOver("tell goose to always fire up a wee menu") and goose.HINTS in goose.LOOKING
	finally:
		goose.setState(False)


def main():
	folder = tempfile.mkdtemp(prefix="visionclaw-test-hints-")
	try:
		started = time.monotonic()
		file()
		onDisk(folder)
		brought()
		made()
		errors()
		words()
		print(f"{time.monotonic() - started:.1f} seconds")
		print("OK")
	finally:
		shutil.rmtree(folder, ignore_errors=True)


main()
