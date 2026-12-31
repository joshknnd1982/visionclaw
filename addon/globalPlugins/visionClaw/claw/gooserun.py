# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Running a finished program of a coding project (docs/PLAN-goose.md; the owner, 2026-12-22: "Yes, build that"), as plain logic.

Which file of the project folder is the program, how it is worked (it only says something, it waits for what is typed, it opens a
window of its own, or it is a web page), what is asked before it runs, and what is said afterwards. The program is only read here;
goosetools.py runs it. What a program does when it runs cannot be said by reading it, and the question says so. No NVDA imports.
"""
import ast
import hashlib
import os
import re
import sys

from . import goose, host

if host.LINUX:
	from ..onlinux import finished as finished_

# How a program is worked.
SAYS, TYPED, WINDOW, PAGE, SCRIPT, NODE = "says", "typed", "window", "page", "script", "node"
KINDS = {".py": "Python", ".pyw": "Python", ".html": "a web page", ".htm": "a web page", ".ps1": "PowerShell", ".js": "Node.js", ".mjs": "Node.js", ".cjs": "Node.js", ".ts": "Node.js"}
PYTHON, JAVASCRIPT = (".py", ".pyw"), (".js", ".mjs", ".cjs", ".ts")
# Languages whose programs are built first: what is run is the .exe, or for Java the class that was built.
SOURCES = frozenset((".c", ".h", ".cc", ".cpp", ".cxx", ".hpp", ".cs", ".rs", ".go", ".java", ".kt", ".zig", ".nim", ".pas"))
# "attached": the copies of what the user attached to a task (claw/attached.py), which are no part of the program.
_NOT_BUILT = frozenset(("node_modules", ".git", "obj", "deps", "incremental", ".cargo", "venv", ".venv", "env", "site-packages", "CMakeFiles", "ref", "refint", "attached"))
_WAITS = re.compile(r"\b(?:w?scanf(?:_s)?|gets(?:_s)?|getchar|getline|_getch|fgets\s*\([^)]*stdin|(?:std::)?cin\s*>>|Console\.Read\w*|read_line|stdin\(\)|os\.Stdin|fmt\.Scan\w*|System\.in|System\.console|process\.stdin|readline)\b")
_SHOWS = re.compile(r"\b(?:javax\.swing|java\.awt|javafx)\b")
_JAVA_MAIN = re.compile(r"\bstatic\s+(?:public\s+)?void\s+main\s*\(")
SKIPPED = frozenset(("__pycache__", "node_modules", "venv", "env", "build", "dist", "tests", "test", "site-packages", "attached"))
MAX_FILES, MAX_BYTES, DEEP = 300, 1024 * 1024, 2
OFFERED = 6
_TEST = re.compile(r"^(?:test_.*|.*_tests?|.*\.test|.*\.spec|conftest|setup|__init__)$", re.IGNORECASE)
_MAIN = re.compile(r"^(?:main|__main__|app|run|start|game|program|index)$", re.IGNORECASE)
_TYPED = frozenset(("msvcrt", "curses", "getpass", "readline", "cmd", "prompt_toolkit", "keyboard", "pynput"))
_WINDOWS = frozenset(("tkinter", "wx", "pygame", "PyQt5", "PyQt6", "PySide2", "PySide6", "turtle", "pyglet", "arcade", "kivy", "customtkinter") + (("gi",) if host.LINUX else ()))
# Runs a program in a window of its own and keeps that window until Enter, so that its last words can be read. A fixed text:
# the program's file is an argument, never part of it.
STARTER = (
	"import runpy,sys,traceback\n"
	"sys.argv=sys.argv[1:]\n"
	"try:\n runpy.run_path(sys.argv[0],run_name='__main__')\n"
	"except SystemExit as e:\n"
	" if isinstance(e.code,str): print(e.code)\n"
	"except KeyboardInterrupt: pass\n"
	"except BaseException: traceback.print_exc()\n"
	"try: input('\\nThe program has ended. Press Enter to close this window. ')\n"
	"except (EOFError,KeyboardInterrupt): pass\n")

# The same for a program in any other language: its words and the user's typing are in the window.
HOLDER = (
	"import subprocess,sys\n"
	"try: subprocess.call(sys.argv[1:])\n"
	"except KeyboardInterrupt: pass\n"
	"try: input('\\nThe program has ended. Press Enter to close this window. ')\n"
	"except (EOFError,KeyboardInterrupt): pass\n")


class Program:
	"""One file of a project that can be run. name: its file as it is said. called: what the user hears of it once it runs; "" means its file. kind: how it is worked. about: its own first line, or ""."""

	__slots__ = ("path", "name", "kind", "about", "starts", "uses", "main", "called")

	def __init__(self, path, name, kind, about="", starts=False, uses=(), main=""):
		self.main = main  # Java: the class that is started
		self.called = ""
		self.path, self.name, self.kind, self.about, self.starts, self.uses = path, name, kind, about, starts, frozenset(uses)


	def saying(self, first=True):
		"""How it is called in a sentence: the user asked for their program and never has to know its files. first: at the start of it."""
		return self.name if not self.called else self.called if first else self.called[:1].lower() + self.called[1:]


def _text(path):
	try:
		if os.path.getsize(path) > MAX_BYTES:
			return ""
		with open(path, encoding="utf-8-sig", errors="replace") as f:
			return f.read()
	except OSError:
		return ""


def ours(path):
	"""Whether a file is VisionClaw's own part for speech or for sounds (claw/accessible.py), which is no program and none of the user's."""
	if os.path.basename(path).lower() not in ("speech.py", "speech.cs", "gamesound.py"):
		return False
	try:
		with open(path, encoding="utf-8", errors="replace") as f:
			return "made with VisionClaw" in f.read(600)
	except OSError:
		return False


def files(folder):
	"""Every file of the project that could be a program, as paths; what tools keep for themselves and tests left out."""
	found = []
	for at, folders, names in os.walk(folder):
		deep = os.path.relpath(at, folder).count(os.sep) + (at != folder)
		folders[:] = sorted(name for name in folders if name.lower() not in SKIPPED and not name.startswith(".")) if deep < DEEP else []
		for name in sorted(names):
			if os.path.splitext(name)[1].lower() in KINDS and not ours(os.path.join(at, name)):
				found.append(os.path.join(at, name))
				if len(found) >= MAX_FILES:
					return found
	return found


def _python(path, folder, seen=None):
	"""(modules and calls a Python program and the project's own modules it uses have, whether it has a start of its own,
	its first line about itself)."""
	seen = set() if seen is None else seen
	seen.add(os.path.normcase(path))
	try:
		tree = ast.parse(_text(path))
	except (SyntaxError, ValueError, RecursionError):
		return set(), True, ""
	used, starts = set(), False
	for node in ast.walk(tree):
		if isinstance(node, ast.Import):
			used.update(item.name.split(".")[0] for item in node.names)
		elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
			used.add(node.module.split(".")[0])
		elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "input":
			used.add("input()")
		elif isinstance(node, ast.Attribute) and node.attr == "stdin":
			used.add("input()")
	for node in tree.body:
		if isinstance(node, ast.If) and "__name__" in ast.dump(node.test):
			starts = True
		elif isinstance(node, (ast.For, ast.While, ast.With)) or isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
			starts = True
	about = (ast.get_docstring(tree) or "").strip().split("\n")[0].strip()
	for name in sorted(used):
		own = next((p for p in (os.path.join(os.path.dirname(path), name + ".py"), os.path.join(folder, name + ".py")) if os.path.isfile(p)), None)
		# VisionClaw's part for speech has a window of settings, which gives a program without one none.
		if own and not ours(own) and os.path.normcase(own) not in seen and len(seen) < MAX_FILES:
			used |= _python(own, folder, seen)[0]
	return used, starts, about


def programOf(path, folder):
	name, ending = os.path.relpath(path, folder).replace(os.sep, "/"), os.path.splitext(path)[1].lower()
	if ending == ".exe":
		# With VisionClaw's window around it (claw/building.py) it writes its words into a pipe where it is started with one, and waits for typing in that window.
		around, typed = _wrapped(path), _WAITS.search(_sources(folder)) is not None
		return Program(path, name, WINDOW if (typed if around else windowed(path)) else TYPED if typed else SAYS, starts=True)
	if host.LINUX and finished_.isBuilt(path):
		text = _sources(folder)
		return Program(path, name, WINDOW if finished_.shows(text) else TYPED if _WAITS.search(text) else SAYS, starts=True)
	if ending == ".java":
		text = _text(path)
		package = re.search(r"^\s*package\s+([\w.]+)\s*;", text, re.MULTILINE)
		stem = os.path.splitext(os.path.basename(path))[0]
		return Program(path, name, WINDOW if _SHOWS.search(text) else TYPED if _WAITS.search(text) else SAYS, starts=True, main=f"{package.group(1)}.{stem}" if package else stem)
	if ending in PYTHON:
		used, starts, about = _python(path, folder)
		kind = WINDOW if used & _WINDOWS else TYPED if "input()" in used or used & _TYPED else SAYS
		return Program(path, name, kind, about, starts, used)
	if ending == ".ps1":
		return Program(path, name, SCRIPT, starts=True)
	if ending in JAVASCRIPT:
		return Program(path, name, TYPED if _WAITS.search(_text(path)) else NODE, starts=True)
	title = re.search(r"<title[^>]*>([^<]{1,120})</title>", _text(path), re.IGNORECASE)
	return Program(path, name, PAGE, " ".join(title.group(1).split()) if title else "", True)


# A program with a window of its own in a language that is built: where it starts, and what shows its window.
_STARTS = {
	".cs": (re.compile(r"\bstatic\s+(?:async\s+)?(?:void|int|Task(?:<int>)?)\s+Main\s*\("), re.compile(r"\bApplication\s*\.\s*Run\s*\(")), ".java": (_JAVA_MAIN, re.compile(r"\bjavax\.swing\b")),
	**{ending: (re.compile(r"\bw?WinMain\s*\("), re.compile(r"\bCreateWindow(?:Ex)?[AW]?\s*\(|\bDialogBox\w*\s*\(")) for ending in (".c", ".cc", ".cpp", ".cxx")}}


def wholeWindow(path, folder):
	"""Whether a file that was just written is a whole program with a window of its own: it starts itself, and uses nothing that is not there. Goose cannot work a
	window, and VisionClaw starts such a program itself (claw/trystart.py), so there is nothing left for Goose to try. Only what is certain."""
	ending, text = os.path.splitext(path)[1].lower(), _text(path)
	if ending in _STARTS:
		return all(found.search(text) for found in _STARTS[ending]) and text.count("{") == text.count("}")
	if ending not in PYTHON:
		return False
	try:
		tree = ast.parse(text)
	except (SyntaxError, ValueError, RecursionError):
		return False
	for node in ast.walk(tree):
		for name in [item.name for item in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) else ():
			name = name.split(".")[0]
			if name != "wx" and name not in sys.stdlib_module_names and not any(os.path.exists(os.path.join(at, name + end)) for at in (os.path.dirname(path), folder) for end in (".py", "")):
				return False
	program = programOf(path, folder)
	return program.kind == WINDOW and "wx" in program.uses and program.starts


def waits(text):
	"""Whether a program's source, in a language that is built, waits for something typed."""
	return _WAITS.search(text) is not None


