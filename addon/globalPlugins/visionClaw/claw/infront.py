# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a request to go somewhere, read against the window in front first. The owner said on 2026-11-25, after
# "go to the privacy and security" was read inside NVDA's own settings as Windows' Privacy settings page: "I typed
# privacy settings the first time and it took me to windows settings. It did not take into account the program I was
# in and the dialog and the window, objejct, control, role, state, class, any web elements, browse or focus mode... all
# this must be accounted for." His rule of 2026-11-24 stands behind it: the current window and everything in it take
# priority. So, by plain code and before any model chooses a job (meant):
#   - Only a request to be somewhere or to open or show something ("go to", "take me to", "open", "show me"), in one go,
#     that does not say which kind of thing it is (a page, a tab, a button: then the words say it already, and the job
#     that puts the user there reads them, claw/placing.py).
#   - Its words are held against the things of the window in front: their names, their roles, their states and what
#     holds them; a thing that is unavailable or not shown is passed over. The pages of a dialog (a list or tree of
#     categories, as NVDA's settings have, or tabs) are pages only in a dialog; on a web page, in browse mode, its links,
#     buttons, fields and headings, a heading first for "go to" and a link first for "open".
#   - Every telling word of the request must be in the thing's name, as it is or as a slip away; the thing whose name the
#     words cover most wins, and where two different things are as good, nothing is decided here.
#   - Words that say the thing is elsewhere (Windows, a folder, a file, a website, another program) keep the request as
#     it was, unless they are part of the name of the thing in the window ("Windows OCR").
# The request is then said in the words the job that puts the user there knows ("go to the Privacy and Security page",
# "click the Privacy link", "go to the heading Shipping"), and the user is told: "Understood as". Nothing is pressed
# here, and no model is asked. No NVDA dependencies.

import re

from . import spelling

# A wish to be somewhere, or to open or show something, as the whole request.
_WISH = re.compile(
	r"^\W*(?:please\s+)?(?:(?:can|could|would|will)\s+(?:you|ya|u)\s+(?:please\s+)?)?"
	r"(?P<verb>go(?:\s+back)?\s+to|go\s+into|take\s+me\s+to|bring\s+me\s+to|get\s+me\s+to|get\s+to|move\s+to|jump\s+to|"
	r"switch\s+to|navigate\s+to|head\s+to|put\s+me\s+(?:on|in|at)|show\s+me|show|bring\s+up|pull\s+up|open\s+up|open)"
	r"\s+(?P<rest>.+?)\s*(?:,?\s*please)?[.!?]*\s*$", re.IGNORECASE)
_OPENS = ("show me", "show", "bring up", "pull up", "open up", "open")
# Words that say what kind of thing it is: then the words say it, and no reading is needed.
_KIND_SAID = re.compile(
	r"\b(?:pages?|tabs?|buttons?|links?|check ?box(?:es)?|tick ?box(?:es)?|radio ?buttons?|fields?|box(?:es)?|combo ?box(?:es)?|"
	r"drop[- ]?downs?|headings?|menus?|menu ?items?|lists?|list ?box(?:es)?|trees?|tree ?views?|sliders?|spin ?box(?:es)?|"
	r"edit ?(?:field|box)|text ?(?:field|box)|dialogs?|dialogues?|windows? (?:called|named|titled))\b", re.IGNORECASE)
# Words that say the thing is somewhere else than the window in front.
_ELSEWHERE = re.compile(
	r"\b(?:windows|control panel|start menu|taskbar|task bar|system tray|notification area|desktop|file explorer|explorer|"
	r"folders?|files?|documents? folder|website|web ?site|web ?page|internet|online|browser|app|application|program|"
	r"programme)\b|https?://|\bwww\.|\b\w+\.(?:com|org|net|co|uk|io|gov|edu|txt|pdf|docx?|xlsx?|md|exe)\b", re.IGNORECASE)
# Words that say the thing is right here: taken away before the words are held against the window.
_HERE = re.compile(
	r"\b(?:in|on|of|from)\s+(?:this|the current|the|my)\s+(?:window|dialog|dialogue|program|app|application|screen|"
	r"settings|preferences)\b|\b(?:right\s+)?here\b|\bin\s+nvda\b", re.IGNORECASE)
