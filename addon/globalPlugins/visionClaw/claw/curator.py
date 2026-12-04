# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the curator: what VisionClaw learns by itself (docs/skillschain.md, Part 11). The owner said on
# 2026-11-20: "visionclaw must be able to write and recall memories, prompts, skills, scratchpad info automatically
# with minimal user intervention when and where appropriate."
#
# Two halves. The first is the evidence of a request: what it was, what was done for it, how that went, what the user
# was asked and chose, where the user was, and with which model; written down by plain code from the task and its
# steps, kept in memory for the last RECENT requests, and never written to the disk as it is.
# The second is the curator, which reads that evidence when a request ends: detectors of plain code find what may be
# worth keeping, the gate (claw/learnrules.py) says whether and where it may be, and plain code writes it into the
# place of its kind (claw/learned.py): a memory from what the user did, by a fixed sentence; an instruction for
# answers; a line about this computer; a skill or a chain from a request that went well more than once. The user is
# told in one sentence, once, and everything written is in the list of changes, so that "undo that" takes away
# exactly that.
#
# The rules that keep it sound: plain code finds and places; a model at most words one line, which plain code checks
# against where it came from (checked); a model never decides that something is worth keeping and never writes or
# rewrites a memory; nothing is learned from a single observation of what the user prefers; nothing is learned in a
# private place; what was learned never takes the place of VisionClaw's own wording or of anything of the user's own.
# A fault in here is never a fault of the request. The user's own words are kept whole. No NVDA dependencies.

import os
import re
import threading

import time

from . import debuglog, errors, learned, learnrules, planning, scrub
from .llm import uncut
from . import safewrite

# How many requests are kept, the newest last.
RECENT = 8
_FAILED = ("failed", "skipped")


class Evidence:
	"""What one request was and did. All of it plain data:
	request: the request as it was carried out; said: the user's own words, whole; understood: what plain code took
	those words as, or "" where they were taken as they are; corrects: the words of the request before, where this
	one corrected it ("no, I meant ...").
	recipes: the job of each part; how: how the plan came about (agreed, corrected, the user chose, a skill).
	steps: one dictionary for each step: tool, title, part, recipe, status, result (whole), category (what went
	wrong, sorted by claw/errors.py, "" where nothing did), data, changed, artifacts (what its tool gave beside
	its sentence), looks and changes (what its tool is, where the registry says).
	categories: the categories of what went wrong, each once, in order.
	tried: the ways of looking that were tried for a part, as (part, the first way, the way tried after it);
	answered: the way that answered where another was tried first, or "".
	asked: what the user was asked and chose, as (question, choice in words or None), in order.
	program: the program or website the user was in; where: where the user was, as the plain facts the router has.
	models: {"lead": id, "other": id, "one": whether one model did both jobs}.
	went: True where it went well, False where not, None where the user said no or nothing can be said
	(planning.outcome); state: how the request ended; when: when it ended, on the orchestrator's clock.
	slots: the names of what the steps passed on to each other.
	rounds and links: empty; what is built later fills them (a tool that goes through rounds, a chain of skills)."""

	__slots__ = (
		"request", "said", "understood", "corrects", "recipes", "how", "steps", "categories", "tried", "answered",
		"asked", "program", "where", "models", "went", "state", "when", "slots", "rounds", "links", "here", "followed",
		"spelled")

	def __init__(self):
		self.request = self.said = self.understood = self.corrects = ""
		self.recipes, self.how = [], ""
		self.steps, self.categories = [], []
		self.tried, self.answered = [], ""
		self.asked = []
		self.program, self.where, self.models = "", {}, {}
		self.went, self.state, self.when = None, "", 0.0
		self.slots, self.rounds, self.links = [], [], []
		# here: where the user was, for the scope of what is learned (claw/scope.py): the program and its kind.
		# followed: whether the request leaned on the one before it, was a correction of it, came from the task's list
		# or carried a stopped request on: such words say nothing by themselves, and nothing is learned from them.
		self.here, self.followed = {}, False
		# spelled: the words read as other words (claw/spelling.py), as (what was typed, what it was read as, by what:
		# "model" where a model chose it, else the kind of change of claw/understand.py).
		self.spelled = []

	def tools(self):
		"""The tools of the steps that were done, in order."""
		return [step["tool"] for step in self.steps if step["status"] == "done"]

	def changedSomething(self):
		"""Whether a step that was done changes things by what its tool is, or said that it changed something."""
		return any(step["status"] == "done" and (step["changes"] or step["changed"]) for step in self.steps)

	def chose(self, question):
		"""What the user chose the last time a question that contains these words was asked, or None."""
		for asked, choice in reversed(self.asked):
			if question.lower() in asked.lower():
				return choice
		return None


def _text(value):
	return "" if value is None else str(value)


def gather(task, when=0.0, program="", where=None, models=None, registry=None):
	"""The evidence of a request, from its task. registry: the tools, to say of each step whether its tool only
	looks or changes something; without it both are False. Reads only; nothing of the task is changed."""
	evidence = Evidence()
	evidence.request = " ".join(_text(getattr(task, "request", "")).split())
	evidence.said = _text(getattr(task, "original", "")) or evidence.request
	understood = _text(getattr(task, "understood", ""))
	evidence.understood = understood if understood and understood != evidence.said else ""
	evidence.corrects = _text(getattr(task, "corrects", ""))
	evidence.recipes = [_text(recipe) for recipe in (getattr(task, "recipes", None) or ())]
	evidence.how = _text(getattr(task, "how", ""))
	for step in list(getattr(task, "steps", None) or ()):
		tool = _text(getattr(step, "tool", ""))
		status = _text(getattr(step, "status", ""))
		result = _text(getattr(step, "result", ""))
		known = registry.get(tool) if registry is not None else None
		category = errors.sort(result).category if status in _FAILED and result else ""
		evidence.steps.append({
			"tool": tool, "title": _text(getattr(step, "title", "")), "part": _text(getattr(step, "part", "")),
			"recipe": _text(getattr(step, "recipe", "") or ""), "status": status, "result": result,
			"category": category, "data": dict(getattr(step, "data", None) or {}),
			"changed": tuple(getattr(step, "changed", ()) or ()), "artifacts": tuple(getattr(step, "artifacts", ()) or ()),
			"looks": bool(getattr(known, "looks", False)), "changes": bool(getattr(known, "changes", False)),
		})
		if category and category not in evidence.categories:
			evidence.categories.append(category)
	for entry in list(getattr(task, "tried", None) or ()):
		try:
			part, first, last = entry
		except (TypeError, ValueError):
			continue
		evidence.tried.append((_text(part), _text(first or ""), _text(last or "")))
	evidence.went = planning.outcome(task)
	if evidence.tried and evidence.went:
		evidence.answered = evidence.tried[-1][2]
	evidence.asked = [(_text(question), None if choice is None else _text(choice))
		for question, choice in list(getattr(task, "asked", None) or ())]
	evidence.program = _text(program or getattr(task, "where", ""))
	evidence.where = dict(where if where is not None else (getattr(task, "facts", None) or {}))
	evidence.models = dict(models or {})
	evidence.state = _text(getattr(task, "state", ""))
	evidence.when = when
	slots = getattr(task, "slots", None)
	evidence.slots = list(slots.names()) if slots is not None and hasattr(slots, "names") else []
	# A chain of skills (claw/skillchain.py): each link with its job, how it ended and the skills that guided it.
	chain = getattr(task, "chain", None)
	if chain is not None:
		evidence.links = [{
			"chain": _text(getattr(chain, "slug", "") or "compiled"), "id": _text(link.id), "job": _text(link.job()),
			"ended": _text(link.ended), "skills": [_text(skill.slug) for skill in link.skills],
			"part": _text(getattr(link, "part", "") or getattr(link, "words", "")),
			"source": _text(getattr(chain, "source", ""))} for link in chain.links]
	evidence.here = dict(getattr(task, "here", None) or {})
	evidence.followed = bool(getattr(task, "said", "") or evidence.corrects or getattr(task, "fromList", None)
		or getattr(task, "carried", False))
	evidence.spelled = [tuple(_text(part) for part in entry) for entry in list(getattr(task, "spelled", None) or ())
		if isinstance(entry, (tuple, list)) and len(entry) == 3]
	return evidence


class Recent:
	"""The evidence of the last requests, in memory only, the newest last. Nothing here is ever written to the disk."""

	def __init__(self, limit=RECENT):
		self.limit = max(1, int(limit))
		self._items = []
		self._lock = threading.Lock()

	def add(self, evidence):
		with self._lock:
			self._items.append(evidence)
			del self._items[:-self.limit]

	def items(self):
		"""The newest first."""
		with self._lock:
			return list(reversed(self._items))

	def last(self):
		with self._lock:
			return self._items[-1] if self._items else None

	def clear(self):
		with self._lock:
			del self._items[:]

	def __len__(self):
		return len(self._items)