def _wrapped(path):
	from . import building
	return building.wrapped(path)


def windowed(path):
	"""Whether a built program has windows of its own (its header says which kind it is: 2 a window, 3 a console)."""
	try:
		with open(path, "rb") as f:
			head = f.read(4096)
		at = int.from_bytes(head[60:64], "little")
		return head[at:at + 4] == b"PE\0\0" and int.from_bytes(head[at + 24 + 68:at + 24 + 70], "little") == 2
	except OSError:
		return False


def isBuilt(path):
	"""Whether a file is a built program: an .exe, and on Linux also the script VisionClaw wrote to start one (building.linuxStart), and what a compiler made."""
	return path.lower().endswith(".exe") or host.LINUX and finished_.isBuilt(path)


def _walk(folder, endings, deep=6):
	for at, folders, names in os.walk(folder):
		folders[:] = sorted(name for name in folders if name not in _NOT_BUILT) if os.path.relpath(at, folder).count(os.sep) < deep else []
		for name in sorted(names):
			if os.path.splitext(name)[1].lower() in endings:
				yield os.path.join(at, name)


def sourcesOf(folder):
	"""The project's files that hold a program's source, as paths, and an Android app's manifest."""
	return list(_walk(folder, SOURCES | set(PYTHON) | set(JAVASCRIPT))) + [path for path in _walk(folder, (".xml",), 1) if os.path.basename(path).lower() == "androidmanifest.xml"]


