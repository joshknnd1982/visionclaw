# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A place that Goose's model made up for the files of a program, put right before Goose gets it.

Found inside NVDA twice. On 2026-12-24 Qwen4 35B A3B wrote a whole program into C:\\Users\\Public\\us_holidays, a folder nobody had spoken of: the owner was asked whether to allow a file outside his
project, which nobody can answer who does not read code, and with his yes the project stayed empty and there was no program. In the morning of that day Qwen3 14B did the same with C:\\Users\\josh.

A program is written into its project, so plain code does what the model meant: the made-up folder is the project's folder. Everything the model asks for passes through VisionClaw on its way to
Goose (claw/modelrelay.py), and what it asks for with such a place is changed there, so Goose, the model's own record of what it did, and VisionClaw's judgement of the step (claw/goose.py) all see
the file in the project. From then on the same made-up folder means the project in every later step, also in a command.

Kept narrow: only a file written whole begins it, in a folder that is not on this computer, or a file of source code; and never where the user's own words name that place or one of their own folders. Everything
else outside the project is asked about as before. A program that is there already, in a place nobody named, is not written over: the model's goes into the project (the folder the first try made was
still there for the second).
No NVDA imports."""
import json
import os
import re

from . import attached, debuglog, host
from .goose import EDIT, SHELL, TREE, WRITE, placed

# The user's own folders by the words people have for them: "put it on my desktop" is the user's to say.
_OWN = {"desktop": r"\bdesktop\b", "documents": r"\bdocuments?\b", "downloads": r"\bdownloads?\b", "music": r"\bmusic\b", "pictures": r"\b(?:pictures?|photos?)\b", "videos": r"\bvideos?\b"}
# What a program's own folders are mostly called: such a one is not the program's folder itself.
_INNER = frozenset("src source data lib libs test tests assets sounds resources docs app include scripts modules".split())
_WRITTEN = re.compile(r"[A-Za-z]:[\\/][^\"'<>|*?\r\n]*")
if host.LINUX:
	_WRITTEN = re.compile(rf"(?<![\w\\/:.~$}}]){host.PLACE}[^\"'<>|*?\r\n]*")


class Places:
	"""The places a model made up in one round of a task. project: the folder it works in. said: the user's own words and the paths of what they attached."""

	def __init__(self, project, said=""):
		self.project, self.said = project, str(said or "")
		# {the made-up folder or file as the model wrote it: what it is in the project, "" for the project's folder itself}
		self.found = {}

	def _named(self, full):
		"""Whether the user's own words speak of this place."""
		low = os.path.normcase(full)
		for path in _WRITTEN.findall(self.said):
			# A path in running text goes on with the sentence, so each shorter beginning of it counts too.
			path = os.path.normcase(os.path.normpath(os.path.expandvars(os.path.expanduser(path.strip())) if host.LINUX else path.strip()))
			if low.startswith(path) or path.startswith(os.path.dirname(low)):
				return True
		parts = {part.lower() for part in re.split(r"[\\/]", full)}
		return any(name in parts and re.search(pattern, self.said, re.IGNORECASE) for name, pattern in _OWN.items())

	def _root(self, full):
		"""The made-up folder of the program a file belongs to; the file itself where its folder is there. A folder with the project's own name is that one, as in C:\\Users\\somebody\\Projects\\Dice game, with a
		name of the user that the model made up."""
		folder, name = os.path.dirname(full), os.path.normcase(os.path.basename(self.project))
		if os.path.isdir(folder):
			return full
		above = folder
		while os.path.dirname(above) != above and not os.path.isdir(above):
			if os.path.normcase(os.path.basename(above)) == name:
				return above
			above = os.path.dirname(above)
		while os.path.basename(folder).lower() in _INNER and not os.path.isdir(os.path.dirname(folder)):
			folder = os.path.dirname(folder)
		return folder

	def _inside(self, full):
		"""Where a place under a made-up one is in the project, or None."""
		low = os.path.normcase(full)
		for root, there in self.found.items():
			top = os.path.normcase(root)
			if low == top:
				return there or "."
			if low.startswith(top.rstrip("\\/") + os.sep) and not there:
				return os.path.relpath(full, root)
		return None

	def _command(self, text):
		"""A command with the made-up places in it as they are in the project, from the project's folder on: Goose's commands run there, and such a path has no space in it."""
		for root, there in sorted(self.found.items(), key=lambda item: -len(item[0])):
			steps = [re.escape(step) for step in re.split(r"[\\/]+", root) if step]
			drive = re.escape(steps[0][:1]) if re.match(r"[A-Za-z]", steps[0]) else None
			# As Windows writes it, with each backslash twice as in a program's text, with forward slashes, and as Git Bash writes a drive.
			lead = steps[0] + (rf"|(?<![\w.])/{drive}" if drive else "")
			text = re.sub(rf"(?:{lead})[\\/]+" + r"[\\/]+".join(steps[1:]) + r"(?![\w.-])", lambda _hit: there.replace("\\", "/") or ".", text, flags=re.IGNORECASE)
		return text

	def put(self, tool, given):
		"""What the model asks a tool for, with a made-up place put right; None where nothing is to be changed."""
		if not isinstance(given, dict):
			return None
		if tool == SHELL:
			command = str(given.get("command") or "")
			made = self._command(command) if self.found else command
			return dict(given, command=made) if made != command else None
		path = str(given.get("path") or "").strip()
		if tool not in (WRITE, EDIT, TREE) or not path:
			return None
		full, inside, _said = placed(path, self.project)
		if inside:
			return None
		there = self._inside(full)
		if there is None:
			if tool != WRITE or self._named(full):
				return None
			root = self._root(full)
			if root == full and attached.kind(full) != attached.SOURCE:
				return None
			self.found[root] = os.path.basename(full) if root == full else ""
			there = self._inside(full)
			debuglog.log("goose", f"Goose's model made up a place for the program's files: {root}. It is the project's folder from now on.")
		return dict(given, path=there)

	def calls(self, tool, text):
		"""The same for the text of a tool's fields as the model wrote it (claw/modelrelay.py). What cannot be read goes on as it is."""
		try:
			made = self.put(str(tool or ""), json.loads(text))
		except Exception as e:
			debuglog.detail("goose", f"What the model asked {tool} for could not be read, so it goes on as it is: {e}")
			return text
		return text if made is None else json.dumps(made, ensure_ascii=False)