def keep(recent, task, when=0.0, program="", where=None, models=None, registry=None):
	"""Gather the evidence of a request and keep it with the last ones. Never a fault of the request: what goes
	wrong here is written to VisionClaw's log, and None is given back."""
	try:
		evidence = gather(task, when, program, where, models, registry)
		recent.add(evidence)
		return evidence
	except Exception as e:
		debuglog.error("curator", "What the request did could not be kept as evidence", e)
		return None


# ======================================================================================================================
# The curator: what is learned from the evidence, by plain code.
# ======================================================================================================================

# --- What the user asks about answers, more than once: a learned instruction (the detector "wording") ---

# (key, the part of the prompts it goes with, the words that ask for it, the instruction). Each instruction is a fixed
# sentence of VisionClaw's own; it holds no example, and its telling word is one the user's own correction has.
# What asks for more detail stands before what asks for less: "too short" has the word short and asks for more.
WORDING = (
	("detail", "speaking",
		r"too short|more detail|more details|longer|in more depth|explain more|say more about it|the long version|"
		r"every step|step by step",
		"Give more detail in answers: every step, one after the other."),
	("short", "speaking",
		r"too long|too wordy|too verbose|too much talk|too much detail|too much information|too detailed|long[- ]winded|"
		r"shorter|briefer|more brief|brief|short|fewer words|less detail|less talk|less waffle|less words|"
		r"just (?:give me )?the answer|the short version|wordy|waffle|waffling",
		"Keep answers short: the answer first, in a sentence or two, and more only when asked."),
	("keysfirst", "speaking",
		r"(?:the )?(?:key|keys|keystroke|keystrokes|shortcut|shortcuts|key press|hotkey|command)s? first|"
		r"start with the (?:key|keys|keystroke|shortcut)",
		"Where the answer is a key to press, say the key first, then what it does."),
	("numberfirst", "speaking",
		r"(?:the )?(?:number|numbers|figure|amount|total) first|start with the (?:number|figure|amount|total)",
		"Where the answer is a number, say the number first."),
	("nospell", "speaking",
		r"spell(?:ing)? (?:out )?(?:the )?keys?|spell(?:ing)? (?:out )?(?:the )?key names",
		"Say a key's name as NVDA writes it, and do not spell it out letter by letter."),
)
_WORDING = tuple((key, part, re.compile(r"\b(?:" + phrases + r")\b", re.IGNORECASE), line) for key, part, phrases, line in WORDING)
# Words that say nothing by themselves in such a correction. What is left after them and after the correction's own
# words must be nothing: "shorter please" is a correction, "make the window shorter" is not.
_FILLER = re.compile(
	r"\b(that's|thats|that|this|it's|its|it|is|was|were|way|far|much|too|a|an|bit|little|lot|please|thanks|thank|you|and|"
	r"but|just|next|time|from|now|on|me|the|give|say|said|tell|make|keep|be|more|less|answer|answers|of|in|can|could|"
	r"would|do|don't|dont|not|stop|no|ok|okay|again|still|so|very|really|always|for|your|reply|replies|response|"
	r"responses|visionclaw|i|want|need|like|them|to|with|when|answering|talk|talking)\b", re.IGNORECASE)
# A correction of how answers sound that fits none of the fixed instructions: told apart by its own words, and only
# where it begins as one. "Always" and "never" are a lasting statement, which is a memory already (claw/memories.py).
_OTHER_WORDING = re.compile(
	r"^\W*(?:please\s+)?(?:stop|quit|do not|don'?t)\s+(?:saying|starting|beginning|ending|repeating|telling me|reading out|"
	r"adding|using the word|calling me)\b.{2,80}$", re.IGNORECASE)
MAX_CORRECTION_WORDS = 12


# What is said at once to a correction of how answers sound, in a few words: only that it was heard. Whether it is kept
# for every answer is the curator's, after MIN_WORDING times, and said in its own sentence.
NOTED = {
	"detail": "give more detail in answers", "short": "keep answers short", "keysfirst": "say the key first",
	"numberfirst": "say the number first", "nospell": "do not spell out the names of keys"}


def notedText(found, said):
	"""The plain answer to a request that is nothing but a correction of how answers sound (wordingOf)."""
	key = found[0] if found else ""
	what = NOTED.get(key) or " ".join(str(said or "").split()).rstrip(".!")
	return f"Noted: {what}."


def wordingOf(said):
	"""What a request asks about how answers sound, or None: (key, part, the instruction) for one of the fixed
	instructions; (key, "speaking", None) for a correction that fits none of them, whose instruction is made from the
	user's own words. Only a request that is nothing but the correction counts."""
	text = " ".join(str(said or "").split())
	if not text or len(text.split()) > MAX_CORRECTION_WORDS or text.endswith("?"):
		return None
	low = text.lower().replace("\u2019", "'")
	for key, part, pattern, line in _WORDING:
		if not pattern.search(low):
			continue
		rest = _FILLER.sub(" ", pattern.sub(" ", low))
		if not re.search(r"[a-z0-9]", rest):
			# "Do not spell the keys" asks for that; "spell the keys" would ask for the opposite, and is no correction.
			if key == "nospell" and not re.search(r"\b(do not|don'?t|stop|no|not|never)\b", low):
				continue
			return key, part, line
	if _OTHER_WORDING.match(text):
		telling = sorted(learnrules.words(_FILLER.sub(" ", low)))
		if telling:
			return "other-" + "-".join(telling)[:40], "speaking", None
	return None


# --- What the user chooses, more than once: a memory by a fixed sentence (the detectors "choice" and "avoid") ---

# (group, key, words of the question, how the chosen answer begins, the sentence). Keys of one group say opposite
# things: one is written only while it was seen more often than every other of its group.
OBSERVED = (
	("download", "download-closest", r"\bdownload", r"^No, use the closest",
		"You like to use what is already on this computer better than downloading a tool."),
	("download", "download-no", r"\bdownload", r"^No\b(?!, use)",
		"You do not want VisionClaw to download tools; you say no when it asks."),
	("download", "download-yes", r"\bdownload", r"^Yes\b", None),
)
_OBSERVED = tuple((group, key, re.compile(question, re.IGNORECASE), re.compile(choice, re.IGNORECASE), sentence)
	for group, key, question, choice, sentence in OBSERVED)
TOOL_SENTENCE = "You often ask for the tool {tool} by its name."


def choicesOf(asked):
	"""[(group, key, sentence)] for the questions of a request whose answers are of a kind VisionClaw has a fixed
	sentence for. asked: [(question, the answer chosen in words, or None)]."""
	found = []
	for question, choice in asked or ():
		if choice is None:
			continue
		for group, key, about, begins, sentence in _OBSERVED:
			if about.search(question) and begins.search(str(choice)):
				found.append((group, key, sentence))
				break
	return found


# --- A fact about this computer, seen in a run (the detector "machine") ---

# PowerShell's own words for a command it does not have, as its error record writes them.
_NOT_RECOGNIZED = re.compile(r"The term '([^'\r\n]{1,80})' is not recognized", re.IGNORECASE)


def _strings(value, depth=0):
	if isinstance(value, str):
		yield value
	elif depth < 4 and isinstance(value, dict):
		for item in value.values():
			yield from _strings(item, depth + 1)
	elif depth < 4 and isinstance(value, (list, tuple)):
		for item in value:
			yield from _strings(item, depth + 1)


def missingCommands(evidence):
	"""The names of PowerShell commands that a step of the request found to be not on this computer, each once."""
	found = []
	for step in evidence.steps:
		for text in [step.get("result", "")] + list(_strings(step.get("data") or {})):
			for hit in _NOT_RECOGNIZED.finditer(text):
				name = hit.group(1).strip()
				if re.match(r"^[A-Za-z][\w.-]{1,60}$", name) and name not in found:
					found.append(name)
	return found


# Facts about this computer that a request showed, each a fixed sentence with the one name or number plain code read
# (Phase 8 of docs/skillschain.md; a new fact is a row here with a case in tests/test_learning.py, never a sentence
# made up at run time): the version of PowerShell, where the user asked for it; a tool the user named that was on
# this computer and ran without an error. Which way of an ability worked after another failed is written to the
# lessons by the loop itself (claw/psloop.py).
MACHINE_VERSION = "This computer has Windows PowerShell {version}."
MACHINE_TOOL = "On this computer the tool {tool} is there, and it ran without an error."
_PS_VERSION = re.compile(r"\bWindows PowerShell (\d+(?:\.\d+){1,3})\b")
_TOOL_NAME = re.compile(r"^[A-Za-z0-9][\w.+-]{0,40}$")


def machineFacts(evidence):
	"""[(key, line)] of the facts about this computer a request showed, each once; only from steps that went well."""
	found = []
	for step in evidence.steps:
		data = step.get("data") or {}
		if step.get("category") or not isinstance(data, dict):
			continue
		if data.get("ability") == "powershell-version":
			hit = _PS_VERSION.search(str(step.get("result", "")))
			if hit:
				found.append(("machine:psversion", MACHINE_VERSION.format(version=hit.group(1))))
		tool = str(data.get("tool") or "")
		if data.get("how") == "native" and _TOOL_NAME.match(tool) and data.get("worked", True) and not data.get("errors"):
			found.append(("machine:tool:" + tool.lower(), MACHINE_TOOL.format(tool=tool)))
	seen, once = set(), []
	for key, line in found:
		if key not in seen:
			seen.add(key)
			once.append((key, line))
	return once


