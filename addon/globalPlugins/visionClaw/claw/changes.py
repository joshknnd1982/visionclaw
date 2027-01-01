# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a record of every setting VisionClaw has changed: what it was, what it became, when, and which
# request asked for it. Nothing VisionClaw changes is lost: the user can ask what was changed and have any of
# it put back. Kept between sessions. No NVDA dependencies.

import json
import os
import threading
import time

from .memory import words
from . import debuglog, safewrite, scrub

MAX_CHANGES = 200
# A change that is not a setting of NVDA is told apart by how its "setting" begins, and put back by the tool that
# made it: "file:" (computertools), "classicspeech:" (partnertools), "ownfix:" (diagnosetools), and, for what is
# built on this later (docs/skillschain.md): "ps:" for what a PowerShell script changed, and "learn:" for what
# VisionClaw wrote down by itself. Nothing records one of the last two yet.
PS, LEARN = "ps:", "learn:"
# The engine the models run in, or FFmpeg kept for it, changed for a newer build (engineupdate.py): put back by going to
# the engine before, or, where that one was deleted when the newer one came, to an older engine that is here (the one a
# VisionClaw update brought again); or by taking that FFmpeg away again.
ENGINE = "engine:"
# What Goose changed in a coding project, put back from its restore point (goosetools.py).
GOOSE = "goose:"
# What one of VisionClaw's abilities changed on Linux (onlinux/doings.py).
ON_LINUX = "linux:"
# Words that ask for an undo; they do not say which setting is meant.
_UNDO_WORDS = words(
	"undo revert restore put back change changed changes return reset previous before again last earlier original "
	"visionclaw setting settings was were what how way had")


class ChangeLog:
	def __init__(self, path):
		self._path = path
		self._lock = threading.Lock()
		self._changes = None
		# How many changes were put on the list while NVDA runs: the list keeps only the last MAX_CHANGES, so its length
		# does not say whether a step put one there (claw/tries.py).
		self.made = 0

	def _load(self):
		if self._changes is None:
			try:
				with open(self._path, encoding="utf-8") as f:
					data = json.load(f)
				self._changes = [c for c in data if isinstance(c, dict) and "setting" in c]
			except (OSError, ValueError):
				self._changes = []
		return self._changes

	def _save(self):
		try:
			os.makedirs(os.path.dirname(self._path), exist_ok=True)
			with safewrite.atomic(self._path, encoding="utf-8") as f:
				# What a private chat changed is on the list while the chat lasts, and never in the file (claw/chatprivate.py).
				json.dump([c for c in self._changes if not c.get("private")], f, indent=1)
		except OSError:
			pass

	def add(self, setting, label, old, new, oldShown, newShown, request="", profile="", program="", more=None):
		"""Record a change. old and new are the values as the setting stores them; the shown ones are for people.
		profile and program: for a setting changed for one program only, NVDA's configuration profile that holds
		it and what the program is called (claw/profiles.py). more: what else the tool that puts it back needs,
		as a dictionary of plain values; kept with the change as it is."""
		with self._lock:
			changes = self._load()
			entry = {
				"setting": setting, "label": label, "old": old, "new": new, "oldShown": str(oldShown),
				# Inside the chat's own work, a stand-in that names the chat, never its words (scrub.request).
				"newShown": str(newShown), "request": scrub.request(request), "time": time.time(), "undone": False,
			}
			if profile:
				entry["profile"], entry["program"] = profile, program or profile
			for name, value in (more or {}).items():
				entry.setdefault(name, value)
			if debuglog.isPrivate():
				entry["private"] = True
			changes.append(entry)
			self.made += 1
			del changes[:-MAX_CHANGES]
			self._save()
			return dict(entry)

	def addPs(self, kind, target, old, new, oldShown, newShown, putBack, request="", label=""):
		"""Record what a PowerShell script changed, so that it can be listed and put back. Only what can be put
		back is recorded: putBack says how, as plain data for the tool that does it, and without it nothing is
		recorded and None is returned.
		kind: what kind of thing was changed, in a word, such as a file or a setting of Windows; target: which one;
		label: what it is called when the user is told, the kind and the target where nothing else is given."""
		if not putBack:
			return None
		kind, target = " ".join(str(kind or "").split()), " ".join(str(target or "").split())
		return self.add(
			f"{PS}{kind}", label or f"the {kind} {target}".strip(), old, new, oldShown, newShown, request,
			more={"target": target, "putBack": putBack})

	def addLearned(self, kind, store, ident, text, evidence="", request=""):
		"""Record what VisionClaw wrote down by itself, so that "undo that" takes away exactly that.
		kind: what kind of thing it is, as the user is told it, such as a memory or a line on a scratchpad; store:
		where it was written; ident: what it is known by there; text: what was written, whole; evidence: what it
		was learned from, in a sentence."""
		kind = " ".join(str(kind or "").split())
		return self.add(
			f"{LEARN}{kind}", f"{kind} VisionClaw wrote down by itself", "", text, "not there", str(text), request,
			more={"store": store, "id": ident, "text": text, "evidence": evidence,
				"said": f"VisionClaw wrote down by itself, as {kind}: {text}"})

	# A private chat (claw/chatprivate.py, Group 8b, idea 19): its changes are in memory only.

	def hold(self, since, until=None):
		"""What the chat that began at `since` changed, up to `until`, is held in memory only from now on, and goes from the file. The entries."""
		from . import chatprivate
		with self._lock:
			held = [c for c in self._load() if chatprivate.isOurs(c, since, until) and not c.get("private")]
			for entry in held:
				entry["private"] = True
			if held:
				self._save()
			return [dict(c) for c in held]

	def release(self):
		"""The chat is an ordinary one again: what was held in memory is written as any change."""
		with self._lock:
			held = [c for c in self._load() if c.pop("private", False)]
			if held:
				self._save()
			return len(held)

	def forgetPrivate(self):
		"""The private chat ended: its changes go from the list. How many of them still stood."""
		with self._lock:
			held = [c for c in self._load() if c.get("private")]
			if held:
				self._changes = [c for c in self._changes if not c.get("private")]
			return sum(1 for c in held if not c.get("undone"))

	def pending(self):
		"""The changes that have not been undone, newest first."""
		with self._lock:
			return [dict(c) for c in reversed(self._load()) if not c.get("undone")]

	def markProfileGone(self, profile):
		"""A program's configuration profile was deleted: what was changed in it is gone with it."""
		with self._lock:
			for stored in self._load():
				if stored.get("profile") == profile:
					stored["undone"] = True
			self._save()

	def markUndone(self, change):
		# A change is told by its time, its kind, what it changed and its label: two changes of one script may be recorded
		# within the same tick of the clock (2026-11-25, two values of one script), and only the one put back is marked.
		with self._lock:
			for stored in self._load():
				if (stored["time"] == change["time"] and stored["setting"] == change["setting"]
						and stored.get("target") == change.get("target") and stored.get("label") == change.get("label")):
					stored["undone"] = True
			self._save()

	def text(self, limit=12):
		"""The changes that still stand, newest first, in sentences."""
		lines = []
		for change in self.pending()[:limit]:
			when = time.strftime("%d %B at %H:%M", time.localtime(change["time"]))
			# A capital at the start only: the name of a file keeps its own capitals.
			label = change["label"][:1].upper() + change["label"][1:]
			if change.get("said"):
				# A change that is no step from one value to another says itself what it was.
				lines.append(f"{str(change['said']).rstrip('.')}, on {when}.")
				continue
			where = f", only in {change.get('program') or change['profile']}" if change.get("profile") else ""
			lines.append(f"{label}{where}: from {change['oldShown']} to {change['newShown']}, on {when}.")
		return "\n".join(lines)


