# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - where VisionClaw acts, checked by plain code right before it acts. No NVDA dependencies.
#
# The owner said on 2026-11-24, after "type hello there" went nowhere inside NVDA (the yes to the question was given,
# and the text was typed while NVDA's own hidden window was in front): "visionclaw must always verify the current app,
# object, control, window, state, role, and whether browse mode is enabled or focus mode is enabled before acting", and:
# "and class, too. and any other object properties I may have forgotten to mention. including in web browsers,
# websites, and all foreground apps. current window and everything in it should take priority."
#
# So what is about to be acted on is read from the running NVDA at that moment (gototools.spot: the program, the
# window in front with its handle, class, title and kind, the control that has the focus with its kind, class, name and
# states, and whether a web page is in browse mode or focus mode), never taken from what was remembered or what a model
# wrote; and where it does not fit, nothing is done and the sentence says what was found. A fact that could not be read
# is held against nothing: the place is then not known, and the older behaviour stands.
#
# The kinds of control and the states are NVDA's own names, read from NVDA 2026.3.1's controlTypes (tests/
# nvda_objects.json). That Enter or Space on a form field in browse mode switches to focus mode, and that NVDA+Space
# switches between the two, was read in the user guide of the NVDA installed on the owner's computer (2026.3.1,
# "Browse Mode") and in its commands (toggleVirtualBufferPassThrough, kb:NVDA+space).

import re

from . import match

# How long NVDA's own facts may lag behind Windows after a question was answered, and how often they are read again.
SETTLE_SECONDS = 1.0
LOOK_SECONDS = 0.1
# After VisionClaw's own question closes, Windows gives the window back its focus a moment later, on the control that had
# it before the question. A click or a key that comes while the focus is still moving lands where it should not: a menu
# that just opened closes again, a box that was given the focus loses it. Found inside NVDA on 2026-11-25: Notepad's File
# menu clicked right after "Click File?" did not open, and the Encoding box of Notepad's Save as window lost the focus
# before VisionClaw's first arrow press. So the focus must have stayed on one control this long before VisionClaw acts.
STEADY_SECONDS = 0.3

# Kinds of control on which typed letters do something else than type: a space presses a button, toggles a check box
# or a switch, chooses a radio button, a tab or a menu item; a letter opens a menu or moves a slider. A list and a tree
# are not here: typing letters there jumps to the item they begin, which is a keyboard way of its own.
TAKES_NO_TEXT = frozenset((
	"BUTTON", "TOGGLEBUTTON", "SPLITBUTTON", "MENUBUTTON", "DROPDOWNBUTTON", "TREEVIEWBUTTON", "LINK", "CHECKBOX",
	"RADIOBUTTON", "SWITCH", "MENUITEM", "CHECKMENUITEM", "RADIOMENUITEM", "MENUBAR", "MENU", "POPUPMENU", "TAB",
	"TABCONTROL", "SLIDER", "SCROLLBAR"))
# Kinds of control that take typed text. Only for NVDA's own windows, where anything else is not typed into.
TAKES_TEXT = frozenset((
	"EDITABLETEXT", "PASSWORDEDIT", "DOCUMENT", "RICHEDIT", "TERMINAL", "COMBOBOX", "SPINBUTTON", "IPADDRESS",
	"HOTKEYFIELD", "EDITBAR", "DATEEDITOR", "TABLECELL"))
# A terminal takes typing whatever it says of itself: its text is read-only to screen readers, its input is the keys.
ALWAYS_TEXT = frozenset(("TERMINAL",))


def _text(facts, key):
	"""A fact as plain text, "" where it is not text: a fact that is not what NVDA gives is not known."""
	value = (facts or {}).get(key)
	return value if isinstance(value, str) else ""


def _handle(facts):
	value = (facts or {}).get("window")
	return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _states(facts):
	return {str(state) for state in (facts.get("focusStates") or ())}


def thing(facts):
	"""The control that has the focus, in NVDA's words: the button "Save", an edit field with no name."""
	role = facts.get("focusRoleText") or ""
	name = facts.get("focusName") or ""
	if role and name:
		return f"the {role} \"{name}\""
	if name:
		return f"\"{name}\""
	return f"a {role} with no name" if role else "a control NVDA cannot name"


def window(facts):
	"""The window in front, in words: "Untitled - Notepad" of notepad."""
	title, app = facts.get("title") or "", facts.get("app") or ""
	if title and app:
		return f"\"{title}\" of {app}"
	return f"\"{title}\"" if title else (app or "a window NVDA cannot name")


