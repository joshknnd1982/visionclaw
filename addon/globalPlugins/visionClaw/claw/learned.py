# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - where what it learned by itself is kept (docs/skillschain.md, Part 11): the folder "learned" of the
# data folder, so a portable copy carries it. Everything here is a file the user can open, change and delete:
#
#   prompts.md      learned instructions for answers: a third layer of what the models are told, after VisionClaw's
#                   own wording and before the user's own instructions, which always win (PromptLines);
#   learned.json    the list of everything written by itself: what, where, from which requests, how the requests it
#                   was given to went (Journal); INBOX.md is made from it, for reading;
#   observed.json   what was seen so far and is not yet enough to write down: how often and on which days (Observations);
#   never.md        where and what is never learned (claw/learnrules.Never);
#   spellings.md    words the user types or says their own way, each read as the words a model chose for them more
#                   than once in requests that went well (Spellings; claw/spelling.py, claw/understand.py);
#   aside/          a memory from what the user does that was set aside, never silently deleted.
#
# Learned skills are in skills/learned and learned chains in chains/learned, beside the user's own; a memory from
# what the user does is a memory like any other, marked as observed; a line about this computer is a line of the
# scratchpad "this computer". Plain code writes all of it. No NVDA dependencies.

import json
import os
import re
import threading
import time

from . import debuglog, learnrules, scrub
from . import safewrite

FOLDER = "learned"
PROMPTS_FILE = "prompts.md"
SPELLINGS_FILE = "spellings.md"
JOURNAL_FILE = "learned.json"
OBSERVED_FILE = "observed.json"
INBOX_FILE = "INBOX.md"
ASIDE_FOLDER = "aside"
# The kinds of thing, as the user hears them.
MEMORY, OBSERVED, PROMPT, SKILL, CHAIN, COMPUTER, PAD, LESSON = (
	"memory", "observed memory", "prompt line", "skill", "chain", "this computer", "scratchpad line", "lesson")
SPELLING = "spelling"
KINDS = (MEMORY, OBSERVED, PROMPT, SKILL, CHAIN, COMPUTER, PAD, LESSON, SPELLING)
# What the user is told about in a sentence; the rest is written silently and stands in the inbox.
TOLD = (MEMORY, OBSERVED, PROMPT, SKILL, CHAIN, SPELLING)
KIND_SAID = {
	MEMORY: "a memory, from what you said", OBSERVED: "a memory, from what you did", PROMPT: "an instruction for answers",
	SKILL: "a skill", CHAIN: "a chain of steps", COMPUTER: "a line about this computer", PAD: "a line on a scratchpad",
	LESSON: "a lesson about a form", SPELLING: "a word you type or say your own way"}
# The scratchpad that holds facts about this computer.
COMPUTER_PAD = "this computer"
# A learned skill or chain plans the steps of a request, so a step that goes wrong the same way twice in a row with it
# (errors.sort's category, the first of the request) sets it aside at once, whatever its trust (docs/PLAN-small-steps.md,
# S5). Not an instruction for answers or a memory, which plan no step; not where plain code could not tell what went wrong.
SAME_WRONG = (SKILL, CHAIN)
NOT_TELLING = ("unknown", "")
# Why an item was set aside, as kept on it ("asideWhy").
DOUBTFUL_WHY, SAME_WHY = "doubtful", "same"
MAX_ITEMS = 400
MAX_REQUESTS = 6


def day(when):
	"""The day of a time, as a number that is the same all day."""
	return time.strftime("%Y-%m-%d", time.localtime(when))


def evidenceText(count, days):
	"""What something was learned from, in a few words: "from 3 requests on 2 days"."""
	count, days = int(count or 0), int(days or 0)
	if count <= 0:
		return ""
	said = f"from {count} request{'' if count == 1 else 's'}"
	return said + (f" on {days} day{'' if days == 1 else 's'}" if days else "")


def _atomic(path, text):
	os.makedirs(os.path.dirname(path), exist_ok=True)
	safewrite.writeText(path, text, encoding="utf-8", newline="\n")


# --- Learned instructions for answers ---