def kindOf(change):
	"""How a recorded change begins where it is not a setting of NVDA, such as "file:" or PS, or "" for a setting."""
	head, colon, _rest = str((change or {}).get("setting") or "").partition(":")
	return head + colon if colon and head.isalpha() else ""


# What one request changed at once is put back at once. Found inside NVDA on 2026-11-25: "turn on dark mode" ran one script
# that set two values, recorded as two changes 2 ms apart, and "undo that" put back only the newer one, so programs stayed
# dark. Changes of the same request and kind, each recorded within this many seconds of the next, count as made together.
TOGETHER_SECONDS = 5


def together(pending):
	"""The newest change and those made together with it, newest first: the same request (said, not empty), the same
	kind, each recorded within TOGETHER_SECONDS of the one after it. pending: the changes that stand, newest first."""
	if not pending:
		return []
	first = pending[0]
	group = [first]
	if not str(first.get("request") or "").strip():
		return group
	for change in pending[1:]:
		if change.get("request") != first.get("request") or kindOf(change) != kindOf(first):
			break
		if abs(float(group[-1].get("time") or 0) - float(change.get("time") or 0)) > TOGETHER_SECONDS:
			break
		group.append(change)
	return group


def meant(what):
	"""The words of a request that say which setting is meant, without the words that only ask for an undo."""
	return words(what) - _UNDO_WORDS


def choose(what, pending, describe):
	"""Which recorded change a request to undo is about.
	describe(change) gives the words a setting is known by. Returns (change, None), or (None, reason) where
	reason is "nothing" (nothing was changed) or "other" (the request names something that was not changed)."""
	if not pending:
		return None, "nothing"
	named = meant(what)
	if not named:
		return pending[0], None  # "undo that": the newest change
	for change in pending:
		if named & describe(change):
			return change, None
	return None, "other"
