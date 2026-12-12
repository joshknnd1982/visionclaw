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

import itertools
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


# --- Keys pressed for the user: the check before the step (press_keys) ---
# The owner's rule of 2026-12-05: every step is checked before it is done. The keys are a field a model fills in, so they
# are held against the user's own words. A key the words name, however they say it ("control s", "ctrl+s", "the escape
# key"), is the user's. A key the words do not name is the model's choice: it is pressed only after a question that says
# so, asked whatever the settings say (the add-on, nvdatools.keysNote); never refused, because "copy this" is rightly
# done with a key. The one leniency: where the notes on Windows' own keys (claw/knowledge/windows-keyboard.md, written
# from Microsoft's page) say of that very key that it does what the words ask ("Control+C copies"), plain code has
# checked the model's choice against a source, and the usual question stands. Only the key's own verb is compared, so
# the notes cannot tell a tab from a window; it leaves the older behaviour and never presses more than before.
_KEY_WORDS = {"ctrl": "control", "esc": "escape", "return": "enter", "win": "windows", "del": "delete", "ins": "insert"}
# How people say a key that NVDA writes as one word.
_SPOKEN = {
	"control": ("control", "ctrl"), "windows": ("windows", "win"), "escape": ("escape", "esc"), "enter": ("enter", "return"),
	"delete": ("delete", "del"), "space": ("space", "spacebar", "space bar"), "backspace": ("backspace", "back space"),
	"uparrow": ("up arrow", "arrow up", "uparrow", "up"), "downarrow": ("down arrow", "arrow down", "downarrow", "down"),
	"leftarrow": ("left arrow", "arrow left", "leftarrow", "left"),
	"rightarrow": ("right arrow", "arrow right", "rightarrow", "right"),
	"pageup": ("page up", "pageup"), "pagedown": ("page down", "pagedown"), "capslock": ("caps lock", "capslock"),
	"applications": ("applications", "application", "context menu"), "printscreen": ("print screen", "printscreen"),
}
# Between keys held together, as people write and say them: a plus, a hyphen, "plus", "and", or only a space. Never
# nothing: "controls" is no Control+S.
_HELD_WITH = r"(?:\s*[+-]\s*|\s+(?:plus\s+|and\s+)?)"
_PRESSING = r"(?:press(?:es|ed|ing)?|hit(?:s|ting)?|push(?:es|ed|ing)?|tap(?:s|ped|ping)?|strike|send|punch\s+in|use)"
_KEY_LIST = re.compile(r"\s*,\s*|\s+(?:and\s+then|then|and|followed\s+by|or)\s+")
_KEY_TAIL = re.compile(r"\s+(?:to|in|on|for|so|when|while|until|here|there|now|please|once|twice|again)\b.*$")


def keyParts(name):
	"""One key, or keys held together, as a model wrote it, in parts as NVDA names them: "Ctrl+Shift+S" gives
	["control", "shift", "s"]."""
	parts = [part for part in str(name or "").lower().replace(" ", "").split("+") if part]
	return [_KEY_WORDS.get(part, part) for part in parts]


def _spokenKey(part):
	return "(?:" + "|".join(r"\s+".join(re.escape(word) for word in form.split()) for form in _SPOKEN.get(part, (part,))) + ")"


def keySaid(words, name):
	"""Whether the user's own words name this key. Keys held together are found anywhere in the words, the held keys in
	any order ("shift control s"). A key alone is a word people also use for other things (end, tab, enter, a), so it
	counts only where the words say it is a key: after a word for pressing, in the list of keys that follows it, or
	next to the word key."""
	text = " ".join(str(words or "").lower().split())
	parts = keyParts(name)
	if not text or not parts:
		return False
	held, last = parts[:-1], parts[-1]
	if held:
		for order in itertools.permutations(held):
			pattern = _HELD_WITH.join(_spokenKey(part) for part in order + (last,))
			if re.search(rf"(?<![a-z0-9]){pattern}(?![a-z0-9+])", text):
				return True
		return False
	spoken = _spokenKey(last)
	# One letter or digit: "a key" and "any key" name none, "the a key" and "the letter a" do.
	single = len(last) == 1
	lead = r"(?:the\s+(?:letter\s+|number\s+)?|letter\s+|number\s+)"
	if re.search(rf"(?<![a-z0-9]){lead if single else ''}{spoken}\s+keys?\b", text):
		return True
	for found in re.finditer(rf"\b{_PRESSING}\s+(?P<rest>[^.;!?]*)", text):
		for piece in _KEY_LIST.split(found.group("rest")):
			piece = _KEY_TAIL.sub("", re.sub(r"^(?:and\s+)?(?:then\s+)?", "", piece.strip()))
			piece = re.sub(rf"^{lead}", "", piece)
			if not single:
				piece = re.sub(r"\s+keys?$", "", re.sub(r"^the\s+", "", piece))
			if re.fullmatch(spoken, piece):
				return True
	return False


