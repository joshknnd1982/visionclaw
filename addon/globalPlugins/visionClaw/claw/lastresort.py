# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the last-resort gate (docs/skillschain.md, Part 10, section 3; Phase 8b of the plan). The owner said
# on 2026-11-20: "user gives permission to write deep query c++ helpers for mostly nvda, for visionclaw if needed,
# skills for visionclaw, such skills must only be used as a last resort to improve accessibility."
#
# So a native helper, and a skill marked `last resort: yes`, is never chosen by a model and never started by an
# everyday word. Plain code opens the gate, in one of two cases only:
#
#   1. the user's own words ask for it ("use the native helper on this window", "write a C++ helper for NVDA");
#   2. every simpler rung of the ladder below was tried for this program, here or on an earlier day that is written
#      in the program's access notes, and none of them helped.
#
# The gate only says that a helper MAY be used. Whatever is then built or run is asked about every time, whatever
# the settings say (nativetools.py). Where the gate opens by the second case and the user said nothing about a
# helper, nothing is run: one sentence offers it, and the user asks or does not.
#
# No NVDA imports. No model is asked anything here.

import datetime
import re

from . import errors, host

# The ladder: what VisionClaw tries when something is hard to use, the simplest first. Each rung: its number, what
# it is in plain words, and the kinds of request (planner.RECIPES) that count as having tried it.
RUNGS = (
	(1, "NVDA's own commands, settings and facts", (
		"do_command", "change_setting", "nvda_question", "explain_keys", "about_focus", "object_facts", "where_am_i")),
	(2, "a name or a hotkey kept as data", ("name_button", "make_hotkey")),
	(3, "an inspection and a lasting fix kept as data", (
		"check_access", "fix_access", "add_fix", "program_access", "fix_program")),
	(4, "the keyboard, pointer mode, the overlay, the window's picture, or working through the task", (
		"keyboard_mouse", "work_through", "step_through", "click", "work_control", "set_control", "go_to_control",
		"describe", "read_text")),
	(5, "a look from outside NVDA through " + ("the command line" if host.LINUX else "PowerShell"), ("ps_look",)),
	(6, "an add-on written for it", ("write_addon", "fix_addon")),
)
LAST = 7
LAST_WORDS = "a small native program that looks deeper"
SIMPLER = tuple(rung for rung, _words, _jobs in RUNGS)

# How a rung went for a program: it found or did nothing that helped, or it helped.
NOTHING, HELPED = "nothing", "helped"
# A note older than this says nothing any more: the program may have changed, and so may VisionClaw.
RECENT_DAYS = 60

# The kinds of request about native helpers (planner.RECIPES). Each is read from the user's own words by wish().
LOOK, INFO, REMOVE, BUILD = "native_look", "native_info", "native_remove", "native_build"
JOBS = (LOOK, INFO, REMOVE, BUILD)

# The helpers that come with VisionClaw (native/MANIFEST.json), and the words that name each. The first words of
# each row are how it is said to the user.
HELPERS = (
	("compare-views", "the helper that compares what each layer knows", (
		"compare views", "compare-views", "compare view", "which layer knows", "what each layer knows", "layer knows what")),
	("uia-tree", "the UI Automation tree helper", (
		"uia tree", "uia-tree", "ui automation tree", "ui automation helper", "uia helper", "automation tree")),
	("msaa-tree", "the MSAA tree helper", ("msaa tree", "msaa-tree", "msaa helper", "msaa native helper", "iaccessible tree")),
	("win-controls", "the helper that lists the window's own child controls", (
		"win controls", "win-controls", "win32 controls", "windows controls helper", "child windows", "window controls helper")),
	("a11y-probe", "the helper that asks which accessibility interfaces a window answers", (
		"a11y probe", "a11y-probe", "accessibility probe", "accessibility interfaces", "probe this", "probe the")),
)
if host.LINUX:
	# There is one accessibility interface on Linux, AT-SPI (onlinux/deeplook.py). The words that name each stay understood.
	HELPERS = tuple((name, {
		"uia-tree": "the AT-SPI tree helper", "msaa-tree": "the helper that reads states and actions through AT-SPI", "win-controls": "the helper that lists the windows inside a window",
		"a11y-probe": "the helper that asks whether a window answers AT-SPI"}.get(name, said), words + {"uia-tree": ("at-spi", "atspi")}.get(name, ())) for name, said, words in HELPERS)
DEFAULT_HELPER = "compare-views"

_NATIVE = r"(?:native|c\s?\+\+|cpp|c plus plus)"
_HELPER = r"(?:deep[- ]quer(?:y|ies)\s+)?helpers?"
# "the native helper", "your C++ helpers", "a native deep query helper", "the C++ deep query".
_NAMED_KIND = re.compile(
	r"\b" + _NATIVE + r"\s+(?:deep[- ]quer(?:y|ies)\s+)?helpers?\b"
	r"|\b" + _NATIVE + r"\s+deep[- ]quer(?:y|ies)\b"
	r"|\bnative\s+deep[- ]quer(?:y|ies)\b", re.IGNORECASE)
