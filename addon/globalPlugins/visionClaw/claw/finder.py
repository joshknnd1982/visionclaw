# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Which of the user's own things a request means: a program or game Goose wrote, an NVDA add-on VisionClaw made, or a command that was worked out before.

Found inside NVDA on 2026-12-24: "run my step distance calculator program" worked only with the project's whole name, and "run my walking program", "run the program" and "run it" led nowhere. The
owner: "it must look for the needed program to run", "this must work whether running a program, command, building something like a program, game, nvda addon", and "across nvda+alt+c, nvda+alt+q,
among other visionclaw commands. make visionclaw plus goose a smart and accurate generalizer."

So nobody has to know a thing's name. It is found by its name, by the words it was asked for with, and by what it tells (claw/purpose.py), all of which is read from what is really there. What is found
is written into the request in place of the user's words for it ("run my Step distance calculator program"), and everything that reads a request after that reads it as if the whole name had been
said. Plain code only, no model: every word that tells something must fit, else nothing is found and the request is left to what it was before. Where two things fit equally well, the user is asked.
No NVDA imports.
"""
import re
import time

PROGRAM, ADDON, COMMAND = "program", "addon", "command"
# How long after a program was written, changed or run "it" still means that program, unless something else was asked for in between.
SOON = 1800

# Words that say nothing about which thing is meant.
_STOP = frozenset((
	"a an the my our your his her i me we us you it its he she they them is are was were be been am do does did done have has had can could will would shall should may might must to of in on at by for from with "
	"without and or but so if then than that this these those which who whom what when where how why much many some any all each every no not only also too again well just now please ok okay "
	"say says said tell tells told show shows showed shown give gives gave make makes made write writes wrote written speak speaks read reads get gets let lets put puts ask asks asked want wants use uses used "
	"new old little small big own other latest newest last first current whole finished nice good simple python java rust go window windows program programs app application goose visionclaw nvda thing things "
	"once more powershell terminal console prompt cmd line").split())
# What a program is, said by what it does: they need not fit where another word does ("my step counter" is the Step distance calculator), and alone they fit only by a name.
_SOFT = frozenset("calculator counter timer player tracker converter maker helper reminder list reader checker finder trainer manager viewer editor generator watcher keeper planner diary log announcer".split())
_PROGRAMS = "program programme app application game quiz script tool utility project website webpage page thing one".split()
_ADDONS = ("add-on", "addon", "add-ons", "addons")
_COMMANDS = ("command",)
_NOUNS = {**dict.fromkeys(_PROGRAMS, PROGRAM), **dict.fromkeys(_ADDONS, ADDON), **dict.fromkeys(_COMMANDS, COMMAND)}
# Nouns that tell something themselves: "my game" is the one of the things that is a game.
_TELLING = ("game", "quiz")
# Where the words for a thing end.
_ENDS = frozenset((
	"to so that which who and or but in on at of for from with about into onto as is are was should must needs need does doesn't dont don't can can't cannot could would will won't when while because "
	"again please now once right it always still never often sometimes closes crashes stops says talk talks speak speaks say show shows run runs work works accessible an a the my louder faster into").split())
# Names of everyday programs and places of Windows: without a word such as "program" they are meant, and not a thing of the user's with such a word in its name.
_WINDOWS_OWN = frozenset((
	"calculator calendar camera clock mail photos paint notepad store settings weather maps music videos pictures documents downloads desktop terminal word excel outlook powerpoint edge chrome firefox "
	"explorer teams onedrive onenote news phone xbox recorder").split())

_RUN = r"(?:run|execute|start(?: up)?|launch|play|try(?: out)?|test|fire up)"
_WORDS = re.compile(r"[\w+#'’-]+")
_DET = re.compile(r"\b(?P<det>my|our|the|that|this)\s+(?=[\w])", re.IGNORECASE)
_LEAD = r"^(?:(?:and|now|then|also|ok|okay|please|next|so|(?:can|could|would|will) you)[\s,]+)*"
# "Run it", "make it say the miles too", "give it a reset button", "put a button in it".
_IT = re.compile(
	_LEAD + r"(?P<verb>run|execute|start(?: up)?|launch|play|try(?: out)?|test|open|compile|recompile|rebuild|build|make|turn|convert|give|change|fix|correct|debug|improve|let|have|get|put|publish|rewrite|translate|teach|extend|speed up|slow down)"
	# "This window" and "that document" are other things: this and that stand alone, or before what the program is to become.
	r"\s+(?P<it>it\b|(?:that|this)(?=\W*$|\s+(?:again|now|please|for me|an? (?:finished |single )?(?:exe|installer|program))\b))", re.IGNORECASE)
_TO_IT = re.compile(_LEAD + r"(?:add|put|include|build)\b.+?\b(?:to|in|into|inside)\s+(?P<it>it|that|this)$", re.IGNORECASE)
# "Make it louder" and "make it faster" are about speech as often as about the program, "make it a Word document" and "put it back" about something else.
_NOT_IT = re.compile(
	r"^\W*(?:(?:a (?:bit|little) )?(?:louder|quieter|faster|slower|softer|higher|lower|bigger|smaller|shorter|longer|stop|private|public)\W*$|back\b|shut up\b|stop (?:talking|speaking|reading|saying)\b"
	r"|(?:into |in |as )?(?:an? |the |my )?(?:\w+ ){0,2}(?:documents?|spreadsheets?|presentations?|e-?mails?|lists?|tables?|chats?|poems?|stor(?:y|ies)|letters?|pdf|csv|word|excel|powerpoint|outlook|wordpad|notepad|markdown|libreoffice)\b"
	r"|.*\b(?:punctuation|nvda|braille|speech rate|pitch|synthesi[sz]er)\b)", re.IGNORECASE)
# "Run the program": the one worked on last. "Open the app" may be any app.
_BARE = re.compile(rf"{_LEAD}(?:{_RUN}\s+(?P<one>(?:my|the|that|this)\s+(?:program|app|application|game|quiz|script|tool))|(?:open|show me)\s+(?P<two>(?:my|that|this)\s+(?:program|game|quiz)))(?:\s+(?:again|now|please|for me|once more))*$", re.IGNORECASE)

_CHANGES = r"(?:change|make|let|have|get|add|put|give|fix|correct|repair|debug|improve|extend|rewrite|update|teach|remove .+ from|take .+ (?:out of|from)|translate|speed up|slow down)"
_NOT_CHANGED = re.compile(r"\b(?:how|what|which|why|who|when) (?:do|does|did|is|are|can|to)\b|^(?:make|write|build|create) (?:me )?(?:a|an|another)\b", re.IGNORECASE)

_state = {"things": (), "just": None}


class Thing:
	"""One thing of the user's. name: as it is called. kind: PROGRAM, ADDON or COMMAND. asked: the words it was asked for with. about: what it is given and tells. data: what the caller needs to use it."""

	__slots__ = ("name", "kind", "asked", "data", "named", "told")

	def __init__(self, name, kind=PROGRAM, asked=(), about="", data=None):
		self.name, self.kind, self.asked, self.data = str(name), kind, tuple(str(text) for text in asked if text), data
		self.named = frozenset(stem(word) for word in _WORDS.findall(self.name.lower()) if word not in _STOP)
		self.told = self.named | frozenset(stem(word) for text in (*self.asked, str(about or "")) for word in _WORDS.findall(text.lower()) if word not in _STOP)


