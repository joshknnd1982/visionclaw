# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - which system it runs on. VisionClaw is written for NVDA on Windows. It also runs in Linda, NVDA's own source
# brought to Linux (https://github.com/sona-linux/linda), on Sona Linux and other distributions. Everything that is
# different there is asked for here or is in the package onlinux, which is imported on Linux only; on Windows nothing in
# this file changes anything.
#
#   LINUX              whether this is Linux
#   flags(value)       the creation flags of a program on Windows; 0 on Linux, where Python takes none
#   dataDir()          where VisionClaw keeps its data on Linux
#   program(name)      where a program VisionClaw starts is, on Linux
#   notHere(what)      the sentence for something that exists on Windows only
#   note(path)         one of VisionClaw's own notes, as it is true on Linux
#   words(text)        one of VisionClaw's own sentences as it is true on Linux
#
# No NVDA dependencies.

import json
import os
import re
import shutil
import sys

LINUX = sys.platform.startswith("linux")
# What VisionClaw calls the system in its own sentences, at the start of a sentence and inside one.
SYSTEM = "The system" if LINUX else "Windows"
THE_SYSTEM = "the system" if LINUX else "Windows"
THE_SYSTEMS = "the system's" if LINUX else "Windows'"
READER = "Linda" if LINUX else "NVDA"
BIN = "trash" if LINUX else "Recycle Bin"
# Written by the package VisionClaw was installed from (package.nix): {"programs": {name: path}, "python": [folders],
# "package": what installed it}. Without it, programs are looked for on the PATH and where NixOS keeps them.
PATHS_FILE = "linux-paths.json"
# In the data folder inside an add-on: VisionClaw keeps its data there (a Linda folder to carry around, onlinux/carried.py).
STAYS = "stays-here.txt"
# For a program somewhere else, or a test: VISIONCLAW_LLAMA_SERVER names llama-server's file, and so on.
ENVIRONMENT = "VISIONCLAW_"
_ADDON_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
_paths = {}


def flags(value):
	"""subprocess' creationflags: what Windows is given, or 0 on Linux, where any other number is an error."""
	return 0 if LINUX else value


def _written(folder):
	try:
		with open(os.path.join(folder, PATHS_FILE), encoding="utf-8") as f:
			found = json.load(f)
	except (OSError, ValueError):
		return {}
	return found if isinstance(found, dict) else {}


def _gone(found):
	"""Whether not one of the programs the package named is there."""
	programs = found.get("programs")
	return bool(programs) and isinstance(programs, dict) and not any(_runs(path) for path in programs.values())


def _packages():
	"""Where VisionClaw's package puts the add-on on this computer: as its setup command keeps it, and where Nix installs."""
	share = os.path.join("share", "linda", "addons", "visionClaw")
	return (os.path.join(dataDir(), "nix-package", share), os.path.join(_usualData(), "nix-package", share), *(os.path.join(os.path.dirname(folder), share) for folder in _folders() if folder.endswith("/bin")))


def paths(folder=None):
	"""What the package wrote beside the add-on (PATHS_FILE), or {}. Read once. A copy carried here from another computer
	names programs that are only there: the package on this computer says where they are here."""
	folder = folder or _ADDON_DIR
	if folder not in _paths:
		found = _written(folder)
		if LINUX and _gone(found):
			here = next((one for one in map(_written, _packages()) if one and not _gone(one)), None)
			if here:
				found = {**here, **({"looker": found["looker"]} if "looker" in found else {})}  # the helper came with the add-on
		_paths[folder] = found
	return _paths[folder]


def _home():
	return os.path.expanduser("~")


# How a path begins that somebody writes out on Linux: /home/..., ~/..., $HOME/...; a slash alone, as in "yes / no", begins none.
PLACE = r"(?:~|\$\{?[A-Za-z_]\w*\}?)?/(?=[^\s/])"
# What never stands right before it: "and/or", "https://", "../up".
NO_PLACE = r"(?<![\w\"'`\\/:.~$}<])"