def _sources(folder):
	"""The project's source files as one text, for what a built program waits for and reaches."""
	text = ""
	for path in _walk(folder, SOURCES):
		text += _text(path) + "\n"
		if len(text) > MAX_BYTES:
			break
	return text


# VisionClaw's installer, and the program that stands beside VisionClaw's window (building.INNER).
_SETUP = re.compile(r" (?:setup|text)\.exe$", re.IGNORECASE)


def _finished(path, folder):
	return os.path.relpath(path, folder).split(os.sep)[0].lower() == "dist"


def built(folder):
	"""The programs of a project that were built: of each name the newest .exe, and Java's classes with a start of their own."""
	if host.LINUX:
		found = finished_.built(folder) if next(_walk(folder, SOURCES), None) else ""
		return [programOf(found, folder)] if found else []
	newest = {}
	for path in _walk(folder, (".exe",)):
		stem = os.path.basename(path).lower()
		try:
			when = os.path.getmtime(path)
		except OSError:
			continue
		if stem not in newest or when > newest[stem][0]:
			newest[stem] = (when, path)
	paths = [(when, path) for when, path in newest.values() if not _TEST.match(os.path.splitext(os.path.basename(path))[0]) and not _SETUP.search(path)]
	# The finished program VisionClaw built (claw/building.py) stands for all the others while it is as new as the source. Python and
	# Node.js programs are run from their source, which starts faster and says more where something fails.
	sources = [path for path in _walk(folder, SOURCES) if not _finished(path, folder)]
	made = [(when, path) for when, path in paths if _finished(path, folder)]
	fresh = made if sources and made and max(made)[0] >= max(os.path.getmtime(path) for path in sources) else []
	if made:
		paths = fresh or [item for item in paths if item not in made]
	found = [programOf(path, folder) for _when, path in paths]
	if fresh:
		return found
	for path in _walk(folder, (".java",)):
		if _JAVA_MAIN.search(_text(path)):
			program = programOf(path, folder)
			if os.path.isfile(os.path.join(folder, "build", *program.main.split(".")) + ".class"):
				found.append(program)
	return found


