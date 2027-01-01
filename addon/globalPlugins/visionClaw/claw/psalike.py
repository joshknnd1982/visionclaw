# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the closest similar tool or command when one is missing (docs/skillschain.md, Part 04, section 3;
# Phase 5 of the plan). The owner said on 2026-11-20: "if grep can't be found, or if a certain powershell tool
# can't be found, visionclaw must suggest the closest similar powershell tool."
#
# Three sources, put together by plain code; no model is asked:
#   1. FAMILIES, a table written from the plan's Appendix 04-A: what a well-known tool is for, and what does the
#      same job on Windows: VisionClaw's own tool (claw/pocket.py), a command PowerShell has, a program that comes
#      with Windows. Whether each is really here is asked of the PowerShell on this computer (claw/psfacts.py).
#   2. The running PowerShell (claw/psfacts.py): for a name that is in no family, the commands that are written
#      nearly like it, that share its noun with another verb, or its verb with a noun of the same words.
#   3. What a tool pack has or could bring (claw/toolpacks.py), handed in as a function, so that this file needs
#      nothing of it.
# The answer is ordered: what is here and does the same job, then what is here and does part of it, then what
# could be downloaded. At most three are said, each with one sentence on what it does and how it differs.
#
# Also here: which tool the user's own words name as the means ("use grep to ...", "with the tac tool"). An
# everyday word that is also a tool's name (find, sort, head, date) counts only where the words say that a tool,
# a command or a program is meant.
# No NVDA dependencies.

import difflib
import math
import re

from . import host

POCKET, POWERSHELL, PROGRAM, LANGUAGE = "pocket", "powershell", "program", "language"
MOST_SAID = 3
NEAR = 0.75


class Like:
	"""Something that does the job of a tool. name: as the user is told it. kind: VisionClaw's own tool, a
	PowerShell command, a program that comes with Windows, or a part of the PowerShell language, which is always
	here. same: it does the same job; False: it does part of it. says: what it does and how it differs."""

	def __init__(self, name, kind, same, says):
		self.name, self.kind, self.same, self.says = name, kind, same, says

	def sentence(self):
		return f"{self.name} {self.says}"


def _own(says, same=True):
	return Like("VisionClaw's own tool", POCKET, same, says)


def _ps(name, says, same=True):
	return Like(name, POWERSHELL, same, says)


def _exe(name, says, same=False):
	return Like(name, PROGRAM, same, says)


def _lang(name, says, same=False):
	return Like(name, LANGUAGE, same, says)