def _known(facts):
	return bool(_text(facts, "app") or _text(facts, "title") or _handle(facts))


def moved(before, now):
	"""A sentence where the window in front now is not the one that was in front before (a question was asked between
	them); "" where it is the same, or where either could not be read. The same window is told by its handle where both
	have one, else by its program and class; a title alone tells nothing, as it changes when a document is typed into
	("*Untitled") or a page loads."""
	if not _known(before) or not _known(now):
		return ""
	if _handle(before) and _handle(now):
		same = _handle(before) == _handle(now)
	elif _text(before, "windowClass") and _text(now, "windowClass"):
		same = (_text(before, "app").lower(), _text(before, "windowClass")) == (
			_text(now, "app").lower(), _text(now, "windowClass"))
	else:
		return ""
	if same:
		return ""
	return (f"Nothing was done: VisionClaw does not act on another window than the one it was about to act on. When you "
		f"were asked, {window(before)} was in front; now {window(now)} is. Go back to "
		f"{before.get('title') or 'that window'} and ask again.")


def focusMoved(before, now):
	"""A sentence where the control that has the focus now is not the one that had it before: another kind, name or
	class. Its states and value may change (it was typed into, selected). "" where it is the same or was not read."""
	if not (_text(before, "focusRole") or _text(before, "focusName")) or not (
			_text(now, "focusRole") or _text(now, "focusName")):
		return ""
	keys = ("focusRole", "focusName", "focusClass", "focusUIAClass")
	if all(_text(before, key) == _text(now, key) for key in keys):
		return ""
	return (f"Nothing was done: VisionClaw does not act on another control than the one it was about to act on. When you "
		f"were asked, the focus was on {thing(before)}; now it is on {thing(now)}. Go back to "
		f"{before.get('focusName') or 'that control'} and ask again.")


# Windows' frame for the apps of the Microsoft Store. NVDA names the window in front after it, whatever app it holds; the
# app itself is the one that has the focus inside it. Found inside NVDA on 2026-11-25: the store game Pinball Star was
# called "applicationframehost" in the answer and in the file of layouts, where every store app would have shared one.
FRAME_HOSTS = frozenset(("applicationframehost",))


def programOf(outer, inner=""):
	"""The program in front by name: inner, the app of the control that has the focus, where outer, the app of the window
	in front, is Windows' frame for store apps; outer otherwise."""
	outer, inner = str(outer or ""), str(inner or "")
	if outer.lower() in FRAME_HOSTS and inner and inner.lower() not in FRAME_HOSTS:
		return inner
	return outer


def sameFocus(before, now):
	"""Whether the focus is on the same control in both readings, by its kind, name and classes, for STEADY_SECONDS.
	True where either could not be read: then there is nothing to wait for."""
	keys = ("focusRole", "focusName", "focusClass", "focusUIAClass")
	if not (_text(before, "focusRole") or _text(before, "focusName")) or not (
			_text(now, "focusRole") or _text(now, "focusName")):
		return True
	return all(_text(before, key) == _text(now, key) for key in keys) and _handle(before) == _handle(now)


def typing(facts):
	"""A sentence where what has the focus does not take typed text, and nothing may be typed; "" where it does, or
	where nothing could be read."""
	if not _known(facts) and not facts.get("focusRole"):
		return ""
	role, states = facts.get("focusRole") or "", _states(facts)
	if facts.get("browse") is True:
		return ("Nothing was typed: VisionClaw does not type on a web page in browse mode, where letters move NVDA's "
			"reading position instead of typing. Go to the field where the text goes, press Enter on it or NVDA+Space to "
			"turn on focus mode, then ask again, or say which field of the page the text goes into.")
	if "EDITABLE" in states:
		return ""
	what = thing(facts)
	if role in TAKES_NO_TEXT:
		return (f"Nothing was typed: VisionClaw does not type on {what}, where typed letters would press, choose or move "
			f"something instead of typing. Move to the field where the text goes, then ask again.")
	if "UNAVAILABLE" in states:
		return f"Nothing was typed: VisionClaw does not type on {what}, which is unavailable. Nothing there takes text now."
	if "READONLY" in states and role not in ALWAYS_TEXT:
		return (f"Nothing was typed: VisionClaw does not type on {what}, which is read-only. Move to the field where the "
			f"text goes, then ask again.")
	if str(facts.get("app") or "").lower() == "nvda" and role not in TAKES_TEXT:
		return (f"Nothing was typed: VisionClaw does not type into NVDA itself, which is in front with the focus on {what}, "
			f"not on a field. Go to the program where the text goes, then ask again.")
	return ""


