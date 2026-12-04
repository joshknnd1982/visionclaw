# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - setting a named control of the program in front: "turn on my NVIDIA GPU for this program", "turn
# the equalizer down", "turn the volume up a bit", "set the brightness to 70 percent". Which control is meant and
# what is to be done with it are read from the user's own words by plain code; the control is then looked for by
# its name in what NVDA knows of the window, on the other pages of a dialog, and in the window's picture
# (controltools.py). A model writes nothing here. No NVDA dependencies.

import re

from . import computer

ON, OFF, UP, DOWN, SET, CHOOSE = "on", "off", "up", "down", "set", "choose"
# How many steps "up" or "down" is, by the words that say how much.
STEPS, FEW, MANY, TO_END = 2, 1, 5, 99
_PLACE_LEAD = re.compile(
	r"^\s*(?:in|on|inside|within|at|under|from) (?:this|the|that|my|its) [\w' -]{1,50}?,\s*", re.IGNORECASE)
_OFF = re.compile(
	r"\b(turn|switch|toggle)\b.{0,70}\boff\b|\b(disable|uncheck|untick|deselect|deactivate|clear the check)\w*\b", re.IGNORECASE)
_ON = re.compile(
	r"\b(turn|switch|toggle)\b.{0,70}\bon\b(?! (my|the|this|your) )|\b(turn|switch) on\b|\b(enable|tick|activate)\w*\b"
	r"|\bcheck (the |my )?(box|check ?box|option)\b|\bcheck\b.{0,40}\b(box|check ?box)\b", re.IGNORECASE)
_UP = re.compile(r"\b(up|higher|louder|brighter|faster|more|increase|raise|boost)\b", re.IGNORECASE)
_DOWN = re.compile(r"\b(down|lower|quieter|dimmer|darker|slower|less|decrease|reduce|drop)\b", re.IGNORECASE)
_TO = re.compile(r"\b(?:to|at)\s+(\d{1,4})\s*(percent|%)?", re.IGNORECASE)
_FEW = re.compile(r"\b(a bit|a little|a little bit|slightly|a touch|a tad|a notch|one step|a step)\b", re.IGNORECASE)
_MANY = re.compile(r"\b(a lot|much|way|far|lots|a great deal|several steps)\b", re.IGNORECASE)
_END = re.compile(r"\b(all the way|fully|completely|as far as it goes|maximum|minimum|to the (top|bottom|max|min|end))\b", re.IGNORECASE)
# Words that say what to do or where, and are no part of a control's name.
_NOT_NAME = frozenset((
	"turn", "switch", "toggle", "set", "adjust", "change", "make", "put", "move", "slide", "bring", "push", "pull", "drag",
	"on", "off", "up", "down", "higher", "lower", "louder", "quieter", "brighter", "dimmer", "darker", "faster", "slower",
	"more", "less", "increase", "decrease", "raise", "reduce", "boost", "drop", "enable", "disable", "check", "uncheck", "tick",
	"untick", "activate", "deactivate", "select", "deselect", "the", "my", "a", "an", "it", "its", "this", "that", "for", "in",
	"of", "to", "at", "and", "then", "please", "bit", "little", "slightly", "lot", "much", "way", "far", "all", "fully",
	"completely", "percent", "option", "setting", "settings", "checkbox", "box", "slider", "control", "value", "level",
	"program", "app", "application", "game", "window", "dialog", "here", "by", "with", "so", "that", "is", "be", "should",
	"multipage", "multi", "page", "inaccessible", "first", "now", "just", "also", "can", "you", "could", "would", "want", "i",
	"me", "use", "using", "maximum", "minimum", "top", "bottom", "end", "goes", "as", "notch", "step", "steps", "touch", "tad",
	# The kind of control, and that it is only drawn, are no part of what it is called.
	"knob", "dial", "fader", "rotary", "graphical", "drawn", "visual"))
# Words that say the program in front is meant, not NVDA or Windows.
_IN_APP = re.compile(
	r"\b(in|for|of|on|inside) (this|the current|that) (app|application|program|game|window|dialog|page|panel|tab|settings|"
	r"multi-?page dialog|[\w-]+ dialog)\b|\bthis (app|program|game)'?s\b|\b(in|inside) here\b|\bin (its|the) settings\b", re.IGNORECASE)
