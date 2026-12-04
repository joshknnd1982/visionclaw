# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a window, a program or a page learned in two modes, quick and deep, and told the way a blind person
# who uses a screen reader understands a graphical operating system. The owner said on 2026-11-23: "there must be a
# quick learning mode that only uses vision, and a deep learning mode. so when visionclaw learns about an app, it must
# deep query each object in deep learning mode, plus use vision. It must learn the relationship between objects,
# controls, roles, classes, states, windows, and so on. It must present the info to the user the way that a blind
# screen reader user understands a graphical OS. visionclaw must give keyboard shortcuts, how a window is layed out,
# objects in relation to other objects. It must do this in a short concise way unless user asks for more info."
# And: "visionclaw must feed the models small bite-size info in such a way that the AI models, no matter how big or
# how small, must do zero-shot in-context learning, do it well, and where appropriate, and must remember what it
# learns and must recall automatically."
#
# What is here, all of it plain code (the add-on's side is windowlearntools.py; the plan is
# docs/PLAN-window-learning.md):
#   - wish(): what the user's words ask: learn (quick or deep), say how the window is laid out, more, only the keys,
#     only the layout, how its parts relate, where a thing is, what is next to a thing, what changed, a tour, forget.
#     Kept narrow: "learn this window" alone stays the whole-program accessibility job (claw/appaccess.py), "learn
#     about this program" stays the notes from the internet, a question about one control stays claw/focus.py.
#   - Thing and Map: what was learned of one window, as plain data. Only structure: never the value of a field,
#     never typed text; what looks like a secret is written as [hidden] (claw/scrub.py).
#   - regions(): the parts of the window, from what holds what where NVDA says it, else from where things are, as
#     shares of the window, never pixels.
#   - Relations, each said only when found: inside, labelled by, controls, flows to, place in its group, before and
#     after, and what is nearest on each side.
#   - The sentences: a short overview, more, the keys, the layout, the relations, where a thing is, what is near it,
#     what changed, and a tour part by part. Every key in them comes from what the program shows, from claw/focus.py,
#     from the notes on Windows' keys or from NVDA's own commands as the add-on read them.
#   - The small questions to a model, each one form about one part, with what plain code already knows put into the
#     question, no example anywhere, and the check of each answer against what was read from the picture.
#   - A lens for each kind of program (claw/lenses.md, data): which part is the main one, what to point out, which
#     questions to ask.
#   - Layouts: one Markdown file for each program or website, which the user owns; a quick record never replaces a
#     deep one.
# No model decides anything here. No NVDA dependencies.

import json
import os
import re
import threading
import time

from . import appaccess, focus, placing, safewrite, scrub
from .computer import _POLITE
from .fixmatch import plainText

JOB = "learn_layout"
TOOL = "learn_layout"
QUICK, DEEP = "quick", "deep"
MODES = (QUICK, DEEP)
# A lesser look: what NVDA said of the window's objects at once, their kinds, names and what holds what, without the
# deep query, without places and without shortcuts. NOW: looked up for a question about one thing, and never kept.
# INSPECTED: a by-product of the accessibility inspection ("learn this window"), which the owner said on 2026-11-23 is
# to be kept ("Yes, keep it"); a quick or a deep look takes its place, and it never takes theirs.
LIGHT = "light"
NOW, INSPECTED = "now", "inspection"
# Which look takes the place of which in the file: a look takes the place of one of its own rank or a lower one.
RANKS = {LIGHT: 0, QUICK: 1, DEEP: 2}
LOOK_SAID = {LIGHT: "light look from the accessibility inspection", QUICK: "quick look", DEEP: "deep look"}
# The setting "How VisionClaw learns a window": ask each time, or one of the two modes.
ASK = "ask"
SETTING = (ASK, QUICK, DEEP)
# What the user's words ask.
LEARN, SAY, MORE, KEYS, LAYOUT, RELATIONS, WHERE, NEAR, CHANGED, TOUR, NEXT, BACK, REGION, STOP, FORGET = (
	"learn", "say", "more", "keys", "layout", "relations", "where", "near", "changed", "tour", "next", "back", "region",
	"stop", "forget")
# A menu of the window's menu bar opened to be read, and closed again with Escape (2026-11-24): only where the words
# ask what is in one menu by its name.
MENU = "menu"
# Where a fact about a thing is from: NVDA's own objects, the window's picture, or both.
NVDA, PICTURE, BOTH = "nvda", "picture", "both"
# How long after a window's layout was told the short words that follow it ("more", "only the keys") are taken as
# being about it.
TOLD_SECONDS = 600

# --- Limits, each said in plain words where it is reached ---

# How many objects one deep learn asks NVDA about one by one, and for how long. Not measured inside NVDA yet.
MAX_DEEP_OBJECTS = 300
DEEP_SECONDS = 60
# Of the items of one list, tree or table, this many are asked one by one; the rest are counted, since they are of
# the same kind.
ITEMS_ASKED = 12
# How many parts of a window the model that sees is asked about, and how many things it may name in one part.
MAX_REGIONS_ASKED = 6
MAX_PARTS_ASKED = 8
# A window of this many things or fewer is told as one list in reading order, without parts.
FEW_THINGS = 8
# The overview names this many parts, and this many things of each; the rest are counted and said with "more".
OVERVIEW_REGIONS = 6
OVERVIEW_NAMES = 3
OVERVIEW_KEYS = 3
# The file of a program keeps this many windows, and this many parts of each.
MAX_WINDOWS = 80
MAX_PARTS = 300

# --- What the user's words ask ---

_PLACE = r"(?:windows?|dialogs?|dialogues?|dialog box|screens?|programs?|apps?|applications?|games?)"
_PAGE = r"(?:web ?pages?|pages?|web ?sites?|sites?|web ?apps?)"
_DET = r"(?:this|that|the|my|current|its|these)"
_THE_PLACE = re.compile(rf"\b{_DET}\s+(?:[\w-]+(?:'s)?\s+){{0,2}}?{_PLACE}(?:'s)?\b|\bhere\b", re.IGNORECASE)
_THE_PAGE = re.compile(rf"\b{_DET}\s+(?:[\w-]+\s+)?{_PAGE}(?:'s)?\b", re.IGNORECASE)
_WINDOW_ONLY = re.compile(rf"\b{_DET}\s+(?:[\w-]+(?:'s)?\s+){{0,2}}?(?:windows?|dialogs?|dialogues?|dialog box|screens?)(?:'s)?\b", re.IGNORECASE)
_QUICK = re.compile(
	r"\b(?:quick(?:ly)?|brief(?:ly)?|fast|just (?:have a )?look(?:ing)?|(?:from|by|off) (?:the|its|a) picture|picture only|"
	r"by sight(?: alone)?|vision only|only (?:use |with )?vision)\b", re.IGNORECASE)
_DEEP = re.compile(
	r"\b(?:deep(?:ly)?|thorough(?:ly)?|in[- ]depth|every (?:single )?(?:control|object|thing|element|item|part)|"
	r"each (?:control|object|element|part)|everything about)\b", re.IGNORECASE)
_LEARNS = re.compile(r"\b(?:learn(?:ing|s)?|re-?learn|study|memori[sz]e)\b", re.IGNORECASE)
_AGAIN = re.compile(r"\b(?:again|anew|afresh|re-?learn|refresh|from scratch|once more|update)\b", re.IGNORECASE)
_LAYOUT = re.compile(
	r"\b(?:layouts?|laid out|lay ?out|lay of the land|organi[sz]ed|arranged|put together|structured?|set out)\b"
	r"|\ba map of\b|\bmap out\b|\bmap (?:this|the)\b", re.IGNORECASE)
_ONLY_LAYOUT = re.compile(r"\b(?:only|just)\b.{0,12}\blayout\b|\blayout (?:only|alone)\b", re.IGNORECASE)
# What other jobs do: NVDA's keyboard layout, a document's page layout, a part of Windows, the accessibility of a
# window and the plan to fix it, scratchpads, notes, add-ons.
_NOT_OURS = re.compile(
	r"\bkeyboard layout\b|\b(?:page|print|web|reading|braille) layout\b|\blayout (?:tab|view|menu|ribbon|option|setting|mode)s?\b"
	r"|\bdocuments?\b|\bscratch ?pads?\b|\badd-?ons?\b|\bquick (?:settings|access|links?|nav\w*|launch)\b"
	r"|\baccessib\w*|\bfix\w*|\brepair\w*|\bissues?\b|\bproblems?\b|\bplan\b|\bnotes?\b"
	r"|\brecycle bin\b|\bsystem tray\b|\bnotification\w*|\btask ?bar\b|\bdesktop\b|\bstart (?:menu|button)\b|\bclipboard\b"
	r"|\bnvda'?s? (?:settings?|menu|log|keyboard)\b|\bprofiles?\b|\bvisionclaw\b|\bskills?\b|\bmemor(?:y|ies)\b"
	r"|\bonline\b|\binternet\b|\bweb search\b", re.IGNORECASE)
# The words begin with something that is done to one thing: another job's.
_DOES_ELSE = re.compile(
	rf"^\W*{_POLITE}(?:open|click|press|change|switch|set|close|go to|select|choose|turn|make|check|type|put|move|"
	r"take me to|bring|install|run|launch|find the|search)\b", re.IGNORECASE)
# A question about the feature itself is answered from VisionClaw's notes, and nothing is learned.
_ABOUT = re.compile(
	rf"^\W*{_POLITE}(?:how (?:do|can|does|would|should|could) (?:i|you|we|one|it)\b|how to\b|"
	r"what(?:'s| is| are| does)? (?:a |the |an )?(?:quick|deep|window learning|learning mode)\b|"
	r"(?:can|could) (?:you|it) learn\b|are you able to learn\b)", re.IGNORECASE)
_FORGETS = re.compile(r"\b(?:forget|delete|erase|throw away|get rid of|remove|clear|wipe|drop)\b", re.IGNORECASE)
_ALL_LAYOUTS = re.compile(r"\b(?:all|every)\b.{0,24}\blayouts?\b", re.IGNORECASE)
_TOUR = re.compile(r"\btour(?:ing)?\b", re.IGNORECASE)
_TOUR_STOP = re.compile(r"\b(?:stop|end|quit|leave|finish|cancel|enough of|exit)\b.{0,14}\btour\b", re.IGNORECASE)
_TOUR_NEXT = re.compile(r"\bnext (?:part|stop|bit|region|area)\b.{0,12}\btour\b|\b(?:go on|continue|carry on) (?:with )?the tour\b", re.IGNORECASE)
_TOUR_BACK = re.compile(r"\b(?:previous|last) (?:part|stop|bit|region|area)\b.{0,12}\btour\b|\b(?:go )?back\b.{0,12}\btour\b", re.IGNORECASE)
_CHANGED = re.compile(
	r"\b(?:what(?:'s| has| is|s)? (?:changed|different|new)|has (?:this|the) [\w' ]{1,30} changed|"
	r"did (?:this|the) [\w' ]{1,30} change|anything (?:new|changed|different))\b", re.IGNORECASE)
_SINCE = re.compile(r"\b(?:since|last time|learned|learnt|before|from when|compared)\b", re.IGNORECASE)
# The kinds of thing a window has, as people call them.
_KIND_WORD = (
	r"(?:buttons?|box(?:es)?|fields?|lists?|menus?|tabs?|tool ?bars?|check ?box(?:es)?|sliders?|links?|trees?|status ?bars?|"
	r"combo ?box(?:es)?|drop[- ]?downs?|tables?|panels?|panes?|bars?|icons?|controls?|options?|switch(?:es)?|knobs?|dials?|"
	r"grids?|headings?|labels?|ribbons?|side ?bars?|faders?|charts?|graphs?|check ?marks?)")
_HAS_KIND = re.compile(rf"\b{_KIND_WORD}\b", re.IGNORECASE)
_WHERE = re.compile(
	rf"^\W*{_POLITE}(?:so\s+|and\s+|ok(?:ay)?\s+)?where(?:'s|s| is| are| would i find| can i find| do i find| will i find)\s+"
	r"(?:the |my |that |this |an? )?(?P<what>.+?)\s*[?.!]*$", re.IGNORECASE)
_WHERE_AM_I = re.compile(r"\bwhere am i\b.{0,40}\b(?:layout|map)\b|\bwhere (?:in|on) (?:the|this) (?:layout|map) am i\b", re.IGNORECASE)
_NOT_WHERE = re.compile(
	r"\b(?:files?|folders?|downloads?|drives?|focus|cursor|caret|mouse|pointer|nvda|settings?|i|we|you|it|he|she|they|"
	r"everyone|everything|pictures?|photos?|music|videos?)\b", re.IGNORECASE)
_ENDS_PLACE = re.compile(rf"\b{_PLACE}\s*$", re.IGNORECASE)
# A thing named with its kind last ("the Settings button", "the Music tab") is a control of the window, whatever its name
# says: there the words of _NOT_WHERE do not keep the question away, except those that are never a control's own name.
# Found inside NVDA on 2026-11-23: "where is the Settings button" in Notepad was not taken, and the user was asked what
# was meant.
_ENDS_KIND = re.compile(rf"\b{_KIND_WORD}\s*$", re.IGNORECASE)
_NEVER_NAMED = re.compile(
	r"\b(?:focus|cursor|caret|mouse|pointer|nvda|i|we|you|it|he|she|they|everyone|everything)\b", re.IGNORECASE)


def _elsewhere(subject):
	"""Whether a thing asked about is outside the window in front: a file, a folder, the focus, NVDA, the user."""
	if not _NOT_WHERE.search(subject):
		return False
	return not (_ENDS_KIND.search(subject) and not _NEVER_NAMED.search(subject))
_SIDE = (
	r"(?:next to|beside|besides|near|nearby|around|above|over|below|under|underneath|beneath|left of|to the left of|"
	r"right of|to the right of|before|after|close to|by)")
_NEAR = re.compile(
	rf"^\W*{_POLITE}(?:what|what else|which (?:control|thing|button|part)s?)(?:'s|s| is| are| sits| lies| comes| stands| do i find| can i find)?\s+"
	rf"(?:just |right |directly |immediately )?(?P<side>{_SIDE})\s+(?:the |my |that |this )?(?P<what>.+?)\s*[?.!]*$", re.IGNORECASE)
_REGION_NOUN = (
	r"(?:tool ?bar|menu ?bar|ribbon|side ?bar|side panel|navigation pane|nav pane|left (?:pane|panel|side)|"
	r"right (?:pane|panel|side)|tab (?:strip|bar|row)|button bar|top bar|bottom bar)")
_REGION = re.compile(
	rf"^\W*{_POLITE}(?:tell me |say )?(?:what(?:'s|s| is| are)? (?:there )?(?:in|on|inside) (?:the|this|that) (?P<a>{_REGION_NOUN})"
	rf"|what does (?:the|this|that) (?P<b>{_REGION_NOUN}) (?:have|hold|contain|offer)"
	rf"|which (?:buttons|controls|menus|items|things|tabs) are (?:in|on) (?:the|this|that) (?P<c>{_REGION_NOUN}))\b", re.IGNORECASE)
_KEY_WORD = r"(?:keyboard shortcuts?|shortcut keys?|shortcuts?|hot ?keys?|access keys?|accelerators?|keys)"
_KEYS = re.compile(rf"\b{_KEY_WORD}\b", re.IGNORECASE)
_LISTS = re.compile(r"\b(?:sheet|list\w*|every|all(?: of)?(?: the)?|shows?|has|have|learn\w*|read me)\b", re.IGNORECASE)
_WHAT_KEYS = re.compile(rf"^\W*{_POLITE}(?:what|which)(?:'s| is| are)?\b", re.IGNORECASE)
# "The shortcut for the file menu" asks for one key, which is looked up.
_KEY_FOR = re.compile(
	r"\b(?:shortcut|key|hot ?key|accelerator)s? (?:for|to) (?!(?:this|the|that|my) (?:window|dialog|dialogue|screen|program|app|application|game)\b)",
	re.IGNORECASE)
_RELATE = re.compile(
	r"\b(?:relat\w+|belongs? together|fits? together|go(?:es)? together|connected|linked|grouped|go(?:es)? with|depends? on)\b",
	re.IGNORECASE)
_PARTS_WORD = re.compile(r"\b(?:controls?|objects?|parts?|things|elements?|buttons?|items?|pieces|sections?|they|these|those)\b", re.IGNORECASE)
_MORE_WORD = re.compile(r"\bmore\b|\b(?:full|whole|complete|detailed|entire)\b|\bin detail\b|\bevery detail\b", re.IGNORECASE)
# What is said right after a window's layout was told, or while a tour is open. Each is the whole of what was said.
_NEXT = re.compile(
	r"^\W*(?:ok(?:ay)?\W+|and\W+)?(?:next(?: (?:one|part|bit|region|area|stop|please))?|go on|keep going|forward|then what|what(?:'s| is) next)\W*$",
	re.IGNORECASE)
_BACK = re.compile(
	r"^\W*(?:go |step |move )?(?:back(?: one)?|previous(?: (?:one|part|bit|region|area|stop))?|backwards?|the (?:one|part) before|before that)\W*$",
	re.IGNORECASE)
_STOP_BARE = re.compile(
	r"^\W*(?:stop|end|quit|that'?s enough|enough|finish|leave)(?: (?:it|that|the tour|touring|now|please|here))?\W*$", re.IGNORECASE)
_MORE_BARE = re.compile(
	r"^\W*(?:(?:tell|give) me |say |i want |go into |in |and )?(?:some |a bit |a little |much |even )?more"
	r"(?: detail| details| info| information)?(?: please| about (?:it|that|this))?\W*$"
	r"|^\W*(?:in (?:more )?detail|everything|all of it|the whole thing|the full (?:layout|version)|full detail|details? please|"
	r"every part|the rest)\W*$", re.IGNORECASE)
_KEYS_BARE = re.compile(
	rf"^\W*(?:and )?(?:only |just |now )?(?:the |its |all the |all its )?{_KEY_WORD}(?: only| please| alone)?\W*$"
	rf"|^\W*what (?:are|about) (?:the |its )?{_KEY_WORD}\W*$", re.IGNORECASE)
_LAYOUT_BARE = re.compile(r"^\W*(?:and )?(?:only |just |now )?(?:the |its )?layout(?: only| please| alone)?\W*$", re.IGNORECASE)
_RELATED_BARE = re.compile(
	r"^\W*how (?:are|do) (?:these|they|those|the parts|its parts|the controls|the things)\b.{0,24}"
	r"\b(?:related|relate|connected|fit together|belong together|go together)\b.*$", re.IGNORECASE)
_CHANGED_BARE = re.compile(
	r"^\W*(?:what(?:'s| has|s)? (?:changed|new|different)|anything (?:new|changed|different))(?: since (?:last time|then|before))?\W*$",
	re.IGNORECASE)
_ABOUT_BARE = re.compile(
	r"^\W*(?:(?:tell|give) me |say )?(?:some |a bit |a little )?more (?:about|on) (?:the |this |that |its )?(?P<a>[\w' -]{2,60}?)\W*$"
	r"|^\W*what(?:'s|s| is| are) (?:there )?(?:in|on|inside) (?:the |this |that |its )?(?P<b>[\w' -]{2,60}?)\W*$", re.IGNORECASE)
