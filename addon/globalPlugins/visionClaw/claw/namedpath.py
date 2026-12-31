# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A file or folder the user wrote out by its whole path, taken as exactly that one, as plain logic.

Found inside NVDA on 2026-12-22: 'run "C:\\Users\\...\\Garden\\days_until_spring.py"' was boiled down to loose words, and the folder
Documents was opened. The owner: "this proves that visionclaw code must be a lot smarter. make it so." What is written out is never
searched for by its words: it is that file, or it is said not to be there. Used by computer.py, goose.py and cmdline.py. No NVDA imports.
"""
import os
import re

from . import host

# A path on another computer (\\server\share) is not looked for: only asking whether it is there would reach that computer.
_START = r"(?:[A-Za-z]:[\\/]|~[\\/]|%[A-Za-z][\w()]*%[\\/]|\$env:[A-Za-z]\w*[\\/])"
_QUOTED = re.compile(rf"[\"\u201c\u201d'`](?P<path>{_START}[^\"\u201c\u201d`\r\n]*?)[\"\u201c\u201d'`](?=[\s,.;:!?)]|$)")
_BARE = re.compile(rf"(?<![\w\"'`\\/]){_START}\S[^\r\n]*")
if host.LINUX:
	_QUOTED = re.compile(rf"[\"\u201c\u201d'`](?P<path>{host.PLACE}[^\"\u201c\u201d`\r\n]*?)[\"\u201c\u201d'`](?=[\s,.;:!?)]|$)")
	_BARE = re.compile(rf"{host.NO_PLACE}{host.PLACE}[^\r\n]*")
_ENDS = re.compile(r"\.[A-Za-z0-9]{1,6}(?=[\s,;:!?)]|\.?$)")


# Files that hold a program written as text, which VisionClaw runs itself after a question (claw/gooserun.py), and files Windows starts.
WRITTEN = (".py", ".pyw", ".ps1", ".js", ".html", ".htm")
STARTED = (".exe", ".com", ".bat", ".cmd", ".msi", ".vbs", ".vbe", ".wsf", ".scr", ".jar", ".reg", ".lnk") + WRITTEN[:4]
if host.LINUX:
	STARTED += (".desktop", ".appimage", ".run", ".sh")


class Named:
	"""path: the full path. there: whether it is on this computer. isFolder. before and after: the words around it."""

	__slots__ = ("path", "there", "isFolder", "before", "after")

	def __init__(self, path, before, after):
		self.path = os.path.normpath(path)
		self.there, self.isFolder = os.path.exists(self.path), os.path.isdir(self.path)
		self.before, self.after = before.strip(), after.strip()

	@property
	def name(self):
		return os.path.basename(self.path) or self.path

	@property
	def ending(self):
		return "" if self.isFolder else os.path.splitext(self.path)[1].lower()


def _full(text):
	text = re.sub(r"^\$env:([A-Za-z]\w*)", r"%\1%", text.strip())
	return os.path.expandvars(os.path.expanduser(text))


def _begins(path):
	"""Whether a path written out begins at a folder of this computer. On Linux a slash alone begins one, so "/help" and the like
	are no paths; a drive's letter says it by itself."""
	if not host.LINUX:
		return True
	top = next((part for part in _full(path).split("/") if part), "")
	return any(os.path.isdir("/" + one.rstrip(".,;:!?)\"'")) for one in (top, top.split(" ")[0]) if one)


def find(text):
	"""The first path written out in a request, as a Named, or None. In quotes it is all of what stands there; without quotes
	a path may hold spaces, so the longest beginning that is on this computer counts, else what ends like a file."""
	text = str(text or "")
	quoted, bare = _QUOTED.search(text), _BARE.search(text)
	quoted = quoted if quoted and _begins(quoted.group("path")) else None
	bare = bare if bare and _begins(bare.group(0)) else None
	if quoted and (bare is None or quoted.start() <= bare.start()):
		return Named(_full(quoted.group("path")), text[:quoted.start()], text[quoted.end():])
	if bare is None:
		return None
	rest = bare.group(0)
	ends = [found.end() for found in re.finditer(r"\S(?=\s|$)", rest)]
	for end in reversed(ends[:40]):
		for tried in dict.fromkeys((rest[:end], rest[:end].rstrip(".,;:!?)\"'"))):
			if tried and os.path.exists(_full(tried)):
				return Named(_full(tried), text[:bare.start()], rest[len(tried):].lstrip(".,;:!?)\"'"))
	found = _ENDS.search(rest)
	end = found.end() if found else (ends[0] if ends else len(rest))
	tried = rest[:end].rstrip(".,;:!?)\"'")
	return Named(_full(tried), text[:bare.start()], rest[end:])


# Caja, Nautilus and Nemo give a copied file as its path where text is pasted (caja-clipboard-monitor.c, read on 2026-12-31).
COPIES = "In the file manager, Control+C on a file, then Control+V in a text field, gives its path."


def notThere(named):
	if host.LINUX:
		return f"There is no file or folder {named.path} on this computer. Nothing was opened or run. {COPIES}"
	return f"There is no file or folder {named.path} on this computer. Nothing was opened or run. In File Explorer, Control+Shift+C copies the path of the file you are on."
