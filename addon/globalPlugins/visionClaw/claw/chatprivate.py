# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a private chat, as plain logic (Group 8b, idea 19 of docs/PLAN-chatbot.md): one switch, so that saving is never
# offered at close and nothing VisionClaw wrote down about the chat stays on this computer.
#
# What a chat leaves on the disk was read in the code on 2026-12-21, store by store. A chat's log (none), its work sheet (in
# memory) and its temporary files (deleted when their work ends, and at start-up) were so already, and nothing of a chat is
# learned. What is left is held back here, while the chat's threads are inside debuglog.quiet(private=True):
# - the list of changes (claw/changes.py): a private chat's entries are in memory only, never in its file, so "undo that" works
#   while the chat lasts;
# - the copies of files as they were, for "undo that" (claw/documents/edit.py, claw/pskeep.py): their folders carry a mark
#   (pskeep.PRIVATE) and are deleted when the chat ends, or when NVDA starts again after it closed in the middle;
# - the history of PowerShell scripts (claw/pskeep.py): not written;
# - the reader's place in a book (claw/bookplaces.py): kept in memory only;
# - the task scratchpad's list of what was done, and layouts of windows: not written.
# What the user asks for in words stays, because it is theirs: a file saved, a document edited, a setting changed, something to
# be remembered. What other programs keep (the browser's history, Windows' list of recent files, NVDA's own log) is not
# VisionClaw's: the switch says so, and a search VisionClaw would make by itself is asked about first.
# No NVDA imports.

import os
import re
import threading
import time

from . import pskeep, scrub

ON, NEW, OFF, ASK = "on", "new", "off", "ask"

# --- What the words ask ---

_CHAT = r"(?:(?:this|the|our|my)\s+(?:whole\s+|entire\s+)?(?:chat|conversation))"
_NAME = r"private\s+(?:chat|conversation|mode)"
_LEAD = (r"^(?:(?:please|ok(?:ay)?|now|so|and|hey|alright)[,\s]+)*(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?|"
	r"(?:i(?:'d|\s+would)\s+like|i\s+want)\s+(?:you\s+)?(?:to\s+)?)?(?:please\s+)?")
_TAIL = r"(?:[,\s]+(?:please|now|from\s+now\s+on|thanks|thank\s+you))*\W*$"
_AGAIN = r"(?:\s+(?:again|after\s+all))?"


def _whole(pattern):
	return re.compile(_LEAD + f"(?:{pattern})" + _TAIL, re.IGNORECASE)


_NEW_WORDS = _whole(rf"(?:(?:start|begin|open|make)\s+)?(?:a\s+)?new\s+{_NAME}|(?:start|begin|open)\s+a\s+{_NAME}")
_ON_WORDS = _whole("|".join((
	rf"(?:make|keep)\s+{_CHAT}\s+(?:a\s+)?private(?:\s+(?:chat|one))?", rf"(?:make|turn)\s+(?:this|it)\s+(?:into\s+)?(?:a\s+)?private(?:\s+(?:chat|conversation))?",
	rf"(?:turn|switch)\s+on\s+(?:the\s+)?{_NAME}", rf"(?:turn|switch)\s+(?:the\s+)?{_NAME}\s+on", rf"(?:switch|change|go)\s+(?:in)?to\s+(?:a\s+)?{_NAME}",
	rf"put\s+{_CHAT}\s+(?:in|into)\s+private(?:\s+mode)?", rf"{_NAME}(?:\s+on)?", r"go\s+private",
	rf"{_CHAT}\s+(?:should|must|is\s+to)\s+be\s+(?:a\s+)?private(?:\s+(?:chat|one))?", rf"{_CHAT}\s+to\s+be\s+(?:a\s+)?private(?:\s+(?:chat|one))?",
	rf"(?:don'?t|do\s+not|never)\s+(?:save|keep|store|record)\s+(?:(?:anything|any|any\s+part)\s+(?:of|from|about)\s+)?{_CHAT}",
	rf"(?:keep|save|store)\s+nothing\s+(?:of|from|about)\s+{_CHAT}",
	rf"nothing\s+(?:of|from|about|in)\s+{_CHAT}\s+(?:should|must|may|is\s+to)\s+be\s+(?:kept|saved|stored)",
	rf"forget\s+{_CHAT}\s+(?:when|once|after|as\s+soon\s+as)\s+(?:i\s+close\s+(?:it|the\s+window)|it(?:'s|\s+is)\s+(?:closed|over|done))")))