def dataDir():
	"""VisionClaw's data on Linux: $XDG_DATA_HOME/visionclaw, by default ~/.local/share/visionclaw. Not in the add-on's
	folder, as on Windows: that folder is replaced whole when the system is updated, and the models are many gigabytes.
	In a Linda folder to carry around it is in there (STAYS)."""
	carried = os.path.join(_ADDON_DIR, "data")
	return carried if os.path.isfile(os.path.join(carried, STAYS)) else _usualData()


def _usualData():
	base = os.environ.get("XDG_DATA_HOME") or ""
	# "All paths set in these environment variables must be absolute" (XDG Base Directory Specification).
	if not os.path.isabs(base):
		base = os.path.join(_home(), ".local", "share")
	return os.path.join(base, "visionclaw")


def _folders():
	"""Where NixOS puts programs that a service or a desktop session may not have on its PATH."""
	user = os.environ.get("USER") or os.path.basename(_home())
	return ("/run/wrappers/bin", os.path.join(_home(), ".nix-profile", "bin"),
		os.path.join(_home(), ".local", "state", "nix", "profile", "bin"), f"/etc/profiles/per-user/{user}/bin",
		"/run/current-system/sw/bin", "/nix/var/nix/profiles/default/bin", "/usr/local/bin", "/usr/bin", "/bin")


def _runs(path):
	return bool(path) and os.path.isfile(path) and os.access(path, os.X_OK)


# Where the programs of the system itself are: only its administrator puts something there.
SYSTEMS_OWN = ("/run/current-system/", "/run/wrappers/", "/etc/profiles/", "/nix/store/", "/usr/bin/", "/usr/sbin/", "/bin/", "/sbin/")


def program(name):
	"""The full path of a program, or "" where it is not on this computer: what the environment names, what the package
	was built with, the PATH, then the folders NixOS and other distributions keep programs in."""
	named = os.environ.get(ENVIRONMENT + re.sub(r"[^A-Z0-9]", "_", name.upper()))
	if named:
		return named if _runs(named) else ""
	known = paths().get("programs")
	path = known.get(name) if isinstance(known, dict) else None
	if _runs(path):
		return path
	path = shutil.which(name)
	if path:
		return os.path.abspath(path)
	if name in ("python", "py"):
		return program("python3")  # what starts Python there
	for folder in _folders():
		path = os.path.join(folder, name)
		if _runs(path):
			return path
	return ""


def languageFolders():
	"""Where the Python for the user's programs and the compilers are, for the PATH of what builds and starts them."""
	from ..onlinux import pyenv
	return list(dict.fromkeys(pyenv.folders() + [os.path.dirname(path) for path in map(program, ("node", "javac", "go", "cargo", "cc", "dotnet")) if path]))


def addPython():
	"""Put the Python packages VisionClaw needs and Linda's own Python lacks, as Pillow, where Python finds them: the
	folders the package names. At the end of the path, so that Linda's own come first."""
	for folder in paths().get("python") or ():
		if isinstance(folder, str) and os.path.isdir(folder) and folder not in sys.path:
			sys.path.append(folder)


def packaged():
	"""What VisionClaw was installed with on Linux, as "Nix", or "" where nobody says."""
	return str(paths().get("package") or "")


def startfile(path):
	"""Open a file, folder or address with the program the user has for it: os.startfile, or on Linux what the desktop has."""
	if LINUX:
		from ..onlinux import programs
		return programs.openUri(path)
	return os.startfile(path)


def notHere(what, why=""):
	"""The sentence for something that is only there on Windows. It begins as VisionClaw's own refusals do, so that it is
	sorted as one (claw/errors.py): it is said to the user, and neither tried again nor tried another way."""
	what = " ".join(str(what or "").split()).rstrip(".")
	why = " ".join(str(why or "").split())
	return f"VisionClaw does not do this on Linux: {what}." + (f" {why}" if why else "")


def note(path):
	"""The text of one of VisionClaw's own notes (claw/knowledge/*.md). On Linux what is about Windows itself in them, its keys,
	its settings, its file manager, gives way to what is true there (onlinux/notes.py)."""
	with open(path, encoding="utf-8") as f:
		text = f.read()
	if not LINUX:
		return text
	from ..onlinux import notes
	return notes.text(path, text)


