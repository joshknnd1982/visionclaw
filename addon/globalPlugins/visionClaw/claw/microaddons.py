# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - small NVDA add-ons written by the coder model: writing them, checking them before they run,
# keeping them, and packaging one as a normal .nvda-addon file.
# The check stops the mistakes small models make and code that could do damage by accident. It is not a
# sandbox: generated code runs inside NVDA once the user has said yes. No NVDA dependencies.

import ast
import json
import os
import re
import shutil
import time
import zipfile

from . import accessible, guides, host, prompts, reading
from .llm import LLMError, clip, uncut
from .tools import ToolError

# Modules generated add-ons may not use: they start programs, reach the network, or change files and the system.
FORBIDDEN_MODULES = frozenset((
	"subprocess", "socket", "urllib", "http", "ftplib", "smtplib", "requests", "ctypes", "shutil", "winreg",
	"multiprocessing", "importlib", "pickle", "marshal", "tempfile", "webbrowser", "asyncio", "ssl", "pathlib",
	"glob", "sys", "builtins", "code", "pty", "signal",
))
FORBIDDEN_CALLS = frozenset(("eval", "exec", "compile", "__import__", "open", "input", "globals", "setattr", "delattr"))
FORBIDDEN_OS = frozenset((
	"system", "remove", "unlink", "rmdir", "removedirs", "rename", "replace", "popen", "startfile", "kill",
	"makedirs", "mkdir", "chmod", "putenv", "chdir",
))
# A small add-on is a few dozen lines. More than this means the model has lost its way.
MAX_LINES = 120
TEMPLATE = '''import globalPluginHandler
import api
import ui
from scriptHandler import script


class GlobalPlugin(globalPluginHandler.GlobalPlugin):

	@script(description="Says the name of the focused control", gesture="kb:NVDA+shift+f9")
	def script_sayName(self, gesture):
		obj = api.getFocusObject()
		ui.message(obj.name or "no name")

	def event_gainFocus(self, obj, nextHandler):
		try:
			if obj.appModule.appName == "notepad" and not obj.name:
				ui.message("text area")
		except Exception:
			pass
		nextHandler()
'''
# The examples shown to the coder. Each shows one thing only: a small model copies whatever it is shown, so an
# example that did two things put both into every add-on.
EXAMPLE_KEY = '''import globalPluginHandler
import api
import ui
from scriptHandler import script


class GlobalPlugin(globalPluginHandler.GlobalPlugin):

	@script(description="Says the name of the focused control", gesture="kb:NVDA+shift+f9")
	def script_sayName(self, gesture):
		obj = api.getFocusObject()
		ui.message(obj.name or "no name")
'''
EXAMPLE_EVENT = '''import globalPluginHandler
import controlTypes
import tones


class GlobalPlugin(globalPluginHandler.GlobalPlugin):

	def event_gainFocus(self, obj, nextHandler):
		try:
			if obj.role == controlTypes.Role.BUTTON:
				tones.beep(660, 60)
		except Exception:
			pass
		nextHandler()
'''
_SYSTEM = (
	"You write small add-ons for the NVDA screen reader in Python. "
	"Answer with one complete Python file inside a ```python block, and nothing else.\n"
	"Rules:\n"
	"- Do exactly what is asked and nothing more. Never add a key command or an event that was not asked for.\n"
	"- Keep it short: 10 to 30 lines. No extra cases, no long comments, no imports you do not use.\n"
	"- The file defines class GlobalPlugin(globalPluginHandler.GlobalPlugin).\n"
	"- Speak with ui.message(\"text\"). Beep with tones.beep(frequency, milliseconds).\n"
	"- When the request names a key: write a method script_something(self, gesture) with the decorator "
	"@script(description=\"...\", gesture=\"kb:NVDA+shift+k\"), using the key that was asked for.\n"
	"- When the request wants something to happen by itself (when, whenever, each time): write an event, a "
	"method like event_gainFocus(self, obj, nextHandler). It must call nextHandler() at the end, and wrap its "
	"own work in try/except so NVDA keeps working.\n"
	"- Compare the kind of a control with controlTypes.Role, like obj.role == controlTypes.Role.LINK. "
	"Never compare it with a text like \"link\".\n"
	"- Limit the add-on to one program, with obj.appModule.appName == \"name\", only when the request says so.\n"
	"- Import every module you use. Import only NVDA modules and these: re, time, datetime, json, math, "
	"threading, collections, os.path.\n"
	"- Never use subprocess, the internet, eval, exec, open, or anything that deletes or writes files.\n"
	"Example of a key command, for a request that names a key:\n```python\n" + EXAMPLE_KEY + "```\n"
	"Example of an event, for a request that wants something to happen by itself:\n```python\n" + EXAMPLE_EVENT + "```"
)
# Words in a request that ask for something to happen by itself, and words that ask for a key.
_WANTS_EVENT = re.compile(
	r"\b(when|whenever|every time|each time|automatic(ally)?|by itself|as soon as|on focus|gets? the focus|"
	r"changes?|appears?|opens?|announce|tell me if|warn|alert|watch|monitor)\b", re.IGNORECASE)
_WANTS_KEY = re.compile(r"\b(press|key|keys|hot ?key|shortcut|nvda\s*\+|control\s*\+|alt\s*\+|shift\s*\+)", re.IGNORECASE)
# "when I press ..." asks for a key, not for something that happens by itself.
# Typing a character is something that happens by itself: "each time I type a character, beep" was refused as asking
# for no event by this pattern, measured with Qwen3.5 9B on 2026-11-19 (tests/live_codeplan.py).
_ON_KEY = re.compile(r"\b(when|whenever|every time|each time|as soon as)\s+(i|you|the user)\s+(press|hit|push|use|type)\b"
	r"(?!\s+(?:a|an|any|each|every)?\s*(?:character|letter|char|key)s?\b)[^,.;]*",
	re.IGNORECASE)
# Kinds of control as small models write them, and what NVDA calls them.
_ROLES = {
	"link": "LINK", "button": "BUTTON", "checkbox": "CHECKBOX", "check box": "CHECKBOX", "edit": "EDITABLETEXT",
	"editable text": "EDITABLETEXT", "edit field": "EDITABLETEXT", "list": "LIST", "list item": "LISTITEM",
	"listitem": "LISTITEM", "menu item": "MENUITEM", "menuitem": "MENUITEM", "combo box": "COMBOBOX",
	"combobox": "COMBOBOX", "radio button": "RADIOBUTTON", "radiobutton": "RADIOBUTTON", "graphic": "GRAPHIC",
	"image": "GRAPHIC", "heading": "HEADING", "tab": "TAB", "slider": "SLIDER", "dialog": "DIALOG", "window": "WINDOW",
}
_THIS_PROGRAM = re.compile(r"\b(this|the current|that) (program|app|application|window|game)\b|\bhere\b|\bin it\b",
	re.IGNORECASE)


def checkAgainst(source, purpose, facts=""):
	"""Problems that show the code does something other than what was asked: something that happens by itself
	though nothing automatic was asked for, a key nobody asked for, a limit to a program the request never
	named, a control's kind compared the wrong way. Sentences a model can act on. Empty if none.
	facts is what is known about where the user is; a program named there may be meant by "this program"."""
	try:
		tree = ast.parse(source)
	except SyntaxError:
		return []
	problems = []
	events, scripts = _unasked(tree, purpose, allOfThem=True)
	if events and not _wantsEvent(purpose):
		problems.append(
			f"The request does not ask for anything to happen by itself. Remove {', '.join(events)} completely.")
	if scripts and not _WANTS_KEY.search(purpose):
		problems.append(f"The request does not ask for a key command. Remove {', '.join(scripts)} completely.")
	if not events and not scripts:
		problems.append("The add-on does nothing: it has no key command and no event. Write what was asked for.")
	wanted = purpose.lower()
	mayLimit = bool(_THIS_PROGRAM.search(purpose))
	limited = set()
	for node in ast.walk(tree):
		if not isinstance(node, ast.Compare):
			continue
		sides = [node.left] + list(node.comparators)
		texts = [side.value for side in sides if isinstance(side, ast.Constant) and isinstance(side.value, str)]
		for side in sides:
			texts += [e.value for e in getattr(side, "elts", []) if isinstance(e, ast.Constant) and isinstance(e.value, str)]
		attrs = {getattr(side, "attr", "") for side in sides}
		# The program's name may have been put in a variable first: appName = obj.appModule.appName
		if any(isinstance(side, ast.Name) and "app" in side.id.lower() for side in sides):
			attrs.add("appName")
		if "role" in attrs and texts:
			problems.append(
				f"The kind of a control is compared with the text \"{texts[0]}\". Compare it with controlTypes.Role, "
				f"like obj.role == controlTypes.Role.{texts[0].upper().replace(' ', '')}, and import controlTypes.")
		if "appName" in attrs:
			limited.update(text.lower() for text in texts)
			for program in texts:
				named = program.lower() in wanted or (mayLimit and program.lower() in facts.lower())
				if not named:
					problems.append(
						f"The request does not say it is only for the program {program}. Remove the appName check, "
						"or the add-on will not work anywhere else.")
	problems += accessible.addonProblems(source)
	# The other way round: the request is for one program, but the code works everywhere.
	program = _programAsked(purpose, facts)
	if program and program.lower() not in limited:
		problems.append(
			f"The request is only for the program {program}. Act only when "
			f"api.getFocusObject().appModule.appName == \"{program}\".")
	return list(dict.fromkeys(problems))