# Words of a request that never say what is to be done.
_NOT_A_DEED = frozenset((
	"the", "a", "an", "this", "that", "these", "those", "it", "its", "my", "me", "i", "you", "your", "please", "to", "of",
	"in", "on", "for", "and", "then", "now", "all", "is", "are", "was", "do", "does", "did", "can", "could", "would",
	"will", "want", "need", "like", "with", "from", "what", "which", "one", "here", "there", "again", "has", "have",
	# Verbs that say too little to tie a key to a request: "Control+B makes the text bold" is no key for "make a folder".
	"make", "makes", "move", "moves", "go", "goes", "show", "shows", "get", "gets", "put", "puts", "let", "lets", "turn",
	"turns", "take", "takes", "keep", "keeps", "start", "starts", "use", "uses", "work", "works",
	# Words for pressing say how, not what: "Enter presses the button" ties Enter to no request to press another key.
	"press", "presses", "pressed", "pressing", "hit", "hits", "push", "pushes", "tap", "taps", "key", "keys"))
_NOTE_VERB = re.compile(r"\s+([a-z]{3,}s)\b")


def _deed(word):
	"""A verb as the notes write it ("copies", "undoes", "closes") in its plain form."""
	if len(word) > 4 and word.endswith("ies"):
		return word[:-3] + "y"
	if len(word) > 4 and word.endswith(("oes", "shes", "ches", "sses", "xes")):
		return word[:-2]
	if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
		return word[:-1]
	return word


def _asksFor(word, deed):
	"""Whether a word of the request is the deed in one of its forms: copy, copies, copied, copying for "copy"."""
	plain = _deed(word)
	if plain == deed or word == deed:
		return True
	for ending in ("ing", "ed", "d"):
		if plain.endswith(ending) and len(plain) > len(ending) + 1:
			base = plain[:-len(ending)]
			if base == deed or base + "e" == deed or (len(base) > 2 and base[-1] == base[-2] and base[:-1] == deed) or (
					ending == "ed" and base.endswith("i") and base[:-1] + "y" == deed):
				return True
	return False


def keyInNotes(words, name, notes):
	"""Whether the notes on Windows' own keys say of this very key that it does what the user's words ask: right after
	the key stands a verb ("Control+C copies"), and that verb is a word of the request. notes: the text of
	claw/knowledge/windows-keyboard.md; without it nothing is tied."""
	parts = keyParts(name)
	asked = [word for word in re.findall(r"[a-z]+", str(words or "").lower()) if word not in _NOT_A_DEED and len(word) > 2]
	if not parts or not asked or not notes:
		return False
	written = r"\+".join(re.escape(part) for part in parts)
	for found in re.finditer(rf"(?<![\w+]){written}(?![\w+])", notes, re.IGNORECASE):
		verb = _NOTE_VERB.match(notes, found.end())
		if verb and verb.group(1) not in _NOT_A_DEED and any(_asksFor(word, _deed(verb.group(1))) for word in asked):
			return True
	return False


_NOTE_KEY = re.compile(r"(?<![\w+])((?:Control|Alt|Shift|Windows)(?:\+[A-Za-z0-9]+)+)(?![\w+])")


def keyFor(deed, notes):
	"""The key the notes on Windows' own keys give for a deed ("Control+C copies" for copy), as press_keys takes it
	("control+c"); "" where they give none, or more than one that every keyboard has. Of the keys the notes give for
	it, only those of modifiers and one letter count, since every keyboard has them (Control+Insert also copies, and
	Insert may be missing)."""
	keys = set()
	for found in _NOTE_KEY.finditer(notes or ""):
		verb = _NOTE_VERB.match(notes, found.end())
		if verb and _deed(verb.group(1)) == deed:
			keys.add(found.group(1).lower())
	lettered = sorted(key for key in keys if len(key.rsplit("+", 1)[-1]) == 1 and key.rsplit("+", 1)[-1].isalpha())
	return lettered[0] if len(lettered) == 1 else ""


def unsaidKeys(words, names, notes=""):
	"""The keys a model wrote that the user's own words do not name and the notes on Windows' keys do not tie to what the
	words ask, as they were written. [] where every key is the user's or was checked against the notes."""
	return [name for name in names if not keySaid(words, name) and not keyInNotes(words, name, notes)]