# What each tool is for, and what does its job here. A family's `also` are other names people use for the same job.
# `none`: said where nothing here does it. `changes`: the tool changes things, which VisionClaw always asks about.
FAMILIES = {
	"grep": {
		"does": "searches text in files and gives the lines that match",
		"also": ("egrep", "fgrep", "rg", "ripgrep", "ack", "ag"),
		"like": (
			_own("finds the lines that hold a word or phrase in a file or in the files of a folder, with no download; it takes plain words, not patterns."),
			_ps("Select-String", "is built into PowerShell. It searches text in files and gives the matching lines; its patterns are written a little differently from grep's."),
			_exe("findstr", "comes with Windows. It finds text in files; its patterns are limited."))},
	"find": {
		"does": "finds files and folders by name, age or size",
		"also": ("fd",),
		"like": (
			_own("finds the files of a folder by name or kind, the newest and the largest."),
			_ps("Get-ChildItem", "is built into PowerShell. It lists files and folders, also in every folder below; age and size are chosen with further commands."),
			_exe("where", "comes with Windows. It finds files by name in the folders Windows looks in for programs."))},
	"sed": {
		"does": "changes text as it passes through, most often replacing one text with another",
		"like": (
			_lang("PowerShell's -replace", "replaces text in what was read from a file. Writing the result back changes the file, which VisionClaw asks about first."),)},
	"awk": {
		"does": "takes lines apart into columns and works with them",
		"like": (
			_own("reads the rows of a CSV file and says them column by column.", same=False),
			_ps("ConvertFrom-Csv", "is built into PowerShell. It reads text whose columns are separated by commas or another mark into rows with named columns.", same=False),
			_ps("ForEach-Object", "is built into PowerShell. With the -split operator it takes each line apart; it is written quite differently from awk.", same=False))},
	"head": {
		"does": "gives the first lines of a file",
		"like": (
			_own("reads the first lines of a file."),
			_ps("Get-Content", "is built into PowerShell. It reads a file, and can be told how many lines to read from its start."))},
	"tail": {
		"does": "gives the last lines of a file",
		"like": (
			_own("reads the last lines of a file."),
			_ps("Get-Content", "is built into PowerShell. It reads a file, and can be told how many lines to read from its end."))},
	"wc": {
		"does": "counts the lines, words and characters of a file",
		"like": (
			_own("counts the lines, words and characters of a file."),
			_ps("Measure-Object", "is built into PowerShell. It counts lines, words and characters of text handed to it."))},
	"sort": {
		"does": "puts the lines of a file in order",
		"like": (
			_own("gives the lines of a file in order."),
			_ps("Sort-Object", "is built into PowerShell. It puts things in order by any of their columns."))},
	"uniq": {
		"does": "leaves out lines that repeat, or counts them",
		"like": (
			_ps("Sort-Object", "is built into PowerShell. It can put lines in order and keep each only once.", same=False),
			_ps("Group-Object", "is built into PowerShell. It puts equal things together and counts each group."))},
	"cat": {
		"does": "writes out what is in a file",
		"like": (
			_own("reads a file's lines, a part at a time."),
			_ps("Get-Content", "is built into PowerShell. It reads what is in a file."))},
	"diff": {
		"does": "says how two files differ",
		"like": (
			_own("says which lines two text files do not share."),
			_ps("Compare-Object", "is built into PowerShell. It compares two sets of lines and says what is only in one of them."),
			_exe("fc", "comes with Windows. It compares two files and writes out where they differ."))},
	"xargs": {
		"does": "runs a command once for each thing it is handed",
		"like": (_ps("ForEach-Object", "is built into PowerShell. It does something once for each thing handed to it."),)},
	"tee": {
		"does": "writes what passes through into a file and passes it on",
		"changes": True,
		"like": (_ps("Tee-Object", "is built into PowerShell. It does the same; writing a file is a change, which VisionClaw asks about first."),)},
	"touch": {
		"does": "makes an empty file, or sets a file's date to now",
		"changes": True,
		"like": (_ps("New-Item", "is built into PowerShell. It makes an empty file or a folder; that is a change, which VisionClaw asks about first.", same=False),)},
	"du": {
		"does": "says how much room a folder takes",
		"like": (
			_own("adds up the sizes of the files in a folder and the folders below it."),
			_ps("Get-ChildItem", "is built into PowerShell. Together with Measure-Object it adds up the sizes of the files it lists.", same=False))},
	"df": {
		"does": "says how much room is free on each drive",
		"like": (
			_ps("Get-PSDrive", "is built into PowerShell. It lists the drives with the room used and free on each."),
			_ps("Get-Volume", "comes with Windows. It lists the volumes with their size and free room."))},
	"ps": {
		"does": "lists the programs that are running",
		"also": ("top", "htop"),
		"like": (_ps("Get-Process", "is built into PowerShell. It lists the running programs with the memory and processor time each has used."),)},
	"kill": {
		"does": "ends a running program",
		"also": ("pkill", "killall"),
		"changes": True,
		"like": (
			_ps("Stop-Process", "is built into PowerShell. It ends a program; VisionClaw asks first, and never ends NVDA."),
			_exe("taskkill", "comes with Windows. It ends a program by its name or number.", same=True))},
	"which": {
		"does": "says where a command is",
		"like": (
			_ps("Get-Command", "is built into PowerShell. It says what a name stands for and where the program is."),
			_exe("where", "comes with Windows. It says where a program of a given name is.", same=True))},
	"env": {
		"does": "lists the environment variables",
		"also": ("printenv",),
		"like": (
			_lang("PowerShell's Env: drive", "holds every environment variable; Get-ChildItem lists it.", same=True),)},
	"sha256sum": {
		"does": "works out a file's checksum",
		"also": ("md5sum", "sha1sum", "sha512sum", "sha384sum", "shasum", "md5"),
		"like": (
			_own("works out a file's SHA256, SHA1, MD5, SHA384 or SHA512 checksum."),
			_ps("Get-FileHash", "is built into PowerShell. It works out a file's checksum by the same methods."),
			_exe("certutil", "comes with Windows. It can work out a file's checksum too.", same=True))},
	"base64": {
		"does": "writes data as base64 text and back",
		"like": (
			_exe("certutil", "comes with Windows. It can write a file as base64 text into another file and back; that makes a file, which VisionClaw asks about first."),)},
	"jq": {
		"does": "reads values out of JSON text",
		"like": (
			_own("reads one value out of a JSON file by its name.", same=False),
			_ps("ConvertFrom-Json", "is built into PowerShell. It turns JSON text into things whose values can be read by name."))},
	"tar": {
		"does": "packs files into an archive and unpacks one",
		"like": (
			_exe("tar", "comes with Windows 10 and later, as a program of the same name.", same=True),
			_ps("Compress-Archive", "is built into PowerShell. It packs files into a zip file; Expand-Archive unpacks one. Both make files, which VisionClaw asks about first.", same=False))},
	"zip": {
		"does": "packs files into a zip file",
		"also": ("unzip", "7z", "7zip", "7za"),
		"like": (
			_ps("Compress-Archive", "is built into PowerShell. It packs files into a zip file; that makes a file, which VisionClaw asks about first."),
			_ps("Expand-Archive", "is built into PowerShell. It unpacks a zip file; that makes files, which VisionClaw asks about first."))},
	"curl": {
		"does": "fetches something from the internet",
		"also": ("wget", "aria2c"),
		"like": (),
		"none": (
			"Nothing VisionClaw runs fetches from the internet: its commands never go online. To open a web address, ask "
			"VisionClaw to open it, and it is handed to your own browser.")},
	"less": {
		"does": "shows a long text a screenful at a time",
		"also": ("more", "most"),
		"like": (
			_own("reads a file's lines a part at a time, which is what a pager is for when you listen."),
			_ps("Get-Content", "is built into PowerShell. It reads a file, all of it or a number of lines.", same=False))},
	"man": {
		"does": "shows the help of a command",
		"also": ("info", "tldr"),
		"like": (_ps("Get-Help", "is built into PowerShell. It gives the help of a PowerShell command from the help files on this computer."),)},
	"uname": {
		"does": "says which system this is",
		"like": (_ps("Get-ComputerInfo", "comes with Windows PowerShell 5.1. It gives the facts of Windows and of the computer."),)},
	"ls": {
		"does": "lists what is in a folder",
		"also": ("dir", "ll", "la", "exa", "eza", "tree"),
		"like": (
			_own("lists what is in a folder, with sizes and dates."),
			_ps("Get-ChildItem", "is built into PowerShell. It lists what is in a folder."))},
	"cp": {
		"does": "copies files",
		"changes": True,
		"like": (_ps("Copy-Item", "is built into PowerShell. It copies files; VisionClaw names every file and asks first, and writes over nothing."),)},
	"mv": {
		"does": "moves or renames files",
		"changes": True,
		"like": (_ps("Move-Item", "is built into PowerShell. It moves files, and Rename-Item renames one; VisionClaw names every file and asks first."),)},
	"rm": {
		"does": "deletes files",
		"also": ("rmdir", "unlink", "del", "shred"),
		"changes": True,
		"like": (),
		"none": (
			"VisionClaw deletes nothing for good. Ask it in plain words to delete a file, and it moves the file to the "
			"Recycle Bin after asking you.")},
	"mkdir": {
		"does": "makes a folder",
		"changes": True,
		"like": (_ps("New-Item", "is built into PowerShell. It makes a folder or an empty file; VisionClaw asks first."),)},
	"pwd": {
		"does": "says which folder a command works in",
		"like": (_ps("Get-Location", "is built into PowerShell. It says the folder PowerShell works in."),)},
	"echo": {
		"does": "writes out a text",
		"also": ("printf",),
		"like": (_ps("Write-Output", "is built into PowerShell. It writes out what it is given."),)},
	"date": {
		"does": "says the date and time",
		"like": (_ps("Get-Date", "is built into PowerShell. It gives the date and time, in any form."),)},
	"sleep": {
		"does": "waits for a number of seconds",
		"like": (_ps("Start-Sleep", "is built into PowerShell. It waits for a number of seconds."),)},
	"whoami": {
		"does": "says which user is signed in",
		"like": (_exe("whoami", "comes with Windows, as a program of the same name.", same=True),)},
	"hostname": {
		"does": "says the computer's name",
		"like": (_exe("hostname", "comes with Windows, as a program of the same name.", same=True),)},
	"cut": {
		"does": "takes columns out of each line",
		"also": ("tr",),
		"like": (
			_ps("ForEach-Object", "is built into PowerShell. With the -split operator it takes each line apart into its columns.", same=False),)},
	"basename": {
		"does": "takes a path apart into its folder and its file name",
		"also": ("dirname",),
		"like": (_ps("Split-Path", "is built into PowerShell. It gives the folder or the file name of a path."),)},
	"realpath": {
		"does": "says where a path really leads",
		"also": ("readlink",),
		"like": (_ps("Resolve-Path", "is built into PowerShell. It writes a path out in full."),)},
	"stat": {
		"does": "says a file's size and dates",
		"like": (
			_own("says a file's size, dates and kind."),
			_ps("Get-Item", "is built into PowerShell. It gives a file's size, dates and other facts."))},
	"seq": {
		"does": "counts from one number to another",
		"like": (_lang("PowerShell's range operator", "written as two dots between two numbers, gives every whole number from the first to the second.", same=True),)},
}