_TO_BARE = re.compile(r"^\W*(?:go|skip|jump|move)(?: on| ahead)? to (?:the |this |that |its )?(?P<a>[\w' -]{2,60}?)\W*$", re.IGNORECASE)
_TRAILING = re.compile(
	rf"\s+(?:(?:in|on|of|inside|within|for) {_DET}\s+(?:[\w-]+(?:'s)?\s+){{0,2}}?{_PLACE}|here|please|again|now|then|exactly|located|at)\s*$",
	re.IGNORECASE)

# What is in one menu of the menu bar, asked by its name: "what's in the Trade menu", "read me the File menu", "list the
# items of the View menu". Opening or clicking a menu is another job's (_DOES_ELSE); the menus of Windows and of NVDA,
# a context menu and a game's main menu are none of this (_NOT_MENU, _NOT_OURS).
_MENU_NAMED = r"[\w'&+ -]{1,30}?"
_MENU_READ = re.compile(
	rf"^\W*{_POLITE}(?:(?:tell me |say |read (?:me |out )?|list )?what(?:'s|s| is| are)? (?:there )?(?:in|on|under|inside) "
	rf"(?:the|this|its) (?P<a>{_MENU_NAMED}) menu"
	rf"|(?:read|list|learn)(?: me| out| out to me)?(?: all)?(?: the)? (?:items|entries|choices|commands|options) (?:of|in|on|under) "
	rf"(?:the|this|its) (?P<b>{_MENU_NAMED}) menu"
	rf"|(?:read|learn)(?: me| out| out to me)? (?:the|this|its) (?P<c>{_MENU_NAMED}) menu)"
	rf"(?:\s+(?:in|of|on) {_DET}\s+(?:[\w-]+\s+){{0,2}}?{_PLACE})?\s*[?.!]*$", re.IGNORECASE)
_NOT_MENU = re.compile(
	r"^(?:start|nvda|nvda's|context|shortcut|right[- ]?click|system|windows|power|quick link|main|pop-?up|this|that)$",
	re.IGNORECASE)

_state = {"told": False, "touring": False}


def setState(told=None, touring=None):
	"""Whether VisionClaw has just told a window's layout, and whether a tour of one is open: only then are the short
	words that follow ("more", "only the keys", "next", "go back") taken as being about it. Set by the add-on before
	each request."""
	if told is not None:
		_state["told"] = bool(told)
	if touring is not None:
		_state["touring"] = bool(touring)


def state():
	return dict(_state)


def modeOf(text):
	"""The mode the words name: QUICK, DEEP, or "" where they name none. Where they name both, the one said last."""
	low = str(text or "").lower()
	quick = [found.start() for found in _QUICK.finditer(low)]
	deep = [found.start() for found in _DEEP.finditer(low)]
	if quick and deep:
		return QUICK if quick[-1] > deep[-1] else DEEP
	return QUICK if quick else DEEP if deep else ""


def _subject(text):
	"""The thing the words name, without what only says where to look for it."""
	text = " ".join(str(text or "").split()).strip(" .?!,;:\"'")
	for _again in range(3):
		shorter = _TRAILING.sub("", text).strip(" .?!,;:\"'")
		if shorter == text:
			break
		text = shorter
	return re.sub(r"^(?:the|my|that|this|a|an)\s+", "", text, flags=re.IGNORECASE)


def _found(do, low, subject="", fresh=None):
	return {"do": do, "mode": modeOf(low), "subject": subject,
		"fresh": bool(_AGAIN.search(low)) if fresh is None else fresh}


def _follows(said, low):
	"""What the short words right after a layout was told, or during a tour, ask; None where they are no such words."""
	touring, told = _state["touring"], _state["told"]
	if touring:
		if _NEXT.match(low):
			return _found(NEXT, low)
		if _BACK.match(low):
			return _found(BACK, low)
		if _STOP_BARE.match(low):
			return _found(STOP, low)
		hit = _TO_BARE.match(said)
		if hit and not _NOT_OURS.search(low):
			return _found(REGION, low, _subject(hit.group("a")))
	if not (touring or told):
		return None
	if _MORE_BARE.match(low):
		return _found(MORE, low)
	if _KEYS_BARE.match(low):
		return _found(KEYS, low)
	if _LAYOUT_BARE.match(low):
		return _found(LAYOUT, low)
	if _RELATED_BARE.match(low):
		return _found(RELATIONS, low)
	if _CHANGED_BARE.match(low):
		return _found(CHANGED, low)
	hit = _ABOUT_BARE.match(said)
	if hit and not _NOT_OURS.search(low):
		subject = _subject(hit.group("a") or hit.group("b") or "")
		# "More about the layout" is more of all of it; "more about it" too.
		if re.fullmatch(r"(?:it|that|this|them|layout|window|dialog|screen|program|app)", subject, re.IGNORECASE):
			return _found(MORE, low)
		if subject:
			return _found(REGION, low, subject)
	return None


def wish(text):
	"""What the user's words ask about how the window, program or page in front is laid out, or None where they ask
	something else. A dictionary: do (LEARN, SAY, MORE, KEYS, LAYOUT, RELATIONS, WHERE, NEAR, CHANGED, TOUR, NEXT, BACK,
	REGION, STOP or FORGET), mode (QUICK, DEEP or "" where the words name none), subject (the thing named, for WHERE,
	NEAR and REGION), fresh (learn anew, whatever is known).
	Kept narrow. Never "learn this window" alone (the whole-program accessibility job), never "learn about this
	program" (the notes from the internet), never a question about one control or a web page's landmarks alone, never
	NVDA's keyboard layout or a document's page layout, and never a question about how this feature is used."""
	said = " ".join(str(text or "").split())
	if not said or len(said) > 260:
		return None
	low = said.lower().replace("’", "'")
	menu = _MENU_READ.match(said.replace("’", "'"))
	if menu and not _ABOUT.search(low) and not _NOT_OURS.search(low):
		subject = " ".join((menu.group("a") or menu.group("b") or menu.group("c") or "").lower().split())
		if subject and not _NOT_MENU.match(subject):
			return _found(MENU, low, subject)
	follows = _follows(said, low)
	if follows is not None:
		return follows
	if _ABOUT.search(low) or _NOT_OURS.search(low) or _DOES_ELSE.search(low):
		return None
	place = bool(_THE_PLACE.search(low))
	page = bool(_THE_PAGE.search(low))
	layout = bool(_LAYOUT.search(low))
	if _FORGETS.search(low):
		if layout and (place or page or _ALL_LAYOUTS.search(low) or re.search(r"\byou (?:learn(?:ed|t)|know|kept|wrote)\b", low)):
			found = _found(FORGET, low, "all" if _ALL_LAYOUTS.search(low) else "")
			found["mode"] = ""
			return found
		return None
	if _TOUR.search(low):
		if _TOUR_STOP.search(low):
			return _found(STOP, low)
		if _TOUR_NEXT.search(low):
			return _found(NEXT, low)
		if _TOUR_BACK.search(low):
			return _found(BACK, low)
		if place or page:
			return _found(TOUR, low)
		return None
	if _CHANGED.search(low) and place and _SINCE.search(low):
		return _found(CHANGED, low)
	if _WHERE_AM_I.search(low):
		return _found(WHERE, low, "")
	hit = _WHERE.match(said)
	if hit:
		whole = hit.group("what")
		subject = _subject(whole)
		named = bool(_HAS_KIND.search(subject))
		pointed = bool(_TRAILING.search(" " + whole))
		if subject and not _elsewhere(subject) and not _ENDS_PLACE.search(subject) and (named or (pointed and len(subject.split()) <= 5)):
			return _found(WHERE, low, subject)
		return None
	hit = _NEAR.match(said)
	if hit:
		subject = _subject(hit.group("what"))
		if subject and _HAS_KIND.search(subject) and not _elsewhere(subject):
			found = _found(NEAR, low, subject)
			found["side"] = " ".join(hit.group("side").lower().split())
			return found
		return None
	hit = _REGION.match(said)
	if hit:
		return _found(REGION, low, _subject(hit.group("a") or hit.group("b") or hit.group("c") or ""))
	if _KEYS.search(low) and place and not _KEY_FOR.search(low) and not layout:
		if _LISTS.search(low) or (_WHAT_KEYS.match(low) and _WINDOW_ONLY.search(low)):
			return _found(KEYS, low)
	if _RELATE.search(low) and _PARTS_WORD.search(low) and (place or page):
		return _found(RELATIONS, low)
	learns = bool(_LEARNS.search(low))
	mode = modeOf(low)
	if layout and place:
		if _ONLY_LAYOUT.search(low):
			return _found(LAYOUT, low)
		if _MORE_WORD.search(low) and not learns and not mode:
			return _found(MORE, low)
		return _found(LEARN if learns else SAY, low)
	# A mode named with the learning: "deep learn this window", "learn this page from the picture". Learning about a
	# program is the notes from the internet, unless the words speak of how it is laid out.
	if learns and mode and (place or page) and not re.search(r"\blearn\w* (?:all |more |something )?about\b", low.replace("everything about", "")):
		return _found(LEARN, low)
	return None


def asks(part):
	"""For the planner: whether the words ask something about how what is in front is laid out."""
	return wish(part) is not None


def targetOf(asked):
	"""What to learn where the words say: a web page, a window, or whichever the user is in (auto)."""
	low = str(asked or "").lower()
	if _THE_PAGE.search(low) and not re.search(rf"\b{_PLACE}\b", low):
		return "page"
	if re.search(r"\b(?:windows?|dialogs?|dialogues?|programs?|apps?|applications?|games?)\b", low):
		return "window"
	return "auto"


# --- What was learned: things and the map of one window ---

# Kinds that only hold other things: they are left out, and what they hold goes to the nearest thing that is kept.
_HOLDERS = frozenset((
	"WINDOW", "PANE", "UNKNOWN", "CLIENT", "SECTION", "FILLER", "LAYEREDPANE", "ROOTPANE", "GLASSPANE", "SCROLLPANE",
	"SPLITPANE", "VIEWPORT", "TEXTFRAME", "WHITESPACE", "SEPARATOR", "TITLEBAR", "SCROLLBAR", "TOOLTIP", "FRAME",
	"INTERNALFRAME", "DESKTOPPANE", "OPTIONPANE", "BORDER", "CARET", "APPLICATION", "TABLEBODY", "TABLEHEADER", "TABLEFOOTER",
	"PARAGRAPH", "INDICATOR", "REDUNDANTOBJECT", "SHAPE"))
# Kinds that hold other things and are kept only where they have a name: a group of controls, a page of a dialog.
_GROUPS = frozenset(("GROUPING", "PANEL", "PROPERTYPAGE", "LANDMARK", "REGION", "FORM", "DIALOG", "ARTICLE", "FIGURE", "TABLEROW"))
# What the window, the dialog or the page itself may be: the first object, which is no thing inside itself.
_ROOTS = frozenset(("WINDOW", "DIALOG", "PANE", "FRAME", "APPLICATION", "DOCUMENT", "PROPERTYPAGE", "UNKNOWN", "CLIENT", "INTERNALFRAME"))
# Parts of a window that are told as one part each, with what they hold.
LEAVES = frozenset((
	"MENUBAR", "TOOLBAR", "TABCONTROL", "TREEVIEW", "LIST", "TABLE", "DATAGRID", "DOCUMENT", "STATUSBAR", "TERMINAL", "CHART",
	"CANVAS", "EDITBAR", "RIBBONSECTION"))
# The items of a list, a tree or a table: data. They are counted, and their names are not kept in the file.
_DATA = frozenset(("LISTITEM", "TREEVIEWITEM", "TABLEROW", "TABLECELL", "DATAITEM", "TABLEROWHEADER", "CHARTELEMENT"))
_DATA_HOLDERS = frozenset(("LIST", "TREEVIEW", "TABLE", "DATAGRID", "COMBOBOX", "DROPLIST", "CHART"))
_TEXTS = frozenset(("STATICTEXT", "LABEL", "CAPTION", "NOTE", "MATH"))
_OUT_OF_SIGHT = frozenset(("INVISIBLE", "OFFSCREEN", "DEFUNCT"))
# States that say how a thing is built, which are kept; a state that says how it is now (checked, selected, expanded,
# unavailable) is said when the window is learned and never kept.
STRUCTURAL = frozenset((
	"READONLY", "MULTILINE", "REQUIRED", "HASPOPUP", "HASPOPUP_DIALOG", "HASPOPUP_GRID", "HASPOPUP_LIST", "HASPOPUP_TREE",
	"CHECKABLE", "PROTECTED", "MODAL", "MULTISELECTABLE", "AUTOCOMPLETE", "EDITABLE"))
# What a kind of part read from a picture is called, and NVDA's name for the nearest kind (tests/nvda_objects.json).
PICTURE_KINDS = {
	"menu bar": "MENUBAR", "toolbar": "TOOLBAR", "row of tabs": "TABCONTROL", "button": "BUTTON", "edit field": "EDITABLETEXT",
	"list": "LIST", "tree": "TREEVIEW", "table": "TABLE", "slider": "SLIDER", "check box": "CHECKBOX",
	"radio button": "RADIOBUTTON", "link": "LINK", "text": "STATICTEXT", "picture": "GRAPHIC", "chart": "CHART",
	"drawing area": "CANVAS", "scroll bar": "SCROLLBAR", "status bar": "STATUSBAR", "heading": "HEADING", "icon": "ICON"}
PART_KINDS = tuple(kind for kind in PICTURE_KINDS if kind not in ("heading", "icon"))
# What the overlay calls an item it found in a picture (overlay.py, layout.py), as a kind of part.
_OVERLAY_KINDS = {"button": "button", "field": "edit field", "heading": "heading", "link": "link", "checkbox": "check box",
	"radio": "radio button"}

# What NVDA calls each kind in English where that is not its name in small letters (controlTypes/role.py of NVDA
# 2026.3.1, through tests/nvda_objects.json; tests/test_windowlearn.py holds this against that file). Used only for a
# thing that was not asked one by one: one that was has the word the running NVDA says, in the user's language.
ROLE_WORDS = {
	"TITLEBAR": "title bar", "CHECKBOX": "check box", "RADIOBUTTON": "radio button", "STATICTEXT": "text",
	"EDITABLETEXT": "edit", "MENUBAR": "menu bar", "MENUITEM": "menu item", "POPUPMENU": "menu",
	"COMBOBOX": "combo box", "LISTITEM": "list item", "HELPBALLOON": "help balloon", "TOOLTIP": "tool tip",
	"TREEVIEW": "tree view", "TREEVIEWITEM": "tree view item", "TABCONTROL": "tab control",
	"PROGRESSBAR": "progress bar", "SCROLLBAR": "scroll bar", "STATUSBAR": "status bar", "TABLECELL": "cell",
	"TABLECOLUMN": "column", "TABLEROW": "row", "TOOLBAR": "tool bar", "TABLECOLUMNHEADER": "column header",
	"TABLEROWHEADER": "row header", "DROPDOWNBUTTON": "drop down button", "HEADING1": "heading 1",
	"HEADING2": "heading 2", "HEADING3": "heading 3", "HEADING4": "heading 4", "HEADING5": "heading 5",
	"HEADING6": "heading 6", "BLOCKQUOTE": "block quote", "TABLEHEADER": "table header", "TABLEBODY": "table body",
	"TABLEFOOTER": "table footer", "PROPERTYPAGE": "property page", "CHECKMENUITEM": "check menu item",
	"DATEEDITOR": "date edit", "DIRECTORYPANE": "directory pane", "EMBEDDEDOBJECT": "embedded object",
	"ENDNOTE": "end note", "FOOTNOTE": "foot note", "GLASSPANE": "glass pane", "IMAGEMAP": "image map",
	"INPUTWINDOW": "input window", "RADIOMENUITEM": "radio menu item", "LAYEREDPANE": "layered pane",
	"REDUNDANTOBJECT": "redundant object", "ROOTPANE": "root pane", "EDITBAR": "edit bar", "RICHEDIT": "rich edit",
	"SCROLLPANE": "scroll pane", "SPLITPANE": "split pane", "VIEWPORT": "view port", "TEAROFFMENU": "tear off menu",
	"TEXTFRAME": "text frame", "TOGGLEBUTTON": "toggle button", "DROPLIST": "drop list",
	"SPLITBUTTON": "split button", "MENUBUTTON": "menu button", "DROPDOWNBUTTONGRID": "drop down button grid",
	"HOTKEYFIELD": "hot key field", "SPINBUTTON": "spin button", "WHITESPACE": "white space",
	"TREEVIEWBUTTON": "tree view button", "IPADDRESS": "IP address", "DESKTOPICON": "desktop icon",
	"INTERNALFRAME": "frame", "DESKTOPPANE": "desktop pane", "OPTIONPANE": "option pane",
	"COLORCHOOSER": "color chooser", "FILECHOOSER": "file chooser", "PASSWORDEDIT": "password edit",
	"FONTCHOOSER": "font chooser", "FONTNAME": "font name", "FONTSIZE": "font size", "FGCOLOR": "foreground color",
	"BGCOLOR": "background color", "DATAGRID": "data grid", "DATAITEM": "data item", "HEADERITEM": "header item",
	"THUMB": "thumb control", "CHARTELEMENT": "chart element", "DELETED_CONTENT": "deleted",
	"INSERTED_CONTENT": "inserted", "MARKED_CONTENT": "highlighted", "BUSY_INDICATOR": "busy indicator",
}


def roleWord(role):
	"""What NVDA calls a kind, in English."""
	role = str(role or "UNKNOWN").upper()
	return ROLE_WORDS.get(role, role.lower().replace("_", " "))


TOP, LEFT, CENTRE, RIGHT, BOTTOM, WHOLE = "top", "left", "centre", "right", "bottom", "whole"
# Where nothing says where things are on the screen (a web page, which is longer than what shows; a light look): the
# parts are told in their order, and no place is said.
FLOW = "flow"
# The overlay's areas of a picture (layout.AREA_ORDER), as where they are; a dialog and a panel are placed by their middle.
_AREA_STRIPS = {"top": TOP, "left": LEFT, "main": CENTRE, "right": RIGHT, "bottom": BOTTOM}
_STRIP_ORDER = (TOP, LEFT, CENTRE, RIGHT, BOTTOM, WHOLE, FLOW)
_AT = {TOP: "at the top", LEFT: "on the left", CENTRE: "in the centre", RIGHT: "on the right", BOTTOM: "at the bottom", WHOLE: "",
	FLOW: ""}
# Where a part is, by the middle of its place as shares of the window.
TOP_SHARE, BOTTOM_SHARE, LEFT_SHARE, RIGHT_SHARE, WIDE_SHARE, TALL_SHARE = 0.2, 0.82, 0.28, 0.72, 0.6, 0.34


def _clean(text, limit=80):
	"""A name as it is kept: on one line, with what looks like a secret written as [hidden]."""
	text = " ".join(str(text or "").split())
	return scrub.clean(text)[:limit] if text else ""


def share(box, window):
	"""A place on the screen as shares of its window: (left, top, right, bottom), each from 0 to 1, or None where
	either is not known. A place is never kept as pixels: screens differ in size and scaling."""
	if not box or not window:
		return None
	try:
		width, height = float(window[2] - window[0]), float(window[3] - window[1])
		if width <= 0 or height <= 0 or box[2] <= box[0] or box[3] <= box[1]:
			return None
		found = ((box[0] - window[0]) / width, (box[1] - window[1]) / height, (box[2] - window[0]) / width, (box[3] - window[1]) / height)
	except (TypeError, IndexError, ValueError):
		return None
	return tuple(round(min(1.0, max(0.0, value)), 3) for value in found)


