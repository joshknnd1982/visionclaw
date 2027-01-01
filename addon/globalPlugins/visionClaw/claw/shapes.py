# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - narrowing what a model may write. A small model that is asked for the id of a setting writes
# the setting's description, or a word that only sounds like an id. Here plain code reads what the step before
# found and turns it into the only answers that are allowed: the ids that were found, the names that were
# listed, on or off, the options of a setting, or a number. The engine then lets the model write nothing else.
# Also for the very smallest models: noticing an answer that only repeats the question, and answering a
# question with a line of what was looked up instead of with a sentence of the model's own.
# No NVDA dependencies.

import os
import re

from . import host
from . import task as taskModule
from . import verify
from .memory import _COMMON, _WORD, stem, words

IDS, NAMES, VALUE, FIELDS = "ids", "names", "value", "fields"
# (tool, field): (the tool whose result holds the allowed answers, what to take from it, and for a value the
# field that says which line is meant).
SOURCES = {
	("set_setting", "setting"): ("find_setting", IDS),
	("set_setting", "value"): ("find_setting", VALUE, "setting"),
	("run_command", "command"): ("find_command", IDS),
	("inspect_nvda", "name"): ("find_nvda", IDS),
	("click_item", "item"): ("list_items", NAMES),
	("drag_item", "item"): ("list_items", NAMES),
	("go_to_item", "item"): ("list_items", NAMES),
	("fill_field", "field"): ("list_items", FIELDS),
	("show_skill", "skill"): ("list_skills", NAMES),
	("manage_skill", "skill"): ("list_skills", NAMES),
	("open_thing", "thing"): ("find_thing", IDS),
	("window_action", "window"): ("list_windows", NAMES),
}
# Fields for which one found thing is taken without asking a model. It is what the user named only where it was found by
# the user's own words: open_thing's check before the step holds it against them otherwise (computertools.thingChecked),
# since after a search that found nothing a model writes the words of the next search.
ONLY_ONE = frozenset((("open_thing", "thing"),))
MAX_CHOICES = 30
NUMBER_PATTERN = "^[+-]?[0-9]{1,4}$"
_ID = re.compile(r"^(\S{1,120}): ")
_NUMBERED = re.compile(r"^\d{1,3}\. (.+)$")
# Words of a question that say nothing about what is asked.
_ASKING = frozenset((
	"page", "say", "says", "said", "about", "tell", "website", "site", "window", "screen", "show", "shows", "find",
	"know", "read", "text", "give", "much", "many", "where", "who", "whom", "there", "thing", "something",
	"web", "search", "look", "internet", "online", "google",
))
MAX_PICKED = 8
# Tools whose result is told as it is, because it already is the answer: what the vision model saw, or the
# text that was asked to be read.
AS_IS = ("look", "read_text")


def _lines(result):
	lines = [line.strip() for line in (result or "").splitlines() if line.strip()]
	# A result that was cut off ends in a line that is not whole.
	if lines and "[cut]" in lines[-1]:
		lines.pop()
	return lines


def idsIn(result):
	"""The ids a result lists, one at the start of each line: "speech.rate: Speech rate. Now: 50." """
	found = []
	for line in _lines(result):
		hit = _ID.match(line)
		if not hit:
			# A line that does not start with an id: this is not a list of ids, or not only one. Nothing is
			# narrowed then, because a list with one id missing would shut the right answer out.
			return []
		if hit.group(1) not in found:
			found.append(hit.group(1))
	return found if len(found) <= MAX_CHOICES else []


def namesIn(result):
	"""The names a result lists in numbered lines: "2. New Game button"."""
	found = []
	for line in _lines(result):
		hit = _NUMBERED.match(line)
		if hit and hit.group(1).strip() not in found:
			found.append(hit.group(1).strip())
	# A list too long to offer whole is not narrowed: the right name might be among those left out.
	return found if len(found) <= MAX_CHOICES else []


# A field as list_items names it on a web page (webtools.pageItems): an edit field, or a combo box with the option it shows.
_FIELD_LINE = re.compile(r"(?:^| )(?:edit field|combo box)(?:, .*| with no name)?$")


