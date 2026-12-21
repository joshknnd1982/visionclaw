# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - what is kept of PowerShell runs, all of it inside VisionClaw's data folder, so that a portable
# copy carries it and nothing is scattered over the computer (docs/skillschain.md, Part 02, sections 6 and 7):
#
#   powershell/history/   one Markdown file for each run: the request, the script as it ran, what it does in plain
#                         words, what the user answered, what it wrote, how it ended, what changed
#   powershell/backups/   a copy of each file a script was about to change, in a folder named by the run
#   powershell/work/      a script's temporary files; emptied when a request ends and when VisionClaw starts
#   powershell/scripts/   scripts the user chose to keep, each with what it does in plain words
#
# The limits are the owner's (decision D6, 2026-11-20): 50 runs and 20 MB of history, backups for 14 days and
# 200 MB at most. Only VisionClaw's own files are ever pruned, and whoever prunes is told what went, so that it
# can be said. What looks like a secret is written as [hidden] (claw/scrub.py; decision D7), and the file says so.
# The files are the user's: plain Markdown, readable and deletable.
# No NVDA dependencies.

import json
import os
import re
import shutil
import threading
import time

from . import debuglog, scrub
from . import safewrite

FOLDER = "powershell"
HISTORY_RUNS = 50
HISTORY_BYTES = 20 * 1024 * 1024
# How much of what a script wrote is kept in its history file, in characters; the file says when there was more.
KEEP_OUTPUT = 256 * 1024
BACKUP_DAYS = 14
BACKUP_BYTES = 200 * 1024 * 1024
# How much one run may back up before the user is asked whether to go on without a backup.
BACKUP_RUN_BYTES = 50 * 1024 * 1024
# How many scripts the user may keep by name.
MAX_KEPT = 200

# The mark in a backup folder of a private chat (claw/chatprivate.py): such a folder is deleted when the chat ends, or when
# NVDA starts again after it closed in the middle.
PRIVATE = "private-chat"
_RUN = re.compile(r"^\d{8}-\d{6}-\d{2}$")
_NAME = re.compile(r"[^a-z0-9]+")


class TooBig(Exception):
	"""A file is too large to be backed up within what one run may use. path: which one; size: its bytes."""

	def __init__(self, path, size):
		super().__init__(f"{path} is too large to back up")
		self.path, self.size = path, size


def megabytes(size):
	"""A size in words: bytes, kilobytes or megabytes, as a person says it."""
	if size < 1024:
		return f"{size} bytes"
	if size < 1024 * 1024:
		return f"{size / 1024:.0f} kilobytes"
	return f"{size / (1024 * 1024):.1f} megabytes"


def slug(name):
	"""A name as a folder name: small letters, digits and hyphens."""
	return _NAME.sub("-", str(name or "").lower()).strip("-")[:60]


# Words of a request that say nothing about what a script does, for a name made from it.
_NAME_SKIP = frozenset((
	"the and with for from this that these those all any some please powershell script scripts command commands run "
	"use using can you could would will show tell give get find make have has what which who how many much are "
	"was were there here into onto out off not but its his her your our their them then than when where want need "
	"visionclaw computer").split())
NAME_WORDS = 4


def nameFrom(asked, taken=()):
	"""A name for a kept script, made by plain code from what the script was asked to do: its first telling words, as a
	folder name that none of the kept scripts has. Nothing that looks like a secret goes into it."""
	said = re.findall(r"[a-z0-9]+", scrub.clean(str(asked or "")).lower())
	words = [word for word in said if len(word) > 2 and word not in _NAME_SKIP and word != "hidden"][:NAME_WORDS]
	base = slug("-".join(words)) or "script"
	name, number = base, 2
	while name in taken:
		name, number = f"{base}-{number}", number + 1
	return name


def _size(path):
	"""The bytes of a file, or of everything in a folder."""
	if os.path.isfile(path):
		try:
			return os.path.getsize(path)
		except OSError:
			return 0
	total = 0
	for folder, _folders, files in os.walk(path):
		for name in files:
			try:
				total += os.path.getsize(os.path.join(folder, name))
			except OSError:
				pass
	return total


def _fence(text):
	"""A fence of backticks that is longer than any run of them in the text, so that the text stays inside it."""
	longest = max((len(run) for run in re.findall(r"`+", text or "")), default=0)
	return "`" * max(3, longest + 1)


