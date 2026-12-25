# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""What Goose's model is given to know before it begins: the file .goosehints of a project and the short Markdown notes beside it, as plain logic.

The owner, 2026-12-24: "make visionclaw plus goose, always use .goosehints files to help it as much as possible. I want coding to be as best as you can
make it for local computers, local offline coding", and: "visionclaw plus goose must help the AI models as much as possible with goosehints file plus
other markdown notes so users have the most capability on their local machines."

Read in Goose 1.64.0's source on 2026-12-24 (read it again for a newer Goose):
- crates/goose/src/hints/load_hints.rs: .goosehints first, then AGENTS.md, in the folder of the session and up to the top of its git project; before them
  the files of the same names in Goose's own settings folder. The names can be set with CONTEXT_FILE_NAMES, a list in JSON.
- crates/goose/src/hints/import_files.rs: "@" and a file's name, after a space or at the start of a line, puts that file's text in its place. The name may hold
  letters, digits, _ - . and /; the file must lie inside the project, and one that .gitignore names is left out.
- crates/goose/src/agents/state_machine/inference_preparation.rs: all of it is read again for every single question to the model, not only when the
  session starts, as its guide says. So it stands before everything else the model reads, and whatever changes in it while a task runs has the engine read
  the whole conversation again. On the owner's computer Qwen3 14B reads about 100 pieces a second (coder.log, 2026-12-23): the notes are short, plain
  code chooses the few that fit the task, and they are written before a task and left alone while it runs. A program's own file is never put in with "@":
  every change of it would cost that reading.

What is where, in a project's folder:
- .goosehints: the user's own hints, which VisionClaw never changes by itself, and the list of the notes for this task. Where somebody else's file of that name is
  there already, that one stays as it is and VisionClaw's is .goosehints.local.
- .goosenotes: the notes, written again before every task. What VisionClaw brings (claw/goosenotes), what is on this computer, what was done before in this
  project, which files it has, and the mistakes that programs written here have shown.
Both are left out of git's record (gitjobs.leaveOut): they tell of this computer, so they are not published, and undoing a task leaves them alone.