if host.LINUX:
	# There is no PowerShell there, and most of these tools are: what does the same job is another of the system's own programs.
	from ..onlinux import alike
	alike.fit(FAMILIES, Like, POCKET, PROGRAM)

# Other names people ask for that are in no family: they are tools, so the words "is X on this computer" mean one.
OTHER_NAMES = frozenset((
	"git", "python", "python3", "pip", "node", "npm", "npx", "winget", "ffmpeg", "ssh", "scp", "wsl", "choco", "scoop",
	"java", "gcc", "make", "cmake", "dotnet", "docker", "perl", "ruby", "cargo", "rustc", "bash", "pwsh", "findstr",
	"certutil", "robocopy", "pandoc", "sqlite3", "nmap", "rsync", "vim", "nano", "emacs", "go", "code"))

# Names that are also everyday words. They mean a tool only where the words say that a tool is meant.
AMBIGUOUS = frozenset((
	"find", "sort", "cat", "head", "tail", "date", "test", "true", "false", "echo", "more", "less", "most", "man", "info",
	"which", "touch", "split", "join", "link", "cut", "sleep", "yes", "factor", "env", "sum", "tee", "ps", "kill", "top",
	"cp", "mv", "rm", "make", "code", "go", "zip", "tree", "diff", "fold", "pr", "tr", "la", "ll", "ag", "ack", "md5",
	"hostname", "uptime", "arch", "stat", "dir", "del", "comm", "fmt", "nl", "od", "seq", "expr", "shuf", "ln", "du", "df",
	"wc", "basename", "dirname", "mkdir", "rmdir", "unlink", "pwd", "tar", "printf", "java", "ruby", "perl", "bash",
	"nano", "docker", "node", "cargo", "who", "id", "tac", "truncate", "shred", "scoop", "expand", "touch", "pip", "most", "paste"))