def _limits(source):
	"""The programs an add-on's code checks for, in lower case."""
	try:
		tree = ast.parse(source)
	except SyntaxError:
		return set()
	found = set()
	for node in ast.walk(tree):
		if not isinstance(node, ast.Compare):
			continue
		sides = [node.left] + list(node.comparators)
		if not any(getattr(side, "attr", "") == "appName"
				or (isinstance(side, ast.Name) and "app" in side.id.lower()) for side in sides):
			continue
		for side in sides:
			for item in [side] + list(getattr(side, "elts", [])):
				if isinstance(item, ast.Constant) and isinstance(item.value, str):
					found.add(item.value.lower())
	return found


def _programAsked(purpose, facts):
	"""The program the request is limited to: the one the user is in, if the request names it."""
	here = re.search(r"Program: ([\w.-]+?)\.?(\s|$)", facts or "")
	if here and re.search(rf"\b{re.escape(here.group(1))}\b", purpose, re.IGNORECASE):
		return here.group(1)
	return ""


def _limitTo(source, program):
	"""Make every key command and event of an add-on act only in one program, by putting a check at the start
	of each. In another program a key is passed on to that program, and an event to NVDA."""
	try:
		tree = ast.parse(source)
	except SyntaxError:
		return source
	lines = source.splitlines(keepends=True)
	inserts = []
	for node in ast.walk(tree):
		if not isinstance(node, ast.FunctionDef) or not node.name.startswith(("script_", "event_")) or not node.body:
			continue
		first = node.body[0]
		indent = lines[first.lineno - 1][:first.col_offset]
		step = "\t" if indent.startswith("\t") else "    "
		if node.name.startswith("script_"):
			check = [
				f"{indent}if api.getFocusObject().appModule.appName != \"{program}\":\n",
				f"{indent}{step}gesture.send()\n", f"{indent}{step}return\n",
			]
		else:
			check = [
				f"{indent}if getattr(getattr(obj, \"appModule\", None), \"appName\", None) != \"{program}\":\n",
				f"{indent}{step}nextHandler()\n", f"{indent}{step}return\n",
			]
		inserts.append((first.lineno - 1, check))
	for at, check in sorted(inserts, reverse=True):
		lines[at:at] = check
	source = "".join(lines)
	if inserts and not re.search(r"^\s*import api\b", source, re.MULTILINE):
		source = "import api\n" + source
	return source


def _wantsEvent(purpose):
	return bool(_WANTS_EVENT.search(_ON_KEY.sub("", purpose)))


def _unasked(tree, purpose, allOfThem=False):
	"""The events and key commands in the code, as (events, scripts): all of them, or only those that the
	request did not ask for."""
	events = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name.startswith("event_")]
	scripts = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name.startswith("script_")]
	if allOfThem:
		return [n.name for n in events], [n.name for n in scripts]
	return ([] if _wantsEvent(purpose) else events), ([] if _WANTS_KEY.search(purpose) else scripts)


def salvage(source):
	"""A file that was cut off in the middle, because the model went on too long, is cut back to its last line
	that leaves a complete program. Nothing is changed if the file is complete or cannot be saved this way."""
	try:
		ast.parse(source)
		return source
	except SyntaxError:
		pass
	lines = source.splitlines(keepends=True)
	for end in range(len(lines) - 1, 5, -1):
		candidate = "".join(lines[:end])
		try:
			tree = ast.parse(candidate)
		except SyntaxError:
			continue
		# Worth keeping only if the add-on's class, with something in it, is still there.
		if any(isinstance(n, ast.ClassDef) and n.name == "GlobalPlugin" and any(
				isinstance(f, ast.FunctionDef) for f in n.body) for n in tree.body):
			return candidate
		break
	return source


def tidy(source, purpose, facts=""):
	"""Correct by plain rules what needs no model: take out events and key commands the request did not ask
	for, write a control's kind the way NVDA needs it, and limit the add-on to the program the request names. A small model keeps what it once wrote however often
	it is told, so code does this. Returns the source, changed or not; code that would be left empty is not
	touched, so that the coder is told instead."""
	source = salvage(source)
	try:
		tree = ast.parse(source)
	except SyntaxError:
		return source
	lines = source.splitlines(keepends=True)
	events, scripts = _unasked(tree, purpose)
	total = len(_unasked(tree, purpose, allOfThem=True)[0]) + len(_unasked(tree, purpose, allOfThem=True)[1])
	remove = events + scripts
	if remove and len(remove) < total:
		for node in sorted(remove, key=lambda n: -n.lineno):
			first = min([d.lineno for d in node.decorator_list] + [node.lineno])
			del lines[first - 1:node.end_lineno]
		source = "".join(lines)
		try:
			tree = ast.parse(source)
		except SyntaxError:
			return "".join(source)
		lines = source.splitlines(keepends=True)
	source = _dropEventDecorators(fixRoles(fixNames(source)))
	program = _programAsked(purpose, facts)
	if program and program.lower() not in _limits(source):
		source = _limitTo(source, program)
	source = _addImports(_passEventsOn(source))
	# A field of a window without a name gets its label (claw/accessible.py; the owner, 2026-12-23: "this goes for nvda-addon writing, too").
	return accessible.labelled(source) or source


# Names of a control's or a program's title that small models make up, and what NVDA has. Measured with Qwen3.5 9B on
# 2026-11-19 (tests/live_codeplan.py): "say the title of the window" was written as obj.appModule.windowTitle, both
# as one piece and in pieces, and as api.getForegroundObject().title. NVDA has neither: a window's title is the
# name of the window in front, and a control's is its name.
_APP_TITLE = re.compile(r"\b(?:\w+(?:\(\))?\.)+appModule\.(?:windowTitle|title)\b")
_MADE_UP_NAME = re.compile(
	r"\b(?P<root>api\.get(?:Focus|Foreground|Navigator)Object\(\)|obj|focus|fg|window|win|foreground|fore|nav|control)"
	r"\.(?:title|windowTitle|caption|label|text_name)\b")


# Measured with Qwen2.5 Coder 1.5B the same day: controlTypes.Role.PROGRESS_BAR, which NVDA writes PROGRESSBAR, and
# datetime.now() where the module datetime is imported, which has no now.
# A kind of control written with an underscore or in another case than NVDA's: Role.CHECK_BOX, Role.checkBox (Qwen3 14B
# wrote controlTypes.Role.checkBox on 2026-12-01; NVDA 2026.3.1 has Role.CHECKBOX, controlTypes/role.py).
_ROLE_NAME = re.compile(r"\bcontrolTypes\.Role\.([A-Za-z][A-Za-z0-9_]*)\b")
# A control's states are its states, a set (NVDAObjects/__init__.py of NVDA 2026.3.1, _get_states); it has no state. Qwen3
# 14B wrote "controlTypes.State.CHECKED in self.state" on 2026-12-01, which raises and so says nothing.
_STATE_OF = re.compile(r"(\bcontrolTypes\.State\.\w+\s+(?:not\s+)?in\s+[\w.()]+?)\.state\b(?![\w(])")
# What is on the clipboard is api.getClipData() (api.py of NVDA 2026.3.1); NVDA has no module clipboard, and api has no
# other function that gets it. Qwen3 14B wrote clipboard.getClipboardData() and api.getClipBoardText() on 2026-12-01.
_CLIPBOARD = re.compile(r"(?<![\w.])(?:api\.(?:get_?clip_?board\w*|getClip(?!Data\b)\w*)|(?P<module>clipboard)\.(?:get\w*|paste|read\w*))"
	r"\(\s*\)", re.IGNORECASE)