# A key with the NVDA key is a command of NVDA itself. NVDA's own send (keyboardHandler.py, KeyboardInputGesture.send,
# release-2026.3.1) injects the keys while it ignores what it injects itself, so NVDA+T pressed by a program never
# reaches NVDA: the program in front gets the Insert key and a letter. The command is run by its name instead
# (run_command), which a request for what the command does leads to.
NVDA_KEY = ("Nothing was pressed: VisionClaw does not press {key} into a program. A key with the NVDA key is a command "
	"of NVDA itself, and pressed by a program it never reaches NVDA; the program in front would get other keys. Ask for "
	"what the NVDA command does, and VisionClaw runs the command itself.")


def nvdaKey(names):
	"""The first of the keys that holds the NVDA key, as it was written; "" where none does."""
	for name in names or ():
		if "nvda" in keyParts(name):
			return name
	return ""


# Kinds of control that Enter or Space presses.
PRESSED_BY_KEYS = frozenset((
	"BUTTON", "LINK", "SPLITBUTTON", "MENUBUTTON", "TOGGLEBUTTON", "DROPDOWNBUTTON", "MENUITEM"))


def pressedByKeys(facts, names):
	"""The name of the control that has the focus, where the first of the keys is Enter or Space alone and the control is
	one they press; "" otherwise, also where the place could not be read. Only the first key: after another key the
	focus may be elsewhere, which is not known before the keys are pressed."""
	if not names or keyParts(names[0]) not in (["enter"], ["space"], ["numpadenter"]):
		return ""
	if (facts or {}).get("focusRole") not in PRESSED_BY_KEYS:
		return ""
	return _text(facts, "focusName")


# --- The value of a setting (set_setting): the check before the step ---
# The value is a field a model fills in where code could not read it from the step's own words. It is held against the
# user's own words: on or off as the words say it wins over what the model wrote, and "toggle" is the other of what it
# is now; a number counts as said where the words hold that very number or the direction it goes in (faster, lower); a
# choice where the words hold its name. A value the words do not say is the model's choice: it is written only after a
# question that says so, asked whatever the settings say (the add-on, nvdatools.valueChecked). Never refused: "make NVDA
# easier to understand" leaves the value to the model on purpose.
_TOGGLES = re.compile(r"\b(?:toggle[sd]?|flip|invert|the other way)\b", re.I)
_GOES_UP = re.compile(r"\b(?:faster|quicker|louder|higher|more|up|increase|raise|bigger)\b", re.I)
_GOES_DOWN = re.compile(r"\b(?:slower|quieter|softer|lower|less|down|decrease|reduce|smaller)\b", re.I)


def boolSaid(words, current, onOff):
	"""On (True) or off (False) as the user's own words say it, or None where they say neither. onOff: "on", "off" or
	None, what plain code read from the words (shapes.onOffSaid); a word for toggling means the other of what it is."""
	if onOff in ("on", "off"):
		return onOff == "on"
	if _TOGGLES.search(str(words or "")) and isinstance(current, bool):
		return not current
	return None


def numberSaid(words, new, current):
	"""Whether the user's own words say this number: the very number is in them, or they say a direction and the number
	goes that way from what it is now. Words that say both directions, or none, say nothing."""
	text = str(words or "")
	if re.search(rf"(?<![\d.,]){re.escape(str(new))}(?![\d]|[.,]\d)", text):
		return True
	up, down = bool(_GOES_UP.search(text)), bool(_GOES_DOWN.search(text))
	if up == down or not isinstance(current, (int, float)) or isinstance(current, bool):
		return False
	try:
		return float(new) > current if up else float(new) < current
	except (TypeError, ValueError):
		return False


def optionSaid(words, shown):
	"""Whether the user's own words hold the name of the choice, as whole words, whatever the case."""
	name = " ".join(str(shown or "").lower().split())
	return bool(name) and bool(re.search(rf"(?<![a-z0-9]){re.escape(name)}(?![a-z0-9])", " ".join(str(words or "").lower().split())))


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


# --- A name the user's own words give ---

# What a name is given to, as the tool that asks says it: the nouns the user's words may use for it.
SKILL_NOUNS = ("skill",)
ADDON_NOUNS = ("add-on", "add on", "addon", "plugin", "plug-in")
SCRIPT_NOUNS = ("script",)
CONTROL_NOUNS = ("button", "control", "icon", "object", "field", "link", "check box", "checkbox", "item", "picture",
	"image", "graphic", "tab", "slider", "box", "thing", "one")

# The most words a name read by plain code may have; a longer stretch is not a name plain code is sure of.
NAME_WORDS = 6
_NAME_END = re.compile(r"[.;:!?,\n]")
# Where a name written without quotes ends: the words that begin what follows it.
_NAME_TAIL = re.compile(
	r"\s+(?:that|which|who|so|when|whenever|if|because|and|then|but|please|from\s+now|instead|again|now|here|only|"
	r"for\s+me|(?:in|for|on|at)\s+(?:this|that|every|all|the|any|my))\b.*$", re.I)