class Line:
	"""One learned instruction. part: the part of the prompts it goes with (claw/prompts.py). key: what it is about,
	by which it is told apart and forgotten. good and bad: how the requests it was given to went."""

	__slots__ = ("part", "text", "key", "evidence", "good", "bad", "aside")

	def __init__(self, part, text, key="", evidence="", good=0, bad=0, aside=False):
		self.part, self.text, self.key, self.evidence = part, " ".join(str(text).split()), key, evidence
		self.good, self.bad, self.aside = int(good), int(bad), bool(aside)

	def trust(self):
		return learnrules.trust(self.good, self.bad)

	def markdown(self):
		meta = [self.key] if self.key else []
		if self.evidence:
			meta.append(self.evidence)
		if self.good or self.bad:
			used = self.good + self.bad
			meta.append(f"used {used} time{'' if used == 1 else 's'}, {self.good} went well")
		return f"- {'[' + self.part + '] ' if self.aside else ''}{self.text}" + (f" ({'; '.join(meta)})" if meta else "")


_LINE = re.compile(r"^\s*[-*]\s+(?:\[(?P<part>[A-Za-z]+)\]\s+)?(?P<text>.*?)\s*(?:\((?P<meta>[^()]*)\))?\s*$")
_USED = re.compile(r"^used (\d+) times?, (\d+) went well$")
ASIDE_HEAD = "Set aside"
_PROMPTS_INTRO = (
	"# What VisionClaw learned about how you want answers\n\n"
	"This file is yours. Each line under a heading is one instruction VisionClaw gives its models with an answer, after\n"
	"its own wording and before your own instructions, which always win. It wrote each line by itself, from what you\n"
	"asked for more than once. Delete a line and it is gone; change a line and your wording is used. Lines under\n"
	"\"Set aside\" are not used: the requests they were given to went badly. Move a line back under its heading to\n"
	"use it again. In words: what did you learn; undo that; forget what you learned about, and a word of the line.\n")


_SPELLINGS_HEAD = (
	"# Words VisionClaw learned to read your way\n\n"
	"This file is yours. VisionClaw wrote each line below by itself: the word on the left, as you type or say it, is\n"
	"read as the words after \"means\". It wrote one only after a model had read that word so for you more than once,\n"
	"in requests that went well. Change a line and your wording is used; delete a line and it is gone. Lines under\n"
	"\"Set aside\" are not used: the requests they were used in went badly. Move a line back up to use it again. Your\n"
	"own words, which you teach by saying \"when I say ..., I mean ...\", are kept apart and always come first.\n\n")
_SPELLING_LINE = re.compile(r'^\s*[-*]\s+"([^"]+)"\s+means?\s+"([^"]*)"\s*$')


class Spellings:
	"""The spellings VisionClaw learned of the user's own, in spellings.md: (said, meant) each, those in use and those
	set aside. Read again from the file every time, because the user may change it; small."""

	def __init__(self, folder):
		self.folder = folder
		self._lock = threading.RLock()

	@property
	def path(self):
		return os.path.join(self.folder, SPELLINGS_FILE)

	def _read(self):
		try:
			with open(self.path, encoding="utf-8", errors="replace") as f:
				text = f.read().replace("\r\n", "\n")
		except OSError:
			return [], []
		used, aside, inAside = [], [], False
		for raw in text.split("\n"):
			head = re.match(r"^\s*##\s+(.+?)\s*$", raw)
			if head:
				inAside = head.group(1).strip().lower() == ASIDE_HEAD.lower()
				continue
			found = _SPELLING_LINE.match(raw)
			if found:
				(aside if inAside else used).append((found.group(1).strip(), found.group(2).strip()))
		return used, aside

	def lines(self):
		"""The spellings in use, as (said, meant)."""
		with self._lock:
			return self._read()[0]

	def activeText(self):
		"""The spellings in use, as lines a grammar reads (claw/understand.parse)."""
		return "".join(f'- "{said}" means "{meant}"\n' for said, meant in self.lines())

	def find(self, said):
		wanted = str(said or "").strip().lower()
		with self._lock:
			used, aside = self._read()
		return next(((s, m) for s, m in used + aside if s.lower() == wanted), None)

	def _write(self, used, aside):
		text = _SPELLINGS_HEAD + "".join(f'- "{s}" means "{m}"\n' for s, m in used)
		if aside:
			text += f"\n## {ASIDE_HEAD}\n\n" + "".join(f'- "{s}" means "{m}"\n' for s, m in aside)
		os.makedirs(self.folder, exist_ok=True)
		_atomic(self.path, text)

	def add(self, said, meant):
		said, meant = " ".join(str(said).replace('"', "'").split()), " ".join(str(meant).replace('"', "'").split())
		with self._lock:
			used, aside = self._read()
			used = [(s, m) for s, m in used if s.lower() != said.lower()] + [(said, meant)]
			aside = [(s, m) for s, m in aside if s.lower() != said.lower()]
			self._write(used, aside)

	def remove(self, said):
		"""Take a spelling away, in use or set aside. Returns whether one was there."""
		wanted = str(said or "").strip().lower()
		with self._lock:
			used, aside = self._read()
			keptUsed = [(s, m) for s, m in used if s.lower() != wanted]
			keptAside = [(s, m) for s, m in aside if s.lower() != wanted]
			if len(keptUsed) == len(used) and len(keptAside) == len(aside):
				return False
			self._write(keptUsed, keptAside)
			return True

	def setAside(self, said):
		wanted = str(said or "").strip().lower()
		with self._lock:
			used, aside = self._read()
			moved = [(s, m) for s, m in used if s.lower() == wanted]
			if moved:
				self._write([(s, m) for s, m in used if s.lower() != wanted], aside + moved)
			return bool(moved)