class Thing:
	"""One thing of a window, as it was learned: structure only. role is NVDA's name for its kind and roleText what
	NVDA calls it; box is its place as shares of the window; up is the id of the thing it is inside of. source says
	whether NVDA or the picture told of it; guess, that its name was read from the picture and nothing confirmed it.
	items and sample are for a list, tree or table: how many items it has and the names of a few, which are said and
	never kept. There is no value here, and no typed text."""

	__slots__ = (
		"id", "up", "role", "roleText", "name", "states", "shortcut", "actions", "patterns", "windowClass", "controlId",
		"framework", "box", "group", "row", "column", "rows", "columns", "labelledBy", "controls", "flowsTo", "flowsFrom",
		"source", "guess", "items", "sample", "headers", "low", "high", "text", "focusable", "asked", "area")

	def __init__(self, ident, role="UNKNOWN", name="", roleText="", up=None, **more):
		self.id, self.up = int(ident), up
		self.role = str(role or "UNKNOWN").upper()
		self.roleText = " ".join(str(roleText or "").split()) or roleWord(self.role)
		self.name = _clean(name)
		self.states = [str(state).upper() for state in more.get("states") or ()]
		self.shortcut = _clean(more.get("shortcut"), 40)
		self.actions = [_clean(action, 30) for action in more.get("actions") or () if action][:5]
		self.patterns = [_clean(pattern, 30) for pattern in more.get("patterns") or () if pattern][:10]
		self.windowClass = _clean(more.get("windowClass"), 80)
		self.controlId = int(more.get("controlId") or 0)
		self.framework = _clean(more.get("framework"), 30)
		box = more.get("box")
		self.box = tuple(float(value) for value in box) if box and len(box) == 4 else None
		group = more.get("group")
		self.group = tuple(int(value or 0) for value in group[:3]) if group else None
		self.row, self.column = int(more.get("row") or 0), int(more.get("column") or 0)
		self.rows, self.columns = int(more.get("rows") or 0), int(more.get("columns") or 0)
		self.labelledBy = _clean(more.get("labelledBy"))
		self.controls = [_clean(name) for name in more.get("controls") or () if name][:6]
		self.flowsTo, self.flowsFrom = _clean(more.get("flowsTo")), _clean(more.get("flowsFrom"))
		self.source = more.get("source") or NVDA
		self.guess = bool(more.get("guess"))
		self.items = int(more.get("items") or 0)
		self.sample = [_clean(name) for name in more.get("sample") or () if name][:OVERVIEW_NAMES]
		self.headers = [_clean(name, 40) for name in more.get("headers") or () if name][:24]
		self.low, self.high = more.get("low"), more.get("high")
		self.text = bool(more.get("text"))
		self.focusable = bool(more.get("focusable"))
		self.asked = bool(more.get("asked", True))
		# The area of the picture it was found in, as the overlay names it (layout.py): top, left, main, right, bottom.
		self.area = more.get("area") or ""

	def kept(self):
		"""The facts of this thing that are written to the file, besides its kind and name."""
		data = {"i": self.id, "r": self.role}
		if self.up is not None:
			data["u"] = self.up
		if self.box:
			data["b"] = [int(round(value * 1000)) for value in self.box]
		for key, value in (("k", self.shortcut), ("lb", self.labelledBy), ("ft", self.flowsTo), ("ff", self.flowsFrom),
				("cls", self.windowClass), ("fw", self.framework)):
			if value:
				data[key] = value
		for key, value in (("cid", self.controlId), ("n", self.items)):
			if value:
				data[key] = value
		if self.group and any(self.group):
			data["g"] = list(self.group)
		if self.rows or self.columns:
			data["rc"] = [self.rows, self.columns]
		if self.row or self.column:
			data["cell"] = [self.row, self.column]
		for key, value in (("c", self.controls), ("h", self.headers), ("a", self.actions), ("p", self.patterns)):
			if value:
				data[key] = list(value)
		built = sorted(state for state in self.states if state in STRUCTURAL)
		if built:
			data["s"] = built
		if self.source != NVDA:
			data["src"] = self.source
		if self.guess:
			data["q"] = 1
		if self.low is not None and self.high is not None:
			data["lo"], data["hi"] = self.low, self.high
		if self.focusable:
			data["f"] = 1
		if self.area:
			data["ar"] = self.area
		return data

	@classmethod
	def fromKept(cls, roleText, name, data):
		"""A thing from its line in the file: its kind and name as the line says them now, the rest from its brackets."""
		box = data.get("b")
		cell, size = data.get("cell") or (0, 0), data.get("rc") or (0, 0)
		return cls(
			data.get("i", 0), data.get("r") or "UNKNOWN", name, roleText, data.get("u"),
			states=data.get("s"), shortcut=data.get("k"), actions=data.get("a"), patterns=data.get("p"),
			windowClass=data.get("cls"), controlId=data.get("cid"), framework=data.get("fw"),
			box=[value / 1000.0 for value in box] if isinstance(box, list) and len(box) == 4 else None, group=data.get("g"),
			row=cell[0], column=cell[1], rows=size[0], columns=size[1], labelledBy=data.get("lb"), controls=data.get("c"),
			flowsTo=data.get("ft"), flowsFrom=data.get("ff"), source=data.get("src") or NVDA, guess=data.get("q"),
			items=data.get("n"), headers=data.get("h"), low=data.get("lo"), high=data.get("hi"), focusable=data.get("f"),
			area=data.get("ar"))


class Part:
	"""What the model that sees found in one part of a picture: a kind of part, the words on it, and whether those
	words were found in the text read from the picture (guess is True where they were not)."""

	__slots__ = ("kind", "name", "guess")

	def __init__(self, kind, name="", guess=False):
		self.kind, self.name, self.guess = kind, _clean(name, 60), bool(guess)


class Map:
	"""One window, dialog or page as it was learned. ident tells it apart from the program's other windows
	(appaccess.windowId, pageId). things are in reading order. asked of found: how many of the objects that are
	something to use or a part of the window were asked one by one; left: how many were not, because a limit was
	reached; hidden: how many were not showing."""

	def __init__(self, program="", title="", ident=None, kind="window", mode=DEEP, things=(), **more):
		self.program = " ".join(str(program or "").split())
		self.title = _clean(title, 120) or "a window without a title"
		self.ident = dict(ident or {})
		self.kind = kind
		self.mode = mode if mode in MODES else DEEP
		self.things = list(things)
		self.site = more.get("site") or ""
		self.product = _clean(more.get("product"), 60)
		self.kinds = tuple(more.get("kinds") or ())
		self.windowClass = _clean(more.get("windowClass"), 80)
		self.toolkit = more.get("toolkit") or ""
		self.day = more.get("day") or time.strftime("%Y-%m-%d")
		self.nvda, self.visionclaw = more.get("nvda") or "", more.get("visionclaw") or ""
		self.asked, self.found = int(more.get("asked") or 0), int(more.get("found") or 0)
		self.left, self.hidden = int(more.get("left") or 0), int(more.get("hidden") or 0)
		self.texts = int(more.get("texts") or 0)
		self.focus = more.get("focus")
		self.notes = [" ".join(str(note).split()) for note in more.get("notes") or () if note]
		self.parts = dict(more.get("parts") or {})
		self.main = more.get("main") or ""
		self.highlighted = _clean(more.get("highlighted"), 60)
		self.lens = more.get("lens")
		self.fromMemory = bool(more.get("fromMemory"))
		self.chart = dict(more.get("chart") or {})
		self.game = more.get("game") or ""
		self.browse = bool(more.get("browse"))
		# "" for a quick or a deep look; NOW for a look at what NVDA knows now for a question about one thing, which is
		# never kept; INSPECTED for the lesser record that the accessibility inspection leaves.
		self.light = more.get("light") or ""
		self._byId = None
		self._regions = None

	def thing(self, ident):
		if self._byId is None:
			self._byId = {thing.id: thing for thing in self.things}
		return self._byId.get(ident)

	def where(self):
		"""The program or website in words."""
		return f"the website {self.site}" if self.site else f"the program {self.program}" if self.program else "this program"

	def regions(self):
		if self._regions is None:
			self._regions = regions(self)
		return self._regions

	def look(self):
		"""Which look this is, as the file names it: LIGHT, QUICK or DEEP."""
		return LIGHT if self.light else self.mode

	def telling(self):
		"""The things that are something to use or a part of the window, without plain texts."""
		return [thing for thing in self.things if not thing.text]


# The kinds of control of a web page that take their name from the words inside them, as WAI-ARIA's "Roles supporting
# name from content" says (button, cell, checkbox, columnheader, gridcell, heading, link, menuitem, menuitemcheckbox,
# menuitemradio, option, radio, row, rowheader, switch, tab, tooltip, treeitem), in NVDA's names for them
# (tests/nvda_objects.json, NVDA 2026.3.1). Any other kind, a list, a region, a landmark, a status bar, is called only
# by the name the page gives it: the words inside it are its content. Found inside NVDA on 2026-11-23, when the words
# inside the Claude app's lists and its main landmark, the chat's messages, were kept as their names.
NAME_FROM_CONTENT = frozenset((
	"BUTTON", "TOGGLEBUTTON", "MENUBUTTON", "SPLITBUTTON", "CHECKBOX", "RADIOBUTTON", "SWITCH", "LINK", "HEADING",
	"HEADING1", "HEADING2", "HEADING3", "HEADING4", "HEADING5", "HEADING6", "MENUITEM", "CHECKMENUITEM", "RADIOMENUITEM",
	"TAB", "TREEVIEWITEM", "LISTITEM", "TABLECELL", "TABLECOLUMNHEADER", "TABLEROWHEADER", "TOOLTIP"))


def nodeName(node, role, page=False):
	"""What a control is called, for what is learned of a window or page: NVDA's name for it; on a web page, for the
	kinds of NAME_FROM_CONTENT only, else the words inside it. Never the value of a field."""
	name = node.get("name") or ""
	if not name and page and role in NAME_FROM_CONTENT:
		name = node.get("text") or ""
	return " ".join(str(name).split())


def fromObjects(raw, window=None):
	"""The things of a window from what NVDA said of its objects, in order. raw: one dictionary for each object, with id,
	up (the id of its parent), role, roleText, name, states, and for an object that was asked in depth also shortcut,
	actions, patterns, windowClass, controlId, framework, box (its place on the screen), group ((index, count, level)),
	row, column, rows, columns, labelledBy, controls, flowsTo, flowsFrom, low, high, focusable, layout (NVDA says it only
	lays out). window: the window's place on the screen. Returns (the things, how many plain texts, how many objects
	were not showing).
	What only holds other things is left out; the items of a list, a tree or a table are counted in what holds them,
	with the names of a few kept in memory only; a value is never taken."""
	byId = {item["id"]: item for item in raw}
	keptIds, things, texts, hidden = set(), [], 0, 0
	holders = {}
	# What is inside a counted item of a list, a tree or a table, a scroll bar, or a list's header is part of it, never a
	# thing of its own (found inside NVDA on 2026-11-23 in File Explorer's list of files: each row's cells and the scroll
	# bar's buttons were 121 things of the list). partOf: the id of such a part, and the list it belongs to or None.
	partOf, firstItem = {}, {}

	def insidePart(ident):
		"""(the id of the part an object is inside of, the list that part belongs to), or None where it is in none."""
		seen = 0
		while ident is not None and seen < 60:
			if ident in partOf:
				return ident, partOf[ident]
			if ident in keptIds:
				return None
			above = byId.get(ident)
			ident = above.get("up") if above else None
			seen += 1
		return None

	def keptUp(ident):
		"""The nearest thing above that is kept, or None."""
		seen = 0
		while ident is not None and seen < 60:
			if ident in keptIds:
				return ident
			above = byId.get(ident)
			ident = above.get("up") if above else None
			seen += 1
		return None

	def dataHolder(ident):
		"""The list, tree or table an item belongs to, or None."""
		seen = 0
		while ident is not None and seen < 8:
			if ident in holders:
				return holders[ident]
			above = byId.get(ident)
			if above is None or above.get("role") in LEAVES and above.get("role") not in _DATA_HOLDERS:
				return None
			ident = above.get("up")
			seen += 1
		return None

	for at, item in enumerate(raw):
		role = str(item.get("role") or "UNKNOWN").upper()
		states = [str(state).upper() for state in item.get("states") or ()]
		name = " ".join(str(item.get("name") or "").split())
		if at == 0 and item.get("up") is None and role in _ROOTS:
			# The window, dialog or page itself is what is being told, not a thing inside it.
			continue
		if any(state in _OUT_OF_SIGHT for state in states):
			hidden += 1
			continue
		inside = insidePart(item.get("up"))
		if inside is not None:
			part, holder = inside
			partOf[item["id"]] = holder
			# The names in a list's header are its columns; without a header, the names inside its first item.
			if holder is not None and name and len(holder.headers) < 24 and name not in holder.headers and (
					role in ("HEADERITEM", "TABLECOLUMNHEADER") or firstItem.get(holder.id) == part):
				holder.headers.append(_clean(name, 40))
			continue
		if role == "SCROLLBAR":
			partOf[item["id"]] = None
			continue
		if role == "HEADER":
			holder = dataHolder(item.get("up"))
			if holder is not None:
				partOf[item["id"]] = holder
				# The header's own items name the columns; what the first item holds then adds none.
				firstItem[holder.id] = None
				continue
		if role in _DATA or role == "TABLECOLUMNHEADER":
			holder = dataHolder(item.get("up"))
			if holder is not None:
				if role == "TABLECOLUMNHEADER":
					if name and name not in holder.headers:
						holder.headers.append(_clean(name, 40))
				elif role in ("TABLECELL", "TABLEROWHEADER"):
					pass  # counted through the table's own rows and columns
				else:
					holder.items += 1
					if name and len(holder.sample) < OVERVIEW_NAMES:
						holder.sample.append(_clean(name))
					partOf[item["id"]] = holder
					firstItem.setdefault(holder.id, item["id"])
				continue
		if role in _HOLDERS or (role in _GROUPS and not name) or (item.get("layout") and not name and role not in LEAVES):
			continue
		text = role in _TEXTS or role.startswith("HEADING")
		if text and role in _TEXTS:
			texts += 1
		box = share(item.get("box"), window)
		thing = Thing(
			item["id"], role, name, item.get("roleText"), keptUp(item.get("up")), states=states, shortcut=item.get("shortcut"),
			actions=item.get("actions"), patterns=item.get("patterns"), windowClass=item.get("windowClass"),
			controlId=item.get("controlId"), framework=item.get("framework"), box=box, group=item.get("group"),
			row=item.get("row"), column=item.get("column"), rows=item.get("rows"), columns=item.get("columns"),
			labelledBy=item.get("labelledBy"), controls=item.get("controls"), flowsTo=item.get("flowsTo"),
			flowsFrom=item.get("flowsFrom"), low=item.get("low"), high=item.get("high"), text=role in _TEXTS,
			focusable=item.get("focusable") or "FOCUSABLE" in states, asked=item.get("asked", True),
			items=item.get("items"))
		keptIds.add(thing.id)
		things.append(thing)
		if role in _DATA_HOLDERS:
			holders[thing.id] = thing
	return things, texts, hidden


def fromPicture(items, size, start=1):
	"""The things of a window from what plain code found in its picture (the overlay's items: kind "text" or "icon",
	role, text or name, box in the picture's pixels). size: the picture's (width, height). Every one of them is from the
	picture, and the map says so."""
	things = []
	window = (0, 0, size[0], size[1])
	for at, item in enumerate(items):
		kind = _OVERLAY_KINDS.get(item.get("role") or "")
		name = item.get("plain") or item.get("name") or (item.get("text") if item.get("kind") == "text" else "") or ""
		if kind is None:
			kind = "text" if item.get("kind") == "text" else "icon" if name else "picture"
		role = PICTURE_KINDS[kind]
		things.append(Thing(start + at, role, name, kind, None, box=share(item.get("box"), window), source=PICTURE,
			text=role == "STATICTEXT", states=["CHECKED"] if item.get("checked") else (), area=item.get("area")))
	return things


# --- The parts of a window ---

class Region:
	"""One part of a window: what holds it (head, a thing, or None for things that are only near each other), where it
	is, and the things in it in reading order."""

	__slots__ = ("key", "strip", "head", "things", "box", "picture")

	def __init__(self, key, strip, head=None, things=(), box=None, picture=False):
		self.key, self.strip, self.head, self.things, self.box = key, strip, head, list(things), box
		# From a picture: its plain texts are things of it too, since a picture does not say what a text is.
		self.picture = picture


def stripOf(box):
	"""Where a place is in its window, in a word, by its middle and its size as shares of the window."""
	if not box:
		return CENTRE
	left, top, right, bottom = box
	across, down = (left + right) / 2.0, (top + bottom) / 2.0
	width, height = right - left, bottom - top
	if down < TOP_SHARE and height < TALL_SHARE:
		return TOP
	if down > BOTTOM_SHARE and height < TALL_SHARE:
		return BOTTOM
	if width >= WIDE_SHARE:
		return CENTRE
	if across < LEFT_SHARE:
		return LEFT
	if across > RIGHT_SHARE:
		return RIGHT
	return CENTRE


def _union(boxes):
	boxes = [box for box in boxes if box]
	if not boxes:
		return None
	return (min(box[0] for box in boxes), min(box[1] for box in boxes), max(box[2] for box in boxes), max(box[3] for box in boxes))


def _order(box):
	return (round(box[1], 2), box[0]) if box else (2.0, 2.0)