_CLIPBOARD_NAMED = re.compile(r"^\s*clipboard\s*=|\bas\s+clipboard\b|\bfor\s+clipboard\b|\bdef\s+\w+\([^)]*\bclipboard\b", re.MULTILINE)
# NVDA's controls have no window: the window in front is api.getForegroundObject() (api.py of NVDA 2026.3.1; NVDAObjects
# have windowHandle, windowText and windowClassName, no window). Qwen3 14B wrote obj.window.name for "the title of the
# window in front" on 2026-12-01.
_WINDOW_OF = re.compile(r"(?<![\w.])(?:api\.get(?:Focus|Navigator|Foreground)Object\(\)|obj|focus|self|fg|nav|control)\.window"
	r"(?P<name>\.(?:name|title|windowTitle|label))?\b(?![\w(])(?!\s*=[^=])")
# The names of a control as an add-on's lines write it.
_CONTROL = r"(?:api\.get(?:Focus|Navigator|Foreground)Object\(\)|obj|self|focus|nav|control|fg)"
# NVDA's states (controlTypes/state.py of NVDA 2026.3.1), and the words people use for those a line compares with a word.
_STATE_NAMES = frozenset((
	"UNAVAILABLE FOCUSED SELECTED BUSY PRESSED CHECKED HALFCHECKED READONLY EXPANDED COLLAPSED INVISIBLE VISITED LINKED "
	"HASPOPUP PROTECTED REQUIRED DEFUNCT INVALID_ENTRY MODAL AUTOCOMPLETE MULTILINE ICONIFIED OFFSCREEN SELECTABLE "
	"FOCUSABLE CLICKABLE EDITABLE CHECKABLE DRAGGABLE DRAGGING DROPTARGET SORTED SORTED_ASCENDING SORTED_DESCENDING "
	"HASLONGDESC PINNED HASFORMULA HASCOMMENT OBSCURED CROPPED OVERFLOWING UNLOCKED HAS_ARIA_DETAILS HASNOTE INDETERMINATE "
	"HALF_PRESSED ON HASPOPUP_DIALOG HASPOPUP_GRID HASPOPUP_LIST HASPOPUP_TREE INTERNAL_LINK MULTISELECTABLE").split())
# (the word, NVDA's state, whether the control has it when the word is said)
_STATE_WORDS = {"checked": ("CHECKED", True), "unchecked": ("CHECKED", False), "not checked": ("CHECKED", False),
	"pressed": ("PRESSED", True), "not pressed": ("PRESSED", False), "selected": ("SELECTED", True),
	"unselected": ("SELECTED", False), "not selected": ("SELECTED", False), "expanded": ("EXPANDED", True),
	"collapsed": ("COLLAPSED", True), "focused": ("FOCUSED", True), "busy": ("BUSY", True),
	"disabled": ("UNAVAILABLE", True), "unavailable": ("UNAVAILABLE", True), "enabled": ("UNAVAILABLE", False),
	"read only": ("READONLY", True), "readonly": ("READONLY", True), "visited": ("VISITED", True),
	"required": ("REQUIRED", True), "invisible": ("INVISIBLE", True)}
# A state compared with a word, or tested as a bit (Qwen3.5 4B wrote self.state == "checked", Qwen3 14B
# self.state & controlTypes.State.CHECKED, on 2026-12-01): a control's states are a set to look in.
_STATE_SAID = re.compile(rf"(?<![\w.])(?P<root>{_CONTROL})\.states?\s*(?P<op>==|!=)\s*(?P<q>['\"])(?P<word>[A-Za-z ]+)(?P=q)")
_STATE_BIT = re.compile(rf"(?<![\w.])(?P<root>{_CONTROL})\.states?\s*&\s*(?P<state>controlTypes\.State\.\w+)"
	rf"|(?P<state2>controlTypes\.State\.\w+)\s*&\s*(?P<root2>{_CONTROL})\.states?\b")
# NVDAObjects have no ariaLabel: what a web page's aria-label gives is the control's name (NVDA 2026.3.1 reads it into
# name, NVDAObjects/IAccessible/MSHTML.py). Qwen3.5 4B wrote self.ariaLabel for "its name" on 2026-12-01.
_ARIA_LABEL = re.compile(rf"(?<![\w.])(?P<root>{_CONTROL})\.aria_?[Ll]abel\b(?!\s*=[^=])")
# The window in front is api.getForegroundObject(); NVDA's api has no getActiveWindow and the like (api.py of NVDA
# 2026.3.1). Qwen3.5 4B wrote api.getActiveWindow() on 2026-12-01.
_ACTIVE_WINDOW = re.compile(r"\bapi\.get(?:Active|Current|Front|Top|Focused|Focus|Main)?Window(?:Object)?\(\s*\)")
# The old names of NVDA's kinds and states, kept by NVDA 2026.3.1 only as deprecated aliases, which it asks add-ons to
# write as Role and State (controlTypes/deprecatedAliases.py). Qwen3.5 4B wrote controlTypes.ROLE_WINDOW on 2026-12-01.
_OLD_NAME = re.compile(r"\bcontrolTypes\.(?P<kind>ROLE|STATE)_(?P<name>[A-Z][A-Z0-9_]*)\b")
# What api.getClipData() gives is the clipboard's text itself; Qwen3.5 4B used it as an object (.get('text'), ['text'],
# .getData()) on 2026-12-01.
_CLIP_VARIABLE = re.compile(r"^\s*(?P<name>[A-Za-z_]\w*)\s*=\s*api\.getClipData\(\)\s*$", re.MULTILINE)
# A control's name, value and description are text, not functions (NVDAObjects/__init__.py of NVDA 2026.3.1: _get_name,
# _get_value, _get_description). Qwen3.5 4B kept focusObj.name() in a repair on 2026-12-01, the very line NVDA said was
# "'str' object is not callable".
# The same for a control's facts that are true or false or a number (NVDAObjects/__init__.py: _get_hasFocus,
# _get_isFocusable, _get_isProtected, _get_isInForeground, _get_childCount): Qwen3.5 4B wrote self.hasFocus() in a class of
# toggle buttons on 2026-12-01 (VC_SET=frames4), and NVDA would say "'bool' object is not callable".
_CALLED_TEXT = re.compile(r"(?<=[\w)\]])\.(?P<name>name|value|description|roleText|windowText|hasFocus|isFocusable|isProtected"
	r"|isInForeground|childCount)\(\s*\)")