class PromptLines:
	"""The learned instructions, in prompts.md. Read again whenever the file changed, because the user may change it."""

	def __init__(self, folder):
		self.folder = folder
		self._lock = threading.RLock()
		self._seen = None

	@property
	def path(self):
		return os.path.join(self.folder, PROMPTS_FILE)

	def all(self):
		"""Every line, those set aside too, in the order of the file."""
		try:
			stamp = os.path.getmtime(self.path)
		except OSError:
			return []
		with self._lock:
			if self._seen and self._seen[0] == stamp:
				return [self._copy(line) for line in self._seen[1]]
			found, part, aside = [], None, False
			try:
				with open(self.path, encoding="utf-8", errors="replace") as f:
					text = f.read().replace("\r\n", "\n")
			except OSError as e:
				debuglog.error("learning", "The learned instructions could not be read", e)
				return []
			for raw in text.split("\n"):
				head = re.match(r"^\s*##\s+(.+?)\s*$", raw)
				if head:
					aside = head.group(1).strip().lower() == ASIDE_HEAD.lower()
					part = None if aside else head.group(1).strip()
					continue
				hit = _LINE.match(raw)
				if not hit or not hit.group("text") or (part is None and not aside):
					continue
				line = Line(hit.group("part") or part or "speaking", hit.group("text"), aside=aside)
				for piece in (hit.group("meta") or "").split(";"):
					piece = piece.strip()
					used = _USED.match(piece)
					if used:
						line.good = int(used.group(2))
						line.bad = max(0, int(used.group(1)) - line.good)
					elif piece.startswith("from "):
						line.evidence = piece
					elif piece and not line.key and re.match(r"^[a-z][a-z0-9-]{0,30}$", piece):
						line.key = piece
				found.append(line)
			self._seen = (stamp, found)
			return [self._copy(line) for line in found]

	@staticmethod
	def _copy(line):
		return Line(line.part, line.text, line.key, line.evidence, line.good, line.bad, line.aside)

	def _write(self, lines):
		parts = []
		for line in lines:
			if not line.aside and line.part not in parts:
				parts.append(line.part)
		out = [_PROMPTS_INTRO]
		for part in parts:
			out += [f"## {part}", ""] + [line.markdown() for line in lines if not line.aside and line.part == part] + [""]
		aside = [line for line in lines if line.aside]
		if aside:
			out += [f"## {ASIDE_HEAD}", ""] + [line.markdown() for line in aside] + [""]
		_atomic(self.path, "\n".join(out).rstrip() + "\n")
		with self._lock:
			self._seen = None

	def active(self, part=None):
		return [line for line in self.all() if not line.aside and (part is None or line.part == part)]

	def find(self, key="", text=""):
		low = " ".join(str(text or "").lower().split())
		for line in self.all():
			if (key and line.key == key) or (low and line.text.lower() == low):
				return line
		return None

	def add(self, part, text, key="", evidence=""):
		"""Keep a line. One about the same thing (the same key, or the same words) is replaced. Returns the Line."""
		with self._lock:
			lines = [line for line in self.all()
				if not ((key and line.key == key) or line.text.lower() == " ".join(str(text).lower().split()))]
			line = Line(part, text, key, evidence)
			lines.append(line)
			self._write(lines)
			return line

	def remove(self, key="", text=""):
		"""Take a line away. Returns the Line that was there, or None."""
		with self._lock:
			found = self.find(key, text)
			if found is None:
				return None
			self._write([line for line in self.all()
				if not (line.text == found.text and line.part == found.part and line.aside == found.aside)])
			return found

	def judge(self, texts, good):
		"""Count how a request went on the lines it was given, each once; a line that became doubtful is moved under
		"Set aside", never deleted. Returns the lines set aside now."""
		wanted = {" ".join(str(text).lower().split()) for text in texts or ()}
		if not wanted:
			return []
		with self._lock:
			lines, aside, changed = self.all(), [], False
			for line in lines:
				if line.aside or line.text.lower() not in wanted:
					continue
				changed = True
				if good:
					line.good += 1
				else:
					line.bad += 1
					if learnrules.doubtful(line.good, line.bad):
						line.aside = True
						aside.append(line)
			if changed:
				self._write(lines)
			return aside

	def trim(self, limit=learnrules.PROMPT_LINES):
		"""Where a part has more lines than it may hold, the least trusted go first, and among equals the oldest.
		Returns the lines taken away."""
		with self._lock:
			lines, gone = self.all(), []
			for part in {line.part for line in lines if not line.aside}:
				mine = [line for line in lines if not line.aside and line.part == part]
				over = len(mine) - limit
				if over > 0:
					ranked = sorted(enumerate(mine), key=lambda item: (item[1].trust(), item[0]))
					gone += [line for _index, line in ranked[:over]]
			if gone:
				dropped = {(line.part, line.text) for line in gone}
				self._write([line for line in lines if line.aside or (line.part, line.text) not in dropped])
			return gone