def regions(found):
	"""The parts of a window, in the order a person reads them: top, left, centre, right, bottom. A menu bar, a tool
	bar, a row of tabs, a tree, a list, a table, a document or a status bar is a part with what it holds; a named group
	of controls is a part; what is left is put together by where it is. A window of few things is one part."""
	picture = found.mode == QUICK
	things = list(found.things) if picture else found.telling()
	byId = {thing.id: thing for thing in found.things}

	def above(thing):
		seen, ident = 0, thing.up
		while ident is not None and seen < 60:
			up = byId.get(ident)
			if up is None:
				return
			yield up
			ident, seen = up.up, seen + 1

	heads = [thing for thing in things if thing.role in LEAVES and not any(up.role in LEAVES for up in above(thing))]
	headIds = {thing.id for thing in heads}
	if not heads and len([thing for thing in things if picture or not thing.text]) <= FEW_THINGS:
		return [Region(WHOLE, WHOLE, None, things, _union(thing.box for thing in things), picture)] if things else []
	if picture and any(thing.area for thing in things):
		# The areas plain code found in the picture, by what divides it (layout.py): they say more than places alone.
		areas = {}
		for thing in things:
			areas.setdefault(thing.area or "main", []).append(thing)
		found_ = [Region(area, _AREA_STRIPS.get(area) or stripOf(_union(thing.box for thing in members)), None, members,
			_union(thing.box for thing in members), True) for area, members in areas.items()]
		return sorted(found_, key=lambda region: (_STRIP_ORDER.index(region.strip), _order(region.box)))
	# No thing has a place: the parts are told in their order.
	flow = not any(thing.box for thing in things)

	def strip(box):
		# A thing whose place is not known, among things whose place is: no place is said for it.
		return FLOW if flow or not box else stripOf(box)

	made = {head.id: Region(f"r{head.id}", strip(head.box), head, [], head.box) for head in heads}
	loose = []
	for thing in things:
		if thing.id in headIds:
			continue
		holder = next((up for up in above(thing) if up.id in headIds), None)
		if holder is not None:
			made[holder.id].things.append(thing)
		else:
			loose.append(thing)
	# A named group that holds loose things is a part of its own.
	groups = {}
	rest = []
	for thing in loose:
		group = next((up for up in above(thing) if up.role in _GROUPS and up.name and up.role != "DIALOG"), None)
		if group is not None:
			groups.setdefault(group.id, []).append(thing)
		elif not (thing.role in _GROUPS and thing.name and any(group.id == thing.id for group in ())):
			rest.append(thing)
	for ident, members in groups.items():
		group = byId[ident]
		members = [member for member in members if member.id != ident]
		if len(members) >= 2:
			box = group.box or _union(member.box for member in members)
			made[ident] = Region(f"r{ident}", strip(box), group, members, box)
		else:
			rest += members
	# A named group that became a part is not also a loose thing.
	rest = [thing for thing in rest if thing.id not in made]
	strips = {}
	for thing in rest:
		if thing.role in _GROUPS and thing.name:
			continue
		strips.setdefault(strip(thing.box), []).append(thing)
	for where, members in strips.items():
		made[where] = Region(where, where, None, members, _union(member.box for member in members), picture)

	def first(region):
		return min([thing.id for thing in region.things] + ([region.head.id] if region.head is not None else []) or [0])

	return sorted(made.values(), key=lambda region: (_STRIP_ORDER.index(region.strip), _order(region.box), first(region)))


# --- Words ---

def _count(number, word, many=None):
	return f"{number} {word if number == 1 else many or plural(word)}"


def plural(word):
	"""More than one of a kind, as it is said: buttons, check boxes, entries."""
	word = str(word or "thing")
	if word.endswith(("s", "x", "ch", "sh")):
		return word + "es"
	if word.endswith("y") and len(word) > 1 and word[-2] not in "aeiou":
		return word[:-1] + "ies"
	return word + "s"


def _listed(names, limit=None, what=""):
	"""Names in a row: "A, B and C", and where there are more than limit, how many more: nothing is dropped unsaid."""
	names = [name for name in names if name]
	more = 0
	if limit is not None and len(names) > limit:
		more, names = len(names) - limit, names[:limit]
	if not names:
		return ""
	if more:
		return ", ".join(names) + f" and {more} more" + (f" {what}" if what else "")
	if len(names) == 1:
		return names[0]
	return ", ".join(names[:-1]) + " and " + names[-1]


def calling(thing, article=True):
	"""What a thing is called when it is spoken of: the button Save, a button without a name, the list Cargo; a name
	that was read from the picture and that nothing confirmed is said to be a guess."""
	kind = thing.roleText or "control"
	if not thing.name:
		return f"{_a(kind)} without a name" if article else f"{kind} without a name"
	if thing.guess:
		return f"{_a(kind)} that is probably {thing.name}" if article else f"{kind}, probably {thing.name}"
	return f"the {kind} {thing.name}" if article else f"{kind} {thing.name}"


def named(thing, unnamed="one without a name"):
	"""A thing's name in a row of names; a name that is only a guess from the picture is said as one."""
	if not thing.name:
		return unnamed
	return f"probably {thing.name}" if thing.guess else thing.name


def _a(word):
	return ("an " if str(word)[:1].lower() in "aeiou" else "a ") + str(word)


def _sentence(text):
	text = " ".join(str(text or "").split())
	if not text:
		return ""
	text = text[:1].upper() + text[1:]
	return text if text[-1] in ".!?" else text + "."


def _kindCounts(things):
	"""The things of a part by kind, most first: [(kind, [things])]."""
	byKind = {}
	for thing in things:
		byKind.setdefault(thing.roleText or "control", []).append(thing)
	return sorted(byKind.items(), key=lambda pair: (-len(pair[1]), pair[0]))


def headText(head):
	"""A part's own thing in a few words, with what it holds in numbers: the list Cargo, 12 items."""
	said = calling(head) if head.name else f"{_a(head.roleText)}"
	if head.role in ("TABLE", "DATAGRID") and (head.rows or head.columns):
		said += f", {_count(head.rows, 'row')} and {_count(head.columns, 'column')}"
	elif head.items:
		said += f", {_count(head.items, 'item')}"
	return said


def regionName(region):
	"""What a part is called when it is spoken of."""
	if region.head is not None:
		return calling(region.head) if region.head.name else f"the {region.head.roleText}"
	things = region.things if region.picture else [thing for thing in region.things if not thing.text] or region.things
	kinds = _kindCounts(things)
	if not kinds:
		return "an empty part"
	kind, of = kinds[0]
	if len(kinds) == 1 and len(of) == 1:
		return calling(of[0])
	if len(kinds) == 1 and len(of) <= 3 and all(thing.name for thing in of):
		return f"the {plural(kind)} {_listed([thing.name for thing in of])}"
	if region.strip == WHOLE:
		return "the window's things"
	if region.strip == FLOW:
		return f"the {len(of)} {plural(kind)} outside its other parts" if len(kinds) == 1 else "the things outside its other parts"
	if len(kinds) == 1:
		return f"the {len(of)} {plural(kind)} {_AT[region.strip]}"
	return f"the part {_AT[region.strip]}"


def regionBrief(region):
	"""What a part is, where it is named for the first time: its own thing, or how many of each kind it holds."""
	if region.head is not None:
		return regionName(region)
	things = region.things if region.picture else [thing for thing in region.things if not thing.text] or region.things
	kinds = _kindCounts(things)
	if len(kinds) <= 1:
		return regionName(region)
	return _listed([_count(len(of), kind) for kind, of in kinds])


def naming(found, thing):
	"""What a thing is called among the others: a part of the window without a name is the menu bar, the tool bar."""
	if not thing.name and thing.role in LEAVES:
		return f"the {thing.roleText}"
	return calling(thing)


# Kinds of part that hold other things: a model names one of them several times, once for each word it sees in it
# (Qwen3.5 9B listed a chart as eight charts, one for each number, tests/live_windowlearn.py, 2026-11-23). Plain code
# makes one part of them, with the words together.
_HOLDING_KINDS = ("menu bar", "toolbar", "row of tabs", "list", "tree", "table", "status bar", "chart", "drawing area")


def partsText(parts, names=OVERVIEW_NAMES + 2):
	"""What the model that sees named in one part of a picture, put together by kind and said in a row: a part that
	holds things once, with the words read in it; controls of one kind counted, with their names; a name that was not
	read in the picture said as a guess."""
	said, byKind = [], {}
	for part in parts:
		byKind.setdefault(part.kind, []).append(part)
	for kind, of in byKind.items():
		certain = [part.name for part in of if part.name and not part.guess]
		guessed = [part.name for part in of if part.name and part.guess]
		if kind in _HOLDING_KINDS:
			word = _a(kind)
			if certain:
				word += " with " + _listed(certain, names)
			elif guessed:
				word += f" that is probably {guessed[0]}"
			said.append(word)
		elif len(of) == 1:
			part = of[0]
			said.append(_a(kind) + (f" that is probably {part.name}" if part.guess and part.name else f" {part.name}" if part.name else ""))
		else:
			listed = _listed(certain + [f"probably {name}" for name in guessed], names)
			said.append(f"{_count(len(of), kind)}" + (f": {listed}" if listed else ""))
	return "; ".join(said)


def regionLine(found, region, names=OVERVIEW_NAMES, lead=True, sample=True):
	"""One part in one sentence: where it is, what it is, how much it holds, and the names of a few things of it.
	sample: also the names of the first items of a list, a tree or a table, which are said and never kept in the file."""
	at = _AT[region.strip]
	picture = found.mode == QUICK
	parts = found.parts.get(region.key) or ()
	said = []
	if picture and parts:
		# What the model that sees named in this part, checked against the text read from the picture.
		body = partsText(parts)
	elif region.head is not None:
		body = headText(region.head)
		members = [thing for thing in region.things if not thing.text]
		if members:
			kinds = _kindCounts(members)
			kind, of = kinds[0]
			if len(kinds) == 1:
				body += f", {_count(len(of), kind)}: " + _listed([named(thing) for thing in of], names)
			else:
				body += f", {_count(len(members), 'thing')}: " + _listed([named(thing, _a(thing.roleText)) for thing in members], names)
		elif region.head.sample and sample:
			body += ", the first " + ("is " if len(region.head.sample) == 1 else "are ") + _listed(region.head.sample)
	else:
		for kind, of in _kindCounts(region.things if picture else [thing for thing in region.things if not thing.text] or region.things):
			if len(of) == 1 and not of[0].name:
				said.append(_a(kind) + " without a name")
			elif len(of) == 1:
				said.append(calling(of[0]))
			else:
				said.append(f"{_count(len(of), kind)}: " + _listed([named(thing) for thing in of], names))
		body = "; ".join(said)
	if not body:
		return ""
	if not lead or not at:
		return _sentence(body)
	return _sentence(f"{at}{', from the picture' if picture and parts else ''}: {body}")


# --- Relations ---

def siblings(found, thing):
	"""The things beside a thing in what holds it, in order, without plain texts: (those before it, those after it).
	In a window learned from its picture nothing says what holds what: there, the things of the same part."""
	if found.mode == QUICK:
		region = regionOf(found, thing)
		same = [other for other in (region.things if region is not None else ()) if other is thing or not other.text]
	else:
		same = [other for other in found.telling() if other.up == thing.up]
	if thing not in same:
		return [], []
	at = same.index(thing)
	return same[:at], same[at + 1:]


def holderOf(found, thing):
	"""The thing a thing is inside of, or None."""
	return found.thing(thing.up) if thing.up is not None else None


def regionOf(found, thing):
	for region in found.regions():
		if region.head is thing or thing in region.things:
			return region
	return None


def placeInGroup(found, thing):
	"""A thing's place among the things like it: (which, of how many), from NVDA where it says so, else counted among
	the things of its kind beside it; None where it stands alone."""
	if thing.group and thing.group[0] and thing.group[1]:
		return thing.group[0], thing.group[1]
	before, after = siblings(found, thing)
	same = [other for other in before + after if other.role == thing.role]
	if not same:
		return None
	return len([other for other in before if other.role == thing.role]) + 1, len(same) + 1


_ORDINAL = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth", 7: "seventh", 8: "eighth", 9: "ninth",
	10: "tenth"}


def _nth(number):
	return _ORDINAL.get(number) or f"number {number}"


def neighbours(found, thing, among=None):
	"""What is nearest to a thing on each side, by where things are as shares of the window: {"left": thing, "right":
	..., "above": ..., "below": ...}, each only where something is there. among: the things to look among."""
	if not thing.box:
		return {}
	left, top, right, bottom = thing.box
	found_ = {}
	best = {}
	for other in among if among is not None else found.telling():
		if other is thing or not other.box or other.id == thing.up or other.up == thing.id:
			continue
		oleft, otop, oright, obottom = other.box
		overlapDown = min(bottom, obottom) - max(top, otop)
		overlapAcross = min(right, oright) - max(left, oleft)
		# Something that holds the thing, or that it holds, is not beside it.
		if oleft <= left and otop <= top and oright >= right and obottom >= bottom:
			continue
		if left <= oleft and top <= otop and right >= oright and bottom >= obottom:
			continue
		if overlapDown > 0:
			if oright <= left + 0.005 and (left - oright) < best.get("left", 9):
				best["left"], found_["left"] = left - oright, other
			if oleft >= right - 0.005 and (oleft - right) < best.get("right", 9):
				best["right"], found_["right"] = oleft - right, other
		if overlapAcross > 0:
			if obottom <= top + 0.005 and (top - obottom) < best.get("above", 9):
				best["above"], found_["above"] = top - obottom, other
			if otop >= bottom - 0.005 and (otop - bottom) < best.get("below", 9):
				best["below"], found_["below"] = otop - bottom, other
	return found_


def relationLines(found, thing):
	"""What is known of how one thing relates to the others, each as one sentence and only where it was found: what it
	is inside of, what labels it, what it controls, where what it shows goes on, its place among the things like it,
	and what is before and after it."""
	lines = []
	holder = holderOf(found, thing)
	region = regionOf(found, thing)
	if holder is not None and holder.role not in ("DIALOG",):
		lines.append(f"It is inside {calling(holder) if holder.name else 'the ' + holder.roleText}.")
	elif region is not None and region.head is not None and region.head is not thing:
		lines.append(f"It is inside {regionName(region)}.")
	if thing.labelledBy and thing.labelledBy != thing.name:
		lines.append(f"Its label is the text {thing.labelledBy}.")
	if thing.controls:
		lines.append(f"It controls {_listed(thing.controls)}.")
	if thing.flowsTo:
		lines.append(f"What it shows goes on in {thing.flowsTo}.")
	if thing.flowsFrom:
		lines.append(f"It goes on from {thing.flowsFrom}.")
	place = placeInGroup(found, thing)
	if place:
		lines.append(f"It is the {_nth(place[0])} of {_count(place[1], thing.roleText)}.")
	before, after = siblings(found, thing)
	if before:
		lines.append(f"Before it is {naming(found, before[-1])}.")
	if after:
		lines.append(f"After it is {naming(found, after[0])}.")
	return lines


# --- The lens of a kind of program (claw/lenses.md) ---

LENS_FILE = "lenses.md"
BUILT_IN_LENSES = os.path.join(os.path.dirname(os.path.abspath(__file__)), LENS_FILE)
QUESTIONS = (1, 3, 4, 5, 6)


class Lens:
	"""What a blind keyboard user needs first in one kind of program: data, never a key of a program."""

	__slots__ = ("name", "programs", "kinds", "words", "marks", "main", "looks", "questions", "says")

	def __init__(self, name, programs=(), kinds=(), words=(), marks=(), main=(), looks=(), questions=(), says=""):
		self.name = name
		self.programs, self.kinds, self.words = tuple(programs), tuple(kinds), tuple(words)
		self.marks, self.main, self.looks = tuple(marks), tuple(main), tuple(looks)
		self.questions = tuple(questions)
		self.says = " ".join(str(says or "").split())


def _cells(text):
	return [" ".join(cell.split()) for cell in str(text or "").split(",") if cell.strip()]


def readLenses(text):
	"""The lenses of a lenses.md: the rows of its table, in order. A row without a name, or the table's own heading,
	is left out."""
	found = []
	for line in str(text or "").replace("\r\n", "\n").split("\n"):
		line = line.strip()
		if not line.startswith("|"):
			continue
		cells = [cell.strip() for cell in line.strip("|").split("|")]
		if len(cells) < 9 or not cells[0] or cells[0].lower() == "lens" or set(cells[0]) <= set("-: "):
			continue
		questions = tuple(int(number) for number in re.findall(r"\d", cells[7]) if int(number) in QUESTIONS)
		found.append(Lens(
			cells[0].lower(), [cell.lower() for cell in _cells(cells[1])], [cell.lower() for cell in _cells(cells[2])],
			[cell.lower() for cell in _cells(cells[3])], [cell.upper() for cell in _cells(cells[4])],
			[cell.upper() for cell in _cells(cells[5])], [cell.lower() for cell in _cells(cells[6])], questions, cells[8]))
	return found


def _readLensFile(path):
	try:
		with open(path, encoding="utf-8") as f:
			return readLenses(f.read())
	except (OSError, UnicodeDecodeError):
		return []


LENSES = _readLensFile(BUILT_IN_LENSES)


class LensTable:
	"""VisionClaw's own lenses and the user's (the file lenses.md in the data folder, whose rows win by their name)."""

	def __init__(self, userPath=None, builtIn=None):
		self.userPath = userPath
		self._builtIn = list(LENSES if builtIn is None else builtIn)
		self._lock = threading.RLock()
		self._yours, self._stamp = [], None

	def all(self):
		yours = []
		if self.userPath:
			with self._lock:
				try:
					stamp = os.path.getmtime(self.userPath)
				except OSError:
					stamp, self._yours = None, []
				if stamp is not None and stamp != self._stamp:
					self._yours = _readLensFile(self.userPath)
				self._stamp = stamp
				yours = list(self._yours)
		names = {lens.name for lens in yours}
		return yours + [lens for lens in self._builtIn if lens.name not in names]


def _hasWord(text, phrase):
	return bool(phrase) and f" {phrase} " in f" {text} "


def lensFor(program="", kinds=(), names="", asked="", roles=(), table=None):
	"""The lens for where the user is, or None where none fits, the first that fits of: a word of the lens in what the
	user asked; the program's name; a word of the lens in the name its maker gave it or the window's title; the kind
	of program; a kind of part the window has. names: the maker's name for the program and the window's title."""
	lenses = table.all() if table is not None else LENSES
	said, called = plainText(asked), plainText(names)
	program = str(program or "").lower()
	kinds = [str(kind).lower() for kind in kinds or ()]
	roles = {str(role).upper() for role in roles or ()}
	for test in (
			lambda lens: any(_hasWord(said, plainText(word)) for word in lens.words),
			lambda lens: bool(program) and program in lens.programs,
			lambda lens: any(_hasWord(called, plainText(word)) for word in lens.words),
			lambda lens: any(kind in lens.kinds for kind in kinds),
			lambda lens: any(role in lens.marks for role in roles)):
		for lens in lenses:
			if test(lens):
				return lens
	return None


def mainRegion(found, lens=None):
	"""The part that holds the main work: the one the model chose from the picture, else the first of the lens's kinds
	that the window has, else the largest part in the centre; None in a window of one part."""
	parts = found.regions()
	if len(parts) < 2:
		return None
	if found.main:
		chosen = next((region for region in parts if region.key == found.main), None)
		if chosen is not None:
			return chosen
	lens = lens if lens is not None else found.lens
	if lens is not None:
		for role in lens.main:
			for region in parts:
				if region.head is not None and region.head.role == role:
					return region
	centre = [region for region in parts if region.strip == CENTRE and region.box]
	if centre:
		return max(centre, key=lambda region: (region.box[2] - region.box[0]) * (region.box[3] - region.box[1]))
	return None


def mainName(found, region):
	"""What the part with the main work is called: its own thing; in a picture, what the model saw it to be and where
	it is; else where it is."""
	if region.head is not None or not region.picture:
		return regionName(region)
	holding = next((part.kind for part in found.parts.get(region.key, ()) if part.kind in _HOLDING_KINDS), "")
	at = _AT[region.strip]
	return f"the {holding} {at}".strip() if holding else (f"the part {at}" if at else "the window")


def lookedFor(found, lens=None):
	"""The things of the window whose names have a word the lens looks for, in order: what this kind of program
	usually has, found here."""
	lens = lens if lens is not None else found.lens
	if lens is None:
		return []
	hits = []
	for thing in found.telling():
		name = plainText(thing.name)
		if name and any(_hasWord(name, plainText(word)) for word in lens.looks) and thing not in hits:
			hits.append(thing)
	return hits


# --- What is said ---