# "tac", "wc", "nl", "du" and "df" are no English words, but they are short enough to be a typing slip or a name;
# they count where a marker is there, or after "with", "using", "use" and "run".
AFTER_MEANS = frozenset(("tac", "wc", "nl", "du", "df", "od", "tr", "pr", "seq", "shuf", "fmt", "comm", "expr", "stat", "tar", "ack", "ag"))

# Words that stand before "tool" or "command" in everyday speech: "which tool", "more tools". They count only
# after "the": "the which command".
SOFT = frozenset(("which", "more", "less", "most", "test", "true", "false", "yes", "info", "who", "id", "link", "make", "find", "sort", "top"))

_extra = set()
_byName = None


def addNames(names):
	"""Names of tools that a tool pack has (claw/toolpacks.py): they are tools' names too."""
	global _byName
	_extra.update(str(name).lower() for name in names)
	_byName = None


def families():
	"""{name or other name: the family's own name}."""
	global _byName
	if _byName is None:
		found = {}
		for name, family in FAMILIES.items():
			found[name] = name
			for other in family.get("also", ()):
				found.setdefault(other, name)
		_byName = found
	return _byName


def names():
	"""Every name that is a tool's name: the families, their other names, the well-known ones and a pack's."""
	return set(families()) | set(OTHER_NAMES) | set(_extra)


def familyOf(name):
	"""(the family's own name, the family) for a tool's name, or (None, None)."""
	low = _bare(name)
	own = families().get(low)
	return (own, FAMILIES[own]) if own else (None, None)


def _bare(name):
	low = str(name or "").strip().strip("\"'`").lower()
	return low[:-4] if low.endswith((".exe", ".com", ".cmd", ".bat")) else low


# --- Which tool the user's words name ---

_MARK = r"(?:tool|command|program|utility|util|binary|cmdlet)"
_NAME = r"([a-z][a-z0-9+_.-]{0,24}?)(?:\.exe)?"