# What a learned line is about, and the words of the user's own instructions that say the opposite: such a line is
# not used, because the user's own instructions always win.
OPPOSITE = {
	"short": re.compile(r"\b(long|longer|detail|details|detailed|thorough|thoroughly|every step|step by step|in depth|at length)\b", re.IGNORECASE),
	"detail": re.compile(r"\b(short|shorter|brief|briefly|concise|few words|one sentence|to the point)\b", re.IGNORECASE),
	"keysfirst": re.compile(r"\b(key|keys|shortcut|shortcuts)\b.{0,30}\b(last|at the end|after)\b", re.IGNORECASE),
	"numberfirst": re.compile(r"\b(number|numbers|figure)\b.{0,30}\b(last|at the end|after)\b", re.IGNORECASE),
	"nospell": re.compile(r"\bspell\b.{0,20}\b(keys?|out)\b", re.IGNORECASE),
}


def contradicted(line, own):
	"""Whether the user's own instructions say the opposite of a learned line, by its key: plain words, no model. A
	line without a key in the table is not held against the user's words; it is still below them in the prompt."""
	own = str(own or "")
	if not own.strip():
		return False
	pattern = OPPOSITE.get(line.key)
	if pattern is not None and pattern.search(own):
		# "Never give long answers" does not ask for long answers.
		return not re.search(r"\b(no|not|never|don'?t|avoid|without)\b[^.;]{0,25}" + pattern.pattern, own, re.IGNORECASE)
	return False


# --- What was seen and is not yet enough ---