A model writes none of it. No NVDA imports.
"""
import ast
import os
import re

from . import languages as L, safewrite

HINTS, LOCAL, FOLDER = ".goosehints", ".goosehints.local", ".goosenotes"
OWN, NOTES = "## Your own hints", "## Notes from VisionClaw"
_TITLE = "# Hints for Goose"
_INTRO = "Goose reads this file at every step. Your own hints come under the next heading. VisionClaw writes the last part again before every task."
_SAYS = "These notes fit this task:"
_MORE = "Read these only when you need them: "
SHIPPED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "goosenotes")

# --- The file ---


def _ours(line):
	line = line.strip()
	return line in (_INTRO, _SAYS, NOTES) or line.startswith((_TITLE, _MORE, "@" + FOLDER + "/"))


def isOurs(text):
	"""Whether a .goosehints was written by VisionClaw, or has its part."""
	return any(line.strip() == NOTES for line in str(text or "").splitlines())


def split(text):
	"""(what stands before the user's hints and is not VisionClaw's, the user's own hints). Nothing the user wrote is left out: what they put behind
	VisionClaw's part counts as a hint of theirs."""
	lead, own, part = [], [], None
	for line in str(text or "").splitlines():
		bare = line.strip()
		if bare == OWN:
			part = own
		elif bare == NOTES:
			part = own
			own.append("")
		elif not _ours(line):
			(lead if part is None else own).append(line.rstrip())
	tidy = lambda lines: re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()  # noqa: E731
	return tidy(lead), tidy(own)


def notesIn(text):
	"""The notes a file names now: those that are put in, and those that are only named."""
	later = next((line for line in str(text or "").splitlines() if line.startswith(_MORE)), "")
	return re.findall(rf"(?m)^@{re.escape(FOLDER)}/([\w-]+)\.md\s*$", str(text or "")), re.findall(rf"{re.escape(FOLDER)}/([\w-]+)\.md", later)


def compose(name, text, now, later=(), own=None):
	"""The whole file. name: the project, or "" for the hints of every project. text: the file as it is, or "". now, later: the notes that are put in, and those that are
	only named. own: the user's hints, where they are to be others than those in it."""
	lead, there = split(text)
	mine = not str(text or "").strip() or _TITLE in text
	parts = [f"{_TITLE}: {name}" if name else f"{_TITLE} in every project", _INTRO] if mine else []
	parts += [lead, OWN, there if own is None else own, NOTES]
	if now:
		parts += [_SAYS, "\n".join(f"@{FOLDER}/{note}.md" for note in now)]
	if later:
		parts.append(_MORE + ", ".join(f"{FOLDER}/{note}.md" for note in later))
	return "\n\n".join(part for part in parts if part) + "\n"


def items(own):
	"""The user's hints one by one, as they are read out."""
	return [found.group(1).strip() for found in (re.match(r"^\s*(?:[-*+]\s+)?([^#\s].*)$", line) for line in str(own or "").splitlines()) if found]


def withHint(text, hint, name=""):
	"""The file with one more hint of the user's, or None where it is there already."""
	_lead, own = split(text)
	if hint.lower() in (item.lower() for item in items(own)):
		return None
	return compose(name, text, *notesIn(text), own=(own + "\n" if own else "") + "- " + hint)


def withoutHints(text, which, name=""):
	"""(the file without the hints meant, those hints). which: "all", "last", or words of the hint."""
	_lead, own = split(text)
	there = items(own)
	if which == "all":
		gone = there
	elif which == "last":
		gone = there[-1:]
	else:
		telling = [word for word in re.findall(r"[^\W_]+", which.lower()) if word not in _LITTLE] or re.findall(r"[^\W_]+", which.lower())
		gone = [item for item in there if telling and all(re.search(rf"\b{re.escape(word[:5])}", item.lower()) for word in telling)]
	if not gone:
		return text, []
	left = "\n".join(line for line in own.splitlines() if not (items(line) and items(line)[0] in gone))
	return compose(name, text, *notesIn(text), own=re.sub(r"\n{3,}", "\n\n", left).strip()), gone


def read(path):
	try:
		with open(path, encoding="utf-8-sig", errors="replace") as f:
			return f.read()
	except OSError:
		return ""


def put(path, text):
	"""Write a file where it is not so already, and read it back. Whether it holds the text now."""
	if read(path) == text:
		return True
	os.makedirs(os.path.dirname(path), exist_ok=True)
	safewrite.writeText(path, text, encoding="utf-8", newline="\n")
	return read(path) == text


def fileOf(folder):
	"""Where VisionClaw's hints for a project stand: .goosehints, or beside somebody else's."""
	path = os.path.join(folder, HINTS)
	return path if not os.path.isfile(path) or isOurs(read(path)) else os.path.join(folder, LOCAL)


def environment(folder):
	"""What Goose is told so that it reads VisionClaw's file too, where that is not called .goosehints."""
	return {"CONTEXT_FILE_NAMES": '[".goosehints", "AGENTS.md", ".goosehints.local"]'} if os.path.basename(fileOf(folder)) == LOCAL else {}


def leftOut(folder):
	"""What git is told to leave out of this project's record."""
	return ["/" + FOLDER + "/", "/" + os.path.basename(fileOf(folder))]


def isHints(path, folder):
	"""Whether a file of a project is one of these: Goose's model does not write in them."""
	parts = os.path.normcase(os.path.relpath(path, folder)).split(os.sep)
	return parts[0] in (FOLDER, HINTS, LOCAL)


def clear(folder):
	"""Take VisionClaw's part away again: the notes it wrote, and its file where the user has no hint of their own in it."""
	at = os.path.join(folder, FOLDER)
	for name in _written(at):
		os.remove(os.path.join(at, name))
	if os.path.isdir(at) and not os.listdir(at):
		os.rmdir(at)
	path = fileOf(folder)
	if os.path.isfile(path):
		lead, own = split(read(path))
		left = "\n\n".join(part for part in (lead, own) if part)
		if left:
			put(path, left + "\n")
		else:
			os.remove(path)


# --- The notes ---

COMPUTER, MISTAKES, DONE, FILES = "this-computer", "mistakes-made-before", "done-before", "the-files"
# What the user attached to a task of this project (claw/attached.py): named at every step, so that a later round still knows of it.
ATTACHED = "attached-files"
MADE = (COMPUTER, MISTAKES, DONE, FILES, ATTACHED)
COMMANDS, CHANGING, GAME, KEEPING, PYTHON, WINDOW = "commands", "changing-files", "game", "keeping-data", "python", "python-window"
_FOR = {
	L.PYTHON: ("python",), L.NODE: ("node", "web-page"), L.JAVA: ("java",), L.KOTLIN: ("java",), L.CSHARP: ("csharp-window",), L.C: ("c",), L.CPP: ("c",), L.RUST: ("rust",), L.GO: ("go",),
	L.WEB: ("web-page",), L.SHELL: ("powershell",),
	# A script for another screen reader than NVDA (claw/readerscripts.py): how its files and its calls are written, read in its own guide.
	"jaws-script": ("jaws-scripts", "jaws-files"), "sandfly-script": ("sandfly-scripts", "sandfly-calls"), "sreader-script": ("sreader-scripts",)}
# A game played by ear, or sounds in a Python program: how VisionClaw's parts for speech and sound are used for it (claw/accessible.py, sounds).
AUDIO = "audiogame"
_AUDIO = re.compile(r"\b(?:audio[\s-]?games?|by ear|sound effects?|game\b.*\b(?:sounds?|for (?:the )?blind)|sounds?\b.*\bgame)\b", re.IGNORECASE)
_GAMES = re.compile(r"\b(?:games?|audio[\s-]?games?|quiz|trivia|puzzle|adventure|dice|cards?|hangman|chess|bingo|lottery|riddles?|play(?:s|er|ers|ing)?)\b", re.IGNORECASE)
_KEEPS = re.compile(r"\b(?:sav(?:e|es|ed|ing)|keeps?|remember(?:s|ed)?|stor(?:e|es|ed|ing)|high ?scores?|records?|database|diary|journal|notes?|lists?|inventory|catalogu?e|contacts?|settings?|history|budget|expenses?|reminders?)\b", re.IGNORECASE)
_WRITTEN_WITH_WX = re.compile(r"^\s*(?:import|from)\s+wx\b", re.MULTILINE)


def shipped(name):
	return read(os.path.join(SHIPPED, name + ".md"))


def _written(at):
	"""The files in a project's folder of notes that are VisionClaw's."""
	try:
		mine = {name + ".md" for name in MADE} | set(os.listdir(SHIPPED))
		return [name for name in os.listdir(at) if name in mine]
	except OSError:
		return []


def choose(ident, words, texts=(), wx=False, powershell=True, console=False, linux="", fresh=True, coding=True):
	"""The notes VisionClaw brings that fit a task, the most useful first. ident: the language, "" where none is known (Goose mostly takes Python then).
	words: the task, as the user said it. texts: the project's source files as texts. fresh: there is no program yet. coding: a program is written or changed; not so
	for work on the command line."""
	found = [COMMANDS] if powershell else []
	if not coding:
		return found
	ident = ident or L.PYTHON
	if ident == L.PYTHON and wx and linux != "only" and (any(_WRITTEN_WITH_WX.search(text) for text in texts) if not fresh else not console):
		found.append(WINDOW)
	if not fresh:
		found.append(CHANGING)
	found += [name for name in _FOR.get(ident, ()) if not (console or linux == "only") or name not in ("csharp-window", "web-page")]
	if ident == L.PYTHON and not console and linux != "only" and _AUDIO.search(words or ""):
		# Early, so that it is put in also where the room is short: it says how VisionClaw's own parts for speech and sound are used.
		found.insert(1 if found[:1] == [COMMANDS] else 0, AUDIO)
	if _GAMES.search(words or ""):
		found.append(GAME)
	if _KEEPS.search(words or "") and ident != L.WEB:
		found.append(KEEPING)
	return found


def fitting(given, room):
	"""(the notes that are put in, those that are only named): in their order, as many as fit into room characters. given: [(name, text)], the most useful first."""
	now, later, used = [], [], 0
	for name, text in given:
		if not text.strip():
			continue
		if used + len(text) <= room:
			now.append(name)
			used += len(text)
		else:
			later.append(name)
	return now, later


# What stays the same from task to task comes first: the engine then has it read already.
_ORDER = (COMMANDS, COMPUTER, PYTHON, AUDIO, WINDOW, "csharp-window", "c", "rust", "go", "java", "node", "web-page", "powershell", "jaws-scripts", "jaws-files", "sandfly-scripts", "sandfly-calls", "sreader-scripts", CHANGING, KEEPING, GAME, MISTAKES, DONE, FILES, ATTACHED)


def write(folder, name, given, room):
	"""Write the notes and the file that names them. given: [(name, text)], the most useful first. Returns (the notes put in, those only named), or None where the files do not hold what
	was written: then nothing is said to be there."""
	at = os.path.join(folder, FOLDER)
	now, later = fitting(given, room)
	inOrder = lambda names: sorted(names, key=lambda one: _ORDER.index(one) if one in _ORDER else len(_ORDER))  # noqa: E731
	now, later = inOrder(now), inOrder(later)
	held = all(put(os.path.join(at, one + ".md"), text.strip() + "\n") for one, text in given if one in now or one in later)
	for old in _written(at):
		if old[:-3] not in now and old[:-3] not in later:
			os.remove(os.path.join(at, old))
	path = fileOf(folder)
	held = put(path, compose(name, read(path), now, later)) and held
	return (now, later) if held else None


# What only builds or tests Python programs, and the parts of others: a program has no use for them.
_NO_USE = frozenset((
	"pip setuptools wheel altgraph pefile pywin32-ctypes packaging pluggy iniconfig typing-extensions platformdirs mccabe pycodestyle pyflakes flake8 pylint black isort mypy mypy-extensions "
	"pyinstaller pyinstaller-hooks-contrib six certifi charset-normalizer idna urllib3 colorama distlib filelock virtualenv build pyproject-hooks").split())
_IMPORTED = {
	"wxpython": "wx", "pillow": "PIL", "pywin32": "win32api and others", "beautifulsoup4": "bs4", "pyyaml": "yaml", "opencv-python": "cv2", "scikit-learn": "sklearn", "python-dateutil": "dateutil",
	"python-docx": "docx", "pyserial": "serial", "pymupdf": "pymupdf", "pygobject": "gi", "accessible-output2": "accessible_output2", "pycryptodome": "Crypto"}
# Modules of Python's own that models still write and that newer Pythons no longer have.
OLD_MODULES = "distutils imp asyncore asynchat cgi cgitb crypt audioop telnetlib pipes imghdr sndhdr smtpd uu nntplib msilib".split()
# A program of VisionClaw's own that only reads: the version of Python, its packages, and which old modules it no longer has.
PYTHON_FACTS = (
	"import sys, json, platform, importlib.metadata as m\n"
	"p = {}\n"
	"for d in m.distributions():\n"
	"    n = d.metadata['Name']\n"
	"    if n: p[n] = d.version\n"
	f"print(json.dumps([platform.python_version(), p, [n for n in {OLD_MODULES!r} if n not in sys.stdlib_module_names]]))\n")
MAX_PACKAGES = 40


def computer(python=None, started="python", windows="Windows"):
	"""What is on this computer. python: (version, {package: version}, the old modules it does not have), or None."""
	lines = [f"- It runs {windows}. You cannot look anything up on the internet, and nothing is downloaded or installed unless the person asks for it."]
	if python:
		version, packages, gone = python
		use = sorted((name for name in packages if re.sub(r"[_.]+", "-", name).lower() not in _NO_USE), key=str.lower)
		said = ", ".join(name + (f" {packages[name]}" if name.lower() == "wxpython" else "") + (f" (import {_IMPORTED[name.lower()]})" if _IMPORTED.get(name.lower(), name) != name else "") for name in use[:MAX_PACKAGES])
		more = f", and {len(use) - MAX_PACKAGES} more" if len(use) > MAX_PACKAGES else ""
		lines.append(f"- Python {version} is started with the word {started}. " + (
			f"Besides Python's own library only these packages are here: {said}{more}." if use else "No package is here besides Python's own library."))
		if gone:
			lines.append(f"- This Python no longer has the modules {', '.join(gone)}.")
	return "# This computer\n\n" + "\n".join(lines)


_NAMES = {
	".cs": r"\b(?:class|struct|interface|enum|record)\s+(\w+)", ".java": r"\b(?:class|interface|enum|record)\s+(\w+)", ".kt": r"\b(?:class|object|fun)\s+(\w+)",
	".rs": r"^\s*(?:pub\s+)?(?:fn|struct|enum|trait)\s+(\w+)", ".go": r"^(?:func\s+(?:\([^)]*\)\s*)?|type\s+)(\w+)", ".ps1": r"^\s*function\s+([\w-]+)",
	".js": r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function\*?|class)\s+(\w+)", ".c": r"^(?!\s|#|typedef|return|else)[\w*&:<>, ]*?[\s*&](\w+)\s*\([^;\n]*$"}
_NAMES.update({".mjs": _NAMES[".js"], ".cjs": _NAMES[".js"], ".ts": _NAMES[".js"], ".cpp": _NAMES[".c"], ".cc": _NAMES[".c"], ".cxx": _NAMES[".c"], ".h": _NAMES[".c"], ".hpp": _NAMES[".c"]})
MAX_NAMES, MAX_LISTED, FEW_LINES = 24, 20, 120


def _pythonNames(text):
	"""[(name, line)] of a Python file's classes with their methods and its functions, or None where Python does not read it."""
	try:
		tree = ast.parse(text)
	except (SyntaxError, ValueError, RecursionError):
		return None
	found = []
	for node in tree.body:
		if isinstance(node, ast.ClassDef):
			found.append((f"class {node.name}", node.lineno))
			found += [(f"{node.name}.{item.name}", item.lineno) for item in node.body if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and not (item.name.startswith("__") and item.name != "__init__")]
		elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
			found.append((node.name, node.lineno))
	return found


def namesIn(name, text):
	ending = os.path.splitext(name)[1].lower()
	if ending in (".py", ".pyw"):
		return _pythonNames(text) or []
	pattern = _NAMES.get(ending)
	return [(found.group(1), text.count("\n", 0, found.start(1)) + 1) for found in re.finditer(pattern, text, re.MULTILINE)] if pattern else []


def files(texts, mine=()):
	"""The files of a project with what stands where in them. texts: {name: text}, the last changed first. mine: the names of VisionClaw's own files in the project. A single short file, which is read
	whole anyway, is only named: until 2026-12-24 nothing told a model its name, and the real Qwen3 14B changed a file that was not there five times."""
	if not texts:
		return ""
	if len(texts) == 1 and next(iter(texts.values())).count("\n") < FEW_LINES:
		return "# The files of this project\n\n" + "\n".join([f"- {next(iter(texts))} is the whole program."] + [f"- {name} is VisionClaw's own part. Leave it as it is." for name in mine])
	lines = []
	for name, text in list(texts.items())[:MAX_LISTED]:
		found = namesIn(name, text)
		many = len(text.splitlines())
		lines.append(f"- {name}, {many} line{'' if many == 1 else 's'}" + (
			": " + ", ".join(f"{one} in line {line}" for one, line in found[:MAX_NAMES]) + (", and more" if len(found) > MAX_NAMES else "") if found else "") + ".")
	if len(texts) > MAX_LISTED:
		lines.append(f"- And {len(texts) - MAX_LISTED} more files.")
	lines += [f"- {name} is VisionClaw's own part. Leave it as it is." for name in mine]
	return "# The files of this project\n\n" + "\n".join(lines)


# --- What was done before ---

MAX_DONE, DONE_ROOM = 12, 900


def entry(day, what, new=(), changed=(), gone=()):
	"""One task as it is kept. what: the user's own words, whole."""
	named = lambda names: ", ".join(list(names)[:6]) + (" and more" if len(names) > 6 else "")  # noqa: E731
	how = " ".join(part for part in (f"It made {named(new)}." if new else "", f"It changed {named(changed)}." if changed else "", f"It took away {named(gone)}." if gone else "") if part)
	return {"day": day, "what": " ".join(str(what).split()), "how": how or "No file was changed."}


_HOW = re.compile(r"\b(It made|It changed) (.+?)\.(?=\s+It (?:made|changed|took away) |\s*$)")


def still(how, there):
	"""What a task did, without the files that are gone since then: a model takes a name it reads for one that is there. there(name): whether it is."""
	def only(match):
		names = [name for name in re.sub(r" and more$", "", match.group(2)).split(", ") if there(name)]
		return f"{match.group(1)} {', '.join(names)}." if names else ""
	return " ".join(_HOW.sub(only, str(how or "")).split())


def renamed(entries, old, new):
	"""The kept tasks of a project once VisionClaw gave one of its files its right name."""
	return [dict(item, how=re.sub(rf"(?<![\w.\\/-]){re.escape(old)}(?=, | and more|\.(?:\s|$))", lambda _found: new, str(item.get("how") or ""))) for item in entries or ()]


def done(entries, room=DONE_ROOM, there=None):
	"""What the person asked for before in this project, the newest first, each whole: what does not fit is left out and that is said. there: see still."""
	lines, used = [], 0
	for item in reversed(list(entries or ())):
		how = still(item.get("how"), there) if there is not None else str(item.get("how") or "")
		line = f"- {item.get('day')}: {str(item.get('what') or '').rstrip('.')}." + (f" {how}" if how else "") + (" The person put this back again, so it is not in the program." if item.get("undone") else "")
		if used + len(line) > room:
			break
		lines.append(line)
		used += len(line)
	if not lines:
		return ""
	left = len(entries) - len(lines)
	return "# What was done before in this project, the newest first\n\n" + "\n".join(lines) + (f"\n- {left} earlier task{'' if left == 1 else 's'} not told here." if left else "")


# --- Mistakes that came up in programs written here ---

# Each is a fact about a library or this computer, read from the error a tool gave: never a guess, and never a name of the project's own.
_ERRORS = (
	(L.PYTHON, r"^ModuleNotFoundError: No module named '([\w.]+)'", "The module {0} is not on this computer."),
	(L.PYTHON, r"^AttributeError: module '([\w.]+)' has no attribute '(\w+)'", "The module {0} has no {1}."),
	(L.PYTHON, r"^AttributeError: type object '(\w+)' has no attribute '(\w+)'", "The class {0} has no {1}."),
	(L.PYTHON, r"^AttributeError: '(\w+)' object has no attribute '(\w+)'", "A thing of the class {0} has no {1}."),
	(L.PYTHON, r"^ImportError: cannot import name '(\w+)' from '([\w.]+)'", "There is no {0} in the module {1}."),
	(L.PYTHON, r"^TypeError: ([A-Za-z_][\w.]*)\(\) got an unexpected keyword argument '(\w+)'", "{0} takes no argument called {1}."),
	(L.PYTHON, r"^TypeError: ([A-Z]\w*(?:\.\w+)?)\(\): arguments did not match any overloaded call:?(?:\n\s+overload \d+: [^'\n]*)*\n\s+overload \d+: '(\w+)' is not a valid keyword argument", "{0} takes no argument called {1}."),
	(L.PYTHON, r"^TypeError: ([A-Z]\w*(?:\.\w+)?)\(\): arguments did not match any overloaded call(?!:?(?:\n[^\n]*){0,3}is not a valid keyword)", "{0} was called with arguments of a kind it does not take."),
	(L.PYTHON, r"^TypeError: ([A-Z]\w*\.\w+)\(\): argument (\d+) has unexpected type '(\w+)'", "{0} does not take a value of the kind {2} as its argument {1}."),
	(L.PYTHON, r"^wx\._core\.wxAssertionError: .*? in (\w+)\(\): ([^\n]{8,160})", "wxPython stopped a program in {0}: {1}"),
	(L.CSHARP, r"error CS0246: [^'\n]*'([\w.]+)", "C# has no type or namespace called {0} here."),
	(L.CSHARP, r"error CS(?:0117|1061): '([\w.]+)' [^'\n]*'(\w+)'", "{0} has no {1}."),
	(L.RUST, r"error\[E043[23]\]: [^`\n]*(?:crate|module|import) [^`\n]*`(\w+)", "There is no crate {0} here: only Rust's own library is."),
	(L.GO, r"no required module provides package ([\w./-]+)|package ([\w./-]+) is not in std", "The Go package {0} is not here."),
	(L.NODE, r"Error: Cannot find (?:module|package) '([\w@/-]+)'", "The Node.js package {0} is not here."),
	(L.JAVA, r"error: package ([\w.]+) does not exist", "The Java package {0} is not here."),
	(L.C, r"(?:Cannot open include file: '|fatal error: )([\w./]+\.h(?:pp)?)", "The header {0} is not here."))
_ERRORS = tuple((ident, re.compile(pattern, re.MULTILINE), said) for ident, pattern, said in _ERRORS)
MAX_MISTAKES, MISTAKES_TOLD, MISTAKES_ROOM = 40, 8, 700


def mistakes(said, own=()):
	"""[(language, sentence)] of what an error says about a library or this computer. own: names the project defines itself, of which nothing is kept."""
	found, own = [], {str(name).split(".")[-1].lower() for name in own}
	for ident, pattern, sentence in _ERRORS:
		for match in pattern.finditer(str(said or "")):
			names = [part for part in match.groups() if part]
			first = names[0]
			if first.split(".")[0].lower() in own or first.split(".")[-1].lower() in own or first == "NoneType" or os.path.basename(first).lower() in own:
				continue
			line = sentence.format(*names).strip()
			line += "" if line.endswith((".", "!", "?")) else "."
			if (ident, line) not in found:
				found.append((ident, line))
	return found


def ownNames(texts):
	"""What a project's files define and are called: {name: text}."""
	found = set()
	for name, text in texts.items():
		found.add(os.path.splitext(os.path.basename(name))[0])
		found.add(os.path.basename(name))
		for one, _line in namesIn(name, text):
			found.update(re.split(r"[ .]", one))
	return found


def keepMistakes(kept, found, now):
	"""What is kept of mistakes, with the new ones: {language: {sentence: [how often, when last]}}. Whether anything is new or was seen again."""
	for ident, line in found:
		there = kept.setdefault(ident, {})
		times = there.get(line)
		there[line] = [int(times[0]) + 1 if isinstance(times, list) and times else 1, now]
		for old in sorted(there, key=lambda one: there[one][1])[:max(0, len(there) - MAX_MISTAKES)]:
			del there[old]
	return bool(found)


_NOT_HERE = re.compile(r"^The module ([\w.]+) is not on this computer\.$")


def _asksFor(line, words, packages):
	"""Whether a line says that a library is not here which the user's words ask for, or which is here by now. It is no mistake then: told so, Qwen4 35B A3B wrote its way around the library the person had asked for, and the
	question about it never came (inside NVDA, 2026-12-24)."""
	missing = _NOT_HERE.match(line)
	if not missing:
		return False
	name = missing.group(1).split(".")[0]
	named = {name.lower(), *(project for project, imported in _IMPORTED.items() if imported.split()[0].lower() == name.lower())}
	return any(re.search(rf"(?<![\w-]){re.escape(one)}(?![\w-])", str(words or ""), re.IGNORECASE) for one in named) or bool(named & {str(one).lower().replace("_", "-") for one in packages})


def mistakesNote(kept, ident, words="", packages=()):
	"""The mistakes to be avoided in a language, those that came up most often first. words: the task; packages: what this computer's Python has."""
	there = (kept or {}).get(L.C if ident == L.CPP else ident or L.PYTHON) or {}
	there = {line: times for line, times in there.items() if not _asksFor(line, words, packages)}
	lines, used = [], 0
	for line in sorted(there, key=lambda one: (-there[one][0], -there[one][1]))[:MISTAKES_TOLD]:
		if used + len(line) > MISTAKES_ROOM:
			break
		lines.append("- " + line)
		used += len(line)
	return "# Mistakes that came up here before\n\nThese errors came up in programs written on this computer. Do not make them again.\n\n" + "\n".join(lines) if lines else ""


def notes(words, ident="", texts=None, mine=(), python=None, windows="Windows", kept=None, entries=(), powershell=True, console=False, linux="", fresh=True, coding=True, there=None, attached=""):
	"""[(name, text)] of every note that fits a task, the most useful first (choose). texts, mine: see files. python: ((version, packages, old modules), the word it is started with), or None. kept:
	the mistakes that came up here. entries: what was done in this project before. there: see still. attached: the note on the files the user attached, or "" (claw/attached.note)."""
	texts = texts or {}
	brought = choose(
		ident, words, tuple(texts.values()), wx=bool(python) and any(name.lower() == "wxpython" for name in python[0][1]), powershell=powershell, console=console, linux=linux, fresh=fresh, coding=coding)
	made = {
		COMPUTER: computer(*(python or (None, "python")), windows=windows), MISTAKES: mistakesNote(kept, ident, words, python[0][1] if python else ()), DONE: done(entries, there=there) if coding else "", FILES: files(texts, mine) if coding else "",
		ATTACHED: str(attached or "")}
	return [(name, made[name] if name in made else shipped(name)) for name in (COMPUTER, ATTACHED, *brought[:2], MISTAKES, FILES, *brought[2:], DONE)]


# --- For every project, also in Goose's own window ---

EVERYWHERE = "about-this-person"


def everywhere():
	"""What Goose is told in every folder, also where VisionClaw does not hand it a task."""
	return (
		"# Who you work for\n\n"
		"- The person is blind and uses the screen reader NVDA, speech or braille, and the keyboard, no mouse. Answer in short plain sentences, without tables, pictures or drawings of signs.\n"
		"- Whatever you make has to work with a screen reader and the keyboard alone: every control has a name, and nothing is told by colour or place only.\n"
		"- The person does not read or write code unless they say so: decide what is technical yourself, and finish the work so that it can be used.\n"
		"- You run on this computer without the internet. Install and download nothing unless you are asked to.\n"
		"- Python is started with the word python, never python3.\n")


def writeEverywhere(config):
	"""The hints for every project in Goose's own settings folder. Whether they are there now."""
	path = os.path.join(config, HINTS)
	held = put(os.path.join(config, FOLDER, EVERYWHERE + ".md"), everywhere())
	return put(path, compose("", read(path), (EVERYWHERE,))) and held


def clearEverywhere(config):
	"""Taken away again with Goose. The user's own hints stay, and so does what stood there before."""
	at, path = os.path.join(config, FOLDER), os.path.join(config, HINTS)
	try:
		os.remove(os.path.join(at, EVERYWHERE + ".md"))
	except OSError:
		pass
	if os.path.isdir(at) and not os.listdir(at):
		os.rmdir(at)
	if os.path.isfile(path) and isOurs(read(path)):
		lead, own = split(read(path))
		left = "\n\n".join(part for part in (lead, own) if part)
		if left:
			put(path, left + "\n")
		else:
			os.remove(path)


# --- What the user's words ask ---

ADD, READ, FORGET, OPEN = "add", "read", "forget", "open"
_G = r"goose(?:'s model| desktop)?"
_LASTING = r"(?:always|never|from now on|in (?:the )?future|every time|each time|whenever|remember(?: that| to)?|know(?: that)?)"
_ALWAYS = r"(?:from now on|in (?:the )?future|every time|(?:in|for|with) (?:all|every|each|any)(?: (?:of )?(?:my|the))? (?:coding )?(?:projects?|programs?|apps?|games?)(?: (?:it|goose|you) (?:writes?|makes?))?)"
_ADDS = tuple(re.compile(pattern, re.IGNORECASE) for pattern in (
	rf"^(?:please\s+)?(?:tell|remind|teach|instruct|ask|have|let)\s+{_G}\s+(?:to\s+|that\s+(?:it\s+(?:should|must|has to|is to|needs to)\s+)?)?(?P<what>{_LASTING}\b.+)$",
	rf"^(?:please\s+)?(?:tell|remind|teach|instruct|ask)\s+{_G}\s+(?:to|that it (?:should|must))\s+(?P<what>.+\b{_ALWAYS})$",
	rf"^{_G}\s+(?:should|must|has to|is to|needs to)\s+(?P<what>{_LASTING}\b.+)$",
	rf"^(?:from now on|in (?:the )?future),?\s+{_G}\s+(?:should|must|has to|is to|needs to)\s+(?P<what>.+)$",
	rf"^(?:add|write|put|save|keep|make|give|leave|note)\s+(?:down\s+)?(?:(?:me|{_G})\s+)?(?:(?:a|an|another|this|one more)\s+)?(?:new\s+)?(?:goose\s+)?hints?\b(?P<where>[^:,]*?)(?:\s*[:,]\s*(?:that\s+)?|\s+(?:that says|saying|that)\s+)(?P<what>.+)$",
	r"^remember\s+(?P<where>(?:for|in|about|with)\s+(?:my|the)\s+.+?\s+(?:coding )?(?:project|program|app|game))(?:\s*[:,]\s*|\s+(?:that\s+)?)(?P<what>.+)$"))
_HINTS = r"(?:own\s+)?(?:goose(?:'s)?\s+)?(?:own\s+)?hints?(?:\s+file)?"
_THE = r"(?:(?:all|the|my|your|of|every)\s+)*"
_READS = re.compile(
	rf"^(?:(?:what|which)\s+(?:(?:are|is)\s+)?{_THE}{_HINTS}\b.*|(?:read|show|tell|list|say)\s+(?:me\s+)?(?:out\s+)?{_THE}{_HINTS}\b.*|what does {_G} know (?:about|of)\b.+|what (?:have i|did i) (?:told|tell|taught|teach) {_G}\b.*|"
	rf"does {_G} have (?:any\s+)?hints?\b.*)$", re.IGNORECASE)
_FORGETS = re.compile(
	rf"^(?:forget|delete|remove|erase|clear|take(?:\s+(?:out|away|back)|(?=.*\bout\b)))\s+(?P<which>all|every|the last|my last|the newest)?\s*{_THE}{_HINTS}\b(?P<about>.*)$|^(?:forget|delete|remove|clear)\s+{_THE}(?P<mistakes>mistakes?)\b.*$", re.IGNORECASE)
_OPENS = re.compile(rf"^(?:open|edit|change)\s+{_THE}{_HINTS}\b.*$", re.IGNORECASE)
_EVERY = re.compile(r"\b(?:in|for|with|of) (?:all|every|each|any)\b.*\b(?:projects?|programs?|apps?|games?)\b", re.IGNORECASE)
_LITTLE = frozenset("a an the my your of for in on to and or is are it that which about hint hints goose project program says say saying with from".split())


def wish(said, project="", names=()):
	"""What a request asks of the hints, as {"do", "what", "project", "which"}, or None. said: without its greeting (goose.plain). project: the project its words name. names: the user's
	coding projects. Kept narrow: the word hint counts only with Goose, a project or one of the user's own programs beside it."""
	text = " ".join(str(said or "").split())
	known = next((name for name in sorted((name for name in names if str(name).strip()), key=len, reverse=True) if re.search(
		rf"\b(?:my|the|our)\s+{re.escape(name)}(?:\s+(?:coding\s+)?(?:project|program|app|application|game|script|quiz|tool|website))?\b", text, re.IGNORECASE)), "")
	project = known or project
	about = re.search(r"\bgoose\b", text, re.IGNORECASE) is not None or bool(project) or re.search(r"\b(?:coding|all my|every) projects?\b", text, re.IGNORECASE) is not None
	# Only Goose has hints that are kept, so "forget the hint about units" can mean no other; "forget the mistakes" and "read the hints" can.
	if not about and not re.match(r"(?:please\s+)?(?:forget|delete|remove|erase|take out)\s+(?:the|my|that)\s+(?:last\s+)?hint\s+(?:about|that|with|on)\b", text, re.IGNORECASE):
		return None
	found = _FORGETS.match(text)
	if found:
		if found.group("mistakes"):
			return {"do": FORGET, "which": "mistakes", "project": "", "what": ""} if re.search(r"\bgoose\b", text, re.IGNORECASE) else None
		rest = re.sub(r"\s+out(?=\s+of\b|\s*$)", "", _withoutPlace(re.sub(r"\bout of (?=my|the|our)", "of ", found.group("about") or ""), known))
		rest = re.sub(r"^\s*(?:about|that says?|saying|with|which says?|that|on|for goose)\s+|\s*\bfor goose\b", " ", " " + rest, flags=re.IGNORECASE).strip(" ,.:\"'\u201c\u201d")
		which = str(found.group("which") or "").lower()
		return {"do": FORGET, "which": "last" if "last" in which or "newest" in which else rest or ("all" if which or re.search(r"\bhints\b", text, re.IGNORECASE) else "last"), "project": project, "what": ""}
	if _READS.match(text):
		return {"do": READ, "which": "", "project": project, "what": ""}
	if _OPENS.match(text):
		return {"do": OPEN, "which": "", "project": project, "what": ""}
	for pattern in _ADDS:
		found = pattern.match(text)
		if not found:
			continue
		if pattern is _ADDS[-1] and not known:
			return None  # "remember for my garden project" is a memory of VisionClaw's unless the project is one of Goose's
		what = hintOf(found.group("what"), known or project)
		if what:
			return {"do": ADD, "which": "", "project": "" if _EVERY.search(text) and not known else project, "what": what}
	return None


def _withoutPlace(text, name):
	"""Words without the project or "every project" they are for."""
	if name:
		text = re.sub(rf"[\s,]*\b(?:in|for|of|with|about|on)\s+(?:my|the|our)\s+{re.escape(name)}(?:\s+(?:coding\s+)?(?:project|program|app|application|game|script|quiz|tool|website))?\b", " ", text, flags=re.IGNORECASE)
		text = re.sub(rf"[\s,]*\b(?:in|for|of)\s+(?:my|the|our)?\s*(?:coding\s+)?project\s+(?:called\s+)?{re.escape(name)}\b", " ", text, flags=re.IGNORECASE)
	return re.sub(rf"[\s,]*\b{_ALWAYS}\s*$", "", text, flags=re.IGNORECASE)


def hintOf(what, name=""):
	"""A hint in the user's own words, without where it is for and the words that only say that it lasts."""
	text = _withoutPlace(" ".join(str(what or "").split()), name)
	text = re.sub(r"^(?:from now on|in (?:the )?future|remember that|remember to|remember|know that|know)[\s,]+", "", text.strip(" ,:"), flags=re.IGNORECASE)
	text = re.sub(r"^(?:it (?:should|must|has to|is to)|to)\s+", "", text, flags=re.IGNORECASE).strip(" ,:")
	if not re.search(r"[^\W\d_]{2}", text):
		return ""
	return text[:1].upper() + text[1:] + ("" if text.endswith((".", "!", "?")) else ".")


# --- Sentences ---


def told(name, own, everywhereOwn=(), notes=(), kept=0):
	"""The user's hints read out. name: the project, or "" for those of every project."""
	numbered = lambda found: "\n".join(f"{number}. {item}" for number, item in enumerate(found, 1))  # noqa: E731
	parts = []
	if name:
		parts.append(f"Your hints for Goose in the project {name}:\n{numbered(own)}" if own else f"You gave Goose no hint of your own for the project {name}.")
	parts.append(f"Your hints for every project:\n{numbered(everywhereOwn)}" if everywhereOwn else "You gave Goose no hint for every project.")
	if notes:
		parts.append("For the last task there, VisionClaw gave Goose these notes: " + ", ".join(_PLAIN.get(note, note.replace("-", " ")) for note in notes) + ".")
	if kept:
		parts.append(f"VisionClaw also keeps {kept} mistake{'' if kept == 1 else 's'} that came up in programs here, so that Goose does not make them again. To have that forgotten, say: forget the mistakes Goose made.")
	parts.append(f"To add one, say: tell Goose to always, and what you want{', in my ' + name + ' project' if name else ''}.")
	return "\n\n".join(parts)


_PLAIN = {
	COMPUTER: "what is on this computer", MISTAKES: "mistakes that came up before", DONE: "what was done before in the project", FILES: "which files the project has", ATTACHED: "the files you attached",
	COMMANDS: "how commands are written here",
	CHANGING: "how files are changed", GAME: "how a game is made for a player who listens", KEEPING: "how a program keeps what you give it", PYTHON: "Python", WINDOW: "windows in Python", "web-page": "web pages",
	"audiogame": "games played by ear", "jaws-scripts": "scripts for JAWS", "jaws-files": "the files of a JAWS script", "sandfly-scripts": "scripts for SandFly", "sandfly-calls": "what a SandFly script may call",
	"sreader-scripts": "scripts for SReader",
	"csharp-window": "windows in C#", "c": "C and C++", "rust": "Rust", "go": "Go", "java": "Java", "node": "Node.js", "powershell": "programs in PowerShell"}


def shown(text):
	"""A hint in a sentence of VisionClaw's."""
	return str(text or "").strip().rstrip(".")