def stem(word):
	"""A word without its ending, the same for "walk", "walking" and "walker". Only for comparing."""
	word = re.sub(r"['’]s?$", "", word.lower())
	while True:
		for ending in ("ations", "ation", "ators", "ator", "ings", "ing", "ies", "ied", "ers", "ors", "er", "or", "ed", "ate", "es", "ly", "s", "e"):
			if word.endswith(ending) and len(word) - len(ending) >= 3 and not (ending == "s" and word.endswith("ss")):
				word = word[:-len(ending)] + ("y" if ending in ("ies", "ied") else "")
				break
		else:
			# "Running" and "run", "stopped" and "stop".
			return word[:-1] if len(word) > 3 and word[-1] == word[-2] and word[-1] not in "aeiouls" else word


def setThings(things):
	"""What is there now, the one used last first (goosebridge.refresh, before every request)."""
	_state["things"] = tuple(things)


def things(kind=PROGRAM):
	return [thing for thing in _state["things"] if thing.kind == kind]


def went(on, clock=time.monotonic):
	"""Told at the end of every request: whether it wrote, changed, built or ran a program, so that "it" in the next one means that program."""
	_state["just"] = clock() if on else None


def just(clock=time.monotonic):
	return _state["just"] is not None and clock() - _state["just"] < SOON