# --- VisionClaw's own sentences, as they are true on Linux ---

# Where NVDA is a part of a name or of a thing that is NVDA's and not Linda's: NV Access's own guides, the add-on NVDA Coach,
# the NVDA wiki, the lessons of others that teach NVDA.
_KEPT = (r"(?<!\bLearn )(?<!\bteach )(?<!\bteaches )(?<!\bJAWS to )(?<!\bWindow-Eyes to )",
	r"(?![A-Za-z0-9_]| (?:(?:Developer|User|Add-on Development) Guide|Coach|[Ww]iki|workshops|Screen Reader Series)\b|'s community\b)")
# Each is (what stands in VisionClaw's English text, what is said on Linux), the longer ones first. Only VisionClaw's own
# sentences go through here, before anything of the user's is put into them: a file, a page or a window that has the word
# Windows in its name keeps it.
_WORDS = tuple((re.compile(pattern), said) for pattern, said in (
	(r"\bWindows UI Automation\b", "AT-SPI"),
	(r"\bthe Windows clipboard\b", "the clipboard"),
	(r"\bFile Explorer\b", "the file manager"),
	(r"\b[Tt]he Recycle Bin\b", "the trash"),
	(r"\bRecycle Bin\b", "trash"),
	(r"\bWindows Settings\b", "the system's settings"),
	(r"\bStart menu\b", "main menu"),
	(r"\bWindows key\b", "Super key"),
	(r"\bWindows &?OCR\b", "text recognition"),
	(r"\b([Tt])he Windows\b(?! key| ?\d| PowerShell| Server)", r"\1he system's"),
	(r"\bWindows security\b", "the system's security"),
	(r"\bWindows Update\b", "the system's updates"),
	(r"\bWindows' own\b", "the system's own"),
	(r"\bWindows'", "the system's"),
	(r"\bWindows\+", "Super+"),
	# Not "Windows 11" or "Windows PowerShell", which are names, and not the windows on the screen.
	(r"\b([Aa]) Windows (?=setting|part|feature|page|window)", r"\1 system "),
	(r"(?<!\b[Aa] )(?<![Pp]rogram for )(?<!Git for )\bWindows(?! ?\d| PowerShell| Server| Defender| Forms)\b", "the system"),
	(r"\bLearn NVDA as a beginner\b", "Learn Linda as a beginner"),
	(r"(?<![A-Za-z0-9_])[Aa]n NVDA" + _KEPT[1], "a Linda"),
	(r"(?<![A-Za-z0-9_])" + _KEPT[0] + "NVDA" + _KEPT[1], "Linda"),
	(r"(?<![\w.])winget(?![\w.])", "Nix"),
	# What the models are told first: they know NVDA, and nobody told them of Linda.
	(r"\bthe Linda screen reader\b", "the screen reader Linda, NVDA for Linux"),
))
_START = re.compile(r"(?:^|(?<=[.!?:] ))the (?=system|trash|file manager|clipboard)")


# A name another program chose or a sentence of another language: only the screen reader's name is changed there.
_NAME = re.compile(r"(?<![A-Za-z0-9_])NVDA" + _KEPT[1])


def named(text):
	"""A sentence of another language as it is said on Linux: Linda for NVDA, nothing else."""
	return _NAME.sub(READER, text) if LINUX and text else text


# What the user calls the screen reader. VisionClaw's plain code knows the settings, keys and add-ons of "NVDA", so a request
# about Linda's own is read as one about NVDA's. Only where the words after the name are about a screen reader: Linda is
# also what people are called, and "write a letter to Linda" stays as it is.
_READER_WORDS = (r"voice|speech|rate|speed|pitch|volume|settings?|preferences|configuration|config|menu|key|keys|keyboard|commands?|"
	r"add-?ons?|log|version|user guide|guide|help|manual|documentation|synthesi[sz]er|braille|profiles?|input gestures|gestures|sounds?|"
	r"audit|errors?|logging|punctuation|symbols?|verbosity|focus|browse mode|focus mode|object navigation|review cursor|python console|screen reader|cursor|store")