# The last runs of 2026-12-01, on the corrected code: Qwen3.5 9B and Qwen2.5 Coder 1.5B wrote Role.LINK without its
# module (Role and State come from controlTypes alone, controlTypes/__init__.py of NVDA 2026.3.1); the 9B asked
# api.getClipData() for its text in one go, kept self.state in a variable and compared it, and looked for a kind inside a
# role; the 1.5B kept ui.speak (NVDA's ui has message, ui.py) and the 2B's pair wrote self.checked (NVDAObjects have no
# checked: their states).
_BARE_KIND = re.compile(r"(?<![\w.])(?P<kind>Role|State)\.(?P<name>[A-Z][A-Z0-9_]*)\b")
_STATE_ATTR = re.compile(rf"(?<![\w.])(?P<root>{_CONTROL})\.state\b(?!\s*=[^=])")
_STATE_IS = re.compile(rf"(?<![\w.])(?P<root>{_CONTROL})\.states\s*(?P<op>==|!=)\s*(?P<state>controlTypes\.State\.\w+)")
_STATE_VARIABLE = re.compile(rf"^\s*(?P<name>[A-Za-z_]\w*)\s*=\s*{_CONTROL}\.states\s*$", re.MULTILINE)
_KIND_IN_ROLE = re.compile(rf"controlTypes\.Role\.(?P<name>\w+)\s+in\s+(?P<root>{_CONTROL})\.role\b")
_UI_SPEAK = re.compile(r"\bui\.(?:speak|say|speakMessage|speakText)\(")
# A state asked of a control as if it were an attribute or a method of its own: NVDA's controls have only their states
# (NVDAObjects/__init__.py of NVDA 2026.3.1). Besides self.checked (the 2B's pair, above), Qwen3.5 4B wrote obj.expanded
# and control.isCheckState() on 2026-12-01 (tests/live_codeplan.py, VC_SET=frames4). Collapsed is left out: a text range's
# isCollapsed is real (NVDAObjects/window/edit.py and others).
_STATE_AS_ATTR = re.compile(rf"(?<![\w.])(?P<root>{_CONTROL})\.(?P<attr>(?:is|has)?(?P<word>checked|check(?:ed)?state|pressed|"
	r"selected|expanded|focused|busy))\b(?!\s*=[^=])(?P<call>\s*\(\s*\))?(?!\s*\()", re.IGNORECASE)
_STATE_OF_WORD = {"checkstate": "CHECKED", "checkedstate": "CHECKED"}
# The names NVDA 2026.3.1's controlTypes has (controlTypes/__init__.py: __all__, the submodules it imports, and the
# deprecated aliases of deprecatedAliases.py, whose ROLE_ and STATE_ names are written as Role and State above).
CONTROL_TYPES_NAMES = frozenset((
	"IsCurrent OutputReason processAndLabelStates Role silentRolesOnFocus silentValuesForRoles State STATES_SORTED "
	"DescriptionFrom TextAlign TextPosition transformRoleStates VerticalTextAlign formatFields isCurrent outputReason role "
	"state descriptionFrom roleAndStateSpecialCases deprecatedAliases roleLabels stateLabels negativeStateLabels "
	"processNegativeStates processPositiveStates").split())
# A state under a kind of NVDA's that does not exist, and a kind of control written without Role: Qwen3.5 9B wrote
# controlTypes.TreeNodeState.Expanded, controlTypes.CheckBox and controlTypes.Window on 2026-12-01 (VC_SET=frames4).
_MADE_UP_STATE = re.compile(r"\bcontrolTypes\.(?P<kind>(?!State\b)[A-Za-z]*States?)\.(?P<name>[A-Za-z][A-Za-z_]*)\b")
_UNDER_CONTROL_TYPES = re.compile(r"\bcontrolTypes\.(?P<name>[A-Za-z_]\w*)\b(?!\s*\()")
# NVDA's controls have no position: an item's place among the items of its list is positionInfo's indexInGroup, counted
# from 1 (NVDAObjects/IAccessible/__init__.py of NVDA 2026.3.1). Qwen3.5 9B wrote str(obj.position) for "its position in
# the list" on 2026-12-01 (VC_SET=frames4).
_POSITION = re.compile(rf"(?<![\w.])(?P<root>{_CONTROL})\.position(?:InGroup|InList)?\b(?!\s*[=(])")
_CLIP_CHAIN = re.compile(r"\bapi\.getClipData\(\)(?:\.(?:get|getData|getText|text|data|content)\(\s*(?:['\"]\w+['\"])?\s*\)"
	r"|\[\s*['\"]\w+['\"]\s*\])")


def _stateSaid(found):
	"""A control's state compared with a word, as NVDA asks it: is the state in the control's states."""
	known = _STATE_WORDS.get(" ".join(found.group("word").lower().split()))
	if known is None:
		return found.group(0)
	name, has = known
	inside = has == (found.group("op") == "==")
	return f"controlTypes.State.{name} {'in' if inside else 'not in'} {found.group('root')}.states"


def _oldName(found):
	from . import working
	name = found.group("name")
	if found.group("kind") == "ROLE":
		for role in (name, name.replace("_", "")):
			if working.knownRole(role):
				return f"controlTypes.Role.{role}"
		return found.group(0)
	return f"controlTypes.State.{name}" if name in _STATE_NAMES else found.group(0)


def _clipText(source):
	"""Lines where api.getClipData()'s text is used as an object, written with the text itself."""
	for found in _CLIP_VARIABLE.finditer(source):
		name = re.escape(found.group("name"))
		source = re.sub(rf"\b{name}\.(?:get|getData|getText|text|data|content)\(\s*(?:['\"]\w+['\"])?\s*\)", found.group("name"), source)
		source = re.sub(rf"\b{name}\[\s*['\"]\w+['\"]\s*\]", found.group("name"), source)
		source = re.sub(rf"\b{name}\.(?:text|data|content)\b(?!\s*[(=])", found.group("name"), source)
	return source
_DATETIME = re.compile(r"(?<![\w.])datetime\.(now|today|utcnow|fromtimestamp)\(")


def fixNames(source):
	"""Names NVDA and Python do not have, written as the names they have: a title or label of a control, a kind of
	control with an underscore or in a case NVDA does not write, a control's state for its states, the clipboard got
	another way than api.getClipData(), a control's window for the window in front, datetime's now on the module. Plain
	code corrects them, because a small model keeps what it once wrote however often it is told; Qwen3 14B, the model for
	hard cases, wrote the role, the state, the clipboard and the window ones on 2026-12-01."""
	from . import working
	source = _APP_TITLE.sub("api.getForegroundObject().name", source)
	source = _MADE_UP_NAME.sub(lambda found: found.group("root") + ".name", source)
	source = _ROLE_NAME.sub(lambda found: found.group(0) if working.knownRole(found.group(1))
		or not working.knownRole(found.group(1).replace("_", "").upper())
		else "controlTypes.Role." + found.group(1).replace("_", "").upper(), source)
	source = _OLD_NAME.sub(_oldName, source)
	source = _MADE_UP_STATE.sub(lambda found: f"controlTypes.State.{found.group('name').upper()}"
		if found.group("name").upper() in _STATE_NAMES else found.group(0), source)
	source = _UNDER_CONTROL_TYPES.sub(lambda found: found.group(0) if found.group("name") in CONTROL_TYPES_NAMES
		or found.group("name").startswith(("ROLE_", "STATE_")) or not working.knownRole(found.group("name").replace("_", "").upper())
		else "controlTypes.Role." + found.group("name").replace("_", "").upper(), source)
	for kind in ("Role", "State"):
		if not re.search(rf"\bimport\b[^\n]*\b{kind}\b|^\s*{kind}\s*=|\bclass\s+{kind}\b", source, re.MULTILINE):
			source = _BARE_KIND.sub(lambda found: f"controlTypes.{found.group(0)}" if found.group("kind") == kind
				else found.group(0), source)
	# An add-on that keeps a state or a checked of its own (self.state = ...) keeps them.
	if not re.search(r"\.state\s*=[^=]", source):
		source = _STATE_ATTR.sub(lambda found: found.group("root") + ".states", source)
	source = _STATE_OF.sub(lambda found: found.group(1) + ".states", source)
	source = _STATE_SAID.sub(_stateSaid, source)
	source = _STATE_BIT.sub(lambda found: f"{found.group('state') or found.group('state2')} in "
		f"{found.group('root') or found.group('root2')}.states", source)
	source = _STATE_IS.sub(lambda found: f"{found.group('state')} {'in' if found.group('op') == '==' else 'not in'} "
		f"{found.group('root')}.states", source)
	for found in list(_STATE_VARIABLE.finditer(source)):
		name = re.escape(found.group("name"))
		source = re.sub(rf"\b{name}\s*(==|!=)\s*(controlTypes\.State\.\w+)",
			lambda compared: f"{compared.group(2)} {'in' if compared.group(1) == '==' else 'not in'} {found.group('name')}", source)
	source = _KIND_IN_ROLE.sub(lambda found: f"{found.group('root')}.role == controlTypes.Role.{found.group('name')}", source)
	# An add-on that keeps such an attribute of its own (self.checked = True) keeps it.
	source = _STATE_AS_ATTR.sub(lambda found: found.group(0) if re.search(rf"\.{found.group('attr')}\s*=[^=]", source)
		else f"(controlTypes.State.{_STATE_OF_WORD.get(found.group('word').lower(), found.group('word').upper())} in "
		f"{found.group('root')}.states)", source)
	if not re.search(r"\.position(?:InGroup|InList)?\s*=[^=]", source):
		source = _POSITION.sub(lambda found: f"{found.group('root')}.positionInfo.get('indexInGroup')", source)
	source = _UI_SPEAK.sub("ui.message(", source)
	source = _CLIP_CHAIN.sub("api.getClipData()", source)
	source = _ARIA_LABEL.sub(lambda found: found.group("root") + ".name", source)
	source = _ACTIVE_WINDOW.sub("api.getForegroundObject()", source)
	source = _CALLED_TEXT.sub(lambda found: found.group(0) if re.search(rf"\bdef\s+{found.group('name')}\s*\(", source)
		else "." + found.group("name"), source)
	named = bool(_CLIPBOARD_NAMED.search(source))
	source = _CLIPBOARD.sub(lambda found: found.group(0) if found.group("module") and named else "api.getClipData()", source)
	source = _clipText(source)
	# An add-on that makes a window of its own (self.window = ...) keeps its own.
	if not re.search(r"\.window\s*=[^=]", source):
		source = _WINDOW_OF.sub(lambda found: "api.getForegroundObject()" + (".name" if found.group("name") else ""), source)
	if not re.search(r"^\s*from\s+datetime\s+import\b", source, re.MULTILINE):
		source = _DATETIME.sub(lambda found: f"datetime.datetime.{found.group(1)}(", source)
	return source