# How to move, said as Windows and NVDA name the keys. Tab and Shift+Tab, and F6, are in the notes on Windows' keys
# (claw/knowledge/windows-keyboard.md); NVDA+Space, Enter and Escape for browse mode and focus mode are in NVDA's user
# guide. No key of any program is written here.
MOVE_WINDOW = "Tab and Shift+Tab move from control to control; in many programs F6 moves between the parts of the window."
MOVE_DIALOG = "Tab and Shift+Tab move from control to control; Enter presses the default button and Escape closes the dialog."
MOVE_PAGE = (
	"NVDA reads this page in browse mode: the arrow keys read it; on a field to type in, Enter switches to focus mode, "
	"Escape switches back, and NVDA+Space switches between the two at any time.")
MOVE_PICTURE = (
	"This is from the picture alone, which does not show how the keyboard moves here; in most windows Tab and Shift+Tab "
	"move from control to control. Say: deep learn this window, to have NVDA asked about every control.")
# Said where NVDA knows almost nothing of a window, so that what the picture shows is all there is.
LITTLE_KNOWN = (
	"NVDA knows almost nothing in this window, so this is what its picture shows. NVDA+Alt+O opens VisionClaw's overlay, "
	"where the arrow keys move through what the picture shows and Enter clicks a thing.")
HEAR_MORE = "Say: tell me more, only the keys, where is, or give me a tour."


def _whatItIs(found):
	kind = {"dialog": "the dialog", "page": "the page"}.get(found.kind, "the window")
	lead = f"This is {kind} {found.title}"
	if found.site:
		return f"{lead} on {found.where()}."
	lead += f" of {found.where()}"
	if found.kinds:
		lead += f", {_a(found.kinds[0])}"
	return lead + "."


def lookText(found):
	"""How it was learned and how much there is, in one sentence, with what a limit left out."""
	things = found.telling()
	parts = found.regions()
	if found.mode == QUICK:
		lead = f"Quick look, from the picture alone: {_count(len(found.things), 'thing')}"
	elif found.light == INSPECTED:
		lead = (f"A light look, from the accessibility inspection, which read kinds, names and what holds what, without "
			f"places and without shortcuts: {_count(len(things), 'thing')}")
	elif found.light:
		lead = f"From what NVDA knows now, not asked in depth and not kept: {_count(len(things), 'thing')}"
	else:
		lead = f"Deep look: {_count(len(things), 'thing')} NVDA knows"
	if len(parts) > 1:
		lead += f" in {_count(len(parts), 'part')}"
	lead += "."
	if found.left:
		lead += (f" {found.asked} of {found.found} objects were asked one by one before a limit was reached; the other "
			f"{found.left} are counted by their kind and name only.")
	if found.fromMemory:
		lead = f"From what VisionClaw learned on {found.day}. " + lead
	return lead


def keysShown(found):
	"""The things that show a shortcut of their own, in order."""
	return [thing for thing in found.telling() if thing.shortcut]


def hereText(found, focus_=None):
	"""Where the user is in the window, in one sentence, or "" where that is not known. focus_: (role, name) of the
	control that has the focus."""
	thing = found.thing(found.focus) if found.focus is not None else None
	if thing is None and focus_:
		role, name = focus_
		wanted = plainText(name)
		thing = next((other for other in found.things if other.role == role and plainText(other.name) == wanted), None)
	if thing is None:
		return ""
	region = regionOf(found, thing)
	inside = ""
	if region is not None and region.head is not None and region.head is not thing:
		inside = f", in {regionName(region)}"
	elif region is not None and region.strip != WHOLE and region.head is None:
		inside = f", {_AT[region.strip]}"
	return f"You are on {calling(thing)}{inside}."


def moveText(found):
	if found.kind == "page" or found.browse:
		return MOVE_PAGE
	if found.mode == QUICK and not any(thing.source != PICTURE for thing in found.things):
		return MOVE_PICTURE
	return MOVE_DIALOG if found.kind == "dialog" else MOVE_WINDOW


def overview(found, focus_=None, stored=""):
	"""The short answer: what the window is, how it was looked at, one sentence for each part, how to move, the
	shortcuts it shows, where the user is, and how to hear more. Short by design: it says how many more there are, and
	cuts nothing in the middle. stored: one sentence about the file, or ""."""
	lines = [_whatItIs(found), lookText(found)]
	parts = found.regions()
	for region in parts[:OVERVIEW_REGIONS]:
		line = regionLine(found, region)
		if line:
			lines.append(line)
	if len(parts) > OVERVIEW_REGIONS:
		lines.append(f"And {_count(len(parts) - OVERVIEW_REGIONS, 'more part')}.")
	main = mainRegion(found)
	if main is not None:
		lines.append(f"The main work is in {mainName(found, main)}.")
	if found.lens is not None and found.lens.says:
		lines.append(_sentence(found.lens.says))
	game = gameLines(found)
	lines += game
	if found.highlighted and not (game and len(game) > 1):
		lines.append(f"In the picture, {found.highlighted} looks selected.")
	lines.append(moveText(found))
	shown = keysShown(found)
	if shown:
		few = [f"{thing.shortcut} for {thing.name or _a(thing.roleText)}" for thing in shown[:OVERVIEW_KEYS]]
		more = len(shown) - len(few)
		lines.append(f"It shows {_count(len(shown), 'shortcut')}: " + ", ".join(few) + (f" and {more} more." if more else "."))
	here = hereText(found, focus_)
	if here:
		lines.append(here)
	lines += found.notes
	if stored:
		lines.append(stored)
	lines.append(HEAR_MORE)
	return " ".join(line for line in lines if line)


def thingLine(found, thing, relations=False):
	"""One thing in a few words: its kind and name, its shortcut, what it holds, and how it is built."""
	said = calling(thing, article=False)
	if thing.shortcut:
		said += f", shortcut {thing.shortcut}"
	if thing.role in ("TABLE", "DATAGRID") and (thing.rows or thing.columns):
		said += f", {_count(thing.rows, 'row')} and {_count(thing.columns, 'column')}"
		if thing.headers:
			said += f", with the columns {_listed(thing.headers, 8)}"
	elif thing.items:
		said += f", {_count(thing.items, 'item')}"
		if thing.headers:
			said += f", with the columns {_listed(thing.headers, 8)}"
		if thing.sample:
			said += ", the first " + ("is " if len(thing.sample) == 1 else "are ") + _listed(thing.sample)
	built = focus.stateWords([state for state in thing.states if state in STRUCTURAL or found.fromMemory is False], thing.role)
	if built:
		said += ", " + ", ".join(built)
	if thing.source == PICTURE and found.mode == DEEP:
		said += ", read from the picture"
	if relations:
		said += ". " + " ".join(relationLines(found, thing))
	return said


def regionText(found, region, number=None, of=None, use=True):
	"""Everything in one part: where it is, what it is, and every thing in it. use: also how its kinds of control are
	worked from the keyboard."""
	at = _AT[region.strip]
	head = f"Part {number} of {of}, " if number else ""
	if region.head is not None:
		lead = headText(region.head)
	else:
		members = region.things if found.mode == QUICK else [thing for thing in region.things if not thing.text] or region.things
		lead = ", ".join(_count(len(of_), kind) for kind, of_ in _kindCounts(members))
	lines = [_sentence(f"{head}{at + ': ' if at else ''}{lead}")]
	parts = found.parts.get(region.key) or ()
	if parts:
		lines.append(f"From the picture: {partsText(parts, None)}.")
	things = [thing for thing in region.things if not thing.text]
	for thing in things:
		lines.append(_sentence(thingLine(found, thing)))
	texts = [thing for thing in region.things if thing.text and thing.name]
	if texts:
		lines.append(f"{_count(len(texts), 'text')}: " + _listed([thing.name for thing in texts]) + ".")
	if use and found.mode == DEEP:
		lines += useLines(([region.head] if region.head is not None else []) + things)[:2]
	return " ".join(line for line in lines if line)


def more(found, focus_=None):
	"""Every part with everything in it, in reading order. Nothing is left out."""
	lines = [_whatItIs(found), lookText(found)]
	parts = found.regions()
	for at, region in enumerate(parts, 1):
		lines.append(regionText(found, region, at if len(parts) > 1 else None, len(parts), use=False))
	if found.mode == DEEP:
		lines += useLines(found.telling())
	if found.texts and found.mode == DEEP:
		lines.append(f"Besides these the window has {_count(found.texts, 'plain text')}, which NVDA reads as you move.")
	if found.hidden:
		lines.append(f"{_count(found.hidden, 'object')} NVDA knows of {'is' if found.hidden == 1 else 'are'} not showing now.")
	hits = lookedFor(found)
	if hits:
		lines.append(f"Of what {_a(found.lens.name)} usually has, this window has: " + _listed([calling(thing, article=False) for thing in hits]) + ".")
	if found.toolkit:
		lines.append(f"The window is drawn by {found.toolkit}.")
	lines += chartLines(found) + gameLines(found)
	first = firstTry(found)
	if first:
		lines.append(first)
	here = hereText(found, focus_)
	if here:
		lines.append(here)
	lines += found.notes
	return " ".join(line for line in lines if line)


def firstTry(found, asked=""):
	"""The thing that is most likely to help first, with why, in one sentence, or "" where nothing says more than that
	it comes first: what the program marks as current or default, the usual way on in a dialog or a game, a field
	that must be filled in (claw/placing.helpful: what a sighted person's eye goes to, said in words)."""
	things = [thing for thing in found.telling() if thing.role not in LEAVES and thing.role not in _GROUPS and thing.name]
	if not things:
		return ""
	items = [{"label": thing.name, "kind": placing.kindOf(thing.role), "states": thing.states,
		"marked": bool(found.highlighted) and plainText(found.highlighted) == plainText(thing.name)} for thing in things]
	ranked = placing.helpful(items, {"words": asked, "game": "game" in found.kinds, "dialog": found.kind == "dialog"})
	if not ranked or ranked[0][1] == "it is the first control in reading order":
		return ""
	index, reason = ranked[0]
	return f"The most useful thing to try first is probably {calling(things[index])}: {reason}."


def useLines(things):
	"""How the kinds of control among these things are worked from the keyboard, one sentence for each kind, as
	claw/focus.py says it for the control the user is on."""
	lines, seen = [], set()
	for thing in things:
		use = focus._USE.get(thing.role)
		if use and thing.role not in seen and use not in seen:
			seen.update((thing.role, use))
			lines.append(f"{_sentence(thing.roleText)[:-1]}: {use}")
	return lines


def keysText(found, nvdaKeys=None):
	"""The sheet of keys: every shortcut the window shows, how to move in it, how its kinds of control are worked, and
	NVDA's own keys that say where the user is. nvdaKeys: {"title": key, "focus": key, "status": key}, read from the
	running NVDA by the add-on; a key that is not given is not said."""
	lines = []
	shown = keysShown(found)
	if shown:
		lines.append(f"{_sentence(found.title)[:-1]} shows {_count(len(shown), 'shortcut')}.")
		for region in found.regions():
			mine = [thing for thing in shown if thing in region.things or thing is region.head]
			if mine:
				where = regionName(region)
				lines.append(_sentence(f"In {where}: " + "; ".join(f"{thing.shortcut}, {thing.name or thing.roleText}" for thing in mine)))
		elsewhere = [thing for thing in shown if regionOf(found, thing) is None]
		if elsewhere:
			lines.append(_sentence("; ".join(f"{thing.shortcut}, {thing.name or thing.roleText}" for thing in elsewhere)))
	elif found.mode == QUICK:
		lines.append("A picture does not show which shortcuts a program has. Say: deep learn this window, to have NVDA asked for them.")
	else:
		lines.append(f"{_sentence(found.title)[:-1]} shows no shortcuts of its own to NVDA.")
	lines.append(moveText(found))
	lines += useLines(found.telling())
	nvdaKeys = nvdaKeys or {}
	said = []
	if nvdaKeys.get("title"):
		said.append(f"{nvdaKeys['title']} reads the window's title")
	if nvdaKeys.get("focus"):
		said.append(f"{nvdaKeys['focus']} says what has the focus")
	if nvdaKeys.get("status") and any(thing.role == "STATUSBAR" for thing in found.things):
		said.append(f"{nvdaKeys['status']} reads the status bar")
	if said:
		lines.append("NVDA's own keys here: " + "; ".join(said) + ".")
	return " ".join(lines)


_BESIDE = (("left", "left of it"), ("right", "right of it"), ("above", "above it"), ("below", "below it"))


def layoutText(found):
	"""Only how the window is laid out: its parts in order, where each is, and what is beside it."""
	parts = found.regions()
	if not parts:
		return f"{_whatItIs(found)} Nothing was found in it."
	lines = [_whatItIs(found)]
	if len(parts) == 1:
		lines.append(f"It is one part: {regionLine(found, parts[0], names=FEW_THINGS, lead=False)}")
		return " ".join(lines)
	if all(region.strip == FLOW for region in parts):
		lines.append(f"It has {_count(len(parts), 'part')}, here in their order: " + "; then ".join(regionBrief(region) for region in parts) + ".")
		lines.append("Where they are on the screen is not known from this look." if found.kind != "page"
			else "A page is longer than what shows, so its parts are told in their order and not by where they are.")
		return " ".join(lines)
	lines.append(f"It has {_count(len(parts), 'part')}, here from the top down.")
	shaped = [_PartShape(region) for region in parts]
	for region, shape in zip(parts, shaped):
		line = f"{_AT[region.strip]}: {regionBrief(region)}"
		beside = neighbours(found, shape, [other for other in shaped if other is not shape])
		# Only what comes after it is said, to its right and below: what is above and to the left was said before.
		near = [f"{said}, {regionName(beside[side].region)}" for side, said in _BESIDE if side in beside and side in ("right", "below")]
		if near:
			line += "; " + "; ".join(near)
		lines.append(_sentence(line))
	if found.mode == QUICK:
		lines.append("This is from the picture alone.")
	return " ".join(lines)


class _PartShape:
	"""A part with a place, so that what is beside it is found the way it is for a thing."""

	__slots__ = ("region", "box", "id", "up")

	def __init__(self, region):
		self.region, self.box, self.id, self.up = region, region.box, id(region), None


def relationsText(found):
	"""How the parts and things relate: what holds what, what labels and controls what, and where things go on."""
	lines = [_whatItIs(found)]
	for region in found.regions():
		members = [thing for thing in region.things if not thing.text]
		if region.head is not None:
			if members:
				lines.append(_sentence(f"{regionName(region)} {_AT[region.strip]} holds {_count(len(members), 'thing')}: "
					+ _listed([calling(thing, article=False) for thing in members], 12)))
			else:
				lines.append(_sentence(f"{_AT[region.strip] or 'a part'}, by itself: {headText(region.head)}"))
		elif members:
			lines.append(_sentence(f"{_AT[region.strip] or 'in the window'}, next to each other: "
				+ _listed([calling(thing, article=False) for thing in members], 12)))
	for thing in found.telling():
		told = []
		if thing.labelledBy and thing.labelledBy != thing.name:
			told.append(f"is labelled by the text {thing.labelledBy}")
		if thing.controls:
			told.append(f"controls {_listed(thing.controls)}")
		if thing.flowsTo:
			told.append(f"goes on in {thing.flowsTo}")
		if told:
			lines.append(_sentence(f"{calling(thing)} {' and '.join(told)}"))
	classes = sorted({thing.windowClass for thing in found.things if thing.windowClass and thing.windowClass != found.windowClass})
	if found.toolkit:
		lines.append(f"The window is drawn by {found.toolkit}.")
	elif classes and found.mode == DEEP:
		lines.append(f"Its controls are of {_count(len(classes), 'kind', 'kinds')} of window, as Windows names them: {_listed(classes, 6)}.")
	if len(lines) == 1:
		lines.append("Nothing was found about how its things relate.")
	lines.append("Say where is, with a thing's name, for one thing and what is around it.")
	return " ".join(lines)


def find(found, subject):
	"""The things of the window that the user's words name, best first. A name must share its telling words with the
	subject; a kind alone ("the toolbar") finds the things of that kind."""
	wanted = plainText(subject)
	if not wanted:
		return []
	words = [word for word in wanted.split() if word not in ("the", "a", "an", "this", "that", "my", "of", "for", "in", "on")]
	scored = []
	for thing in found.things:
		name = plainText(thing.name)
		kind = plainText(thing.roleText)
		kinds = set(kind.split()) | set(_KIND_ALIASES.get(thing.role, ()))
		nameWords = set(name.split())
		named = [word for word in words if word in nameWords]
		kinded = [word for word in words if word in kinds or word.rstrip("s") in kinds]
		rest = [word for word in words if word not in named and word not in kinded]
		if rest or not (named or kinded):
			continue
		if not named and thing.text:
			continue
		score = 3 * len(named) + len(kinded) + (2 if name == " ".join(named) and named else 0) - (1 if thing.text else 0)
		scored.append((score, thing))
	if not scored:
		return []
	best = max(score for score, _thing in scored)
	return [thing for score, thing in scored if score == best]


# Other words people use for NVDA's kinds.
_KIND_ALIASES = {
	"EDITABLETEXT": ("field", "box", "edit", "textbox", "input", "text"), "TOOLBAR": ("toolbar", "tool", "bar"),
	"MENUBAR": ("menubar", "menu", "bar"), "STATUSBAR": ("statusbar", "status", "bar"), "CHECKBOX": ("checkbox", "check", "box", "tick"),
	"COMBOBOX": ("combobox", "combo", "box", "dropdown", "drop", "down"), "TREEVIEW": ("tree",), "TABCONTROL": ("tabs",),
	"RADIOBUTTON": ("radio", "option"), "MENUITEM": ("menu",), "LIST": ("list", "listbox"), "TABLE": ("table", "grid"),
	"DATAGRID": ("table", "grid"), "SLIDER": ("slider", "fader"), "GRAPHIC": ("picture", "image", "icon"), "LINK": ("link",),
	"DOCUMENT": ("document", "text", "editor"), "CHART": ("chart", "graph"), "BUTTON": ("button",), "TAB": ("tab",)}


def reachText(found, thing):
	"""How to get to a thing with the keyboard, from what is known of it; "" where nothing certain can be said."""
	if thing.shortcut:
		return f"Its own shortcut is {thing.shortcut}."
	if thing.source == PICTURE:
		return ("The picture does not show how the keyboard reaches it; in VisionClaw's overlay, NVDA+Alt+O, the arrow keys "
			"move to it and Enter clicks it.")
	if found.kind == "page" or found.browse:
		return ""
	if thing.focusable or thing.role in focus._USE:
		return "Tab or Shift+Tab reaches it, or the arrow keys inside what holds it."
	return ""


_BESIDE_SAID = {"left": "Left of it", "right": "Right of it", "above": "Above it", "below": "Below it"}
_BESIDE_ORDER = ("left", "right", "above", "below")


def _beside(found, thing):
	"""What is nearest to a thing on each side, in words: {side: what is there}. A part of the window among the parts,
	a control among the controls."""
	region = regionOf(found, thing)
	if region is not None and region.head is thing:
		shapes = [_PartShape(other) for other in found.regions()]
		mine = next(shape for shape in shapes if shape.region is region)
		return {where: regionName(shape.region) for where, shape in neighbours(found, mine, [s for s in shapes if s is not mine]).items()}
	return {where: naming(found, other) for where, other in neighbours(found, thing).items()}


def besideLines(found, thing, wanted=()):
	"""What is nearest to a thing on each side, as sentences. wanted: the sides to say, or () for all of them."""
	beside = _beside(found, thing)
	return [f"{_BESIDE_SAID[where]}: {beside[where]}." for where in _BESIDE_ORDER if where in beside and (not wanted or where in wanted)]