# --- A line a model words, checked by plain code against where it came from ---

LINE_SYSTEM = (
	"You are VisionClaw, an assistant inside the NVDA screen reader, helping a blind person. The user corrected how your "
	"answers sound, more than once. Write one instruction for yourself that makes your answers the way the user asks, as "
	"one plain sentence. Use the user's own words for what to do or not to do. Add nothing the user did not say.")
LINE_SCHEMA = {
	"type": "object", "properties": {"line": {"type": "string", "maxLength": learnrules.LINE_CHARS}}, "required": ["line"]}
LINE_TOKENS = 80
_QUOTED = re.compile("[\"“']([^\"”']{2,60})[\"”']")
_NUMBER_IN = re.compile(r"\d+(?:[.,:]\d+)*")
_KEY_IN = re.compile(r"\b(?:nvda|control|ctrl|alt|shift|windows|insert|caps lock)\s*\+\s*[\w+]+", re.IGNORECASE)
# The share of a line's telling words that must stand in what it was made from.
COVERED = 0.6
_FRAME = re.compile(r"\b(the user asked|the user corrected|the user said|as the user|according to|instruction for yourself)\b",
	re.IGNORECASE)


def lineQuestion(requests):
	return "What the user said, each time:\n" + "\n".join(f"- {uncut(said)}" for said in requests) + "\n\nThe instruction, as one sentence:"


def checked(line, *sources):
	"""A line a model worded, as it may be kept, or "" where it may not: at most LINE_CHARS, one line; every key,
	number and quoted word in it stands in what it was made from (sources), and so do most of its other telling
	words; it holds nothing of the question it was asked with, nothing only a sighted person can follow, and nothing
	that looks like a secret. Plain code decides; the model is not asked how sure it is."""
	line = " ".join(str(line or "").split()).strip(" -*")
	if not line or len(line) > learnrules.LINE_CHARS or "\n" in line:
		return ""
	source = " ".join(str(text or "") for text in sources)
	low = source.lower()
	for pattern in (_KEY_IN, _NUMBER_IN):
		for hit in pattern.findall(line):
			if re.sub(r"\s+", "", hit.lower()) not in re.sub(r"\s+", "", low):
				return ""
	for quoted in _QUOTED.findall(line):
		if quoted.lower() not in low:
			return ""
	mine, theirs = learnrules.words(line), learnrules.words(source)
	if not mine or len(mine & theirs) / len(mine) < COVERED:
		return ""
	if _FRAME.search(line) or learnrules.sightedOnly(line) or learnrules.personal(line):
		return ""
	return line


# --- The curator ---

KEEP, NOT_THIS, NEVER_THIS = "Keep", "Not this", "Never this"
ASK_CHOICES = (KEEP, NOT_THIS, NEVER_THIS)
# After VisionClaw said what it learned, "that is wrong" is about that for this long.
TOLD_SECONDS = 600
# Learned things set aside that are kept to be said: the newest of them; the rest stand in the inbox.
MAX_ASIDE_TOLD = 5
# The kinds as named in the sentence that says one was set aside.
_ASIDE_NAMES = {
	learned.SKILL: "the skill", learned.CHAIN: "the chain of steps", learned.PROMPT: "the instruction for its answers",
	learned.OBSERVED: "the memory", learned.MEMORY: "the memory", learned.SPELLING: "the spelling"}


def asideText(items):
	"""What is said once about learned things set aside because the requests they were given to went badly: the first,
	why, and that it is not deleted; how many more; the words that list what was learned."""
	first = items[0]
	text = " ".join(str(first.get("text") or "").split())
	why = ("the same thing went wrong twice in a row with it" if first.get("asideWhy") == learned.SAME_WHY
		else "the requests it was used for went wrong more often than not")
	sentence = (
		f"VisionClaw stopped using {_ASIDE_NAMES.get(first.get('kind'), 'something')} it learned by itself"
		+ (f", \"{text}\"" if text else "") + f": {why}. It is set aside, not deleted.")
	more = len(items) - 1
	if more:
		sentence += f" It also set aside {more} more thing{'' if more == 1 else 's'}."
	return sentence + " To hear what VisionClaw learned, say: what did you learn."
# How old the last look at where the user is may be when a learned instruction is given (Curator.promptLines).
PLACE_SECONDS = 3
# Requests that count as the same words for a learned skill or chain are the same letters and digits (skills.sameWords).
# A learned skill is kept only for a request of at least this many words: fewer say too little to mean one thing.
MIN_SKILL_WORDS = 3


def learnedName(said, understood, app, labels):
	"""The name of a skill or chain learned from a request, which the user hears: the user's own words where they fit a
	name whole (skills.NAME_CHARS), else the words as VisionClaw understood them (a greeting or a label such as "Request:"
	left out), else what it does and where, else only where. Never the request cut in the middle (the rule that nothing
	the user reads or hears is cut): the words themselves are kept whole in the skill or chain (said). Found inside NVDA
	on 2026-12-01: "Learned: Request: set the encoding to klingon in this progra"."""
	from . import skills as skillsModule
	limit = skillsModule.NAME_CHARS
	for words in (said, understood):
		words = " ".join(str(words or "").split())
		if words and len("Learned: " + words) <= limit:
			return "Learned: " + words
	where = f" in {app}" if app else ""
	does = "; ".join(label for label in labels if label)
	for name in ((f"Learned{where}: {does}" if does else ""), "Learned skill" + where):
		if name and len(name) <= limit:
			return name
	return "Learned skill"