# Words in a control's own label that say nothing about which control it is.
_PLAIN_LABEL = frozenset((
	"enable", "enabled", "use", "allow", "show", "turn", "on", "off", "the", "a", "an", "of", "for", "to", "and", "in", "with",
	"my", "your", "this", "when", "is", "are", "be", "option", "setting", "mode"))
CHECKED_STATES = ("CHECKED", "PRESSED", "ON")
CHECKABLE = ("CHECKBOX", "TOGGLEBUTTON", "SWITCH", "RADIOBUTTON", "CHECKMENUITEM", "RADIOMENUITEM")
TURNED = ("SLIDER", "SPINBUTTON", "SCROLLBAR", "DIAL")
PAGES = ("TAB",)
# What only shows text or holds other controls is no control to set: a line of text above a group, a heading, a group, a
# pane or the window itself. Found inside NVDA on 2026-12-04 on ReLoq C's settings page: "turn the equalizer down" took the
# line of text "Equalizer" above the check box "Enable equalizer" and the combo box "Equalizer preset", which could take
# neither the focus nor a value. The names are NVDA 2026.3.1's (tests/nvda_objects.json).
NOT_SET = ("STATICTEXT", "LABEL", "HEADING", "HEADING1", "HEADING2", "HEADING3", "HEADING4", "HEADING5", "HEADING6",
	"GROUPING", "PARAGRAPH", "SECTION", "TEXTFRAME", "SEPARATOR", "TITLEBAR", "STATUSBAR", "WINDOW", "DIALOG", "FRAME",
	"INTERNALFRAME", "PANE", "PANEL", "LAYEREDPANE", "ROOTPANE", "SCROLLPANE", "SPLITPANE", "GLASSPANE", "OPTIONPANE",
	"DESKTOPPANE", "DIRECTORYPANE")
MAX_PAGES = 12
# A dialog whose pages are the items of a list or a tree of categories at its side, as NVDA's own settings have, may
# have more pages than one with tabs; every one is looked at, up to this many.
MAX_CATEGORIES = 40
# A choice by the option's own name is made in a combo box: "set the output device to headphones", "choose HDMI in
# the output device list". The arrow keys go through its choices one at a time, and what it shows is read after
# every press (seekOption), up to this many choices each way.
CHOSEN = ("COMBOBOX",)
MAX_OPTIONS = 60
_CHOOSE_IN = re.compile(
	r"^(?:please\s+)?(?:choose|select|pick(?!\s+up\b))\s+(?P<option>.+?)\s+(?:in|from|on|for)\s+(?:the|my|this|that)\s+"
	r"(?P<name>.+?)$", re.IGNORECASE)
_SET_TO = re.compile(
	r"^(?:please\s+)?(?:set|change|switch)\s+(?!to\b)(?:(?:the|my|this|its)\s+)?(?P<name>.+?)\s+to\s+(?P<option>.+?)$",
	re.IGNORECASE)
_PLACE_TAIL = re.compile(
	r"\s+(?:for|in|of|on|inside) (?:this|the current|that|my) (?:app|application|program|game|window|dialog|page|panel|tab)\b"
	r".*$", re.IGNORECASE)
# The words that say a combo box or a list is meant, and are no part of its name.
_LIST_WORDS = frozenset(("combo", "combobox", "list", "listbox", "dropdown", "drop", "down", "menu", "picker", "selector",
	"choices", "choice"))
# A choice by name is no choice in a combo box where it is the whole of something, or where the thing is a place.
_NO_OPTION = frozenset(("all", "everything", "it", "that", "this", "text", "them"))
_NOT_A_LIST = frozenset(("folder", "file", "files", "document", "documents", "page", "website", "site", "desktop", "drive"))
_ON_WORDS, _OFF_WORDS = frozenset(("on", "enabled", "checked")), frozenset(("off", "disabled", "unchecked"))


def _words(text):
	return re.findall(r"[a-z0-9]+", str(text or "").lower())