class Keep:
	"""VisionClaw's folder for PowerShell runs. root: data/powershell."""

	def __init__(self, root):
		self.root = root
		self.history = os.path.join(root, "history")
		self.backups = os.path.join(root, "backups")
		self.work = os.path.join(root, "work")
		self.scripts = os.path.join(root, "scripts")
		self._lock = threading.Lock()
		self._last = ""

	# --- Runs ---

	def newRun(self, now=None):
		"""A name for a run that no other run has: the day, the time and a count."""
		stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(time.time() if now is None else now))
		with self._lock:
			for count in range(1, 100):
				run = f"{stamp}-{count:02d}"
				if run > self._last and not os.path.exists(os.path.join(self.history, run + ".md")):
					self._last = run
					return run
		return f"{stamp}-99"

	# --- History ---

	def write(self, run, asked, script, words, answer, facts, output, changed=(), notes=()):
		"""Write the history file of a run and return its path, or "" where it could not be written (that is no
		fault of the run). asked: the request, whole. script: as it ran, whole. words: what it does in plain
		words. answer: what the user chose. facts: how it ended, as the runner gives it. output: what it wrote.
		changed: what it changed, one sentence each. notes: anything else to say, such as a second try."""
		if debuglog.isPrivate():
			# A private chat leaves no history (claw/chatprivate.py).
			return ""
		output = str(output or "")
		# A request made in the VisionClaw chat is kept as a stand-in that names the chat, never its words (scrub.request).
		asked = scrub.request(asked)
		left = ""
		if len(output) > KEEP_OUTPUT:
			half = KEEP_OUTPUT // 2
			left = (
				f"What it wrote was {len(output)} characters long. Kept here are its first {half} and its last {half} "
				f"characters; {len(output) - 2 * half} characters in between were left out of this file.")
			output = output[:half] + "\n[... left out, see above ...]\n" + output[-half:]
		when = time.strftime("%Y-%m-%d %H:%M:%S")
		ended = facts.get("ended") or ("by its own exit" if not facts.get("finished") else "by itself")
		lines = [
			f"# PowerShell run {run}", "",
			f"- When: {when}",
			f"- You asked: {' '.join(str(asked or '').split()) or '(nothing was said)'}",
			f"- Your answer: {answer}",
			f"- How it ended: {ended}; exit number {facts.get('exit')}; {facts.get('seconds')} seconds",
			f"- Reported errors: {len(facts.get('errors') or ())}; warnings: {len(facts.get('warnings') or ())}",
			f"- How it was passed to PowerShell: {'written out after -Command' if facts.get('way') == 'plain' else 'on standard input, behind the fixed starter'}",
		]
		lines += [f"- {note}" for note in notes if note]
		lines += ["", "## What it does, in plain words", "", str(words or "").strip(), ""]
		fence = _fence(script)
		lines += ["## The script as it ran", "", fence + "powershell", str(script), fence, ""]
		lines += ["## What changed", ""]
		lines += [f"- {item}" for item in changed] or ["Nothing."]
		lines += ["", "## What it reported", ""]
		reported = [f"- Error: {' '.join(str(error.get('message', '')).split())}" for error in facts.get("errors") or ()]
		reported += [f"- Warning: {' '.join(str(warning).split())}" for warning in facts.get("warnings") or ()]
		reported += [f"- A program's error output: {' '.join(str(line).split())}" for line in facts.get("native") or () if str(line).strip()]
		lines += reported or ["Nothing."]
		lines += ["", "## What it wrote", ""]
		if left:
			lines += [left, ""]
		fence = _fence(output)
		lines += [fence, output.rstrip("\r\n"), fence, ""] if output.strip() else ["Nothing.", ""]
		text, hidden = scrub.scrub("\n".join(lines))
		if hidden:
			text += "\n" + scrub.said(hidden) + "\n"
		path = os.path.join(self.history, run + ".md")
		try:
			os.makedirs(self.history, exist_ok=True)
			safewrite.writeText(path, text, encoding="utf-8", newline="\n")
		except OSError:
			return ""
		return path

	def runs(self):
		"""The runs that are kept, newest first: (run, path)."""
		try:
			names = [name[:-3] for name in os.listdir(self.history) if name.endswith(".md") and _RUN.match(name[:-3])]
		except OSError:
			return []
		return [(run, os.path.join(self.history, run + ".md")) for run in sorted(names, reverse=True)]

	def read(self, run):
		"""The history file of a run, whole, or ""."""
		try:
			with open(os.path.join(self.history, run + ".md"), encoding="utf-8") as f:
				return f.read()
		except OSError:
			return ""

	def facts(self, run):
		"""What a run's file says at its top: {"when", "asked", "answer", "ended"}, and "script"."""
		text = self.read(run)
		found = {"run": run, "when": "", "asked": "", "answer": "", "ended": "", "script": ""}
		for line in text.splitlines()[:12]:
			for key, head in (("when", "- When: "), ("asked", "- You asked: "), ("answer", "- Your answer: "), ("ended", "- How it ended: ")):
				if line.startswith(head):
					found[key] = line[len(head):]
		at = text.find("## The script as it ran")
		if at >= 0:
			body = text[at:].split("\n", 2)[2] if text[at:].count("\n") >= 2 else ""
			opened = re.match(r"(`{3,})powershell\n", body)
			if opened:
				end = body.find("\n" + opened.group(1) + "\n", opened.end() - 1)
				found["script"] = body[opened.end():end] if end >= 0 else ""
		return found

	def forget(self, runs):
		"""Delete the history files of these runs. Returns how many went. The backups of a run stay until their
		days are up: they are what "undo that" needs."""
		gone = 0
		for run in runs:
			if not _RUN.match(str(run)):
				continue
			try:
				os.remove(os.path.join(self.history, run + ".md"))
				gone += 1
			except OSError:
				pass
		return gone

	def pruneHistory(self, most=HISTORY_RUNS, mostBytes=HISTORY_BYTES):
		"""Keep the newest runs within the count and the size. Returns how many files went."""
		gone, total = 0, 0
		for index, (run, path) in enumerate(self.runs()):
			size = _size(path)
			if index >= most or total + size > mostBytes:
				gone += self.forget([run])
			else:
				total += size
		return gone

	# --- Backups ---

	def backup(self, run, paths, mostBytes=BACKUP_RUN_BYTES, skip=()):
		"""Copy each file that is there now into the run's backup folder. Returns {path: copy}. Raises TooBig for
		the first file that does not fit into what one run may use, unless it is in `skip` (the user said to go on
		without a backup of it); OSError where a copy fails: then the script must not run."""
		folder = os.path.join(self.backups, run)
		made, used = {}, 0
		skipped = {os.path.normcase(path) for path in skip}
		for index, path in enumerate(paths):
			if not os.path.isfile(path) or os.path.normcase(path) in skipped:
				continue
			size = os.path.getsize(path)
			if used + size > mostBytes:
				raise TooBig(path, size)
			os.makedirs(folder, exist_ok=True)
			self.marked(folder)
			copy = os.path.join(folder, f"{index:03d}-{os.path.basename(path)}")
			shutil.copy2(path, copy)
			made[path] = copy
			used += size
		if made:
			try:
				with open(os.path.join(folder, "backup.json"), "w", encoding="utf-8") as f:
					json.dump({"run": run, "time": time.time(), "files": made}, f, indent=1)
			except OSError:
				pass
		return made

	def keepAside(self, run, path):
		"""Move a file into the run's backup folder instead of deleting it: for a file a script made that is taken
		away again, and for what stood in the way of a file that is put back. Returns where it went."""
		folder = os.path.join(self.backups, run)
		os.makedirs(folder, exist_ok=True)
		self.marked(folder)
		target = os.path.join(folder, f"aside-{int(time.time() * 1000) % 100000000}-{os.path.basename(path)}")
		shutil.move(path, target)
		return target

	# --- A private chat (claw/chatprivate.py) ---

	def marked(self, folder):
		"""A backup folder made for a private chat gets its mark, before anything is copied into it."""
		if debuglog.isPrivate():
			self._mark(folder)

	def _mark(self, folder):
		with open(os.path.join(folder, PRIVATE), "w", encoding="utf-8") as f:
			f.write("Made for a private chat; deleted when it ends.\n")

	def markPrivate(self, path):
		"""The backup folder a copy is in gets the mark; whether the path was a copy of this store."""
		root, path = os.path.normcase(os.path.abspath(self.backups)), os.path.abspath(path)
		folder = path if os.path.isdir(path) else os.path.dirname(path)
		if os.path.normcase(os.path.dirname(folder)) != root or not os.path.isdir(folder):
			return False
		try:
			self._mark(folder)
			return True
		except OSError:
			return False

	def holdRuns(self, since, until=None):
		"""The runs a chat made since then, up to `until`: their history goes, and their copies are marked."""
		first = time.strftime("%Y%m%d-%H%M%S", time.localtime(since))
		last = time.strftime("%Y%m%d-%H%M%S", time.localtime(until)) if until is not None else ""
		for run, _path in self.runs():
			if run < first:
				break
			if last and run[:len(last)] > last:
				continue
			if self.facts(run)["asked"] == scrub.CHAT_REQUEST:
				self.forget([run])
				self.markPrivate(os.path.join(self.backups, run))

	def _privateFolders(self):
		try:
			return [os.path.join(self.backups, name) for name in os.listdir(self.backups)
				if os.path.isfile(os.path.join(self.backups, name, PRIVATE))]
		except OSError:
			return []

	def releasePrivate(self):
		"""The chat is an ordinary one again: the copies are kept as any."""
		for folder in self._privateFolders():
			try:
				os.remove(os.path.join(folder, PRIVATE))
			except OSError:
				pass

	def forgetPrivate(self):
		"""Delete every copy made for a private chat. How many folders went."""
		gone = 0
		for folder in self._privateFolders():
			shutil.rmtree(folder, ignore_errors=True)
			gone += not os.path.exists(folder)
		return gone

	def pruneBackups(self, days=BACKUP_DAYS, mostBytes=BACKUP_BYTES, now=None):
		"""Take away backup folders that are older than the days, and the oldest beyond the size. Returns
		(how many folders went, how many bytes)."""
		now = time.time() if now is None else now
		try:
			folders = sorted(
				(name for name in os.listdir(self.backups) if os.path.isdir(os.path.join(self.backups, name))), reverse=True)
		except OSError:
			return 0, 0
		gone, freed, total = 0, 0, 0
		for name in folders:
			path = os.path.join(self.backups, name)
			size = _size(path)
			try:
				age = now - os.path.getmtime(path)
			except OSError:
				age = 0
			if age > days * 86400 or total + size > mostBytes:
				shutil.rmtree(path, ignore_errors=True)
				if not os.path.exists(path):
					gone += 1
					freed += size
			else:
				total += size
		return gone, freed

	def prune(self):
		"""Prune the history and the backups. Returns a sentence that says what went, or "" where nothing did."""
		runs = self.pruneHistory()
		folders, freed = self.pruneBackups()
		parts = []
		if runs:
			parts.append(f"the history of {runs} older PowerShell run{'s' if runs != 1 else ''}")
		if folders:
			parts.append(f"{folders} older backup folder{'s' if folders != 1 else ''} ({megabytes(freed)})")
		if not parts:
			return ""
		return "VisionClaw took away " + " and ".join(parts) + " of its own, to stay within its limits."

	# --- The work folder ---

	def workFolder(self):
		"""The folder for a script's temporary files, made if it is not there."""
		os.makedirs(self.work, exist_ok=True)
		return self.work

	def cleanWork(self):
		"""Empty the work folder: when a request ends, and when VisionClaw starts. Returns how many things went."""
		gone = 0
		try:
			names = os.listdir(self.work)
		except OSError:
			return 0
		for name in names:
			path = os.path.join(self.work, name)
			try:
				shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)
				gone += 1
			except OSError:
				pass
		return gone

	# --- Scripts the user chose to keep ---

	def kept(self):
		"""The names of the scripts that are kept, in order."""
		try:
			return sorted(name for name in os.listdir(self.scripts) if os.path.isfile(os.path.join(self.scripts, name, "script.ps1")))
		except OSError:
			return []

	def keepScript(self, name, script, words, asked=""):
		"""Keep a script under a name, with what it does in plain words beside it. Returns the folder. Raises
		ValueError with a sentence where the name is no name, is taken, or there are too many: nothing is ever
		overwritten."""
		folder = slug(name)
		if not folder:
			raise ValueError("A kept script needs a name of letters or digits.")
		path = os.path.join(self.scripts, folder)
		if os.path.exists(path):
			raise ValueError(f"A script called {folder} is kept already. Choose another name; nothing was overwritten.")
		if len(self.kept()) >= MAX_KEPT:
			raise ValueError(f"{MAX_KEPT} scripts are kept already. Forget one before keeping another.")
		os.makedirs(path)
		with open(os.path.join(path, "script.ps1"), "w", encoding="utf-8-sig", newline="\r\n") as f:
			f.write(script)
		about = [
			f"# {folder}", "", f"Kept on {time.strftime('%Y-%m-%d')} from a PowerShell script VisionClaw ran.", "",
			f"You asked: {' '.join(str(asked or '').split())}" if asked else "", "",
			"## What it does, in plain words", "", str(words or "").strip(), "",
			"VisionClaw checks this script again, and asks again, every time it is to be run.", ""]
		with open(os.path.join(path, "ABOUT.md"), "w", encoding="utf-8", newline="\n") as f:
			f.write(scrub.clean("\n".join(about)))
		return path

	def keptScript(self, name):
		"""The text of a kept script, or None."""
		try:
			with open(os.path.join(self.scripts, slug(name), "script.ps1"), encoding="utf-8-sig") as f:
				return f.read().replace("\r\n", "\n")
		except OSError:
			return None

	def sizes(self):
		"""How much room each part takes, in bytes."""
		return {name: _size(getattr(self, name)) for name in ("history", "backups", "work", "scripts")}