def _dropEventDecorators(source):
	"""NVDA finds an event of an add-on by its name alone (event_gainFocus and so on); a decorator on it is made up and
	stops the add-on from loading. Qwen3 14B wrote @eventHandler.registerEvent("event_valueChange") on 2026-11-19
	(tests/live_codeplan.py, VC_HARD). Plain code takes such a decorator off an event."""
	try:
		tree = ast.parse(source)
	except SyntaxError:
		return source
	lines = source.splitlines(keepends=True)
	drop = []
	for node in ast.walk(tree):
		if isinstance(node, ast.FunctionDef) and node.name.startswith("event_"):
			for decorator in node.decorator_list:
				drop.extend(range(decorator.lineno, decorator.end_lineno + 1))
	for lineno in sorted(set(drop), reverse=True):
		del lines[lineno - 1]
	return "".join(lines)


def fixRoles(source):
	"""obj.role == "link" never matches; NVDA's kinds are controlTypes.Role.LINK and so on. Plain code writes them
	the way NVDA needs them, and imports controlTypes."""
	try:
		tree = ast.parse(source)
	except SyntaxError:
		return source
	lines = source.splitlines(keepends=True)
	changes = []
	for node in ast.walk(tree):
		if not isinstance(node, ast.Compare):
			continue
		sides = [node.left] + list(node.comparators)
		if not any(getattr(side, "attr", "") == "role" for side in sides):
			continue
		for side in sides:
			if isinstance(side, ast.Constant) and isinstance(side.value, str) and side.lineno == side.end_lineno:
				role = _ROLES.get(side.value.lower().strip())
				if role:
					changes.append((side.lineno, side.col_offset, side.end_col_offset, f"controlTypes.Role.{role}"))
	for lineno, start, end, text in sorted(changes, reverse=True):
		line = lines[lineno - 1]
		lines[lineno - 1] = line[:start] + text + line[end:]
	source = "".join(lines)
	if changes and not re.search(r"^\s*import controlTypes\b", source, re.MULTILINE):
		source = "import controlTypes\n" + source
	return source


# NVDA's modules that add-ons use most, each imported by its own name.
_MODULES = ("ui", "api", "tones", "speech", "controlTypes", "config", "globalPluginHandler", "braille", "wx",
	"winUser", "mouseHandler", "textInfos", "scriptHandler")


def _passEventsOn(source):
	"""An event that forgets to pass the event on would silence NVDA for it: add nextHandler() at its end."""
	try:
		tree = ast.parse(source)
	except SyntaxError:
		return source
	lines = source.splitlines(keepends=True)
	inserts = []
	for node in ast.walk(tree):
		if (isinstance(node, ast.FunctionDef) and node.name.startswith("event_") and node.body
				and "nextHandler" in [a.arg for a in node.args.args]
				and not any(isinstance(c, ast.Call) and getattr(c.func, "id", "") == "nextHandler" for c in ast.walk(node))):
			indent = lines[node.body[0].lineno - 1][:node.body[0].col_offset]
			inserts.append((node.end_lineno, f"{indent}nextHandler()\n"))
	for at, line in sorted(inserts, reverse=True):
		if at <= len(lines) and not lines[at - 1].endswith("\n"):
			lines[at - 1] += "\n"
		lines[at:at] = [line]
	return "".join(lines)


def _addImports(source):
	"""Import the NVDA modules the code uses but forgot to import."""
	try:
		tree = ast.parse(source)
	except SyntaxError:
		return source
	imported = set()
	for node in ast.walk(tree):
		if isinstance(node, ast.Import):
			imported.update(alias.name.split(".")[0] for alias in node.names)
			imported.update(alias.asname for alias in node.names if alias.asname)
		elif isinstance(node, ast.ImportFrom):
			imported.add((node.module or "").split(".")[0])
			imported.update(alias.asname or alias.name for alias in node.names)
	used = {n.value.id for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)}
	missing = [f"import {module}\n" for module in _MODULES if module in used and module not in imported]
	if any(isinstance(n, ast.Name) and n.id == "script" for n in ast.walk(tree)) and "script" not in imported:
		missing.append("from scriptHandler import script\n")
	return "".join(missing) + source


_REVIEW_SCHEMA = {
	"type": "object",
	"properties": {"ok": {"type": "boolean"}, "problem": {"type": "string", "maxLength": 260}},
	"required": ["ok", "problem"],
}
_REVIEW_SYSTEM = (
	"You review a small NVDA screen reader add-on written by another model. Compare the code with what was asked. "
	"Say ok=true if the code would do what was asked. Say ok=false only for a real fault: it does something "
	"else, it misses a part, or it would raise an error. Name the fault in one sentence."
)
_FENCE = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.DOTALL)


def slug(name):
	"""A safe file and module name from any name."""
	text = re.sub(r"[^A-Za-z0-9]+", "_", str(name or "")).strip("_").lower()[:40]
	if not text or text[0].isdigit():
		text = "helper_" + text
	return text.rstrip("_")


def extractCode(text):
	"""The Python file from a model's answer."""
	blocks = _FENCE.findall(text or "")
	if blocks:
		return max(blocks, key=len).strip() + "\n"
	# No closing fence: the answer was cut off, or the model left the fences out.
	text = re.sub(r"^```(?:python|py)?\s*\n", "", (text or "").strip())
	return text.strip() + "\n"