def aroundLines(found, thing, sides=True, order=True):
	"""What is before and after a thing in the window's order, and what is beside it, each said once: where the thing
	before it is also the one left of it or above it, one sentence says both (found inside NVDA on 2026-11-23, Notepad's
	Settings button: "Before it is the button User avatar. Left of it: the button User avatar."). sides: True for every
	side, a tuple for those sides, False for none; order: whether before and after are said."""
	beside = _beside(found, thing) if sides else {}
	if isinstance(sides, tuple):
		beside = {where: name for where, name in beside.items() if where in sides}
	# Each sentence with its place: the sides in their order; one that is also before or after it in the window's order
	# says so; what is only before comes first, what is only after comes last.
	placed = [(_BESIDE_ORDER.index(where), f"{_BESIDE_SAID[where]}: {name}.") for where, name in beside.items()]
	if order:
		before, after = siblings(found, thing)
		for word, other, nearSides, alone in (("Before", before[-1] if before else None, ("left", "above"), -1),
				("After", after[0] if after else None, ("right", "below"), 99)):
			if other is None:
				continue
			name = naming(found, other)
			same = next((where for where in nearSides if beside.get(where) == name), None)
			if same is None:
				placed.append((alone, f"{word} it is {name}."))
			else:
				at = _BESIDE_ORDER.index(same)
				placed = [(spot, line) for spot, line in placed if spot != at]
				placed.append((at, f"{word} it, and {_BESIDE_SAID[same].lower()}, is {name}."))
	return [line for _spot, line in sorted(placed, key=lambda pair: pair[0])]



def whereText(found, subject, focus_=None):
	"""Where a named thing is: its part, what it is inside of, its place among the things like it, what is before and
	after it, what is beside it, its shortcut and how to reach it. Where the words name nothing, where the user is."""
	if not subject:
		here = hereText(found, focus_)
		if not here:
			return ("VisionClaw could not find the control you are on among what it learned of this window. Say: deep learn "
				"this window, to learn it anew.")
		thing = found.thing(found.focus) if found.focus is not None else None
		if thing is None and focus_:
			thing = next((other for other in found.things if other.role == focus_[0] and plainText(other.name) == plainText(focus_[1])), None)
		lines = [here]
		if thing is not None:
			lines += [line for line in relationLines(found, thing) if not line.startswith("It is inside")]
			lines += besideLines(found, thing)
		return " ".join(lines)
	hits = find(found, subject)
	if not hits:
		close = _closest(found, subject)
		return (f"VisionClaw found nothing called {subject} in what it learned of {found.title}."
			+ (f" The nearest names are: {_listed(close)}." if close else "")
			+ (" That was a quick look from the picture; say: deep learn this window, to have NVDA asked." if found.mode == QUICK else ""))
	lines = []
	if found.mode == QUICK:
		lines.append("From the picture alone:")
	if len(hits) > 1:
		lines.append(f"{_count(len(hits), 'thing')} fit {subject}.")
	for thing in hits[:5]:
		region = regionOf(found, thing)
		at = _AT[region.strip] if region is not None else ""
		lead = naming(found, thing)
		lead = lead[:1].upper() + lead[1:]
		if region is not None and region.head is not None and region.head is not thing:
			lines.append(_sentence(f"{lead} is in {regionName(region)}, {at or 'in the window'}"))
		else:
			lines.append(_sentence(f"{lead} is {at or 'in the window'}"))
		lines += [line for line in relationLines(found, thing) if not line.startswith(("It is inside", "Before it is", "After it is"))]
		lines += aroundLines(found, thing)
		reach = reachText(found, thing)
		if reach:
			lines.append(reach)
	if len(hits) > 5:
		lines.append(f"And {len(hits) - 5} more; say its whole name for one of them.")
	return " ".join(lines)



def _closest(found, subject):
	wanted = set(plainText(subject).split())
	scored = []
	for thing in found.telling():
		shared = wanted & set(plainText(thing.name).split())
		if shared and thing.name:
			scored.append((len(shared), thing.name))
	return [name for _score, name in sorted(scored, key=lambda pair: -pair[0])[:3]]


_SIDES = {
	"left of": ("left",), "to the left of": ("left",), "right of": ("right",), "to the right of": ("right",),
	"above": ("above",), "over": ("above",), "below": ("below",), "under": ("below",), "underneath": ("below",),
	"beneath": ("below",), "before": ("before",), "after": ("after",)}


def nearText(found, subject, side=""):
	"""What is next to a named thing: on each side by where things are, and before and after it in what holds it.
	side: the user's own word for one side, or "" for all of them."""
	hits = find(found, subject)
	if not hits:
		return whereText(found, subject)
	thing = hits[0]
	wanted = _SIDES.get(side, ())
	region = regionOf(found, thing)
	lead = naming(found, thing)
	sides = tuple(where for where in wanted if where in _BESIDE_ORDER)
	if not wanted:
		lines = aroundLines(found, thing)
	elif sides:
		lines = aroundLines(found, thing, sides, order=False)
	else:
		# Only before or after: in the window's order.
		lines = [line for line in aroundLines(found, thing, False) if line.lower().startswith(wanted)]
	if not lines:
		if wanted:
			return f"VisionClaw found nothing {side} {lead} in what it learned of {found.title}. " + nearText(found, subject, "")
		return f"VisionClaw found nothing next to {lead} in what it learned of {found.title}."
	head = f"Around {lead}" + (", from the picture alone" if found.mode == QUICK else "")
	if region is not None and region.head is not None and region.head is not thing:
		head += f", which is in {regionName(region)}"
	return " ".join([head + "."] + lines)



def regionAsked(found, subject):
	"""The part the user's words name ("the toolbar", "the list on the left"), or None."""
	wanted = plainText(subject)
	if not wanted:
		return None
	parts = found.regions()
	hits = find(found, subject)
	for thing in hits:
		region = next((part for part in parts if part.head is thing), None)
		if region is not None:
			return region
	for strip, words in ((TOP, ("top",)), (BOTTOM, ("bottom",)), (LEFT, ("left",)), (RIGHT, ("right",)), (CENTRE, ("centre", "center", "middle", "main"))):
		if any(_hasWord(wanted, word) for word in words):
			found_ = [part for part in parts if part.strip == strip]
			if found_:
				return found_[0]
	for thing in hits:
		region = regionOf(found, thing)
		if region is not None:
			return region
	return None


def changedText(old, new):
	"""What is different between a window as it was learned before and as it is now, by the kinds and names of its
	things and by its parts. Plain code; nothing is guessed."""
	def keys(found):
		counted = {}
		for thing in found.telling():
			key = (thing.role, plainText(thing.name))
			counted.setdefault(key, []).append(thing)
		return counted

	before, now = keys(old), keys(new)
	added = [things[0] for key, things in now.items() if key not in before]
	gone = [things[0] for key, things in before.items() if key not in now]
	lead = f"Compared with what VisionClaw learned on {old.day} ({old.look()} look)"
	if old.look() != new.look():
		lead += f", against a {new.look()} look now, so some of this is only the other way of looking"
	if not added and not gone:
		return f"{lead}: nothing has changed. The same {_count(len(new.telling()), 'thing')} are in {new.title}."
	lines = [lead + ":"]
	if added:
		lines.append(f"New: {_listed([calling(thing, article=False) for thing in added], 12)}.")
	if gone:
		lines.append(f"No longer there: {_listed([calling(thing, article=False) for thing in gone], 12)}.")
	same = len([key for key in now if key in before])
	lines.append(f"{_count(same, 'thing')} {'is' if same == 1 else 'are'} as before.")
	return " ".join(lines)


# --- A tour, part by part ---

class Tour:
	"""A tour of one window: its parts in reading order and where the user is in them. Kept in memory only."""

	def __init__(self, found):
		self.found = found
		self.parts = found.regions()
		self.at = -1

	def start(self):
		self.at = 0
		count = len(self.parts)
		lead = f"A tour of {self.found.title}, in {_count(count, 'part')}." if count > 1 else f"A tour of {self.found.title}, which is one part."
		return f"{lead} {self._stop()}"

	def _stop(self):
		if not self.parts:
			return "Nothing was found in this window."
		region = self.parts[self.at]
		text = regionText(self.found, region, self.at + 1, len(self.parts))
		if self.at + 1 < len(self.parts):
			return f"{text} Say next for {regionName(self.parts[self.at + 1])}, go back, or stop the tour."
		return f"{text} That was the last part. Say go back, or stop the tour."

	def next(self):
		if self.at + 1 >= len(self.parts):
			return "That was the last part of the tour. Say go back, or stop the tour."
		self.at += 1
		return self._stop()

	def back(self):
		if self.at <= 0:
			self.at = 0
			return "This is the first part of the tour. " + self._stop()
		self.at -= 1
		return self._stop()

	def goTo(self, subject):
		region = regionAsked(self.found, subject)
		if region is None:
			return None
		self.at = self.parts.index(region)
		return self._stop()


# --- A menu of the menu bar, opened to be read and closed again ---

# How many entries of one menu are said one by one; the rest are counted, and nothing is dropped unsaid.
MAX_MENU_ENTRIES = 40
_CHECKS = ("CHECKMENUITEM", "RADIOMENUITEM")


def menuIndex(subject, names):
	"""Which of the menu bar's menus the words name: the same words, else the one menu that has every word said. None
	where none or several fit. An access key's & in a name is no part of it."""
	wanted = plainText(subject)
	plain = [plainText(str(name or "").replace("&", "")) for name in names]
	if not wanted:
		return None
	same = [index for index, name in enumerate(plain) if name == wanted]
	if len(same) == 1:
		return same[0]
	having = [index for index, name in enumerate(plain) if set(wanted.split()) <= set(name.split())]
	return having[0] if len(having) == 1 else None


def shortcutText(shortcut):
	"""A menu entry's keys in words. NVDA gives a Windows 11 menu's access key and its shortcut in one string, "Alt, N
	Ctrl+N" (read inside NVDA on 2026-11-25, Notepad's File menu): said as "Ctrl+N, access key N", the shortcut first."""
	text = _clean(str(shortcut or ""), 30)
	found = re.match(r"^Alt,\s*(\S)(?:\s+(\S.*))?$", text)
	if not found:
		return text
	key, rest = found.group(1), (found.group(2) or "").strip()
	return f"{rest}, access key {key}" if rest else f"access key {key}"


def entryText(entry):
	"""One entry of a menu in words: its name, its key, whether it opens a submenu, whether it is checked, whether it
	cannot be used now."""
	states = set(entry.get("states") or ())
	said = [_clean(str(entry.get("name") or "").replace("&", ""), 60)]
	if entry.get("shortcut"):
		said.append(shortcutText(entry["shortcut"]))
	if "HASPOPUP" in states:
		said.append("which opens a submenu")
	if entry.get("role") in _CHECKS or "CHECKABLE" in states:
		said.append("checked" if "CHECKED" in states else "not checked")
	if "UNAVAILABLE" in states:
		said.append("unavailable")
	return ", ".join(said)


def menuText(menu, entries, closed):
	"""What one menu of the menu bar holds, as it was read while it was open, and whether Escape closed it again.
	entries: {"role", "name", "shortcut", "states"} for each thing NVDA gave in the menu; a separator says nothing."""
	listed = [entryText(entry) for entry in entries if entry.get("role") != "SEPARATOR" and str(entry.get("name") or "").strip()]
	more = max(0, len(listed) - MAX_MENU_ENTRIES)
	listed = listed[:MAX_MENU_ENTRIES]
	menu = _clean(str(menu or "").replace("&", ""), 40)
	if not listed:
		said = f"The {menu} menu opened, but NVDA was told none of its items."
	else:
		items = listed[0] if len(listed) == 1 else "; ".join(listed[:-1]) + "; and " + listed[-1]
		said = f"The {menu} menu has {_count(len(listed) + more, 'item')}: {items}" + (f"; and {more} more" if more else "") + "."
	if closed:
		return said + " It was opened only to be read, and Escape closed it."
	return said + " VisionClaw pressed Escape, but NVDA's focus is still in a menu: press Escape to close it."


def noMenuText(subject, names):
	"""Why no menu was opened: the menu bar has none of that name, or there is no menu bar NVDA can read."""
	names = [_clean(str(name or "").replace("&", ""), 40) for name in names if name]
	if not names:
		return ("This window has no menu bar NVDA can read, so no menu was opened. In many programs Alt alone goes to the "
			"menu bar, and NVDA says each menu.")
	return f"This window's menu bar has no menu called {subject}. Its menus are {_listed(names)}."


def openedMenuText(menu, focused):
	"""What is said after a menu of the menu bar was opened with its own action and left open, from NVDA's focus
	afterwards. focused: the entry that has the focus ({"role", "name", "shortcut", "states"}), or None where NVDA's focus
	is in no open menu."""
	menu = _clean(str(menu or "").replace("&", ""), 40)
	if not focused:
		return (f"{menu} was pressed with its own action, but NVDA's focus is not in a menu, so the {menu} menu did not "
			"open. In most programs Alt alone goes to the menu bar, and the arrow keys open its menus.")
	return (f"The {menu} menu is open; the focus is on {entryText(focused)}. The arrow keys move through it, Enter "
		"chooses an item, and Escape closes it.")


# --- The small questions to a model, and the check of each answer ---

# Each is one form about one part. What plain code already knows is put into the question as plain sentences, so that
# the model only adds what the picture shows. No example is given anywhere: a small model copies an example as the
# answer. Every answer is checked against the text read from the picture before it is used.
REGION_SYSTEM = (
	"You look at a picture of one part of a window of a computer program and say which parts of its user interface it "
	"shows, for a blind person who works with the keyboard and a screen reader.\n"
	"Give each part its kind and the words that are written on it or beside it in the picture. Give only what the "
	"picture shows. Where no words are written on a part, leave its name empty. Never describe a colour or a shape.")
REGION_SCHEMA = {
	"type": "object",
	"properties": {"parts": {
		"type": "array", "maxItems": MAX_PARTS_ASKED,
		"items": {
			"type": "object",
			"properties": {"kind": {"type": "string", "enum": list(PART_KINDS)}, "name": {"type": "string", "maxLength": 40}},
			"required": ["kind", "name"]}}},
	"required": ["parts"]}
KIND_SYSTEM = (
	"You look at a picture of one thing in a window of a computer program and say what kind of thing it is, for a "
	"blind person who works with the keyboard and a screen reader.\n"
	"Choose its kind, and give the words written on it. The things around it are named only to tell you where it is; "
	"this thing is another one. Where no words are written on it, leave its name empty.")
KIND_SCHEMA = {
	"type": "object",
	"properties": {"kind": {"type": "string", "enum": list(PART_KINDS)}, "name": {"type": "string", "maxLength": 40}},
	"required": ["kind", "name"]}
CHOICE_SYSTEM = (
	"You look at a picture of a window of a computer program and choose one of the answers that are offered, for a "
	"blind person who works with the keyboard and a screen reader. Choose only what the picture shows.")
NONE = "none of these"
CHART_KINDS = ("bar", "column", "line", "pie", "scatter", "area", "other")
TRENDS = ("rising", "falling", "level", "up and down", "no trend to see")
CHART_SYSTEM = (
	"You look at a picture of a chart and answer one question about it, for a blind person who cannot see it. Read "
	"words and numbers exactly as they are written. Where the picture does not show what is asked, leave the answer "
	"empty.")
TEXT_SCHEMA = {"type": "object", "properties": {"text": {"type": "string", "maxLength": 80}}, "required": ["text"]}
GAME_SHOWS = ("a menu", "the game being played", "a loading screen", "something else")


def choiceSchema(choices, none=True):
	return {
		"type": "object",
		"properties": {"choice": {"type": "string", "enum": list(choices) + ([NONE] if none else [])}},
		"required": ["choice"]}


def contextText(found, where="", read=(), known=()):
	"""What plain code already knows about one part, as plain sentences for a question: the program and its kind, the
	window, where the part is, the words read there from the picture, and the names NVDA gives there."""
	lines = []
	place = f"The program is {found.program}" if found.program else ""
	if found.kinds:
		place += f", {_a(found.kinds[0])}" if place else f"The program is {_a(found.kinds[0])}"
	if place:
		lines.append(place + ".")
	if found.title:
		lines.append(f"The window is called {found.title}.")
	if where:
		lines.append(f"This part is {where} of the window.")
	read = [" ".join(str(word).split()) for word in read if str(word).strip()]
	if read:
		lines.append("Words read in it by plain code: " + "; ".join(read[:40]) + ".")
	known = [name for name in known if name]
	if known:
		lines.append("The screen reader names these things in it: " + "; ".join(known[:20]) + ".")
	return " ".join(lines)


def regionQuestion(found, where="", read=(), known=()):
	"""Question 1: what is in this part of the window."""
	return " ".join((contextText(found, where, read, known), "Which parts of the user interface does this picture show?")).strip()


def kindQuestion(found, around=(), read=()):
	"""Question 2: what kind of thing is this, with the things around it named as something else."""
	context = contextText(found, "", read)
	around = [name for name in around if name]
	beside = f" The things around it are: {'; '.join(around[:4])}." if around else ""
	return f"{context}{beside} What kind of thing does the middle of this picture show, and what is written on it?".strip()


def mainQuestion(found, names):
	"""Question 3: which part holds the main work, among the parts plain code found."""
	return f"{contextText(found)} The window has these parts: {'; '.join(names)}. In which of them does a person do the main work?".strip()


def highlightQuestion(found, where, names):
	"""Question 4: what is highlighted or selected, among the things plain code found there."""
	return f"{contextText(found, where)} These things are in it: {'; '.join(names)}. Which one looks selected or highlighted?".strip()


def _readWords(read):
	return set(plainText(" ".join(str(word) for word in read)).split())


def checkedParts(answer, read=(), known=()):
	"""The parts a model named in a picture, kept only as far as plain code can stand behind them: a kind that is one
	of the kinds offered; a name whose words were read in the picture or are among the names NVDA gives is certain;
	a short name that was not read there is a guess, and is said as one; a longer one is dropped with its name. The
	same kind with the same name is kept once."""
	parts = answer.get("parts") if isinstance(answer, dict) else None
	if not isinstance(parts, list):
		return []
	words = _readWords(list(read) + list(known))
	kept, seen = [], set()
	for part in parts[:MAX_PARTS_ASKED]:
		if not isinstance(part, dict) or part.get("kind") not in PART_KINDS:
			continue
		kind = part["kind"]
		name = " ".join(str(part.get("name") or "").split()).strip(" .,:;\"'")
		# The words of its own kind at the end of a name say nothing: Qwen3.5 2B named the menus of a menu bar "File
		# menu bar", "Edit menu bar" (tests/live_windowlearn.py, 2026-11-23). They are left off before the name is checked.
		for tail in (plainText(kind), "menu", "bar", "button", "items"):
			if plainText(name).endswith(" " + tail) and len(plainText(name).split()) > len(tail.split()):
				name = " ".join(name.split()[:-len(tail.split())]).strip(" .,:;")
				break
		if plainText(name) in ("list of", "row of", "set of"):
			name = ""
		if plainText(name) in ("", "none", "unknown", "empty", "n a", "no name", "no words", plainText(kind)):
			name = ""
		guess = False
		if name:
			mine = plainText(name).split()
			there = [word for word in mine if word in words]
			if len(there) * 2 >= len(mine) and there:
				# Only the words that were read are kept, in the model's order, without the commas and semicolons a model
				# puts between them (Qwen3.5 9B wrote "File; Edit; View; Help" for a menu bar, tests/live_windowlearn.py).
				name = " ".join(word.strip(",;:|/") for word in name.split() if plainText(word) and plainText(word) in words) or name
			elif len(mine) <= 3:
				guess = True
			else:
				name = ""
		key = (kind, plainText(name))
		if key in seen:
			continue
		seen.add(key)
		kept.append(Part(kind, name, guess))
	return kept