_QUOTED_NAME = re.compile(r"^[\"'‘“`]\s*([^\"'’”`]{1,60}?)\s*[\"'’”`]")
# What follows a naming word and is no name: the thing itself, or words that only ask for a name.
_NO_NAME = re.compile(
	r"^(?:(?:it|this|that|them)(?:\s+(?:is|was|were|stands)\b.*)?|something|anything|one|out|up|off|back|again|"
	r"(?:a|an|some|any)\b.*|(?:the\s+)?(?:name|label|title)\b.*)$",
	re.I)
_GIVING = r"(?:called|named|titled|labell?ed)"
_BEING = r"(?:(?:is|was|should\s+be|must\s+be|will\s+be|to\s+be)\s+)?"


def _nouns(nouns):
	"""The nouns as one pattern, the longer first, with any space between their words."""
	if not nouns:
		return r"[a-z][a-z-]*"
	return "(?:" + "|".join(r"\s+".join(re.escape(part) for part in noun.split())
		for noun in sorted(nouns, key=len, reverse=True)) + ")"


def _nameAfter(rest, wrote, nouns, sure):
	"""The name at the start of what follows a naming word, or "". In quotes: what the quotes hold. The name a model wrote
	standing right there: that, in the user's own spelling. Else, only where sure: the words up to where the name
	ends, at most NAME_WORDS of them."""
	quoted = _QUOTED_NAME.match(rest)
	if quoted:
		return quoted.group(1).strip()
	raw = _NAME_END.split(rest, 1)[0].strip()
	if not raw:
		return ""
	said = raw.split()
	count = len(str(wrote or "").split())
	if count and len(said) >= count and match.plain(" ".join(said[:count])) == match.plain(wrote) and match.plain(wrote):
		return "" if _NO_NAME.match(" ".join(said[:count])) else " ".join(said[:count])
	if not sure:
		return ""
	name = _NAME_TAIL.sub("", " " + raw).strip()
	if not name or len(name.split()) > NAME_WORDS or _NO_NAME.match(name):
		return ""
	if nouns and re.fullmatch(_nouns(nouns) + "s?", name, re.I):
		return ""
	return name


def nameGiven(words, wrote="", nouns=(), pointed=False):
	"""The name the user's own words give to something, in their own spelling, or "" where they give none. wrote: the
	name a model wrote, which counts where it stands in the words right after a word that gives a name. nouns: what the
	thing is called in the words ("skill"; "button", "control"). pointed: the thing is one the user points at (a
	control), so "call this button Play" and "name it Play" give a name; for a thing that is being made (a skill, an
	add-on, a kept script) "call it" could be about something else, so there it counts only with quotes or with the
	model's name right after it.

	Kept narrow: where plain code is not sure where a name ends, there is none, and the caller treats the name as a
	model's. "Name this button" and "give it a name" give none."""
	text = " ".join(str(words or "").split())
	if not text:
		return ""
	noun = _nouns(nouns)
	thing = rf"(?:(?:the|this|that|my)\s+(?:[a-z-]+\s+){{0,2}}?{noun}|it|this|that|them)"
	strong = [
		rf"\b{noun}s?\s+(?:(?:that|which)\s+)?{_BEING}{_GIVING}\s+",
		rf"\b(?:under|with|by)\s+the\s+(?:name|label|title)\s+(?:of\s+)?",
		rf"\bgive\s+{thing}\s+the\s+(?:name|label|title)\s+(?:of\s+)?",
	]
	weak = [r"\b(?:keep|save|store|rename|label|name|call)\b[^.;!?]*?\b(?:as|to)\s+"]
	naming = rf"\b(?:call|name|label|title|rename)\s+{thing}\s+(?:as\s+|to\s+)?"
	being = rf"\b(?:it|this|that)\s+(?:is|should\s+be|must\s+be|will\s+be|to\s+be)\s+{_GIVING}\s+"
	(strong if pointed else weak).extend((naming, being))
	for patterns, sure in ((strong, True), (weak, False)):
		for pattern in patterns:
			for found in re.finditer(pattern, text, re.I):
				name = _nameAfter(text[found.end():], wrote, nouns, sure)
				if name:
					return name
	return ""


def ownWording(words, wrote):
	"""Whether a short text a model wrote is made of the user's own words: every telling word of it is in them, the
	endings of words aside. Empty text, or text with no telling word, is not."""
	said = {match.plain(word) for word in re.findall(r"[A-Za-z0-9']+", str(words or ""))}
	stems = {word[:-1] if word.endswith("s") and len(word) > 3 else word for word in said}
	telling = [match.plain(word) for word in re.findall(r"[A-Za-z0-9']+", str(wrote or "")) if len(word) > 2]
	if not telling:
		return False
	return all(word in said or (word[:-1] if word.endswith("s") and len(word) > 3 else word) in stems for word in telling)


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