def check(source):
	"""Problems that must be fixed before the code may run, as sentences a model can act on. Empty if none."""
	try:
		tree = ast.parse(source)
	except SyntaxError as e:
		return [f"Syntax error on line {e.lineno}: {e.msg}."]
	problems = []
	plugin = None
	for node in tree.body:
		if isinstance(node, ast.ClassDef) and node.name == "GlobalPlugin":
			plugin = node
	if plugin is None:
		problems.append("The file must define class GlobalPlugin(globalPluginHandler.GlobalPlugin).")
	elif not any(getattr(b, "attr", getattr(b, "id", "")) == "GlobalPlugin" for b in plugin.bases):
		problems.append("class GlobalPlugin must inherit from globalPluginHandler.GlobalPlugin.")
	# The methods of a class of NVDA's controls (an overlay class, chosen in chooseNVDAObjectOverlayClasses): NVDA calls
	# their events last, with no next handler, so they take what NVDA gives (eventHandler.py of NVDA 2026.3.1) and must
	# call the same event of super() for NVDA to do its own work (NVDAObjects/__init__.py).
	# Such a class is one put into clsList, or one made from another class than a plugin's; a class of its own with no
	# base (as the fixes add-on's FixRuntime) is a part of the plugin, and its events take a next handler.
	ofObjects = set()
	chosen = {node.args[-1].id for node in ast.walk(tree) if isinstance(node, ast.Call)
		and getattr(node.func, "attr", "") in ("insert", "append") and "clsList" in ast.unparse(node.func)
		and node.args and isinstance(node.args[-1], ast.Name)}
	for node in tree.body:
		bases = {getattr(b, "attr", getattr(b, "id", "")) for b in getattr(node, "bases", [])}
		if isinstance(node, ast.ClassDef) and node.name != "GlobalPlugin" and (
				node.name in chosen or (bases and not bases & {"GlobalPlugin", "AppModule", "object"})):
			for item in node.body:
				if isinstance(item, ast.FunctionDef) and item.name.startswith("event_"):
					ofObjects.add(item)
					args = [a.arg for a in item.args.args]
					calls = [c for c in ast.walk(item) if isinstance(c, ast.Call) and getattr(c.func, "attr", "") == item.name
						and isinstance(c.func.value, ast.Call) and getattr(c.func.value.func, "id", "") == "super"]
					if "nextHandler" in args:
						problems.append(f"{item.name} of the class {node.name} is called by NVDA with no next handler: it "
							f"takes (self) and calls super().{item.name}() at its end.")
					elif not calls:
						problems.append(f"{item.name} of the class {node.name} must call super().{item.name}() at its end, so "
							"that NVDA still does its own work.")
	imported = set()
	for node in ast.walk(tree):
		if isinstance(node, ast.Import):
			names = [alias.name for alias in node.names]
		elif isinstance(node, ast.ImportFrom):
			names = [node.module or ""]
		else:
			names = []
		for name in names:
			imported.add(name.split(".")[0])
			if name.split(".")[0] in FORBIDDEN_MODULES:
				problems.append(f"The module {name} is not allowed. Remove it.")
		if isinstance(node, ast.Call):
			fn = node.func
			if isinstance(fn, ast.Name) and fn.id in FORBIDDEN_CALLS:
				problems.append(f"{fn.id}() is not allowed. Remove it.")
			elif (isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and fn.value.id == "os"
					and (fn.attr in FORBIDDEN_OS or fn.attr.startswith(("exec", "spawn")))):
				problems.append(f"os.{fn.attr}() is not allowed. Remove it.")
		if isinstance(node, ast.FunctionDef):
			args = [a.arg for a in node.args.args]
			if node.name.startswith("event_") and node not in ofObjects:
				if "nextHandler" not in args:
					problems.append(f"{node.name} must take (self, obj, nextHandler).")
				elif not any(isinstance(c, ast.Call) and getattr(c.func, "id", "") == "nextHandler" for c in ast.walk(node)):
					problems.append(f"{node.name} must call nextHandler() at the end.")
			if node.name.startswith("script_") and args != ["self", "gesture"]:
				problems.append(f"{node.name} must take exactly (self, gesture).")
		if isinstance(node, ast.keyword) and node.arg == "gesture" and isinstance(node.value, ast.Constant):
			if not str(node.value.value).startswith(("kb:", "br(", "ts:")):
				problems.append(f"The gesture \"{node.value.value}\" must start with kb:, for example kb:NVDA+shift+k.")
	# Names used as modules but never imported are the commonest mistake of small models.
	used = {n.value.id for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)}
	for module in ("ui", "api", "tones", "speech", "controlTypes", "config", "globalPluginHandler", "braille", "wx",
			"winUser", "mouseHandler", "textInfos", "scriptHandler"):
		if module in used and module not in imported:
			problems.append(f"{module} is used but not imported. Add: import {module}")
	if any(isinstance(n, ast.Name) and n.id == "script" for n in ast.walk(tree)) and "scriptHandler" not in imported:
		problems.append("script is used but not imported. Add: from scriptHandler import script")
	return list(dict.fromkeys(problems))


def gestures(source):
	"""The key commands an add-on defines, as (keys, description)."""
	found = []
	try:
		tree = ast.parse(source)
	except SyntaxError:
		return found
	for node in ast.walk(tree):
		if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "script":
			keys = {k.arg: k.value.value for k in node.keywords if isinstance(k.value, ast.Constant)}
			if keys.get("gesture"):
				found.append((str(keys["gesture"]).replace("kb:", ""), str(keys.get("description", ""))))
		if isinstance(node, ast.ClassDef):
			# As an add-on for older versions of NVDA names its keys (claw/oldnvda.py).
			table = next((item.value for item in node.body if isinstance(item, ast.Assign) and getattr(item.targets[0], "id", "") == "__gestures" and isinstance(item.value, ast.Dict)), None)
			docs = {item.targets[0].value.id: item.value.value for item in node.body if isinstance(item, ast.Assign) and getattr(item.targets[0], "attr", "") == "__doc__"
				and isinstance(getattr(item.targets[0], "value", None), ast.Name) and isinstance(item.value, ast.Constant)}
			for key, name in zip(table.keys, table.values) if table is not None else ():
				if isinstance(key, ast.Constant) and isinstance(name, ast.Constant):
					found.append((str(key.value).replace("kb:", ""), str(docs.get(f"script_{name.value}", ""))))
	return found


def _writer(params):
	"""What the model that writes the code is called: "the model" when one model does both jobs."""
	return "model" if getattr(params, "oneModel", False) else "coder model"


def _generate(llm, role, user, params, purpose=""):
	# Who the add-on is for, the user's own instructions and language come with every writing and repair.
	answer = llm.text(
		role, prompts.coding(_SYSTEM, purpose, guided=guides.CODER_HEAD in user, given=user), user, maxTokens=params.codeTokens,
		reasoning=params.reasoning, temperature=0,
		code=True)
	return extractCode(answer)


def write(llm, task, purpose, facts, notes, params, coder, reviewer):
	"""Have the coder model write an add-on, fix what the check finds, and let the other model review it.
	facts: what is known about the user's situation. notes: knowledge about NVDA that fits the purpose.
	Returns the source. Raises ToolError if no version passes the check."""
	user = f"Write an NVDA add-on that does this: {uncut(purpose)}\n"
	if facts:
		user += f"What is known:\n{clip(facts, 900)}\n"
	if notes:
		user += f"Notes about NVDA that may help:\n{clip(notes, 1600)}\n"
	task.emit("detail", f"The {_writer(params)} is writing the add-on.")
	return _settle(llm, task, purpose, _generate(llm, coder, user, params, purpose), params, coder, reviewer, notes,
		facts)


def fix(llm, task, purpose, source, problems, notes, params, coder, reviewer, facts=""):
	"""Have the coder model debug an add-on that fails or does the wrong thing. problems say what went wrong:
	the error NVDA reported and where, and what the user says. Returns the corrected source, checked and
	reviewed like a new add-on. Raises ToolError if no version passes the check."""
	task.emit("detail", f"The {_writer(params)} is debugging the add-on: " + uncut(problems[0]))
	return _settle(llm, task, purpose, repair(llm, coder, purpose, source, problems, params, notes), params, coder,
		reviewer, notes, facts)


def rules():
	"""What every small add-on keeps to, for another writer than the coder model (Goose): the coder's own rules without how it answers."""
	return "Rules:\n" + _SYSTEM.split("Rules:\n", 1)[1].split("Example of a key command", 1)[0].strip()


def review(llm, task, purpose, source, params, reviewer):
	"""The other model reads an add-on that passed the checks against what was asked: the fault it found, or "". It only advises."""
	try:
		verdict = llm.json(
			reviewer, prompts.coding(_REVIEW_SYSTEM, purpose), f"Asked for: {uncut(purpose)}\nCode:\n{clip(source, reading.amount(reading.CODE))}",
			_REVIEW_SCHEMA, maxTokens=120, reasoning=params.reasoning)
	except LLMError:
		verdict = {"ok": True}
	fault = "" if verdict.get("ok") else " ".join(str(verdict.get("problem") or "").split())
	# With one model for both jobs, the review is that model reading its own code again.
	one = getattr(params, "oneModel", False)
	if fault:
		task.emit("talk", (
			f"The model read its own code again and found a fault: {fault}" if one
			else f"The reviewing model found a fault in the code: {fault}"))
	else:
		task.emit("talk", (
			"The model read its own code again: no fault found." if one
			else "The reviewing model checked the code: no fault found."))
	return fault