def checkedKind(answer, read=(), around=()):
	"""Question 2's answer as (kind, name, guess), or None where it says nothing. A name that copies a thing around it
	is no name; a name that was not read in the picture is a guess."""
	if not isinstance(answer, dict) or answer.get("kind") not in PART_KINDS:
		return None
	found = checkedParts({"parts": [answer]}, read)
	if not found:
		return None
	part = found[0]
	if part.name and plainText(part.name) in {plainText(name) for name in around}:
		part.name, part.guess = "", False
	# A name that is only the word for a kind of thing names nothing: found inside NVDA on 2026-11-25, Qwen3.5 9B called two
	# marks of a game's menu "a button called edit field".
	if part.name and plainText(part.name) in _KIND_WORDS:
		part.name, part.guess = "", False
	return part.kind, part.name, part.guess


# Words that only say what kind of thing something is.
_KIND_WORDS = frozenset(plainText(word) for word in tuple(PICTURE_KINDS) + (
	"field", "edit", "edit box", "text field", "text box", "control", "item", "image", "graphic", "element", "widget"))


def checkedChoice(answer, choices):
	"""A model's choice among what was offered, or "" for none of them and for anything that was not offered."""
	choice = answer.get("choice") if isinstance(answer, dict) else None
	return choice if choice in choices else ""


def checkedText(answer, read=()):
	"""A text a model read in a chart, as (the text, whether it was read by plain code too). Words that plain code
	did not read in the picture are said to be read by eye; an empty answer is no answer."""
	text = " ".join(str((answer or {}).get("text") if isinstance(answer, dict) else "").split()).strip(" .\"'")
	if plainText(text) in ("", "none", "unknown", "not shown", "no title", "n a"):
		return "", False
	words = _readWords(read)
	mine = plainText(text).split()
	return _clean(text), bool(mine) and all(word in words for word in mine)


def chartQuestions():
	"""The questions about a chart, one at a time: (what is asked, the question, the form)."""
	kind = {"type": "object", "properties": {"kind": {"type": "string", "enum": list(CHART_KINDS)}}, "required": ["kind"]}
	trend = {"type": "object", "properties": {"trend": {"type": "string", "enum": list(TRENDS)}}, "required": ["trend"]}
	return (
		("kind", "What kind of chart is this?", kind),
		("title", "What is the title of the chart, as it is written?", TEXT_SCHEMA),
		("across", "What is written along the bottom as the name of that axis, with its unit?", TEXT_SCHEMA),
		("up", "What is written along the side as the name of that axis, with its unit?", TEXT_SCHEMA),
		("series", "What are the names in the legend, as they are written?", TEXT_SCHEMA),
		("highest", "What is the highest value shown, and where is it, as it is written?", TEXT_SCHEMA),
		("lowest", "What is the lowest value shown, and where is it, as it is written?", TEXT_SCHEMA),
		("trend", "From left to right, how do the values go?", trend))


_CHART_SAID = (
	("title", "Its title is {}"), ("across", "Along the bottom: {}"), ("up", "Along the side: {}"), ("series", "It shows: {}"),
	("highest", "The highest value: {}"), ("lowest", "The lowest value: {}"))


def chartLines(found):
	"""What the model that sees said of a chart, each answer marked where plain code did not read the same words."""
	chart = found.chart
	if not chart:
		return []
	lines = []
	kind = chart.get("kind")
	lines.append(f"The picture shows {_a(kind + ' chart') if kind and kind != 'other' else 'a chart'}, as a model sees it, which can be wrong.")
	for key, wording in _CHART_SAID:
		value = chart.get(key)
		if value and value[0]:
			lines.append(_sentence(wording.format(value[0]) + ("" if value[1] else ", read by eye and not confirmed")))
	trend = chart.get("trend")
	if trend and trend != TRENDS[-1]:
		lines.append(f"From left to right the values are {trend}.")
	# The table behind the chart is looked for first: where the window has one, it is named.
	tables = [thing for thing in found.things if thing.role in ("TABLE", "DATAGRID")]
	if tables:
		lines.append(f"Exact numbers are better read in {calling(tables[0])} of this window, which NVDA reads cell by cell.")
	else:
		lines.append("Exact numbers are better read in the table the chart was made from, where the program has one.")
	return lines


def gameLines(found):
	if not found.game:
		return []
	if found.game == GAME_SHOWS[0] and menuShown(found):
		entries = [thing.name for thing in found.things if thing.name and _MENU_WORDS.match(thing.name)]
		lines = [f"The picture shows a menu: its entries are {_listed(entries, 8)}."]
		if found.highlighted:
			lines.append(f"{found.highlighted} looks selected.")
		return lines
	return [f"The picture shows {found.game}, as a model sees it. Nothing was pressed."]


def mayName(entry):
	"""Whether a model is asked to name what a picture shows (questions 1, 2 and the chart's texts): never one of the
	very smallest, which only choose among what plain code found."""
	return bool(entry) and entry.get("suggest") is not False


# --- Asking the questions ---
# ask(system, question, form, maxTokens, box) puts one question to the model that sees and gives back its answer as a
# dictionary, or None where the model could not be asked; box is the part of the picture to show, as shares of it, or
# None for all of it. The add-on gives one that calls the engine (windowlearntools.py); a test gives its own. say(text)
# tells the user's log what the model said. Each question is one small form; every answer is checked here.

def partName(region):
	"""What a part is called in a question: its own thing, or where it is."""
	if region.head is not None:
		return regionName(region)
	return f"the part {_AT[region.strip]}" if _AT[region.strip] else "the whole window"


def askRegions(found, ask, say=None):
	"""Question 1, for each part of the picture: which parts of the user interface it shows. What it names is checked
	against the words read there, and kept in found.parts. Returns how many parts were asked about."""
	asked = 0
	for region in found.regions():
		if asked >= MAX_REGIONS_ASKED:
			break
		if not region.box:
			continue
		read = [thing.name for thing in region.things if thing.name and thing.source == PICTURE]
		known = [thing.name for thing in region.things if thing.name and thing.source != PICTURE]
		where = _AT[region.strip]
		asked += 1
		answer = ask(REGION_SYSTEM, regionQuestion(found, where, read, known), REGION_SCHEMA, 200, region.box)
		parts = checkedParts(answer, read, known) if answer is not None else []
		if parts:
			found.parts[region.key] = parts
			if say is not None:
				say(f"looked at the part {where or 'of the window'} and names: " + "; ".join(partSaid(part) for part in parts) + ".")
	return asked


def partSaid(part):
	"""One part the model named, for the ear: its kind and name, with "(a guess)" where the name was not read in the
	picture. A part kept without a name is said as one whose name could not be read, never as its kind with nothing after
	it: found inside NVDA on 2026-12-01 in Pinball Star, "...; button Badges (a guess); button." for a button whose long
	name was read nowhere."""
	if not part.name:
		return f"{_a(part.kind)} whose name could not be read"
	return f"{part.kind} {part.name}" + (" (a guess)" if part.guess else "")


# Question 2 is about a mark of a picture whose kind plain code could not tell: the overlay called it an icon or a
# picture. At most this many are asked about for one window, the first in reading order.
MAX_KINDS_ASKED = 4
_UNSORTED = frozenset(("ICON", "GRAPHIC"))


def unsorted(found):
	"""The things of a picture whose kind plain code could not tell, in reading order: question 2 is about them."""
	return [thing for thing in found.things if thing.source == PICTURE and thing.role in _UNSORTED and thing.box]


def kindBox(box):
	"""The part of the picture shown for question 2: the thing in its middle, with as much again of what is around it on
	every side, as shares of the picture."""
	left, top, right, bottom = box
	across, down = max(right - left, 0.03), max(bottom - top, 0.03)
	return tuple(round(min(1.0, max(0.0, value)), 3) for value in (left - across, top - down, right + across, bottom + down))


def askKinds(found, ask, say=None):
	"""Question 2, for each thing of the picture whose kind plain code could not tell (unsorted), at most MAX_KINDS_ASKED:
	what kind of thing it is and what is written on it, with the things around it named as something else. The kind
	must be one of those offered; a name must stand in the words read in the picture or is kept as a guess, and a name
	that copies a thing around it is none (checkedKind). An answer that says no more than plain code knew changes
	nothing. Asked only of a model that may name what it sees (mayName). Returns how many were asked."""
	read = [thing.name for thing in found.things if thing.name and thing.source == PICTURE]
	asked = 0
	for thing in unsorted(found)[:MAX_KINDS_ASKED]:
		near = [other.name for other in neighbours(found, thing, found.things).values() if other.name]
		answer = ask(KIND_SYSTEM, kindQuestion(found, near, read), KIND_SCHEMA, 40, kindBox(thing.box))
		asked += 1
		got = checkedKind(answer, read, near) if answer is not None else None
		if got is None:
			continue
		kind, name, guess = got
		if kind in ("picture", "text") and not name:
			continue
		where = _AT.get(stripOf(thing.box)) or "in the window"
		thing.role, thing.roleText = PICTURE_KINDS[kind], kind
		if name and not thing.name:
			thing.name, thing.guess = name, guess
		found._regions = None
		if say is not None:
			say(f"takes a thing {where} that plain code could not sort to be {_a(kind)}"
				+ (f" called {thing.name}" if thing.name else "") + (" (a guess)" if thing.guess else "") + ".")
	return asked


def askMain(found, ask, say=None):
	"""Question 3: which part holds the main work, chosen among the parts plain code found. For every size of model.
	Returns the part chosen, or None."""
	parts = found.regions()
	if len(parts) < 2 or found.main:
		return None
	names = []
	for region in parts[:MAX_REGIONS_ASKED]:
		name = partName(region)
		names.append(name if name not in names else f"{name}, the next one")
	answer = ask(CHOICE_SYSTEM, mainQuestion(found, names), choiceSchema(names), 24, None)
	choice = checkedChoice(answer, names) if answer is not None else ""
	if not choice:
		return None
	found.main = parts[names.index(choice)].key
	if say is not None:
		say(f"takes the main work to be in {choice}.")
	return parts[names.index(choice)]


def askChart(found, ask, box=None, names=True, read=()):
	"""Question 5: a chart, one question at a time. names: whether the model is asked to read words and numbers; one
	of the very smallest models is asked only the two questions that are a choice. Kept in found.chart."""
	chart = {}
	for what, question, form in chartQuestions():
		choice = what in ("kind", "trend")
		if not choice and not names:
			continue
		answer = ask(CHART_SYSTEM, f"{contextText(found, read=read)} {question}".strip(), form, 24 if choice else 60, box)
		if answer is None:
			continue
		if what == "kind":
			chart["kind"] = answer.get("kind") if isinstance(answer, dict) and answer.get("kind") in CHART_KINDS else ""
		elif what == "trend":
			chart["trend"] = answer.get("trend") if isinstance(answer, dict) and answer.get("trend") in TRENDS else ""
		else:
			chart[what] = checkedText(answer, read)
	if any(chart.values()):
		found.chart = chart
	return chart


GAME_SCHEMA = {"type": "object", "properties": {"shows": {"type": "string", "enum": list(GAME_SHOWS)}}, "required": ["shows"]}


# The words a game's menu is made of. Two entries with such words, read in the picture, are a menu: plain code says so
# and no model is asked (asked, Qwen3.5 9B called a drawn menu "the game being played", tests/live_windowlearn.py,
# 2026-11-23). No key of any game is here: these are the words written on the entries.
_MENU_WORDS = re.compile(
	r"^\W*(?:new game|continue|resume|load(?: game)?|save(?: game)?|options|settings|quit|exit|play|start(?: game)?|"
	r"single ?player|multi ?player|campaign|credits|extras|main menu|back)\W*$", re.IGNORECASE)


def menuShown(found):
	"""Whether the words read in a game's picture are the entries of a menu: two or more of them."""
	return len({plainText(thing.name) for thing in found.things if thing.name and _MENU_WORDS.match(thing.name)}) >= 2


def askGame(found, ask):
	"""Question 6: whether a game's picture shows a menu or the game being played. Decided by plain code where the
	words read in the picture are a menu's entries; else a choice, for every size of model, with those words given."""
	if menuShown(found):
		found.game = GAME_SHOWS[0]
		return found.game
	read = [thing.name for thing in found.things if thing.name and thing.source == PICTURE]
	answer = ask(CHOICE_SYSTEM, f"{contextText(found, read=read)} What does this picture of the game show?".strip(), GAME_SCHEMA, 24, None)
	shows = answer.get("shows") if isinstance(answer, dict) else ""
	if shows in GAME_SHOWS[:3]:
		found.game = shows
	return found.game


def wantsChart(found, asked=""):
	"""Whether the chart's questions are asked: the lens is the chart's, or the user's words name a chart and the lens
	allows it, or the window has a chart."""
	lens, low = found.lens, str(asked or "").lower()
	return ((lens is not None and 5 in lens.questions and (lens.name == "chart" or "chart" in low or "graph" in low))
		or any(part.kind == "chart" for parts in found.parts.values() for part in parts)
		or any(thing.role == "CHART" for thing in found.things))


def askPicture(found, ask, names=True, asked="", say=None):
	"""The small questions about a window's picture, in their order, each only where the lens of the kind of program
	asks for it: 1 what each part shows and, with it, 2 what kind of thing each mark plain code could not sort is (only
	a model that may name what it sees), 3 which part holds the main work, 5 a chart, 6 a game. What plain code finds
	first, such as what looks selected, is not asked again."""
	questions = found.lens.questions if found.lens is not None else (1, 3, 4)
	if 1 in questions and names:
		askRegions(found, ask, say)
		askKinds(found, ask, say)
	if 3 in questions:
		askMain(found, ask, say)
	if wantsChart(found, asked):
		askChart(found, ask, None, names, [thing.name for thing in found.things if thing.name])
	if 6 in questions:
		askGame(found, ask)
	return found


def sheetText(found):
	"""What the picture's parts show, as the request's work sheet keeps it."""
	return "\n".join(
		f"- {_AT[region.strip] or 'the window'}: " + "; ".join(
			f"{part.kind} {part.name}".strip() + (" (a guess)" if part.guess else "") for part in found.parts.get(region.key, ()))
		for region in found.regions() if found.parts.get(region.key))


# --- The file: one Markdown file for each program or website ---

FOLDER = "layouts"
HEAD = (
	"VisionClaw writes this file from what it found when you asked it to learn how a window of this {what} is laid out, "
	"on this computer. It may be wrong, and the {what} may have changed since. It holds how the window is built, never "
	"what you typed or what a field held. You may change or delete any line, a window's whole part, or the file: "
	"VisionClaw reads it as it is, and a quick look never takes the place of a deep one.")
_SECTION = re.compile(r"^## (.+?)\s*$")
_LEARNED = re.compile(r"^- Learned: (\d{4}-\d\d-\d\d), (quick|deep|light)\b.*?(?: \[(\{.*\})\])?\s*$")
_PART = re.compile(r"^- \[(.+?)\] \"(.*?)\"(?:[,.].*?)?(?: \[(\{.*\})\])?\s*$")
PARTS_HEAD = "### Parts"


def fileName(program="", site=""):
	"""The file of a program or website: its name with only safe characters."""
	name = re.sub(r"[^A-Za-z0-9._-]+", "_", str(site or program or "")).strip("._")[:60]
	return f"{name}.md" if name else ""


def identKey(ident):
	return appaccess.ref(ident)


def partLine(found, thing):
	"""A thing's line in the file: its kind and name, then what the answer says of it, then its facts in brackets."""
	name = thing.name.replace('"', "'")
	said = []
	if thing.shortcut:
		said.append(f"shortcut {thing.shortcut}")
	holder = holderOf(found, thing)
	if holder is not None:
		said.append(f"in {calling(holder, article=False) if holder.name else holder.roleText}")
	if thing.items:
		said.append(_count(thing.items, "item"))
	if thing.rows or thing.columns:
		said.append(f"{_count(thing.rows, 'row')} and {_count(thing.columns, 'column')}")
	before, after = siblings(found, thing)
	if before:
		said.append(f"after {before[-1].name or before[-1].roleText}")
	if after:
		said.append(f"before {after[0].name or after[0].roleText}")
	if thing.labelledBy and thing.labelledBy != thing.name:
		said.append(f"labelled by {thing.labelledBy}")
	if thing.guess:
		said.append("the name is a guess from the picture")
	elif thing.source == PICTURE:
		said.append("from the picture")
	return (f"- [{thing.roleText}] \"{name}\"" + (", " + ", ".join(said) if said else "")
		+ f" [{json.dumps(thing.kept(), sort_keys=True)}]")


# --- What is kept: how the window is built, never what was typed ---
# Found inside NVDA on 2026-11-23: Windows 11's Notepad calls an unsaved tab after its first line and says it in the
# window's title too ("*hello. - Notepad", the tab "hello.. Modified."), so a deep look kept what the user had typed in
# the file of layouts and on the program's scratchpad. The parts of a title that do not name the program are the
# document's, found the way appaccess.titleShape finds them; what is kept says in words that they were left out, and a
# thing named after the document, with the tabs beside it, is kept without its name. What is said at once is not
# changed: NVDA says the title and the tab's name itself.
DOCUMENT_LEFT_OUT = "(the document's name left out)"
PAGE_LEFT_OUT = "(the rest of the page's title left out)"
OPEN_DOCUMENT, OTHER_DOCUMENT = "the open document", "another open document"
# Words of a web address that name no website.
_HOST_WORDS = frozenset(("www", "com", "org", "net", "edu", "gov", "html", "http", "https"))
_CHANGED_MARK = re.compile(r"[.,;:]?\s*(?:modified|edited|unsaved|not saved|changed)\.?\s*$", re.IGNORECASE)


def _titleParts(title, names=(), page=False):
	"""(the title as it is kept, the parts of it that name the document): the parts of a title of several parts that do
	not name the program or website are the document's; where none names it, the last part is the program's
	(appaccess.titleShape's rule). In a window's title of one part, a file name or a quoted name is the document's."""
	text = " ".join(str(title or "").split())
	if not text:
		return text, []
	if text.endswith(DOCUMENT_LEFT_OUT) or text.endswith(PAGE_LEFT_OUT):
		return text, []
	called = {word for name in names for word in plainText(name).split() if len(word) >= 3 and word not in _HOST_WORDS}
	parts = appaccess._SEPARATORS.split(text)
	if len(parts) > 1:
		program = [part for part in parts if set(plainText(part).split()) & called] or [parts[-1]]
		document = [part for part in parts if part not in program]
		if not document:
			return text, []
		return f"{' - '.join(program)} {PAGE_LEFT_OUT if page else DOCUMENT_LEFT_OUT}", document
	if page:
		return text, []
	document = appaccess._FILE.findall(text) + [quoted.strip("\"“”‘’") for quoted in appaccess._QUOTED.findall(text)]
	if not document:
		return text, []
	kept = appaccess._QUOTED.sub("a name", appaccess._FILE.sub("a document", text))
	return f"{kept} {DOCUMENT_LEFT_OUT}", document