def fieldNamesIn(result):
	"""The fields a result lists in numbered lines, for a tool that types into one: only the edit fields and combo boxes,
	so that a model cannot answer with a button or a link (found inside NVDA on 2026-12-05: "Search button" was chosen to
	type into). Where none is a field, as in a window's picture, every name, as namesIn gives them."""
	found = []
	for line in _lines(result):
		hit = _NUMBERED.match(line)
		if hit and _FIELD_LINE.search(hit.group(1).strip()) and hit.group(1).strip() not in found:
			found.append(hit.group(1).strip())
	return found[:MAX_CHOICES] if found else namesIn(result)


def lineOf(result, ident):
	return next((line for line in _lines(result) if line.startswith(f"{ident}: ")), None)


def valueShape(line):
	"""What a setting's new value may be, from the line that says what is allowed for it."""
	allowed = line.split("Allowed:", 1)[1] if "Allowed:" in line else line
	if re.search(r"\bon or off\b", allowed.lower()):
		return {"enum": ["on", "off"]}
	hit = re.search(r"one of: (.+)", allowed)
	if hit:
		options = [option.strip().rstrip(".").strip() for option in hit.group(1).split(",")]
		options = [option for option in options if option]
		return {"enum": options[:MAX_CHOICES]} if options else {}
	if "a number from" in allowed.lower():
		return {"pattern": NUMBER_PATTERN}
	return {}


def _source(steps, index, toolName):
	for step in reversed(steps[:index]):
		if step.tool == toolName and step.status == taskModule.STEP_DONE:
			return step.result
	return None


def shapes(toolName, fields, steps, index, form=None):
	"""For the fields of a tool that is about to be filled in: what each may be, where the results so far
	say it. {field: {"enum": [...]}} or {field: {"pattern": ...}}. A field that is not narrowed is left out."""
	form = form or {}
	found = {}
	for name in fields:
		source = SOURCES.get((toolName, name))
		result = _source(steps, index, source[0]) if source else None
		if not result:
			continue
		if source[1] == IDS:
			choices = idsIn(result)
			if choices:
				found[name] = {"enum": choices}
		elif source[1] in (NAMES, FIELDS):
			choices = namesIn(result) if source[1] == NAMES else fieldNamesIn(result)
			if choices:
				found[name] = {"enum": choices}
		else:
			ids = idsIn(result)
			chosen = form.get(source[2]) or (ids[0] if len(ids) == 1 else None)
			line = lineOf(result, chosen) if chosen else None
			shape = valueShape(line) if line else {}
			if shape:
				found[name] = shape
	return found


def _plain(text):
	return " ".join(re.findall(r"[a-z0-9]+", str(text or "").lower()))


# --- What the user's own words already say ---

_UP = re.compile(r"\b(faster|quicker|louder|higher|more|up|increase|raise|bigger)\b")
_DOWN = re.compile(r"\b(slower|quieter|softer|lower|less|down|decrease|reduce|smaller)\b")
_MUCH = re.compile(r"\b(much|a lot|lots|far|way)\b")
_TINY = re.compile(r"\b(slightly|a tiny bit|a touch|a hair)\b")
_OFF = re.compile(r"\b(off|disable[sd]?|stop|don'?t|do not|no longer|without|never|mute|silence)\b")
_ON = re.compile(
	r"\b(turn|switch)(s|ed|ing)? (it |this |that |(the |my )?\w+ ){0,3}on\b|\benable[sd]?\b|\bactivate[sd]?\b"
	r"|\bstart (speaking|saying|reading|announcing|echoing)\b")
_DIRECTION = re.compile(r"\b(left|right|up|down)(wards?)?\b")
# In a drag two things are named: the one that is dragged, then the one it is dropped on.
_SECOND = {("drag_item", "to"): "list_items"}


def numberSaid(text):
	"""The new value of a number, where the user's words give it: "to 70" is 70, "a little faster" is +10,
	"much quieter" is -25, "by 5" with a direction is that much. None where the words do not say."""
	text = (text or "").lower()
	exact = re.search(r"\b(?:to|at)\s+(\d{1,4})\b", text)
	if exact:
		return exact.group(1)
	up, down = bool(_UP.search(text)), bool(_DOWN.search(text))
	if up == down:
		share = re.search(r"\b(\d{1,4})\s*(percent|%)", text)
		return share.group(1) if share else None
	by = re.search(r"\bby\s+(\d{1,4})\b", text)
	amount = by.group(1) if by else "25" if _MUCH.search(text) else "5" if _TINY.search(text) else "10"
	return ("+" if up else "-") + amount


