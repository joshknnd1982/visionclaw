# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - tools: finding what is here, the catalog of what can be downloaded, the question before anything is
# downloaded or installed, the manifest of what was, and removing it again (docs/skillschain.md, Part 04; Phase 5
# of the plan). The owner said on 2026-11-20: "If tools can't be found, user must always be asked 'can visionclaw
# use commands to download needed tools such as grep and many others?' must keep track of what tools are
# downloaded and have ability to delete tools. Must never intentionally clutter user's pc storage." And: "add
# `winget install Microsoft.Coreutils` and all its tools".
#
# THE CATALOG IS DATA IN THIS FILE. It is no downloaded list and nothing a model can add to. It holds one entry,
# Microsoft Coreutils for Windows, because the owner said on 2026-11-20, asked what it may hold: "Yes, Coreutils
# only". Never add an entry without his yes; tests/test_toolpacks.py fails when the catalog or its servers change.
#
# How Coreutils is installed is his choice too ("Least change, ask about PATH"): through winget, with the
# installer's own switch that leaves the system PATH and what `find` and `sort` mean as Windows has them.
# VisionClaw calls every tool by its full path; the PATH change is offered in the question as the user's own choice.
#
# What was read on 2026-11-20, and where (read it again before changing anything here; write nothing from memory):
#   - winget 1.30.310, `winget install --help` and `winget uninstall --help` on the owner's computer: --id,
#     --exact, --source, --version, --silent, --accept-package-agreements, --accept-source-agreements,
#     --disable-interactivity and --custom ("Arguments to be passed on to the installer in addition to the
#     defaults") exist for install; --id, --exact, --silent, --accept-source-agreements and
#     --disable-interactivity for uninstall. Microsoft Learn, "install command (winget)", says the same.
#   - winget's manifest, microsoft/winget-pkgs, manifests/m/Microsoft/Coreutils/2026.9.3: InstallerType inno,
#     Scope machine, ElevationRequirement elevationRequired, the x64 and arm64 installers with their SHA-256.
#   - The installer's script, microsoft/coreutils, coreutils.iss at the tag v2026.9.3: AppId
#     {84814416-E113-451B-B34C-95A3B4A259A1}, DefaultDirName {autopf}\coreutils, PrivilegesRequired=admin; the
#     tasks addtopath, corefind and coresort, none with a flag; the registry key HKLM\SOFTWARE\Microsoft\coreutils
#     with DefaultFind and DefaultSort, 0 where the task is off and 1 where it is on; the folders bin and cmd made
#     by `coreutils.exe coreutils-manager refresh`; on every install and uninstall the entries of the system PATH
#     that begin with its folder are taken out, and bin is put before Windows' own folder only with addtopath; the
#     uninstaller takes away the PowerShell profile lines, the PATH entries, the registry key and the folder.
#   - Inno Setup's help, "Setup Command Line Parameters": /MERGETASKS is "Like the /TASKS parameter, except the
#     specified tasks will be merged with the set of tasks that would have otherwise been selected by default", and
#     "If a task name is prefixed with a "!" character, the task will be deselected." Its page on [Tasks] does not
#     say in words whether a task without a flag starts checked, so each task is named here, on or off, and
#     nothing is left to the default. "AppId also determines the actual name of the Uninstall registry key, to
#     which Inno Setup tacks on "_is1" at the end."
#   - Microsoft Learn, "Coreutils for Windows" and its page "Commands": the 78 commands in COMMANDS.
#   - The options in NATIVE: for wc, head, tail and sort from the tools' own pages at uutils.org (version 0.13.0);
#     for grep from the help text of GNU grep 3.0, because the page of Microsoft's grep lists none. So an option
#     is used only after the installed tool's own --help was seen to name it (Tools.verify).
# The first real install, with the owner's yes, on 2026-11-20 on his computer (winget 1.30.310, Coreutils 2026.9.3):
# winget handed the switch on. The computer's and the user's PATH in the registry were the same before and after,
# DefaultFind and DefaultSort were 0, the entry in Windows' list of installed programs was "Coreutils for Windows
# 2026.9.3", the one program is 9,351,520 bytes, and it took six seconds. The folder bin held 79 programs: those of
# COMMANDS below and coreutils-manager. Every option in NATIVE was named by the installed tool's own --help, and
# grep answered "grep 0.2.0". The first real removal, with his yes, the same day: three seconds; the registry key, the
# entry in Windows' list of installed programs and the folder were gone, and the PATH was as before. The folder went
# last, a few seconds after winget had returned. Still not known: what winget says when Windows' own permission
# question is answered with no (his computer asks none), and whether a stop reaches an installer that already runs.
# No NVDA dependencies; what comes from Windows is read through a System, which the tests stand in for.

import datetime
import json
import os
import re
import time

from . import debuglog, host, psalike, revtools, safewrite, scrub

FILE = "tools.json"
FOLDER = "tools"
COREUTILS = "microsoft-coreutils"
# The servers a catalog entry's download may come from. VisionClaw itself asks only winget; winget fetches the
# installer from the address its own manifest names, which is on this server.
HOSTS = ("github.com",)
ROUTES = ("winget",)
# How much the tools folder in VisionClaw's data may hold (the owner's decision D6), and how much must be free on
# the drive before something is installed there. The second is a first number, not a measured one.
BUDGET_MB = 500
NEEDS_FREE_MB = 200
# After how many days without use a pack is offered for removal, once.
UNUSED_DAYS = 60
INSTALL_SECONDS = 900
REMOVE_SECONDS = 300
# After a removal, how long VisionClaw goes on looking for the folder to be gone before it says that something was
# left behind, and how often it looks. Seen at the first real removal (2026-11-20): when winget had returned, the
# folder still held the uninstaller's own program; seconds later the folder was gone.
SETTLE_SECONDS = 8.0
SETTLE_STEP = 0.5
LOOK_SECONDS = 20
INSTALLED, REMOVED, FAILED = "installed", "removed", "failed"
# What a tool does to the computer, for whoever asks which of them may be run for the user.
READ, NEW, DELETE, RUNS, SYSTEM, ENDLESS = "read", "new", "delete", "runs", "system", "endless"