_OFF_WORDS = _whole("|".join((
	rf"(?:turn|switch)\s+off\s+(?:the\s+)?{_NAME}", rf"(?:turn|switch)\s+(?:the\s+)?{_NAME}\s+off", rf"{_NAME}\s+off",
	rf"(?:leave|exit|end|stop)\s+(?:the\s+)?private\s+mode", r"stop\s+being\s+private",
	rf"(?:make|turn)\s+(?:{_CHAT}|this|it)\s+(?:into\s+)?(?:an?\s+)?(?:ordinary|normal|usual|regular)(?:\s+(?:chat|conversation|one))?{_AGAIN}",
	rf"(?:{_CHAT}|this|it)\s+(?:need\s+not|needn'?t|does\s+not\s+need\s+to|doesn'?t\s+need\s+to|does\s+not\s+have\s+to|doesn'?t\s+have\s+to)\s+be\s+private(?:\s+any\s*more|\s+now)?",
	rf"you\s+(?:can|may)\s+(?:keep|save)\s+{_CHAT}\s+after\s+all")))
_ASK_WORDS = _whole("|".join((
	rf"is\s+(?:{_CHAT}|this|it)\s+(?:a\s+)?private(?:\s+(?:chat|conversation|one))?(?:\s+now)?", rf"am\s+i\s+in\s+(?:a\s+)?{_NAME}", rf"is\s+{_NAME}\s+(?:on|off)",
	rf"what(?:'s|\s+is|\s+are)\s+(?:a\s+)?private\s+(?:chat|conversation|mode)s?", rf"what\s+does\s+(?:the\s+)?(?:a\s+)?{_NAME}\s+do",
	rf"how\s+does\s+(?:the\s+)?(?:a\s+)?{_NAME}\s+work",
	rf"what\s+(?:do\s+you|does\s+visionclaw)\s+(?:keep|save|store|remember)\s+(?:of|from|about)\s+{_CHAT}",
	rf"what\s+is\s+(?:kept|saved|stored)\s+(?:of|from|about)\s+{_CHAT}",
	rf"(?:is|are\s+you)\s+(?:{_CHAT}\s+(?:being\s+)?(?:saved|kept|stored|recorded)|(?:saving|keeping|storing|recording)\s+{_CHAT})")))
_JUST = re.compile(r"^(?:is|are)\s+(?:it|this)\s+private\W*$", re.IGNORECASE)


def wish(message):
	"""What the user's own message asks of a private chat: ON, NEW, OFF, ASK, or None. The whole message must ask for exactly
	that. "Is this private?" alone is ASK too: in the chat, it is the chat that is meant."""
	text = " ".join(str(message or "").replace("\u2019", "'").split())
	if not text or "\n" in str(message or "").strip():
		return None
	if _JUST.match(text) or _ASK_WORDS.match(text):
		return ASK
	if text.endswith("?") and not re.match(r"^(?:please\s+)?(?:can|could|would|will)\s+you\b", text, re.IGNORECASE):
		return None
	if _NEW_WORDS.match(text):
		return NEW
	if _OFF_WORDS.match(text):
		return OFF
	if _ON_WORDS.match(text):
		return ON
	return None


# --- What the stores hold back ---

class Stores:
	"""The stores of VisionClaw's data folder that a chat may leave something in. Never raises: a private chat goes on where
	one of them cannot be reached, and what is marked is deleted at the next start."""

	def __init__(self, dataDir, changes=None):
		from .documents import edit
		self.changes = changes
		self.keeps = [pskeep.Keep(os.path.join(dataDir, pskeep.FOLDER)), edit.Backups(os.path.join(dataDir, edit.BACKUP_FOLDER)).keep_]

	def hold(self, since, until=None):
		"""The chat that began at `since` is private from now on: what it wrote down before (up to `until`, where that is said)
		is held in memory or marked."""
		held = self.changes.hold(since, until) if self.changes is not None else []
		powershell, documents = self.keeps
		powershell.holdRuns(since, until)
		for entry in held:
			for value in _paths(entry):
				documents.markPrivate(value)
				powershell.markPrivate(value)
		return len(held)

	def release(self):
		"""The chat is an ordinary one again: what was held back is kept as for any chat."""
		if self.changes is not None:
			self.changes.release()
		for keep in self.keeps:
			keep.releasePrivate()

	def forget(self):
		"""The private chat ended: what was held back goes. Returns how many changes still stood, which stay as they are on
		the computer and can no longer be put back with "undo that"."""
		stood = self.changes.forgetPrivate() if self.changes is not None else 0
		for keep in self.keeps:
			keep.forgetPrivate()
		return stood