# Words that tell nothing about which thing is meant.
_EMPTY = frozenset((
	"the a an my this that its your our of for and or to in on at with by from please now me us it is "
	"page pages tab tabs section sections category categories panel pane screen area part group "
	"settings setting options option preferences prefs configuration config").split())
# Words a request may say only to mean settings in general: where nothing else is left, they are the name.
_GENERIC = frozenset("settings setting options option preferences prefs configuration config".split())
# A request of more than one thing is left whole.
_MORE = re.compile(r",|;|\bthen\b|\band also\b|\bafter that\b", re.IGNORECASE)

# What NVDA calls each kind of thing (NVDA 2026.3.1's controlTypes.Role names, as tests/nvda_objects.json has them),
# and how the job that puts the user there says it.
PAGES = ("LISTITEM", "TREEVIEWITEM", "TAB", "PROPERTYPAGE")
CONTROLS = {
	"BUTTON": "button", "TOGGLEBUTTON": "button", "CHECKBOX": "checkbox", "RADIOBUTTON": "radio button",
	"COMBOBOX": "combo box", "EDITABLETEXT": "edit field", "LINK": "link", "SLIDER": "slider", "SPINBUTTON": "spin box",
	"HEADING": "heading"}
# What holds the pages of a dialog.
PAGE_HOLDERS = ("LIST", "TREEVIEW", "PAGETABLIST", "TABCONTROL", "DIALOG", "")
# States of a thing that is not there to go to.
_GONE = ("INVISIBLE", "UNAVAILABLE", "OFFSCREEN")
# Classes of window that are a dialog of Windows (read on Microsoft Learn, "About Window Classes", as claw/scope.py has it).
DIALOG_CLASSES = ("#32770",)
# How much of the thing's name the words must cover, at least.
LEAST_COVER = 0.5
# The router's fact that carries a request read against the window in front, with its job, to the planner
# (planner.decided): (the request as read, the job).
FACT = "inFront"


class Thing:
	"""A thing of the window in front: its name, NVDA's role for it, NVDA's states, and the role of what holds it."""

	def __init__(self, name, role, holder="", states=()):
		self.name = " ".join(str(name or "").split())
		self.role = str(role or "").upper()
		self.holder = str(holder or "").upper()
		self.states = tuple(str(state).upper() for state in (states or ()))

	@classmethod
	def of(cls, value):
		"""A Thing from a Thing, a dict (name, role, holder or up, states) or a list (name, role, holder, states)."""
		if isinstance(value, Thing):
			return value
		if isinstance(value, dict):
			up = value.get("up")
			holder = value.get("holder") or (up.get("role", "") if isinstance(up, dict) else "")
			return cls(value.get("name"), value.get("role"), holder, value.get("states") or ())
		value = list(value) + ["", "", ()]
		return cls(value[0], value[1], value[2], value[3])

	def __repr__(self):
		return f"Thing({self.name!r}, {self.role})"


class Taken:
	"""A request read against the window in front: text, the request in the words of the job that puts the user there;
	thing, what it is about; why, a sentence for VisionClaw's log."""

	def __init__(self, text, thing, why):
		self.text, self.thing, self.why = text, thing, why

	@property
	def job(self):
		"""The job the request now names for certain: a click, the heading of a web page, or being put on a thing."""
		if self.text.startswith("click "):
			return "click"
		if self.text.startswith("go to the heading "):
			return "go_to"
		return "go_to_control"


def _words(text):
	return [word.split("'")[0] for word in spelling.words(text)]


def _same(said, named):
	if said == named:
		return True
	for ending in ("es", "s", "ing", "ed"):
		if said.endswith(ending) and said[:-len(ending)] == named or named.endswith(ending) and named[:-len(ending)] == said:
			return True
	return len(said) >= 5 and len(named) >= 5 and spelling.cost(said, named) <= 1.0


def wish(request):
	"""(verb, the words after it) where the request is one wish to be somewhere or to open or show something and does
	not say which kind of thing; else None. Plain code."""
	found = _WISH.match(" ".join(str(request or "").split()))
	if not found:
		return None
	rest = found.group("rest")
	if _MORE.search(rest) or _KIND_SAID.search(rest) or '"' in rest:
		return None
	return " ".join(found.group("verb").lower().split()), rest


def isDialog(place):
	place = place or {}
	return str(place.get("windowClass") or "") in DIALOG_CLASSES or str(place.get("windowKind") or "").lower() == "dialog"