def kept(command, given, python=""):
	"""What starts a program that waits for typing, in a window that stays until Enter. python: a Python that holds the window open;
	without one the window closes with the program."""
	if os.path.splitext(command[-1])[1].lower() in PYTHON:
		return [command[0], "-c", STARTER, command[-1], *given]
	return ([python, "-c", HOLDER] if python else []) + [*command, *given]


def find(folder, name="", project=""):
	"""The programs a request can mean, the likeliest first: one where the project says which it is. name: a file the user
	named; then only that one."""
	paths = files(folder)
	if name:
		wanted = name.replace("\\", "/").lower()
		paths = [path for path in paths + [item.path for item in built(folder)] if os.path.relpath(path, folder).replace(os.sep, "/").lower() == wanted
			or os.path.basename(path).lower() == os.path.basename(wanted)]
		return [programOf(path, folder) for path in paths]
	paths = [path for path in paths if not _TEST.match(os.path.splitext(os.path.basename(path))[0])]
	found = built(folder) + [programOf(path, folder) for path in paths]
	# A script beside a web page belongs to the page.
	if any(item.kind == PAGE for item in found):
		found = [item for item in found if os.path.splitext(item.path)[1].lower() not in JAVASCRIPT]

	def stem(item):
		return os.path.splitext(os.path.basename(item.path))[0]
	# What another program of the project uses is a part of that one, and is no program of its own.
	found = [item for item in found if not any(stem(item) in other.uses for other in found if other is not item)] or found
	found = [item for item in found if item.starts] or found
	bare = re.sub(r"[^a-z0-9]+", "", (project or os.path.basename(folder)).lower())
	for fits in (lambda item: re.sub(r"[^a-z0-9]+", "", stem(item).lower()) == bare, lambda item: bool(_MAIN.match(stem(item)))):
		sure = [item for item in found if fits(item) and "/" not in item.name]
		if len(sure) == 1:
			return sure
	return found


# What a program in a language is told by, where its file's name does not say it: every one of them must be there. Only what is certain.
_TOLD_BY = (
	(".html", (re.compile(r"^\s*(?:<!doctype html|<html\b)", re.IGNORECASE),)),
	(".go", (re.compile(r"^\s*package main\b", re.MULTILINE), re.compile(r"\bfunc main\s*\("))),
	(".rs", (re.compile(r"\bfn main\s*\(\s*\)"), re.compile(r"\blet\b|println!"))),
	(".java", (re.compile(r"\bpublic\s+static\s+void\s+main\s*\("),)),
	(".cs", (re.compile(r"\bstatic\s+(?:async\s+)?(?:void|int|Task)\s+Main\s*\("), re.compile(r"^\s*using\s+System\b", re.MULTILINE))),
	(".cpp", (re.compile(r"\b(?:int|void)\s+(?:main|WinMain|wWinMain)\s*\(|\bWinMain\s*\("), re.compile(r"\bstd::|#include\s*<iostream>"))),
	(".c", (re.compile(r"\b(?:int|void)\s+main\s*\("), re.compile(r"^\s*#include\s*<", re.MULTILINE))))
