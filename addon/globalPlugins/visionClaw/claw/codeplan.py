# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - an add-on written piece by piece: a big request broken into bite-size pieces a model of 1 to 9
# billion parameters can do well.
# The owner said on 2026-11-19: "for coding with visionclaw, build an orchestrator in python that takes a big prompt
# and breaks it down into bite-size pieces a small 1b to 9b model can understand", and that the plan and the pieces
# are fed to the model from temporary Markdown files that are deleted when the job is done.
# How it is done:
#   1. Plain code reads the request into pieces, the way a text adventure reads a command: each piece is one key
#      command or one thing that happens by itself, with what it does in the user's own words. "Say the time with
#      NVDA+alt+T, beep when a link gets the focus, and only in Firefox" is two pieces and one program. The keys, the
#      events, the kinds of control and the program are read by plain code (KEY_WORDS, EVENTS, ROLE_WORDS,
#      APP_NAMES); a model never decides them.
#   2. Plain code writes everything around each piece: the imports, the class, the key or the event, the check for
#      the program and the kind of control, the try and the nextHandler() of an event. A piece whose work is a beep
#      or a fixed sentence is written by plain code too.
#   3. The model writes only the few lines inside one method, fed from that piece's section of the work sheet
#      (claw/worksheet.py) and nothing else: what the piece does, when it runs, the method with the place for its
#      lines, and the notes that fit this piece's own words (bite-size retrieval). The other pieces are never shown.
#   4. Each piece is checked on its own (microaddons.check), corrected on its own, and reviewed on its own by the
#      other model, or by the same model reading it again. The checks decide; the review only advises.
#   5. Plain code puts the pieces together and checks the whole file once more.
# Where plain code cannot read a request into pieces for certain (a time it cannot read, a key command whose key is
# taken twice, a clause that says nothing to do), or a piece cannot be written, the add-on is written as one piece by
# microaddons.write, as before, and the user is told. A fault inside a generated add-on is corrected the same way:
# only the method where it happened is sent to the model (fixMethod).
# Frames besides a key and an event, each written by plain code from what was read in NVDA's own source (release
# 2026.3.1, nvda-source/; what was read is said where each is written): a timer (wx.PyTimer, started in the plugin's
# __init__ and stopped in its terminate, as NVDA's own brltty driver does); something done once when NVDA has started
# (core.postNvdaStartup); an item of NVDA's Tools menu (appended and bound as NVDA's Remote Access menu does, taken away
# in terminate); a category of NVDA's settings with check boxes and text fields (a SettingsPanel listed in
# NVDASettingsDialog.categoryClasses, its values in config.conf), written whole by plain code: a check box turns the
# pieces its words name on and off, and the model writing a piece is told the name of a field its words name; a class
# of NVDA's controls (an overlay class, chosen in chooseNVDAObjectOverlayClasses as NVDAObjects/__init__.py calls it),
# whose key commands and events are pieces about the control itself.
# No NVDA dependencies.

import ast
import builtins
import copy
import re
import textwrap

from . import debuglog, fixes, host, microaddons, prompts, understand
from . import reading as readingModule
from .llm import LLMError, clip, uncut
from .tools import ToolError

KEY, EVENT, TIMER, START, MENU, SETTING = "key", "event", "timer", "start", "menu", "setting"
# A check box and a text field of a settings panel.
CHECK, FIELD = "check box", "field"
# The configuration section of a generated add-on's settings begins with this, so that it is never one of NVDA's own.
SECTION_PREFIX = "vcAddon_"
# The events NVDA's own control has a method for, which an overlay class's event calls with super(), and what each takes
# after self (NVDAObjects/__init__.py of NVDA 2026.3.1). Only these are framed in a class.
OBJECT_EVENTS = {"gainFocus": "", "loseFocus": "", "focusEntered": "", "nameChange": "", "valueChange": "",
	"stateChange": "", "descriptionChange": "", "typedCharacter": "ch", "caret": "", "foreground": "",
	"liveRegionChange": "", "selection": ""}
# What an item of the Tools menu does is put off this long, in milliseconds, after it is chosen: when NVDA's menu
# closes, the window the user was in comes back to the front, and NVDA's event_foreground cancels speech
# (NVDAObjects/__init__.py of NVDA 2026.3.1); put off, what the item says is not cut off, and the focus is back in the
# user's program. A first number, not measured inside NVDA.
MENU_DELAY_MS = 500
# The shortest and the longest wait of a timer, in milliseconds. wx's timer takes a whole number of milliseconds that
# must fit in 31 bits (about 24.8 days); less than a second would keep NVDA busy.
MIN_TIMER_MS = 1000
MAX_TIMER_MS = 24 * 24 * 3600 * 1000
# A timer for a time of day looks at this computer's clock this often, in milliseconds: three looks a minute, so that
# the minute asked for is never missed, and the day is kept so that it acts once.
CLOCK_MS = 20000
# More pieces than this is no small add-on.
MAX_PIECES = 8
# The lines of one piece. More means the model has lost its way.
MAX_BODY_LINES = 20
# What a piece's notes may take up in its question.
NOTES_CHARS = 900
# The modules a piece may use besides NVDA's own (microaddons.check refuses the dangerous ones).
_STANDARD = ("time", "datetime", "re", "math", "json", "collections", "random", "string")
_NVDA_MODULES = microaddons._MODULES

PIECE_SYSTEM = (
	"You write the lines inside one method of a small NVDA add-on, in Python. VisionClaw has already written the "
	"method itself, the key or event it runs on, the check for the program, the imports and the end of the method. "
	"Answer with only the lines that go inside, in a ```python block, and nothing else.\n"
	"Rules:\n"
	"- Do exactly what this piece asks and nothing more.\n"
	"- Keep it short: 1 to 8 lines.\n"
	"- Speak with ui.message(\"text\"). Beep with tones.beep(frequency, milliseconds).\n"
	"- In an event, obj is the control the event is about. In a key command, get the focused control with "
	"api.getFocusObject().\n"
	"- Compare the kind of a control with controlTypes.Role, never with a text.\n"
	"- Do not write def, class, @script, import, nextHandler() or a check of the program: VisionClaw writes those.\n"
	"- Use only NVDA's modules and these: re, time, datetime, json, math, collections.\n"
	"- Never use subprocess, the internet, eval, exec, open, or anything that deletes or writes files."
)
_REVIEW_SCHEMA = microaddons._REVIEW_SCHEMA
_REVIEW_SYSTEM = (
	"You review one piece of a small NVDA screen reader add-on. Compare the code with what this piece must do. "
	"VisionClaw wrote the method around the lines, the key or event, and the check for the program; judge only "
	"whether the lines do what the piece asks. Say ok=true if they would. Say ok=false only for a real fault: they "
	"do something else, miss a part, or would raise an error. Name the fault in one sentence."
)
_METHOD_SYSTEM = (
	"You correct one method of a small NVDA add-on in Python. Answer with the whole corrected method, its def line "
	"and its decorator included, in a ```python block, and nothing else. Change only what the problem needs."
)
# What makes a piece of the other frames run, and what its lines are given, for the instructions below. PIECE_SYSTEM
# stays as it was measured for a key command and an event; the other frames get the same rules with their own words.
_RUNS = {TIMER: "the timer that runs it", START: "what runs it once each time NVDA has started",
	MENU: "the item in NVDA's Tools menu that runs it", ("class", KEY): "the class of the control and the key it runs on",
	("class", EVENT): "the class of the control and the event it runs on"}
_GIVEN = {
	TIMER: "No control comes with this method: get the focused control with api.getFocusObject() when one is needed.",
	START: "No control comes with this method: NVDA has just started; get the focused control with api.getFocusObject() "
		"when one is needed.",
	MENU: "No control comes with this method: it runs after NVDA's menu has closed, so the focus is back where the user "
		"was; get the focused control with api.getFocusObject() when one is needed.",
}


def _given(piece):
	"""What the lines of a piece are given, in a sentence for the model."""
	if not piece.overlay:
		return _EVENT_OBJ.get(piece.event, "") if piece.kind == EVENT else _GIVEN.get(piece.kind, "")
	role, program = piece.overlay
	kind = ROLE_SAID.get(role, role.lower()) + (f" in the program {program}" if program else "")
	if piece.kind == KEY:
		return f"self is the control this method belongs to: a {kind} that has the focus."
	return f"self is the control this method belongs to: a {kind}, and the event is about it." + (
		" ch is the character that was typed." if piece.event == "typedCharacter" else "")


def _system(piece):
	"""The instructions for the model that writes the lines of one piece."""
	if piece.kind in (KEY, EVENT) and not piece.overlay:
		return PIECE_SYSTEM
	runs = _RUNS[("class", piece.kind) if piece.overlay else piece.kind]
	return (
		"You write the lines inside one method of a small NVDA add-on, in Python. VisionClaw has already written the "
		f"method itself, {runs}, the check for the program, the imports and the end of the method. "
		"Answer with only the lines that go inside, in a ```python block, and nothing else.\n"
		"Rules:\n"
		"- Do exactly what this piece asks and nothing more.\n"
		"- Keep it short: 1 to 8 lines.\n"
		"- Speak with ui.message(\"text\"). Beep with tones.beep(frequency, milliseconds).\n"
		f"- {_given(piece)}\n"
		"- Never wait and never loop: VisionClaw runs these lines at the right time.\n"
		"- Compare the kind of a control with controlTypes.Role, never with a text.\n"
		"- Do not write def, class, @script, import or a check of the program: VisionClaw writes those.\n"
		"- Use only NVDA's modules and these: re, time, datetime, json, math, collections.\n"
		"- Never use subprocess, the internet, eval, exec, open, or anything that deletes or writes files."
	)


class Fallback(Exception):
	"""The add-on cannot be written piece by piece; it is written as one piece. The message says why."""


class Piece:
	"""One key command or one thing that happens by itself, and what it does."""

	def __init__(self, kind, said, action, gesture="", event="", role="", program="", state=None, schedule=None, label=""):
		self.kind = kind
		# For an item of the Tools menu, its label, and the menu the user named ("tools" or "nvda"). For a control of a
		# settings panel, its label.
		self.label = label
		self.menu = ""
		# For a control of a settings panel: CHECK or FIELD, its value at first, its key in the configuration section,
		# and the panel's title, with the title the user's words gave.
		self.control, self.default, self.key, self.title, self.titleSaid = "", None, "", "", ""
		# The configuration section of the add-on's settings, where it has settings.
		self.section = ""
		# A check box that turns this piece on and off: its key in the section. The fields whose words this piece's
		# words name: (label, key).
		self.gate = ""
		self.fields = []
		# For a key command or an event of a class of NVDA's controls (an overlay class): (role, program) of the controls
		# the class is for. The class decides the kind and the program, so the piece itself names neither.
		self.overlay = None
		# For a piece of an app module: the program the app module was asked for. It is made as a global plugin whose
		# pieces act only in that program.
		self.appModule = ""
		# For a timer, when it acts: {"every": ms}, {"after": ms} or {"at": (hour, minute)}.
		self.schedule = schedule
		# For a change of state, the state it must now have or not have: ("CHECKED", True) for "gets checked".
		self.state = state
		# The user's own words for this piece.
		self.said = said
		# What it does, in the user's words, without the words that say when.
		self.action = action
		self.gesture = gesture
		self.event = event
		self.role = role
		self.program = program
		self.chosenKey = False
		self.name = ""
		self.body = ""
		self.imports = set()
		self.plain = False
		self.doubt = ""

	def when(self):
		"""When the piece runs, in plain words."""
		if self.kind == KEY:
			text = f"when the user presses {self.gesture.replace('kb:', '')}"
		elif self.kind == TIMER:
			text = scheduleWords(self.schedule)
		elif self.kind == START:
			text = "once, each time NVDA has started"
		elif self.kind == MENU:
			text = (f"when the user chooses the item \"{self.label}\"" if self.label else "when the user chooses its item") + (
				" in NVDA's Tools menu")
		elif self.kind == SETTING:
			text = f"in NVDA's settings, the {self.control} \"{self.label}\" of the category \"{self.title}\""
		else:
			text = _EVENT_WORDS.get(self.event, f"on NVDA's event {self.event}")
			if self.role:
				text += f", only for a {ROLE_SAID.get(self.role, self.role.lower())}"
			if self.state:
				text += f", only when it is {'now' if self.state[1] else 'no longer'} {STATE_SAID.get(self.state[0], self.state[0].lower())}"
		if self.program:
			text += f", only in the program {self.program}"
		if self.overlay:
			role, program = self.overlay
			text += f", on a {ROLE_SAID.get(role, role.lower())}" + (f" in the program {program}" if program else "") + (
				", only while it has the focus" if self.kind == KEY else "")
		return text

	def __repr__(self):
		return f"Piece({self.kind}, {self.gesture or self.event}, {self.role or '-'}, {self.program or '-'}: {self.action!r})"


# --- Reading a request into pieces ---

# Where a key is said: "NVDA+shift+H", "nvda shift h", "control plus alt plus t", "alt f5".
_MODIFIER = r"(?:nvda|control|ctrl|alt|shift|windows)"
_KEYNAME = (r"(?:f(?:1[0-2]|[1-9])|enter|escape|esc|tab|space|backspace|delete|home|end|page ?up|page ?down|"
	r"up ?arrow|down ?arrow|left ?arrow|right ?arrow|numpad ?[0-9]|[a-z0-9])")
_SEP = r"\s*(?:\+|\bplus\b|-|\s)\s*"
_GESTURE = re.compile(rf"\b{_MODIFIER}(?:{_SEP}{_MODIFIER}){{0,3}}{_SEP}{_KEYNAME}\b", re.IGNORECASE)
# Words around a key that only say that it is a key: they are not what the piece does.
_KEY_AROUND = re.compile(
	r"(?:\b(?:when(?:ever)?|if|each time|every time|once)\s+(?:i|you|the user)\s+(?:press|hit|use|type)(?:es)?\s+"
	r"|\b(?:by )?pressing\s+|\bon pressing\s+|\b(?:press|hit)\s+|\b(?:with|using|via|on|bound to|under|assigned to)\s+"
	r"(?:the )?(?:(?:hot ?)?keys?|shortcut|gesture|combination)?\s*|\b(?:the )?(?:hot ?)?keys?\s+|\bshortcut\s+)$",
	re.IGNORECASE)
_KEY_AFTER = re.compile(r"^\s*(?:is pressed|gets pressed|key|keys|hotkey|shortcut)\b", re.IGNORECASE)
# A key command whose key is not named: plain code chooses one that is free (fixes.freeKeys).
_WANTS_KEY = re.compile(r"\b(?:a|an|its own|one|some) (?:key|hot ?key|shortcut|keyboard shortcut|key command)\b"
	r"|\bwhen i press (?:a|its) key\b", re.IGNORECASE)