def _is(word, strict):
	"""Whether a word is a tool's name: any known name where the words say a tool is meant (strict is False), else
	only a name that is no everyday word."""
	low = _bare(word)
	if low not in names():
		return False
	return not strict or low not in AMBIGUOUS


def toolNamed(request):
	"""The tool the user's own words name as the means or as the thing asked about, or None: "use grep to ...",
	"with the tac tool", "run wc on ...", "grep for ...", "the command called nl", "sort.exe". A name that is also
	an everyday word counts only with a word that says a tool is meant."""
	text = " " + " ".join(str(request or "").lower().split()) + " "
	# Said to be a tool: "the tac tool", "the tool called tac", "tac.exe", "coreutils tac", "unix sort".
	for found in re.finditer(r"\b(the |a |that |this )?" + _NAME + r" " + _MARK + r"\b", text):
		word = _bare(found.group(2))
		if _is(word, False) and (word not in SOFT or (found.group(1) or "").strip() == "the"):
			return word
	for pattern in (
			r"\b" + _MARK + r" (?:called |named )" + _NAME + r"\b",
			r"\b([a-z][a-z0-9+_-]{0,24})\.exe\b",
			r"\b(?:coreutils|unix|linux|gnu)(?:'s)? " + _NAME + r"\b"):
		for found in re.finditer(pattern, text):
			if _is(found.group(1), False):
				return _bare(found.group(1))
	# Named as the means: "use grep to", "with grep", "using wc", "run tac on", "through sha256sum".
	for found in re.finditer(r"\b(?:use|using|with|through|via|run|try|by)\s+(?:the\s+)?" + _NAME + r"\b", text):
		word = _bare(found.group(1))
		if _is(word, True) or (word in AFTER_MEANS and word in names()):
			return word
	# At the start, as the thing to do: "grep for dentist in my documents folder".
	found = re.match(r"\s*(?:please\s+|can you\s+|could you\s+)?" + _NAME + r"\s+(?:for|-[a-z])", text)
	if found and _is(found.group(1), True):
		return _bare(found.group(1))
	return None


def mentioned(request):
	"""The first tool's name anywhere in the words that is no everyday word, or one said to be a tool; for
	"is grep on this computer" and "what can I use instead of awk". None where there is none."""
	found = toolNamed(request)
	if found:
		return found
	for word in re.findall(r"[a-z][a-z0-9+_.-]{0,24}", " ".join(str(request or "").lower().split())):
		if _is(word, True):
			return _bare(word)
	return None


# --- What is nearest among the commands PowerShell has ---