# The commands of Microsoft Coreutils for Windows, each with what it does in plain words and what it does to the
# computer (Part 04, section 6). Written from Microsoft Learn's page "Commands" (2026-11-20) and then corrected from
# the installed pack's own folder the same day: Learn lists `la`, which version 2026.9.3 does not have, and does not
# list `paste`, which it has. What is really there is always read from the installed pack's folder
# (Tools.commands); this table says what each is for.
COMMANDS = {
	"arch": (READ, "says which kind of processor this computer has"),
	"b2sum": (READ, "works out or checks a file's BLAKE2b checksum"),
	"base32": (READ, "writes a file's content as base32 text, or turns such text back"),
	"base64": (READ, "writes a file's content as base64 text, or turns such text back"),
	"basename": (READ, "gives the last part of a path, the file's name"),
	"basenc": (READ, "writes data in one of several text encodings"),
	"cat": (READ, "writes out what is in one or more files"),
	"cksum": (READ, "gives a file's CRC checksum and its size"),
	"comm": (READ, "compares two sorted files line by line"),
	"cp": (NEW, "copies files"),
	"csplit": (NEW, "splits a file into pieces at the lines that match"),
	"cut": (READ, "takes columns or characters out of each line"),
	"date": (SYSTEM, "says the date and time; it can also set them, which VisionClaw never does"),
	"df": (READ, "says how much room is free on each drive"),
	"dirname": (READ, "gives a path without its last part"),
	"du": (READ, "says how much room files and folders take"),
	"echo": (READ, "writes out a text"),
	"env": (RUNS, "runs a command with other environment variables, or lists them"),
	"expr": (READ, "works out a small calculation"),
	"factor": (READ, "gives the prime factors of a number"),
	"false": (READ, "does nothing and reports failure"),
	"find": (RUNS, "finds files and folders in a folder and below it; it can also delete what it finds or run a command on it, which VisionClaw never lets it"),
	"fmt": (READ, "fills paragraphs up to a line width"),
	"fold": (READ, "breaks long lines at a width"),
	"grep": (READ, "gives the lines that match a pattern"),
	"head": (READ, "gives the first lines of a file, ten unless told otherwise"),
	"hostname": (SYSTEM, "says the computer's name; it can also set it, which VisionClaw never does"),
	"join": (READ, "joins the lines of two files that share a column"),
	"link": (NEW, "makes a second name for a file"),
	"ln": (NEW, "makes links between files"),
	"ls": (READ, "lists what is in a folder"),
	"md5sum": (READ, "works out or checks a file's MD5 checksum"),
	"mkdir": (NEW, "makes folders"),
	"mktemp": (NEW, "makes a temporary file or folder"),
	"mv": (NEW, "moves or renames files"),
	"nl": (READ, "writes out a file with its lines numbered"),
	"nproc": (READ, "says how many processor cores a program can use"),
	"numfmt": (READ, "writes numbers in a form that is easier to read, or back"),
	"od": (READ, "writes out a file's bytes as numbers"),
	"paste": (READ, "joins the lines of several files side by side"),
	"pathchk": (READ, "checks whether a file's name is one every system can use"),
	"pr": (READ, "lays a file out in pages for printing"),
	"printenv": (READ, "writes out environment variables"),
	"printf": (READ, "writes out text in a given form"),
	"ptx": (READ, "makes an index of a file's words, each with the words around it"),
	"pwd": (READ, "says which folder a command works in"),
	"readlink": (READ, "says where a link leads"),
	"realpath": (READ, "writes a path out in full, as it really leads"),
	"rm": (DELETE, "deletes files for good, which VisionClaw never does"),
	"rmdir": (DELETE, "deletes empty folders, which VisionClaw never does"),
	"seq": (READ, "counts from one number to another"),
	"sha1sum": (READ, "works out or checks a file's SHA1 checksum"),
	"sha224sum": (READ, "works out or checks a file's SHA224 checksum"),
	"sha256sum": (READ, "works out or checks a file's SHA256 checksum"),
	"sha384sum": (READ, "works out or checks a file's SHA384 checksum"),
	"sha512sum": (READ, "works out or checks a file's SHA512 checksum"),
	"shuf": (READ, "gives the lines of a file in a chance order"),
	"sleep": (ENDLESS, "waits for a number of seconds"),
	"sort": (READ, "gives the lines of files in order; it can also write them into a file, which VisionClaw does not use"),
	"split": (NEW, "splits a file into several files"),
	"stat": (READ, "says a file's size, dates and other facts"),
	"sum": (READ, "gives a simple checksum of a file and counts its blocks"),
	"tac": (READ, "writes a file out with its last line first"),
	"tail": (READ, "gives the last lines of a file, ten unless told otherwise"),
	"tee": (NEW, "writes what passes through into files and passes it on"),
	"test": (READ, "checks what kind a file is, or compares two values"),
	"touch": (NEW, "sets a file's dates to now, or makes an empty file"),
	"tr": (READ, "replaces or takes out characters in what passes through"),
	"true": (READ, "does nothing and reports success"),
	"truncate": (NEW, "makes a file shorter or longer"),
	"tsort": (READ, "puts things in an order that keeps what must come first before what follows"),
	"unexpand": (READ, "turns runs of spaces into tabs"),
	"uniq": (READ, "leaves out lines that repeat the line before, or counts them"),
	"unlink": (DELETE, "deletes one file for good, which VisionClaw never does"),
	"uptime": (READ, "says how long the computer has been running"),
	"wc": (READ, "counts the lines, words and bytes of files"),
	"xargs": (RUNS, "builds command lines from what it is handed and runs them"),
	"yes": (ENDLESS, "writes the same line again and again until it is ended"),
}
# Tools that are run on one file with nothing else and only write to the user what they find (the ability
# tool-on-file). Each reads its file and changes nothing when it is given a file's full name and no option.
ON_FILE = (
	"cat", "tac", "nl", "head", "tail", "wc", "sort", "uniq", "od", "fold", "fmt", "pr", "md5sum", "sha1sum", "sha224sum",
	"sha256sum", "sha384sum", "sha512sum", "b2sum", "cksum", "sum", "base64", "base32", "stat", "du", "realpath", "shuf",
	"ptx", "tsort", "unexpand")
# What an ability's `native:` line may name: the tool, and beside it only these options. Whatever is not here is
# not run. "quiet": numbers a tool ends with that are no failure (grep ends with 1 where no line matched).
NATIVE = {
	"grep": {"options": ("--fixed-strings", "--ignore-case", "--line-number", "--with-filename", "--regexp=", "--max-count=", "--binary-files=without-match"), "quiet": (1,)},
	"wc": {"options": ("--lines", "--words", "--chars", "--bytes"), "quiet": ()},
	"head": {"options": ("--lines=",), "quiet": ()},
	"tail": {"options": ("--lines=",), "quiet": ()},
	"sort": {"options": ("--ignore-case", "--reverse", "--unique", "--numeric-sort"), "quiet": ()},
}
for _name in ON_FILE:
	NATIVE.setdefault(_name, {"options": (), "quiet": ()})

CATALOG = ({
	"id": COREUTILS,
	"name": "Microsoft Coreutils for Windows",
	"short": "Coreutils",
	"what": (
		"grep and about 75 other everyday command-line tools that people know from Linux and macOS, built for Windows "
		"by Microsoft"),
	"publisher": "Microsoft",
	"route": "winget",
	"source": "Microsoft.Coreutils",
	"wingetSource": "winget",
	"version": "2026.9.3",
	"read": "2026-11-20",
	"url": "https://github.com/microsoft/coreutils/releases/download/v2026.9.3/coreutils-2026.9.3-x64.exe",
	"size": 5152000,
	"sha256": "5600CAF3EA219274FEB3E8F8B626A80263EB5C41D531E36A0ACBC72CC670A229",
	"sha256arm64": "88BF91C1FD430B59472230B6F131FC84046F9F6832557C5C26CA630EDD2274A4",
	"licence": "the MIT License",
	"admin": True,
	# Where the installer puts it: the folder Windows keeps programs in, then these names.
	"folder": "coreutils",
	"program": "coreutils.exe",
	"bin": "bin",
	# The pack's own program in bin that manages the pack, which is no command of it: bin held 79 programs at the first
	# real install, the 78 commands and this one. Left out of what is counted (Tools.commands), so that the question
	# before ("78 tools") and the answer after agree; found inside NVDA on 2026-11-25, which said "79 commands".
	"manager": "coreutils-manager",
	# The installer's tasks, each named on or off: the system PATH, and what `find` and `sort` mean.
	"pathTask": "addtopath",
	"otherTasks": ("corefind", "coresort"),
	"registry": r"SOFTWARE\Microsoft\coreutils",
	"registryValues": ("DefaultFind", "DefaultSort"),
	"uninstallKey": "{84814416-E113-451B-B34C-95A3B4A259A1}_is1",
	"tested": "grep",
	"tools": tuple(COMMANDS),
},)