class Curator:
	"""What VisionClaw learns by itself, and everything the user can do with it. folder: the data folder.
	Set after it is made, by the add-on: memories (claw/memories.Memories), pads (scratchpad.Pads), skills, chains,
	changes (claw/changes.ChangeLog), lessons (claw/memory.Memory), registry (the tools), and:
	level() gives the setting learnLevel; place() gives where the user is as plain facts for the gate
	(learnrules.privateReason), {} where nothing is known; small() says whether the model that answers is one of the
	very smallest; own() gives the user's own instructions for answers."""

	def __init__(self, folder, clock=time.time):
		self.folder = os.path.join(folder, learned.FOLDER)
		self.clock = clock
		self.never = learnrules.Never(self.folder)
		self.lines = learned.PromptLines(self.folder)
		# The spellings learned of the user's own, read by the grammar as a layer below the user's own words.
		self.spellings = learned.Spellings(self.folder)
		self.journal = learned.Journal(self.folder, clock)
		self.seen = learned.Observations(self.folder)
		self.memories = self.pads = self.skills = self.chains = self.changes = self.lessons = self.registry = None
		self.level = lambda: learnrules.DEFAULT
		self.place = lambda: {}
		self.small = lambda: False
		self.own = lambda: ""
		# The request that is running: its place, why nothing is learned there or "", and what was written for it.
		self.now, self.private, self._wrote = {}, "", 0
		# When the place was last looked at. A learned instruction is also given outside a request, as with a
		# description, and a long request may move the user: where the last look is older than PLACE_SECONDS, the place
		# is looked at again before an instruction is given.
		self._looked = 0.0
		self._privateNow = ""
		# What the last request told the user about, and when: for "that is wrong".
		self.lastTold, self.toldAt = [], 0.0
		# The learned things given with the request that is running: (kind, what it is known by), for trust.
		self._given = []
		# What was set aside because the requests it was given to went badly, still to be said once: with the next
		# answer that tells nothing else learned (docs/PLAN-small-steps.md, S5).
		self.asideToTell = []
		# For measuring what learned things do (tests/live_learning.py): what was learned is given as always, and
		# nothing new is written or counted.
		self.frozen = False
		self._lock = threading.RLock()

	# --- The gate ---

	def begin(self, place=None):
		"""A request begins: where the user is, and whether it is a place where nothing is learned or recalled.
		Returns the reason, or ""."""
		try:
			self.now = dict(place if place is not None else (self.place() or {}))
		except Exception as e:
			debuglog.error("learning", "Where the user is could not be read for the gate", e)
			self.now = {}
		try:
			self.private = learnrules.privateReason(self.now, self.never)
		except Exception as e:
			debuglog.error("learning", "The gate could not judge the place; nothing is learned for this request", e)
			self.private = "the place could not be judged"
		self._wrote = 0
		self._given = []
		self._looked = self.clock()
		self._privateNow = self.private
		if self.private:
			debuglog.log("learning", f"Nothing is learned or recalled for this request: {self.private}.")
		return self.private

	def levelNow(self):
		try:
			return learnrules.level(self.level())
		except Exception:
			return learnrules.DEFAULT

	def mayLearn(self):
		"""Whether anything at all may be written by itself for the request that is running."""
		return not self.private and not self.frozen and self.levelNow() != learnrules.OFF

	def mayRecall(self):
		return not self.private

	def privateNow(self):
		"""Whether the user is in a private place at this moment, looked at now: for what is written outside a
		request, as a description is. Where the place cannot be read, it counts as private."""
		try:
			return bool(learnrules.privateReason(dict(self.place() or {}), self.never))
		except Exception as e:
			debuglog.error("learning", "Where the user is could not be read; it is taken for a private place", e)
			return True

	def _refused(self, text, request="", key="", about=""):
		reason = learnrules.refusal(text, request, about)
		if not reason and self.never.forbids(f"{text} {request}", key):
			reason = "the user's own list forbids it"
		if reason:
			debuglog.log("learning", f"Not written ({reason}): {text!r}")
		return reason

	def _roomFor(self, kind):
		"""Whether one more thing the user is told about may be written now: the limits for a request and a day."""
		if kind not in learned.TOLD:
			return True
		if self._wrote >= learnrules.PER_REQUEST:
			debuglog.log("learning", "Not written now: enough was written for this request.")
			return False
		if self.journal.told(self.clock()) >= learnrules.PER_DAY:
			debuglog.log("learning", "Not written now: enough was written today.")
			return False
		return True

	def _agreed(self, kind, text, ask, key=""):
		"""At the level Ask first, the user is asked about a memory, an instruction, a skill or a chain: True to keep
		it. "Never this" puts it on the list of what is never written again."""
		if self.levelNow() != learnrules.ASK or kind not in learned.TOLD:
			return True
		if ask is None:
			return False
		question = (
			f"VisionClaw noticed something it could keep as {learned.KIND_SAID.get(kind, kind)}: {uncut(text)} Keep it? "
			"Not this leaves it out now. Never this means it is not written, now or later.")
		chosen = ask(question, list(ASK_CHOICES))
		if chosen == 0:
			return True
		if chosen == 2 and key:
			self.never.forget(key, text)
			self.seen.drop(key)
		debuglog.log("learning", f"The user said {'never' if chosen == 2 else 'no'} to keeping: {text!r}")
		return False

	# --- Writing ---

	def _record(self, kind, text, store, ident, key, evidence, requests, program="", request=""):
		silent = kind not in learned.TOLD or self.levelNow() == learnrules.QUIET
		item = self.journal.add(kind, text, store, ident, key, evidence, requests, program, silent)
		if self.changes is not None:
			try:
				self.changes.addLearned(learned.KIND_SAID.get(kind, kind), store, item["id"], item["text"], evidence, request)
			except Exception as e:
				debuglog.error("learning", "What was learned could not be put on the list of changes", e)
		if kind in learned.TOLD:
			self._wrote += 1
		debuglog.log("learning", f"Written by itself ({kind}, {item['id']}): {item['text']!r}"
			+ (f"; {evidence}" if evidence else "") + (f"; from {list(requests)!r}" if requests else ""))
		return item

	def said(self, fact, request, ask=None):
		"""A lasting statement of the user about themselves or how they like things done (the detector "say"; plain
		code found it: memories.worthKeeping). Kept as a memory in their own words where the gate allows; returns the
		sentence that tells them, or ""."""
		if self.memories is None or not self.mayLearn() or self._refused(fact, request, about="you"):
			return ""
		if not self._roomFor(learned.MEMORY) or not self._agreed(learned.MEMORY, fact, ask):
			return ""
		entry, replaced = self.memories.add(fact, asked=fact, program="")
		self._record(learned.MEMORY, entry.text(), "memories", entry.name, "", "from what you said", [request], request=request)
		self.writeInbox()
		if self.levelNow() == learnrules.QUIET:
			return ""
		return (
			f"VisionClaw will remember this: {entry.text()}"
			+ (" It replaces what it remembered before about the same thing." if replaced else "")
			+ " To make it forget, say forget that.")

	def noted(self, kind, text, store="", ident="", requests=(), program=""):
		"""Something an older part of VisionClaw wrote silently (a lesson, a line on a scratchpad): put on the list,
		so that the inbox has it. Never a fault."""
		try:
			if self.mayLearn():
				self.journal.add(kind, text, store, ident, "", "", requests, program, True)
		except Exception as e:
			debuglog.error("learning", "A silent line could not be put on the list of what was learned", e)

	def curate(self, evidence, ask=None, llm=None, lead=None):
		"""Read the evidence of the request that just ended and write what is to be kept. Returns the one sentence
		the user is told after the answer, or "". ask(question, choices): the question to the user, for the level
		Ask first. llm and lead: for the one line a model may word; without them plain code words it.
		Never a fault of the request: what goes wrong is written to the log."""
		try:
			return self._curate(evidence, ask, llm, lead)
		except Exception as e:
			debuglog.error("learning", "What the request showed could not be learned from", e)
			return ""

	def _curate(self, evidence, ask, llm, lead):
		self.lastTold = []
		# The things that were still where they were written the last time something was taken away (see _stillWritten).
		self.stuck = []
		if evidence is None or not self.mayLearn():
			return ""
		if learnrules.saysNotThis(evidence.said):
			debuglog.log("learning", "Nothing is learned from this request: the user said not to keep it.")
			return ""
		told = []
		for detector in (self._wording, self._choices, self._tool, self._machine, self._repeat, self._chain, self._spelling):
			try:
				told += [item for item in detector(evidence, ask, llm, lead) or () if item]
			except Exception as e:
				debuglog.error("learning", f"The detector {detector.__name__} failed; the others go on", e)
		self._trimIfOver()
		if told or self._wroteSilently:
			self.writeInbox()
		self._wroteSilently = False
		shown = [(item, sentence) for item, sentence in told if not item.get("silent")]
		if not shown:
			# Nothing new to tell: what was set aside since is said instead, once.
			return self._asideSaid()
		self.lastTold, self.toldAt = [item["id"] for item, _sentence in shown], self.clock()
		sentence = shown[0][1]
		if len(shown) > 1:
			more = len(shown) - 1
			sentence += f" It also wrote down {more} more thing{'' if more == 1 else 's'}; to hear {'it' if more == 1 else 'them'}, say: what did you learn."
		return sentence

	_wroteSilently = False

	def _asideSaid(self):
		"""The sentence about the first learned thing set aside that was not said yet, or "". Said once; the rest are
		named by how many, with the words that list them."""
		with self._lock:
			items, self.asideToTell = list(self.asideToTell), []
		if not items or self.levelNow() == learnrules.QUIET:
			return ""
		return asideText(items)

	# The detectors. Each returns [(the item written, the sentence that tells the user)].

	def _wording(self, evidence, ask, llm, lead):
		found = wordingOf(evidence.said)
		if found is None:
			return []
		key, part, line = found
		seen = self.seen.note("wording:" + key, self.clock(), evidence.said)
		# Asking for the opposite takes from what was seen of the other: someone who asked for short answers five
		# times and now asks for more detail three times has changed their mind.
		opposites = [other for other, _part, _pattern, otherLine in _WORDING
			if other != key and line and learned.OPPOSITE.get(other) is not None and learned.OPPOSITE[other].search(line)]
		for other in opposites:
			self.seen.less("wording:" + other)
		if seen["written"] or seen["count"] < learnrules.MIN_WORDING or self.lines.find(key=key) is not None:
			return []
		if any((self.seen.get("wording:" + other) or {}).get("count", 0) >= seen["count"] for other in opposites):
			return []
		requests = list(seen["requests"])
		if line is None:
			line = self._worded(requests, llm, lead)
		if not line or self._refused(line, evidence.said, "wording:" + key) or not self._roomFor(learned.PROMPT):
			return []
		if not self._agreed(learned.PROMPT, line, ask, "wording:" + key):
			return []
		# One that says the opposite and was learned before gives way: this one is newer and has more to show now.
		for other in opposites:
			if self.lines.find(key=other) is not None:
				self._forgetItem(self.journal.find(kind=learned.PROMPT, key="wording:" + other), quiet=True)
				self.lines.remove(key=other)
		evidenceText = learned.evidenceText(seen["count"], len(seen["days"]))
		self.lines.add(part, line, key, evidenceText)
		self.seen.mark("wording:" + key)
		item = self._record(learned.PROMPT, line, learned.PROMPTS_FILE, key, "wording:" + key, evidenceText, requests,
			request=evidence.said)
		return [(item, (
			f"VisionClaw noticed that you asked for this {seen['count']} times, so from now on its answers are told: {line} "
			"To undo it, say: undo that. To hear what it has learned, say: what did you learn."))]

	def _spelling(self, evidence, ask, llm, lead):
		"""A word the user typed or said their own way that a model read as another word, in a request that went well.
		After learnrules.MIN_SPELLING such requests, plain code writes it into learned/spellings.md, so that it is read
		so without a model the next time. Only a model's choice counts: what plain code reads by itself it reads again
		anyway. Never from a request that leaned on the one before."""
		if evidence.went is not True or evidence.followed:
			return []
		told = []
		for typed, meant, by in evidence.spelled:
			if by != "model" or not typed or not meant or typed.lower() == meant.lower():
				continue
			key = f"spelling:{typed.lower()}>{meant.lower()}"
			seen = self.seen.note(key, self.clock(), evidence.said)
			if seen["written"] or seen["count"] < learnrules.MIN_SPELLING or self.spellings.find(typed) is not None:
				continue
			line = f'"{typed}" means "{meant}"'
			if self._refused(line, evidence.said, key) or not self._roomFor(learned.SPELLING):
				continue
			if not self._agreed(learned.SPELLING, line, ask, key):
				continue
			self.spellings.add(typed, meant)
			self.seen.mark(key)
			evidenceText = learned.evidenceText(seen["count"], len(seen["days"]))
			item = self._record(learned.SPELLING, line, learned.SPELLINGS_FILE, typed.lower(), key, evidenceText,
				list(seen["requests"]), request=evidence.said)
			told.append((item, (
				f"VisionClaw noticed that \"{typed}\" meant \"{meant}\" in {seen['count']} of your requests, so from now on it "
				"reads it so without asking a model. To undo it, say: undo that.")))
		return told

	def _worded(self, requests, llm, lead):
		"""The instruction for a correction that fits no fixed sentence: a model that is not one of the very smallest
		words one line, and plain code keeps it only where it stands in the user's own words; else, and for the
		smallest models, plain code says it in the user's own words."""
		plain = f"The user asked more than once: {uncut(requests[-1]).rstrip('.!')}."
		plain = plain if len(plain) <= learnrules.LINE_CHARS else ""
		try:
			if llm is None or lead is None or self.small():
				return plain
			wrote = llm.json(lead, LINE_SYSTEM, lineQuestion(requests), LINE_SCHEMA, maxTokens=LINE_TOKENS).get("line")
		except Exception as e:
			# A stop of the request passes on; anything else leaves the plain sentence.
			if type(e).__name__ == "Cancelled":
				raise
			debuglog.log("learning", f"No model worded the instruction ({type(e).__name__}); plain code does.")
			return plain
		kept = checked(wrote, *requests)
		debuglog.log("learning", f"The model worded {wrote!r}; plain code " + ("keeps it." if kept else "does not keep it."))
		return kept or plain

	def _observed(self, key, sentence, seen, evidence, ask):
		"""Write a memory from what the user did, by its fixed sentence. Returns [(item, sentence told)] or []."""
		if self.memories is None or not sentence or key.lower() in self.never.forgotten():
			return []
		if self._refused(sentence, evidence.said, key, about="") or not self._roomFor(learned.OBSERVED):
			return []
		if not self._agreed(learned.OBSERVED, sentence, ask, key):
			return []
		seenText = f"{seen['count']} times on {len(seen['days'])} days"
		entry = self.memories.addObserved(sentence, seenText)
		if entry is None:
			# What the user said themselves about the same thing stands; nothing is written beside it.
			debuglog.log("learning", f"Not written: a memory in the user's own words is about the same thing as {sentence!r}")
			self.seen.mark(key)
			return []
		holds = getattr(self.memories, "holds", None)
		if holds is not None and not holds(entry):
			# Looked at again before anything is said (docs/PLAN-small-steps.md, S3): a memory whose file does not hold
			# it was not kept, and is neither recorded as learned nor told. It is noticed again the next time.
			debuglog.error("learning", f"The memory {entry.name} was not on the disk afterwards; nothing is said about it",
				OSError("not written"))
			return []
		self.seen.mark(key)
		item = self._record(learned.OBSERVED, sentence, "memories", entry.name, key,
			learned.evidenceText(seen["count"], len(seen["days"])), list(seen["requests"]), request=evidence.said)
		return [(item, (
			f"VisionClaw noticed this from what you chose {seen['count']} times, and wrote it down: {sentence} "
			"Say that is wrong, and it forgets it and does not write it again."))]

	def _enough(self, seen):
		return seen["count"] >= learnrules.MIN_OBSERVED and len(seen["days"]) >= learnrules.MIN_DAYS

	def _choices(self, evidence, ask, llm, lead):
		told = []
		for group, key, sentence in choicesOf(evidence.asked):
			seen = self.seen.note(f"choice:{group}:{key}", self.clock(), evidence.said)
			if sentence is None or seen["written"] or not self._enough(seen):
				continue
			others = [entry for name, entry in self.seen.group(f"choice:{group}:").items() if name != f"choice:{group}:{key}"]
			if any(other["count"] >= seen["count"] for other in others):
				continue
			# One of the same group that was written before, and has less to show now, gives way.
			for name, entry in self.seen.group(f"choice:{group}:").items():
				if name != f"choice:{group}:{key}" and entry.get("written"):
					self._forgetItem(self.journal.find(kind=learned.OBSERVED, key=name), quiet=True)
			told += self._observed(f"choice:{group}:{key}", sentence, seen, evidence, ask)
		return told

	def _tool(self, evidence, ask, llm, lead):
		if evidence.went is not True or evidence.followed:
			return []
		try:
			from . import psalike
			tool = psalike.toolNamed(evidence.said)
		except Exception:
			tool = None
		if not tool:
			return []
		seen = self.seen.note(f"tool:{tool}", self.clock(), evidence.said)
		if seen["written"] or not self._enough(seen):
			return []
		return self._observed(f"tool:{tool}", TOOL_SENTENCE.format(tool=tool), seen, evidence, ask)

	def _machine(self, evidence, ask, llm, lead):
		if self.pads is None:
			return []
		facts = [("machine:missing:" + name.lower(), f"On this computer the PowerShell command {name} is not available.")
			for name in missingCommands(evidence)]
		# What a request that went well showed besides: the version of PowerShell, a tool that was here and worked.
		facts += machineFacts(evidence) if evidence.went is True else []
		for key, line in facts:
			if self.journal.find(kind=learned.COMPUTER, key=key) is not None or self._refused(line, evidence.said, key):
				continue
			note = self.pads.learn(learned.COMPUTER_PAD, line, "VisionClaw", f"\"{uncut(evidence.said)}\"")
			if note is not None:
				self._record(learned.COMPUTER, line, "scratchpad " + learned.COMPUTER_PAD, line, key, "seen in a run",
					[evidence.said], request=evidence.said)
				self._wroteSilently = True
		return []

	def _plainSteps(self, evidence):
		"""[(recipe, the part's words)] of a request's steps, each part once and in order; None where a step has no
		recipe, so that nothing a model planned freely is ever kept."""
		found = []
		for step in evidence.steps:
			if step["tool"] == "answer":
				continue
			if not step["recipe"]:
				return None
			pair = (step["recipe"], " ".join(step["part"].split()) or evidence.request)
			if pair not in found:
				found.append(pair)
		return found

	def _decided(self, said, facts):
		"""Whether plain code alone already knows the job for these words: then a learned skill adds nothing."""
		try:
			from . import planner
			return self.registry is not None and planner.decided(said, self.registry, None, facts) is not None
		except Exception:
			return False

	def _addsNothing(self, said, steps):
		"""Whether a learned skill for these words would hold nothing but the job the words get anyway: one step, whose
		job is the one plain code's own reading of the words names (planner.hint). Such a skill skips no question that
		could go wrong and clutters the list of what was learned. Found inside NVDA on 2026-11-24: skills were learned for
		"what is focus mode?", "What is browse mode?", "Which build number is my windows?" and "How do I read this book?",
		each saying only that a question is answered or which keys to use."""
		try:
			from . import planner
			return len(steps) == 1 and planner.hint(said) == steps[0][0]
		except Exception:
			return False

	def _plainKnows(self, evidence, said, steps):
		"""Whether plain code alone knows what to do with the request, read as the user said it or as VisionClaw understood
		it (claw/understand.py: a greeting or a label such as "Request:" left out, a slip read as the word meant). The
		orchestrator decides on the understood words, so a skill learned for the words as said would add nothing. Found
		inside NVDA on 2026-12-01: "Request: set the encoding to klingon in this program" was decided by plain code once
		"Request:" was left out, yet a skill was learned for it, because only the words with the label were held against
		plain code."""
		understood = " ".join(str(evidence.request or "").split())
		for words in dict.fromkeys(w for w in (said, understood) if w):
			if self._decided(words, evidence.where) or self._addsNothing(words, steps):
				return True
		return False

	def _scopeFor(self, evidence):
		from . import scope as scopeModule
		app = str((evidence.here or {}).get("app") or "").strip().lower()
		return (scopeModule.Scope("", {"app": [app]}) if app else scopeModule.Scope()), app

	def _repeat(self, evidence, ask, llm, lead):
		"""The same request, for which a model had to choose the job, done well more than once: a learned skill whose
		steps are the jobs that went well, started only by the very same words. Never a skill of one step whose job
		plain code's own reading of the words names anyway (_addsNothing)."""
		from . import planner, skills as skillsModule
		if (self.skills is None or evidence.links or evidence.followed or evidence.went is None
				or evidence.how in ("skill", "chain")):
			return []
		said = " ".join(evidence.said.split())
		steps = self._plainSteps(evidence)
		recipes = [recipe for recipe in evidence.recipes if recipe]
		# A few words that only correct how answers sound ("shorter"), or that say too little to stand for one thing,
		# are no request to keep a skill for.
		if wordingOf(said) is not None or len(said.split()) < MIN_SKILL_WORDS:
			return []
		if (not said or not steps or len(steps) > skillsModule.MAX_STEPS or not recipes
				or any(recipe in (planner.OTHER, planner.IF) for recipe in recipes)
				or any(len(words) > skillsModule.STEP_WORDS_CHARS for _recipe, words in steps)
				or self._plainKnows(evidence, said, steps)):
			return []
		scope, app = self._scopeFor(evidence)
		key = "repeat:" + skillsModule._plain(said).strip()
		detail = "|".join(recipe for recipe, _words in steps) + "@" + app
		seen = self._countRun(key, evidence, detail)
		if seen["written"] or seen["good"] < learnrules.MIN_REPEAT or seen["bad"]:
			return []
		if len(self.skills.learned()) >= learnrules.MAX_LEARNED:
			debuglog.log("learning", "No more learned skills are kept: there are as many as are kept. Tidying makes room.")
			return []
		name = learnedName(said, evidence.request, app, [planner.label(recipe) for recipe, _words in steps])
		if self._refused(said, said, key) or not self._roomFor(learned.SKILL):
			return []
		skill = skillsModule.Skill(
			name, f"Learned by VisionClaw from a request of yours that went well {seen['good']} times.",
			(skillsModule._plain(said).strip()[:skillsModule.PHRASE_CHARS],), [recipe for recipe, _words in steps], steps, "",
			source=skillsModule.LEARNED, scope=scope)
		skill.said = (said,)
		skill.evidence = learned.evidenceText(seen["good"], len(seen["days"]))
		skill.made = learned.day(self.clock())
		if not self._agreed(learned.SKILL, f"a skill for \"{said}\" that does: "
				+ "; ".join(planner.label(recipe) for recipe, _words in steps) + ".", ask, key):
			return []
		try:
			saved = self.skills.saveLearned(skill)
		except skillsModule.SkillError as e:
			debuglog.log("learning", f"The learned skill for {said!r} was not kept: {e}")
			self.seen.mark(key)
			return []
		self.seen.mark(key)
		item = self._record(learned.SKILL, f"For \"{said}\": " + "; ".join(planner.label(recipe) for recipe, _words in steps) + ".",
			"skills/learned", saved.slug, key, skill.evidence, list(seen["requests"]), app, said)
		return [(item, (
			f"VisionClaw wrote a skill from how this request went well {seen['good']} times: the next time you say the same "
			"words" + (f" in {app}" if app else "") + ", it does the same steps straight away. To hear it, say: show learned skills. "
			"To undo it, say: undo that."))]

	def _countRun(self, key, evidence, detail):
		"""Count how a request went for a learned skill or chain. Where it was done another way than before, the
		count starts again with this way."""
		before = self.seen.get(key)
		if before is not None and before.get("detail") not in (None, detail) and not before.get("written"):
			self.seen.drop(key)
		seen = self.seen.note(key, self.clock(), evidence.said, good=bool(evidence.went))
		if seen.get("detail") != detail:
			with self.seen._lock:
				self.seen._load()[key]["detail"] = detail
				self.seen._save()
			seen["detail"] = detail
		return seen

	def _chain(self, evidence, ask, llm, lead):
		"""A request of several things that was worked as a chain compiled from it, and went well more than once: kept
		as a learned chain in the user's own words (docs/skillschain.md, Part 06, section 8)."""
		from . import planner, skillchain, skills as skillsModule
		links = evidence.links
		if (self.chains is None or not links or evidence.followed or evidence.went is None
				or any(link.get("chain") != "compiled" for link in links)):
			return []
		said = " ".join(evidence.said.split())
		jobs = [link["job"] for link in links]
		parts = [" ".join(link.get("part", "").split()) for link in links]
		if (not said or any(job in skillchain._OWN_BUGS or job.startswith(skillchain.TOOL) or not job for job in jobs)
				or any(job in (planner.OTHER, planner.IF) for job in jobs)
				or any(not part or ";" in part or "{" in part or skillchain.leans(part) for part in parts)):
			return []
		scope, app = self._scopeFor(evidence)
		key = "chain:" + skillsModule._plain(said).strip()
		seen = self._countRun(key, evidence, "|".join(jobs) + "@" + app)
		if seen["written"] or seen["good"] < learnrules.MIN_REPEAT or seen["bad"]:
			return []
		if len(self.chains.learned()) >= learnrules.MAX_LEARNED or self._refused(said, said, key) or not self._roomFor(learned.CHAIN):
			return []
		made = []
		for number, (job, part) in enumerate(zip(jobs, parts), 1):
			link = skillchain.Link(f"step{number}", "", job, part)
			link.words = part
			made.append(link)
		chain = skillchain.Chain(learnedName(said, evidence.request, app, [planner.label(job) for job in jobs]).replace(
			"Learned skill", "Learned chain"), made, "", skillchain.LEARNED)
		chain.when = (skillsModule._plain(said).strip()[:skillsModule.PHRASE_CHARS],)
		chain.description = f"Kept by VisionClaw from a request of yours that went well {seen['good']} times."
		chain.said, chain.scope = (said,), scope
		chain.evidence, chain.made = learned.evidenceText(seen["good"], len(seen["days"])), learned.day(self.clock())
		stepsSaid = "; then ".join(parts)
		if not self._agreed(learned.CHAIN, f"a chain for \"{said}\" with these steps: {stepsSaid}.", ask, key):
			return []
		try:
			saved = self.chains.saveLearned(chain)
		except skillchain.ChainError as e:
			debuglog.log("learning", f"The learned chain for {said!r} was not kept: {e}")
			self.seen.mark(key)
			return []
		self.seen.mark(key)
		item = self._record(learned.CHAIN, f"For \"{said}\": {stepsSaid}.", "chains/learned", saved.slug, key, chain.evidence,
			list(seen["requests"]), app, said)
		return [(item, (
			f"VisionClaw kept this request as a chain of {len(made)} steps, because it went well {seen['good']} times: the next "
			"time you say the same words" + (f" in {app}" if app else "") + ", it is that chain, and every step that changes "
			"something still asks you. To hear it, say: show learned chains. To undo it, say: undo that."))]

	# --- Recall of learned instructions, and trust ---

	def promptLines(self, part):
		"""The learned instructions that go with one call of a part of the prompts: the most trusted first, at most
		PER_CALL (PER_CALL_SMALL for the very smallest models), never one the user's own instructions contradict, and
		none in a private place. What is given is written down for the request's trust."""
		try:
			if self.clock() - self._looked > PLACE_SECONDS:
				# Looked at again, without anything else of the request being reset.
				# What holds for the request that is running (self.private) is not changed by this look: a request
				# that began in a private place stays one where nothing is learned.
				self._looked = self.clock()
				try:
					self._privateNow = learnrules.privateReason(dict(self.place() or {}), self.never)
				except Exception as e:
					debuglog.error("learning", "Where the user is could not be read again; no learned instruction is given", e)
					self._privateNow = "the place could not be judged"
			if self.private or self._privateNow or self.levelNow() == learnrules.OFF:
				return []
			own = self.own() or ""
			lines = [line for line in self.lines.active(part) if not learned.contradicted(line, own)]
			if not lines:
				return []
			lines.sort(key=lambda line: -line.trust())
			limit = learnrules.PER_CALL_SMALL if self.small() else learnrules.PER_CALL
			chosen = [line.text for line in lines[:limit]]
			for text in chosen:
				self.given(learned.PROMPT, text)
			return chosen
		except Exception as e:
			debuglog.error("learning", "The learned instructions could not be read", e)
			return []

	def given(self, kind, ident):
		"""A learned thing was given with the request that is running: how the request goes is counted on it."""
		with self._lock:
			if (kind, ident) not in self._given:
				self._given.append((kind, ident))

	def givenNow(self):
		with self._lock:
			return list(self._given)

	def judge(self, went, categories=()):
		"""The request ended: count how it went on every learned thing it was given. One that became doubtful is set
		aside, never deleted: an instruction moves under "Set aside" in its file, a learned skill or chain is turned
		off, a memory from what the user did is moved to the folder aside. A learned skill or chain with which the same
		thing went wrong twice in a row is set aside too (learned.SAME_WRONG). went: True, False, or None, which counts
		nothing. categories: what went wrong in the request, errors.sort's categories in order. Returns what was set
		aside, as items; each is said once, with a later answer (asideText). Never a fault."""
		try:
			with self._lock:
				given, self._given = list(self._given), []
			if went is None or not given or self.frozen:
				return []
			category = next((str(c) for c in categories or () if c), "")
			aside = []
			texts = [ident for kind, ident in given if kind == learned.PROMPT]
			for line in self.lines.judge(texts, went):
				item = self.journal.find(kind=learned.PROMPT, ident=line.key) if line.key else None
				if item is not None:
					self.journal.update(item["id"], aside=True)
				aside.append(item or {"kind": learned.PROMPT, "text": line.text})
			idents = []
			for kind, ident in given:
				if kind == learned.PROMPT:
					continue
				item = self.journal.find(kind=kind, ident=ident)
				if item is not None:
					idents.append(item["id"])
			for item in self.journal.judge(idents, went, category):
				self._setAside(item)
				aside.append(item)
			if aside:
				debuglog.log("learning", "Set aside, because the requests they were given to went badly: "
					+ "; ".join(str(item.get("text")) for item in aside))
				self.writeInbox()
				if self.levelNow() != learnrules.QUIET:
					with self._lock:
						self.asideToTell = (self.asideToTell + [item for item in aside if item.get("kind") in learned.TOLD])[-MAX_ASIDE_TOLD:]
			return aside
		except Exception as e:
			debuglog.error("learning", "How the request went could not be counted on what was learned", e)
			return []

	def _setAside(self, item):
		kind, ident = item["kind"], item.get("ident") or ""
		if kind == learned.SKILL and self.skills is not None:
			self.skills.setLearnedOn(ident, False)
		elif kind == learned.CHAIN and self.chains is not None:
			self.chains.setLearnedOn(ident, False)
		elif kind == learned.SPELLING:
			self.spellings.setAside(ident)
		elif kind == learned.OBSERVED and self.memories is not None:
			try:
				source = self.memories.path(ident)
				target = os.path.join(self.folder, learned.ASIDE_FOLDER, os.path.basename(source))
				os.makedirs(os.path.dirname(target), exist_ok=True)
				os.replace(source, target)
				self.memories.writeIndex()
			except OSError as e:
				debuglog.error("learning", "A memory could not be set aside", e)

	# --- Undoing, forgetting, tidying ---

	def exists(self, item):
		"""Whether what an item of the list names is still where it was written; the user may have deleted it."""
		kind, ident = item["kind"], item.get("ident") or ""
		try:
			if kind in (learned.MEMORY, learned.OBSERVED):
				return self.memories is not None and (os.path.isfile(self.memories.path(ident)) or bool(item.get("aside")))
			if kind == learned.PROMPT:
				return self.lines.find(key=ident, text=item.get("text", "")) is not None
			if kind == learned.SKILL:
				return self.skills is not None and self.skills.getLearned(ident) is not None
			if kind == learned.CHAIN:
				return self.chains is not None and self.chains.getLearned(ident) is not None
			if kind == learned.SPELLING:
				return self.spellings.find(ident) is not None
		except Exception:
			return True
		return True

	def _dropPadLine(self, program, text):
		pad = self.pads.learning(program) if self.pads is not None else None
		if pad is None:
			return False
		kept = [note for note in pad.notes if note.text != text]
		if len(kept) == len(pad.notes):
			return False
		pad.notes = kept
		self.pads._write(pad)
		return True

	def _forgetItem(self, item, forGood=False, quiet=False):
		"""Take one learned thing away from where it was written, and from the list. forGood: it is never written
		again (the user said it was wrong). Returns whether something was taken away."""
		if item is None:
			return False
		kind, ident, key = item["kind"], item.get("ident") or "", item.get("key") or ""
		try:
			if kind in (learned.MEMORY, learned.OBSERVED) and self.memories is not None:
				if os.path.isfile(self.memories.path(ident)):
					self.memories.remove(ident)
					self.memories.writeIndex()
				aside = os.path.join(self.folder, learned.ASIDE_FOLDER, ident + ".md")
				if os.path.isfile(aside):
					os.remove(aside)
			elif kind == learned.PROMPT:
				self.lines.remove(key=ident, text=item.get("text", ""))
			elif kind == learned.SKILL and self.skills is not None:
				self.skills.removeLearned(ident)
			elif kind == learned.CHAIN and self.chains is not None:
				self.chains.removeLearned(ident)
			elif kind == learned.SPELLING:
				self.spellings.remove(ident)
			elif kind == learned.COMPUTER:
				self._dropPadLine(learned.COMPUTER_PAD, item.get("text", ""))
			elif kind == learned.PAD:
				self._dropPadLine(item.get("program") or ident, item.get("text", ""))
			elif kind == learned.LESSON and self.lessons is not None:
				text = item.get("text", "")
				self.lessons.forget(lambda lesson: lesson == text)
		except Exception as e:
			debuglog.error("learning", "A learned thing could not be taken away from where it was written", e)
		# Looked at again, not hoped for: a thing that is still where it was written stays on the list, so that it can be
		# found and tried again, and is not said to be forgotten.
		if self._stillWritten(item):
			debuglog.log("learning", f"Still where it was written after it was taken away: {item.get('text')!r}")
			return False
		self.journal.remove(item["id"])
		if key:
			if forGood:
				self.never.forget(key, item.get("text", ""))
			# What was seen starts again from nothing: it takes as much again before it is written again.
			self.seen.drop(key)
		if self.changes is not None:
			try:
				for change in self.changes.pending():
					if str(change.get("setting", "")).startswith("learn:") and change.get("id") == item["id"]:
						self.changes.markUndone(change)
			except Exception as e:
				debuglog.error("learning", "The list of changes could not be brought up to date", e)
		if not quiet:
			debuglog.log("learning", f"Forgotten{' for good' if forGood else ''}: {item.get('text')!r}")
		return True

	def _stillWritten(self, item):
		"""Whether a learned thing is still where it was written, looked at now. A kind that cannot be looked at is taken
		for gone (a lesson about a form), as before."""
		kind, ident, text = item["kind"], item.get("ident") or "", item.get("text", "")
		try:
			if kind in (learned.MEMORY, learned.OBSERVED) and self.memories is not None:
				return (os.path.isfile(self.memories.path(ident))
					or os.path.isfile(os.path.join(self.folder, learned.ASIDE_FOLDER, ident + ".md")))
			if kind == learned.PROMPT:
				return self.lines.find(key=item.get("key") or ident, text=text) is not None
			if kind == learned.SKILL and self.skills is not None:
				return any(found.slug == ident for found in self.skills.learned())
			if kind == learned.CHAIN and self.chains is not None:
				return any(found.slug == ident for found in self.chains.learned())
			if kind in (learned.COMPUTER, learned.PAD):
				pad = self.pads.learning(learned.COMPUTER_PAD if kind == learned.COMPUTER else (item.get("program") or ident))
				return pad is not None and any(note.text == text for note in pad.notes)
		except Exception as e:
			debuglog.error("learning", "A learned thing could not be looked at again after it was taken away", e)
		return False

	def _stuckText(self, items, forGood=False):
		"""What is said of things that are still where they were written."""
		return " ".join(
			f"{learned.KIND_SAID.get(item['kind'], item['kind']).capitalize()} could not be taken away from where it was written, "
			f"so it is still there: {item.get('text', '')}" for item in items) + (
			" Check that the disk is not full and the file is not open in a program that locks it, then say it again." if items else "")

	def undo(self, ident, forGood=False):
		"""Take away the learned thing with this id (as the list of changes holds it). Returns the sentence."""
		item = self.journal.get(ident)
		if item is None:
			return "That is no longer there: it was forgotten already."
		self.stuck = []
		if not self._forgetItem(item, forGood):
			self.stuck = [item]
			self.writeInbox()
			return self._stuckText([item], forGood)
		self.writeInbox()
		return self._forgotText(item, forGood)

	@staticmethod
	def _forgotText(item, forGood=False):
		said = f"VisionClaw forgot {learned.KIND_SAID.get(item['kind'], item['kind'])} it had written by itself: {item['text']}"
		return said + (" It will not write that again." if forGood else "")

	def wrong(self):
		"""The user says that what VisionClaw just told them it noticed is wrong: it is forgotten for good."""
		items = [self.journal.get(ident) for ident in self.lastTold]
		items = [item for item in items if item is not None]
		if not items or self.clock() - self.toldAt > TOLD_SECONDS:
			return ""
		self.stuck = []
		gone = []
		for item in items:
			(gone if self._forgetItem(item, forGood=True) else self.stuck).append(item)
		self.lastTold = [item["id"] for item in self.stuck]
		self.writeInbox()
		return " ".join([self._forgotText(item, True) for item in gone] + ([self._stuckText(self.stuck, True)] if self.stuck else []))

	def last(self):
		"""The newest thing the user was told about that is still there, or None."""
		return next((item for item in self.journal.all() if not item.get("silent")), None) or next(iter(self.journal.all()), None)

	def about(self, words):
		"""The learned things a few words are about: those whose text, key, program or requests have every telling
		word of them."""
		wanted = learnrules.words(words)
		if not wanted:
			return []
		found = []
		for item in self.journal.all():
			have = learnrules.words(" ".join([item.get("text", ""), item.get("key", ""), item.get("program", ""),
				item.get("ident", "")] + list(item.get("requests") or ())))
			if wanted <= have:
				found.append(item)
		return found

	def forget(self, items, forGood=False):
		"""Take things away. Returns how many went, as looked at afterwards; the ones that are still where they were
		written are in self.stuck, and stay on the list."""
		self.stuck = []
		gone = 0
		for item in items:
			if self._forgetItem(item, forGood):
				gone += 1
			else:
				self.stuck.append(item)
		self.writeInbox()
		return gone

	def forgetAll(self):
		"""Everything VisionClaw wrote by itself goes, and what it had seen so far. The user's own memories, skills,
		chains, instructions and scratchpad lines stay, and so does the list of where nothing is learned."""
		items = self.journal.all()
		self.stuck = []
		for item in items:
			if not self._forgetItem(item, quiet=True):
				self.stuck.append(item)

		def sweep(label, found, remove):
			for one in found:
				try:
					remove(one)
				except Exception as e:
					debuglog.error("learning", f"A learned {label} could not be taken away", e)

		sweep("instruction", self.lines.all(), lambda line: self.lines.remove(key=line.key, text=line.text))
		if self.skills is not None:
			sweep("skill", self.skills.learned(), lambda skill: self.skills.removeLearned(skill.slug))
		if self.chains is not None:
			sweep("chain", self.chains.learned(), lambda chain: self.chains.removeLearned(chain.slug))
		# Looked at again: what is still there is not said to be forgotten, and the list keeps it.
		for line in self.lines.all():
			if not any(item.get("kind") == learned.PROMPT and item.get("text") == line.text for item in self.stuck):
				self.stuck.append({"kind": learned.PROMPT, "text": line.text})
		for kept, kind in ((self.skills, learned.SKILL), (self.chains, learned.CHAIN)):
			for found in (kept.learned() if kept is not None else ()):
				self.stuck.append({"kind": kind, "text": found.slug})
		if not self.stuck:
			self.seen.clear()
			self.journal.clear()
		self.writeInbox()
		gone = len(items) - sum(1 for item in self.stuck if item.get("id"))
		debuglog.log("learning", f"Everything learned by itself was forgotten: {gone} of {len(items)} things, {len(self.stuck)} left.")
		return gone

	def _trimIfOver(self):
		try:
			if any(len(self.lines.active(part)) > learnrules.PROMPT_LINES for part in {line.part for line in self.lines.active()}):
				self.tidy()
		except Exception as e:
			debuglog.error("learning", "The learned instructions could not be trimmed", e)

	def tidy(self):
		"""Tidy what was learned: things of the list that are no longer where they were written leave the list; two
		that say the same are one; where there are more learned instructions, skills or chains than are kept, the
		least trusted go first. Returns what was done, in sentences. Plain code only; nothing runs on a timer."""
		done = []
		stale = [item for item in self.journal.all() if not self.exists(item)]
		for item in stale:
			self.journal.remove(item["id"])
		if stale:
			done.append(f"{len(stale)} thing{'' if len(stale) == 1 else 's'} you had deleted yourself left the list.")
		seenTexts, doubles = set(), []
		for item in reversed(self.journal.all()):
			mark = (item["kind"], " ".join(item["text"].lower().split()))
			if mark in seenTexts:
				doubles.append(item)
			seenTexts.add(mark)
		for item in doubles:
			self.journal.remove(item["id"])
		if doubles:
			done.append(f"{len(doubles)} that said the same as another became one.")
		gone = self.lines.trim()
		for line in gone:
			item = self.journal.find(kind=learned.PROMPT, ident=line.key) if line.key else None
			if item is not None:
				self.journal.remove(item["id"])
		if gone:
			done.append(
				f"There were more instructions for answers than the {learnrules.PROMPT_LINES} that are kept, so the "
				f"{len(gone)} least trusted {'was' if len(gone) == 1 else 'were'} taken away: " + " ".join(line.text for line in gone))
		for kind, library in ((learned.SKILL, self.skills), (learned.CHAIN, self.chains)):
			if library is None:
				continue
			kept = library.learned()
			over = len(kept) - learnrules.MAX_LEARNED
			if over > 0:
				def trustOf(thing):
					item = self.journal.find(kind=kind, ident=thing.slug) or {}
					return learnrules.trust(int(item.get("good", 0)), int(item.get("bad", 0)))
				for thing in sorted(kept, key=trustOf)[:over]:
					library.removeLearned(thing.slug)
					item = self.journal.find(kind=kind, ident=thing.slug)
					if item is not None:
						self.journal.remove(item["id"])
				done.append(f"The {over} least trusted learned {kind}{'' if over == 1 else 's'} {'was' if over == 1 else 'were'} taken away.")
		self.writeInbox()
		if done:
			debuglog.log("learning", "Tidied: " + " ".join(done))
		return " ".join(done)

	# --- Saying it ---

	def writeInbox(self):
		"""INBOX.md, made again from the list. A file that cannot be written is no fault."""
		try:
			os.makedirs(self.folder, exist_ok=True)
			text = learned.inboxText(self.journal.all(), self.never.text())
			safewrite.writeText(os.path.join(self.folder, learned.INBOX_FILE), text, encoding="utf-8", newline="\n")
		except OSError as e:
			debuglog.error("learning", "The inbox of what was learned could not be written", e)

	def levelText(self):
		now = self.levelNow()
		return (f"How much VisionClaw learns by itself is set to: {learnrules.LEVEL_NAMES[now]}. "
			"To change it, say: learn quietly, ask me before you learn, stop learning by yourself, or learn by yourself and tell me.")

	def infoText(self, about="", today=False):
		"""What VisionClaw learned by itself, as the user hears it: what it told them about, each thing whole, the
		newest first; then how many lines it wrote silently, which the inbox has each."""
		items = self.journal.all()
		if about:
			items = self.about(about)
		if today:
			now = learned.day(self.clock())
			items = [item for item in items if learned.day(item.get("made", 0)) == now]
		shown = [item for item in items if item["kind"] in learned.TOLD]
		quiet = [item for item in items if item["kind"] not in learned.TOLD]
		what = (f" about {about}" if about else "") + (" today" if today else "")
		if not items:
			off = " Learning by itself is turned off." if self.levelNow() == learnrules.OFF else ""
			return (f"VisionClaw has learned nothing by itself{what}.{off} What you asked it to remember is not counted here; "
				"for that, say: what do you remember.")
		lines = []
		if shown:
			lines.append(f"VisionClaw learned {len(shown)} thing{'' if len(shown) == 1 else 's'} by itself{what}, the newest first:")
			lines += [f"{number}. {learned.itemText(item)}" for number, item in enumerate(shown, 1)]
		if quiet and (about or len(quiet) <= 5):
			lines.append(f"It also wrote {len(quiet)} line{'' if len(quiet) == 1 else 's'} silently{what}:")
			lines += [learned.itemText(item) for item in quiet]
		elif quiet:
			lines.append(
				f"It also wrote {len(quiet)} lines silently{what}, on scratchpads and as lessons about forms. This is a count, "
				"not the lines: each one is in the file INBOX.md in the folder learned of VisionClaw's data, and to hear those "
				"about one thing, say: what did you learn about, and a word.")
		lines.append("To take the newest away, say: undo that. To forget one, say: forget what you learned about, and a word of it.")
		never = self.never.text()
		if never:
			lines.append(never)
		return "\n".join(lines)

	def learnedText(self, kind):
		"""The learned skills, or the learned chains, as the user hears them."""
		library = self.skills if kind == learned.SKILL else self.chains
		things = library.learned() if library is not None else []
		if not things:
			return f"VisionClaw has learned no {kind}s by itself."
		from . import planner
		lines = [f"VisionClaw has learned {len(things)} {kind}{'' if len(things) == 1 else 's'} by itself. Each is used only "
			"when you say the very same words again, and every step that changes something still asks you."]
		for number, thing in enumerate(things, 1):
			steps = ([planner.label(recipe) for recipe, _words in thing.steps] if kind == learned.SKILL
				else [link.words or planner.label(link.job()) for link in thing.links])
			item = self.journal.find(kind=kind, ident=thing.slug) or {}
			used = int(item.get("good", 0)) + int(item.get("bad", 0))
			lines.append(
				f"{number}. For \"{'; '.join(thing.said) or thing.name}\": " + "; then ".join(steps) + "."
				+ (f" Learned {thing.evidence}." if thing.evidence else "")
				+ (f" Used {used} time{'' if used == 1 else 's'} since, {int(item.get('good', 0))} went well." if used else "")
				+ ("" if thing.on else " Set aside: it is not used."))
		lines.append(f"To make one your own, say: keep that {kind}. To remove one, say: delete that learned {kind}.")
		return "\n".join(lines)


def startUp(folder, clock=time.time):
	"""The curator for a data folder. Nothing is read or written until it is used."""
	return Curator(folder, clock)