def onOffSaid(text):
	"""On or off, where the user's words say one of them and not the other. "On" alone is not enough:
	"the beep on capitals" does not ask for anything to be turned on."""
	text = (text or "").lower()
	off, on = bool(_OFF.search(text)), bool(_ON.search(text))
	if off != on:
		return "off" if off else "on"
	return None


def optionSaid(text, options):
	"""The one option the user's words set something to: "to all", "at most", or the last word."""
	text = " ".join((text or "").lower().split()).rstrip(" .!")
	hits = [option for option in options if re.search(rf"\b(to|at|as)\s+(the\s+)?{re.escape(str(option).lower())}\b", text)
		or text.endswith(" " + str(option).lower())]
	return hits[0] if len(hits) == 1 else None


def namesSaid(text, names):
	"""The listed names that the user's words say in full, in the order they are said. Where two overlap,
	the longer is meant."""
	said = f" {_plain(text)} "
	spans = []
	for name in names:
		plain = _plain(name)
		at = said.find(f" {plain} ") if len(plain) >= 2 else -1
		if at >= 0:
			spans.append((at, at + len(plain), name))
	spans.sort(key=lambda span: (span[0], -(span[1] - span[0])))
	found, end = [], -1
	for start, stop, name in spans:
		if start >= end:
			found.append(name)
			end = stop
	return found


# Keys the user names after "press": each a key, or keys joined by plus, as NVDA names them. Found inside NVDA on
# 2026-12-01: "press alt+e, then p" was filled in by the model as "alt+e" alone, and the Edit menu was left open.
_PRESS = re.compile(r"^\W*(?:please\s+)?(?:press|hit|push|tap)\s+(?:the\s+)?(?P<keys>.+?)[\s.!]*$", re.IGNORECASE)
_PRESS_JOIN = re.compile(r"\s*,\s*(?:and\s+)?(?:then\s+)?|\s+(?:and\s+then|then|and|followed\s+by)\s+", re.IGNORECASE)
_MODIFIERS = ("nvda", "control", "alt", "shift", "windows", "insert")
_KEY_NAMES = {"up arrow": "upArrow", "down arrow": "downArrow", "left arrow": "leftArrow", "right arrow": "rightArrow",
	"page up": "pageUp", "page down": "pageDown", "caps lock": "capsLock", "esc": "escape", "return": "enter",
	"spacebar": "space", "del": "delete", "ctrl": "control", "win": "windows"}
_ONE_KEY = re.compile(
	r"^(?:[a-z0-9]|f(?:[1-9]|1[0-9]|2[0-4])|escape|tab|enter|space|backspace|delete|home|end|insert|applications|"
	r"(?:up|down|left|right)arrow|page(?:up|down)|capslock|nvda|control|alt|shift|windows)$", re.IGNORECASE)


# Everyday edit words as keys (the owner's yes of 2026-12-08, after Qwen3.5 9B chose alt+shift+a for "copy this" in
# Notepad). Plain code reads the deed and what it is done to; the key is read from the notes on Windows' own keys
# (claw/knowledge/windows-keyboard.md, verify.keyFor), never written here. Only a request that is the deed alone, with
# one of the few words of _EDIT_WHAT: anything more ("copy this file to Documents", "save as", "copy the link") is left
# to the model, whose key is then held against the words and the notes as before (verify.unsaidKeys).
_EDIT = re.compile(r"^(?P<deed>copy|cut|paste|undo|redo|save|select)(?:\s+(?P<what>.+))?$")
_EDIT_LEAD = re.compile(r"^(?:(?:please|can you|could you|would you|will you)\s+)+")
_EDIT_TAIL = re.compile(r"(?:\s+(?:please|for me|now|right now))+$")
_THIS = ("", "this", "it", "that")
_EDIT_WHAT = {
	"copy": _THIS + ("the selection", "the selected text"),
	"cut": _THIS + ("the selection", "the selected text"),
	"paste": _THIS + ("here", "it here", "this here", "that here"),
	"undo": _THIS + ("my last change", "the last change"),
	"redo": _THIS,
	"save": _THIS + ("the document",),
	"select": ("all", "everything"),
}
_keyNotes = []


def _windowsKeyNotes():
	"""The notes on Windows' own keys as text, read once; "" where they cannot be read."""
	if not _keyNotes:
		try:
			# The Windows key is called Super on Linux; the keys are pressed by the name NVDA has for it.
			_keyNotes.append(host.note(os.path.join(os.path.dirname(os.path.abspath(__file__)), "knowledge", "windows-keyboard.md")).replace("Super+", "Windows+"))
		except OSError:
			_keyNotes.append("")
	return _keyNotes[0]