# --- Typing into a field of a web page from browse mode (docs/PLAN-small-steps.md, S5) ---
# The owner chose on 2026-12-04 ("Yes, and say so"): where the words ask to type into a field that is on the page, that
# field is put into focus mode the way NVDA's Enter does, then the text is typed and read back, and the answer says that
# the field is now in focus mode and how to get back (Escape or NVDA+Space). Without a field named in the words, typing
# in browse mode is refused as before (typing).
_INTO = re.compile(r"\b(?:into|inside|in)\s+(?:the\s+|this\s+|that\s+|my\s+)?(?P<name>[^.,;:!?\"]{1,60}?)\s*[.!?]*\s*$", re.I)
# Words that call a thing a field, so that the page's one field may be meant by them alone ("the search box").
_FIELD_WORDS = re.compile(r"\b(?:field|box|bar|textbox|input|edit|text\s+area)\b", re.I)
# How long NVDA may take to switch to focus mode after a field was activated, and how often it is looked at.
FOCUS_MODE_SECONDS = 1.5


def fieldWords(words, typed=""):
	"""What the user's words call the field the text is to go into, and whether they call it a field: ("search box",
	True) for "type hello into the search box", ("Search the shop", False) for "type hello in Search the shop", ("", False)
	where they name none. The text to be typed is taken out first, so that words inside it are never taken for the field;
	only "in" or "into" before the end of the words names one."""
	text = " ".join(str(words or "").split())
	if typed:
		text = text.replace(" ".join(str(typed).split()), " ")
	text = re.sub(r"[\"“”]", " ", text)
	# What is to be done after the typing is no part of the field's name: "into the search box and search". Nor are the
	# words that say what becomes of the text the field holds: ", replacing what is there".
	text = _AFTER_TYPING.sub("", " ".join(text.split()))
	text = _WAY_TAIL.sub("", text)
	found = _INTO.search(" ".join(text.split()))
	if not found:
		return "", False
	# "replace the text in the search box with cats": once the text is taken out, "with" is left behind the name.
	name = re.sub(r"\s+with$", "", found.group("name").strip(" '"), flags=re.I)
	return (name, bool(_FIELD_WORDS.search(name))) if name else ("", False)


def callsField(text):
	"""Whether a name calls a thing a field: "the search box", "the email field"."""
	return bool(_FIELD_WORDS.search(str(text or "")))


# What the words ask to be done once the text is in the field, at their end: "and search", ", then press Enter".
_AFTER_TYPING = re.compile(r"\s*(?:,|\band\b|\bthen\b)(?:\s*(?:and|then)\b)*\s*(?:search|submit|send|go|press|hit|click|tap|"
	r"log\s*in|sign\s*in)\b.*$", re.I)
# Words that ask for Enter after the typing: to search, send, submit, sign in, or Enter itself.
_SUBMITS = re.compile(r"\b(?:search(?:es|ed)?|submit|send|go|log ?in|sign ?in|(?:press|hit|and|then) enter)\b", re.I)
# Such a word as part of a thing's name says nothing of Enter: "the search box", "the sign in form", "the send button".
_NAMED_SO = re.compile(r"\b(?:search|sign ?in|log ?in|send|submit)\s+(?:box|field|bar|input|area|engine|form|page|button|"
	r"results?|query|text|tab)\b", re.I)
# The text to be typed, where it is not known apart from the words: between the word that types and the field.
_TYPED_PART = re.compile(r"\b(?:type|write|put|enter|fill\s+in)\s+(.+?)\s+(?:into|inside|in|on)\b", re.I)


def pressesEnter(words, typed=""):
	"""Whether the user's words ask for Enter after the text is typed: to search, send, submit or sign in, or Enter itself.
	The text to be typed and a thing's name are taken out first, so that "type hello into the search box" and "type go home
	into the search bar" press nothing. Found inside NVDA on 2026-12-05: the word search in "the search box" pressed Enter."""
	text = " ".join(str(words or "").split())
	if typed:
		text = text.replace(" ".join(str(typed).split()), " ")
	else:
		text = _TYPED_PART.sub(" into ", text, count=1)
	text = re.sub(r"[\"“”][^\"“”]*[\"“”]", " ", text)
	return bool(_SUBMITS.search(_NAMED_SO.sub(" ", text)))