def inApp(part):
	"""Whether the user's own words say that something of the program in front is meant."""
	return bool(_IN_APP.search(computer.own(part)))


def wish(part):
	"""What the user's own words ask of a named control, or None when they name none or say nothing to do:
	{"what": ON, OFF, UP, DOWN or SET; "name": the words that name the control; "names": the separate controls
	those words may stand for where they join several with "and" ("UI narration and subtitles"), else the one
	name; "steps": how many steps up or down (TO_END for all the way); "value": the number for SET; "percent":
	whether the number is a share}."""
	text = _PLACE_LEAD.sub("", computer.own(part))
	low = text.lower()
	if re.search(r"\bhow (do|can|would|should|could) (i|we|you|one)\b|\bhow to\b", low):
		return None
	number = _TO.search(low)
	if not number:
		chosen = choiceOf(text)
		if chosen is not None:
			return chosen
	off, on = bool(_OFF.search(low)), bool(_ON.search(low))
	up, down = bool(_UP.search(low)), bool(_DOWN.search(low))
	if number:
		what = SET
	elif off != on:
		what = OFF if off else ON
	elif up != down:
		what = UP if up else DOWN
	else:
		return None
	steps = TO_END if _END.search(low) else FEW if _FEW.search(low) else MANY if _MANY.search(low) else STEPS
	rest = _TO.sub(" ", low)
	rest = re.sub(r"\b(for|in|of|on|inside) (this|the current|that|my) (app|application|program|game|window|dialog|page|panel|tab)\b", " ", rest)
	rest = re.sub(r"\bon (my|the|this) (keyboard|computer|pc|laptop|screen)\b", " ", rest)
	name = " ".join(word for word in _words(rest) if word not in _NOT_NAME)
	if not name:
		return None
	# The whole name is tried first by the tool: a control may really be called "Narration and subtitles".
	names = [" ".join(word for word in _words(chunk) if word not in _NOT_NAME) for chunk in re.split(r"\s+(?:and|plus)\s+|\s*[,&]\s*", rest)]
	names = [one for one in names if one]
	return {"what": what, "name": name, "names": names if len(names) > 1 else [name], "steps": steps,
		"value": int(number.group(1)) if number else None, "percent": bool(number and number.group(2)), "option": None}


def choiceOf(text):
	"""A choice by an option's own name, read from the user's words with the place already left out: "set the
	output device to Headphones", "choose HDMI output in the output device list". The wish as wish() gives it, with
	"option" in the user's own spelling; ON or OFF where the option is only on or off; None where the words make no
	such choice."""
	text = _PLACE_TAIL.sub("", " ".join(str(text or "").split())).strip(" .!?")
	found = _CHOOSE_IN.match(text) or _SET_TO.match(text)
	if found is None:
		return None
	option = found.group("option").strip(" .,!?\"'")
	optionWords = _words(option)
	nameWords = _words(found.group("name"))
	if not optionWords or set(optionWords) <= _NO_OPTION or set(nameWords) & _NOT_A_LIST:
		return None
	name = " ".join(word for word in nameWords if word not in _NOT_NAME and word not in _LIST_WORDS)
	if not name:
		return None
	what = ON if set(optionWords) <= _ON_WORDS else OFF if set(optionWords) <= _OFF_WORDS else CHOOSE
	return {"what": what, "name": name, "names": [name], "steps": STEPS, "value": None, "percent": False,
		"option": option if what == CHOOSE else None}


def optionFits(option, shown):
	"""Whether what a combo box shows is the option the user named: the same words, or every word the user said."""
	wanted, words = _words(option), _words(shown)
	return bool(wanted) and (words == wanted or set(wanted) <= set(words))


# How many presses in a row must change nothing before a combo box's list is taken to be at its end.
SAME_TO_END = 2