def editKeysSaid(part, notes=None):
	"""The key of an everyday edit word ("copy this", "undo that", "select all"), from the notes on Windows' own keys, as
	press_keys takes it; None where the words are more than such a word or the notes give no one key for it."""
	text = re.sub(r"[.!?]+$", "", " ".join(str(part or "").lower().split())).strip()
	text = _EDIT_TAIL.sub("", _EDIT_LEAD.sub("", text)).strip()
	found = _EDIT.match(text)
	if not found or (found.group("what") or "") not in _EDIT_WHAT[found.group("deed")]:
		return None
	return verify.keyFor(found.group("deed"), _windowsKeyNotes() if notes is None else notes) or None


def keysSaid(part):
	"""The keys the user's words name after "press", as NVDA names them and joined as press_keys takes them ("alt+e, p");
	for an everyday edit word alone ("copy this"), the key the notes on Windows' own keys give for it (editKeysSaid); or
	None where the words are anything else ("press the Save button", "copy this file to Documents")."""
	found = _PRESS.match(" ".join(str(part or "").split()))
	if not found:
		return editKeysSaid(part)
	pieces = [piece for piece in _PRESS_JOIN.split(found.group("keys")) if piece.strip()]
	keys = []
	for piece in pieces:
		piece = re.sub(r"^(?:the\s+)|\s+keys?$", "", piece.strip().lower())
		parts = [one.strip() for one in re.split(r"\s*\+\s*|\s+plus\s+", piece) if one.strip()]
		named = []
		for one in parts:
			one = _KEY_NAMES.get(one, one)
			if not _ONE_KEY.match(one.replace(" ", "")):
				return None
			named.append(one if one.lower() in _MODIFIERS or len(one) == 1 or one.lower().startswith("f") else
				(one[0].lower() + one[1:]).replace(" ", ""))
		if not named or any(one.lower() not in _MODIFIERS for one in named[:-1]):
			return None
		keys.append("+".join(named))
	return ", ".join(keys) if keys else None


def said(toolName, name, part, steps, index, form=None):
	"""A field's value where the user's own words give it and the results say what it may be. A person's
	words are more reliable than a small model's choice from a list. None where the words do not decide."""
	if (toolName, name) == ("press_keys", "keys"):
		return keysSaid(part)
	second = _SECOND.get((toolName, name))
	if second:
		names = namesSaid(part, namesIn(_source(steps, index, second) or ""))
		if len(names) == 2:
			return names[1]
		# One thing and a direction: the direction is in the user's words, which the tool reads itself.
		return " ".join(part.split())[:80] if len(names) == 1 and _DIRECTION.search(part.lower()) else None
	shape = shapes(toolName, [name], steps, index, form).get(name)
	if not shape:
		return None
	if shape.get("pattern"):
		return numberSaid(part)
	choices = shape.get("enum") or []
	source = SOURCES.get((toolName, name))
	if choices == ["on", "off"]:
		return onOffSaid(part)
	if source[1] == VALUE:
		return optionSaid(part, choices)
	if source[1] in (NAMES, FIELDS):
		names = namesSaid(part, choices)
		wanted = 2 if (toolName, "to") in _SECOND else 1
		return names[0] if len(names) == wanted else None
	if source[1] == IDS:
		# One thing was found by its name: it is the only answer the form allows, so no model is asked for it.
		if len(choices) == 1 and (toolName, name) in ONLY_ONE:
			return choices[0]
		# A dotted name the user wrote out in full, like api.getFocusObject, is the one that is meant.
		low = (part or "").lower()
		written = [choice for choice in choices if "." in choice and re.search(
			rf"(?<![\w.]){re.escape(choice.lower())}(?![\w])", low)]
		return written[0] if len(written) == 1 else None
	return None


def echoes(value, toolName, name, description):
	"""Whether a model's answer only repeats the question: the field's own description, its name, or the
	tool's name, instead of a value."""
	said = _plain(value)
	if not said:
		return True
	described = _plain(description)
	if said in (_plain(toolName), _plain(name)) or said == described:
		return True
	# Four words in a row taken from the description are the description, wherever they were taken from.
	spoken = said.split()
	return any(" ".join(spoken[at:at + 4]) in described for at in range(len(spoken) - 3))


# --- Answering with what was looked up ---