_WHEN = re.compile(r"\b(?:when(?:ever)?|every time|each time|as soon as|once|if|after|on)\b", re.IGNORECASE)
# What happens by itself, by NVDA's event, in the order they are tried: the narrowest first.
# (event, the words that say it)
EVENTS = (
	("typedCharacter", r"\b(?:type|press|enter|hit)(?:s)? (?:a |any |each |every )?(?:character|letter|key|char)\b"
		r"|\b(?:each|every|any) (?:character|letter|key|char)s? (?:i|you|the user) (?:types?|press(?:es)?)\b|\bas (?:i|you) type\b"),
	("gainFocus", r"\b(?:gets?|gains?|receives?|takes?|has|get) (?:the )?focus\b|\bfocus (?:moves|goes|lands|is moved) (?:to|on|onto)\b"
		r"|\b(?:i|you|the user) (?:move|moves|tab|tabs|arrow|arrows|land|lands|get|gets|go|goes|come|comes) (?:to|on|onto|into)\b"
		r"|\b(?:is|becomes?) focused\b|\b(?:land|lands|arrive|arrives) on\b|\bon focus\b"),
	("foreground", r"\b(?:window|dialog|dialogue|program|app|application) (?:opens|appears|comes (?:up|to the front|to the foreground)"
		r"|pops up|is opened|comes forward)\b|\b(?:i |you )?(?:switch|switches|change|changes) (?:to )?(?:another|a different|a new|the)? ?"
		r"(?:program|window|app|application)s?\b"),
	("nameChange", r"\b(?:name|title|label) (?:of [\w ]{1,30} )?changes?\b|\bchanges? (?:its|the) (?:name|title|label)\b"),
	("valueChange", r"\b(?:value|progress|percentage|percent|level|slider|progress bar|number) (?:of [\w ]{1,30} )?"
		r"(?:changes?|moves?|goes (?:up|down)|updates?|rises|falls|drops)\b"),
	("stateChange", r"\b(?:gets?|becomes?|is|are) (?:checked|unchecked|pressed|selected|unselected|expanded|collapsed|disabled|enabled|busy)\b"
		r"|\bstate (?:of [\w ]{1,30} )?changes?\b"),
	("caret", r"\b(?:cursor|caret|insertion point) moves?\b"),
	("alert", r"\balerts? (?:appears?|shows? up|pops? up|comes? up|is shown)\b|\bthere is an alert\b|\ban alert\b"),
	("liveRegionChange", r"\blive region\b|\b(?:part|section) of (?:the )?(?:page|window) (?:updates?|changes?)\b"),
	("UIA_notification", r"\bnotifications? (?:appears?|comes?|arrives?|is sent|pops? up)\b|\b(?:sends?|gets?|receives?) a notification\b"),
	("show", r"\b(?:appears?|shows? up|pops? up|becomes? visible|is shown)\b"),
)
_EVENTS = tuple((name, re.compile(words, re.IGNORECASE)) for name, words in EVENTS)
# What the event's object is, for the model.
_EVENT_OBJ = {
	"typedCharacter": "obj is the control that was typed in, and ch is the character that was typed.",
	"gainFocus": "obj is the control that got the focus.",
	"foreground": "obj is the window that came to the front.",
	"nameChange": "obj is the control whose name changed.",
	"valueChange": "obj is the control whose value changed.",
	"stateChange": "obj is the control whose state changed.",
	"caret": "obj is the text control in which the cursor moved.",
	"alert": "obj is the alert.",
	"liveRegionChange": "obj is the part that changed.",
	"UIA_notification": "obj is the control that sent it, and displayString is what the notification says.",
	"show": "obj is what appeared.",
}
_EVENT_WORDS = dict(microaddons._EVENT_WORDS, UIA_notification="when a program sends a notification")
# What an event's method takes after (self, obj, nextHandler).
_EVENT_ARGS = {"typedCharacter": ", ch=None", "UIA_notification": ", displayString=None, **kwargs"}
# A change of state as people say it, and NVDA's state with whether the control has it now (controlTypes.State).
STATES = (
	("unchecked", ("CHECKED", False)), ("checked", ("CHECKED", True)), ("ticked", ("CHECKED", True)),
	("unticked", ("CHECKED", False)), ("unpressed", ("PRESSED", False)), ("pressed", ("PRESSED", True)),
	("unselected", ("SELECTED", False)), ("deselected", ("SELECTED", False)), ("selected", ("SELECTED", True)),
	("expanded", ("EXPANDED", True)), ("opened", ("EXPANDED", True)), ("collapsed", ("COLLAPSED", True)),
	("disabled", ("UNAVAILABLE", True)), ("greyed out", ("UNAVAILABLE", True)), ("grayed out", ("UNAVAILABLE", True)),
	("enabled", ("UNAVAILABLE", False)), ("busy", ("BUSY", True)),
)
STATE_SAID = {"CHECKED": "checked", "PRESSED": "pressed", "SELECTED": "selected", "EXPANDED": "expanded",
	"COLLAPSED": "collapsed", "UNAVAILABLE": "unavailable", "BUSY": "busy"}
_STATE = re.compile(r"\b(?:gets?|becomes?|is|are|was|were|goes)\s+(" + "|".join(re.escape(w) for w, _s in STATES) + r")\b",
	re.IGNORECASE)
# Kinds of control as people say them, and NVDA's names for them (controlTypes.Role, read from NVDA in
# tests/test_working.py). The longer words first.
ROLE_WORDS = (
	("radio button", "RADIOBUTTON"), ("toggle button", "TOGGLEBUTTON"), ("check box", "CHECKBOX"), ("checkbox", "CHECKBOX"),
	("combo box", "COMBOBOX"), ("combobox", "COMBOBOX"), ("drop down", "COMBOBOX"), ("dropdown", "COMBOBOX"),
	("edit field", "EDITABLETEXT"), ("edit box", "EDITABLETEXT"), ("text field", "EDITABLETEXT"), ("text box", "EDITABLETEXT"),
	("input field", "EDITABLETEXT"), ("list item", "LISTITEM"), ("menu item", "MENUITEM"), ("tree item", "TREEVIEWITEM"),
	("tree view item", "TREEVIEWITEM"), ("progress bar", "PROGRESSBAR"), ("table cell", "TABLECELL"), ("status bar", "STATUSBAR"),
	("tool bar", "TOOLBAR"), ("toolbar", "TOOLBAR"), ("menu bar", "MENUBAR"), ("spin button", "SPINBUTTON"),
	("button", "BUTTON"), ("link", "LINK"), ("heading", "HEADING"), ("graphic", "GRAPHIC"), ("image", "GRAPHIC"),
	("picture", "GRAPHIC"), ("slider", "SLIDER"), ("dialog", "DIALOG"), ("table", "TABLE"), ("cell", "TABLECELL"),
	("tab", "TAB"), ("menu", "MENU"), ("document", "DOCUMENT"), ("paragraph", "PARAGRAPH"), ("list", "LIST"),
	("window", "WINDOW"),
)
ROLE_SAID = {name: words for words, name in reversed(ROLE_WORDS)}
_ROLE = re.compile(r"\b(?:a|an|the|any|each|every|some)\s+(" + "|".join(re.escape(w) for w, _n in ROLE_WORDS) + r")s?\b",
	re.IGNORECASE)
_ROLE_AFTER = re.compile(r"\s+(?:(?:a|an|the|any|each|every|some)\s+)?(?:" + "|".join(re.escape(w) for w, _n in ROLE_WORDS)
	+ r")s?\b", re.IGNORECASE)
# Any kind of control named in words.
_ROLE_NAMED = re.compile(r"\b(?:" + "|".join(re.escape(w) for w, _n in ROLE_WORDS) + r")(?:es|s)?\b", re.IGNORECASE)
_TAIL = re.compile(r"\s+(?:appears?|shows? up|pops? up|comes? up|opens?|changes?|is shown|gets? (?:the )?focus|is focused)\b",
	re.IGNORECASE)
# Kinds of control that a web page's browse mode moves to without moving the focus: an event of the focus never
# comes for them there. The user is told.
_NO_FOCUS_IN_BROWSE = ("HEADING", "PARAGRAPH", "GRAPHIC", "TABLE", "TABLECELL", "LIST", "LISTITEM", "DOCUMENT")
# Programs as people name them, and the names NVDA's app modules have.
APP_NAMES = {
	"microsoft word": "winword", "ms word": "winword", "word": "winword", "excel": "excel", "outlook": "outlook",
	"powerpoint": "powerpnt", "microsoft edge": "msedge", "edge": "msedge", "google chrome": "chrome", "chrome": "chrome",
	"firefox": "firefox", "notepad++": "notepad++", "notepad": "notepad", "file explorer": "explorer",
	"windows explorer": "explorer", "explorer": "explorer", "thunderbird": "thunderbird", "vlc": "vlc", "spotify": "spotify",
	"brave": "brave", "vs code": "code", "visual studio code": "code",
}
if host.LINUX:
	from ..onlinux import appnames
	# Those said here, and LibreOffice: "terminal" or "settings" may be meant as the word it is.
	APP_NAMES.update({name: app for name, app in appnames.meant().items() if name in APP_NAMES or name.startswith("libreoffice") or name == "file manager"})
_PROGRAM = re.compile(
	r"\b(?P<how>only (?:in|inside|for|within)|in|inside|within|for|while (?:i'?m |i am )?in)\s+(?:the program |the app |the application )?"
	r"(?P<name>this (?:program|app|application|game|window|player|editor|browser)|"
	+ "|".join(re.escape(name) for name in sorted(APP_NAMES, key=len, reverse=True)) + r")(?: only)?\b", re.IGNORECASE)
# Names that are everyday words too: "for word" may be about a word. They name a program after "in" or "only for".
_NOT_FOR = ("word", "edge", "explorer", "excel", "outlook")
_ONLY_PROGRAM = re.compile(r"^\s*(?:and\s+|but\s+)?(?:it\s+|this\s+|all of (?:it|this|them)\s+|everything\s+)?(?:should\s+|must\s+)?"
	r"(?:only\s+)?(?:works?|run|runs|act|acts|be|is|apply|applies)?\s*(?:only\s+)?$", re.IGNORECASE)
# What plain code cannot frame, so the add-on is written as one piece.
_UNFRAMED = re.compile(r"\bbraille display\b", re.IGNORECASE)
# --- An app module: made as a global plugin whose pieces act only in that program ---
# NVDA knows a program by the name of its program file, without ".exe", in lower case (appModuleHandler.py of NVDA
# 2026.3.1, getAppNameFromProcessID); a name that is no known program is taken as that name.
_APP_MODULE = re.compile(
	r"(?:\b(?:make|write|create|build|give me|i want|i need)\s+)?(?:\b(?:an?|the|my)\s+)?\bapp\s*-?\s*modules?\s+(?:for|of|in)\s+"
	r"(?:the program\s+|the app\s+)?(?P<name>this (?:program|app|application|game|window|player|editor|browser)|"
	+ "|".join(re.escape(name) for name in sorted(APP_NAMES, key=len, reverse=True))
	+ r"|[a-z][\w+.-]*(?=\s*(?:$|[,.:;!?]|\s(?:that|which|to|so|and|with|where|when|whenever|it|:))))\b",
	re.IGNORECASE)
_APP_MODULE_WORDS = re.compile(r"\bapp\s*-?\s*modules?\b", re.IGNORECASE)
# --- A class of NVDA's controls (an overlay class) ---
_OVERLAY = re.compile(r"(?:\b(?:make|write|create|add|build|give me|i want|i need|with|having|using)\s+)?(?:\b(?:an?|one|the)\s+)?"
	r"\b(?:overlay\s+class(?:es)?|overlay|class)\s+(?:for|of|on|that applies to|which applies to)\s+"
	r"(?:(?:a|an|the|all|any|each|every)\s+)?(?P<role>" + "|".join(re.escape(w) for w, _n in ROLE_WORDS) + r")(?:es|s)?\b",
	re.IGNORECASE)
_CLASS_WORDS = re.compile(r"\boverlay\b|\bclass(?:es)?\b", re.IGNORECASE)
# --- A settings panel: a category of NVDA's settings, its check boxes and text fields ---
_SETTINGS = re.compile(r"\b(?:settings?\s+(?:panel|dialog|page|category|section|screen)|(?:panel|category|page)\s+(?:in|to|of)\s+"
	r"(?:the\s+)?(?:nvda'?s?\s+)?settings)\b", re.IGNORECASE)
_CHECK = re.compile(r"\b(?:check ?box(?:es)?|tick ?box(?:es)?|toggle|on[ /-]?off (?:switch|option|setting))\b", re.IGNORECASE)
_FIELD = re.compile(r"\b(?:text ?field|text ?box|edit ?(?:box|field)|input ?field|entry ?(?:box|field)|field|text entry)s?\b",
	re.IGNORECASE)
# Kinds of control in a settings panel that are not framed: the panel is written as one piece.
_OTHER_CONTROL = re.compile(r"\b(?:a|an|one|the)\s+(?:combo ?box|drop ?down|list ?box|list|choice|slider|spin ?(?:box|button|control)|"
	r"radio ?buttons?|button|number (?:field|box))\b", re.IGNORECASE)
_LIST_START = re.compile(r"\b(?:with|that has|which has|having|containing|holding|where i can (?:set|change|choose))\b|:",
	re.IGNORECASE)
# The controls of a list are split at commas, "and" and "plus"; never at the "and" of "on and off" or "off and on", which
# belongs to one check box (found on 2026-12-01: "turns link lengths on and off" left "off" on the next piece).
_PARTS = re.compile(r"\s*(?:,\s*(?:and\s+(?:also\s+)?)?|(?:(?<!\bon)(?<!\boff)\s+and\s+|(?<=\bon)\s+and\s+(?!off\b)"
	r"|(?<=\boff)\s+and\s+(?!on\b))(?:also\s+)?|\s+plus\s+)", re.IGNORECASE)
_SENTENCES = re.compile(r"(?<=[.;!?])\s+")
_CALLED = re.compile(r"\b(?:called|named|labell?ed|titled)\s+(?P<label>\w[\w' -]{0,59}?)"
	r"(?=\s+(?:with|that|which|having|containing|holding|where|to|for|and|so)\b|[,.;:]|$)", re.IGNORECASE)
_TURNS = re.compile(r"\b(?:to|that|which|for)?\s*(?:turns?|switch(?:es)?|toggles?|enables?|disables?|controls?)\s+"
	r"(?:(?:on\s+(?:or|and)\s+off|off\s+(?:or|and)\s+on|on|off)\s+)?(?P<label>.+?)"
	r"(?:\s+(?:on\s+(?:or|and)\s+off|off\s+(?:or|and)\s+on|on|off))?\s*$", re.IGNORECASE)
_FOR = re.compile(r"\b(?:for|about|where\s+(?:i|you)\s+(?:can\s+)?(?:type|enter|write|put|give|set)(?:\s+in)?)\s+(?P<label>.+)$",
	re.IGNORECASE)
_OFF_AT_FIRST = re.compile(r"\b(?:off|unchecked|not checked|unticked)\s+(?:by default|at first|to start(?: with)?|first)\b",
	re.IGNORECASE)
_ARTICLES = re.compile(r"^(?:(?:a|an|the|my|your|our|its)\s+)+", re.IGNORECASE)
# Words that do not tell what a check box or a field is about, when it is matched with the pieces it belongs to.
_PLAIN_WORDS = frozenset((
	"a an the my your his her its their this that these those to for of on off or and in at by with from turn turns turning "
	"switch switches enable enables disable disables toggle toggles control controls use uses using be is are it them me "
	"you check box field text setting settings option options when whenever every each say says read reads speak speaks "
	"tell tells announce announces report reports what which who").split())


def _stem(word):
	"""A word without its endings: "headings", "heading" and "head" are one stem, as are "beeps" and "beeping"."""
	if word.endswith("s") and not word.endswith("ss") and len(word) > 3:
		word = word[:-1]
	for end in ("ing", "ed"):
		if word.endswith(end) and len(word) - len(end) >= 3:
			word = word[:-len(end)]
			break
	return word[:-1] if word.endswith("e") and len(word) > 3 else word


def _stems(text):
	"""The telling words of a text, as stems: what a check box or field and a piece are both about."""
	return {_stem(word) for word in re.findall(r"[a-z]+", (text or "").lower()) if word not in _PLAIN_WORDS and len(word) > 2}


def _labelOf(part, control):
	"""The label of a check box or a field from the words that name it, or ""."""
	quoted = _LABEL_QUOTED.search(part)
	if quoted:
		return quoted.group("label") or quoted.group("label2")
	words = (_CHECK if control == CHECK else _FIELD).split(part, maxsplit=1)
	after = words[1] if len(words) > 1 else ""
	called = _CALLED.search(after)
	found = called or (_TURNS.search(after) if control == CHECK else None) or _FOR.search(after)
	if not found:
		return ""
	label = _OFF_AT_FIRST.sub("", found.group("label"))
	label = _ARTICLES.sub("", " ".join(label.split()).strip(" ,.:")).strip()
	return _sentenceCase(label) if label else ""