def takesText(item):
	"""Whether a field of a web page (webtools.pageItems) takes typed text: an edit field that is not read-only, or a combo
	box that says it can be edited. A list to choose from, a check box and a button do not."""
	kind = (item or {}).get("kind")
	if kind == "edit field":
		return item.get("editable", True) is not False
	return kind == "combo box" and item.get("editable") is True


# --- What a model chose for typing, held against the user's own words ---
# Checked before the step (the owner, 2026-12-05: "tests and verifies each step before and after the step is executed").
# The text to be typed and the field it goes into are fields a model fills in. The text is typed after the usual question
# only where it is in the user's own words; text a model wrote itself (a date, an address it does not know, a note it
# made up) is asked about every time, whatever the settings say, with a sentence that says so. Never refused: the user
# may have asked for text to be written for them.
NOT_SAID = "The text to type is not in your own words; the model wrote it."
_QUOTE_MARKS = re.compile(r"[\"'‘’“”`]")


def _plainWords(text):
	return " ".join(_QUOTE_MARKS.sub("", str(text or "").lower()).split())


def typedSaid(words, typed):
	"""Whether the text to be typed is in the user's own words, compared without regard to case, quotes and spacing."""
	wanted = _plainWords(typed)
	return bool(wanted) and wanted in _plainWords(words)


# --- What plain code knows is never left to a model: today's date ---
# Found inside NVDA on 2026-12-05: asked to type today's date on the 5th of December, Qwen3.5 9B wrote 2026-01-01 (its own
# thinking said it had no access to the date), and after the question that says the model wrote the text, that was typed.
# The date is a fact of this computer, read from its clock. Kept narrow: a word for typing, followed at once by the date
# of today; never in quotes (then the words themselves are the text), never a bare "the date" (a date may follow it),
# never where it names a field ("the current date field").
DATE = "date"
_NOW = re.compile(
	r"\b(?:type|types|typing|enter|write|put|insert|add|fill in)\s+(?:in\s+)?"
	r"(?:today['’]?s date|the current date|the date today|the date of today)\b"
	r"(?!\s+(?:field|box|picker|column|cell|control|format)\b)", re.IGNORECASE)
# Said at the start of the question before typing and in the answer, where the date came from the clock.
FROM_CLOCK = "Today's date is taken from this computer's clock, not from the model."


def nowAsked(words):
	"""Which fact of this moment the user's own words ask to have typed: DATE, or None. Plain code then reads the fact
	itself, and what a model wrote for it is not used."""
	return DATE if _NOW.search(str(words or "")) else None


def fieldFits(words, typed, label):
	"""Whether a thing a model chose to type into fits what the user's words call the field: at least one telling word of
	what they call it is in the thing's name, or nearly (match.fits). The text to be typed is taken out first, so that a
	word of it never names a thing. True where the words name no field, or name it only by its place: then there is
	nothing to hold the choice against."""
	name = fieldWords(words, typed)[0] if words else ""
	return not name or match.fits(name, label)


# --- A field that already holds text ---
# Found inside NVDA on 2026-12-05 on wikipedia.org: hello was still in the search box, "type cats into the search box and
# search" typed cats after it, and Wikipedia searched for hellocats. Asked which way a field that holds text is treated,
# the owner chose "Ask every time": before text is typed into a field that holds text, the user is asked whether to
# replace it, add to it or stop, whatever the settings say and also in a search box. Only where the user's own words say
# which is that done without the question. What a field holds is read by the add-on (nvdatools._typedFacts); what the
# words say, and whether Control+A selected all of it, is decided here; the read-back after it is claw/readback.py's.
EMPTY, REPLACE, ADD = "empty", "replace", "add"
# Words that say the text a field holds is to go, and words that say it is to stay with the new text after it.
_REPLACES = re.compile(r"\b(?:replac(?:e|es|ing)|overwrit(?:e|es|ing)|instead\s+of|in\s+place\s+of|"
	r"(?:clear|eras|delet|remov)(?:e|es|ing)?\s+(?:it|that|the|what|out)\b)", re.I)
_ADDS = re.compile(r"\b(?:append(?:s|ing)?|add(?:s|ing)?(?:\s+it)?\s+to|after\s+(?:what|the\s+text)|"
	r"keep(?:s|ing)?\s+(?:what|the\s+text)|at\s+the\s+end\s+of\s+(?:what|the\s+text)|"
	r"without\s+(?:deleting|clearing|removing|replacing|erasing|overwriting))\b", re.I)