class Observations:
	"""How often, and on which days, the same thing was seen, until it is enough to write down. For each key: count,
	the days, the user's own words of the requests (a few, whole), how often it went well and badly, and whether it
	was written. A file the user can open and delete."""

	def __init__(self, folder):
		self.folder = folder
		self._lock = threading.Lock()
		self._data = None

	@property
	def path(self):
		return os.path.join(self.folder, OBSERVED_FILE)

	def _load(self):
		if self._data is None:
			try:
				with open(self.path, encoding="utf-8") as f:
					found = json.load(f)
				self._data = found if isinstance(found, dict) else {}
			except (OSError, ValueError):
				self._data = {}
		return self._data

	def _save(self):
		try:
			_atomic(self.path, json.dumps(self._data, indent=1))
		except OSError as e:
			debuglog.error("learning", "What was seen could not be kept", e)

	def note(self, key, when, request="", good=None):
		"""Count one more sighting. good: True or False where how the request went counts, None where it does not.
		Returns the entry."""
		with self._lock:
			data = self._load()
			entry = data.setdefault(key, {"count": 0, "days": [], "requests": [], "good": 0, "bad": 0, "written": False})
			entry["count"] += 1
			today = day(when)
			if today not in entry["days"]:
				entry["days"].append(today)
			said = scrub.clean(" ".join(str(request or "").split()))
			if said and said not in entry["requests"]:
				entry["requests"] = (entry["requests"] + [said])[-MAX_REQUESTS:]
			if good is True:
				entry["good"] += 1
			elif good is False:
				entry["bad"] += 1
			entry["last"] = when
			self._save()
			return dict(entry)

	def get(self, key):
		with self._lock:
			found = self._load().get(key)
			return dict(found) if found else None

	def less(self, key):
		"""One sighting less, where something that says the opposite was seen; never below nothing."""
		with self._lock:
			entry = self._load().get(key)
			if entry is not None and entry["count"] > 0:
				entry["count"] -= 1
				self._save()

	def mark(self, key, written=True):
		with self._lock:
			entry = self._load().get(key)
			if entry is not None:
				entry["written"] = bool(written)
				self._save()

	def drop(self, key):
		with self._lock:
			if self._load().pop(key, None) is not None:
				self._save()

	def group(self, prefix):
		"""Every entry whose key begins so, as {key: entry}."""
		with self._lock:
			return {key: dict(entry) for key, entry in self._load().items() if key.startswith(prefix)}

	def count(self):
		with self._lock:
			return len(self._load())

	def clear(self):
		with self._lock:
			self._data = {}
			self._save()


# --- The list of everything written by itself ---

class Journal:
	"""Everything VisionClaw wrote down by itself, the newest last: for the inbox, for undoing, and for counting how
	the requests a learned thing was given to went. Each item: id, kind, text, where it was written (store, ident),
	its key, what it was learned from (evidence, requests), the program, when, good and bad, aside, silent."""

	def __init__(self, folder, clock=time.time):
		self.folder, self.clock = folder, clock
		self._lock = threading.RLock()
		self._items = None

	@property
	def path(self):
		return os.path.join(self.folder, JOURNAL_FILE)

	def _load(self):
		if self._items is None:
			try:
				with open(self.path, encoding="utf-8") as f:
					found = json.load(f)
				self._items = [item for item in found if isinstance(item, dict) and item.get("id")]
			except (OSError, ValueError, TypeError):
				self._items = []
		return self._items

	def _save(self):
		try:
			_atomic(self.path, json.dumps(self._items, indent=1))
		except OSError as e:
			debuglog.error("learning", "The list of what was learned could not be kept", e)

	def add(self, kind, text, store="", ident="", key="", evidence="", requests=(), program="", silent=False):
		with self._lock:
			items = self._load()
			number = 1 + max((int(item["id"][1:]) for item in items if str(item["id"])[1:].isdigit()), default=0)
			item = {
				"id": f"L{number}", "kind": kind, "text": scrub.clean(" ".join(str(text or "").split())), "store": store,
				"ident": ident, "key": key, "evidence": evidence,
				"requests": [scrub.clean(" ".join(str(said).split())) for said in list(requests or ())[-MAX_REQUESTS:]],
				"program": program, "made": self.clock(), "good": 0, "bad": 0, "aside": False, "silent": bool(silent)}
			items.append(item)
			if len(items) > MAX_ITEMS:
				# What was written silently goes from the list first; the thing itself stays where it was written.
				over = len(items) - MAX_ITEMS
				quiet = [old for old in items if old.get("silent")][:over]
				for old in quiet:
					items.remove(old)
				del items[:max(0, len(items) - MAX_ITEMS)]
			self._save()
			return dict(item)

	def all(self):
		"""Every item, the newest first."""
		with self._lock:
			return [dict(item) for item in reversed(self._load())]

	def get(self, ident):
		with self._lock:
			return next((dict(item) for item in self._load() if item["id"] == ident), None)

	def find(self, kind=None, key=None, store=None, ident=None):
		"""The newest item that fits, or None."""
		for item in self.all():
			if ((kind is None or item["kind"] == kind) and (key is None or item.get("key") == key)
					and (store is None or item.get("store") == store) and (ident is None or item.get("ident") == ident)):
				return item
		return None

	def remove(self, ident):
		with self._lock:
			items = self._load()
			found = next((item for item in items if item["id"] == ident), None)
			if found is None:
				return None
			items.remove(found)
			self._save()
			return dict(found)

	def update(self, ident, **fields):
		with self._lock:
			for item in self._load():
				if item["id"] == ident:
					item.update(fields)
					self._save()
					return dict(item)
		return None

	def judge(self, idents, good, category=""):
		"""Count how a request went on the items it was given, each once. Returns those that were set aside now: doubtful
		by their trust, or a skill or chain with which the same thing went wrong twice in a row (category: what went
		wrong in the request, errors.sort's category, or "")."""
		wanted, doubtful = set(idents or ()), []
		if not wanted:
			return doubtful
		with self._lock:
			changed = False
			for item in self._load():
				if item["id"] not in wanted or item.get("aside"):
					continue
				changed = True
				if good:
					item["good"] = int(item.get("good", 0)) + 1
					# A request that went well between two failures: they are no longer the same thing again.
					item.pop("wrong", None)
				else:
					item["bad"] = int(item.get("bad", 0)) + 1
					telling = category not in NOT_TELLING
					same = telling and item["kind"] in SAME_WRONG and item.get("wrong") == category
					if telling:
						item["wrong"] = category
					else:
						item.pop("wrong", None)
					if learnrules.doubtful(item["good"], item["bad"]) or same:
						item["aside"] = True
						item["asideWhy"] = DOUBTFUL_WHY if learnrules.doubtful(item["good"], item["bad"]) else SAME_WHY
						doubtful.append(dict(item))
			if changed:
				self._save()
		return doubtful

	def told(self, when, kinds=TOLD):
		"""How many things of these kinds were written on the day of a time."""
		today = day(when)
		with self._lock:
			return sum(1 for item in self._load() if item["kind"] in kinds and not item.get("silent")
				and day(item.get("made", 0)) == today)

	def clear(self):
		with self._lock:
			self._items = []
			self._save()