def _settingsIn(text):
	"""The controls of a settings panel the request asks for, and the request without them: (controls, title, text).
	controls is empty where no settings panel is asked for. Raises Fallback for one plain code cannot read for certain."""
	sentences = _SENTENCES.split(text)
	for number, sentence in enumerate(sentences):
		found = _SETTINGS.search(sentence)
		if found:
			break
	else:
		return [], "", text
	head, listed = sentence[:found.end()], sentence[found.end():]
	title = ""
	named = _LABEL_QUOTED.search(listed[:60]) or _CALLED.search(listed[:60])
	if named and named.start() < 25 and not _CHECK.search(listed[:named.start()]) and not _FIELD.search(listed[:named.start()]):
		title = (named.group("label") if "label" in named.groupdict() and named.group("label") else named.group("label2"))
		listed = listed[named.end():]
	begun = _LIST_START.search(listed)
	if not begun:
		raise Fallback("it asks for a settings panel without saying which check boxes or fields are in it")
	before, body = head + listed[:begun.start()], listed[begun.end():].rstrip(" .;")
	# The controls are listed one after another, split at commas and "and"; the first part that names no control ends
	# the list, and it and everything after it is read as the rest of the request.
	starts = [0] + [found.end() for found in _PARTS.finditer(body)]
	ends = [found.start() for found in _PARTS.finditer(body)] + [len(body)]
	controls, rest = [], []
	for start, end in zip(starts, ends):
		part = body[start:end].strip(" .;")
		if not part:
			continue
		other = _OTHER_CONTROL.search(part)
		control = CHECK if _CHECK.search(part) else FIELD if _FIELD.search(part) and not other else ""
		if not control:
			if other:
				raise Fallback(f"it asks for {other.group(0).lower()} in a settings panel, and only check boxes and text "
					"fields are framed")
			if controls:
				rest.append(body[start:].strip(" .;"))
				break
			raise Fallback(f"in the settings panel, \"{uncut(part)}\" names no check box or field plain code can read")
		label = _labelOf(part, control)
		if not label:
			raise Fallback(f"it does not say what the {control} of the settings panel is for")
		piece = Piece(SETTING, part, label, label=label)
		piece.control, piece.titleSaid = control, title
		piece.default = (not _OFF_AT_FIRST.search(part)) if control == CHECK else ""
		controls.append(piece)
	if not controls:
		raise Fallback("it asks for a settings panel without saying which check boxes or fields are in it")
	# What else the sentence asked, and the sentences around it, are read as before; words that only lead up to the
	# panel ("and it should have a") are left.
	leftover = _SETTINGS.sub("", before).strip(" ,.")
	if leftover and _trigger(leftover) is not None:
		rest.insert(0, re.sub(r"[\s,]*(?:\band\b\s*)?(?:\balso\s+)?(?:\b(?:add|make|create|give(?: me)?|put|build)\b\s*)?"
			r"(?:\b(?:a|an|the|its own|one)\b\s*)?$", "", leftover, flags=re.IGNORECASE))
	sentences[number] = ", ".join(rest)
	return controls, title, " ".join(s for s in sentences if s.strip(" ,.;"))


def settle(pieces, name=""):
	"""The controls of a settings panel given their title, section and keys; every other piece given the check box that
	turns it on and off and the fields its words name, by the telling words they share. name: the add-on's name, the
	title where the words gave none."""
	controls = [piece for piece in pieces if piece.kind == SETTING]
	if not controls:
		return
	title = next((piece.titleSaid for piece in controls if piece.titleSaid), "") or _sentenceCase(
		" ".join(str(name or "").split())) or "My add-on"
	section = SECTION_PREFIX + microaddons.slug(title)
	used = set()
	for piece in controls:
		piece.title, piece.section = title, section
		piece.key = _identifier(piece.label, used)
	for piece in pieces:
		if piece.kind == SETTING:
			continue
		mine = _stems(piece.action)
		piece.section = section
		piece.gate = next((control.key for control in controls if control.control == CHECK and _stems(control.label) & mine), "")
		piece.fields = [(control.label, control.key) for control in controls
			if control.control == FIELD and _stems(control.label) & mine]
# An item of NVDA's Tools menu: the menu named, the words that make it an item, its label, and when it is chosen.
_MENU = re.compile(r"\s*\b(?:in|to|into|on|under|inside)\s+(?:the\s+)?(?:nvda'?s?\s+)?(?P<which>tools|nvda)\s+menu\b",
	re.IGNORECASE)
_MENU_ITEM = re.compile(r"\b(?:(?:add|put|make|create|place|insert|give me|i want|i need)\s+)?(?:(?:a|an|one|the|my)\s+)?"
	r"(?:new\s+)?(?:menu\s+)?(?:item|entry|option)s?\b", re.IGNORECASE)
_LABEL_QUOTED = re.compile(r"\"(?P<label>[^\"]{1,80})\"|(?<![\w])'(?P<label2>[^']{1,80})'(?![\w])")
_LABEL_BEFORE = re.compile(r"\b(?:item|entry|option|called|named|labell?ed|titled|add|put|insert)\s*$", re.IGNORECASE)
_LABEL_NAMED = re.compile(r"\b(?:called|named|labell?ed|titled)\s+(?P<label>\w[\w' -]{0,79}?)"
	r"(?=\s+(?:to|in|into|on|under|that|which|and|so|for)\b|[,.;:]|$)", re.IGNORECASE)
_CHOSEN = re.compile(r"\b(?:when(?:ever)?|once|if|after)\s+(?:i|you|the user)\s+(?:choose|chooses|select|selects|pick|picks|"
	r"click|clicks|activate|activates|press|presses|use|uses|open|opens)\s+(?:it|that|this|the item|the entry)\b"
	r"|\bwhen(?:ever)?\s+(?:it\s+is|it's)\s+(?:chosen|selected|clicked|activated|pressed|used|picked)\b", re.IGNORECASE)


def _menuOf(clause):
	"""An item of NVDA's Tools menu that a clause asks for: (label, the menu named, what the item does), or None. The
	clause must name the menu and an item, or give the item a label."""
	found = _MENU.search(clause)
	if not found:
		return None
	spans, label = [(found.start(), found.end())], ""
	for quoted in _LABEL_QUOTED.finditer(clause):
		before = clause[:quoted.start()]
		word = _LABEL_BEFORE.search(before)
		if word or (quoted.end() <= found.start() and not clause[quoted.end():found.start()].strip()):
			label = quoted.group("label") or quoted.group("label2")
			# "called", "named", "labelled" and "titled" before the label go with it.
			start = word.start() if word and not re.match(r"(?:item|entry|option|add|put|insert)\b", word.group(0), re.I) else quoted.start()
			spans.append((start, quoted.end()))
			break
	if not label:
		named = _LABEL_NAMED.search(clause)
		if named:
			label = named.group("label")
			spans.append((named.start(), named.end()))
	item = _MENU_ITEM.search(clause)
	if item is None and not label:
		return None
	rest = "".join(" " if any(start <= i < end for start, end in spans) else ch for i, ch in enumerate(clause))
	rest = _CHOSEN.sub(" ", rest)
	rest = _MENU_ITEM.sub(" ", rest, count=1)
	# "Add 'Say the time' to the Tools menu": the verb that adds the item is no part of what it does.
	rest = re.sub(r"^\s*(?:please\s+)?(?:add|put|insert|place|create)\b", " ", rest, flags=re.IGNORECASE)
	return " ".join(label.split()), found.group("which").lower(), rest
# Something done once when NVDA has started.
_START = re.compile(
	r"\b(?:when(?:ever)?|as soon as|once|after|each time|every time)\s+(?:nvda|the screen reader)\s+(?:starts?(?: up)?|has started"
	r"|loads?|is started|is loaded|restarts?|opens?|comes up|launches)\b|\b(?:at|on|during)\s+(?:nvda'?s?\s+)?start(?:-|\s)?up\b"
	r"|\b(?:at|on)\s+nvda(?:'s)?\s+start\b|\bwhen(?:ever)?\s+i\s+(?:start|launch|open|load|restart)\s+nvda\b", re.IGNORECASE)
# --- A time read from words, for a timer ---
_COUNT_WORDS = {
	"a": 1, "an": 1, "one": 1, "single": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
	"nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40,
	"forty five": 45, "forty-five": 45, "fifty": 50, "sixty": 60, "ninety": 90, "half an": 0.5, "half a": 0.5, "half": 0.5,
	"other": 2,
}
_COUNT = r"(\d+(?:\.\d+)?|" + "|".join(re.escape(w) for w in sorted(_COUNT_WORDS, key=len, reverse=True)) + r")"
_UNIT = r"(seconds?|secs?|minutes?|mins?|hours?|hrs?)"
_UNIT_MS = {"s": 1000, "m": 60000, "h": 3600000}
# (pattern, kind): the count and the unit are the pattern's first two groups; "hourly" is one hour.
_TIMES = (
	(re.compile(rf"\b(?:every|each)\s+(?:{_COUNT}\s+)?{_UNIT}\b", re.IGNORECASE), "every"),
	(re.compile(r"\b(hourly)\b()", re.IGNORECASE), "every"),
	(re.compile(rf"\b(?:after|in|wait(?:s|ing)?(?: for)?)\s+{_COUNT}\s+{_UNIT}\b", re.IGNORECASE), "after"),
	(re.compile(rf"\b{_COUNT}\s+{_UNIT}\s+(?:later|from now|after (?:it|the add-?on|this) (?:starts?|is turned on))\b",
		re.IGNORECASE), "after"),
	(re.compile(rf"\btimer\s+(?:for|of)\s+{_COUNT}\s+{_UNIT}\b", re.IGNORECASE), "after"),
	(re.compile(rf"\b{_COUNT}[ -]{_UNIT}\s+timer\b", re.IGNORECASE), "after"),
)
# A time of day: "at 9 am", "at 17:30", "every day at noon", "at 8 o'clock each morning".
_AT = re.compile(
	r"\b(?:(?:every|each)\s+(?:day|morning|evening|night|afternoon)\s+|daily\s+)?at\s+"
	r"(?:(?P<named>noon|midday|midnight)|(?P<h>\d{1,2})(?:[:.](?P<m>[0-5]\d))?\s*(?P<half>a\.?m\.?|p\.?m\.?|o'?clock)?)\b\.?"
	r"(?:\s+(?:every|each)\s+(?:day|morning|evening|night|afternoon)|\s+daily)?", re.IGNORECASE)
# Words about time that are left once the time a timer keeps was read: no time plain code can read for certain.
_VAGUE_TIME = re.compile(
	r"\bevery\s+(?:few|couple|so often|now and then|once in a while|morning|evening|night|afternoon|week|weekday|month|"
	r"year|day|days|\d+\s+(?:days?|weeks?|months?))\b|\b(?:daily|weekly|monthly|hourly)\b|\bat \d{1,2}\b"
	rf"|\b(?:every|each)\s+(?:{_COUNT}\s+)?{_UNIT}\b|\b(?:after|in)\s+(?:a while|some time|a bit|a few|a moment)\b"
	r"|\b(?:set|start|make|create|run)\s+(?:a|the|my)\s+timer\b", re.IGNORECASE)


def _clock(found):
	"""(hour, minute) of a time of day that _AT found, or None when it is no time for certain ("at 9" alone)."""
	named = (found.group("named") or "").lower()
	if named:
		return (0, 0) if named == "midnight" else (12, 0)
	hour, minute = int(found.group("h")), int(found.group("m") or 0)
	half = (found.group("half") or "").lower().replace(".", "")
	if half in ("am", "pm"):
		if not 1 <= hour <= 12:
			return None
		hour = hour % 12 + (12 if half == "pm" else 0)
	elif not half and found.group("m") is None:
		return None
	return (hour, minute) if hour < 24 else None


def scheduleWords(schedule):
	"""When a timer acts, in plain words."""
	if "every" in schedule:
		return f"{microaddons.every(schedule['every'])}, counted from when the add-on starts"
	if "after" in schedule:
		return f"once, {microaddons.duration(schedule['after'])} after the add-on starts"
	hour, minute = schedule["at"]
	return f"each day at {hour:02d}:{minute:02d}, by this computer's clock"


def _schedule(clause):
	"""When a clause says a piece acts by the clock: (schedule, start, end) with where its words are, or None. Raises
	Fallback for a time a timer cannot keep."""
	found = _AT.search(clause)
	if found:
		at = _clock(found)
		if at is not None:
			return {"at": at}, found.start(), found.end()
	for pattern, kind in _TIMES:
		found = pattern.search(clause)
		if not found:
			continue
		count, unit = (found.group(1) or "").lower(), (found.group(2) or "").lower()
		if count == "hourly":
			ms = _UNIT_MS["h"]
		else:
			number = float(count) if count[:1].isdigit() else _COUNT_WORDS.get(count, 1) if count else 1
			ms = int(round(number * _UNIT_MS[unit[0]]))
		if not MIN_TIMER_MS <= ms <= MAX_TIMER_MS:
			raise Fallback(f"it asks for a wait of {microaddons.duration(ms)}, and a timer waits at least a second and "
				"at most 24 days")
		return {kind: ms}, found.start(), found.end()
	return None
_ADDON_HEAD = re.compile(
	r"^\s*(?:please\s+)?(?:can you\s+|could you\s+)?(?:(?:i want|i need|i'd like|i would like)\s+(?:you to\s+)?)?"
	r"(?:write|make|create|build|code|program|give)?\s*(?:me\s+)?(?:an?|the|my)?\s*(?:new\s+|small\s+|little\s+)?"
	r"(?:nvda\s+)?(?:add-?on|plug-?in|script)s?\b\s*(?:for nvda\s*)?(?:that|which|to|so that|:|,)?\s*", re.IGNORECASE)
_CLAUSE = re.compile(r"\s*(?:[.;:!?]+\s+|,\s*(?:and\s+(?:also\s+)?|also\s+|then\s+|plus\s+)?|\s+and also\s+|\s+also\s+|\s+plus\s+)",
	re.IGNORECASE)
_AND = re.compile(r"\s+and\s+(?:also\s+|then\s+)?", re.IGNORECASE)
# Words at the start of what a piece does that only lead up to it.
_LEAD_IN = re.compile(
	r"^(?:(?:and|then|also|so|to|it|it'?ll|it will|it should|it must|it can|should|will|must|can|please|nvda|"
	r"make it|have it|let it|get it to|i want it to|i want to|i'd like it to|i would like it to|i want nvda to|"
	r"give me|give it|i want|i need|i'd like|i would like|that|which|this add-?on|the add-?on|also make it)\s+)+"
	r"|^(?:make|let|have|get)\s+(?=(?:say|read|beep|speak|announce|tell|report|play|show|click|press|move|copy|open|give|"
	r"type|send|focus|toggle|switch|mute|jump|go|bring|describe|list|count|check|spell|repeat|stop|start|turn|set|select|"
	r"close|ding)\b)",
	re.IGNORECASE)
_TRAIL = re.compile(r"\s*(?:,?\s*(?:please|for me|too|as well|also|instead))+\s*[.!]?$", re.IGNORECASE)
# A verb that says what the piece does, as the user wrote it about the add-on ("it says"), and as it is asked.
_VERBS = {
	"says": "say", "reads": "read", "beeps": "beep", "speaks": "speak", "announces": "announce", "plays": "play",
	"tells": "tell", "reports": "report", "shows": "show", "clicks": "click", "presses": "press", "moves": "move",
	"copies": "copy", "opens": "open", "gives": "give", "makes": "make", "puts": "put", "types": "type",
	"sends": "send", "focuses": "focus", "toggles": "toggle", "switches": "switch", "mutes": "mute",
	"lets": "let", "jumps": "jump", "goes": "go", "brings": "bring", "describes": "describe", "lists": "list",
	"counts": "count", "checks": "check", "spells": "spell", "repeats": "repeat", "stops": "stop", "starts": "start",
	"turns": "turn", "sets": "set", "selects": "select", "closes": "close", "dings": "ding", "vibrates": "vibrate",
}


def _sentenceCase(text):
	return text[:1].upper() + text[1:]


def gestureOf(words):
	"""The key named in words, as NVDA writes it ("kb:NVDA+shift+h"), or "". A key needs a key that is held."""
	found = _keyIn(words or "")
	return _gesture(found.group(0)) if found else ""


def _keyIn(words):
	"""Where a key is named in words, or None. "Make nvda a bit quieter" names no key: a key of one letter that is
	a word of its own, said with spaces only, is no key."""
	for found in _GESTURE.finditer(words):
		if _gesture(found.group(0)):
			return found
	return None


def _gesture(said):
	parts = [p for p in re.split(r"\s*(?:\+|\bplus\b|-)\s*|\s+", said.strip()) if p]
	# Two-word key names that were split by their space.
	joined = []
	for part in parts:
		low = part.lower()
		if joined and joined[-1].lower() in ("page", "up", "down", "left", "right", "numpad") and (
				low in ("up", "down", "arrow") or low.isdigit()):
			joined[-1] = joined[-1] + part
		else:
			joined.append(part)
	held, key = joined[:-1], joined[-1].lower()
	if key in ("a", "i") and not re.search(r"\+|\bplus\b|-", said, re.IGNORECASE):
		return ""
	order = {"nvda": 0, "insert": 0, "control": 1, "ctrl": 1, "alt": 2, "shift": 3, "windows": 4, "win": 4}
	names = {"nvda": "NVDA", "insert": "NVDA", "ctrl": "control", "control": "control", "alt": "alt", "shift": "shift",
		"windows": "windows", "win": "windows"}
	held = sorted({names[h.lower()] for h in held if h.lower() in names}, key=lambda h: order[h.lower()])
	if not held:
		return ""
	key = {"esc": "escape", "pageup": "pageUp", "pagedown": "pageDown", "uparrow": "upArrow", "downarrow": "downArrow",
		"leftarrow": "leftArrow", "rightarrow": "rightArrow"}.get(key, key)
	if key.startswith("numpad") and key[6:].isdigit():
		key = "numpad" + key[6:]
	return "kb:" + "+".join(held + [key])