# Such words after the field's name, which are no part of the name: ", replacing what is there", "and keep what is there".
_WAY_TAIL = re.compile(r"\s*(?:,\s*|\b(?:and|but)\s+)?(?:(?:by\s+)?replacing|overwriting|keeping|keep|instead\s+of|"
	r"in\s+place\s+of|without\s+(?:deleting|clearing|removing|replacing|erasing|overwriting))\b.*$", re.I)


def fillWay(words, typed=""):
	"""What the user's own words say is done with the text a field already holds: REPLACE, ADD, or None where they say
	neither, and the user is asked. The text to be typed, and anything in quotes, is taken out first, so that "type keep
	calm into the box" says nothing."""
	text = " ".join(str(words or "").split())
	if typed:
		text = text.replace(" ".join(str(typed).split()), " ")
	text = " ".join(re.sub(r"[\"“”][^\"“”]*[\"“”]", " ", text).split())
	if _ADDS.search(text):
		return ADD
	return REPLACE if _REPLACES.search(text) else None


def allSelected(facts, field):
	"""Checked after Control+A in a field whose text is to be replaced, before anything is typed: a sentence where NVDA
	reads the field's own text and its selection and not all of the text is selected, so that typing would add to it; ""
	where all of it is selected, or where either could not be read (then the read-back after the typing decides). What
	the field holds is never said. facts: {"text", "selection"} as nvdatools._typedFacts reads them."""
	if not facts or facts.get("protected"):
		return ""
	text, selection = facts.get("text"), facts.get("selection")
	if not isinstance(text, str) or not isinstance(selection, str):
		return ""
	whole = " ".join(text.split())
	if not whole or " ".join(selection.split()) == whole:
		return ""
	return (f"Nothing was typed: VisionClaw pressed Control+A in the {field} to select what it holds, but NVDA reads that not "
		f"all of it is selected, and VisionClaw does not type where that would add to the text instead of replacing it. "
		f"Select the text in the field yourself with Control+A, then ask again.")


# Kinds of control that take typed text where their states say nothing of it.
_TEXT_KINDS = ("EDITABLETEXT", "PASSWORDEDIT")


def inField(facts, field):
	"""Checked after a field of a web page was put into focus mode and before anything is typed: a sentence where the focus
	is on something that takes no typed text (the page itself, a list to choose from, a read-only field), and nothing may
	be typed; "" where it takes text, or where nothing could be read. field: the field as it was named to the user."""
	if not _known(facts) and not facts.get("focusRole"):
		return ""
	role, states = facts.get("focusRole") or "", _states(facts)
	if "READONLY" not in states and "UNAVAILABLE" not in states and ("EDITABLE" in states or role in _TEXT_KINDS):
		return ""
	return (f"Nothing was typed: the {field} was opened the way Enter does, but the focus is on {thing(facts)}, which takes "
		f"no typed text, and VisionClaw does not type there. Move to the field where the text goes, then ask again.")


# Said after the text was typed into a field that was put into focus mode for it, and where it could not be.
FOCUS_MODE_TEXT = ("The {field} is now in focus mode, so what is typed goes into it. To get back to browse mode, press "
	"Escape or NVDA+Space.")
NOT_FOCUS_MODE = ("Nothing was typed: the {field} could not be put into focus mode, and VisionClaw does not type in browse "
	"mode, where letters would move NVDA's reading position. Press Enter on the field or NVDA+Space, then ask again.")


def checked(facts):
	"""What was checked before acting, in one line for VisionClaw's log. Never the value of a field: that may be text
	the user typed in another program."""
	if not facts:
		return "Where VisionClaw was to act could not be read."
	parts = [f"program {facts.get('app') or '?'}", f"window {window(facts)}"]
	if facts.get("windowClass"):
		parts.append(f"window class {facts['windowClass']}")
	if facts.get("windowRole"):
		parts.append(f"window kind {facts['windowRole']}")
	parts.append(f"focus {thing(facts)}")
	if facts.get("focusRole"):
		parts.append(f"kind {facts['focusRole']}")
	for key, label in (("focusClass", "class"), ("focusUIAClass", "UI Automation class")):
		if facts.get(key):
			parts.append(f"{label} {facts[key]}")
	states = sorted(_states(facts))
	if states:
		parts.append("states " + ", ".join(states))
	if facts.get("browse") is True:
		parts.append("browse mode")
	elif facts.get("browse") is False:
		parts.append("focus mode")
	if facts.get("own"):
		parts.append("VisionClaw's own window")
	return "Checked before acting: " + "; ".join(parts) + "."