_ASKED = re.compile(rf"\bLinda(?=\+|'s?\s+(?:own\s+)?(?:{_READER_WORDS})\b|\s+(?:{_READER_WORDS})\b|\s+(?:say|says|speak|speaks|read|reads|announce|"
	r"announces|talk|talks|stop|stops)\b|"
	# What befalls a program, not a person: "did Linda crash", "how long has Linda been running", "when did Linda start?"
	r"\s+(?:(?:is|was|gets|keeps?|just)\s+)?(?:crash(?:ed|es|ing)?|froze|frozen|freez(?:e|es|ing)|lag(?:s|ged|ging)?|hung|hangs?|not responding|silent)\b"
	r"(?!\s+(?:up|out|on|into|her|his|their|our|my|your|the|a|an|at)\b)|\s+(?:is\s+)?(?:keeps?\s+)?making\b.*\b(?:errors?|beeps?)\b|"
	r"\s+(?:just\s+)?log(?:ged)?\b(?!\s+(?:in|out|on|off)\b)|\s+(?:had|have|get|got)\s+(?:any\s+|an\s+|some\s+)?errors?\b|"
	r"\s+(?:keeps?|stores?|saves?|writes?|puts?)\s+(?:its|the|all\s+its)\s+(?:own\s+)?(?:logs?|log\s+files?|settings?|add-?ons?|configuration|config|profiles?)\b|"
	r"\s+started\s+with\s+(?:\w+\s+)?add-?ons?\b|\s+check(?:ed)?\s+for\s+updates\b|\s+saved?\s+(?:my|the)\s+(?:profile|settings?|configuration)\b|"
	r"\s+(?:load(?:ed)?|doing\s+just\s+now)\s*[?.!]?\s*$|"
	r"\s+stopped\s+(?:talking|speaking|responding|reading|working)\b|\s+been\s+running\b(?!\s+(?:a|an|the|to|for|from|late)\b)|"
	r"\s+(?:last\s+)?(?:(?:start|clos|end)(?:ed)?|close|exit(?:ed)?|quit)(?:\s+(?:properly|normally|last time))*\s*[?.!]?\s*$)", re.IGNORECASE)
_OF_READER = re.compile(rf"\b((?:restart|quit|exit|close|update|start|stop|silence|mute|happen(?:ed|s|ing)\s+in)\s+)linda\b(?!'s|\s+(?-i:[A-Z]))|\b((?:{_READER_WORDS})\s+(?:of|in)\s+)linda\b(?!'s|\s+(?-i:[A-Z]))",
	re.IGNORECASE)
_TO_PERSON = re.compile(r"\b(?:to|from|with|call|email|mail|message|text|write|tell|dear|hi|hello|about|named|called|by)\s+$", re.IGNORECASE)


def asked(text):
	"""The user's request as VisionClaw's plain code reads it: on Linux "Linda's rate" is "NVDA's rate"."""
	if not LINUX or not text:
		return text
	return asAsked(text)


# Words to be written as they are, whoever Linda is in them.
_TO_WRITE = re.compile(r"^\s*(?:please\s+)?(?:type|dictate|paste|spell|translate|write(?!.*\badd-?on))\b", re.IGNORECASE)


def asAsked(text):
	if _TO_WRITE.match(text):
		return text

	def said(found):
		return found.group(0) if _TO_PERSON.search(text[:found.start()]) else "NVDA"
	return _OF_READER.sub(lambda found: (found.group(1) or found.group(2)) + "NVDA", _ASKED.sub(said, text))


def words(text):
	"""One of VisionClaw's own sentences as it is said on Linux: Linda for NVDA, the system for Windows, the trash for the
	Recycle Bin. On Windows the text as it is."""
	if not LINUX or not text:
		return text
	return asOnLinux(text)


def asOnLinux(text):
	if "NV Access" in text or "nvaccess" in text:
		return text
	before = text
	for pattern, said in _WORDS:
		text = pattern.sub(said, text)
	if text == before:
		return text
	return _START.sub("The ", text)