def _action(text):
	"""What a piece does, cleaned of the words that only lead up to it."""
	text = " ".join(text.split()).strip(" ,.;:!-")
	for _again in range(3):
		before = text
		text = _LEAD_IN.sub("", text).strip(" ,")
		text = _TRAIL.sub("", text).strip(" ,")
		if text == before:
			break
	first, _sep, rest = text.partition(" ")
	if first.lower() in _VERBS:
		text = _VERBS[first.lower()] + (" " + rest if rest else "")
	# "say heading and beep": every part of it gets its verb as asked.
	text = re.sub(r"\b(and|then)\s+(" + "|".join(_VERBS) + r")\b", lambda m: f"{m.group(1)} {_VERBS[m.group(2).lower()]}",
		text, flags=re.IGNORECASE)
	return text.strip(" ,.")


def _trigger(clause):
	"""What makes a clause run: (KEY, gesture, the words left), (MENU, (label, menu), the words left), (START, None, the
	words left), (TIMER, schedule, the words left) or (EVENT, event, role, the words left, state), or None."""
	menu = _menuOf(clause)
	if menu:
		return MENU, menu[:2], menu[2]
	found = _keyIn(clause)
	if found:
		before, after = clause[:found.start()], clause[found.end():]
		before = _KEY_AROUND.sub("", before)
		after = _KEY_AFTER.sub("", after)
		return KEY, _gesture(found.group(0)), f"{before} {after}"
	started = _START.search(clause)
	if started:
		return START, None, f"{clause[:started.start()]} {clause[started.end():]}"
	timed = _schedule(clause)
	if timed:
		schedule, start, end = timed
		return TIMER, schedule, f"{clause[:start]} {clause[end:]}"
	if not _WHEN.search(clause) and not re.search(r"\bas (?:i|you) type\b", clause, re.IGNORECASE):
		return None
	for name, pattern in _EVENTS:
		hit = pattern.search(clause)
		if not hit:
			continue
		# The words that say when: from the word "when" before the event's own words, to their end.
		start = hit.start()
		when = None
		for w in _WHEN.finditer(clause[:hit.start()]):
			when = w
		if when is not None and hit.start() - when.end() <= 60:
			start = when.start()
		end = hit.end()
		after = _ROLE_AFTER.match(clause, end)
		if after:
			end = after.end()
		tail = _TAIL.match(clause, end)
		if tail:
			end = tail.end()
		said = clause[start:end]
		role = ""
		roleFound = _ROLE.search(said)
		if roleFound:
			role = next(n for w, n in ROLE_WORDS if w == roleFound.group(1).lower())
		state = None
		if name == "stateChange":
			found = _STATE.search(said)
			if found:
				state = next(value for word, value in STATES if word == found.group(1).lower())
		return EVENT, name, role, f"{clause[:start]} {clause[end:]}", state
	return None


def _programName(name, facts):
	"""The name NVDA's app module has for a program named in words, or ""."""
	low = name.lower()
	if low.startswith("this "):
		here = re.search(r"Program: ([\w.+-]+?)\.?(?:\s|$)", facts or "")
		return here.group(1).lower() if here else ""
	return APP_NAMES.get(low, low)


def _clauses(text):
	"""The clauses of a request, split where one thing to do ends; a clause with two triggers is split at its "and"."""
	clauses = [c.strip() for c in _CLAUSE.split(text) if c and c.strip(" ,.;")]
	out = []
	for clause in clauses:
		pieces = [clause]
		for _again in range(3):
			changed = False
			for i, piece in enumerate(pieces):
				parts = _AND.split(piece)
				if len(parts) < 2:
					continue
				for cut in range(1, len(parts)):
					left, right = " and ".join(parts[:cut]), " and ".join(parts[cut:])
					if _trigger(left) is not None and _trigger(right) is not None:
						pieces[i:i + 1] = [left, right]
						changed = True
						break
				if changed:
					break
			if not changed:
				break
		out += pieces
	return out


def read(purpose, facts=""):
	"""A request read into pieces: (pieces, why). pieces is empty when plain code cannot read it into pieces for
	certain; then why says so in a sentence."""
	try:
		return _read(purpose, facts)
	except Fallback as e:
		return [], str(e)


def _read(purpose, facts):
	text = " ".join(str(purpose or "").replace("’", "'").replace("“", '"').replace("”", '"').split())
	# The request in the plain words its pieces are read from, by the lines of understanding.md "in add-ons" and the
	# user's own words (claw/understand.py): "chimes whenever focus hits a link" is "beeps whenever focus lands on a
	# link". Words in quotes and keys stay as they are.
	reading = understand.current().read(text, where=understand.ADDON)
	if reading.changed and reading.text:
		debuglog.log("codeplan", f"The add-on request is read as: {reading.text!r}")
		text = reading.text
	text = _ADDON_HEAD.sub("", text, count=1).strip()
	if not text:
		return [], "the request says nothing the add-on is to do"
	if _UNFRAMED.search(text):
		return [], "it asks for something that is more than plain code frames, such as a braille display"
	# An app module: the program it is for is read, and its words are taken out; every piece acts only there.
	module, moduleFor = _APP_MODULE.search(text), ""
	if module:
		moduleFor = _programName(module.group("name"), facts)
		if not moduleFor:
			return [], "it asks for an app module for this program, and which program is in front is not known"
		text = (text[:module.start()] + " " + text[module.end():]).strip(" ,:")
	if _APP_MODULE_WORDS.search(text):
		return [], "it asks for an app module, and which program it is for was not found for certain"
	# A class of NVDA's controls: the kind of control it is for is read, and its words are taken out.
	overlay, classRole = _OVERLAY.search(text), ""
	if overlay:
		classRole = next(name for words, name in ROLE_WORDS if words == overlay.group("role").lower())
		text = (text[:overlay.start()] + " " + text[overlay.end():]).strip()
	if _CLASS_WORDS.search(text):
		return [], "it names a class, and which kind of control the class is for was not found for certain"
	# Keys are written as NVDA writes them first, so that "NVDA plus shift plus H" is not split at its "plus".
	text = _GESTURE.sub(lambda m: _gesture(m.group(0))[3:] or m.group(0), text)
	# A settings panel's check boxes and fields are read first, and the request without them as before.
	controls, _title, text = _settingsIn(text)
	everywhere = ""
	pieces, waiting = [], None
	for clause in _clauses(text):
		program = ""
		named = _PROGRAM.search(clause)
		if named and named.group("how").lower() == "for" and named.group("name").lower() in _NOT_FOR:
			named = None
		if named:
			program = _programName(named.group("name"), facts)
			if not program:
				return [], "it names this program, and which program is in front is not known"
			clause = (clause[:named.start()] + " " + clause[named.end():]).strip()
		if program and _ONLY_PROGRAM.match(clause):
			everywhere = program
			continue
		trigger = _trigger(clause)
		if trigger is None and _WANTS_KEY.search(clause):
			rest = _WANTS_KEY.sub(" ", clause)
			trigger = (KEY, "", rest)
		if trigger is None:
			action = _action(clause)
			if not action:
				continue
			if waiting is not None:
				waiting.action = action
				waiting = None
			elif pieces:
				pieces[-1].action = f"{pieces[-1].action} and {action}" if pieces[-1].action else action
			elif _VAGUE_TIME.search(clause):
				return [], f"it asks for a time in \"{uncut(clause)}\" that plain code cannot read for certain"
			else:
				return [], f"it does not say when \"{uncut(clause)}\" is to happen"
			continue
		if trigger[0] == KEY:
			piece = Piece(KEY, clause, _action(trigger[2]), gesture=trigger[1], program=program)
		elif trigger[0] in (TIMER, START):
			piece = Piece(trigger[0], clause, _action(trigger[2]), program=program, schedule=trigger[1])
		elif trigger[0] == MENU:
			piece = Piece(MENU, clause, _action(trigger[2]), program=program, label=trigger[1][0])
			piece.menu = trigger[1][1]
		else:
			piece = Piece(EVENT, clause, _action(trigger[3]), event=trigger[1], role=trigger[2], program=program,
				state=trigger[4])
		pieces.append(piece)
		waiting = piece if not piece.action else None
	for piece in pieces:
		if piece.kind == MENU:
			# An item named and nothing more: what it does is its label ("add 'Say the time' to the Tools menu"); an item
			# with nothing named is labelled with what it does, whole.
			if not piece.action and piece.label:
				piece.action = _action(piece.label[:1].lower() + piece.label[1:])
			piece.label = piece.label or _sentenceCase(piece.action)
		if piece.kind in (TIMER, START, MENU) and not piece.action:
			return [], f"it does not say what is to happen {piece.when()}"
	pieces = [piece for piece in pieces if piece.action]
	if not pieces and not controls:
		return [], "no key command and nothing that happens by itself was found in it"
	for piece in pieces:
		# A key or an event inside what a timer does, or a time inside what a piece does, is more than one frame holds.
		if piece.kind == TIMER and _trigger(piece.action) is not None:
			return [], "it joins a timer with a key command or an event"
		if piece.kind == START and _trigger(piece.action) is not None:
			return [], "it joins NVDA's start with a key command, an event or a timer"
		if piece.kind == MENU and _trigger(piece.action) is not None:
			return [], "it joins an item of NVDA's menu with a key command, an event or a timer"
		if piece.kind != MENU and _MENU.search(piece.action):
			return [], "it names NVDA's menu in a way plain code cannot read for certain"
		if _VAGUE_TIME.search(piece.action):
			return [], f"it asks for a time in \"{uncut(piece.action)}\" that plain code cannot read for certain"
	if len(pieces) > MAX_PIECES:
		return [], f"it has more than {MAX_PIECES} pieces"
	keys = [piece.gesture.lower() for piece in pieces if piece.gesture]
	if len(keys) != len(set(keys)):
		return [], "it gives one key two jobs"
	for piece in pieces:
		piece.program = piece.program or everywhere
		if moduleFor:
			if piece.program and piece.program != moduleFor:
				return [], f"it asks for an app module for {moduleFor}, and a piece of it names another program"
			piece.program, piece.appModule = moduleFor, moduleFor
		if piece.kind == START and piece.program:
			return [], "it asks for something at NVDA's start in one program, and NVDA starts the same in every program"
		if piece.kind == MENU and piece.program:
			return [], "it asks for an item of NVDA's menu in one program, and NVDA's menu is the same in every program"
	labels = [piece.label.lower() for piece in pieces if piece.kind == MENU]
	if len(labels) != len(set(labels)):
		return [], "it gives two items of the Tools menu the same label"
	labels = [piece.label.lower() for piece in controls]
	if len(labels) != len(set(labels)):
		return [], "it gives two controls of the settings panel the same label"
	if classRole:
		why = _intoClass(pieces, controls, classRole)
		if why:
			return [], why
	pieces += controls
	if len(pieces) > MAX_PIECES:
		return [], f"it has more than {MAX_PIECES} pieces"
	settle(pieces)
	return pieces, ""


def _intoClass(pieces, controls, role):
	"""Put the pieces into a class of NVDA's controls of one kind: "" when they fit, else why not, in a sentence."""
	said = ROLE_SAID.get(role, role.lower())
	if controls or any(piece.kind not in (KEY, EVENT) for piece in pieces):
		return "it puts a timer, NVDA's start, a menu item or settings into a class of controls, which takes key commands and events"
	for piece in pieces:
		if piece.kind == EVENT and piece.event not in OBJECT_EVENTS:
			return (f"it asks a class of controls to act {_EVENT_WORDS.get(piece.event, piece.event)}, which NVDA's own "
				"control has no method for")
		if piece.role and piece.role != role:
			return f"in a class for a {said}, an event is about a {ROLE_SAID.get(piece.role, piece.role.lower())}"
	# A program named anywhere ("a class for buttons in Notepad: ...") is the class's program.
	programs = {piece.program for piece in pieces if piece.program}
	if len(programs) > 1:
		return "its pieces name different programs, and a class of controls is for one"
	program = programs.pop() if programs else ""
	for piece in pieces:
		piece.overlay, piece.role, piece.program = (role, program), "", ""
	return ""


def className(role, program=""):
	"""The name of the class of NVDA's controls an add-on adds: "ButtonInNotepad"."""
	words = re.findall(r"[a-z0-9]+", ROLE_SAID.get(role, role.lower()).lower())
	name = "".join(word.capitalize() for word in words) or "Control"
	place = "".join(word.capitalize() for word in re.findall(r"[a-z0-9]+", (program or "").lower()))
	return name + (f"In{place}" if place else "")


def chooseKeys(pieces, used=()):
	"""Give a key that nothing else uses to every key command whose key was not named. Raises Fallback when none
	is left."""
	taken = list(used) + [piece.gesture.replace("kb:", "") for piece in pieces if piece.gesture]
	for piece in pieces:
		if piece.kind == KEY and not piece.gesture:
			free = fixes.freeKeys(1, taken)
			if not free:
				raise Fallback("no free key was left for a key command")
			piece.gesture = "kb:" + free[0]
			piece.chosenKey = True
			taken.append(free[0])


# --- Writing what plain code can write ---

_VALUE_WORDS = frozenset((
	"time", "date", "day", "battery", "name", "title", "value", "text", "line", "word", "number", "count", "state", "role",
	"status", "focus", "selection", "clipboard", "percentage", "level", "volume", "it", "this", "that", "something",
	"nothing", "what", "which", "who", "where", "when", "how", "its", "the", "a", "an", "out", "aloud", "loud", "me",
	"everything", "all", "description", "label", "position", "character", "letter", "row", "column", "cell"))
_BEEP = re.compile(r"^(?:play|make|give|sound)?\s*(?:a|an)?\s*(?:short|quick|little|small|soft)?\s*"
	r"(?P<pitch>high|higher|low|lower|deep)?\s*(?:-?pitched\s+)?(?:beep|tone|ding|blip)(?:\s+sound)?$", re.IGNORECASE)
_SAY_QUOTED = re.compile(r"^(?:say|speak|announce|read out|tell me)\s+(?:the words?\s+)?[\"'](?P<text>[^\"']{1,120})[\"']$",
	re.IGNORECASE)
_SAY_WORD = re.compile(r"^(?:say|speak|announce)\s+(?:the word\s+)?(?P<text>[a-z][\w'-]{0,30})$", re.IGNORECASE)
# "Say its name" where the piece has a control of its own (an event's obj, self in a class of NVDA's controls).
_SAY_ITS = re.compile(r"^(?:say|speak|announce|read(?: out)?|tell me)\s+its\s+(?P<what>name|value|description)$", re.IGNORECASE)


def subjectOf(piece):
	"""The control a piece's lines are about, as they name it: self in a class of NVDA's controls, obj in an event of a
	plugin; None for a key command, a timer, NVDA's start and a menu item, where "it" names no control for certain."""
	if piece.overlay:
		return "self"
	return "obj" if piece.kind == EVENT else None


def plainBody(action, subject=None):
	"""The lines plain code writes for a piece whose work is a beep or a fixed sentence, or "" when a model is
	needed. A piece that does several such things in a row gets all of them. subject: the control "its" means
	(subjectOf); then "say its name" is written by plain code too (Qwen2.5 Coder 1.5B said "Notepad" for it in a class
	of buttons on 2026-11-25)."""
	lines, imports = [], set()
	for part in re.split(r"\s*,?\s+(?:and|then|and then)\s+", action.strip(), flags=re.IGNORECASE):
		part = part.strip(" ,.")
		beep = _BEEP.match(part)
		if beep:
			pitch = (beep.group("pitch") or "").lower()
			frequency = 1200 if pitch in ("high", "higher") else 330 if pitch in ("low", "lower", "deep") else 880
			lines.append(f"tones.beep({frequency}, 80)")
			imports.add("tones")
			continue
		said = _SAY_QUOTED.match(part) or _SAY_WORD.match(part)
		if said and said.group("text").lower() not in _VALUE_WORDS:
			lines.append(f"ui.message({said.group('text')!r})")
			imports.add("ui")
			continue
		its = _SAY_ITS.match(part)
		if its and subject:
			what = its.group("what").lower()
			lines.append(f"ui.message({subject}.{what} or {'no ' + what!r})")
			imports.add("ui")
			continue
		return "", set()
	return "\n".join(lines), imports