# A helper's own name counts only next to "helper": "the uia tree helper", "the win controls helper".
_OWN_NAME = re.compile(
	r"\b(?:uia[- ]tree|ui automation(?: tree)?|msaa(?:[- ]tree)?|win(?:32)?[- ]controls|a11y[- ]probe|accessibility probe|"
	r"compare[- ]views?)\s+(?:native\s+)?helpers?\b", re.IGNORECASE)
if host.LINUX:
	_OWN_NAME = re.compile(_OWN_NAME.pattern.replace(r"\b(?:", r"\b(?:at-?spi(?:[- ]tree)?|", 1), re.IGNORECASE)
# A question about helpers is answered from the notes, and nothing is run or listed: "how do native helpers work",
# "what is a native helper", "why would I need one", "are native helpers safe".
_QUESTION = re.compile(
	r"^\W*(?:how\b|why\b|what(?:'s| is| are| does| do)\s+(?:a|an|the)?\s*" + _NATIVE + r"\b|what(?:'s| is)\s+(?:a|an)\b|"
	r"(?:is|are|should|would|could|can|do|does|did|will)\b)", re.IGNORECASE)
_INFO = re.compile(
	r"\b(?:what|which|list|show|name|say|tell me(?: about)?|read(?: me)?)\b.{0,40}\bhelpers\b"
	r"|\bhelpers\b.{0,30}\b(?:do you have|have you got|are (?:here|there|installed)|came with|on (?:this|my|here))", re.IGNORECASE)
_REMOVE = re.compile(r"\b(?:remove|delete|uninstall|get rid of|take away|take off|throw out|throw away)\b", re.IGNORECASE)
_BACK = re.compile(r"\b(?:turn|switch|bring|put|allow)\b.{0,40}\b(?:back on|on again|back|again)\b", re.IGNORECASE)
_ALL = re.compile(r"\b(?:all|every|each)\b", re.IGNORECASE)
_BUILD = re.compile(
	r"\b(?:write|make|create|build|code|generate|program)\b(?:\s+(?:me|us))?\s+(?:a|an|another|one|the|some|new)?\s*(?:new\s+|small\s+|little\s+)?"
	+ _NATIVE + r"\s+" + _HELPER + r"\b"
	r"|\b(?:write|make|create|build|code|generate|program)\b(?:\s+(?:me|us))?\s+(?:a|an|another|one|the|some|new)?\s*(?:new\s+|small\s+|little\s+)?"
	r"native\s+deep[- ]query\s+helper\b", re.IGNORECASE)

ASKED = "You asked for it."
TRIED = "Every simpler way was tried for this program, and none of them helped."


def named(request):
	"""Whether the user's own words name a native helper: its kind ("the native helper", "a C++ deep query") or one
	of VisionClaw's helpers by its own name next to the word helper."""
	text = " ".join(str(request or "").split())
	return bool(_NAMED_KIND.search(text) or _OWN_NAME.search(text))


def helperOf(request):
	"""Which of VisionClaw's helpers the words mean: its name. Where the words name none, the one that compares
	what each layer knows, which says most about where a fix can read a control from."""
	low = " ".join(str(request or "").lower().split())
	for name, _said, words in HELPERS:
		if any(word in low for word in words):
			return name
	if re.search(r"\bmsaa\b", low) and not re.search(r"\bui ?a(?:utomation)?\b", low):
		return "msaa-tree"
	return DEFAULT_HELPER


def saidName(name):
	for slug, said, _words in HELPERS:
		if slug == name:
			return said
	return f"the helper {name}"


def wish(request):
	"""What the user's own words ask about native helpers, or None: {"job": LOOK, INFO, REMOVE or BUILD, "helper":
	the helper meant or "", "all": every helper, "on": a helper turned back on}. Kept narrow, because these stand
	before every older job: the words must name a native helper, and a question about helpers is answered, nothing
	more. "The helper for Notepad" is a hotkey helper, and "look at this window" is a description."""
	text = " ".join(str(request or "").split())
	if not text or not named(text) or _QUESTION.search(text):
		return None
	if _BUILD.search(text):
		return {"job": BUILD, "helper": "", "all": False, "on": False}
	own = bool(_OWN_NAME.search(text))
	if _REMOVE.search(text):
		return {"job": REMOVE, "helper": helperOf(text) if own else "", "all": bool(_ALL.search(text)) or not own, "on": False}
	if _BACK.search(text) and re.search(r"\bhelpers?\b", text, re.IGNORECASE):
		return {"job": REMOVE, "helper": helperOf(text) if own else "", "all": not own, "on": True}
	if _INFO.search(text) and not own:
		return {"job": INFO, "helper": "", "all": False, "on": False}
	return {"job": LOOK, "helper": helperOf(text), "all": False, "on": False}


def jobOf(request):
	found = wish(request)
	return found["job"] if found else None


def asked(request):
	"""Whether the user's own words ask for a native helper to be used or written."""
	return jobOf(request) in (LOOK, BUILD)


# --- What was tried ---

def rungOf(recipe):
	"""The rung a kind of request belongs to, or 0."""
	for rung, _words, jobs in RUNGS:
		if recipe in jobs:
			return rung
	return 0