def seekOption(option, read, press, check=None, most=MAX_OPTIONS):
	"""Go through a combo box's choices with the arrow keys until it shows the option, reading it after every press,
	the way a person who hears each choice does. read(): what it shows now. press(direction): one press, 1 down and -1
	up. check(): raises when the request is stopped. Down first; at the end of the list, up; where the option never
	came up, down again until it shows what it showed before. Returns {"found", "before", "after", "presses", "seen":
	how many different choices were shown, "back": whether it shows what it showed before}."""
	before = read()
	seen = {before}
	outcome = {"found": False, "before": before, "after": before, "presses": 0, "seen": 1, "back": True}
	if optionFits(option, before):
		return dict(outcome, found=True)
	last = before
	for direction in (1, -1):
		same = 0
		for _press in range(most):
			if check is not None:
				check()
			press(direction)
			outcome["presses"] += 1
			now = read()
			seen.add(now)
			if optionFits(option, now):
				return dict(outcome, found=True, after=now, seen=len(seen), back=now == before)
			# The end of the list only where SAME_TO_END presses in a row changed nothing: a box may show the first press
			# late (found inside NVDA on 2026-12-01 in Notepad's Save as, where the walk turned up at once and never saw
			# the choice below).
			if now == last:
				same += 1
				if same >= SAME_TO_END:
					break
				continue
			same = 0
			last = now
	# The option is not among the choices: back to what it showed before, down from the top.
	same = 0
	for _press in range(2 * most):
		if last == before:
			break
		if check is not None:
			check()
		press(1)
		outcome["presses"] += 1
		now = read()
		if now == last:
			same += 1
			if same >= SAME_TO_END:
				break
			continue
		same = 0
		last = now
	return dict(outcome, after=last, seen=len(seen), back=last == before)


def chosenText(label, option, outcome):
	"""What the user is told after a choice in a combo box, from seekOption's outcome. Said as it is."""
	before, after = outcome["before"], outcome["after"]
	if outcome["found"]:
		if outcome["presses"] == 0:
			return f"{label} already shows {after}. Nothing was changed."
		return f"{label} was {before} and now shows {after}."
	said = (f"No choice called \"{option}\" came up in {label} after going through its "
		f"{computer.many(outcome['seen'], 'choice')}.")
	if outcome["back"]:
		return f"{said} It was put back to {before}, so nothing was changed."
	return f"{said} It could not be put back as it was: it was {before} and shows {after} now."


def pick(name, labels, prefer=()):
	"""Which of a window's controls a name means: the indexes of the best, several when they fit equally.
	labels: each control's own name. prefer: indexes of the kinds the wish is for (a check box for on and off, a
	slider for up and down); among equals they win. A control fits when the user's words are its name, when
	every word the user said is in its name, or when most of what its name tells is in the user's words. Among equals of
	the same kind, a name that is the user's words exactly wins over one that has a plain word besides: found inside NVDA
	on 2026-12-03, "turn the equalizer down" found "Equalizer" and "Enable equalizer" on a synthesizer's page and asked
	which one; "turn on the equalizer" still takes the check box "Enable equalizer", whose kind the wish is for."""
	wanted = _words(name)
	if not wanted:
		return []
	asked = set(wanted)
	scored = []
	for index, label in enumerate(labels):
		words = _words(label)
		if not words:
			continue
		telling = [word for word in words if word not in _PLAIN_LABEL] or words
		shared = asked & set(words)
		if not shared:
			continue
		if words == wanted or telling == wanted:
			score = 4
		elif asked <= set(words):
			score = 3
		elif len(shared & set(telling)) / len(set(telling)) >= 0.6 and len(shared) / len(asked) >= 0.5:
			score = 2
		else:
			continue
		scored.append((-score, 0 if index in prefer else 1, 0 if words == wanted else 1, len(words), index))
	if not scored:
		return []
	scored.sort()
	best = scored[0][:3]
	return [index for score, preferred, exact, _length, index in scored if (score, preferred, exact) == best]


def checked(states):
	"""Whether a control that is on or off is on, from the states NVDA gives; None where they do not say."""
	states = set(states or ())
	if "HALFCHECKED" in states:
		return None
	return bool(states & set(CHECKED_STATES))


def onOff(value):
	return "on" if value else "off"


def stepsText(steps):
	return "all the way" if steps >= TO_END else computer.many(steps, "step")