class Found:
	"""What a request means: things (one, or several that fit equally well), and where in the text the user's words for it stand. noun: the word for what it is, as said, or ""."""

	__slots__ = ("things", "start", "end", "noun")

	def __init__(self, things, start, end, noun=""):
		self.things, self.start, self.end, self.noun = things, start, end, noun


def _fitting(words, kind, noun, det, qualified):
	"""The things of a kind these words fit, the best only."""
	telling = [word for word in words if word not in _STOP]
	hard, soft = [stem(word) for word in telling if word not in _SOFT], [stem(word) for word in telling if word in _SOFT]
	if noun in _TELLING and not telling:
		hard = [stem(noun)]
	if not hard and not soft:
		return []
	whole = " ".join(word for word in words if word not in ("new", "old", "own"))
	# "The calculator app" and "my mail" are Windows' own; "my calculator" is the user's where one is there.
	if kind != COMMAND and whole in _WINDOWS_OWN and (det not in ("my", "our") or not noun and not soft):
		return []
	if not noun and det not in ("my", "our") and len(hard) + len(soft) < 2:
		return []  # without a word such as "program", one word says too little
	found = []
	for thing in things(kind):
		where = thing.told if noun else thing.named
		hits = [word for word in hard if word in where]
		if hard:
			fits = len(hits) == len(hard) or qualified and hits and len(hits) * 5 >= len(hard) * 3
			if soft and not noun and det not in ("my", "our"):
				fits = fits and all(word in thing.named for word in soft)
		else:
			fits = all(word in thing.named for word in soft)
		if fits:
			# What stands in its name counts most, then how much of what was said fits.
			found.append((sum(word in thing.named for word in hard + soft) * 2 + sum(word in thing.told for word in soft) + len(hits), thing))
	if not found:
		return []
	best = max(score for score, _thing in found)
	chosen = [thing for score, thing in found if score == best]
	if len(chosen) > 1 and len({re.sub(r"\s+\d+$", "", thing.name).lower() for thing in chosen}) == 1:
		# The same program written anew, each with the next number: the newest is meant.
		chosen = [max(chosen, key=lambda thing: int((re.search(r"\s(\d+)$", thing.name) or [0, 1])[1]))]
	return chosen


def find(text, kinds=(PROGRAM, ADDON, COMMAND)):
	"""The thing of the user's that a request speaks of, as Found, or None. A thing whose whole name stands there is left as it is."""
	text = str(text or "")
	it = _IT.match(text) or _TO_IT.match(text)
	recent = things(PROGRAM)
	if PROGRAM in kinds and recent:
		after = text[it.end("it"):] if it else ""
		if it and just() and not _NOT_IT.match(after) and not (it.groupdict().get("verb") or "").lower() == "put" or it and just() and re.search(r"\bgit\s?hub\b|\bwindow\b", after, re.IGNORECASE):
			return Found(recent[:1], it.start("it"), it.end("it"), "program")
		bare = _BARE.match(text)
		group = "one" if bare and bare.group("one") else "two"
		det, noun = (bare.group(group).split()[0].lower(), bare.group(group).split()[-1].lower()) if bare else ("", "")
		# "Start the game" is as often the game in front; the user's own is meant by "my game", or right after it was written.
		if bare and (noun in ("program", "script") or det == "my" or just()):
			games = _fitting([], PROGRAM, noun, "my", False) if noun in _TELLING else []
			return Found(games or recent[:1], bare.start(group), bare.end(group), "program")
	for start in _DET.finditer(text):
		det, words, end, noun = start.group("det").lower(), [], start.end(), ""
		for word in _WORDS.finditer(text, start.end()):
			low = word.group().lower().replace("’", "'")
			if re.search(r"[^\s]", text[end:word.start()]) and words or len(words) > 5:
				break  # a comma or another mark: the words for the thing are over
			if low in _NOUNS and (words or low not in ("page", "one", "list")):
				noun, end = low, word.end()
				break
			if low in _ENDS:
				break
			words.append(low)
			end = word.end()
		if not words and not noun:
			continue
		if any(re.match(rf"{re.escape(thing.name)}(?!\w)", text[start.end():], re.IGNORECASE) for thing in _state["things"] if thing.kind != COMMAND):
			return None  # it is named already
		kind = _NOUNS.get(noun, PROGRAM)
		qualified = False
		if noun and not [word for word in words if word not in _STOP]:
			# "The program that says how far I walk", "my add-on for the time": what tells it stands behind.
			behind = re.match(r"\s+(?:for|about|with|of|that|which|to|where)\s+(?P<rest>[^,.;:!?]+)", text[end:], re.IGNORECASE)
			if behind and _qualifies(noun, behind.group("rest"), kind):
				rest, stop = _qualifies(noun, behind.group("rest"), kind)
				words, qualified, end = rest, True, end + behind.start("rest") + stop
		if kind not in kinds:
			continue
		if not [word for word in words if word not in _STOP] or kind == COMMAND and (det == "this" or text[end:].lstrip().startswith(":")):
			continue  # "this game", "the game skill": nothing says which; "run this command: ..." brings its own
		fitting = _fitting(words, kind, noun, det, qualified)
		if fitting:
			return Found(fitting, start.start(), end, noun)
	return None