psalike.addNames(COMMANDS)


def megabytes(size):
	number = float(size or 0) / (1024 * 1024)
	return f"{number:.1f} MB" if number < 10 else f"{number:.0f} MB"


def checkEntry(entry):
	"""What is wrong with a catalog entry, as plain sentences; empty where nothing is. An entry can only ever be
	installed by the route and from the server this file allows, by a command line plain code builds."""
	wrong = []
	if not re.match(r"^[a-z0-9][a-z0-9-]{1,40}$", str(entry.get("id") or "")):
		wrong.append("Its id must be small letters, digits and hyphens.")
	if entry.get("route") not in ROUTES:
		wrong.append("Its route must be winget.")
	if not re.match(r"^[A-Za-z0-9][A-Za-z0-9.+-]{2,80}$", str(entry.get("source") or "")):
		wrong.append("Its winget id must be plain letters, digits and dots.")
	if not re.match(r"^[0-9][0-9A-Za-z.+-]{0,30}$", str(entry.get("version") or "")):
		wrong.append("Its version must be written out.")
	found = re.match(r"^https://([^/:@?#]+)/", str(entry.get("url") or ""))
	if not found or found.group(1).lower() not in HOSTS:
		wrong.append("Its download must come over https from a server VisionClaw allows.")
	if not re.match(r"^[0-9A-Fa-f]{64}$", str(entry.get("sha256") or "")):
		wrong.append("It needs the SHA-256 of its download.")
	for task in (entry.get("pathTask"),) + tuple(entry.get("otherTasks") or ()):
		if not re.match(r"^[a-z]{2,30}$", str(task or "")):
			wrong.append("An installer task must be a plain name.")
	for name in ("folder", "program", "bin"):
		if not re.match(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,40}$", str(entry.get(name) or "")):
			wrong.append(f"Its {name} must be a plain name.")
	for name in entry.get("tools") or ():
		if not re.match(r"^[a-z0-9][a-z0-9_+-]{0,30}$", str(name)):
			wrong.append("A tool's name must be small letters and digits.")
	for name in ("name", "what", "publisher", "licence"):
		if not str(entry.get(name) or "").strip():
			wrong.append(f"It must say its {name}.")
	return wrong


def packOf(name):
	"""The catalog entry that has a tool of this name, or whose own name it is, or None."""
	# On Linux: a program for Windows, with what every Linux has; any tool comes through Nix (onlinux/nixtools.py).
	return None if host.LINUX else known(name)


def known(name):
	"""The same entry on every system: whether a word is the name of a tool VisionClaw can get."""
	low = psalike._bare(name)
	for entry in CATALOG:
		if low in entry["tools"] or low in (entry["short"].lower(), entry["id"], entry["source"].lower(), entry["name"].lower()):
			return entry
	return None


# --- What is read from Windows ---