def keptTitle(title, names=(), page=False):
	"""A window's or page's title as it is written to the file of layouts and the scratchpad."""
	return _titleParts(title, names, page)[0]


def _bare(name):
	"""A name without the marks a program adds to say that a document is changed or new, in small letters."""
	text = " ".join(str(name or "").split()).strip("*•● ").strip()
	return _CHANGED_MARK.sub("", text).strip().lower()


def _namesDocument(name, documents):
	bare = _bare(name)
	return bool(bare) and any(bare == part or (len(part) >= 3 and bare.startswith(part)) for part in documents)


def _copyThing(thing):
	new = Thing.__new__(Thing)
	for slot in Thing.__slots__:
		value = getattr(thing, slot)
		setattr(new, slot, list(value) if isinstance(value, list) else value)
	return new


def keptCopy(found):
	"""The window as it is written to the file and the scratchpad: the same structure, with the document's part of its
	title left out in words, and every thing named after the document, and the tabs beside such a tab, kept without
	their names. found itself is not changed. A copy that was made once comes back the same."""
	page = found.kind == "page"
	names = [found.site] if found.site else [name for name in (found.program, found.product) if name]
	title, document = _titleParts(found.title, names, page)
	if not document:
		return found
	documents = {_bare(part) for part in document} - {""}
	kept = Map.__new__(Map)
	kept.__dict__.update(found.__dict__)
	kept.title, kept._byId, kept._regions = title, None, None
	kept.things = [_copyThing(thing) for thing in found.things]
	tabHolders = set()
	for thing in kept.things:
		if _namesDocument(thing.name, documents):
			thing.name = OPEN_DOCUMENT
			if thing.role == "TAB":
				tabHolders.add(thing.up)
	for thing in kept.things:
		# The other tabs of a row that holds the document's tab are documents too: an unsaved one is named after its text.
		if thing.role == "TAB" and thing.up in tabHolders and thing.name != OPEN_DOCUMENT:
			thing.name = OTHER_DOCUMENT
		if _namesDocument(thing.labelledBy, documents):
			thing.labelledBy = OPEN_DOCUMENT
		thing.flowsTo = OPEN_DOCUMENT if _namesDocument(thing.flowsTo, documents) else thing.flowsTo
		thing.flowsFrom = OPEN_DOCUMENT if _namesDocument(thing.flowsFrom, documents) else thing.flowsFrom
		thing.controls = [OPEN_DOCUMENT if _namesDocument(name, documents) else name for name in thing.controls]
		thing.sample = [name for name in thing.sample if not _namesDocument(name, documents)]
	kept.highlighted = "" if _namesDocument(found.highlighted, documents) else found.highlighted
	return kept


def sectionLines(found):
	"""A window's part of the file, in the words the answer uses. Written from keptCopy: never what was typed."""
	found = keptCopy(found)
	asked = (f"{len(found.telling())} things read by the accessibility inspection, none asked in depth" if found.light
		else f"{found.asked} of {found.found} objects asked" if found.mode == DEEP
		else f"{len(found.things)} things found in the picture")
	key = dict(found.ident)
	key.update(kind=found.kind, mode=found.look(), asked=found.asked, found=found.found, left=found.left, hidden=found.hidden,
		texts=found.texts, cls=key.get("cls", found.windowClass) or "", title=key.get("title", ""))
	if "page" in found.ident:
		key = {k: v for k, v in key.items() if k not in ("cls", "title")}
	if found.kinds:
		key["kinds"] = list(found.kinds)
	if found.toolkit:
		key["toolkit"] = found.toolkit
	if found.main:
		key["main"] = found.main
	versions = ", ".join(part for part in (f"NVDA {found.nvda}" if found.nvda else "", f"VisionClaw {found.visionclaw}" if found.visionclaw else "") if part)
	lines = [f"## {found.title}", "",
		f"- Learned: {found.day}, {found.look()}{', ' + versions if versions else ''}, {asked} [{json.dumps(key, sort_keys=True)}]",
		f"- What it is: {_whatItIs(found)[8:]}"]
	for region in found.regions():
		line = regionLine(found, region, names=FEW_THINGS, lead=False, sample=False)
		if line:
			at = _AT[region.strip] or "all of it"
			lines.append(f"- {at[:1].upper() + at[1:]}: {line}")
	shown = keysShown(found)
	if shown:
		lines.append("- Keys the program shows: " + "; ".join(f"{thing.shortcut}, {thing.name or thing.roleText}" for thing in shown) + ".")
	related = []
	for thing in found.telling():
		if thing.labelledBy and thing.labelledBy != thing.name:
			related.append(f"{calling(thing, article=False)} is labelled by {thing.labelledBy}")
		if thing.controls:
			related.append(f"{calling(thing, article=False)} controls {_listed(thing.controls)}")
		if thing.flowsTo:
			related.append(f"{calling(thing, article=False)} goes on in {thing.flowsTo}")
	if related:
		lines.append("- How the parts relate: " + "; ".join(related) + ".")
	unknown = list(found.notes)
	if found.left:
		unknown.append(f"{found.left} objects were only counted, because a limit was reached")
	if found.light:
		unknown.append("where things are, and their shortcuts: the accessibility inspection does not read them")
	elif found.mode == QUICK:
		unknown.append("shortcuts, and what holds what: a picture does not show them")
	if unknown:
		lines.append("- Not known: " + "; ".join(note.rstrip(".") for note in unknown) + ".")
	kept = [thing for thing in found.things if not thing.text][:MAX_PARTS]
	lines += ["", PARTS_HEAD, ""]
	lines += [partLine(found, thing) for thing in kept]
	dropped = len([thing for thing in found.things if not thing.text]) - len(kept)
	if dropped > 0:
		lines.append(f"- The file keeps the first {MAX_PARTS} parts; {dropped} more were found and are not kept.")
	lines.append("")
	return [scrub.clean(line) for line in lines]


class Layouts:
	"""The layouts of every program and website, one Markdown file each, in a folder. A file is read as it now is: a
	line the user changed is read as changed, a line or a window's part the user deleted stays deleted; when a window is
	learned again only its own part is written anew."""

	def __init__(self, folder):
		self.folder = folder
		self._lock = threading.RLock()

	def path(self, program="", site=""):
		name = fileName(program, site)
		return os.path.join(self.folder, name) if name else ""

	def _sections(self, program="", site=""):
		"""[(title, lines)] of the file as it is now, each a window's part with its heading line first."""
		path = self.path(program, site)
		if not path:
			return []
		try:
			with open(path, encoding="utf-8") as f:
				lines = f.read().splitlines()
		except (OSError, ValueError):
			return []
		sections, current = [], None
		for line in lines:
			hit = _SECTION.match(line)
			if hit and not line.startswith("###"):
				current = (hit.group(1), [line])
				sections.append(current)
			elif current is not None:
				current[1].append(line)
		return sections

	@staticmethod
	def _facts(lines):
		"""(day, mode, the facts in brackets) of a window's part, or None where its Learned line is gone or says nothing
		about which window it is."""
		for line in lines:
			hit = _LEARNED.match(line.strip())
			if hit:
				try:
					key = json.loads(hit.group(3)) if hit.group(3) else None
				except ValueError:
					key = None
				if isinstance(key, dict) and (key.get("page") or "cls" in key or "title" in key):
					return hit.group(1), hit.group(2), key
				return None
		return None

	@staticmethod
	def _ident(key):
		return {"page": key["page"]} if key.get("page") else {"cls": str(key.get("cls") or ""), "title": str(key.get("title") or "")}

	def known(self, program="", site=""):
		"""Every window the file holds, as (title, day, mode, what tells it apart), in the file's order."""
		found = []
		for title, lines in self._sections(program, site):
			facts = self._facts(lines)
			if facts is not None:
				found.append((title, facts[0], facts[1], self._ident(facts[2])))
		return found

	def read(self, ident, program="", site=""):
		"""The window as the file holds it now, as a Map marked as from memory, or None where it is not there."""
		wanted = identKey(ident)
		for title, lines in self._sections(program, site):
			facts = self._facts(lines)
			if facts is None or identKey(self._ident(facts[2])) != wanted:
				continue
			day, mode, key = facts
			things, inParts = [], False
			for line in lines:
				if line.strip() == PARTS_HEAD:
					inParts = True
					continue
				hit = _PART.match(line.strip()) if inParts else None
				if hit and hit.group(3):
					try:
						data = json.loads(hit.group(3))
					except ValueError:
						continue
					if isinstance(data, dict) and "i" in data:
						things.append(Thing.fromKept(hit.group(1), hit.group(2), data))
			ids = {thing.id for thing in things}
			byId = {thing.id: thing for thing in things}
			for thing in things:
				# A thing whose holder the user deleted hangs on what held the holder: nothing points at a line that is gone.
				if thing.up is not None and thing.up not in ids:
					thing.up = None
			del byId
			return Map(program, title, self._ident(key), key.get("kind") or "window", DEEP if mode == LIGHT else mode, things,
				light=INSPECTED if mode == LIGHT else "", site=site, day=day,
				asked=key.get("asked"), found=key.get("found"), left=key.get("left"), hidden=key.get("hidden"),
				texts=key.get("texts"), kinds=key.get("kinds") or (), toolkit=key.get("toolkit"), main=key.get("main"),
				windowClass=key.get("cls"), fromMemory=True)
		return None

	def keep(self, found):
		"""Write a window to its program's file. Returns (whether it was written, why not or what it took the place of):
		a quick look never takes the place of a deep one; a deep look takes the place of whatever was there; the parts of
		the other windows stay exactly as they are."""
		path = self.path(found.program, found.site)
		if not path:
			return False, "VisionClaw could not tell which program this is, so the layout was not kept."
		with self._lock:
			sections = self._sections(found.program, found.site)
			wanted = identKey(found.ident)
			at, before = None, None
			for index, (_title, lines) in enumerate(sections):
				facts = self._facts(lines)
				if facts is not None and identKey(self._ident(facts[2])) == wanted:
					at, before = index, facts
					break
			if before is not None and RANKS.get(before[1], 0) > RANKS[found.look()]:
				return False, (f"A {before[1]} look at this window from {before[0]} is on file, and a {found.look()} look never takes "
					f"its place, so the file was left as it is. Say: {before[1]} learn this window, to learn it anew.")
			new = (keptCopy(found).title, sectionLines(found))
			note = ""
			if at is not None:
				sections[at] = new
				note = f"It takes the place of the {LOOK_SAID.get(before[1], before[1] + ' look')} from {before[0]}."
			else:
				sections.append(new)
			dropped = []
			while len(sections) > MAX_WINDOWS:
				oldest = min(
					(index for index, section in enumerate(sections) if section is not new),
					key=lambda index: (self._facts(sections[index][1]) or ("0000-00-00",))[0])
				dropped.append(sections.pop(oldest)[0])
			if dropped:
				note += f" The file keeps {MAX_WINDOWS} windows; the oldest, {_listed(dropped)}, gave way."
			what = "website" if found.site else "program"
			lines = [f"# How the windows of {found.site or found.program} are laid out", "", HEAD.format(what=what), ""]
			for _title, body in sections:
				lines += body
				if body and body[-1].strip():
					lines.append("")
			previous = self._text(path)
			try:
				os.makedirs(self.folder, exist_ok=True)
				safewrite.writeText(path, "\n".join(lines), encoding="utf-8", newline="\n")
			except OSError as e:
				return False, f"The layout could not be written to its file ({e})."
			# Looked at again before it is said to be kept (docs/PLAN-small-steps.md, S3): the file, read anew, must hold
			# this window with this look. Where it does not, the file is put back as it was.
			if not self._holds(found):
				self._putBack(path, previous)
				return False, ("The layout was written, but could not be read back from its file as this window, so it was "
					"not kept, and the file is as it was.")
			return True, note.strip()

	@staticmethod
	def _text(path):
		"""A file's text exactly as it is, or None where there is no file."""
		try:
			with open(path, encoding="utf-8", newline="") as f:
				return f.read()
		except (OSError, ValueError):
			return None

	def _holds(self, found):
		"""Whether the file, read as it now is, has this window's part with this look."""
		wanted = identKey(found.ident)
		for _title, lines in self._sections(found.program, found.site):
			facts = self._facts(lines)
			if facts is not None and identKey(self._ident(facts[2])) == wanted:
				return facts[1] == found.look()
		return False

	@staticmethod
	def _putBack(path, previous):
		"""The file as it was before a write that could not be read back: its old text, or no file."""
		try:
			if previous is None:
				os.remove(path)
			else:
				safewrite.writeText(path, previous, encoding="utf-8", newline="")
		except OSError as e:
			from . import debuglog
			debuglog.error("layout", f"The file of layouts could not be put back as it was: {path}", e)

	def forget(self, ident=None, program="", site=""):
		"""Take one window out of the file, or the whole file where ident is None. Returns how many windows went."""
		path = self.path(program, site)
		if not path:
			return 0
		with self._lock:
			sections = self._sections(program, site)
			if ident is None:
				try:
					os.remove(path)
				except OSError:
					return 0
				return len(sections)
			wanted = identKey(ident)
			kept = [section for section in sections
				if (self._facts(section[1]) is None or identKey(self._ident(self._facts(section[1])[2])) != wanted)]
			gone = len(sections) - len(kept)
			if not gone:
				return 0
			if not kept:
				try:
					os.remove(path)
				except OSError:
					return 0
				return gone
			try:
				with open(path, encoding="utf-8") as f:
					head = f.read().split("\n## ", 1)[0].rstrip("\n").split("\n")
				safewrite.writeText(path, "\n".join(
					head + [""] + [line for _title, body in kept for line in body + ([""] if body[-1].strip() else [])]),
					encoding="utf-8", newline="\n")
			except OSError:
				return 0
			return gone

	def forgetAll(self):
		"""Every file of layouts goes. Returns how many files went."""
		gone = 0
		try:
			names = [name for name in os.listdir(self.folder) if name.endswith(".md")]
		except OSError:
			return 0
		for name in names:
			try:
				os.remove(os.path.join(self.folder, name))
				gone += 1
			except OSError:
				pass
		return gone

	def lines(self, program="", site=""):
		"""What the file says now, for look_up: [(the window's title, the day, the mode, a line of it)], the lines as
		the user reads them, without their brackets and without the list of single parts."""
		found = []
		for title, body in self._sections(program, site):
			facts = self._facts(body)
			if facts is None:
				continue
			for line in body:
				text = line.strip()
				if text == PARTS_HEAD:
					break
				if not text.startswith("- ") or text.startswith("- Learned:"):
					continue
				found.append((title, facts[0], facts[1], re.sub(r"\s*\[\{.*\}\]\s*$", "", text[2:])))
		return found


# --- What goes to look_up, to the model that chooses, and on the program's scratchpad ---

# The words of a question about how a window is laid out, where something is in it, its keys, or what is next to what:
# only then are the lines of the file asked, so that an everyday question is not answered with a window's layout.
GATE = re.compile(
	r"\b(?:layout|laid out|lay ?out|arranged|organi[sz]ed|where (?:is|are|'s|can i find|do i find)|next to|beside|above|below|"
	r"left of|right of|tool ?bars?|menu ?bars?|status ?bars?|side ?bars?|ribbon|panes?|panels?|"
	r"shortcuts?|hot ?keys?|access keys?|which (?:keys?|buttons?|controls?)|what (?:buttons?|controls?|menus?|tabs?)|"
	r"parts? of (?:this|the) (?:window|dialog|program|app)|in (?:this|the) (?:window|dialog)|tour)\b", re.IGNORECASE)
ORIGIN = "what VisionClaw learned about how {where} is laid out"


def passageLines(layouts, program="", site=""):
	"""The lines of a program's file as look_up's passages: [(title, text)], each saying which window it is about, on
	which day it was learned and how."""
	return [(title, f"In the window {title}, learned on {day} with a {LOOK_SAID.get(mode, mode + ' look')}: {line}")
		for title, day, mode, line in layouts.lines(program, site)]


# How many lines of a learned layout one step is given at most (claw/worksheet.py, while worksheet.LAYOUT_ON).
STEP_LINES = 2


def stepLines(found, query, limit=STEP_LINES):
	"""The lines of a window's learned layout a step is given: the things whose whole name the step's own words say,
	the longest name first, at most limit; each says what it is, its key and what holds it, and when the window was
	learned. Never a name that is only a guess, and never what was typed (keptCopy). [] where nothing fits."""
	if found is None:
		return []
	words = set(plainText(query).split())
	kept = keptCopy(found)
	fits = [thing for thing in kept.things if thing.name and not thing.guess
		and any(len(word) >= 3 for word in plainText(thing.name).split()) and set(plainText(thing.name).split()) <= words]
	fits.sort(key=lambda thing: -len(plainText(thing.name).split()))
	lines = []
	for thing in fits[:limit]:
		said = partLine(kept, thing).rsplit(" [{", 1)[0]
		lines.append(f"In the layout VisionClaw learned of {kept.title} on {kept.day}: {said[2:]}.")
	return lines


def knownText(known, program="", site="", here=None):
	"""One sentence for the model that chooses: how many windows of this program VisionClaw knows the layout of, in
	which way, and whether the one in front is among them. "" where none is known."""
	if not known:
		return ""
	counted = {look: len([mode for _title, _day, mode, _ident in known if mode == look]) for look in (DEEP, QUICK, LIGHT)}
	ways = ", ".join(f"{counted[look]} with a {LOOK_SAID[look]}" for look in (DEEP, QUICK, LIGHT) if counted[look])
	where = f"the website {site}" if site else f"the program {program}"
	text = f"VisionClaw has learned how {_count(len(known), 'window')} of {where} {'is' if len(known) == 1 else 'are'} laid out ({ways})"
	if here is not None:
		mine = next((entry for entry in known if identKey(entry[3]) == identKey(here)), None)
		text += f", the one in front among them, on {mine[1]}" if mine else ", but not the one in front"
	return text + "."


def scratchLine(found):
	"""One line for the learning scratchpad of the program: what VisionClaw knows of this window's layout. Written from
	keptCopy: never what was typed."""
	found = keptCopy(found)
	parts = [regionLine(found, region, names=2, sample=False).rstrip(".") for region in found.regions()[:4]]
	return (f"VisionClaw learned how the {found.kind} {found.title} is laid out ({found.look()} look, {found.day}): "
		+ "; ".join(part for part in parts if part) + ". Its file of layouts has the rest.")


def storedText(written, note, found):
	"""One sentence about the file after a window was learned."""
	if written:
		return " ".join(part for part in (f"This is kept in VisionClaw's file of layouts for {found.where()}.", note) if part)
	return note or ""


PRIVATE_TEXT = (
	"This is a private place ({reason}), so VisionClaw tells you what it finds now and keeps nothing of it, and nothing "
	"it learned elsewhere is used here.")
CURTAIN_TEXT = (
	"NVDA's screen curtain is on, so no picture can be taken, and VisionClaw keeps and recalls nothing while it is on. "
	"Turn the screen curtain off and ask again.")
ASK_MODE = "Learn this window with a quick look, from its picture alone, or with a deep look, asking NVDA about every control?"