def _qualifies(noun, rest, kind):
	"""How many of the words behind a noun belong to it: "for my plants", and not "say the seconds as well" of "make my add-on for the time say the seconds as well". (words, where they end), or None."""
	taken, stop, hit, at = [], 0, 0, 0
	known = frozenset().union(*(thing.told for thing in things(kind))) if things(kind) else frozenset()
	for word in _WORDS.finditer(rest):
		low = word.group().lower().replace("’", "'")
		at += 1
		if at > 14:
			break
		taken.append(low)
		if low not in _STOP and stem(low) in known:
			hit, stop = len(taken), word.end()
	if not hit:
		return None
	# Up to the last word that says something of a thing that is there; what follows is what is wanted of it. Where the rest is all of the request, all of it counts.
	verb = re.search(r"\b(?:say|show|tell|use|speak|play|have|be|do|count|work|read|also)\b", rest[stop:], re.IGNORECASE)
	return (taken[:hit], stop) if verb else (taken, len(rest.rstrip()))


def whole(text):
	"""A request with the whole name of the one thing it means in place of the user's words for it, or as it is. "my" goes before it: that is how every other part of VisionClaw knows a thing of the user's."""
	found = find(text, (PROGRAM,))
	return text if found is None else named(text, found, found.things[0])


def named(text, found, thing):
	noun = found.noun if found.noun not in ("", "one", "thing", "game", "quiz", "tool", "utility") else "program"
	return f"{text[:found.start]}my {thing.name} {noun}{text[found.end:]}"


def several(text):
	"""The names of the programs a request fits equally well, or ()."""
	found = find(text, (PROGRAM,))
	return tuple(thing.name for thing in found.things) if found is not None and len(found.things) > 1 else ()


def command(text):
	"""The command worked out before that is to be run once more ("run the ip address command again"), as a list of Things, or None."""
	if not re.match(_LEAD + rf"(?:{_RUN}|do|repeat|redo|use)\b", str(text or ""), re.IGNORECASE):
		return None
	found = find(text, (COMMAND,))
	return found.things if found is not None else None


def addon(text):
	"""The add-on VisionClaw made that a request wants changed ("change my time add-on so that it says the date too"), as a list of Things, or None."""
	text = str(text or "").strip()
	if _NOT_CHANGED.search(text) or not re.match(_LEAD + rf"(?:{_CHANGES}\b|(?:my|the|our)\s+.*\badd-?on\s+(?:should|must|needs?|does ?n[o']t|won'?t|says the wrong|is (?:too|wrong|broken))\b)", text, re.IGNORECASE):
		return None
	if not re.search(r"\badd-?on\b", text, re.IGNORECASE):
		return None
	for thing in things(ADDON):
		if re.search(rf"\b{re.escape(thing.name)}\b", text, re.IGNORECASE):
			return [thing]
	found = find(text, (ADDON,))
	return found.things if found is not None else None