def _isSleep(statement):
	call = getattr(statement, "value", None) if isinstance(statement, ast.Expr) else None
	func = getattr(call, "func", None)
	return isinstance(call, ast.Call) and (getattr(func, "attr", None) == "sleep" or getattr(func, "id", None) == "sleep")


def unlooped(body):
	"""A timer's lines that do the timer's work again, with an endless loop around them or a wait among them: the frame's
	timer already runs them at the right time, so the loop is taken off and the wait left out. Qwen2.5 Coder 1.5B wrote
	a timer's lines so five times in a row on 2026-11-25. Lines that would no longer be Python stay as they were."""
	try:
		tree = ast.parse(body)
	except SyntaxError:
		return body
	statements = tree.body
	if (len(statements) == 1 and isinstance(statements[0], ast.While) and not statements[0].orelse
			and isinstance(statements[0].test, ast.Constant) and statements[0].test.value in (True, 1)):
		statements = statements[0].body
	kept = [statement for statement in statements if not _isSleep(statement)]
	if not kept or kept == tree.body:
		return body
	new = "\n".join(ast.unparse(statement) for statement in kept)
	try:
		compile(new, "piece", "exec")
	except SyntaxError:
		return body
	return new


# Words that ask for a sound.
_SOUND_WORDS = re.compile(r"\b(?:beep|tone|ding|sound|chime|blip|bleep|buzz|click|play|noise)\w*\b", re.IGNORECASE)


def _isBeep(statement):
	call = getattr(statement, "value", None) if isinstance(statement, ast.Expr) else None
	func = getattr(call, "func", None)
	return (isinstance(call, ast.Call) and getattr(func, "attr", None) == "beep"
		and getattr(getattr(func, "value", None), "id", None) == "tones")


def unaskedBeeps(body, words):
	"""A piece's lines without a beep that nobody asked for: where neither the piece nor the user's words ask for a sound,
	a tones.beep line beside other lines is left out. A blind user hears every beep, and none of the checks notices one
	too many: Qwen3 14B added tones.beep(500, 200) after saying the time every 5 minutes on 2026-12-01. A beep alone in its
	block stays, so that the lines remain Python."""
	if _SOUND_WORDS.search(words or ""):
		return body
	try:
		tree = ast.parse(body)
	except SyntaxError:
		return body
	drop = []
	for node in ast.walk(tree):
		for field in ("body", "orelse", "finalbody"):
			statements = getattr(node, field, None)
			if not isinstance(statements, list) or not statements:
				continue
			beeps = [statement for statement in statements if _isBeep(statement)]
			if beeps and len(beeps) < len(statements):
				drop += [line for statement in beeps for line in range(statement.lineno, statement.end_lineno + 1)]
	if not drop:
		return body
	kept = "\n".join(line for number, line in enumerate(body.splitlines(), 1) if number not in set(drop))
	try:
		compile(kept, "piece", "exec")
	except SyntaxError:
		return body
	return kept


# --- Putting the pieces together ---

def _identifier(action, used):
	words = re.findall(r"[a-z0-9]+", action.lower())[:4] or ["piece"]
	name = words[0] + "".join(word.capitalize() for word in words[1:])
	if name[0].isdigit():
		name = "piece" + name.capitalize()
	unique, number = name, 2
	while unique in used:
		unique, number = f"{name}{number}", number + 1
	used.add(unique)
	return unique


def name(pieces):
	"""Give each key command a method name of its own, made from what it does."""
	used = set()
	for piece in pieces:
		if piece.kind == KEY:
			piece.name = "script_" + _identifier(piece.action, used)
		elif piece.kind in (TIMER, START, MENU):
			piece.name = f"{piece.kind}_" + _identifier(piece.action, used)
		elif piece.kind == EVENT:
			piece.name = "event_" + piece.event


_HERE = "# Your lines go here."


def frame(piece, body=None):
	"""The method of one piece as plain code writes it, with its lines, or with the place for them."""
	lines = (body if body is not None else _HERE).splitlines() or [_HERE]
	if piece.kind == SETTING:
		# A control of a settings panel is plain code's alone: it has no method of its own.
		return ""
	# A check box of the add-on's settings that turns this piece off: the piece does nothing, and a key goes on to the
	# program, as where the program is another.
	off = [f"\t\tif not config.conf[{piece.section!r}][{piece.gate!r}]:"] if piece.gate else []
	if piece.overlay and piece.kind == EVENT:
		return _objectEvent(piece.event, [piece], {piece.name: lines})
	if piece.kind == KEY:
		out = [f"\t@script(description={_sentenceCase(piece.action)!r}, gesture={piece.gesture!r})",
			f"\tdef {piece.name}(self, gesture):"]
		if piece.program:
			out += [f"\t\tif api.getFocusObject().appModule.appName != {piece.program!r}:", "\t\t\tgesture.send()",
				"\t\t\treturn"]
		out += off + (["\t\t\tgesture.send()", "\t\t\treturn"] if off else [])
		out += ["\t\t" + line if line.strip() else "" for line in lines]
		return "\n".join(out)
	if piece.kind in (TIMER, START, MENU):
		out = [f"\tdef {piece.name}(self):"]
		if piece.program:
			out += [f"\t\tif api.getFocusObject().appModule.appName != {piece.program!r}:", "\t\t\treturn"]
		out += off + (["\t\t\treturn"] if off else [])
		out += ["\t\t" + line if line.strip() else "" for line in lines]
		return "\n".join(out)
	return "\n".join([f"\tdef {piece.name}(self, obj, nextHandler{_EVENT_ARGS.get(piece.event, '')}):"]
		+ _eventPart(piece, lines) + ["\t\tnextHandler()"])


def _objectEvent(event, waiting, bodies=None):
	"""An event of a class of NVDA's controls: every piece that waits for it, each in a try of its own, then the same
	event of NVDA's own control, so that NVDA still does its own work. NVDA calls it last, with no next handler
	(eventHandler.py of NVDA 2026.3.1), with what its own method takes (OBJECT_EVENTS)."""
	argument = OBJECT_EVENTS.get(event, "")
	body = []
	for piece in waiting:
		lines = (bodies or {}).get(piece.name) or (piece.body or "pass").splitlines()
		body += _eventPart(piece, lines, subject="self")
	return "\n".join([f"\tdef event_{event}(self{', ' + argument if argument else ''}):"] + body
		+ [f"\t\tsuper().event_{event}({argument})"])


def _eventPart(piece, lines, subject="obj"):
	"""One piece inside its event's method: its condition and its lines, in a try of its own. subject: the control the
	event is about, obj in a plugin and self in a class of NVDA's controls."""
	conditions = []
	if piece.role:
		conditions.append(f"{subject}.role == controlTypes.Role.{piece.role}")
	if piece.state:
		conditions.append(f"controlTypes.State.{piece.state[0]} {'in' if piece.state[1] else 'not in'} {subject}.states")
	if piece.gate:
		conditions.append(f"config.conf[{piece.section!r}][{piece.gate!r}]")
	if piece.program:
		# Inside the piece's own try: a control without a program raises, and NVDA still gets the event. Written plainly,
		# so that what the code does is said rightly in words (microaddons.describe).
		conditions.append(f"{subject}.appModule.appName == {piece.program!r}")
	indent = "\t\t\t\t" if conditions else "\t\t\t"
	out = ["\t\ttry:"]
	if conditions:
		out.append("\t\t\tif " + " and ".join(conditions) + ":")
	out += [indent + line if line.strip() else "" for line in lines]
	out += ["\t\texcept Exception:", "\t\t\tpass"]
	return out


def assemble(pieces):
	"""The whole add-on from its pieces: the imports, the class, every key command, and every event with the pieces
	that wait for it, each in a try of its own."""
	imports = {"globalPluginHandler"}
	for piece in pieces:
		imports |= piece.imports
		if piece.program and piece.kind in (KEY, TIMER):
			imports.add("api")
		if piece.role or piece.state:
			imports.add("controlTypes")
	if any(piece.overlay for piece in pieces):
		return _withClass(pieces, imports)
	methods, events = [], {}
	starting, stopping, clocks = _timers(pieces, imports)
	for piece in pieces:
		if piece.kind == START:
			# Something done once when NVDA has started: core.postNvdaStartup is an extensionPoints.Action that NVDA
			# notifies once, from its core loop, after the global plugins were made (core.py of NVDA 2026.3.1).
			imports.add("core")
			starting.append(f"\t\tcore.postNvdaStartup.register(self.{piece.name})")
			stopping.append(f"\t\tcore.postNvdaStartup.unregister(self.{piece.name})")
	chosen = []
	for piece in pieces:
		if piece.kind == MENU:
			# An item of NVDA's Tools menu, as NVDA's own Remote Access menu adds and takes away its item
			# (_remoteClient/menu.py of NVDA 2026.3.1): toolsMenu.Append(wx.ID_ANY, label), sysTrayIcon.Bind(wx.EVT_MENU,
			# handler, item); toolsMenu.Remove(item.Id), then item.Destroy(). What it does is put off (MENU_DELAY_MS).
			imports |= {"core", "gui", "wx"}
			base = piece.name[len("menu_"):]
			item = f"self._{piece.name}"
			starting += [f"\t\t{item} = gui.mainFrame.sysTrayIcon.toolsMenu.Append(wx.ID_ANY, {piece.label!r})",
				f"\t\tgui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, self._chosen_{base}, {item})"]
			stopping += ["\t\ttry:", f"\t\t\tgui.mainFrame.sysTrayIcon.toolsMenu.Remove({item}.Id)", f"\t\t\t{item}.Destroy()",
				"\t\texcept Exception:", "\t\t\tpass"]
			chosen.append("\n".join([f"\tdef _chosen_{base}(self, event):", f"\t\tcore.callLater({MENU_DELAY_MS}, self.{piece.name})"]))
	for piece in pieces:
		if piece.kind in (KEY, TIMER, START, MENU):
			methods.append(frame(piece, piece.body))
		elif piece.kind == EVENT:
			events.setdefault(piece.event, []).append(piece)
		if piece.gate:
			imports.add("config")
	controls = [piece for piece in pieces if piece.kind == SETTING]
	panel = ""
	if controls:
		# A category of NVDA's settings, listed and taken out as VisionClaw's own panel is
		# (gui/settingsDialogs.py of NVDA 2026.3.1: NVDASettingsDialog.categoryClasses).
		imports |= {"config", "gui", "wx"}
		panel = _panel(controls) + "\n\n\n"
		categories = "gui.settingsDialogs.NVDASettingsDialog.categoryClasses"
		starting.append(f"\t\t{categories}.append(AddonSettings)")
		stopping += [f"\t\tif AddonSettings in {categories}:", f"\t\t\t{categories}.remove(AddonSettings)"]
	for event, waiting in events.items():
		head = f"\tdef event_{event}(self, obj, nextHandler{_EVENT_ARGS.get(event, '')}):"
		body = []
		for piece in waiting:
			body += _eventPart(piece, (piece.body or "pass").splitlines())
		methods.append("\n".join([head] + body + ["\t\tnextHandler()"]))
	methods += clocks + chosen
	if starting:
		# What the plugin starts when NVDA makes it, and stops when NVDA is done with it (globalPluginHandler.py of NVDA
		# 2026.3.1: a plugin is made with no arguments; terminate() is called when NVDA is finished with it).
		methods[:0] = ["\n".join(["\tdef __init__(self):", "\t\tsuper().__init__()"] + starting),
			"\n".join(["\tdef terminate(self):"] + stopping + ["\t\tsuper().terminate()"])]
	header = [f"import {module}" for module in sorted(imports, key=str.lower)]
	if any(piece.kind == KEY for piece in pieces):
		header.append("from scriptHandler import script")
	source = ("\n".join(header) + "\n\n\n" + panel + "class GlobalPlugin(globalPluginHandler.GlobalPlugin):\n\n"
		+ "\n\n".join(methods) + "\n")
	return microaddons._addImports(microaddons.fixRoles(source))


def _withClass(pieces, imports):
	"""An add-on whose pieces are the key commands and events of a class of NVDA's controls: the class, and a plugin that
	puts it in front of NVDA's own class for every control of its kind (and program). As NVDA's own app modules do
	(appModules/*.py of NVDA 2026.3.1: clsList.insert(0, cls)); global plugins choose after the app module
	(NVDAObjects/__init__.py), so this class comes first."""
	role, program = pieces[0].overlay
	name = className(role, program)
	imports.add("controlTypes")
	methods, events = [], {}
	for piece in pieces:
		if piece.kind == KEY:
			methods.append(frame(piece, piece.body))
		else:
			events.setdefault(piece.event, []).append(piece)
		if piece.gate:
			imports.add("config")
	methods += [_objectEvent(event, waiting) for event, waiting in events.items()]
	condition = [f"obj.role == controlTypes.Role.{role}"] + ([f"obj.appModule.appName == {program!r}"] if program else [])
	choose = "\n".join(["\tdef chooseNVDAObjectOverlayClasses(self, obj, clsList):", "\t\ttry:",
		"\t\t\tif " + " and ".join(condition) + ":", f"\t\t\t\tclsList.insert(0, {name})", "\t\texcept Exception:", "\t\t\tpass"])
	header = [f"import {module}" for module in sorted(imports, key=str.lower)] + ["from NVDAObjects import NVDAObject"]
	if any(piece.kind == KEY for piece in pieces):
		header.append("from scriptHandler import script")
	source = ("\n".join(header) + f"\n\n\nclass {name}(NVDAObject):\n\n" + "\n\n".join(methods)
		+ "\n\n\nclass GlobalPlugin(globalPluginHandler.GlobalPlugin):\n\n" + choose + "\n")
	return microaddons._addImports(microaddons.fixRoles(source))


def _panel(controls):
	"""The settings of an add-on as plain code writes them: their section of NVDA's configuration (config.conf.spec, as
	VisionClaw's own section is made) and a SettingsPanel with a title, makeSettings and onSave (gui/settingsDialogs.py
	of NVDA 2026.3.1), a check box as wx.CheckBox(self, label=...) added through guiHelper.BoxSizerHelper's addItem, a
	text field through its addLabeledControl(label, wx.TextCtrl)."""
	section = controls[0].section
	spec = {piece.key: f"boolean(default={bool(piece.default)})" if piece.control == CHECK else 'string(default="")'
		for piece in controls}
	lines = [f"config.conf.spec[{section!r}] = {spec!r}", "", "",
		"class AddonSettings(gui.settingsDialogs.SettingsPanel):", f"\ttitle = {controls[0].title!r}", "",
		"\tdef makeSettings(self, settingsSizer):",
		"\t\thelper = gui.guiHelper.BoxSizerHelper(self, sizer=settingsSizer)"]
	for piece in controls:
		made = f"self._setting_{piece.key}"
		if piece.control == CHECK:
			lines.append(f"\t\t{made} = helper.addItem(wx.CheckBox(self, label={piece.label!r}))")
		else:
			lines.append(f"\t\t{made} = helper.addLabeledControl({piece.label + ':'!r}, wx.TextCtrl)")
		lines.append(f"\t\t{made}.SetValue(config.conf[{section!r}][{piece.key!r}])")
	lines += ["", "\tdef onSave(self):"] + [
		f"\t\tconfig.conf[{section!r}][{piece.key!r}] = self._setting_{piece.key}.GetValue()" for piece in controls]
	return "\n".join(lines)