_FIRST_NAMES = {".py": "main.py", ".html": "index.html", ".go": "main.go", ".rs": "main.rs", ".java": "Main.java", ".cs": "Program.cs", ".cpp": "main.cpp", ".c": "main.c"}
# Files that are none of a program's own: notes, what a tool writes, pictures and sounds.
_NO_PROGRAM = frozenset((".md", ".json", ".log", ".csv", ".ini", ".cfg", ".toml", ".yml", ".yaml", ".xml", ".css", ".png", ".jpg", ".gif", ".ico", ".wav", ".mp3", ".zip", ".exe", ".dll", ".pdb", ".lock", ".cmd", ".bat", ".sh"))


def _languageOf(text):
	"""The ending the file of this program should have, told from what is in it, or ""."""
	for ending, marks in _TOLD_BY:
		if all(mark.search(text) for mark in marks):
			return ending
	try:
		tree = ast.parse(text)
	except (SyntaxError, ValueError, RecursionError):
		return ""
	makes = any(isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.ClassDef)) for node in tree.body)
	starts = any(isinstance(node, (ast.If, ast.For, ast.While, ast.With)) or isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) for node in tree.body)
	return ".py" if starts and (makes or re.search(r"\b(?:print|input)\s*\(", text)) else ""


def misnamed(folder):
	"""(the file's name now, the name it should have) of a program in a project whose file nobody would take for one, or None: looked for only where the project has no other program, by what is in the
	files. Found inside NVDA on 2026-12-24: the real Qwen3 14B wrote a right program into C.2026.122411190005. The owner: "it must look for the needed program to run"."""
	if files(folder) or sourcesOf(folder):
		return None
	found = []
	for at, folders, names in os.walk(folder):
		deep = os.path.relpath(at, folder).count(os.sep) + (at != folder)
		folders[:] = sorted(name for name in folders if name.lower() not in SKIPPED and not name.startswith(".")) if deep < DEEP else []
		for name in sorted(names):
			path = os.path.join(at, name)
			if name.startswith(".") or name == goose.AGENTS or os.path.splitext(name)[1].lower() in _NO_PROGRAM or len(found) > MAX_FILES:
				continue
			text = _text(path)
			ending = "" if "\0" in text[:4096] or not text.strip() else _languageOf(text)
			if ending:
				stem = os.path.splitext(name)[0]
				kept = stem + ending if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{1,40}", stem) and ending != ".java" else _FIRST_NAMES[ending]
				found.append((os.path.relpath(path, folder), os.path.join(os.path.dirname(os.path.relpath(path, folder)), kept)))
	if len(found) != 1 or os.path.lexists(os.path.join(folder, found[0][1])):
		return None  # none, or several, or the right name is taken
	return found[0]


def rename(folder):
	"""The file of a program that nobody would take for one gets its right name. (the old name, the new one), or None."""
	found = misnamed(folder)
	if found is not None:
		os.rename(os.path.join(folder, found[0]), os.path.join(folder, found[1]))
	return found


def mark(folder):
	"""What the project's programs are now, as one text: another one means that a program was changed since."""
	whole = hashlib.sha256()
	for path in dict.fromkeys(files(folder) + [item.path for item in built(folder)]):
		whole.update(os.path.relpath(path, folder).encode("utf-8", "replace") + b"\0")
		try:
			with open(path, "rb") as f:
				whole.update(hashlib.sha256(f.read()).digest())
		except OSError:
			pass
	return whole.hexdigest()


YES, ALWAYS, NO = "Yes, run it", "Yes, and do not ask again until it is changed", "No"
_HOW = {
	SAYS: "VisionClaw then says what it says.",
	TYPED: "It waits for what you type, so it opens in a window of its own; what you type goes to the program.",
	WINDOW: "It opens a window of its own.",
	PAGE: "It opens in your web browser.",
	NODE: "VisionClaw then says what it says.",
}