def _words(name):
	"""A command's name as its small words: Get-ChildItem gives get, child, item."""
	return [word.lower() for word in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", str(name))]


def neighbours(name, facts, most=MOST_SAID):
	"""The commands of the running PowerShell (claw/psfacts.Facts) nearest to a name that is not here, best first:
	what a short name stands for; a name written nearly like it; the same noun with another verb; the same verb
	with a noun that shares its rarest words. Empty where there are no facts."""
	if host.LINUX:
		return alike.near(_bare(name), most, NEAR)
	if facts is None:
		return []
	try:
		commands, aliases, programs = facts._all()
	except Exception:
		return []
	low = _bare(name)
	if not low or not commands:
		return []
	found = []

	def add(text):
		if text and text.lower() != low and text not in found:
			found.append(text)

	if low in aliases:
		add(str(aliases[low].get("d") or ""))
	pool = {key: entry.get("n", key) for key, entry in commands.items()}
	pool.update({key: value for key, value in programs.items()})
	for key in difflib.get_close_matches(low, list(pool), n=most, cutoff=NEAR):
		add(pool[key])
	if "-" in low:
		verb, noun = low.split("-", 1)
		same = sorted(entry.get("n", key) for key, entry in commands.items() if "-" in key and key.split("-", 1)[1] == noun)
		for text in same[:2]:
			add(text)
		# The same verb, and a noun that shares words with the one asked for; a word few commands have counts more.
		wanted = _words(str(name).split("-", 1)[1]) or [noun]
		count = {}
		for key, entry in commands.items():
			for word in set(_words(str(entry.get("n", key)).split("-", 1)[-1])):
				count[word] = count.get(word, 0) + 1
		total = max(1, len(commands))
		ranked = []
		for key, entry in commands.items():
			if "-" not in key or key.split("-", 1)[0] != verb:
				continue
			have = set(_words(str(entry.get("n", key)).split("-", 1)[1]))
			score = sum(math.log(1 + total / count.get(word, total)) for word in wanted if word in have)
			if score > 0:
				ranked.append((-score / (1 + 0.15 * len(have)), entry.get("n", key)))
		for _score, text in sorted(ranked)[:most]:
			add(text)
	return found[:most]


# --- The suggestion ---

class Suggestion:
	"""What is closest to a name. name: what was asked for. family: the family's own name or "". does: what such a
	tool is for. here: the Likes that are here, the same job first. none: said where nothing here does it. near:
	names of commands written or built nearly like it. path: where it is, if it is here after all. source: how it
	got here (toolpacks.resolve). pack: the pack that has or could bring it, as {"name", "installed", "count"},
	or None. changes: such a tool changes things."""

	def __init__(self, name):
		self.name, self.family, self.does = name, "", ""
		self.here, self.none, self.near, self.path, self.source, self.pack, self.changes = [], "", [], "", "", None, False

	@property
	def isHere(self):
		return bool(self.path)

	def names(self):
		return [like.name for like in self.here] + [name for name in self.near if name not in [like.name for like in self.here]]


def _has(facts, like):
	"""Whether something is on this computer, as the running PowerShell says; taken to be where it cannot be asked,
	because every command in FAMILIES comes with Windows PowerShell 5.1 or with Windows."""
	if host.LINUX:
		return like.kind == POCKET or bool(host.program(like.name))
	if like.kind in (POCKET, LANGUAGE) or facts is None:
		return True
	try:
		if facts.load() is None:
			return True
		return bool(facts.has(like.name))
	except Exception:
		return True


def closest(name, facts=None, resolve=None, packOf=None):
	"""A Suggestion for a tool or command that was asked for. facts: claw/psfacts.Facts or None. resolve(name):
	where a program of that name is, as (path, how it got here), or None. packOf(name): the pack that has or could
	bring it, or None."""
	bare = _bare(name)
	found = Suggestion(bare or str(name))
	if resolve is not None:
		try:
			where = resolve(bare)
		except Exception:
			where = None
		if where:
			found.path, found.source = where[0], where[1]
	if packOf is not None:
		try:
			found.pack = packOf(bare)
		except Exception:
			found.pack = None
	own, family = familyOf(bare)
	if family is not None:
		found.family, found.does = own, family["does"]
		found.changes = bool(family.get("changes"))
		found.none = family.get("none", "")
		likes = [like for like in family.get("like", ()) if _has(facts, like)]
		# A program of the same name that "comes with Windows" is the thing itself where it was found; it is no neighbour.
		likes = [like for like in likes if not (like.kind == PROGRAM and like.name == bare)] if found.path else likes
		found.here = [like for like in likes if like.same] + [like for like in likes if not like.same]
	else:
		found.near = neighbours(name, facts)
	return found


def said(found, most=MOST_SAID):
	"""The suggestion in sentences for the user: whether it is here, what is closest and already here, each with what
	it does and how it differs, and what could be downloaded. At most `most` things are named."""
	name = found.name
	parts = []
	if found.isHere:
		parts.append(f"{name} is on this computer, at {found.path}." + (f" {found.source}" if found.source else ""))
		return " ".join(parts)
	parts.append(f"{name} is not on this computer." + (f" It is a tool that {found.does}." if found.does else ""))
	room = most - (1 if found.pack and not found.pack.get("installed") else 0)
	here = found.here[:max(1, room)]
	if here:
		lead = "The closest that is already here: " if len(here) == 1 else "The closest that are already here: "
		parts.append(lead + " ".join(like.sentence() for like in here))
	elif found.none:
		parts.append(found.none)
	elif found.near:
		parts.append(f"The nearest names that are here: {', '.join(found.near[:most])}.")
	else:
		parts.append("VisionClaw knows nothing on this computer that does the same job.")
	if found.pack and not found.pack.get("installed"):
		parts.append(
			f"VisionClaw can also download {name}: it is one of the {found.pack.get('count')} command-line tools of "
			f"{found.pack.get('name')}, free and from {found.pack.get('publisher')}. It asks you first. To get it, say: download {name}.")
	return " ".join(parts)


def hint(found):
	"""The suggestion in one sentence for a model that named something that is not here: what does the same job on
	this computer, by name. General words and the names of things that exist; never a line of code."""
	have = [like.name for like in found.here if like.kind != POCKET][:MOST_SAID] or found.near[:MOST_SAID]
	if not have:
		return f"{found.name} is not on this computer, and VisionClaw knows nothing here of that name."
	return f"{found.name} is not on this computer. What does the same job here: {', '.join(have)}."