def _timers(pieces, imports):
	"""The lines that start and stop the timers of the pieces, and the plain methods that look at the clock: (lines for
	__init__, lines for terminate, methods). A timer is wx.PyTimer(method), .Start(ms) and .Stop(), as NVDA's own drivers
	use it (brailleDisplayDrivers/brltty.py of NVDA 2026.3.1); once is .Start(ms, oneShot=True), as NVDA's magnifier
	starts its wx.Timer (_magnifier/magnifier.py)."""
	starting, stopping, clocks = [], [], []
	for piece in pieces:
		if piece.kind != TIMER:
			continue
		imports.add("wx")
		base = piece.name[len("timer_"):]
		timer = f"self._{piece.name}"
		schedule = piece.schedule
		if "at" in schedule:
			imports.add("time")
			hour, minute = schedule["at"]
			starting += [f"\t\tself._day_{base} = None", f"\t\t{timer} = wx.PyTimer(self._clock_{base})",
				f"\t\t{timer}.Start({CLOCK_MS})"]
			clocks.append("\n".join([
				f"\tdef _clock_{base}(self):",
				"\t\tnow = time.localtime()",
				f"\t\tif (now.tm_hour, now.tm_min) == ({hour}, {minute}) and self._day_{base} != now.tm_yday:",
				f"\t\t\tself._day_{base} = now.tm_yday",
				f"\t\t\tself.{piece.name}()"]))
		elif "every" in schedule:
			starting += [f"\t\t{timer} = wx.PyTimer(self.{piece.name})", f"\t\t{timer}.Start({schedule['every']})"]
		else:
			starting += [f"\t\t{timer} = wx.PyTimer(self.{piece.name})", f"\t\t{timer}.Start({schedule['after']}, oneShot=True)"]
		stopping.append(f"\t\t{timer}.Stop()")
	return starting, stopping, clocks


def limits(pieces):
	"""What the add-on cannot do, in plain words, from how plain code framed it: said before it is turned on."""
	said = []
	module = next((piece.appModule for piece in pieces if piece.appModule), "")
	if module:
		# microaddons.check and helpers.loadAddon take a module with class GlobalPlugin alone: VisionClaw turns on global
		# plugins while NVDA runs, and an app module is loaded by NVDA from an add-on's appModules folder.
		known = module in APP_NAMES.values()
		said.append(f"It is made as a global plugin that acts only in {module}, not as an app module of its own: VisionClaw "
			"turns on only global plugins while NVDA runs." + ("" if known else
			f" NVDA knows a program by the name of its program file; where that is not {module}, it does nothing there."))
	overlay = next((piece.overlay for piece in pieces if piece.overlay), None)
	if overlay:
		role, program = overlay
		kind = ROLE_SAID.get(role, role.lower()) + (f" in {program}" if program else "")
		# NVDA chooses a control's classes when it makes the control (NVDAObjects/__init__.py of NVDA 2026.3.1), and looks
		# for a key's command in the add-ons, the program's app module and browse mode before the control
		# (scriptHandler._yieldObjectsForFindScript).
		said.append(f"It works on a {kind} from the next time NVDA meets one: a {kind} NVDA has met already, such as the "
			"one with the focus now, works as before until you move away from it and back.")
		if any(piece.kind == KEY for piece in pieces):
			said.append(f"Its keys work only while the focus is on a {kind}; a key that another add-on, the program's own "
				"app module or browse mode already uses goes to them first.")
	for piece in pieces:
		if piece.kind == TIMER:
			schedule = piece.schedule
			if "every" in schedule:
				said.append(f"It counts {microaddons.every(schedule['every'])} from when it starts: from when it is "
					"turned on now, and again each time NVDA starts.")
			elif "after" in schedule:
				said.append(f"It acts once, {microaddons.duration(schedule['after'])} after it starts: after it is turned on "
					"now, and again after each start of NVDA.")
			else:
				hour, minute = schedule["at"]
				said.append(f"It acts each day at {hour:02d}:{minute:02d} by this computer's clock, while NVDA is running; "
					"a time that passes while NVDA is not running is not made up.")
		if piece.kind == START:
			said.append(f"\"{_sentenceCase(uncut(piece.action))}\" happens the next time NVDA starts, and each time after "
				"that; not now, when the add-on is turned on.")
		if piece.kind == SETTING:
			if piece is next(p for p in pieces if p.kind == SETTING):
				said.append(f"Its settings are in NVDA's settings, in the category \"{uncut(piece.title)}\": press NVDA+N, then P, "
					f"then S, and in the list of categories the arrow keys to \"{uncut(piece.title)}\"; Tab goes to its settings.")
			users = [p for p in pieces if p.kind != SETTING and (p.gate == piece.key or piece.key in [k for _l, k in p.fields])]
			if piece.control == CHECK and users:
				said.append(f"The check box \"{uncut(piece.label)}\" turns " + " and ".join(f"\"{uncut(p.action)}\"" for p in users)
					+ f" on and off; it is {'checked' if piece.default else 'not checked'} at first.")
			elif not users:
				said.append(f"Nothing else in the add-on reads its {piece.control} \"{uncut(piece.label)}\": it is only kept.")
		if piece.kind == MENU:
			where = ("It was put into NVDA's Tools menu, where add-ons put their items. " if piece.menu == "nvda" else "")
			said.append(f"{where}Its item \"{uncut(piece.label)}\" is in NVDA's Tools menu: press NVDA+N, then T, then the "
				"arrow keys to the item, and Enter. What it does happens a moment after NVDA's menu closes.")
		if piece.kind == EVENT and piece.event == "gainFocus" and piece.role in _NO_FOCUS_IN_BROWSE:
			said.append(
				f"On a web page in browse mode, moving to a {ROLE_SAID.get(piece.role, piece.role.lower())} does not move the "
				"focus, so that part works only where it gets the focus, as in focus mode or in a program.")
		if piece.chosenKey:
			said.append(f"No key was named for \"{uncut(piece.action)}\", so VisionClaw chose "
				f"{piece.gesture.replace('kb:', '')}, which nothing else uses.")
	return said


# --- What the model writes for one piece ---

def _block(answer):
	"""The code in a model's answer with every line's indentation as it was written, the indentation all lines share
	taken away. Measured with Qwen3.5 9B on 2026-11-19: it writes the lines of a piece indented, as they stand in the
	method; stripping the whole answer took the first line's indentation alone, and every answer then looked like a
	syntax error the model could not correct."""
	blocks = microaddons._FENCE.findall(answer or "")
	if blocks:
		code = max(blocks, key=len)
	else:
		code = re.sub(r"^\s*```(?:python|py)?[ \t]*\n", "", answer or "")
		code = re.sub(r"\n```\s*$", "", code)
	lines = [line.rstrip() for line in code.splitlines()]
	while lines and not lines[0].strip():
		lines.pop(0)
	while lines and not lines[-1].strip():
		lines.pop()
	code = textwrap.dedent("\n".join(lines))
	# A first line that lost its indentation elsewhere, before the rest that kept theirs: the rest is put level with it.
	rest = [line for line in code.splitlines()[1:] if line.strip()]
	if code and not code[0].isspace() and rest and all(line[0].isspace() for line in rest):
		try:
			ast.parse(code)
		except SyntaxError:
			first, *others = code.splitlines()
			code = first + "\n" + textwrap.dedent("\n".join(others))
	return code + "\n" if code else ""


def bodyOf(answer):
	"""The lines inside a method, from a model's answer: (body, imports). A model that wrote the whole method or the
	whole add-on anyway has the lines of its first method taken. Imports are kept apart; nextHandler() is taken out,
	because the frame calls it."""
	code = _block(answer)
	try:
		tree = ast.parse(code)
	except SyntaxError:
		tree = None
	if tree is not None:
		functions = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)]
		if functions:
			chosen = next((f for f in functions if f.name.startswith(("script_", "event_"))), functions[0])
			lines = code.splitlines()
			code = "\n".join(lines[chosen.body[0].lineno - 1:chosen.end_lineno]) if chosen.body else ""
	imports = set()

	def lines(dropPass):
		kept = []
		for line in textwrap.dedent(code).splitlines():
			bare = line.strip()
			# Modules imported one by one or on one line: Qwen3.5 9B wrote "import api, controlTypes" inside a menu item's
			# lines on 2026-12-01 (tests/live_codeplan.py, VC_SET=frames4).
			found = re.match(r"^import\s+([\w.]+(?:\s*,\s*[\w.]+)*)\s*$", bare) or re.match(r"^from\s+([\w.]+)\s+import\b", bare)
			if found:
				imports.update(name.strip().split(".")[0] for name in found.group(1).split(","))
				continue
			if bare == "nextHandler()" or (dropPass and bare == "pass") or bare.startswith("@script") or bare.startswith("class GlobalPlugin"):
				continue
			kept.append(line.rstrip())
		while kept and not kept[0].strip():
			kept.pop(0)
		while kept and not kept[-1].strip():
			kept.pop()
		return textwrap.dedent("\n".join(kept))

	body = lines(True)
	# A "pass" the lines need stays: Qwen3.5 9B wrote its lines in try and "except Exception: pass" on 2026-11-25, and
	# with every "pass" taken out each answer was a syntax error it could not correct.
	try:
		ast.parse(body or "pass")
	except SyntaxError:
		withPass = lines(False)
		try:
			ast.parse(withPass)
			body = withPass
		except SyntaxError:
			pass
	return body, {name for name in imports if name in _STANDARD or name in _NVDA_MODULES}


def _withImports(body, imports):
	"""The modules a piece uses that plain code adds: those it names that are allowed."""
	used = set(re.findall(r"\b([A-Za-z_]\w*)\.", body))
	return set(imports) | {name for name in used if name in _STANDARD or name in _NVDA_MODULES}


# The names NVDA puts among Python's own when it starts, which plain Python does not have: gettext's _ and the three
# languageHandler.py installs with it (NVDA 2026.3.1: trans.install(names=["pgettext", "npgettext", "ngettext"])).
_NVDA_BUILTINS = frozenset({"_", "pgettext", "npgettext", "ngettext"})


class _Scope:
	"""One of Python's scopes: the module, a function or lambda, a class, or a comprehension, with the names bound in it,
	those it declares global, and those it declares nonlocal."""

	def __init__(self, kind, parent):
		self.kind = kind
		self.parent = parent
		self.bound = set()
		self.declared = set()
		self.outer = set()


class _Names(ast.NodeVisitor):
	"""Python's own rules of scope, read from an add-on's tree with ast alone: which names each scope binds, and every
	name it reads, with the scope it reads it in. NVDA's own Python has no symtable module (the library.zip of NVDA
	2026.3.1 leaves it out), and VisionClaw 1.23.0 and 1.23.1 imported it here: NVDA said "No module named 'symtable'",
	loaded none of VisionClaw, and none of its commands was there. Never import a module of Python's that NVDA does not
	ship (tests/test_nvda_stdlib.py). Annotations are not read: Python 3.14 does not evaluate them, and a name that is
	only in one is no NameError there."""

	def __init__(self):
		self.module = _Scope("module", None)
		self.scope = self.module
		self.used = []
		self.star = False

	def bind(self, name, scope=None):
		scope = scope or self.scope
		scope.bound.add(name)
		if name in scope.declared:
			self.module.bound.add(name)

	def _inside(self, kind, visit):
		"""Runs visit with a new scope of this kind inside the present one."""
		outer = self.scope
		self.scope = _Scope(kind, outer)
		try:
			visit()
		finally:
			self.scope = outer

	def _visitAll(self, nodes):
		for node in nodes or ():
			if node is not None:
				self.visit(node)

	def _bindArguments(self, arguments):
		for arg in (list(getattr(arguments, "posonlyargs", [])) + list(arguments.args) + list(arguments.kwonlyargs)
				+ [arguments.vararg, arguments.kwarg]):
			if arg is not None:
				self.bind(arg.arg)

	def _bindTypeParams(self, node):
		for param in getattr(node, "type_params", None) or ():
			name = getattr(param, "name", None)
			if name:
				self.bind(name)

	def visit_Name(self, node):
		if isinstance(node.ctx, ast.Load):
			self.used.append((node.id, self.scope))
		else:
			self.bind(node.id)

	def visit_Global(self, node):
		self.scope.declared.update(node.names)

	def visit_Nonlocal(self, node):
		self.scope.outer.update(node.names)

	def visit_Import(self, node):
		for alias in node.names:
			self.bind(alias.asname or alias.name.split(".")[0])

	def visit_ImportFrom(self, node):
		for alias in node.names:
			if alias.name == "*":
				self.star = True
			else:
				self.bind(alias.asname or alias.name)

	def visit_ExceptHandler(self, node):
		if node.name:
			self.bind(node.name)
		self.generic_visit(node)

	def visit_MatchAs(self, node):
		if node.name:
			self.bind(node.name)
		self.generic_visit(node)

	def visit_MatchStar(self, node):
		if node.name:
			self.bind(node.name)

	def visit_MatchMapping(self, node):
		if node.rest:
			self.bind(node.rest)
		self.generic_visit(node)

	def visit_NamedExpr(self, node):
		# A name := makes in a comprehension belongs to the function around it.
		self.visit(node.value)
		target = self.scope
		while target.kind == "comprehension" and target.parent is not None:
			target = target.parent
		self.bind(node.target.id, target)
		self.bind(node.target.id)

	def visit_AnnAssign(self, node):
		self.visit(node.target)
		if node.value is not None:
			self.visit(node.value)

	def visit_TypeAlias(self, node):
		self.bind(node.name.id)

	def visit_FunctionDef(self, node):
		self._visitAll(node.decorator_list)
		self._visitAll(node.args.defaults)
		self._visitAll(node.args.kw_defaults)
		self.bind(node.name)

		def body():
			self._bindTypeParams(node)
			self._bindArguments(node.args)
			self._visitAll(node.body)

		self._inside("function", body)

	visit_AsyncFunctionDef = visit_FunctionDef

	def visit_Lambda(self, node):
		self._visitAll(node.args.defaults)
		self._visitAll(node.args.kw_defaults)

		def body():
			self._bindArguments(node.args)
			self.visit(node.body)

		self._inside("function", body)

	def visit_ClassDef(self, node):
		self._visitAll(node.decorator_list)
		self._visitAll(node.bases)
		self._visitAll([keyword.value for keyword in node.keywords])
		self.bind(node.name)

		def body():
			self._bindTypeParams(node)
			self._visitAll(node.body)

		self._inside("class", body)

	def _comprehension(self, node, results):
		# The first iterable is read in the scope around the comprehension; everything else in its own.
		self.visit(node.generators[0].iter)

		def body():
			for number, generator in enumerate(node.generators):
				if number:
					self.visit(generator.iter)
				self.visit(generator.target)
				self._visitAll(generator.ifs)
			self._visitAll(results)

		self._inside("comprehension", body)

	def visit_ListComp(self, node):
		self._comprehension(node, [node.elt])

	visit_SetComp = visit_GeneratorExp = visit_ListComp

	def visit_DictComp(self, node):
		self._comprehension(node, [node.key, node.value])


def _defined(name, scope, module):
	"""Whether a name read in a scope is bound where Python looks for it: the scope itself, the functions around it (never
	a class around it), the module."""
	if name in scope.declared:
		return name in module.bound
	if name in scope.bound or name in scope.outer:
		return True
	parent = scope.parent
	while parent is not None:
		if parent is module:
			return name in module.bound
		if parent.kind != "class" and (name in parent.bound or name in parent.outer):
			return True
		parent = parent.parent
	return False


def undefinedNames(source):
	"""The names an add-on uses that nothing defines, as sentences a model can act on, one for each name: not Python's
	own or NVDA's, not imported, not made at the top of the add-on, in a method or in the lines. Python says so only when
	the line runs in NVDA, where a piece's try hides it; read by Python's own rules of scope (_Names), so a name the lines
	make, an argument and a name a comprehension makes are never taken for one. Qwen3 14B wrote
	clipboard.getClipboardData() on 2026-12-01, a module neither NVDA nor Python has, and the add-on passed every other
	check. Where the add-on imports everything of a module (*), nothing is said."""
	try:
		tree = ast.parse(source)
	except (SyntaxError, ValueError):
		return []
	names = _Names()
	names.visit(tree)
	if names.star:
		return []
	found = []
	for name, scope in names.used:
		if (name in found or name.startswith("__") or hasattr(builtins, name) or name in _NVDA_BUILTINS
				or _defined(name, scope, names.module)):
			continue
		found.append(name)
	return [f"The lines use {name}, which nothing defines: it is not imported, not made by the lines, and neither NVDA "
		"nor Python has a module of that name for add-ons. Use only what NVDA's modules, Python and the lines themselves have."
		for name in found]


def missingNames(source):
	"""A name of controlTypes that NVDA's controlTypes does not have, after plain code wrote what it could as Role or State
	(microaddons.fixNames): such a line raises when it runs, and no other check notices it. Qwen3.5 9B wrote
	controlTypes.TreeNodeState, controlTypes.CheckBox and controlTypes.Window on 2026-12-01 (tests/live_codeplan.py,
	VC_SET=frames4)."""
	try:
		tree = ast.parse(source)
	except SyntaxError:
		return []
	found = []
	for node in ast.walk(tree):
		if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "controlTypes"
				and node.attr not in microaddons.CONTROL_TYPES_NAMES and not node.attr.startswith(("ROLE_", "STATE_"))
				and node.attr not in found):
			found.append(node.attr)
	return [f"The lines use controlTypes.{name}, which NVDA's controlTypes does not have: the kinds of control are in "
		"controlTypes.Role and the states in controlTypes.State." for name in found]