def question(program, project, folder, given=""):
	"""What is asked before a program runs. project: "" for a file in no project. given: the options the user typed for it."""
	reason = ""
	if program.kind != PAGE:
		reason = goose.reaches(_sources(folder) if isBuilt(program.path) else _text(program.path), folder)
	first = (
		f"Open {program.name}, the web page of your project {project}?" if program.kind == PAGE else f"Run {program.name}, the program of your project {project}?") if project else (
		f"{'Open' if program.kind == PAGE else 'Run'} {program.name}, the file you named, in {folder}?")
	return (
		first + (f" It is given: {given}." if given else "")
		+ (f" It says of itself: {program.about.rstrip('.')}." if program.about else "")
		+ f" {_HOW[program.kind]} VisionClaw cannot say for certain what a program does when it runs."
		+ (f" Look twice: {reason}." if reason else ""))


def toRepair(project):
	return "" if not project else f"To have it corrected, say: ask Goose to correct the error in my {project} project."


# What a screen reader cannot make sense of in the output of a command or program: colours and movements of the cursor, frames, bars and spinners drawn of signs.
_ESCAPES = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|[PX^_][^\x1b]*\x1b\\|[@-Z\\-_])")
_DRAWN = re.compile(r"[\u2500-\u259f\u2800-\u28ff\ue0a0-\ue0d4]+")


def readable(text):
	"""The output of a command or program as lines that can be heard: of a line that was written over again and again, such as a progress bar, what stood there last;
	no colours, and no frames or bars. Every word and number stays."""
	lines = []
	for line in _ESCAPES.sub("", str(text or "").replace("\r\n", "\n")).split("\n"):
		line = next((part for part in reversed(line.split("\r")) if part.strip()), "")
		while "\b" in line:
			line = re.sub(r"[^\b]\x08|^\x08+", "", line)
		bare = _DRAWN.sub(" ", line) if _DRAWN.search(line) else line
		if bare.strip() or not line.strip():
			lines.append(re.sub(r"[ \t]{2,}", "  ", bare).strip() if bare != line else line)
	return "\n".join(lines)


def opens(project):
	"""Said after a finished program whose words VisionClaw said: that it has a window of its own to read them in."""
	return f"To read it in its own window, which stays open, say: open my {project} program."


def noWindow(program, project):
	"""What is said of a program with a window that ended at once, without an error, and showed nothing."""
	who = f"my {project} program" if project else program.name
	return (
		f"{program.saying()} ended at once, and no window of it came up. Your computer is fine; there is a mistake in the program, and VisionClaw could not correct it by itself. "
		f"To have it corrected, say: ask Goose to correct {who}, because no window of it comes up.")


def outcome(program, done, project, seconds):
	"""What is said after a program that only says something has run: its own words whole, and how it ended.
	done: psrun.Done."""
	said, wrong = readable(done.out).strip(), readable(done.err).strip()
	text = f"{program.saying()} says:\n{said}" if said else f"{program.saying()} said nothing."
	if done.ended == "stopped":
		return f"You stopped {program.saying(False)}." + (f" Until then it said:\n{said}" if said else "")
	if done.ended == "timeout":
		return f"{program.saying()} was still running after {seconds} seconds, so VisionClaw ended it." + (f" Until then it said:\n{said}" if said else " It had said nothing.")
	if done.ended == "too-much":
		return f"{program.saying()} wrote more than VisionClaw takes, so it was ended. It began:\n{said}"
	if done.ended:
		return f"{program.saying()} did not start. {done.problem}".strip()
	if done.exit:
		last = wrong.split("\n")[-1].strip() if wrong else ""
		if "Traceback (most recent call last)" in wrong:
			at = re.findall(r'File "([^"]+)", line (\d+)', wrong)
			where = next(((os.path.basename(path), line) for path, line in reversed(at) if os.path.dirname(path).lower().startswith(os.path.dirname(program.path).lower())), None)
			return f"{program.saying()} stopped with an error: {last}" + (f", in line {where[1]} of {where[0]}" if where else "") + ". " + (f"Before that it said:\n{said}\n" if said else "") + toRepair(project)
		return f"{text}\n" + (f"It also reported:\n{wrong}\n" if wrong else "") + f"It ended with the number {done.exit}, which mostly means that something went wrong."
	return text + (f"\nIt also reported:\n{wrong}" if wrong else "")