# --- The inbox ---

def undoWords(item):
	"""The words that undo one learned thing."""
	kind = item["kind"]
	if kind in (SKILL, CHAIN):
		return f"delete the learned {kind} {item.get('ident') or ''}".strip()
	about = " ".join(str(item.get("text") or "").split()[:4]).strip(" .,:;")
	return f"forget what you learned about {about}" if about else "undo that"


def itemText(item, short=False):
	"""One learned thing as the user hears it: what kind, what it says, what it is from, how it went."""
	said = f"{KIND_SAID.get(item['kind'], item['kind']).capitalize()}: {item['text']}"
	if short:
		return said
	more = []
	if item.get("evidence"):
		more.append(item["evidence"])
	if item.get("program"):
		more.append(f"in {item['program']}")
	used = int(item.get("good", 0)) + int(item.get("bad", 0))
	if used:
		more.append(f"given to {used} request{'' if used == 1 else 's'}, {int(item.get('good', 0))} went well")
	if item.get("aside"):
		more.append("set aside, not used")
	return said + (f" ({'; '.join(more)})" if more else "")


def inboxText(items, never=""):
	"""INBOX.md: everything VisionClaw wrote by itself, the newest first, each with what it is, what it is from and
	the words that undo it. Made from the list, so it never says something the list does not."""
	lines = [
		"# What VisionClaw learned by itself", "",
		"The newest first. Each thing is in a file of its own that you can open, change and delete; this page is made",
		"from them and written again whenever something is learned. To hear it, say: what did you learn. To take the",
		"last thing away, say: undo that. To stop all of it, say: stop learning by yourself.", ""]
	if not items:
		lines.append("Nothing yet.")
	for item in items:
		when = time.strftime("%Y-%m-%d %H:%M", time.localtime(item.get("made", 0)))
		lines.append(f"- {when}. {itemText(item)}")
		requests = [said for said in item.get("requests") or () if said]
		if requests:
			lines.append("  From your words: " + "; ".join(f"\"{said}\"" for said in requests))
		lines.append(f"  To undo: {undoWords(item)}.")
	if never:
		lines += ["", never]
	return "\n".join(lines).rstrip() + "\n"