def namedState(piece, body):
	"""Lines that look at checked where the piece's words say pressed, or the other way round, written with the state the
	words name: NVDA gives a toggle button that is pressed the state PRESSED and a check box that is checked the state
	CHECKED (NVDAObjects/UIA/__init__.py and IAccessibleHandler of NVDA 2026.3.1). Qwen3.5 9B, Qwen3.5 4B and Qwen2.5 Coder
	1.5B all wrote controlTypes.State.CHECKED for "say pressed or not pressed" in a class of toggle buttons on 2026-12-01
	(tests/live_codeplan.py, VC_SET=frames4). Kept to these two, the one mix-up measured: where the words name one of
	them and the lines look at the other one alone."""
	named = {state for words, (state, _has) in STATES if state in ("CHECKED", "PRESSED")
		and re.search(rf"\b{re.escape(words)}\b", piece.action or "", re.IGNORECASE)}
	tested = set(re.findall(r"\bcontrolTypes\.State\.([A-Z_]+)\b", body or ""))
	if len(named) != 1 or len(tested) != 1 or named == tested or not tested <= {"CHECKED", "PRESSED"}:
		return body
	return re.sub(rf"\bcontrolTypes\.State\.{next(iter(tested))}\b", f"controlTypes.State.{next(iter(named))}", body)


def _isKindTest(node):
	"""Whether a test is only a check of a control's kind: x.role == ..., x.role in ..., controlTypes.Role(x) == ..."""
	if not isinstance(node, ast.Compare) or len(node.ops) != 1 or not isinstance(node.ops[0], (ast.Eq, ast.In)):
		return False
	for side in (node.left, node.comparators[0]):
		if isinstance(side, ast.Attribute) and side.attr == "role":
			return True
		if (isinstance(side, ast.Call) and isinstance(side.func, ast.Attribute) and side.func.attr == "Role"
				and getattr(side.func.value, "id", "") == "controlTypes"):
			return True
	return False


def unaskedKind(piece, body):
	"""A piece's lines without the check of a kind of control that the piece's words do not name, where the check only
	wraps the lines: the lines inside it are kept, and what is said in its else for another kind goes; in a test joined
	with "and", only the check goes. Qwen2.5 Coder 1.5B kept such a check around "say whether the focused control is
	expanded or collapsed" and "say whether the focused control is checked" five times each on 2026-12-01, though it was
	sent back each time (tests/live_codeplan.py, VC_SET=frames4), and both add-ons were then written as one piece, which
	failed. Only a check at the top of the lines, with == or in; a check the other way round (!=) is sent back as before."""
	if not (piece.kind in (KEY, TIMER, START, MENU) and not piece.overlay
			and not _ROLE_NAMED.search(f"{piece.action} {piece.said}")):
		return body
	try:
		tree = ast.parse(body)
	except SyntaxError:
		return body
	changed, kept = False, []
	for statement in tree.body:
		if isinstance(statement, ast.If) and _isKindTest(statement.test):
			kept.extend(statement.body)
			changed = True
			continue
		if isinstance(statement, ast.If) and isinstance(statement.test, ast.BoolOp) and isinstance(statement.test.op, ast.And):
			left = [value for value in statement.test.values if not _isKindTest(value)]
			if left and len(left) < len(statement.test.values):
				statement.test = left[0] if len(left) == 1 else ast.BoolOp(op=ast.And(), values=left)
				changed = True
		kept.append(statement)
	if not changed or not kept:
		return body
	tree.body = kept
	return ast.unparse(tree)


def _isBeepCall(node):
	func = getattr(node, "func", None)
	return (isinstance(node, ast.Call) and getattr(func, "attr", None) == "beep"
		and getattr(getattr(func, "value", None), "id", None) == "tones")


def fieldNumbers(piece, body):
	"""A field of the add-on's own settings holds text (the frame keeps it as a string, as a wx.TextCtrl gives it), and
	tones.beep takes numbers (tones.py of NVDA 2026.3.1: hz: float, length: int): where such a field, or a name it was put
	into, is given to a beep as its pitch or its length, plain code makes a number of it. Qwen3.5 9B, Qwen3.5 4B and
	Qwen2.5 Coder 1.5B all passed the field "pitch" to tones.beep as it was on 2026-12-01 (tests/live_codeplan.py,
	VC_SET=frames4)."""
	keys = [key for _label, key in piece.fields]
	if not keys or not piece.section or "tones.beep" not in (body or ""):
		return body
	field = re.compile(rf"config\.conf\[\s*(['\"]){re.escape(piece.section)}\1\s*\]\[\s*(['\"])(?:"
		+ "|".join(re.escape(key) for key in keys) + r")\2\s*\]")
	try:
		tree = ast.parse(body)
	except SyntaxError:
		return body
	names = {node.targets[0].id for node in ast.walk(tree) if isinstance(node, ast.Assign) and len(node.targets) == 1
		and isinstance(node.targets[0], ast.Name) and field.fullmatch(ast.get_source_segment(body, node.value) or "")}
	edits = []
	for node in ast.walk(tree):
		if not _isBeepCall(node):
			continue
		for index, argument in enumerate(node.args[:2]):
			text = ast.get_source_segment(body, argument) or ""
			if argument.lineno == argument.end_lineno and ((isinstance(argument, ast.Name) and argument.id in names)
					or field.fullmatch(text)):
				edits.append((argument.lineno, argument.col_offset, argument.end_col_offset, f"{'float' if index == 0 else 'int'}({text})"))
	if not edits:
		return body
	lines = body.splitlines()
	for lineno, start, end, text in sorted(edits, reverse=True):
		line = lines[lineno - 1]
		lines[lineno - 1] = line[:start] + text + line[end:]
	return "\n".join(lines)


def problems(piece, body):
	"""What is wrong with a piece's lines, as sentences a model can act on. Empty if nothing."""
	if not body.strip():
		return ["Nothing was written. Write the lines that do what this piece asks."]
	if len(body.splitlines()) > MAX_BODY_LINES:
		return [f"That is far too long for one piece. Write it again in under {MAX_BODY_LINES // 2} lines."]
	if "appName" in body:
		# A small model keeps what it once wrote: a check of the same program that the frame checks already does no
		# harm and is left. A check of another program, or of a program where none was asked, is a fault.
		named = {text.lower() for text in re.findall(r"""appName\s*[!=]=\s*["']([^"']+)["']|["']([^"']+)["']\s*[!=]=\s*[\w.]*appName""",
			body) for text in text if text}
		if not piece.program or named - {piece.program.lower()} or not named:
			return ["Do not check the program: VisionClaw does that. Write only what the piece does."]
	if re.search(r"^\s*(?:class|@script)\b", body, re.MULTILINE):
		return ["Write only the lines inside the method: no class and no @script."]
	# controlTypes.Role itself compared with something: Qwen3.5 9B wrote "controlTypes.Role in (controlTypes.CheckBox,
	# controlTypes.Checkbox)" for "say whether the focused control is checked" on 2026-12-01 (VC_SET=frames4).
	if re.search(r"\bcontrolTypes\.Role\s*(?:==|!=|(?:not\s+)?in\b)|(?:==|!=|\bin)\s*controlTypes\.Role\b(?!\s*[.(])", body):
		return ["The lines compare controlTypes.Role itself, which holds every kind of control: a control's kind is its "
			"role. Write only what the piece asks."]
	# A check of the kind of control that the piece's words do not ask for: Qwen3.5 4B wrote controlTypes.Role(obj) ==
	# "textbox" around "say the value of the focused control" twice on 2026-12-01, and the key said nothing on a slider.
	if (piece.kind in (KEY, TIMER, START, MENU) and not piece.overlay and not _ROLE_NAMED.search(f"{piece.action} {piece.said}")
			and re.search(r"\.role\s*(?:==|!=|\bin\b|\bnot\s+in\b)|controlTypes\.Role\s*\(", body)):
		return ["Do not check the kind of control: this piece does not name one. Write only what it asks."]
	# Waiting or looping in NVDA's own thread stops NVDA from speaking until it ends: the frame runs the lines when it
	# is time.
	if re.search(r"(?<![\w])(?:time\.)?sleep\s*\(", body) or re.search(r"^\s*while\s+(?:True|1)\s*:", body, re.MULTILINE):
		return ["Do not wait and do not loop: VisionClaw runs these lines at the right time. Write only what happens once."]
	alone = _alone(piece, body)
	source = assemble([alone])
	found = microaddons.check(source)
	# The frame is plain code's own; what remains is about the lines.
	return ([p for p in found if "must take" not in p and "must call nextHandler" not in p] or undefinedNames(source)
		or missingNames(source))


def _alone(piece, body):
	"""A copy of a piece with other lines, to be framed and checked on its own."""
	alone = copy.copy(piece)
	alone.body, alone.imports = body, _withImports(body, piece.imports)
	return alone


def _notes(notesFor, piece):
	if notesFor is None:
		return ""
	try:
		return clip(notesFor(f"{piece.action} {piece.when()}") or "", NOTES_CHARS)
	except Exception as e:
		debuglog.error("codeplan", "The notes for a piece could not be found", e)
		return ""


def question(piece, notes=""):
	"""What the model is given for one piece: its own section of the work sheet, and nothing of the others."""
	given = _given(piece)
	lines = [
		f"This piece of the add-on must: {piece.action}.",
		f"It runs {piece.when()}. " + given,
		"The method VisionClaw wrote, with the place for your lines:",
		"```python", frame(piece), "```",
	]
	for label, key in piece.fields:
		lines.append(f"What the user typed in the field \"{label}\" of the add-on's settings is "
			f"config.conf[{piece.section!r}][{key!r}].")
	if notes:
		lines += ["Notes that may help:", notes]
	lines.append(f"Write only the lines that go where it says \"{_HERE}\". They must: {piece.action}.")
	return "\n".join(line.rstrip() for line in lines)


def _sheetText(piece, asked, wrote, said):
	parts = [f"What it must do: {piece.action}", f"When it runs: {piece.when()}", f"The user's words: \"{piece.said}\""]
	if piece.plain:
		parts.append("Written by plain code, without a model.")
	elif asked:
		parts += ["", "What the model is given, and nothing else:", "", "```text", asked, "```"]
	if wrote:
		parts += ["", "The lines:", "", "```python", wrote, "```"]
	if said:
		parts += ["", f"Check: {said}"]
	return "\n".join(parts)


def _say(sheet, number, piece, asked="", wrote="", said=""):
	if sheet is None:
		return
	title = f"Piece {number}: " + (f"the key {piece.gesture.replace('kb:', '')}" if piece.kind == KEY
		else _EVENT_WORDS.get(piece.event, piece.event) if piece.kind == EVENT else piece.when())
	sheet.section(title, _sheetText(piece, asked, wrote, said))


def _writer(params):
	return "model" if getattr(params, "oneModel", False) else "coder model"


def writePiece(llm, task, piece, number, params, coder, reviewer, notesFor=None, sheet=None):
	"""The lines of one piece, written by plain code where it can, else by the model, checked, corrected and
	reviewed on their own. Raises Fallback when no lines that pass the checks were written."""
	if piece.kind == SETTING:
		piece.plain = True
		_say(sheet, number, piece, said="written whole by plain code.")
		task.emit("detail", f"Piece {number} (the {piece.control} \"{piece.label}\" of its settings) was written by plain code.")
		return
	body, imports = plainBody(piece.action, subjectOf(piece))
	if body:
		piece.body, piece.imports, piece.plain = body, imports, True
		_say(sheet, number, piece, wrote=body, said="passes.")
		task.emit("detail", f"Piece {number} ({piece.action}) was written by plain code.")
		return
	notes = _notes(notesFor, piece)
	asked = question(piece, notes)
	system = prompts.coding(_system(piece), piece.action, given=asked)
	_say(sheet, number, piece, asked=asked)
	user = asked
	reviews = params.codeReviews
	doubt = ""
	for attempt in range(params.codeRepairs + 1):
		task.check()
		try:
			answer = llm.text(coder, system, user, maxTokens=min(params.codeTokens, 600), reasoning=params.reasoning,
				temperature=0, code=True)
		except LLMError as e:
			raise Fallback(f"the {_writer(params)} gave no answer for a piece: {e}")
		body, imports = bodyOf(answer)
		# What plain code can correct, it corrects before anything is sent back (microaddons.fixNames).
		body = unaskedBeeps(microaddons.fixNames(body), f"{piece.action} {piece.said}")
		body = unaskedKind(piece, namedState(piece, fieldNumbers(piece, body)))
		if piece.kind == TIMER:
			body = unlooped(body)
		found = problems(piece, body)
		if not found and reviews > 0:
			reviews -= 1
			found, doubt = _review(llm, task, piece, body, params, reviewer)
		_say(sheet, number, piece, asked=asked, wrote=body, said="passes." if not found else " ".join(found))
		if not found:
			piece.body, piece.imports, piece.doubt = body, _withImports(body, imports), doubt
			return
		task.emit("detail", f"Piece {number}: " + " ".join(found[:3]))
		user = (f"{asked}\nYou wrote:\n```python\n{clip(body, readingModule.amount(readingModule.PIECE))}\n```\nIt has these problems:\n"
			+ "\n".join(f"- {clip(p, 300)}" for p in found[:4]) + "\nWrite the corrected lines, and only them.")
	# The checks decide: lines that pass every check are kept even when the review still doubts them.
	if body and not problems(piece, body):
		piece.body, piece.imports, piece.doubt = body, _withImports(body, imports), doubt
		return
	raise Fallback(f"piece {number} ({uncut(piece.action)}) did not pass the checks")


# A review fault that says something is missing, and the words of the same clause after it.
_NOT_DONE = re.compile(r"\b(?:lacks?|lacking|missing|without|never|no|fails?\s+to|(?:does|do|did|is|are)(?:n't|\s+not))\b"
	r"(?P<rest>[^.;]{0,90})", re.IGNORECASE)
_IS_A_KIND = re.compile(r"\bcheck\w*\s+(?:if|whether|that)\b[^.;]{0,40}?\b(?:is|are)\s+(?:on\s+)?(?:a|an|the)?\s*(?P<kind>[a-z ]{2,30}?)"
	r"(?=\s+or\b|\s+and\b|[,.;]|$)", re.IGNORECASE)


def frameDoes(piece, fault, body=""):
	"""Whether a review fault only asks for what the frame plain code wrote already does: the timer that runs a timer's
	lines, NVDA's start, the Tools menu, the kind of control a piece or class is for, the program, a key passed on in
	another program. Such a fault is not sent back to the writer: Qwen3 14B, reviewing, said a timer's lines "lack a timer
	or scheduling mechanism" and that a class's key "does not check if the target is a check box or if it has focus" on
	2026-12-01, though it was told when the piece runs, and the writer then added a check of its own; Qwen3.5 4B blamed
	the frame's own gesture.send() in another program for "an infinite loop". Kept narrow: the missing thing must be named
	in the same clause right after the words that say it is missing, and a key passed on is the frame's only where the
	lines pass none on themselves."""
	if (piece.kind == KEY and piece.program and "send" not in (body or "")
			and re.search(r"\b(?:re-?)?sends?\b[^.;]{0,30}\b(?:gesture|key)\b|\bgesture\.send\b", fault or "", re.IGNORECASE)):
		return True
	for missing in _NOT_DONE.finditer(fault or ""):
		rest = missing.group("rest").lower()
		if piece.kind == TIMER and re.search(r"\b(?:timers?|schedul\w*|intervals?|periodic\w*)\b", rest):
			return True
		if piece.kind == START and re.search(r"\b(?:regist\w*|postnvdastartup|start ?up)\b", rest):
			return True
		if piece.kind == MENU and re.search(r"\b(?:menu|append\w*|bind\w*)\b", rest):
			return True
		# A class's key runs only while its control has the focus: Qwen3.5 9B, reviewing, said a class's key "fails to check
		# if the toggle button has focus" on 2026-12-01 (VC_SET=frames4), and the writer then called self.hasFocus().
		if piece.overlay and piece.kind == KEY and re.search(r"\bcheck", rest) and re.search(r"\b(?:has|have|gets?|its) (?:the )?focus\b|\bfocused\b", rest):
			return True
		role = (piece.overlay or ("", ""))[0] or piece.role
		kind = _IS_A_KIND.search(rest)
		said = kind.group("kind").strip() if kind else ""
		if role and kind and (any(said == words or said.startswith(words + " ") or said.startswith(words + "s ")
				for words, name in ROLE_WORDS if name == role) or "role" in said):
			return True
		# The program of a class of NVDA's controls is the frame's too: Qwen3.5 9B, reviewing, said a class's key "lacks any
		# check to ensure the script runs only when the specific toggle button in winword has focus" on 2026-12-01
		# (VC_SET=frames4), and the writer then compared the window's name with "winword".
		program = piece.program or (piece.overlay or ("", ""))[1]
		if program and re.search(r"\bcheck", rest) and re.search(r"\b(?:program|application|app(?:name)?)\b|"
				+ re.escape(program.lower()), rest):
			return True
	return False