def _settle(llm, task, purpose, source, params, coder, reviewer, notes="", facts=""):
	"""Check the code, compare it with what was asked for, have the other model review it, and send it back to
	the coder until all three pass. The checks decide; the reviewing model only advises. If it still has a
	doubt when the tries are used up, code that passes every check is kept, and the doubt is told to the user
	(task.codeDoubt) before the add-on is turned on."""
	task.codeDoubt = ""
	doubt = ""
	reviews = params.codeReviews
	for attempt in range(params.codeRepairs + 1):
		task.check()
		source = tidy(source, purpose, facts)
		problems = check(source) or checkAgainst(source, purpose, facts)
		if not problems and source.count("\n") > MAX_LINES:
			problems = [f"The file is far too long for what was asked. Write it again in under {MAX_LINES // 2} lines."]
		if not problems and reviews > 0:
			reviews -= 1
			doubt = review(llm, task, purpose, source, params, reviewer)
			if doubt:
				problems = [doubt]
		if not problems:
			task.codeDoubt = doubt
			return source
		if attempt == params.codeRepairs:
			break
		task.emit("detail", "Fixing the code: " + " ".join(problems[:4]))
		source = repair(llm, coder, purpose, source, problems, params, notes)
	source = tidy(source, purpose, facts)
	left = check(source) or checkAgainst(source, purpose, facts)
	if not left and source.count("\n") <= MAX_LINES:
		task.codeDoubt = doubt
		return source
	if not left:
		left = ["It is far too long for what was asked."]
	raise ToolError(f"The {_writer(params)} could not write code that passes the checks: " + " ".join(left[:3]))


def repair(llm, role, purpose, source, problems, params, notes=""):
	"""Have the coder model fix its add-on. problems are sentences, or an error message from NVDA."""
	user = (
		f"This NVDA add-on should do this: {uncut(purpose)}\n```python\n{clip(source, reading.amount(reading.CODE))}\n```\n"
		"It has these problems:\n" + "\n".join(f"- {clip(p, 600)}" for p in problems[:6])
	)
	if notes:
		user += f"\nNotes about NVDA that may help:\n{clip(notes, 1200)}"
	user += "\nFind the cause, and write the whole corrected file."
	return _generate(llm, role, user, params, purpose)


# What an add-on reacts to, in plain words, by the name of the event in its code.
_EVENT_WORDS = {
	"gainFocus": "when the focus moves to another control",
	"loseFocus": "when a control loses the focus",
	"foreground": "when another window comes to the front",
	"nameChange": "when the name of a control changes",
	"valueChange": "when a value changes, such as a progress bar or a slider",
	"stateChange": "when a control's state changes, such as checked or pressed",
	"descriptionChange": "when the description of a control changes",
	"typedCharacter": "each time you type a character",
	"becomeNavigatorObject": "when you move with object navigation",
	"caret": "when the cursor moves in a text",
	"show": "when something appears on the screen",
	"alert": "when a program shows an alert",
	"liveRegionChange": "when a part of a page or window that updates itself changes",
	"UIA_notification": "when a program sends a notification to be announced",
}


def duration(ms):
	"""A number of milliseconds in plain words: "5 minutes", "1 hour and 30 minutes"."""
	seconds = int(round((ms or 0) / 1000))
	parts = []
	for size, word in ((86400, "day"), (3600, "hour"), (60, "minute"), (1, "second")):
		if seconds >= size:
			count, seconds = divmod(seconds, size)
			parts.append(f"{count} {word}{'s' if count != 1 else ''}")
	return " and ".join(parts) or "less than a second"


def every(ms):
	"""How often, in plain words: "every hour", "every 5 minutes"."""
	text = duration(ms)
	return "every " + (text[2:] if text.startswith("1 ") and " and " not in text else text)


def _timerFacts(tree):
	"""What the timers of an add-on do, read from its code: wx.PyTimer(method) and .Start(ms) or .Start(ms,
	oneShot=True); a time of day compared with time.localtime()'s hour and minute."""
	facts, clocks = [], set()
	made = {}
	for node in ast.walk(tree):
		if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Call)
				and getattr(node.value.func, "attr", "") in ("PyTimer", "Timer") and node.value.args):
			made[ast.unparse(node.targets[0])] = getattr(node.value.args[0], "attr", "")
		if (isinstance(node, ast.Compare) and isinstance(node.left, ast.Tuple)
				and [getattr(e, "attr", "") for e in node.left.elts] == ["tm_hour", "tm_min"]
				and node.comparators and isinstance(node.comparators[0], ast.Tuple)):
			values = [getattr(e, "value", None) for e in node.comparators[0].elts]
			if all(isinstance(v, int) for v in values):
				clocks.add(f"It acts by itself each day at {values[0]:02d}:{values[1]:02d}.")
	for node in ast.walk(tree):
		if not (isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "Start" and node.args
				and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, int)):
			continue
		owner = ast.unparse(node.func.value)
		# Only a timer's Start; plain code's own look at the clock is said as the time of day it compares.
		if owner not in made and "timer" not in owner.lower():
			continue
		if made.get(owner, "").startswith("_clock"):
			continue
		once = any(k.arg == "oneShot" and getattr(k.value, "value", False) for k in node.keywords)
		ms = node.args[0].value
		facts.append(f"It acts by itself once, {duration(ms)} after it starts." if once
			else f"It acts by itself {every(ms)}.")
	return facts + sorted(clocks)


def _settingsFacts(tree):
	"""A category an add-on adds to NVDA's settings, read from its code: the class it appends to categoryClasses, that
	class's title, its check boxes (wx.CheckBox(label=...)) and its labelled fields (addLabeledControl(label, ...))."""
	classes = {node.name: node for node in tree.body if isinstance(node, ast.ClassDef)}
	facts = []
	for node in ast.walk(tree):
		if not (isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "append" and node.args
				and "categoryClasses" in ast.unparse(node.func) and isinstance(node.args[0], ast.Name)):
			continue
		panel = classes.get(node.args[0].id)
		if panel is None:
			facts.append("It adds a category to NVDA's settings.")
			continue
		title = next((item.value.value for item in panel.body if isinstance(item, ast.Assign)
			and any(getattr(t, "id", "") == "title" for t in item.targets) and isinstance(item.value, ast.Constant)), "")
		controls = []
		for inner in ast.walk(panel):
			if not isinstance(inner, ast.Call):
				continue
			name = getattr(inner.func, "attr", getattr(inner.func, "id", ""))
			if name == "CheckBox":
				label = next((k.value.value for k in inner.keywords if k.arg == "label" and isinstance(k.value, ast.Constant)), "")
				controls.append((inner.lineno, f"a check box \"{uncut(label)}\"" if label else "a check box"))
			elif name == "addLabeledControl" and inner.args and isinstance(inner.args[0], ast.Constant):
				controls.append((inner.lineno, f"a field \"{uncut(str(inner.args[0].value).rstrip(':'))}\""))
		controls = [text for _line, text in sorted(controls)]
		facts.append((f"It adds the category \"{uncut(title)}\" to NVDA's settings" if title else
			"It adds a category to NVDA's settings") + (", with: " + "; ".join(controls) + "." if controls else "."))
	return facts