def _paths(value):
	"""Every text in an entry of the list of changes, for finding the copies it names."""
	if isinstance(value, dict):
		return [one for part in value.values() for one in _paths(part)]
	if isinstance(value, (list, tuple)):
		return [one for part in value for one in _paths(part)]
	return [value] if isinstance(value, str) and os.path.isabs(value) else []


def clean(dataDir):
	"""When NVDA starts: what a private chat left because NVDA closed in the middle of it is deleted. How many folders went."""
	try:
		return sum(keep.forgetPrivate() for keep in Stores(dataDir).keeps)
	except Exception:
		return 0


def forgetAfter(stores, thread, since, wait=600, more=None):
	"""Forget now, and once more when the chat's last thread has ended, where it is still at work (it was only just stopped):
	then also what it wrote down since the chat began where it was begun before the chat was made private. more(): what else is
	forgotten, both times. Returns what Stores.forget said now."""
	def forget():
		if more is not None:
			more()
		return stores.forget()

	stood = forget()
	if thread is not None and thread.is_alive() and thread is not threading.current_thread():
		def later():
			thread.join(wait)
			stores.hold(since, time.time())
			forget()
		threading.Thread(target=later, name="visionClaw-chat-forget", daemon=True).start()
	return stood


def isOurs(entry, since, until=None):
	"""Whether an entry of the list of changes was made by a chat, from `since` on, and not after `until`."""
	when = float(entry.get("time") or 0)
	return entry.get("request") == scrub.CHAT_REQUEST and when >= since and (until is None or when <= until)


def now():
	return time.time()


# --- What is said ---

WHAT = (
	"Nothing of a private chat is kept: VisionClaw does not offer to save it, and when it ends, the list of what it changed, the "
	"copies for \"undo that\" and your place in a book go with it. What you ask for stays: a file you save, a document you "
	"edit, a setting or a project you change, something you ask VisionClaw to remember. Your browser, Windows and other programs keep their "
	"own records, such as the browser's history after a search.")
ON_TEXT = "This is a private chat now. " + WHAT
ALREADY_ON = "This is a private chat already. " + WHAT
SAVED_BEFORE = "The file this chat was saved in before stays, as it was. The list of saved chats, Control+L, can delete it."
OFF_TEXT = "This is an ordinary chat again. VisionClaw asks whether to save it when you close it."
ALREADY_OFF = "This is an ordinary chat: VisionClaw asks whether to save it when you close it."
NOT_PRIVATE = ALREADY_OFF + " To make it private, say \"make this a private chat\", or press Alt+I. " + WHAT
NEW_TEXT = "New private chat."
GONE_NEW = "The private chat is gone. New private chat."
OPENED = "This is a private chat: what you add to it is not kept, and its file stays as it is."
CLOSED = "The private chat is closed, and nothing of it was kept."
STAYS_ONE = "What it changed on your computer stays, and \"undo that\" can no longer put it back."
KEEP_QUESTION = (
	"This is a private chat, and nothing of it is kept. Save it all the same? Its file then stays in VisionClaw's chats folder "
	"until you delete it.")
NOT_KEPT = "Not saved. This is a private chat."
UNTIL = "this private chat ends"
STAYS = "This stays on your computer when the private chat ends; \"undo that\" can put it back until then."
SEARCH = "Search"
NO_SEARCH = "Do not search"


def onText(saved=False, already=False):
	return (ALREADY_ON if already else ON_TEXT) + (f" {SAVED_BEFORE}" if saved else "")


def goneText(stood):
	return GONE_NEW + (f" {STAYS_ONE}" if stood else "")


def closedText(stood):
	return CLOSED + (f" {STAYS_ONE}" if stood else "")


def searchQuestion(query, engine):
	"""Asked before a search VisionClaw would make by itself in a private chat."""
	return (f"This is a private chat. To answer, VisionClaw would search the web in your browser for: {query}. {engine} gets these "
		"words, and your browser keeps the pages in its history. Search?")


HISTORY_NOTE = " Your browser keeps these pages in its history."