def _review(llm, task, piece, body, params, reviewer):
	"""The other model, or the same model reading again, says whether the lines do what the piece asks: (problems,
	doubt). The review only advises; a fault it names is sent back to the writer once."""
	one = getattr(params, "oneModel", False)
	alone = _alone(piece, body)
	try:
		verdict = llm.json(reviewer, prompts.coding(_REVIEW_SYSTEM, piece.action),
			f"This piece must: {uncut(piece.action)}\nIt runs {piece.when()}.\nCode:\n{clip(frame(alone, body), 3000)}",
			_REVIEW_SCHEMA, maxTokens=120, reasoning=params.reasoning)
	except LLMError:
		return [], ""
	fault = " ".join(str(verdict.get("problem") or "").split())
	if not verdict.get("ok") and fault and frameDoes(piece, fault, body):
		debuglog.log("codeplan", f"A review asked for what the frame does already, and was not sent back: {fault}")
		task.emit("detail", f"The review asked for what VisionClaw's frame does already ({piece.when()}); the lines were "
			f"kept as they are: {fault}")
		return [], ""
	if not verdict.get("ok") and fault:
		task.emit("talk", (f"The model read this piece again and found a fault: {fault}" if one
			else f"The reviewing model found a fault in this piece: {fault}"))
		return [fault], fault
	task.emit("talk", "The model read this piece again: no fault found." if one
		else "The reviewing model checked this piece: no fault found.")
	return [], ""


def write(llm, task, purpose, facts, notes, params, coder, reviewer, notesFor=None, sheet=None, usedKeys=(), name=""):
	"""An add-on for purpose, written piece by piece where plain code can read it into pieces, else as one piece
	(microaddons.write). notes: what fits the whole request, for the add-on written as one piece; notesFor(text):
	what fits one piece's own words. sheet: the request's work sheet, from which each piece is fed. name: the add-on's
	name, the title of its settings where the words give none. Returns the source; task.codeLimits holds what the add-on
	cannot do, in sentences. Raises ToolError when nothing passes."""
	task.codeLimits = []
	pieces, why = read(purpose, facts)
	if pieces:
		try:
			settle(pieces, name)
			return _inPieces(llm, task, purpose, pieces, params, coder, reviewer, notesFor, sheet, usedKeys)
		except Fallback as e:
			why = str(e)
	debuglog.log("codeplan", f"{purpose!r} is written as one piece: {why}.")
	task.emit("detail", f"The add-on is written as one piece, because {why}.")
	if sheet is not None:
		sheet.section("The add-on as one piece", f"Written as one piece, because {why}.")
	task.codeLimits = []
	return microaddons.write(llm, task, purpose, facts, notes, params, coder, reviewer)


def _inPieces(llm, task, purpose, pieces, params, coder, reviewer, notesFor, sheet, usedKeys):
	chooseKeys(pieces, usedKeys)
	name(pieces)
	debuglog.log("codeplan", f"{purpose!r} read into {len(pieces)} pieces: {pieces}")
	if sheet is not None:
		sheet.section("The add-on, piece by piece", "\n".join(
			f"{number}. {_sentenceCase(piece.action)}: {piece.when()}." for number, piece in enumerate(pieces, 1)))
	task.emit("talk", f"The add-on is written in {len(pieces)} piece{'s' if len(pieces) != 1 else ''}: " + "; ".join(
		f"{number}. {piece.action}, {piece.when()}" for number, piece in enumerate(pieces, 1)) + ".")
	task.codeDoubt = ""
	for number, piece in enumerate(pieces, 1):
		task.emit("detail", f"The {_writer(params)} is writing piece {number} of {len(pieces)}: {piece.action}.")
		writePiece(llm, task, piece, number, params, coder, reviewer, notesFor, sheet)
	source = assemble(pieces)
	left = microaddons.check(source)
	if left:
		raise Fallback("the pieces put together did not pass the checks: " + " ".join(left[:2]))
	doubts = [piece.doubt for piece in pieces if piece.doubt]
	task.codeDoubt = " ".join(doubts)
	task.codeLimits = limits(pieces)
	if sheet is not None:
		sheet.section("The whole add-on", "```python\n" + source.rstrip() + "\n```")
	return source


# --- Correcting one method of an add-on that failed ---

def methodAt(source, line):
	"""The method of an add-on that holds a line: (first line, last line), counted from 1 and with its decorators,
	or None."""
	try:
		tree = ast.parse(source)
	except SyntaxError:
		return None
	best = None
	for node in ast.walk(tree):
		if isinstance(node, ast.FunctionDef) and node.lineno <= line <= node.end_lineno:
			first = min([d.lineno for d in node.decorator_list] + [node.lineno])
			if best is None or first >= best[0]:
				best = (first, node.end_lineno)
	return best


def _methods(source):
	try:
		return sum(isinstance(node, ast.FunctionDef) for node in ast.walk(ast.parse(source)))
	except SyntaxError:
		return 0


# A method that failed, as NVDA's error names it: "script_sayTime failed", "timer_beep failed".
_FAILED = re.compile(r"\b((?:script|event|timer|start|menu)_\w+) failed\b")


def _owners(tree):
	"""Every method of every class of an add-on, and every function of the module: {node: (class name, name)}."""
	owners = {}
	for node in tree.body:
		if isinstance(node, ast.FunctionDef):
			owners[node] = ("", node.name)
		elif isinstance(node, ast.ClassDef):
			owners.update({item: (node.name, item.name) for item in node.body if isinstance(item, ast.FunctionDef)})
	return owners


def _span(node):
	return min([d.lineno for d in node.decorator_list] + [node.lineno]), node.end_lineno


def failingMethods(source, problems_):
	"""The methods of an add-on that what went wrong is in, each with the problems about it: [((class name, method
	name), problems)], in the order they were named. A problem that names no line and no method (a fact about the error)
	goes with every one of them. None where a problem cannot be put in a method: the user's own words, which are about
	the whole add-on, or a line outside every method."""
	try:
		owners = _owners(ast.parse(source))
	except SyntaxError:
		return None
	groups, general = {}, []
	for problem in problems_:
		if problem.startswith("The user says"):
			return None
		keys = []
		for found in re.finditer(r"\bline (\d+)\b", problem):
			line = int(found.group(1))
			inside = [(_span(node)[0], key) for node, key in owners.items() if _span(node)[0] <= line <= node.end_lineno]
			if not inside:
				return None
			keys.append(max(inside)[1])
		if not keys:
			for found in _FAILED.finditer(problem):
				key = next((key for key in owners.values() if key[1] == found.group(1)), None)
				if key is None:
					return None
				keys.append(key)
		if not keys:
			general.append(problem)
		for key in dict.fromkeys(keys):
			groups.setdefault(key, []).append(problem)
	return [(key, found + general) for key, found in groups.items()] or None


def _addStandard(source):
	"""Import the modules of Python's own (_STANDARD) the code uses and never imported or named itself: a corrected
	method that uses time.strftime needs "import time", which microaddons._addImports, for NVDA's modules, does not add."""
	try:
		tree = ast.parse(source)
	except SyntaxError:
		return source
	known = set()
	for node in ast.walk(tree):
		if isinstance(node, ast.Import):
			known.update((alias.asname or alias.name).split(".")[0] for alias in node.names)
		elif isinstance(node, ast.ImportFrom):
			known.update(alias.asname or alias.name for alias in node.names)
		elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
			known.add(node.id)
		elif isinstance(node, ast.arg):
			known.add(node.arg)
	used = {n.value.id for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)}
	return "".join(f"import {module}\n" for module in _STANDARD if module in used and module not in known) + source


def _imported(source, imports):
	"""The add-on with the import lines a corrected method came with put at its top, those it has not already."""
	have = set(source.splitlines())
	new = [line.strip() for line in imports if line and line.strip() not in have]
	return "".join(f"{line}\n" for line in dict.fromkeys(new)) + source


def _tabbed(code):
	"""Lines a model indented with spaces, indented with tabs as the add-ons are: each step of its own indentation is a tab."""
	lines = code.splitlines()
	steps = sorted({len(line) - len(line.lstrip(" ")) for line in lines if line.strip() and line.startswith(" ")})
	if not steps:
		return code
	unit = steps[0]
	return "\n".join("\t" * ((len(line) - len(line.lstrip(" "))) // unit) + line.lstrip(" ")
		if line.startswith(" ") and (len(line) - len(line.lstrip(" "))) % unit == 0 else line for line in lines)


def _locate(source, key):
	"""Where a method is in an add-on now: (first line with its decorators, last line), or None."""
	try:
		owners = _owners(ast.parse(source))
	except SyntaxError:
		return None
	return next((_span(node) for node, found in owners.items() if found == key), None)


def fixMethod(llm, task, purpose, source, problems_, notes, params, coder, reviewer, facts="", sheet=None):
	"""Correct an add-on that failed in NVDA. Where everything that went wrong is inside methods (the errors name their
	lines or the methods), each of those methods is sent to the model alone, one at a time, put back, and checked before
	the next; the whole is checked again at the end. Else, or where a method cannot be corrected alone, the whole add-on
	is corrected as before (microaddons.fix)."""
	groups = failingMethods(source, problems_)
	if not groups or _methods(source) < 2:
		return microaddons.fix(llm, task, purpose, source, problems_, notes, params, coder, reviewer, facts)
	if len(groups) > 1:
		task.emit("detail", f"The {_writer(params)} is correcting the {len(groups)} methods where it failed, one at a time.")
	current = source
	for number, (key, found) in enumerate(groups, 1):
		fixed = _fixOne(llm, task, purpose, current, key, found, notes, params, coder, sheet, number, len(groups))
		if fixed is None:
			return microaddons.fix(llm, task, purpose, source, problems_, notes, params, coder, reviewer, facts)
		current = fixed
	current = microaddons._addImports(_addStandard(current))
	if microaddons.check(current):
		return microaddons.fix(llm, task, purpose, source, problems_, notes, params, coder, reviewer, facts)
	return current


# A call NVDA said was given the wrong things: "TypeError: beep() missing 1 required positional argument", and the line.
_WRONG_CALL = re.compile(r"TypeError: (?P<function>\w+)\(\) (?:missing|takes|got)\b.*?The failing line is line \d+, in \w+: "
	r"(?P<line>.+)$", re.DOTALL)


def calledWrongly(problems_):
	"""The calls a method must keep while it is corrected: those NVDA said were given the wrong things, as they are written
	in the failing line ("tones.beep"). Qwen3.5 4B, asked to correct tones.beep(880), put ui.message('button got focus') in
	its place on 2026-12-01, and the button no longer beeped."""
	kept = []
	for problem in problems_ or ():
		found = _WRONG_CALL.search(str(problem))
		if not found:
			continue
		call = re.search(rf"((?:[A-Za-z_]\w*\.)*{re.escape(found.group('function'))})\s*\(", found.group("line"))
		if call and call.group(1) not in kept:
			kept.append(call.group(1))
	return kept


def _fixOne(llm, task, purpose, source, key, problems_, notes, params, coder, sheet=None, number=1, count=1):
	"""One method of an add-on corrected alone and put back: the add-on with it, or None when no answer passed. A
	correction passes when the method keeps its name and the add-on has no problem the check did not find before."""
	span = _locate(source, key)
	if span is None:
		return None
	lines = source.splitlines()
	method = textwrap.dedent("\n".join(lines[span[0] - 1:span[1]]))
	indent = re.match(r"^\s*", lines[span[0] - 1]).group(0)
	# The method's own decorators, as they are written.
	try:
		own = next(node for node in ast.parse(method).body if isinstance(node, ast.FunctionDef))
		kept = method.splitlines()[:own.lineno - 1] if own.decorator_list else []
	except (SyntaxError, StopIteration):
		kept = []
	task.emit("detail", f"The {_writer(params)} is correcting only the method where it failed: " + uncut(problems_[0]))
	user = (f"The add-on as a whole is for: {uncut(purpose)}\nThis method of it fails:\n```python\n{clip(method, readingModule.amount(readingModule.METHOD))}\n```\n"
		"Problems:\n" + "\n".join(f"- {clip(p, 500)}" for p in problems_[:5]))
	if notes:
		user += f"\nNotes about NVDA that may help:\n{clip(notes, 900)}"
	user += "\nWrite the whole corrected method."
	if sheet is not None:
		title = "Correcting one method" if count == 1 else f"Correcting method {number} of {count}: {key[1]}"
		sheet.section(title, f"Lines {span[0]} to {span[1]} of the add-on.\n\n```text\n{user}\n```")
	ready = microaddons._addImports(_addStandard(source))
	before = set(microaddons.check(ready)) | set(undefinedNames(ready)) | set(missingNames(ready))
	for _attempt in range(params.codeRepairs + 1):
		task.check()
		try:
			answer = llm.text(coder, prompts.coding(_METHOD_SYSTEM, purpose, given=user), user, maxTokens=params.codeTokens,
				reasoning=params.reasoning, temperature=0, code=True)
		except LLMError:
			break
		code = microaddons.extractCode(answer)
		try:
			tree = ast.parse(textwrap.dedent(code))
			functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)]
			if not functions:
				raise SyntaxError("no method")
		except SyntaxError:
			user += "\nAnswer with the whole method, its def line included."
			continue
		if functions[0].name != key[1]:
			user += f"\nKeep the method's name: {key[1]}."
			continue
		# Only the method goes back into its place. What the model imported beside it goes to the top of the add-on:
		# put back inside the class, an import is no module the method can see (Qwen3.5 9B answered "import time" above
		# the method on 2026-11-25, and the corrected add-on failed with NameError).
		dedented = textwrap.dedent(code)
		start = min([d.lineno for d in functions[0].decorator_list] + [functions[0].lineno])
		method = "\n".join(dedented.splitlines()[start - 1:functions[0].end_lineno])
		# An answer with the method alone keeps the method's own decorators (its @script, with its key): put back without
		# them, the key would be gone.
		if not functions[0].decorator_list and kept:
			method = "\n".join(kept) + "\n" + method
		# What plain code corrects in a piece's lines, it corrects in a method too (microaddons.fixNames).
		method = microaddons.fixNames(method)
		imports = [ast.get_source_segment(dedented, node) for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom))]
		# Role and State come from controlTypes alone (NVDA 2026.3.1); Qwen3.5 9B imported Role from NVDAObjects.IA2, a
		# module NVDA does not have, on 2026-12-01, and the whole add-on could not load. Such an import is left out, and
		# fixNames writes Role with its module.
		imports = [line for line in imports
			if not re.match(r"from\s+(?!controlTypes\b)[\w.]+\s+import\s+.*\b(?:Role|State)\b", line or "")]
		new = "\n".join(indent + l if l.strip() else "" for l in _tabbed(method.rstrip()).splitlines())
		fixed = _imported("\n".join(lines[:span[0] - 1] + [new] + lines[span[1]:]) + "\n", imports)
		# A kind of control written as a word, as in a piece's lines (Qwen3.5 4B wrote obj.role == "Link" in a repair on
		# 2026-12-01); on the whole add-on, so that the import it may need goes to the top.
		fixed = microaddons.fixRoles(fixed)
		ready = microaddons._addImports(_addStandard(fixed))
		left = [problem for problem in microaddons.check(ready) + undefinedNames(ready) + missingNames(ready)
			if problem not in before]
		left += [f"The method no longer calls {call}, which is what failed: keep calling it, and correct only what it is given."
			for call in calledWrongly(problems_) if not re.search(rf"(?<![\w.]){re.escape(call)}\s*\(", method)]
		if not left:
			return fixed
		user += "\nThat still has problems: " + " ".join(left[:3])
	return None