def _usable(thing, place):
	if not thing.name or any(state in _GONE for state in thing.states):
		return False
	if thing.role in PAGES:
		if thing.role in ("LISTITEM", "TREEVIEWITEM"):
			return isDialog(place) and thing.holder in PAGE_HOLDERS
		return True
	if thing.role == "HEADING":
		return bool((place or {}).get("web"))
	return thing.role in CONTROLS


def _rank(thing, verb, place):
	"""Which kind of thing comes first for this verb and place: lower is first."""
	web, opens = bool((place or {}).get("web")), verb in _OPENS
	if thing.role in PAGES:
		return 0
	if web and not opens:
		order = ("HEADING", "LINK", "BUTTON")
	elif web:
		order = ("LINK", "BUTTON", "HEADING")
	else:
		order = ("BUTTON", "TOGGLEBUTTON", "CHECKBOX", "RADIOBUTTON", "COMBOBOX", "EDITABLETEXT", "LINK")
	return 1 + (order.index(thing.role) if thing.role in order else len(order))


def _plainName(name):
	"""A name as the job that puts the user there reads it: a mark it cannot read between words is a space
	("Keyboard/Multitouch" is "Keyboard Multitouch"); the words are the same."""
	return " ".join(re.sub(r"[^\w'.&+\s-]", " ", name).split()) or name


def _said(thing, verb):
	"""The request in the words of the job that puts the user there."""
	if thing.role in PAGES:
		return f"go to the {_plainName(thing.name)} {'tab' if thing.role == 'TAB' else 'page'}"
	if thing.role == "HEADING":
		return f"go to the heading {thing.name}"
	kind = CONTROLS.get(thing.role, "button")
	if verb in _OPENS and thing.role in ("BUTTON", "TOGGLEBUTTON", "LINK"):
		return f"click the {thing.name} {kind}"
	return f"go to the {thing.name} {kind}"


def meant(request, things, place=None):
	"""The request read against the window in front (a Taken), or None where its words do not name exactly one thing of
	it, say which kind of thing they mean, or say it is elsewhere. things: the things of the window in front (Thing, or
	what Thing.of takes); place: what is known of the window in front ({"app", "title", "windowClass", "windowKind",
	"web", "browse"}). Never raises."""
	try:
		return _meant(request, things, place or {})
	except Exception:
		return None


def _meant(request, things, place):
	wished = wish(request)
	if wished is None:
		return None
	verb, rest = wished
	rest = _HERE.sub(" ", rest)
	app = str(place.get("app") or "").lower()
	words = [word for word in _words(rest) if word != app and not (app == "nvda" and word == "nvda")]
	core = [word for word in words if word not in _EMPTY]
	if not core:
		core = [word for word in words if word in _GENERIC]
	if not core:
		return None
	found = []
	for thing in (Thing.of(value) for value in things or ()):
		if not _usable(thing, place):
			continue
		named = [word for word in _words(thing.name) if word not in _EMPTY or word in _GENERIC] or _words(thing.name)
		if not named or not all(any(_same(word, name) for name in named) for word in core):
			continue
		cover = sum(1 for name in named if any(_same(word, name) for word in core)) / len(named)
		# Where every word that matches is one that points elsewhere ("windows"), only the whole name counts: "my
		# windows settings" is no page called Windows OCR.
		if cover < LEAST_COVER or (cover < 1 and all(_ELSEWHERE.search(word) for word in core)):
			continue
		found.append((-cover, _rank(thing, verb, place), len(named), thing))
	if not found:
		return None
	found.sort(key=lambda item: item[:3])
	best = found[0]
	# Two different things as good: nothing is decided here (the same name twice, as a page's list item and the page
	# itself, is one thing).
	for other in found[1:]:
		if other[:2] == best[:2] and other[3].name.lower() != best[3].name.lower():
			return None
	thing = best[3]
	# Words that say it is elsewhere count, unless they are words of the thing's own name.
	left = " ".join(word for word in _words(rest) if not any(_same(word, name) for name in _words(thing.name)))
	if _ELSEWHERE.search(left):
		return None
	what = "a page of the dialog" if thing.role in PAGES else f"a {CONTROLS.get(thing.role, thing.role.lower())}"
	where = place.get("title") or place.get("app") or "the window in front"
	return Taken(_said(thing, verb), thing, f"{what} {thing.name!r} of {where!r}")