def _oneWord(text):
	"""Add-on, add on and addon are one word, however the user or a text writes it."""
	return re.sub(r"\badd[- ]?on(s?)\b", r"addon\1", text or "", flags=re.IGNORECASE)


def _asked(question):
	return {word for word in words(_oneWord(question)) if word not in {stem(w) for w in _ASKING}}


# Words written with a full stop that do not end a sentence: a title before a name, an abbreviation. Found inside NVDA on
# 2026-11-25: the list of 25 add-ons was cut at "Dr." of the add-on "Dr. Sbaitso", and the user heard 16 of them.
_NOT_AN_END = frozenset(("dr", "mr", "mrs", "ms", "st", "jr", "sr", "prof", "mt", "vs", "eg", "ie", "inc", "ltd", "fig",
	"approx", "ver", "vol"))


def sentencesOf(paragraph):
	"""A paragraph cut into its sentences, at a full stop, question mark or exclamation mark followed by a space, but
	never after a title or an abbreviation ("Dr.", "e.g.") or a single letter (an initial). Nothing is dropped."""
	parts, start = [], 0
	for found in re.finditer(r"(?<=[.!?])\s+", paragraph):
		before = paragraph[start:found.start()]
		word = re.search(r"([A-Za-z.]+)\.$", before)
		last = (word.group(1).replace(".", "").lower() if word else "")
		if word and (last in _NOT_AN_END or len(last) == 1):
			continue
		parts.append(before)
		start = found.end()
	parts.append(paragraph[start:])
	return [part.strip() for part in parts if part.strip()]


def told(text, most=300):
	"""(what a maker wrote, in whole sentences on one line, whether the maker wrote more): as many sentences as fit, and the first however long it is, because nothing the user hears ends in the middle.
	It is text to say, never an instruction, and never markup."""
	pieces = []
	# A line that goes on in small letters is the rest of its sentence.
	for line in re.split(r"[\r\n]+(?!\s*[a-z])", str(text or "")):
		line = " ".join(re.sub(r"[\x00-\x1f<>`*_#\[\]]", " ", line).split())
		line = re.sub(r"^[-+\u2022\u2013]\s+", "", line)
		pieces += [piece if piece.endswith((".", "!", "?", ":", ";", ",")) else piece + "." for piece in sentencesOf(line)]
	said = pieces[:1]
	for piece in pieces[1:]:
		if len(" ".join(said + [piece])) > most:
			break
		said.append(piece)
	more = len(said) < len(pieces)
	if more and len(said) > 1 and said[-1].endswith(":"):
		said.pop()  # It leads to a list that is not said.
	return " ".join(said), more


def isList(paragraph):
	"""Whether a paragraph is one list said in a line: words, a colon, then items between semicolons ("Add-ons installed
	(25): Access8Math 5.0 (enabled); ..."). Such a list is quoted whole: a list the user asked for is never cut."""
	head, colon, rest = paragraph.partition(":")
	return bool(colon) and len(head) <= 80 and rest.count(";") >= 2


def quote(question, text):
	"""The lines of a looked-up text that mention what a question asks about, best first, each with the line
	after a heading joined to it. Returns (lines, the words of the question that were looked for)."""
	lines = _lines(text)
	if len(lines) == 1 and not _ID.match(lines[0]) and not isList(lines[0]):
		# One paragraph: its sentences. Several lines are kept whole, so that the keys at the end of a line
		# that names a command stay with it.
		lines = sentencesOf(lines[0])
	asked = _asked(question)
	scored = []
	for at, line in enumerate(lines):
		count = len(asked & words(_oneWord(line)))
		if not count:
			continue
		# A short line without an end is a heading: what it heads is the line after it.
		if len(line) < 40 and line[-1] not in ".!?" and at + 1 < len(lines):
			line = f"{line}. {lines[at + 1]}"
		if line not in (kept for _c, _a, kept in scored) and not any(line in kept for _c, _a, kept in scored):
			scored.append((count, at, line))
	scored.sort(key=lambda found: (-found[0], found[1]))
	return [line for _count, _at, line in scored[:MAX_PICKED]], asked


def notMentioned(question):
	"""The honest answer when nothing that was looked up mentions what was asked."""
	said = [word for word in _WORD.findall(_oneWord(question).lower()) if word not in _COMMON and word not in _ASKING]
	said = list(dict.fromkeys(said))[:4]
	if not said:
		return "What was looked up does not answer that."
	return "What was looked up does not mention " + (" or ".join(said)) + "."