def rungWords(rung):
	for number, words, _jobs in RUNGS:
		if number == rung:
			return words
	return LAST_WORDS if rung == LAST else ""


class Tried:
	"""How each simpler rung went for one program: {rung: NOTHING or HELPED}. What this request did counts before
	what the notes say; of two notes about one rung, the newer one counts."""

	def __init__(self, record=None):
		self.record = {}
		for rung, how in dict(record or {}).items():
			try:
				rung = int(rung)
			except (TypeError, ValueError):
				continue
			if rung in SIMPLER and how in (NOTHING, HELPED):
				self.record[rung] = how

	def add(self, rung, how):
		if rung in SIMPLER and how in (NOTHING, HELPED):
			self.record[rung] = how

	def missing(self):
		"""The simpler rungs nothing is known about."""
		return [rung for rung in SIMPLER if rung not in self.record]

	def helped(self):
		return [rung for rung in SIMPLER if self.record.get(rung) == HELPED]

	def all(self):
		return not self.missing() and not self.helped()


def fromSteps(steps, outcome=None):
	"""What a request's steps say about the rungs: [(rung, recipe, NOTHING or HELPED)] for each step whose kind
	belongs to a rung and that was carried out. outcome(step) says whether a step answered or did what it was for;
	without it, a step that was done counts as having helped."""
	found = []
	# A rung the user said no to was not tried: none of its steps counts, also those before the question, which only
	# looked (found inside NVDA on 2026-11-25: "Do not make them" to the fixes of a whole program, and the access notes
	# said that the fixes had helped, from the step that learned the window).
	declined = {rungOf(str(getattr(step, "recipe", "") or "")) for step in steps or ()
		if errors.isNo(getattr(step, "result", ""))}
	for step in steps or ():
		rung = rungOf(str(getattr(step, "recipe", "") or ""))
		if not rung or getattr(step, "replaced", False) or rung in declined:
			continue
		status = str(getattr(step, "status", "") or "")
		if status not in ("done", "failed"):
			continue
		worked = status == "done" and (outcome(step) if outcome is not None else True)
		found.append((rung, getattr(step, "recipe", ""), HELPED if worked else NOTHING))
	return found


def fromNotes(lines, today=None):
	"""{rung: how} from the lines of the program's access notes (accessnotes.TRIED): each (day, text, key), the key
	with "rung" and "how". The newest line of a rung counts; a line older than RECENT_DAYS counts for nothing."""
	today = today or datetime.date.today()
	newest = {}
	for day, _text, key in lines or ():
		if not isinstance(key, dict):
			continue
		try:
			when = datetime.date.fromisoformat(str(day))
			rung = int(key.get("rung", 0))
		except (TypeError, ValueError):
			continue
		how = key.get("how")
		if rung not in SIMPLER or how not in (NOTHING, HELPED) or (today - when).days > RECENT_DAYS:
			continue
		if rung not in newest or when >= newest[rung][0]:
			newest[rung] = (when, how)
	return {rung: how for rung, (_when, how) in newest.items()}


def noteLine(rung, recipe, how):
	"""(text, key) of a line for the program's access notes: plain words for the user, and what plain code reads back."""
	went = "did not help" if how == NOTHING else "helped"
	return f"{rungWords(rung).capitalize()} ({recipe}) {went} here.", {"rung": rung, "how": how}


# --- The gate ---

def gate(request, tried=None, rung=LAST):
	"""(whether a last resort of this rung may be used, why or why not). Open where the user's own words ask for a
	native helper, or where every simpler rung was tried for this program and none helped. Plain code; no model."""
	if rung >= LAST and asked(request):
		return True, ASKED
	record = tried if isinstance(tried, Tried) else Tried(tried)
	below = [number for number in SIMPLER if number < rung]
	helped = [number for number in below if record.record.get(number) == HELPED]
	if helped:
		return False, f"A simpler way helped here: {rungWords(helped[0])}."
	missing = [number for number in below if number not in record.record]
	if missing:
		return False, "Simpler ways were not tried here yet: " + "; ".join(rungWords(number) for number in missing) + "."
	if not below:
		return False, "There is nothing simpler to try first."
	return True, TRIED


def opens(skill, request, tried=None):
	"""For skills.Skills.lastResort: whether a skill marked last resort may be chosen for this request."""
	return gate(request, tried, int(getattr(skill, "rung", LAST) or LAST))[0]


def offer(program=""):
	"""The one sentence that offers a native helper where the gate opened by itself. Nothing is run because of it."""
	where = f" for {program}" if program else " here"
	return (
		f"Every simpler way was tried{where} and none helped. As a last resort, VisionClaw has small native programs "
		"that look deeper into a window and change nothing. To try one, say: use the native helper on this window. "
		"It asks you first.")


def closedText(why):
	"""Said where a helper was asked of a tool and the gate is closed."""
	return (
		"A native helper is VisionClaw's last resort, and it is not used yet. " + why + " To use one all the same, "
		"ask for it in words: use the native helper on this window.")