class System:
	"""Windows, as far as this file reads it. Everything here only reads; the tests stand in for all of it."""

	def env(self, name):
		return os.environ.get(name, "")

	def isFile(self, path):
		return os.path.isfile(path)

	def isDir(self, path):
		return os.path.isdir(path)

	def listDir(self, path):
		try:
			return sorted(os.listdir(path))
		except OSError:
			return []

	def fileSize(self, path):
		try:
			return os.path.getsize(path)
		except OSError:
			return 0

	def folderSize(self, path):
		total = 0
		for root, _folders, files in os.walk(path):
			for name in files:
				try:
					total += os.path.getsize(os.path.join(root, name))
				except OSError:
					pass
		return total

	def diskFree(self, path):
		import shutil
		try:
			return shutil.disk_usage(path).free
		except OSError:
			return None

	def _value(self, hive, key, name):
		import winreg
		root = {"HKLM": winreg.HKEY_LOCAL_MACHINE, "HKCU": winreg.HKEY_CURRENT_USER}[hive]
		for view in (winreg.KEY_WOW64_64KEY, 0):
			try:
				with winreg.OpenKey(root, key, 0, winreg.KEY_READ | view) as opened:
					return winreg.QueryValueEx(opened, name)[0]
			except OSError:
				continue
		return None

	def regValue(self, hive, key, name):
		"""A value of the registry, or None where it is not there."""
		try:
			return self._value(hive, key, name)
		except Exception:
			return None

	def regKey(self, hive, key):
		"""Whether a key of the registry is there."""
		if host.LINUX:
			return False
		import winreg
		root = {"HKLM": winreg.HKEY_LOCAL_MACHINE, "HKCU": winreg.HKEY_CURRENT_USER}[hive]
		for view in (winreg.KEY_WOW64_64KEY, 0):
			try:
				with winreg.OpenKey(root, key, 0, winreg.KEY_READ | view):
					return True
			except OSError:
				continue
		return False

	def machinePath(self):
		"""The folders of the computer's own PATH, as the registry has them now."""
		value = self.regValue("HKLM", r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment", "Path")
		return [part for part in os.path.expandvars(str(value or "")).split(os.pathsep) if part.strip()]

	def userPath(self):
		value = self.regValue("HKCU", "Environment", "Path")
		return [part for part in os.path.expandvars(str(value or "")).split(os.pathsep) if part.strip()]

	def processPath(self):
		return [part for part in os.environ.get("PATH", "").split(os.pathsep) if part.strip()]


class Found:
	"""Where a tool is. path: its full path. how: "pack" (a tool pack's own folder), "windows" (it comes with
	Windows) or "path" (a folder Windows looks in for programs, put there by someone else). pack: the catalog
	entry's id for "pack"."""

	def __init__(self, path, how, pack=""):
		self.path, self.how, self.pack = path, how, pack


# --- The tools ---

def _wait(cancel, seconds):
	"""Wait, or less where the request is stopped meanwhile. True where it was not stopped."""
	if cancel is not None:
		return not cancel.wait(seconds)
	time.sleep(seconds)
	return True


class Tools:
	"""folder: VisionClaw's own tools folder (data/tools), where tools.json is. system: a System. run(path,
	arguments, cancel=, timeout=): runs a program by its full path with a list of arguments and no shell
	(psrun.native), or None where nothing can be run. clock: for tests. budget(): megabytes the tools folder may
	hold. wait(cancel, seconds): a short wait that ends when the request is stopped; for tests."""

	def __init__(self, folder, system=None, run=None, clock=time.time, budget=None, wait=None):
		self.folder, self.system, self.run, self.clock = folder, system or System(), run, clock
		self.budget = budget or (lambda: BUDGET_MB)
		self.wait = wait or _wait
		self.path = os.path.join(folder, FILE) if folder else ""
		self._data = None
		self._found = {}

	# The manifest.

	def data(self):
		if self._data is None:
			found = None
			try:
				if self.path:
					with open(self.path, encoding="utf-8") as f:
						found = json.load(f)
			except (OSError, ValueError):
				found = None
			if not isinstance(found, dict) or not isinstance(found.get("tools"), list):
				found = {"version": 1, "tools": [], "declined": {}, "said": {}}
			found.setdefault("declined", {})
			found.setdefault("said", {})
			self._data = found
		return self._data

	def save(self):
		"""Write tools.json. A file that cannot be written is said by whoever asked; it is kept in memory meanwhile."""
		if not self.path:
			return False
		try:
			os.makedirs(os.path.dirname(self.path), exist_ok=True)
			with safewrite.atomic(self.path, suffix=".part", encoding="utf-8", newline="\n") as f:
				json.dump(self.data(), f, indent=1, ensure_ascii=False)
			return True
		except OSError as e:
			debuglog.error("tools", "The list of tools could not be written", e)
			return False

	def record(self, id_):
		"""What tools.json holds about a pack: the latest entry of that id, or None."""
		for entry in reversed(self.data()["tools"]):
			if entry.get("id") == id_:
				return entry
		return None

	def today(self):
		return datetime.date.fromtimestamp(self.clock()).isoformat()

	# What is here.

	def place(self, entry):
		"""Where a pack is when it is installed: {"folder", "program", "bin"}, full paths."""
		base = self.system.env("ProgramW6432") or self.system.env("ProgramFiles") or r"C:\Program Files"
		folder = os.path.join(base, entry["folder"])
		return {"folder": folder, "program": os.path.join(folder, entry["program"]), "bin": os.path.join(folder, entry["bin"])}

	def present(self, entry):
		"""Whether a pack is on this computer now, looked at each time: its program file is there."""
		return bool(self.system.isFile(self.place(entry)["program"]))

	def ours(self, entry):
		"""Whether VisionClaw installed this pack: tools.json says so, and it is still there."""
		found = self.record(entry["id"])
		return bool(found and found.get("state") == INSTALLED and self.present(entry))

	def commands(self, entry):
		"""The commands of an installed pack, read from its own folder, never from a table; the pack's own manager, which is
		no command of it, is left out."""
		names = []
		manager = str(entry.get("manager") or "").lower()
		for name in self.system.listDir(self.place(entry)["bin"]):
			stem, ending = os.path.splitext(name)
			if ending.lower() == ".exe" and re.match(r"^[A-Za-z0-9_+-]+$", stem) and stem.lower() != manager:
				names.append(stem.lower())
		return sorted(set(names))

	def forget(self):
		"""What was found is looked for again: after an install or a removal."""
		self._found = {}

	def resolve(self, name):
		"""Where a tool of this name is, as a Found, or None. A pack's own folder first, then the folders Windows
		looks in for programs: those this program was started with and those the registry has now, because a
		program that was started earlier, as NVDA was, does not see a folder that was added since. A bare name is
		never handed to a shell: whoever runs the tool uses the full path found here."""
		low = psalike._bare(name)
		if not re.match(r"^[a-z0-9][a-z0-9_.+-]{0,40}$", low or ""):
			return None
		if low in self._found:
			return self._found[low]
		if host.LINUX:
			path = host.program(low)
			self._found[low] = Found(path, "windows" if path.startswith(host.SYSTEMS_OWN) else "path") if path else None
			return self._found[low]
		found = None
		for entry in CATALOG:
			if low in entry["tools"] and self.present(entry):
				path = os.path.join(self.place(entry)["bin"], low + ".exe")
				if self.system.isFile(path):
					found = Found(path, "pack", entry["id"])
					break
		if found is None:
			seen = set()
			windows = os.path.normcase(self.system.env("SystemRoot") or self.system.env("windir") or r"C:\Windows")
			for folder in list(self.system.processPath()) + list(self.system.machinePath()) + list(self.system.userPath()):
				key = os.path.normcase(os.path.normpath(folder))
				if key in seen or not os.path.isabs(folder):
					continue
				seen.add(key)
				for ending in (".exe", ".com"):
					path = os.path.join(folder, low + ending)
					if self.system.isFile(path):
						found = Found(path, "windows" if key.startswith(windows) else "path")
						break
				if found is not None:
					break
		self._found[low] = found
		return found

	def cameFrom(self, found):
		"""How a tool got here, as a sentence."""
		if found.how == "pack":
			entry = next(entry for entry in CATALOG if entry["id"] == found.pack)
			return (f"It is one of the tools of {entry['name']}, which VisionClaw installed." if self.ours(entry)
				else f"It is one of the tools of {entry['name']}, which was on this computer already; VisionClaw did not install it.")
		if found.how == "windows":
			return "It comes with Windows."
		if host.LINUX:
			return "It is not a part of the system: someone put it on this computer, as VisionClaw does when you have it get a tool."
		return "It did not come from VisionClaw: someone put it into a folder Windows looks in for programs."

	def packFacts(self, name):
		"""For claw/psalike.closest: the pack that has or could bring a tool, or None."""
		entry = packOf(name)
		if entry is None or psalike._bare(name) not in entry["tools"]:
			return None
		return {"name": entry["name"], "publisher": entry["publisher"], "count": len(entry["tools"]), "installed": self.present(entry), "id": entry["id"]}

	def suggestion(self, name, facts=None):
		"""What is closest to a tool or command, with whether it is here and what could bring it (claw/psalike.py)."""
		def where(bare):
			found = self.resolve(bare)
			return (found.path, self.cameFrom(found)) if found else None
		return psalike.closest(name, facts, where, self.packFacts)

	def hereText(self, name, facts=None, cancel=None):
		"""Whether a tool or command is on this computer, and what is closest where it is not; said by plain code.
		A PowerShell command or short name is said as PowerShell has it."""
		low = psalike._bare(name)
		if facts is not None:
			try:
				facts.ensure(cancel)
				commands, aliases, _programs = facts._all()
				if low in aliases or low in commands:
					text = facts.hereText(name, cancel)
					found = self.resolve(low)
					return text + (f" A program of that name is here too, at {found.path}." if found else "")
			except Exception as e:
				debuglog.error("tools", "PowerShell's own facts could not be asked", e)
		return psalike.said(self.suggestion(name, facts))

	def aboutText(self, name, facts=None):
		"""What a tool is for, whether it is here, and what does the same job; for "what does the tac tool do"."""
		low = psalike._bare(name)
		entry = packOf(low)
		parts = []
		if low in COMMANDS:
			parts.append(f"{low} {COMMANDS[low][1]}." + (f" It is one of the {len(entry['tools'])} tools of {entry['name']}." if entry else ""))
		else:
			_own, family = psalike.familyOf(low)
			if family is not None:
				parts.append(f"{low} is a tool that {family['does']}.")
			else:
				return psalike.said(self.suggestion(name, facts))
		found = self.resolve(low)
		if found:
			parts.append(f"It is on this computer, at {found.path}. {self.cameFrom(found)}")
			if low in NATIVE and found.how == "pack":
				parts.append(f"To have it run on a file, say for example: run {low} on, and the file's name.")
		else:
			parts.append("It is not on this computer.")
			suggestion = self.suggestion(low, facts)
			here = suggestion.here[:2]
			if here:
				parts.append("What does the same job here: " + " ".join(like.sentence() for like in here))
			elif suggestion.none:
				parts.append(suggestion.none)
			if entry is not None and low in entry["tools"]:
				parts.append(f"VisionClaw can download it after it has asked you. To get it, say: download {low}.")
		return " ".join(parts)

	# What the user is told about what was downloaded.

	def infoText(self, request=""):
		"""What VisionClaw downloaded or installed, how much room it takes, when each was last used, what was here
		already, and what it can download. The whole list, said by plain code."""
		if host.LINUX:
			held = self.system.folderSize(self.folder) if self.folder and self.system.isDir(self.folder) else 0
			return f"VisionClaw's own tools folder holds {megabytes(held)} of the {int(self.budget())} MB it may hold."
		lines = []
		ours = [entry for entry in CATALOG if self.ours(entry)]
		others = [entry for entry in CATALOG if self.present(entry) and not self.ours(entry)]
		missing = [entry for entry in CATALOG if not self.present(entry)]
		if ours:
			lines.append("VisionClaw installed " + ("one set of tools:" if len(ours) == 1 else f"{len(ours)} sets of tools:"))
			for entry in ours:
				found = self.record(entry["id"]) or {}
				names = self.commands(entry)
				line = (
					f"{entry['name']}, version {found.get('version') or entry['version']}, through winget on {found.get('when', 'a day that was not written down')}"
					+ (f", because you asked: \"{found.get('request')}\"" if found.get("request") else "") + ". "
					f"It has {len(names)} commands and takes about {megabytes(found.get('size') or self.system.fileSize(self.place(entry)['program']))} "
					f"in {self.place(entry)['folder']}. ")
				line += (f"A tool of it was last used on {found['lastUsed']}. " if found.get("lastUsed") else "No tool of it has been used yet. ")
				line += ("Its commands are on the PATH, as you chose. " if found.get("onPath") else "It is not on the PATH: VisionClaw calls each tool by its full path. ")
				line += f"To remove it, say: remove {entry['short'].lower()}."
				lines.append(line)
		else:
			lines.append("VisionClaw has not downloaded or installed any tool on this computer.")
		for entry in others:
			lines.append(
				f"{entry['name']} is on this computer, in {self.place(entry)['folder']}, but VisionClaw did not install it, so it "
				"does not remove it. VisionClaw uses its tools where you name one.")
		for entry in missing:
			found = self.record(entry["id"]) or {}
			was = " It was removed again on " + str(found.get("removed")) + "." if found.get("state") == REMOVED and found.get("removed") else ""
			lines.append(
				f"VisionClaw can download {entry['name']}: {entry['what']}. The download is {megabytes(entry['size'])}. "
				f"It is installed only after a question that says what it changes.{was} To get it, say: download {entry['short'].lower()}.")
		held = self.system.folderSize(self.folder) if self.folder and self.system.isDir(self.folder) else 0
		lines.append(
			f"VisionClaw's own tools folder holds {megabytes(held)} of the {int(self.budget())} MB it may hold. "
			"VisionClaw's own small tools for searching and counting are part of VisionClaw and need no download.")
		return "\n".join(lines)

	# The question.

	def roomProblem(self, entry):
		"""Why there is not enough room for a pack, as a sentence, or "" where there is. Said before anything is asked."""
		free = self.system.diskFree(os.path.dirname(self.place(entry)["folder"]))
		if free is not None and free < NEEDS_FREE_MB * 1024 * 1024:
			return (
				f"The drive Windows keeps programs on has {megabytes(free)} free, and VisionClaw installs a tool only where "
				f"at least {NEEDS_FREE_MB} MB are free. Nothing was downloaded.")
		if self.folder and self.system.isDir(self.folder):
			held = self.system.folderSize(self.folder)
			if held > int(self.budget()) * 1024 * 1024:
				return (
					f"VisionClaw's own tools folder holds {megabytes(held)}, more than the {int(self.budget())} MB it may hold. "
					"Remove a tool first. Nothing was downloaded.")
		return ""

	def question(self, entry, request, wanted="", facts=None, uacWords="", winget=True):
		"""The question before a pack is downloaded and installed, written by plain code from the catalog entry: the
		tool, why, what is closest and already here, its size and where it comes from, its licence, what it changes
		on the computer, how it is removed, and that nothing else is touched. Asked whatever the settings say."""
		place = self.place(entry)
		wanted = psalike._bare(wanted)
		parts = []
		if request:
			parts.append(f"You asked: {request}")
		if wanted and wanted in entry["tools"]:
			elsewhere = self.resolve(wanted)
			if elsewhere is not None:
				# A program of that name is here already, from somewhere else: said, so that the user can decide.
				parts.append(f"A {wanted} is on this computer already, at {elsewhere.path}. {self.cameFrom(elsewhere)}")
			else:
				parts.append(f"{wanted} is not on this computer.")
				here = [like for like in self.suggestion(wanted, facts).here][:2]
				if here:
					parts.append("The closest that is already here: " + " ".join(like.sentence() for like in here))
		parts.append(
			f"Can VisionClaw use commands to download {('it, as part of ' if wanted and wanted in entry['tools'] else '')}"
			f"{entry['name']}? That is {entry['what']}: {len(entry['tools'])} tools, free, version {entry['version']}, under {entry['licence']}.")
		parts.append(
			f"Where it comes from: Windows' own package manager, winget, fetches the installer from {entry['publisher']}'s "
			f"page on {HOSTS[0]}, {megabytes(entry['size'])}, and checks it against the checksum in its own list.")
		parts.append(
			f"What it changes on this computer: it installs into {place['folder']}, for every user of this computer, which "
			f"needs administrator rights. {uacWords} It adds one entry to Windows' list of installed programs and one key "
			"to the registry, and nothing to the Start menu. " + (
				"This computer has PowerShell 7, and the installer may add lines to PowerShell 7's profile so that its "
				"commands are found there; its uninstaller takes them out again."
				if self.resolve("pwsh") is not None else
				"It changes no PowerShell profile here: the installer does that only where PowerShell 7.4 or later is installed."))
		parts.append(
			"VisionClaw installs it so that the system PATH and what the commands find and sort mean stay exactly as "
			"Windows has them, and calls each tool by its full path. If you want to type these commands yourself in a "
			"command window, choose the answer that also puts them on the PATH; find and sort stay Windows' own either way.")
		parts.append(
			"How much room it takes is measured after the install and said then. It is one program; its folder looks "
			"like about 700 megabytes, because every command is a second name for that one program, which takes its "
			"room only once.")
		parts.append(
			f"Saying yes accepts {entry['licence']} and winget's terms for its list. To remove it later, say: remove "
			f"{entry['short'].lower()}; VisionClaw then asks winget to uninstall it. Nothing else on this computer is touched.")
		if not winget:
			parts.append("winget is not on this computer, so VisionClaw cannot install it. Nothing was downloaded.")
		return "\n".join(parts)

	def choices(self, closest=False):
		"""The answers offered: yes; yes, and on the PATH; no, use what is here (where something is); no, do nothing."""
		found = ["Yes, download and install it", "Yes, and also put its commands on the PATH"]
		if closest:
			found.append("No, use the closest that is already here")
		found.append("No, do nothing")
		return found

	# The command lines, built by plain code from the catalog entry and from nothing else.

	def installArguments(self, entry, onPath=False):
		"""winget's arguments for an install, as a list: nothing is quoted, so nothing can be quoted wrongly. The
		installer's tasks are each named, on or off, so that nothing is left to the installer's default."""
		tasks = [("" if onPath else "!") + entry["pathTask"]] + ["!" + task for task in entry["otherTasks"]]
		return [
			"install", "--id", entry["source"], "--exact", "--source", entry["wingetSource"], "--version", entry["version"],
			"--silent", "--accept-package-agreements", "--accept-source-agreements", "--disable-interactivity",
			"--custom", "/MERGETASKS=" + ",".join(tasks)]

	def removeArguments(self, entry):
		return ["uninstall", "--id", entry["source"], "--exact", "--silent", "--accept-source-agreements", "--disable-interactivity"]

	def winget(self):
		"""winget's own program by its full path, or "" where it is not on this computer."""
		local = self.system.env("LOCALAPPDATA")
		if local:
			path = os.path.join(local, "Microsoft", "WindowsApps", "winget.exe")
			if self.system.isFile(path):
				return path
		found = self.resolve("winget")
		return found.path if found else ""

	# Installing, after the user's yes. Whoever calls this has asked.

	def install(self, entry, request="", onPath=False, cancel=None):
		"""Install a pack through winget and read back what really happened. Returns (worked, sentences for the
		user). Nothing here asks: the question was asked and answered with yes by whoever calls this."""
		if checkEntry(entry) or entry not in CATALOG:
			return False, "That is not something VisionClaw's catalog holds. Nothing was downloaded."
		if self.run is None:
			return False, "The part of VisionClaw that runs programs is not ready. Nothing was downloaded."
		winget = self.winget()
		if not winget:
			return False, (
				"winget, Windows' own package manager, is not on this computer, and it is the only way VisionClaw installs "
				f"{entry['name']}. Nothing was downloaded.")
		if self.present(entry):
			return False, f"{entry['name']} is on this computer already, in {self.place(entry)['folder']}. Nothing was downloaded."
		room = self.roomProblem(entry)
		if room:
			return False, room
		before = [os.path.normcase(part) for part in self.system.machinePath()]
		arguments = self.installArguments(entry, onPath)
		debuglog.log("tools", f"Installing {entry['id']} after the user's yes: {winget} {' '.join(arguments)}")
		done = self.run(winget, arguments, cancel=cancel, timeout=INSTALL_SECONDS)
		self.forget()
		here = self.present(entry)
		ended = getattr(done, "ended", "")
		said = _said(done)
		if not here:
			why = {
				"stopped": "You stopped it.", "timeout": f"It did not finish in {INSTALL_SECONDS // 60} minutes and was ended.",
				"no-start": "Windows did not start winget.", "security": "Windows security did not let winget start."}.get(ended, "")
			text = f"{entry['name']} was not installed. {why}".strip()
			if said:
				text += f" winget said: {said}"
			if ended in ("stopped", "timeout"):
				text += (
					" If its installer had already begun as administrator, VisionClaw cannot end that, and it may still finish: "
					"ask which tools VisionClaw downloaded in a minute, and it looks again.")
			text += " Nothing was written to VisionClaw's list of tools."
			debuglog.log("tools", f"The install of {entry['id']} did not happen: ended {ended!r}, exit {getattr(done, 'exit', None)}.")
			return False, text
		# It is there. What really happened is read back, and only that is said.
		place = self.place(entry)
		names = self.commands(entry)
		parts = [f"{entry['name']} is installed, in {place['folder']}, with {len(names)} commands."]
		after = [os.path.normcase(part) for part in self.system.machinePath()]
		binKey = os.path.normcase(place["bin"])
		onNow = any(part.rstrip("\\") == binKey.rstrip("\\") for part in after)
		others = [part for part in after if part not in before and part.rstrip("\\") != binKey.rstrip("\\")]
		if onPath and onNow:
			parts.append("Its commands are on the system PATH now, as you chose; a command window opened from now on finds them.")
		elif onPath:
			parts.append("You chose to have its commands on the PATH, but the installer did not put them there. VisionClaw calls each tool by its full path, so it works all the same.")
		elif onNow:
			parts.append(
				"The installer put its folder on the system PATH, although VisionClaw asked it not to. That changes what a "
				f"few commands mean in a command window. To take it off again, say: remove {entry['short'].lower()}.")
		else:
			parts.append("The system PATH is as it was.")
		if others:
			parts.append(f"The system PATH also gained: {', '.join(others)}.")
		changed = [name for name in entry["registryValues"] if self.system.regValue("HKLM", entry["registry"], name) not in (None, 0, "0")]
		if changed:
			parts.append(
				f"The installer set {' and '.join(changed)} so that its own version is preferred, although VisionClaw asked it "
				f"not to. To undo that, say: remove {entry['short'].lower()}.")
		else:
			parts.append("What find and sort mean in a command window is as it was.")
		tested = ""
		probe = self.resolve(entry["tested"])
		if probe is not None:
			try:
				looked = self.run(probe.path, ["--version"], cancel=cancel, timeout=LOOK_SECONDS)
				tested = next((line.strip() for line in str(getattr(looked, "out", "") or "").splitlines() if line.strip()), "")
			except Exception as e:
				debuglog.error("tools", "The first run of the new tool failed", e)
		parts.append(
			f"VisionClaw ran {entry['tested']} once to see that it works; it answered: {tested}." if tested
			else f"VisionClaw ran {entry['tested']} once to see that it works, and it gave no answer, so the tools may not work.")
		size = self.system.fileSize(place["program"])
		parts.append(f"It takes about {megabytes(size)} on the disk.")
		self.data()["tools"] = [found for found in self.data()["tools"] if found.get("id") != entry["id"]]
		self.data()["tools"].append({
			"id": entry["id"], "name": entry["name"], "version": entry["version"], "route": entry["route"], "source": entry["source"],
			"when": self.today(), "request": scrub.request(str(request or "")), "size": size, "commands": names, "lastUsed": "",
			"remove": f"winget uninstall --id {entry['source']} --exact", "state": INSTALLED, "onPath": bool(onNow),
			"folder": place["folder"], "tested": tested, "verified": {}})
		self.data()["declined"].pop(entry["id"], None)
		self.verify(entry, cancel)
		wrote = self.save()
		parts.append(
			f"It is written into VisionClaw's list of tools. To remove it, say: remove {entry['short'].lower()}." if wrote
			else "VisionClaw could not write its list of tools, so it will not know later that it installed this.")
		debuglog.log("tools", f"Installed {entry['id']}: {len(names)} commands, {size} bytes, on PATH {onNow}, tested {tested!r}.")
		return True, " ".join(parts)

	def verify(self, entry, cancel=None):
		"""Read each tool's own --help once and keep which of the options VisionClaw's abilities use it names
		(NATIVE). An option the installed tool does not name is not used. Only reads."""
		found = self.record(entry["id"])
		if found is None or self.run is None:
			return {}
		verified = {}
		for tool, rule in NATIVE.items():
			if tool not in entry["tools"] or not rule["options"]:
				continue
			where = self.resolve(tool)
			if where is None or where.how != "pack":
				continue
			try:
				looked = self.run(where.path, ["--help"], cancel=cancel, timeout=LOOK_SECONDS)
				text = str(getattr(looked, "out", "") or "") + "\n" + str(getattr(looked, "err", "") or "")
			except Exception as e:
				debuglog.error("tools", f"The help of {tool} could not be read", e)
				text = ""
			verified[tool] = [option for option in rule["options"] if re.search(r"(?<![\w-])" + re.escape(option.split("=")[0]) + r"(?![\w-])", text)]
		found["verified"] = verified
		return verified

	def mayUse(self, tool, options=()):
		"""Whether a pack's tool may be run with these options: every one is in NATIVE and was named by the
		installed tool's own --help."""
		rule = NATIVE.get(tool)
		if rule is None:
			return False
		entry = packOf(tool)
		found = self.record(entry["id"]) if entry else None
		named = ((found or {}).get("verified") or {}).get(tool)
		for option in options:
			if option not in rule["options"]:
				return False
			if named is not None and option not in named:
				return False
		return True

	def used(self, name):
		"""A tool of a pack was used: kept in tools.json, by plain code, so that what is never used can be offered
		for removal."""
		entry = packOf(name)
		found = self.record(entry["id"]) if entry else None
		if found is None or found.get("state") != INSTALLED:
			return
		today = self.today()
		if found.get("lastUsed") != today:
			found["lastUsed"] = today
			self.save()

	# Removing, after the user's yes.

	def removeQuestion(self, entry):
		found = self.record(entry["id"]) or {}
		return (
			f"Remove {entry['name']} from this computer? VisionClaw installed it on {found.get('when', 'an earlier day')}. winget "
			f"uninstalls it: the folder {self.place(entry)['folder']} with its {len(self.commands(entry))} commands, its key in the "
			"registry, its entry in Windows' list of installed programs, and its folder on the PATH if it is there. "
			"Nothing else is touched. You can have it downloaded again any time.")

	def remove(self, entry, cancel=None):
		"""Uninstall a pack VisionClaw installed, through winget, and read back what is left. (worked, sentences)."""
		if not self.present(entry):
			found = self.record(entry["id"])
			if found is not None and found.get("state") == INSTALLED:
				found["state"], found["removed"] = REMOVED, self.today()
				self.save()
			return False, f"{entry['name']} is not on this computer, so there is nothing to remove."
		if not self.ours(entry):
			return False, (
				f"{entry['name']} is on this computer, but VisionClaw did not install it, so VisionClaw does not remove it. "
				"To remove it yourself: Windows Settings, Apps, Installed apps.")
		if self.run is None:
			return False, "The part of VisionClaw that runs programs is not ready. Nothing was removed."
		winget = self.winget()
		if not winget:
			return False, "winget is not on this computer, so VisionClaw cannot uninstall it. To remove it yourself: Windows Settings, Apps, Installed apps."
		arguments = self.removeArguments(entry)
		debuglog.log("tools", f"Removing {entry['id']} after the user's yes: {winget} {' '.join(arguments)}")
		done = self.run(winget, arguments, cancel=cancel, timeout=REMOVE_SECONDS)
		self.forget()
		place = self.place(entry)
		if self.present(entry):
			said = _said(done)
			return False, f"{entry['name']} is still on this computer." + (f" winget said: {said}" if said else "") + " VisionClaw's list of tools was not changed."
		# The uninstaller takes its own program and the folder away a moment after winget has returned. So where the
		# folder is still there, VisionClaw looks again for a few seconds before it says that something was left.
		waited = 0.0
		while self.system.isDir(place["folder"]) and waited < SETTLE_SECONDS:
			if not self.wait(cancel, SETTLE_STEP):
				break
			waited += SETTLE_STEP
		left = []
		if self.system.isDir(place["folder"]):
			left.append(f"the folder {place['folder']}")
		if self.system.regKey("HKLM", entry["registry"]):
			left.append("its key in the registry")
		binKey = os.path.normcase(place["bin"]).rstrip("\\")
		if any(os.path.normcase(part).rstrip("\\") == binKey for part in self.system.machinePath()):
			left.append("its folder on the system PATH")
		found = self.record(entry["id"])
		found["state"], found["removed"] = REMOVED, self.today()
		self.save()
		text = f"{entry['name']} was removed from this computer."
		text += (f" The uninstaller left behind: {', '.join(left)}." if left else " Nothing of it is left: its folder, its registry key and its PATH entry are gone.")
		text += " VisionClaw's list of tools says so."
		debuglog.log("tools", f"Removed {entry['id']}; left behind: {left or 'nothing'}.")
		return True, text

	# Said no; and what was never used.

	def decline(self, entry):
		"""The user chose to use what is here instead: kept, so that the question is not put again for every
		request that names one of its tools. Asking for the download in words asks again."""
		self.data()["declined"][entry["id"]] = self.today()
		self.save()

	def declined(self, entry):
		return entry["id"] in self.data()["declined"]

	def unused(self):
		"""One sentence, said once, that offers a pack for removal that VisionClaw installed and that was not used
		for UNUSED_DAYS; "" where there is none. Nothing is ever removed by itself."""
		said = self.data()["said"]
		today = datetime.date.fromtimestamp(self.clock())
		for entry in CATALOG:
			found = self.record(entry["id"])
			if not found or found.get("state") != INSTALLED or ("unused:" + entry["id"]) in said or not self.present(entry):
				continue
			try:
				last = datetime.date.fromisoformat(found.get("lastUsed") or found.get("when") or "")
			except ValueError:
				continue
			if (today - last).days >= UNUSED_DAYS:
				said["unused:" + entry["id"]] = today.isoformat()
				self.save()
				return (
					f"This is said once: no tool of {entry['name']}, which VisionClaw installed, has been used for "
					f"{(today - last).days} days. To remove it, say: remove {entry['short'].lower()}. It asks you first.")
		return ""


def _said(done):
	"""What winget wrote, without its progress bars: the last lines that hold words."""
	text = (str(getattr(done, "out", "") or "") + "\n" + str(getattr(done, "err", "") or "")).replace("\r", "\n")
	lines = []
	for line in text.split("\n"):
		line = " ".join(line.split())
		if len(re.findall(r"[A-Za-z]{2,}", line)) >= 2 and line not in lines:
			lines.append(line)
	problem = str(getattr(done, "problem", "") or "")
	return " ".join(lines[-5:]) or problem


# --- What the user's words ask for ---

TOOLS_INFO, GET_TOOL, REMOVE_TOOL = "tools_info", "get_tool", "remove_tool"
JOBS = (TOOLS_INFO, GET_TOOL, REMOVE_TOOL)

_TOOLS = r"(?:command[- ]line |cli |unix |linux |little |small |extra |downloaded |installed )*(?:tools?|utilit(?:y|ies))"
_YOU = r"(?:you|visionclaw|vision claw)"
_GOT = r"(?:download(?:ed)?|install(?:ed)?|got|get|fetch(?:ed)?|added|put on|brought)"
_INFO = re.compile(
	r"\b(?:what|which|list|show|tell me|say|name)\b.{0,40}\b" + _TOOLS + r"\b.{0,30}\b(?:did|have|has|can|could|that|does)?\s*" + _YOU + r"\b.{0,20}\b" + _GOT + r"\b"
	r"|\b(?:what|which)\s+" + _TOOLS + r"\s+(?:can|could)\s+" + _YOU + r"\s+(?:download|install|get|fetch)\b"
	r"|\b(?:did|have)\s+" + _YOU + r"\s+(?:download|install|downloaded|installed|got|fetched)\s+(?:any|some|the)?\s*" + _TOOLS + r"\b"
	r"|\b(?:how much|how many)\b.{0,30}\b(?:room|space|disk|megabytes|storage)\b.{0,40}\b" + _TOOLS + r"\b"
	r"|\b" + _TOOLS + r"\b.{0,20}\b" + _YOU + r"\s+(?:have\s+)?(?:downloaded|installed|got|fetched)\b.{0,60}$"
	r"|\b(?:do|does)\s+" + _YOU + r"\s+have\b.{0,20}\b(?:downloaded|installed)\s+" + _TOOLS + r"\b"
	r"|\b" + _YOU + r"(?:'s)?\s+(?:downloaded|installed)\s+" + _TOOLS + r"\b", re.IGNORECASE)
_PACK = r"(?:microsoft(?:'s)?\s+)?core\s?utils(?:\s+for\s+windows)?"
_PACK_ASKED = re.compile(r"\b(?:is|are)\s+(?:the\s+)?" + _PACK + r"(?:\s+tools?)?\s+(?:installed|here|downloaded|on (?:this|my) (?:computer|pc|machine))\b", re.IGNORECASE)
_HERE = re.compile(r"^\W*(?:is|do i have|have i got|did you (?:download|install))\s+(?:the\s+)?(?P<what>[\w' -]{3,40}?)(?:\s+(?:installed|here|downloaded|on (?:this|my) (?:computer|pc|machine)))?\W*$", re.IGNORECASE)
_GET = re.compile(
	r"\b(?:download|install|fetch|get|grab|add)\b(?:\s+me)?\s+(?:the\s+|a\s+|that\s+|those\s+)?(?:tool\s+|command\s+|program\s+|utility\s+)?(?:called\s+|named\s+)?(?P<what>[\w+.' -]{2,60}?)"
	r"(?:\s+(?:tools?|commands?|utilit(?:y|ies)|program|package|pack|set))?(?:\s+(?:for me|please|now|again|from microsoft|on (?:this|my) (?:computer|pc|machine)|here))*\W*$",
	re.IGNORECASE)
_GET_IT = re.compile(r"^(?P<before>.{2,80}?)\b(?:download|install|fetch|get)\s+it\b\W*$", re.IGNORECASE)
_REMOVE = re.compile(
	r"\b(?:remove|uninstall|delete|get rid of|take off|take away|throw out)\b\s+(?:the\s+|that\s+|those\s+|my\s+)?(?:tool\s+|command\s+|program\s+)?(?:called\s+|named\s+)?(?P<what>[\w+.' -]{2,60}?)"
	r"(?:\s+(?:tools?|commands?|utilit(?:y|ies)|program|package|pack|set))?(?:\s+(?:for me|please|now|again|from (?:this|my) (?:computer|pc|machine)|here))*\W*$",
	re.IGNORECASE)
_REMOVE_OFF = re.compile(r"\btake\s+(?P<what>[a-z][a-z0-9+_.-]{1,24})\s+off\s+(?:this|my|the)\s+(?:computer|pc|machine)\b", re.IGNORECASE)
_REMOVE_THEM = re.compile(
	r"\b(?:downloaded|installed)\s+" + _TOOLS + r"\b.{0,40}\b(?:remove|uninstall|delete|get rid of)\s+(?:them|it|those)\b"
	r"|\b(?:remove|uninstall|delete|get rid of)\b.{0,12}\b(?:the\s+|all\s+(?:the\s+)?|every\s+)?" + _TOOLS + r"\s+(?:that\s+)?" + _YOU + r"\s+(?:have\s+)?(?:downloaded|installed|got|fetched)\b", re.IGNORECASE)
_UNIX_TOOLS = re.compile(r"^(?:the\s+)?(?:unix|linux|gnu)(?:\s+command[- ]line)?(?:\s+(?:tools?|commands?|utilit(?:y|ies)))?(?:\s+from\s+microsoft)?$", re.IGNORECASE)
_HOW = re.compile(r"^\W*(?:how (?:do|does|did|can|could|should|would|to|come|is|are)\b|why\b|should\b|what happens\b)", re.IGNORECASE)


def _named(what):
	"""Which tool or pack the words after "download" or "remove" name: (the name, whether it is a pack as a whole),
	or None where they name no tool. An everyday word that is also a tool's name does not count by itself."""
	text = " ".join(str(what or "").lower().replace("'s", "").split())
	text = re.sub(r"^(?:the|a|an|that|this|my|some)\s+", "", text)
	if not text:
		return None
	if re.fullmatch(_PACK + r"(?:\s+(?:tools?|commands?|utilit(?:y|ies)))?", text) or _UNIX_TOOLS.match(text):
		return CATALOG[0]["short"].lower(), True
	if revtools.named(text):
		return revtools.named(text), True
	for entry in CATALOG:
		if text in (entry["id"], entry["source"].lower(), entry["name"].lower()):
			return entry["short"].lower(), True
	word = re.sub(r"\s+(?:tools?|commands?|utilit(?:y|ies)|program)$", "", text)
	bare = psalike._bare(word)
	if re.fullmatch(r"[a-z][a-z0-9+_.-]{0,24}", bare) and bare in psalike.names():
		return bare, False
	return None


def wish(request):
	"""Which of the jobs about tools the user's own words ask for, or None: {"job": TOOLS_INFO, GET_TOOL or
	REMOVE_TOOL, "tool": the tool or pack named or "", "pack": the whole pack is meant, "all": everything VisionClaw
	downloaded}. Kept narrow, because these stand before every older job: a tool must be named, or the tools
	VisionClaw downloaded. A how-question is no job."""
	text = " ".join(str(request or "").split())
	if not text:
		return None
	from . import uninstall
	# What VisionClaw installed is to go again, whatever the words and however much of it: held against the list of what it really installed (claw/uninstall.py). How that is asked for is a question, which is answered.
	away = uninstall.wish(text)
	if away is not None:
		return {"job": TOOLS_INFO if away.asks else REMOVE_TOOL, "tool": "", "tools": [], "pack": False, "all": away.scope == uninstall.EVERYTHING, "update": False, "guess": False, "libraries": away.asks, "away": away}
	if _HOW.match(text):
		return None
	from . import anytool, gittool, libraries  # any tool by its name, through winget or from its GitHub releases page; they use this module
	# A Python library VisionClaw installed, to be removed or listed (claw/libraries.py); then words that speak of GitHub, which mean that way whatever winget has
	# (claw/gittool.py).
	named = libraries.wish(text) or gittool.wish(text) or anytool.wish(text)
	if named is not None:
		return named
	low = text.lower()
	if _REMOVE_THEM.search(low):
		return {"job": REMOVE_TOOL, "tool": "", "pack": True, "all": True}
	if _INFO.search(low) or _PACK_ASKED.search(low):
		return {"job": TOOLS_INFO, "tool": "", "pack": False, "all": False}
	found = _HERE.match(low)
	if found and revtools.named(found.group("what")):
		return {"job": TOOLS_INFO, "tool": revtools.named(found.group("what")), "pack": True, "all": False}
	found = _REMOVE_OFF.search(low)
	if found and _named(found.group("what")):
		name, pack = _named(found.group("what"))
		return {"job": REMOVE_TOOL, "tool": name, "pack": pack, "all": False}
	found = _REMOVE.search(low)
	if found:
		named = _named(found.group("what"))
		if named and (named[1] or named[0] not in psalike.AMBIGUOUS or re.search(r"\b(?:tool|command|program|utility)\b", low)):
			return {"job": REMOVE_TOOL, "tool": named[0], "pack": named[1], "all": False}
	found = _GET.search(low)
	if found:
		named = _named(found.group("what"))
		if named and (named[1] or named[0] not in psalike.AMBIGUOUS or re.search(r"\b(?:tool|command|program|utility)\b", low)):
			return {"job": GET_TOOL, "tool": named[0], "pack": named[1], "all": False}
	found = _GET_IT.search(low)
	if found:
		# "I want grep on this computer, download it": the tool is named before, by a name that is no everyday word.
		for word in re.findall(r"[a-z][a-z0-9+_.-]{1,24}", found.group("before")):
			named = _named(word)
			if named and (named[1] or named[0] not in psalike.AMBIGUOUS):
				return {"job": GET_TOOL, "tool": named[0], "pack": named[1], "all": False}
	return None