def describe(source):
	"""What an add-on does, as plain sentences found by checking its code, for someone who cannot read code.
	These are facts about the code, not the coder's claims: its keys, what it reacts to, the programs it
	names, and whether it speaks, beeps, presses keys or clicks."""
	try:
		tree = ast.parse(source)
	except SyntaxError:
		return []
	facts = []
	for keys, text in gestures(source):
		facts.append(f"It adds the key {keys}" + (f": {text.rstrip('.')}." if text else "."))
	for node in ast.walk(tree):
		if isinstance(node, ast.FunctionDef) and node.name.startswith("event_"):
			what = _EVENT_WORDS.get(node.name[6:], f"on NVDA's event {node.name[6:]}")
			facts.append(f"It acts by itself {what}.")
	facts += _timerFacts(tree)
	if any(isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "register"
			and "postNvdaStartup" in ast.unparse(node.func) for node in ast.walk(tree)):
		facts.append("It acts by itself once each time NVDA has started, from the next start of NVDA on.")
	for node in ast.walk(tree):
		# An item of NVDA's Tools menu: toolsMenu.Append(wx.ID_ANY, label).
		if (isinstance(node, ast.Call) and getattr(node.func, "attr", "") in ("Append", "Insert")
				and "toolsMenu" in ast.unparse(node.func)):
			labels = [arg.value for arg in node.args if isinstance(arg, ast.Constant) and isinstance(arg.value, str)]
			facts.append(f"It adds the item \"{uncut(labels[0])}\" to NVDA's Tools menu." if labels
				else "It adds an item to NVDA's Tools menu.")
	facts += _settingsFacts(tree)
	for node in ast.walk(tree):
		# A class of NVDA's controls, put in front of NVDA's own class for the controls its condition names.
		if isinstance(node, ast.FunctionDef) and node.name == "chooseNVDAObjectOverlayClasses":
			roles = sorted({n.attr.lower() for n in ast.walk(node) if isinstance(n, ast.Attribute)
				and getattr(n.value, "attr", "") == "Role"})
			facts.append("It changes how NVDA treats " + (", ".join(roles) + " controls" if roles else "some controls")
				+ ": it gives them a class of its own, with the keys and events above.")
	programs = set()
	for node in ast.walk(tree):
		if isinstance(node, ast.Compare) and any(getattr(side, "attr", "") == "appName"
				for side in [node.left] + list(node.comparators)):
			for side in [node.left] + list(node.comparators):
				if isinstance(side, ast.Constant) and isinstance(side.value, str):
					programs.add(side.value)
				for item in getattr(side, "elts", []):
					if isinstance(item, ast.Constant) and isinstance(item.value, str):
						programs.add(item.value)
	facts.append(
		f"It works only in: {', '.join(sorted(programs))}." if programs else "It is not limited to one program.")
	calls = set()
	said = []
	for node in ast.walk(tree):
		if isinstance(node, ast.Call):
			name = getattr(node.func, "attr", getattr(node.func, "id", ""))
			owner = getattr(getattr(node.func, "value", None), "id", "")
			calls.add((owner, name))
			if (owner, name) == ("ui", "message") and node.args and isinstance(node.args[0], ast.Constant):
				said.append(str(node.args[0].value))
	if said:
		facts.append("It can say: " + "; ".join(uncut(text) for text in said) + ".")
	elif ("ui", "message") in calls or any(owner == "speech" for owner, _n in calls):
		facts.append("It speaks.")
	if ("tones", "beep") in calls:
		facts.append("It beeps.")
	if any(name in ("send", "fromName") or owner == "keyboardHandler" for owner, name in calls) and "KeyboardInputGesture" in source:
		facts.append("It presses keys for you.")
	if any(owner in ("mouseHandler", "winUser") for owner, _n in calls):
		facts.append("It moves or clicks the mouse.")
	return list(dict.fromkeys(facts))


LAST_TESTED = "2026.3"


def packageName(name):
	"""The name NVDA knows an add-on of VisionClaw's by."""
	return "visionClaw_" + slug(name)


def installedText(name, why):
	"""Said after an add-on was turned on: that NVDA has it now, or why not (addoninstall.py)."""
	if not why:
		return "It is installed in NVDA: it works now, and NVDA's Add-on Store lists it after NVDA restarts."
	return (
		f"It works now, but it could not be installed in NVDA: {str(why).rstrip('.')}. So VisionClaw runs it itself each time NVDA starts. "
		f"To try again, say: install the add-on {name}.")


def whereText(name, where, on=True):
	"""Where an add-on is, for the list of what VisionClaw made. where: installed, waiting or own (addoninstall.py)."""
	return {
		"installed": "Installed in NVDA.", "waiting": "Installed in NVDA; its Add-on Store lists it after NVDA restarts.",
	}.get(where, ("Only VisionClaw runs it." if on else "It is not installed in NVDA.") + f" To have it in NVDA's Add-on Store, say: install the add-on {name}.")


class Store:
	"""Generated add-ons on disk: one folder each, with plugin.py and meta.json."""

	def __init__(self, folder):
		self.folder = folder

	def _dir(self, name):
		return os.path.join(self.folder, slug(name))

	def path(self, name):
		return os.path.join(self._dir(name), "plugin.py")

	def folderOf(self, name):
		return self._dir(name)

	def save(self, name, source, purpose="", enabled=True, repairs=0):
		"""repairs counts how often the add-on was corrected after failing in NVDA."""
		os.makedirs(self._dir(name), exist_ok=True)
		with open(self.path(name), "w", encoding="utf-8") as f:
			f.write(source)
		before = self.meta(name) or {}
		# A correction is saved under the add-on's short name; the name the user knows it by stays.
		title = before.get("title") if before and str(name) == slug(name) else ""
		meta = {"name": slug(name), "title": title or str(name), "purpose": purpose, "enabled": enabled,
			"created": time.time(), "repairs": repairs}
		# What NVDA has of it (addoninstall.py) stays known when its code changes.
		meta.update({key: before[key] for key in ("version", "installedIn", "minimum") if key in before})
		self._keep(name, meta)
		return meta

	def _keep(self, name, meta):
		with open(os.path.join(self._dir(name), "meta.json"), "w", encoding="utf-8") as f:
			json.dump(meta, f, indent=1)

	def note(self, name, **facts):
		"""Keep more about an add-on that is there."""
		meta = self.meta(name)
		if meta is not None:
			self._keep(name, {**meta, **facts})

	def meta(self, name):
		try:
			with open(os.path.join(self._dir(name), "meta.json"), encoding="utf-8") as f:
				return json.load(f)
		except (OSError, ValueError):
			return None

	def source(self, name):
		try:
			with open(self.path(name), encoding="utf-8") as f:
				return f.read()
		except OSError:
			return None

	def list(self):
		found = []
		try:
			names = sorted(os.listdir(self.folder))
		except OSError:
			return found
		for name in names:
			meta = self.meta(name)
			if meta and os.path.isfile(self.path(name)):
				found.append(meta)
		return found

	def setEnabled(self, name, enabled):
		meta = self.meta(name)
		if meta is None:
			return False
		meta["enabled"] = bool(enabled)
		self._keep(name, meta)
		return True

	def remove(self, name):
		folder = self._dir(name)
		if not os.path.isdir(folder):
			return False
		shutil.rmtree(os.path.join(folder, "__pycache__"), ignore_errors=True)
		for item in os.listdir(folder):
			if item in ("plugin.py", "meta.json") or item.endswith((".pyc", ".nvda-addon")):
				os.remove(os.path.join(folder, item))
		try:
			os.rmdir(folder)
		except OSError:
			pass
		return True

	def package(self, name, outFolder, lastTested=LAST_TESTED, version=""):
		"""Write a generated add-on as a normal .nvda-addon file that can be installed or shared."""
		meta, source = self.meta(name), self.source(name)
		if meta is None or source is None:
			return None
		ident = packageName(meta["name"])
		version = version or f"1.{max(int(meta.get('version') or 1) - 1, 0)}"

		def plain(text):
			# NVDA reads the manifest with ConfigObj, which would take %(word)s for a value to fill in.
			return " ".join(str(text).split()).replace('"', "'").replace("%(", "% (")
		summary = plain(meta.get("title") or meta["name"])
		description = plain(meta.get("purpose") or summary)
		manifest = (
			f"name = {ident}\nsummary = \"{summary}\"\ndescription = \"\"\"{description}\n"
			"Written by the VisionClaw add-on with a local AI model. Check it before sharing it.\"\"\"\n"
			f"author = \"VisionClaw\"\nversion = {version}\nminimumNVDAVersion = {meta.get('minimum') or '2024.1'}\n"
			f"lastTestedNVDAVersion = {lastTested}\n"
			# Linda loads only an add-on that says it is for Linux too.
			+ ("platforms = windows, linux\n" if host.LINUX else "")
		)
		os.makedirs(outFolder, exist_ok=True)
		out = os.path.join(outFolder, ident + ".nvda-addon")
		with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
			z.writestr("manifest.ini", manifest)
			z.writestr(f"globalPlugins/{ident}.py", source)
		return out
