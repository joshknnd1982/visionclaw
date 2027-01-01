# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the tools the models can use inside NVDA. Each tool is a small form and a function.
# The functions run on the task's worker thread; everything that touches NVDA is passed to NVDA's main thread.

import ctypes
import difflib
import html
import importlib
import inspect
import os
import re
import sys
import threading
import time

import addonHandler
import api
import config
import inputCore
import scriptHandler
import synthDriverHandler
import ui
import wx
from .vclog import log

from . import computertools, disktools, hardtools, languagetools, mousetools, net, nvdainfo, ocr, placetools, profiletools, webtools
from .claw import changes, commands, computer, debuglog, drivers, finder, fixes, gamepad, guides, helpfiles, inside, lookup, match, microaddons, offers, pointer, policy, profiles, prompts, training, web
from .claw import accessnotes, audit, codeplan, focus, guide, hardcase, naming, oldnvda, pictures, places, planning, readback, shapes, verify, working
from .claw.catalog import CODER, VISION
from .claw.llm import LLM, clip, uncut
from .claw.memory import score, wordList, words as wordsOf
from .claw.knowledge import Knowledge
from .claw.tools import ANSWER, FILE, PICTURE, PLACE, STATE, VERBATIM, WORDS, Registry, Tool, ToolError, notPossible
from .claw import shopping
from .claw import host
from .claw.skills import addonGuide, stepGuide
from .engine import EngineError, prepareImage

if host.LINUX:
	from .onlinux import gate, keys

addonHandler.initTranslation()

MAX_ITEMS_SHOWN = 45
MAX_FOUND = 6
CLICK_SETTLE_SECONDS = 0.7
# After keys are pressed or text is typed, NVDA is given this long to see where the focus went before it is read again.
KEYS_SETTLE_SECONDS = 0.4
# How long a key that opens a menu (Alt and a letter) may take to open it before the next key is pressed.
MENU_KEYS_SECONDS = 1.0
# How long a program may take to put copied or cut text on the clipboard, or to let go of it, before it is read back.
CLIPBOARD_SECONDS = 1.0
# Kinds of control whose selected text Control+C and Control+X copy; where nothing is selected there, nothing is copied.
_COPIES_FROM = ("EDITABLETEXT", "DOCUMENT", "RICHEDIT", "TERMINAL")
# Some commands speak a moment after they were run; what they say is waited for this long.
COMMAND_SETTLE_SECONDS = 0.6
# After an address is given to the browser: the shortest and longest wait for the page to be there.
WEB_SETTLE_SECONDS = 1.5
WEB_WAIT_SECONDS = 25
# In Linda: how long after going to another page the page is waited for before Linda is told where the focus is (webtools.findAgain).
PAGE_LOST_SECONDS = 3
# After Enter was pressed in a field of a web page: how long another page is waited for before the answer says that the
# same page is still there. A first number, not measured on a slow connection.
ENTER_WAIT_SECONDS = 6
# An add-on about something on screen is written with the vision model's view of the window.
_ABOUT_SCREEN = re.compile(
	r"\b(this|these|that(?=\s*(?:[.,;!?]|$))|current|focused|unlabell?ed|no name|button|window|program|app|game|screen|control)\b", re.IGNORECASE)
# The browser's own keys for moving between pages.
_PAGE_KEYS = {"back": "alt+leftArrow", "forward": "alt+rightArrow", "reload": "f5"}
_PAGE_DONE = {"back": "Went back", "forward": "Went forward", "reload": "Reloaded the page"}


def directionOf(part):
	"""Which way to go in the browser, from what the user said."""
	text = (part or "").lower()
	if re.search(r"reload|refresh", text):
		return "reload"
	return "forward" if re.search(r"forward|next page", text) else "back"


# Settings that are not for changing by a model: they can lock the user out, need a restart, or hold secrets.
_SKIP_SECTIONS = frozenset((
	"update", "addonStore", "development", "upgrade", "debugLog", "visionClaw", "remote", "automatedImageDescriptions",
))
_SKIP_KEYS = frozenset(("synth", "outputDevice", "display", "port", "language", "loggingLevel", "playErrorSound"))
# Extra words people use for a setting, so it is found by plain language.
_ALIASES = {
	"speech.rate": "speed fast faster slow slower quick quicker talk talking speaking tempo",
	"speech.pitch": "tone high higher low lower deep",
	"speech.volume": "loud louder quiet quieter soft softer sound level",
	"speech.voice": "speaker person male female accent",
	"speech.symbolLevel": "punctuation symbols level read commas periods",
	"keyboard.speakTypedCharacters": "echo typing letters keys characters typed say what I type",
	"keyboard.speakTypedWords": "echo typing words typed",
	"keyboard.speakCommandKeys": "echo command keys shortcuts",
	"keyboard.useCapsLockAsNVDAModifierKey": "caps lock nvda key modifier",
	"keyboard.keyboardLayout": "desktop laptop layout",
	"mouse.enableMouseTracking": "mouse follow pointer read under mouse",
	"mouse.audioCoordinatesOnMouseMove": "mouse beeps coordinates",
	"speech.autoLanguageSwitching": "language switch automatically",
	"speech.includeCLDR": "emoji emojis symbols descriptions",
	"presentation.reportTooltips": "tooltips hints",
	"presentation.reportHelpBalloons": "notifications balloons toasts",
	"presentation.progressBarUpdates.progressBarOutputMode": "progress bar beeps speak percent",
	"documentFormatting.reportSpellingErrors": "spelling mistakes errors",
	"documentFormatting.reportFontName": "font name",
	"documentFormatting.reportFontSize": "font size",
	"documentFormatting.reportHeadings": "headings",
	"documentFormatting.reportLinks": "links",
	"reviewCursor.followFocus": "review cursor follow focus",
	"virtualBuffers.autoSayAllOnPageLoad": "web page read automatically say all browse",
	"audio.audioDuckingMode": "ducking lower other sounds music volume while speaking",
	"speech.variant": "voice variant style",
	"speech.inflection": "intonation expressive monotone",
	"speech.rateBoost": "rate boost extra fast speed",
	"braille.tetherTo": "braille follow focus review cursor tether",
	"braille.showCursor": "braille cursor show",
	"braille.cursorBlink": "braille cursor blink",
	"braille.showMessages": "braille messages show",
	"braille.wordWrap": "braille word wrap avoid splitting words",
	"braille.readByParagraph": "braille paragraph",
	"braille.expandAtCursor": "braille computer braille expand cursor word",
	"speech.speakTypedCharacters": "echo",
}
_NAMED_VALUES = {"speech.symbolLevel": {"none": 0, "some": 100, "most": 200, "all": 300}}
_SYNTH_NUMBERS = ("rate", "pitch", "volume")
_TARGETS = ["window", "screen", "control"]
# After a switch of synthesizer or braille display, how long the user has to say that it works.
KEEP_SECONDS = 20
# NVDA commands that can take speech or NVDA itself away. The user is always asked first, and told how to undo it.
_RISKY_COMMANDS = {
	"speechMode": "This can turn NVDA's speech off. Running the same command again brings it back.",
	"quit": "This closes NVDA, so the computer stops talking until NVDA is started again.",
	"restart": "This restarts NVDA. Speech stops for a few seconds.",
	"toggleCurrentAppSleepMode": "This makes NVDA silent in the current program until it is run again there.",
}


def targetOf(part):
	"""What a request wants looked at, from its words: the whole screen, the focused control, or the window."""
	text = part.lower()
	if re.search(r"\b(screen|desktop|everything)\b", text):
		return "screen"
	if re.search(r"\b(this|the|focused|current) (button|control|icon|item|image|picture|photo|field)\b", text):
		return "control"
	return "window"


def onMain(fn, *args, timeout=20):
	"""Run fn on NVDA's main thread and return its result."""
	if wx.IsMainThread():
		return fn(*args)
	done = threading.Event()
	box = {}

	def run():
		try:
			box["value"] = fn(*args)
		except Exception as e:
			box["error"] = e
		done.set()

	# A request made in the VisionClaw chat writes nothing to the log on NVDA's main thread either (docs/PLAN-chatbot.md,
	# 4.7): its quiet block goes with what it hands over.
	wx.CallAfter(debuglog.carried(run))
	if not done.wait(timeout):
		raise ToolError("NVDA did not answer in time.")
	if "error" in box:
		raise box["error"]
	return box.get("value")


class _MOUSEINPUT(ctypes.Structure):
	_fields_ = [
		("dx", ctypes.c_long), ("dy", ctypes.c_long), ("mouseData", ctypes.c_ulong), ("dwFlags", ctypes.c_ulong),
		("time", ctypes.c_ulong), ("dwExtraInfo", ctypes.c_size_t),
	]


class _KEYBDINPUT(ctypes.Structure):
	_fields_ = [
		("wVk", ctypes.c_ushort), ("wScan", ctypes.c_ushort), ("dwFlags", ctypes.c_ulong), ("time", ctypes.c_ulong),
		("dwExtraInfo", ctypes.c_size_t),
	]


class _INPUTUNION(ctypes.Union):
	_fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT)]


class _INPUT(ctypes.Structure):
	_fields_ = [("type", ctypes.c_ulong), ("u", _INPUTUNION)]


_INPUT_KEYBOARD, _KEYEVENTF_KEYUP, _KEYEVENTF_UNICODE = 1, 0x0002, 0x0004


def unicodeInputs(text):
	"""The key events that type a text as characters, whatever the keyboard layout: for each character a key
	down and a key up carrying the character itself."""
	units = text.replace("\r\n", "\r").replace("\n", "\r").encode("utf-16-le")
	events = []
	for i in range(0, len(units), 2):
		code = units[i] | (units[i + 1] << 8)
		for flags in (_KEYEVENTF_UNICODE, _KEYEVENTF_UNICODE | _KEYEVENTF_KEYUP):
			event = _INPUT(type=_INPUT_KEYBOARD)
			event.u.ki = _KEYBDINPUT(wVk=0, wScan=code, dwFlags=flags, time=0, dwExtraInfo=0)
			events.append(event)
	return events


def todayText():
	"""Today's date from this computer's clock, written out so that it cannot be read as another day (paper.today, as it
	is written on a form that is only a picture): December 5, 2026. Tests put their own day in its place."""
	import datetime
	from .claw import paper
	now = datetime.date.today()
	return paper.today(now.year, now.month, now.day)


def typeUnicode(text):
	"""Type a text into the program in front, through Windows itself. This does not rely on any part of NVDA,
	which has moved its own typing function between versions."""
	if host.LINUX:
		keys.typeText(text)
		return
	events = unicodeInputs(text)
	if not events:
		return
	block = (_INPUT * len(events))(*events)
	sent = ctypes.windll.user32.SendInput(len(events), block, ctypes.sizeof(_INPUT))
	if sent != len(events):
		raise ToolError("Windows did not accept the typing. The program in front may not allow it.")


# Typing as key presses, and where Windows sends keys (fix 9 of 2026-11-24). Found inside NVDA that day: in Windows 11's
# Notepad, text typed as characters (VK_PACKET) reached nothing, though NVDA said the document had the focus. What was
# read on Microsoft Learn on 2026-11-24, and is used here: GetGUIThreadInfo and GUITHREADINFO (hwndActive, hwndFocus: "the
# window that has the keyboard focus"), GetWindowThreadProcessId, GetKeyboardLayout ("the active input locale
# identifier" of a thread), GetClassNameW, GetAsyncKeyState, VkKeyScanExW (low byte the virtual key, high byte the
# shift state: 1 Shift, 2 Control, 4 Alt, 8 Hankaku; -1 where no key gives the character), MapVirtualKeyExW
# (MAPVK_VK_TO_VSC, 0), KEYBDINPUT (wVk and wScan of a real key; KEYEVENTF_KEYUP 0x0002), and the virtual-key codes on
# "Virtual-Key Codes". NVDA itself types braille input as characters (braille/input/inputHandler.py, sendChars, of
# release-2026.3.1) and presses a key it emulates with keybd_event (keyboardHandler.py, KeyboardInputGesture.send).
# How long VisionClaw waits for the user's keys to be up and the keyboard focus to be back before it types.
READY_SECONDS = 2.0
# How long VisionClaw looks, at most, for typed text to show in the control before it says it did not.
TYPED_SECONDS = 1.0
# The user's keys that must be up before VisionClaw types: Enter, Space and Tab answer a question; Shift, Control, Alt and
# the Windows keys held down turn typed letters into commands.
_HELD_KEYS = {"Enter": 0x0D, "Space": 0x20, "Tab": 0x09, "Shift": 0x10, "Control": 0x11, "Alt": 0x12,
	"left Windows key": 0x5B, "right Windows key": 0x5C}
_VK_SHIFT = 0x10


class _GUITHREADINFO(ctypes.Structure):
	_fields_ = [
		("cbSize", ctypes.c_ulong), ("flags", ctypes.c_ulong), ("hwndActive", ctypes.c_void_p), ("hwndFocus", ctypes.c_void_p),
		("hwndCapture", ctypes.c_void_p), ("hwndMenuOwner", ctypes.c_void_p), ("hwndMoveSize", ctypes.c_void_p),
		("hwndCaret", ctypes.c_void_p), ("rcCaret", ctypes.c_long * 4),
	]


def _className(hwnd):
	buffer = ctypes.create_unicode_buffer(256)
	ctypes.windll.user32.GetClassNameW(ctypes.c_void_p(hwnd), buffer, 256)
	return buffer.value


def _held():
	"""Which of the user's keys are held down now, as Windows says. Only read."""
	if host.LINUX:
		return keys.held(_HELD_KEYS)
	return [name for name, code in _HELD_KEYS.items() if ctypes.windll.user32.GetAsyncKeyState(code) & 0x8000]


def keyboardFacts():
	"""Where Windows sends typed keys now, read from Windows itself and not from NVDA's view of it: the window in front,
	the window of its thread that has the keyboard focus, their classes, that thread's keyboard layout, and which of the
	user's keys are held down. Only read. {} where it cannot be read."""
	if host.LINUX:
		return keys.facts(_HELD_KEYS)
	try:
		user32 = ctypes.windll.user32
		user32.GetForegroundWindow.restype = ctypes.c_void_p
		front = user32.GetForegroundWindow() or 0
		thread = user32.GetWindowThreadProcessId(ctypes.c_void_p(front), None) if front else 0
		info = _GUITHREADINFO(cbSize=ctypes.sizeof(_GUITHREADINFO))
		focus = info.hwndFocus or 0 if thread and user32.GetGUIThreadInfo(thread, ctypes.byref(info)) else 0
		layout = ctypes.WINFUNCTYPE(ctypes.c_void_p, ctypes.c_ulong)(("GetKeyboardLayout", user32))(thread) or 0
		return {"front": int(front), "frontClass": _className(front) if front else "", "focus": int(focus),
			"focusClass": _className(focus) if focus else "", "layout": int(layout), "held": _held()}
	except Exception:
		return {}


def keysWhere(facts):
	"""Where Windows sends keys, in one line for VisionClaw's log."""
	if not facts:
		return "not read"
	return (f"window in front {facts.get('frontClass') or '?'} ({facts.get('front')}), keyboard focus "
		f"{facts.get('focusClass') or 'none'} ({facts.get('focus')}), keys held: {', '.join(facts.get('held') or ()) or 'none'}")


def readyToType(before, cancel=None, seconds=None):
	"""Wait until Windows will send typed keys where it did before the question: the user's keys are up, and the window
	in front and the window with the keyboard focus are the ones there were (or, where none was read, some window has the
	keyboard focus). At most READY_SECONDS; a stop ends it. Gives keyboardFacts() as they are at the end."""
	end = time.monotonic() + (READY_SECONDS if seconds is None else seconds)
	while True:
		now = keyboardFacts()
		if not now:
			return now
		back = not (before or {}).get("focus") or (now.get("front"), now.get("focus")) == (before.get("front"), before.get("focus"))
		if back and now.get("focus") and not now.get("held"):
			return now
		if time.monotonic() >= end or (cancel is not None and cancel.is_set()):
			debuglog.log("verify", f"Not ready to type after waiting: {keysWhere(now)}; before: {keysWhere(before)}.")
			return now
		time.sleep(0.05)


def keyPresses(text, layout=0, scanOf=None, mapOf=None):
	"""The key presses that type a text the way a keyboard does: (virtual key, scan code, down) for the key the keyboard
	layout has for each character, with Shift around it where the layout needs Shift. None where a character has no key,
	or needs Control or Alt (AltGr): then the text is not pressed as keys at all. scanOf and mapOf stand in for Windows in
	the tests."""
	if scanOf is None:
		scanFn = ctypes.WINFUNCTYPE(ctypes.c_short, ctypes.c_wchar, ctypes.c_void_p)(("VkKeyScanExW", ctypes.windll.user32))
		scanOf = lambda ch: scanFn(ch, layout)  # noqa: E731
	if mapOf is None:
		mapFn = ctypes.WINFUNCTYPE(ctypes.c_uint, ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p)(("MapVirtualKeyExW", ctypes.windll.user32))
		mapOf = lambda vk: mapFn(vk, 0, layout)  # noqa: E731
	presses = []
	for ch in text.replace("\r\n", "\r").replace("\n", "\r"):
		if ord(ch) > 0xFFFF:
			return None
		code = scanOf(ch)
		if code is None or code == -1 or code & 0xFFFF == 0xFFFF:
			return None
		vk, shift = code & 0xFF, (code >> 8) & 0xFF
		if shift & ~1:
			return None
		key = (vk, mapOf(vk))
		if shift:
			presses.append((_VK_SHIFT, mapOf(_VK_SHIFT), True))
		presses += [key + (True,), key + (False,)]
		if shift:
			presses.append((_VK_SHIFT, mapOf(_VK_SHIFT), False))
	return presses


def typeKeys(text, layout=0):
	"""Type a text as key presses through Windows itself. False where the keyboard layout has no plain key for one of
	its characters, and nothing is pressed then."""
	if host.LINUX:
		return False  # Linda has one way to type, and it presses the keys already (onlinux/keys.py)
	presses = keyPresses(text, layout)
	if not presses:
		return False
	events = []
	for vk, scan, down in presses:
		event = _INPUT(type=_INPUT_KEYBOARD)
		event.u.ki = _KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=0 if down else _KEYEVENTF_KEYUP, time=0, dwExtraInfo=0)
		events.append(event)
	block = (_INPUT * len(events))(*events)
	sent = ctypes.windll.user32.SendInput(len(events), block, ctypes.sizeof(_INPUT))
	if sent != len(events):
		raise ToolError("Windows did not accept the key presses. The program in front may not allow it.")
	return True


def pickItem(reference, items, prefer=()):
	"""Which item a model means. A number from the list, the item's full text ("Refund policy heading"), or its
	name. Where several items have the same name, one of the preferred kinds wins: a heading when moving
	there, a link or button when clicking."""
	wanted = " ".join(str(reference or "").lower().split())
	for i, item in enumerate(items):
		if item["text"].lower() == wanted:
			return i
	names = [item.get("plain") or item.get("name") or item["text"] for item in items]
	index = match.itemIndex(reference, names)
	if index is None:
		return match.itemIndex(reference, [item["text"] for item in items])
	if not wanted.isdigit():
		same = [i for i, name in enumerate(names) if match.plain(name) == match.plain(names[index])]
		for kind in prefer:
			for i in same:
				if items[i].get("kind") == kind:
					return i
	return index


def mentioned(asked, items):
	"""The names of the items that the user's own words mention, in the order they are said.
	"Drag the New Game button onto the Quit button" mentions New Game, then Quit. Where two names overlap,
	the longer is meant. A name shared by several items is given once."""
	said = f" {match.plain(asked)} "
	spans = []
	for item in items:
		name = match.plain(item.get("plain") or item.get("name") or item["text"])
		if len(name) < 2:
			continue
		at = said.find(f" {name} ")
		if at >= 0 and (at, at + len(name), name) not in spans:
			spans.append((at, at + len(name), name))
	spans.sort(key=lambda span: (span[0], -(span[1] - span[0])))
	names, end = [], -1
	for start, stop, name in spans:
		if start >= end:
			names.append(name)
			end = stop
	return names


def helperAction(part):
	"""What a program's hotkey is to do with its item, from the user's own words: hover over it, hold it down,
	read it, or click it in one of the three ways."""
	action = pointer.actionOf(part)
	if action == pointer.CLICK and re.search(r"\b(reads?|says?|speaks?|tells?|announces?)\b", (part or "").lower()):
		return "read"
	return action


def meant(asked, items, reference):
	"""What to look an item up by: the one item the user's own words name, if they name exactly one; otherwise
	what the model wrote. A person's words are more reliable than a small model's copy of them."""
	names = mentioned(asked, items) if asked else []
	return names[0] if len(names) == 1 else reference


def _safe(fn, default=None):
	try:
		return fn()
	except Exception:
		return default


def selectionFacts():
	"""(the kind of control that has the focus, its selected text) for Control+C and Control+X, or None where that cannot be
	read: a password field, browse mode, a control without text. Main thread."""
	focus = api.getFocusObject()
	role = getattr(_safe(lambda: focus.role), "name", "") or ""
	if role not in _COPIES_FROM or _safe(lambda: focus.isProtected, False) is True:
		return None
	interceptor = _safe(lambda: focus.treeInterceptor)
	if interceptor is not None and not _safe(lambda: interceptor.passThrough, True):
		return None
	try:
		import textInfos
		return role, str(focus.makeTextInfo(textInfos.POSITION_SELECTION).text or "")
	except Exception:
		return None


def clipboardText():
	"""The clipboard's text, read as NVDA reads it (api.getClipData, api.py of release-2026.3.1: its Unicode text, "" where
	it holds none; OSError while another program has it open). Main thread. Only compared (readback.clipText): never
	written to a log, never said. None where what came back is no text."""
	text = api.getClipData()
	return text if isinstance(text, str) else None


def _typedFacts(obj=None, whole=False):
	"""The control in focus, for looking again after typing (claw/readback.py): its value, the line at the caret, and
	whether it is a password field. A password field's text is never read (NVDA's NVDAObject.isProtected: the protected
	state or the role of a password edit, NVDAObjects/__init__.py of release-2026.3.1). Main thread.
	obj: another control than the one in focus, as a field of a web page before it is opened. whole: for a field, also
	"text", all the text of its own, and "selection", what is selected in it, where NVDA reads them (readback.fieldText,
	verify.allSelected). For a control without text of its own NVDA gives a stand-in text, its name, value and description
	(NVDAObjects.NVDAObjectTextInfo, whose text is the object's basicText; the same file and release): that is not what a
	field holds, and is left out."""
	focus = obj if obj is not None else api.getFocusObject()
	if _safe(lambda: focus.isProtected, False) is True:
		return {"value": "", "line": "", "protected": True}
	if whole:
		facts = _typedFacts(focus)
		try:
			import textInfos
			info = focus.makeTextInfo(textInfos.POSITION_ALL)
			if type(info).__name__ != "NVDAObjectTextInfo":
				facts["text"] = str(info.text or "")
				facts["selection"] = str(focus.makeTextInfo(textInfos.POSITION_SELECTION).text or "")
		except Exception:
			pass
		return facts
	line, readable = "", False
	try:
		import textInfos
		info = focus.makeTextInfo(textInfos.POSITION_CARET)
		info.expand(textInfos.UNIT_LINE)
		line, readable = str(info.text or ""), True
	except Exception:
		line, readable = "", False
	# readable: NVDA read the line at the caret, so a line that did not change is known not to have changed.
	return {"value": str(_safe(lambda: focus.value, "") or ""), "line": line, "protected": False, "readable": readable}


class Refused(Exception):
	"""VisionClaw will not do this, because it would leave the user without speech and braille. Not an error
	to retry: the step is finished, with nothing changed, and the reason is told to the user."""


class UserSaidNo(Exception):
	"""The user was asked and declined. Not an error: the step is finished, with nothing changed."""


# --- NVDA settings ---

class _Setting:
	def __init__(self, ident, label, kind, read, write, low=None, high=None, options=None):
		# Where the setting is in NVDA's configuration, as its sections and its key; None where that is not known.
		self.path = None
		self.id = ident
		self.label = label
		self.kind = kind  # "bool", "number", "option"
		self.read = read
		self.write = write
		self.low, self.high, self.options = low, high, options

	def shown(self, value=None):
		value = self.read() if value is None else value
		if self.kind == "bool":
			return "on" if value else "off"
		named = _NAMED_VALUES.get(self.id)
		if named:
			for name, number in named.items():
				if number == value:
					return name
		return str(value)

	def allowed(self):
		if self.kind == "bool":
			return "on or off"
		if self.kind == "number":
			return f"a number from {self.low} to {self.high}"
		return "one of: " + ", ".join(str(o) for o in self.options)

	def parse(self, raw):
		if self.kind == "bool":
			value = match.toBool(raw)
			if value is None:
				raise ValueError(f"\"{raw}\" is not allowed. Allowed: on or off.")
			return value
		if self.kind == "number":
			return match.toNumber(raw, self.read(), self.low, self.high)
		chosen = match.toOption(raw, self.options)
		return _NAMED_VALUES.get(self.id, {}).get(chosen, chosen)


def _confSetting(path, spec):
	"""A setting from NVDA's own configuration, or None if it is not a kind a model should change."""
	setting = _confSettingOf(path, spec)
	if setting is not None:
		setting.path = tuple(path)
	return setting


def _confSettingOf(path, spec):
	ident = ".".join(path)
	section, key = path[:-1], path[-1]

	def node():
		found = config.conf
		for name in section:
			found = found[name]
		return found

	def read():
		return node()[key]

	def write(value):
		node()[key] = value

	label = f"{match.label(section[-1])} {match.label(key)}"
	if ident in _NAMED_VALUES:
		return _Setting(ident, label, "option", read, write, options=list(_NAMED_VALUES[ident]))
	if spec.startswith("boolean"):
		return _Setting(ident, label, "bool", read, write)
	if spec.startswith("integer"):
		low, high = re.search(r"min\s*=\s*(-?\d+)", spec), re.search(r"max\s*=\s*(-?\d+)", spec)
		if not (low and high):
			return None
		return _Setting(ident, label, "number", read, write, int(low.group(1)), int(high.group(1)))
	if spec.startswith("option"):
		options = re.findall(r"[\"']([^\"']+)[\"']", spec.split("default")[0])
		return _Setting(ident, label, "option", read, write, options=options) if options else None
	return None


def _walkSpec(spec, path=()):
	for key, value in spec.items():
		if key.startswith("__") or key in _SKIP_KEYS or (not path and key in _SKIP_SECTIONS):
			continue
		if hasattr(value, "items"):
			if len(path) < 3:
				yield from _walkSpec(value, path + (key,))
		elif isinstance(value, str) and path:
			yield path + (key,), value


def _driverSettings(driver, prefix, label, section):
	"""Every setting a synthesizer or braille display driver offers, such as voice, variant, rate, pitch and
	whatever else that driver has. prefix starts the setting's id; section is where NVDA saves it."""
	found = []
	if driver is None:
		return found

	def save(name, value):
		setattr(driver, name, value)
		try:
			config.conf[section][driver.name][name] = value
		except Exception:
			log.debugWarning("VisionClaw: could not save the driver setting", exc_info=True)

	for setting in _safe(lambda: list(driver.supportedSettings), []) or []:
		name = _safe(lambda s=setting: s.id)
		if not name:
			continue
		ident, shown = f"{prefix}.{name}", f"{label} {match.label(name)}"
		kind = type(setting).__name__
		if kind == "NumericDriverSetting":
			found.append(_Setting(
				ident, shown, "number", lambda n=name: int(getattr(driver, n)), lambda v, n=name: save(n, v),
				_safe(lambda s=setting: int(s.minVal), 0), _safe(lambda s=setting: int(s.maxVal), 100),
			))
		elif kind == "BooleanDriverSetting":
			found.append(_Setting(ident, shown, "bool", lambda n=name: bool(getattr(driver, n)), lambda v, n=name: save(n, v)))
		else:
			choices = _safe(lambda n=name: getattr(driver, f"available{n[0].upper()}{n[1:]}s")) or {}
			if len(choices) < 2:
				continue
			names = {info.displayName: key for key, info in choices.items()}
			found.append(_Setting(
				ident, shown, "option",
				lambda n=name, names=names: next((d for d, k in names.items() if k == getattr(driver, n)), getattr(driver, n)),
				lambda v, n=name, names=names: save(n, names.get(v, v)), options=list(names)[:40],
			))
	for setting in found:
		setting.path = (section, _safe(lambda: driver.name) or "", setting.id.split(".", 1)[1])
	return found


def _synthSettings():
	import braille
	found = _driverSettings(synthDriverHandler.getSynth(), "speech", "speech", "speech")
	display = _safe(lambda: braille.handler.display)
	if display is not None and _safe(lambda: display.name) not in (None, "noBraille"):
		found += _driverSettings(display, "brailleDisplay", "braille display", "braille")
	return found


def allSettings():
	"""Every setting a model may change. Must be called on the main thread."""
	found = _synthSettings()
	for path, spec in _walkSpec(config.conf.spec):
		try:
			setting = _confSetting(path, spec)
			if setting is not None:
				setting.read()  # leaves out settings that do not exist on this version of NVDA
				found.append(setting)
		except Exception:
			continue
	return found


def settingWords(ident, label):
	"""The words a setting is known by: (those of its name, those people also use for it)."""
	return wordsOf(f"{label} {ident.replace('.', ' ')}"), wordsOf(_ALIASES.get(ident, ""))


def _findSettings(query):
	"""The settings a request is about, best first. A setting counts by how many of the request's words name
	it, not by what share of the request they are: a long sentence that says "pitch" once is about the pitch."""
	inOrder = wordList(query)
	asked = set(inOrder)
	scored = []
	for setting in allSettings():
		named, also = settingWords(setting.id, setting.label)
		matched = asked & (named | also)
		if matched:
			# Among equals, the setting named last wins: in "the voice pitch", the pitch is what is meant.
			last = max(i for i, word in enumerate(inOrder) if word in matched)
			scored.append((len(matched), len(asked & named), last, setting))
	scored.sort(key=lambda x: (-x[0], -x[1], -x[2]))
	return [
		f"{s.id}: {s.label}. Now: {s.shown()}. Allowed: {s.allowed()}." for _count, _named, _last, s in scored[:MAX_FOUND]
	]


# Words that only say what kind of setting something is: shared with the request, they say nothing about which setting.
# Found inside NVDA on 2026-12-01: "turn on dark mode." shared only "mode" with "highlight browse mode", and that setting
# was "changed" from on to on.
_SETTING_KIND_WORDS = frozenset(wordsOf("mode level option setting type kind on off enabled"))


def related(asked, ident, label):
	"""Whether a request says anything about a setting: a word that names it, not only one that says what kind of
	setting it is. Used to refuse changing a setting nobody asked about."""
	named, also = settingWords(ident, label)
	return bool((wordsOf(asked) - _SETTING_KIND_WORDS) & (named | also))


def _resolveSetting(ident):
	settings = allSettings()
	for setting in settings:
		if setting.id == ident:
			return setting
	index = match.best(str(ident).replace(".", " "), [s.id.replace(".", " ") for s in settings], least=0.85)
	if index is None:
		# A model sometimes copies the setting's name instead of its id: "speech: rate" for speech.rate.
		wanted = match.plain(str(ident))
		index = next((i for i, s in enumerate(settings) if match.plain(s.label) == wanted), None)
	return settings[index] if index is not None else None


# --- NVDA commands ---

class _Command:
	"""One NVDA command, as plain facts: its id, the script behind it and the class that has it, what NVDA
	says it does, its keys as shown to the user, and its keys as NVDA writes them."""

	def __init__(self, ident, scriptName, cls, description, category, keys, gestures, documented=True):
		self.id = ident
		self.scriptName = scriptName
		self.cls = cls
		self.description = " ".join(str(description or "").split())
		self.category = str(category or "")
		self.keys = keys
		self.gestures = gestures
		self.documented = documented

	@property
	def source(self):
		"""Where the command comes from, like globalCommands or an add-on's module."""
		return getattr(self.cls, "__module__", "") or ""

	def line(self):
		"""The command as shown to a model and to the user: its id, what it does, its keys."""
		what = self.description or f"A command without a description, in {self.source or 'NVDA'}"
		keys = " or ".join(self.keys) if self.keys else "no key assigned"
		return f"{self.id}: {uncut(what).rstrip('.')}. Keys: {keys}."


def _shownKeys(gestures, layout):
	"""The keyboard keys among a command's gestures: (as shown to the user, as NVDA writes them)."""
	shown, raw = [], []
	for gesture in gestures:
		if not (gesture.startswith("kb:") or gesture.startswith(f"kb({layout}):")):
			continue
		text = _safe(lambda g=gesture: inputCore.getDisplayTextForGestureIdentifier(g)[1])
		if text and text not in shown:
			shown.append(text)
			raw.append(gesture)
	return shown, raw


def _scriptObjects():
	"""The live objects that have commands where the user is now, in the order NVDA asks them."""
	import globalCommands
	import globalPluginHandler
	focus = api.getFocusObject()
	found = list(globalPluginHandler.runningPlugins)
	found += [_safe(lambda: focus.appModule), _safe(lambda: focus.treeInterceptor), focus]
	found += list(reversed(_safe(api.getFocusAncestors, []) or []))
	found = [obj for obj in found if obj is not None]
	# NVDA's own commands are always the last, whatever else is there.
	return found + [globalCommands.commands]


def _undocumented(known, layout):
	"""Commands that NVDA does not list anywhere, because they were given no description: every script of the
	objects in use that is not known yet. They can be found and run like the others."""
	found = []
	above = {id(ancestor) for ancestor in (_safe(api.getFocusAncestors, []) or [])}
	for obj in _scriptObjects():
		byScript = {}
		for gesture, script in (_safe(lambda o=obj: dict(o._gestureMap), {}) or {}).items():
			byScript.setdefault(getattr(script, "__func__", script), []).append(gesture)
		for cls in type(obj).__mro__:
			for name, script in list(vars(cls).items()):
				if not name.startswith("script_") or not callable(script) or name[7:] in known:
					continue
				if id(obj) in above and not getattr(script, "canPropagate", False):
					continue  # as in NVDA: what contains the focus only lends the commands made for that
				known.add(name[7:])
				keys, raw = _shownKeys(byScript.get(script, []), layout)
				found.append(_Command(
					name[7:], name[7:], cls, getattr(script, "__doc__", "") or "", "", keys, raw, documented=False))
	return found


def _commands():
	"""Every command NVDA has where the user is now, with its keys: those NVDA lists, then those it does not
	list because they have no description. Must be called on the main thread."""
	focus = api.getFocusObject()
	mappings = inputCore.manager.getAllGestureMappings(obj=focus, ancestors=api.getFocusAncestors())
	layout = _safe(lambda: config.conf["keyboard"]["keyboardLayout"], "desktop")
	found, used = [], {}
	for category, scripts in mappings.items():
		for _name, info in scripts.items():
			keys, raw = _shownKeys(info.gestures, layout)
			ident = info.scriptName
			used[ident] = used.get(ident, 0) + 1
			if used[ident] > 1:
				ident = f"{ident}{used[ident]}"
			found.append(_Command(ident, info.scriptName, info.cls, info.displayName, category, keys, raw))
	try:
		found += _undocumented(set(used), layout)
	except Exception:
		log.debugWarning("VisionClaw: the commands without a description could not be listed", exc_info=True)
	return found


def _driverState():
	"""The speech synthesizer and braille display in use, and those installed, as (name, description) pairs."""
	import braille
	synth = synthDriverHandler.getSynth()
	display = _safe(lambda: braille.handler.display)
	return {
		drivers.SYNTH: (_safe(lambda: synth.name), _safe(lambda: synth.description) or _safe(lambda: synth.name)),
		drivers.DISPLAY: (_safe(lambda: display.name), _safe(lambda: display.description) or _safe(lambda: display.name)),
		"installed": {
			drivers.SYNTH: [(n, d) for n, d in (_safe(synthDriverHandler.getSynthList, []) or [])],
			drivers.DISPLAY: [(n, d) for n, d in (_safe(lambda: braille.getDisplayList(), []) or [])],
		},
	}


def _setDriver(kind, name):
	"""Switch the speech synthesizer or the braille display. True only if it is really in use afterwards."""
	import braille
	try:
		if kind == drivers.SYNTH:
			synthDriverHandler.setSynth(name)
			return synthDriverHandler.getSynth().name == name
		braille.handler.setDisplayByName(name)
		return braille.handler.display.name == name
	except Exception:
		log.warning(f"VisionClaw: could not switch the {kind} to {name}", exc_info=True)
		return False


def _commandTarget(cls):
	"""The live object a command belongs to: NVDA's own commands first, then the add-ons, the program, the
	page, the focused control, and what contains it."""
	objects = _scriptObjects()
	for candidate in objects[-1:] + objects[:-1]:
		if isinstance(candidate, cls):
			return candidate
	return None


_MODIFIER_KEYS = frozenset((
	"nvda", "control", "shift", "alt", "windows", "leftcontrol", "rightcontrol", "leftshift", "rightshift",
	"leftalt", "rightalt", "leftwindows", "rightwindows",
))


def keyGesture(identifier):
	"""A key press made from the way NVDA writes a key: kb:NVDA+control+downArrow, or kb(laptop):NVDA+shift+s.
	NVDA keeps the parts of a key in the order of the alphabet, so the keys that are held are put first again
	and the key that is pressed last. Raises LookupError or ValueError when NVDA does not know a key."""
	from keyboardHandler import KeyboardInputGesture
	parts = identifier.split(":", 1)[1].split("+")
	held = [part for part in parts if part.lower() in _MODIFIER_KEYS]
	pressed = [part for part in parts if part.lower() not in _MODIFIER_KEYS]
	return KeyboardInputGesture.fromName("+".join(held + pressed if pressed else parts))


def noKeyGesture(name, script):
	"""What stands in for a key press when a command is run that has no key, or whose key NVDA cannot make.
	NVDA asks every command's key press a few things before it runs the command; without one it fails."""
	base = getattr(inputCore, "InputGesture", object)

	class NoKeys(base):
		wasInSayAll = False
		isModifier = False
		bypassInputHelp = True
		reportInInputHelp = False

		def _get_identifiers(self):
			return ()

		def _get_normalizedIdentifiers(self):
			return ()

		def _get_displayName(self):
			return name

		def _get_script(self):
			return script

		def send(self):
			pass

	gesture = NoKeys()
	if "displayName" not in vars(NoKeys):
		# NVDA makes properties of the _get_ methods above. Where that did not happen, they are set by hand.
		gesture.identifiers, gesture.normalizedIdentifiers, gesture.displayName, gesture.script = (), (), name, script
	return gesture


def _commandParts(command):
	"""What is needed to run a command: (the script, the key press handed to it). The script is None for a
	command that is nothing but another key."""
	gesture = None
	for identifier in command.gestures:
		try:
			gesture = keyGesture(identifier)
			break
		except Exception:
			debuglog.detail("command", f"NVDA made no key press from {identifier} for {command.id}")
	if command.scriptName.startswith("kb:"):
		# A command that only presses another key: that key is pressed.
		try:
			return None, keyGesture(command.scriptName)
		except Exception:
			raise ToolError(f"The command {command.id} presses a key that NVDA does not know.")
	target = _commandTarget(command.cls)
	script = getattr(target, "script_" + command.scriptName, None) if target is not None else None
	if script is None:
		raise ToolError(f"The command {command.id} cannot be used where the user is now.")
	if gesture is None:
		gesture = noKeyGesture(command.description or command.id, script)
	return script, gesture


def _runCommand(command, wanted, heard):
	"""Run a command as if its key were pressed: once, or as often as wanted asks for, quickly, the way a
	person presses twice. wanted: the press counts whose result is wanted, lowest first. Returns the place in
	heard.texts from which what was said belongs to the answer. Must be called on the main thread."""
	script, gesture = _commandParts(command)
	debuglog.log("command", (
		f"Running {command.id} (script_{command.scriptName} of {command.source}), pressed {wanted[-1]} time(s), "
		f"wanted presses {wanted}, key press: {type(gesture).__name__} {_safe(lambda: gesture.displayName, '')!r}"))
	if script is None:
		gesture.send()
		return 0
	# So that the first press counts as a first press, whatever was pressed just before.
	clear = getattr(scriptHandler, "clearLastScript", None)
	if clear is not None:
		_safe(clear)
	first, start = wanted[0], 0
	for press in range(1, wanted[-1] + 1):
		if 1 < press <= first:
			# What the presses before said was not asked for: it is cut short, as when a person presses on.
			_safe(_cancelSpeech)
		if press == first:
			start = len(heard.texts)
		scriptHandler.executeScript(script, gesture)
		debuglog.detail("command", f"Press {press} of {command.id} done; NVDA has said so far: {heard.texts[start:]}")
	return start


def _cancelSpeech():
	import speech
	speech.cancelSpeech()


class _SpeechCapture:
	"""Collects what NVDA says for a moment, so a model can use what a command reported."""

	def __init__(self):
		self.texts = []
		self._filter = None

	def __enter__(self):
		try:
			from speech import extensions
			self._filter = getattr(extensions, "filter_speechSequence", None)
			if self._filter is not None:
				self._filter.register(self._collect)
		except Exception:
			self._filter = None
		return self

	def _collect(self, value):
		try:
			self.texts += [item for item in value if isinstance(item, str) and item.strip()]
		except Exception:
			pass
		return value

	def __exit__(self, *exc):
		if self._filter is not None:
			try:
				self._filter.unregister(self._collect)
			except Exception:
				pass


# --- What is on the screen ---

class Screen:
	"""Pictures and items of what the user is working with."""

	def __init__(self, plugin):
		self.plugin = plugin

	def where(self):
		"""(program name, window title, the window in front, the focused control). Main thread."""
		fg = api.getForegroundObject()
		focus = api.getFocusObject()
		return (verify.programOf(_safe(lambda: fg.appModule.appName), _safe(lambda: focus.appModule.appName)) or "?",
			_safe(lambda: fg.name) or "", fg, focus)

	def controlFacts(self):
		"""What NVDA knows about the focused control, in the terms add-on code uses to pick it out."""
		app, title, fg, focus = self.where()
		role = _safe(lambda: focus.role.name) or "UNKNOWN"
		lines = [
			f"The focused control: appName {app!r}, role controlTypes.Role.{role}, name {_safe(lambda: focus.name)!r}, "
			f"windowClassName {_safe(lambda: focus.windowClassName)!r}, windowControlID {_safe(lambda: focus.windowControlID)!r}.",
		]
		parent = _safe(lambda: focus.parent)
		if parent is not None:
			lines.append(
				f"Its parent: role controlTypes.Role.{_safe(lambda: parent.role.name) or 'UNKNOWN'}, "
				f"name {_safe(lambda: parent.name)!r}.")
		lines.append(f"The window in front: windowClassName {_safe(lambda: fg.windowClassName)!r}, title {title!r}.")
		return "\n".join(lines)

	def situation(self):
		app, title, fg, focus = self.where()
		role = _safe(lambda: focus.role.displayString) or ""
		name = _safe(lambda: focus.name) or "no name"
		# Where that is, in plain words, by plain code (claw/planning.py): the desktop, the taskbar, a dialog.
		where = planning.placeText(app, title, _safe(lambda: fg.windowClassName) or "")
		return f"Program: {app}. Window title: {title or 'none'}. Focused control: {role}, {name}." + (f" {where}" if where else "")

	def box(self, target):
		"""The screen rectangle of a target as (left, top, right, bottom), or None for the whole screen. Main thread."""
		if target == "screen":
			return None
		_app, _title, fg, focus = self.where()
		if target == "control":
			loc = _safe(lambda: focus.location)
			if loc and loc.width > 0 and loc.height > 0:
				return (loc.left, loc.top, loc.left + loc.width, loc.top + loc.height)
		loc = self.plugin.windowBox(fg)
		return (loc.left, loc.top, loc.left + loc.width, loc.top + loc.height)

	def picture(self, target):
		box = onMain(self.box, target)
		try:
			return self.plugin._grab(box), box
		except Exception as e:
			raise ToolError(f"The screen could not be captured: {e}")

	def items(self):
		"""What can be acted on where the user is. In a web page: its links, buttons and fields, as NVDA knows
		them. Anywhere else: the texts and icons of the window in front, read from its picture."""
		found = onMain(webtools.pageItems)
		if found is not None and found.items:
			return found
		from contentRecog import RecogImageInfo
		from . import overlay
		app, title, _fg, _focus = onMain(self.where)
		image, box = self.picture("window")
		lines = ocr.recognize(image)
		recognizer = overlay.OverlayRecognizer(self.plugin, app, live=False, underCurtain=False, title=title)
		info = RecogImageInfo.createFromRecognizer(box[0], box[1], box[2] - box[0], box[3] - box[1], recognizer)
		return recognizer._makeResult(image, lines, info)

	@staticmethod
	def names(result):
		return [item.get("plain") or item.get("name") or item["text"] for item in result.items]

	@staticmethod
	def click(result, item, action=pointer.CLICK, spot=None, keys=()):
		"""Click, double-click, right-click or point at an item. In a window this is done with the mouse in the
		middle of the item, and the mouse is put back. A web page item is worked the way NVDA does it: activated,
		or moved to, and for a right-click its context menu is opened with the Applications key. Main thread.
		What only the real mouse does is done with it on a web page too: a click with the middle button, three
		clicks, a click at a place on the item (spot, shares of its width and height) and a click with keys held
		down. Returns False when that was wanted and the item's place on the screen is not known."""
		if item.get("press"):
			item["press"](action)  # an icon or a window that is worked through its own program (onlinux/desk.py)
			return
		real = spot is not None or bool(keys) or action in (pointer.MIDDLE, pointer.TRIPLE)
		if real:
			point = Screen.pointOf(result, item, spot)
			if point is None:
				return False
			old = mousetools.position()
			with mousetools.keysDown(keys):
				mousetools.click(point[0], point[1], action)
			wx.CallLater(250, mousetools.moveTo, *old)
			return True
		if item.get("web") is not None:
			if action in (pointer.RIGHT, pointer.HOVER):
				webtools.moveTo(item)
				if action == pointer.RIGHT:
					from keyboardHandler import KeyboardInputGesture
					KeyboardInputGesture.fromName("applications").send()
			else:
				webtools.activate(item)
			return
		x, y = result.screenPoint(item)
		old = mousetools.position()
		mousetools.click(x, y, action)
		if action != pointer.HOVER:  # pointing at something means leaving the pointer there
			wx.CallLater(250, mousetools.moveTo, *old)

	@staticmethod
	def pointOf(result, item, spot=None):
		"""The middle of an item on the screen, for the mouse, or the place on it that spot gives as shares of
		its width and height; None when its place is not known. An item of a web page is brought into view
		first, and NVDA's reading position is put on it. Main thread."""
		if item.get("web") is None:
			box = item.get("box")
			if spot is None or not box:
				return result.screenPoint(item)
			info = result.imageInfo
			left, top = info.convertXToScreen(box[0]), info.convertYToScreen(box[1])
			right, bottom = info.convertXToScreen(box[2]), info.convertYToScreen(box[3])
		else:
			webtools.moveTo(item)
			obj = _safe(lambda: item["web"].obj)
			if obj is None:
				return None
			_safe(obj.scrollIntoView)
			loc = _safe(lambda: obj.location)
			if not loc or loc.width <= 0 or loc.height <= 0:
				return None
			left, top, right, bottom = loc.left, loc.top, loc.left + loc.width, loc.top + loc.height
		across, down = spot or (0.5, 0.5)
		return round(left + across * max(0, right - left - 1)), round(top + down * max(0, bottom - top - 1))


# --- Knowledge ---

def userGuideSections():
	"""NVDA's own user guide, as sections, so the models can read how NVDA works."""
	import documentationUtils
	path = documentationUtils.getDocFilePath("userGuide.html")
	if not path or not os.path.isfile(path):
		return []
	with open(path, encoding="utf-8", errors="replace") as f:
		page = f.read()
	# Each row of a table as a sentence, and no heading rows: see lookup.htmlSections.
	return [(title, body[:1500], "userGuide") for title, body in lookup.htmlSections(page)]


def _kindOf(thing):
	if inspect.ismodule(thing):
		return "a module"
	if inspect.isclass(thing):
		return "a class"
	if inspect.ismethod(thing):
		return "a method"
	if inspect.isroutine(thing):
		return "a function"
	return f"a value of the kind {type(thing).__name__}"


def _inspect(name):
	"""What a module, class, function or value of NVDA is: its kind, how it is called, its help text, what it
	has, and what it holds now. A function that only reports something and needs nothing (getFocusObject,
	isRunning) is called, so that what it gives back now can be said; nothing else is ever called.
	Must be called on the main thread."""
	parts = [p for p in re.split(r"[.\s]+", str(name).replace("()", "").strip()) if p]
	if not parts or not all(p.isidentifier() for p in parts):
		raise ToolError("Give a dotted name like api.getFocusObject or controlTypes.Role.")
	if parts[0] in microaddons.FORBIDDEN_MODULES:
		raise ToolError(f"{parts[0]} is not an NVDA module that add-ons may use.")
	found, rest = None, []
	for cut in range(len(parts), 0, -1):
		module = sys.modules.get(".".join(parts[:cut]))
		if module is None:
			try:
				module = importlib.import_module(".".join(parts[:cut]))
			except Exception:
				continue
		found, rest, path = module, parts[cut:], ".".join(parts[:cut])
		break
	if found is None:
		raise ToolError(f"NVDA has no module called {parts[0]}.")
	for attr in rest:
		if not hasattr(found, attr) and inside.reports(path.split(".")[-1], found):
			# "api.getFocusObject.name": what the function gives back now is looked into.
			found, path = found(), path + "()"
		if not hasattr(found, attr):
			raise ToolError(f"{path} has nothing called {attr}. It has: {_members(found)}")
		found, path = getattr(found, attr), f"{path}.{attr}"
	lines = [f"{path} is {_kindOf(found)}."]
	if callable(found):
		signature = inside.signature(found)
		if signature:
			lines.append(f"Call it as {path.split('.')[-1]}{signature}.")
	doc = inspect.getdoc(found) if (callable(found) or inspect.ismodule(found)) else None
	if doc:
		lines.append(uncut(doc))
	if inspect.ismodule(found) or inspect.isclass(found):
		lines.append("It has: " + _members(found))
	elif inside.reports(path.split(".")[-1], found):
		try:
			lines.append(f"Called now, it gives back: {inside.describe(found())}.")
		except Exception as e:
			lines.append(f"Calling it now did not work: {type(e).__name__}: {uncut(str(e))}.")
	elif not callable(found):
		lines.append(f"Now it holds: {inside.describe(found)}.")
	return "\n".join(lines)


_insideCache = {"count": -1, "entries": []}


def insideIndex():
	"""The list of everything inside the running NVDA and its add-ons. Made when first asked for, and again
	when modules were loaded since, as when an add-on or a program's module arrived."""
	loaded = dict(sys.modules)
	if _insideCache["count"] != len(loaded):
		started = time.monotonic()
		_insideCache["entries"] = inside.index(loaded)
		_insideCache["count"] = len(loaded)
		debuglog.log("inside", (
			f"Listed {len(_insideCache['entries'])} things in {len(loaded)} loaded modules "
			f"in {time.monotonic() - started:.1f} seconds"))
	return _insideCache["entries"]


# --- What NVDA knows about one object ---

FOCUS, NAVIGATOR, WINDOW, MOUSE, DESKTOP, PARENT = "focus", "navigator", "window", "mouse", "desktop", "parent"
OBJECTS = [FOCUS, NAVIGATOR, WINDOW, MOUSE, DESKTOP, PARENT]
_OBJECT_NAMES = {
	FOCUS: "The focused control", NAVIGATOR: "The navigator object", WINDOW: "The window in front",
	MOUSE: "What is under the mouse pointer", DESKTOP: "The desktop", PARENT: "What the focused control is inside of",
}
# Words of a request about an object that name no fact about it.
_OBJECT_WORDS = wordsOf(
	"everything all tell about control object focus focused navigator window this that info information fact facts "
	"detail details property properties nvda know knows have has what give show say report mouse pointer desktop "
	"parent current under item element button thing")


def objectOf(part):
	"""Which object a request is about, from its words."""
	said = (part or "").lower()
	if re.search(r"\bnavigator\b|\breview (cursor|position)\b", said):
		return NAVIGATOR
	if re.search(r"\b(mouse|pointer)\b", said):
		return MOUSE
	if re.search(r"\bdesktop\b", said):
		return DESKTOP
	if re.search(r"\b(parent|container|inside of|contains (it|this))\b", said):
		return PARENT
	if re.search(r"\b(window|foreground|dialog)\b", said) and not re.search(r"\bwindow (class|handle|control id)\b", said):
		return WINDOW
	return FOCUS


def _theObject(which):
	if which == NAVIGATOR:
		return api.getNavigatorObject()
	if which == WINDOW:
		return api.getForegroundObject()
	if which == MOUSE:
		return api.getMouseObject()
	if which == DESKTOP:
		return api.getDesktopObject()
	focus = api.getFocusObject()
	return _safe(lambda: focus.parent) if which == PARENT else focus


def objectFacts(obj):
	"""Everything NVDA knows about one object, as (what it is called, other words people use for it, the
	fact). Must be called on the main thread; never raises."""
	from . import deepquery
	known = deepquery.facts(obj)
	found = []

	def fact(label, also, value):
		value = " ".join(str(value or "").split())
		if value:
			found.append((label, also, value))

	fact("Name", "called label", known["name"] or "it has no name")
	fact("Kind", "role type", f"{known['roleText']} (controlTypes.Role.{known['role']})")
	fact("Value", "content shows", known["value"])
	fact("Description", "help", known["description"])
	fact("States", "state checked selected pressed expanded unavailable", ", ".join(
		state.lower().replace("_", " ") for state in known["states"]))
	fact("Keyboard shortcut", "key accelerator hotkey", known["shortcut"])
	box = known["box"]
	if box:
		fact("Position and size", "where location place coordinates big wide high width height pixels", (
			f"left {box[0]}, top {box[1]}, {box[2] - box[0]} wide, {box[3] - box[1]} high, in pixels"))
	place = _safe(lambda: obj.positionInfo) or {}
	if place.get("indexInGroup"):
		fact("Place among its neighbours", "index group level position number", (
			f"{place['indexInGroup']} of {place.get('similarItemsInGroup', 'an unknown number')}"
			+ (f", level {place['level']}" if place.get("level") else "")))
	fact("Program", "app application process", (
		f"{known['app']}, process id {_safe(lambda: obj.processID, 'unknown')}"))
	fact("Window class", "classname", known["windowClass"])
	fact("Window control id", "identifier", known["controlId"] or "")
	fact("Window handle", "hwnd", _safe(lambda: obj.windowHandle) or "")
	fact("Accessibility interface", "api automation uia iaccessible msaa", known["api"])
	fact("AT-SPI id" if host.LINUX else "UI Automation id", "automationid identifier", _safe(lambda: obj.accessibleId if host.LINUX else obj.UIAAutomationId) or "")
	fact("UI Automation class", "classname", _safe(lambda: obj.UIAElement.cachedClassName) or "")
	fact("Toolkit", "framework", known.get("framework", ""))
	fact("What it can do through " + ("AT-SPI" if host.LINUX else "UI Automation"), "patterns do", ", ".join(known.get("patterns", [])))
	fact("Actions", "do action press activate", ", ".join(known["actions"]))
	fact("On a web page it is", "web html tag attributes", ", ".join(f"{k} {v}" for k, v in known.get("web", {}).items()))
	fact("Text drawn in it", "drawn text shown", known.get("drawn", ""))
	children = []
	child = _safe(lambda: obj.firstChild)
	while child is not None and len(children) < 5:
		children.append(inside.describe(child, 60).replace("an object NVDA reads: ", "").split(" (")[0])
		child = _safe(lambda c=child: c.next)
	if known["children"]:
		fact("Children", "child contains inside items", (
			f"{known['children']}" + (f": {'; '.join(children)}" if children else "")
			+ (" and more" if known["children"] > len(children) and children else "")))
	parent = _safe(lambda: obj.parent)
	if parent is not None:
		fact("It is inside", "parent container", inside.describe(parent, 60).replace("an object NVDA reads: ", "").split(" (")[0])
	classes = [f"{cls.__module__}.{cls.__qualname__}" for cls in type(obj).__mro__[:4] if cls is not object]
	if classes:
		fact("NVDA's class for it", "python class code", classes[0] + (
			", built on " + ", ".join(classes[1:]) if classes[1:] else ""))
	fact("Everything else it has", "attributes members list", inside.publicNames(obj, 45))
	return found


def objectAnswer(obj, which, asked):
	"""What is said about an object: every fact, or, when the request names some, only those. A property the
	request names that is not among the facts is read from the object itself. Main thread."""
	facts = objectFacts(obj)
	said = wordsOf(asked) - _OBJECT_WORDS
	low = (asked or "").lower()
	# A fact that is asked for by its full name is the one that is meant: "window class" is not the Python class.
	chosen = [(label, value) for label, _also, value in facts if label.lower() in low]
	if not chosen and said:
		chosen = [(label, value) for label, also, value in facts if said & (wordsOf(label) | wordsOf(also))]
	# Anything else the object has can be asked for by its name, known to VisionClaw or not.
	labels = {label.lower() for label, _also, _value in facts}
	for name in dir(obj):
		shown = name[5:] if name.startswith("_get_") else name
		if shown.startswith("_") or len(shown) < 4 or match.label(shown) in labels:
			continue
		if re.search(rf"(?<![a-z0-9]){re.escape(shown.lower())}(?![a-z0-9])", low) or (
				len(shown) > 5 and re.search(rf"(?<![a-z0-9]){re.escape(match.label(shown))}(?![a-z0-9])", low)):
			try:
				value = getattr(obj, shown)
			except Exception as e:
				value = f"could not be read ({type(e).__name__})"
			line = (shown, value if isinstance(value, str) and value.startswith("could not") else inside.describe(value, 200))
			if line not in chosen and not callable(value):
				chosen.append(line)
	lines = chosen or [(label, value) for label, _also, value in facts]
	return f"{_OBJECT_NAMES[which]}. " + " ".join(f"{label}: {value.rstrip('.')}." for label, value in lines)


def failingLine(trace):
	"""Where in the add-on's own code an error happened, from NVDA's traceback."""
	found = re.findall(r'File "[^"]*plugin\.py", line (\d+), in (\w+)\n\s*(.+)', trace or "")
	if not found:
		return ""
	number, function, code = found[-1]
	return f"The failing line is line {number}, in {function}: {code.strip()}"


# --- The control the user is on, in plain words (claw/focus.py) ---

def _focusObject(which):
	"""(the object the user is on, which it is: focus.FOCUS, BROWSE, NAVIGATOR or MOUSE). In browse mode the focus is the
	document, and the user is on what is at the reading position: the nearest object there that is something to use,
	not the text inside it. Main thread."""
	if which == focus.NAVIGATOR:
		return api.getNavigatorObject(), focus.NAVIGATOR
	if which == focus.MOUSE:
		return api.getMouseObject(), focus.MOUSE
	obj = api.getFocusObject()
	interceptor = _safe(lambda: obj.treeInterceptor)
	if interceptor is not None and not _safe(lambda: interceptor.passThrough, True):
		import textInfos
		at = _safe(lambda: interceptor.makeTextInfo(textInfos.POSITION_CARET).NVDAObjectAtStart)
		found = at
		for _step in range(4):
			if found is None or not focus.isPlainText(_safe(lambda f=found: f.role.name) or ""):
				break
			found = _safe(lambda f=found: f.parent)
		chosen = found if found is not None and _safe(lambda: found.role.name) != "DOCUMENT" else at
		if chosen is not None:
			return chosen, focus.BROWSE
	return obj, focus.FOCUS


def _focusFacts(which, namer=None):
	"""(the object, which it is, its facts as focus.answer takes them). namer: object names (nametools.Namer), for a
	name saved for an object without one. Main thread; never raises for a fact that cannot be read."""
	obj, which = _focusObject(which)
	if obj is None:
		raise ToolError("NVDA has no such object now.")
	fg = api.getForegroundObject()
	role = _safe(lambda: obj.role.name) or "UNKNOWN"
	states = sorted(name for name in (_safe(lambda s=state: s.name) for state in (_safe(lambda: obj.states) or ())) if name)

	def words(value, limit=200):
		return uncut(" ".join(str(value or "").split()))

	facts = {
		"name": words(_safe(lambda: obj.name)), "role": role,
		"roleText": words(_safe(lambda: obj.role.displayString)) or role.lower(),
		"value": words(_safe(lambda: obj.value), 160), "description": words(_safe(lambda: obj.description)),
		"states": states, "shortcut": words(_safe(lambda: obj.keyboardShortcut), 40),
		"app": words(_safe(lambda: obj.appModule.appName) or _safe(lambda: fg.appModule.appName), 60),
		"title": words(_safe(lambda: fg.name), 80),
	}
	place = _safe(lambda: obj.positionInfo) or {}
	if place.get("indexInGroup"):
		facts["position"] = {"index": place["indexInGroup"], "count": place.get("similarItemsInGroup") or 0,
			"level": place.get("level") or 0}
	parent = _safe(lambda: obj.parent)
	if parent is not None and parent != fg:
		kind = words(_safe(lambda: parent.role.displayString), 40)
		name = words(_safe(lambda: parent.name), 80)
		if kind and name and _safe(lambda: parent.role.name) not in ("WINDOW", "PANE", "UNKNOWN"):
			facts["inside"] = f"{kind} \"{name}\""
	if which in (focus.FOCUS, focus.BROWSE) and ("EDITABLE" in states or role in ("EDITABLETEXT", "DOCUMENT", "TERMINAL")) \
			and role != "PASSWORDEDIT":
		import textInfos
		holder = _safe(lambda: obj.treeInterceptor) if which == focus.BROWSE else obj
		facts["selection"] = words(_safe(lambda: holder.makeTextInfo(textInfos.POSITION_SELECTION).text), 200)
	location = _safe(lambda: obj.location)
	if location and location.width > 0 and location.height > 0:
		facts["box"] = (location.left, location.top, location.left + location.width, location.top + location.height)
	# NVDA's own key that says this, read from the running NVDA with the user's own changes, for next time.
	script = focus.NEXT_TIME_SCRIPTS.get(which)
	if script:
		found = [c for c in (_safe(_commands, []) or []) if c.scriptName == script and c.keys]
		if found:
			facts["nextTime"] = found[0].keys[0]
	# A name for an object without one: what the user or the model gave it before (object names, nametools.py).
	if not facts["name"] or naming.vague(facts["name"], role):
		entry = _safe(lambda: namer.known(obj)) if namer is not None else None
		if entry and entry.get("name"):
			sure = entry.get("by") in (naming.YOU, naming.PERSON) or bool(entry.get("sure"))
			facts["_named"] = (entry["name"], sure, focus.BY_YOU if entry.get("by") == naming.YOU else focus.SAVED)
		if facts["name"] and naming.vague(facts["name"], role):
			facts["vagueName"] = facts["name"]
			facts["name"] = ""
	return obj, which, facts


def nvdaHas(name):
	"""Whether the running NVDA has a dotted name, like api.getFocusObject: True, False, or None when that
	cannot be told. Looking never changes anything: only modules that are loaded already are asked, nothing is
	imported and nothing is called. A part of a package that is not loaded yet cannot be told."""
	parts = str(name or "").split(".")
	thing = sys.modules.get(parts[0])
	if thing is None or not inspect.ismodule(thing):
		return None
	for part in parts[1:]:
		if not (inspect.ismodule(thing) or inspect.isclass(thing)):
			# What an object has is not asked: reading it could run code.
			return None
		try:
			known = part in vars(thing) or (inspect.isclass(thing) and any(part in vars(base) for base in thing.__mro__))
		except Exception:
			return None
		if not known:
			loaded = sys.modules.get(f"{thing.__name__}.{part}") if inspect.ismodule(thing) else None
			if loaded is not None:
				thing = loaded
				continue
			# A package has parts that are loaded only when they are needed, and a module can make a name when
			# it is asked for one.
			return None if hasattr(thing, "__path__") or hasattr(thing, "__getattr__") else False
		thing = vars(thing).get(part) if part in vars(thing) else getattr(thing, part, None)
	return True


def guideLines(plugin, purpose, known=""):
	"""For the model that writes or repairs an add-on: the few single lines of the downloaded developer guides
	that fit what the add-on is for (claw/guides.py), without those whose names this NVDA no longer has, and
	without those about a name the model is told anyway (known: VisionClaw's own notes for this request; its
	instructions are added here); "" when no guides are on the computer or none is left. Never raises: the
	guides only help."""
	kept = getattr(plugin, "devGuides", None)
	if kept is None:
		return ""
	try:
		text = kept.forCoder(purpose, exists=nvdaHas, known=f"{microaddons._SYSTEM}\n{known}")
	except Exception as e:
		debuglog.error("guides", "The developer guides could not be read for the add-on", e)
		return ""
	if text:
		debuglog.log("guides", f"Given to the add-on writer from the developer guides: {text!r}")
	return text


def coderNotes(plugin, task, purpose, notes):
	"""All that the model that writes or repairs an add-on is given to read, in the order in which it counts,
	because it is cut off at its end: what a chosen skill says, what the user asked VisionClaw to remember with
	their library, the lines of the developer guides that fit, and then VisionClaw's own notes. Each is chosen
	by plain code from what the add-on is for, and left out when nothing fits."""
	from . import memorytools
	parts = [
		# When VisionClaw corrects an add-on by itself there is no request, so the skills are chosen by what the
		# add-on is for.
		stepGuide(task) or addonGuide(getattr(plugin, "skills", None), purpose),
		memorytools.forCoder(plugin, purpose).strip(),
		accessLines(plugin, purpose),
		padLines(plugin, purpose),
		logLines(plugin, purpose),
		guideLines(plugin, purpose, notes),
		notes,
	]
	return "\n".join(part for part in parts if part)


def logLines(plugin, purpose):
	"""The developer info NVDA logged in the last minutes about an object of the program in front, after the user pressed
	NVDA+F1 (claw/skilllog.objectLines): its role, name, window class and automation ID in one sentence, under
	prompts.LOG_HEAD, which also gives the model its instructions for it; or "". Only where what the add-on is for points at
	one control, and where the user lets VisionClaw read NVDA's log. Never a value. Never a fault: it only helps."""
	try:
		import time as _time
		from .claw import skilllog
		feed = getattr(plugin, "nvdaLogFeed", None)
		if feed is None:
			return ""
		entries = feed.recent()
		if not entries:
			return ""
		program = onMain(lambda: verify.programOf(_safe(lambda: api.getForegroundObject().appModule.appName),
			_safe(lambda: api.getFocusObject().appModule.appName))) or ""
		return skilllog.objectLines(entries, program, _time.time(), purpose)
	except Exception:
		return ""


def padLines(plugin, purpose):
	"""What the user and the models wrote down before on the learning scratchpad of the program in front
	(claw/scratchpad.Pads.forCoder): at most two lines that share most of the telling words of what the add-on is for,
	under prompts.PAD_HEAD, which also gives the model its instructions for them; or "". Only where the user lets
	VisionClaw keep scratchpads. Never a fault: it only helps."""
	try:
		from . import scratchtools
		pads = getattr(plugin, "pads", None)
		if pads is None or not scratchtools._keeping():
			return ""
		program = onMain(scratchtools.subjectNow) or ""
		return pads.forCoder(program, purpose) if program else ""
	except Exception:
		return ""


def accessLines(plugin, purpose):
	"""What VisionClaw found before about the program in front (claw/accessnotes.py): only the lines that share a telling
	word with what the add-on is for, or "". Never a fault: it only helps."""
	try:
		app = onMain(lambda: verify.programOf(_safe(lambda: api.getForegroundObject().appModule.appName),
			_safe(lambda: api.getFocusObject().appModule.appName)))
		if not app:
			return ""
		notes = accessnotes.AccessNotes(os.path.join(plugin.dataDir, accessnotes.FOLDER))
		return notes.forModels(fixes.scopeOf(app=app), purpose, strict=True)
	except Exception:
		return ""


def _hardParams(params):
	"""The form of a request for the model for hard cases: one model writes and reviews, and it is not very small."""
	return params._replace(oneModel=True, oneByOne=False) if params is not None else params


def debugFacts(error):
	"""What NVDA really offers where an add-on used something that does not exist. This is how the models
	learn how NVDA works from their own mistakes: by looking inside the running NVDA."""
	facts = []
	missing = re.search(r"module '([\w.]+)' has no attribute '(\w+)'", error)
	if missing:
		module = _safe(lambda: importlib.import_module(missing.group(1)))
		if module is not None:
			names = [n for n in dir(module) if not n.startswith("_")]
			close = difflib.get_close_matches(missing.group(2), names, 6, 0.4)
			facts.append(
				f"{missing.group(1)} has nothing called {missing.group(2)}. "
				+ (f"Names it does have that are close: {', '.join(close)}." if close else f"It has: {clip(', '.join(names), 400)}"))
	undefined = re.search(r"name '(\w+)' is not defined", error)
	if undefined:
		facts.append(f"{undefined.group(1)} is used but was never imported or defined. Import it, or define it first.")
	if re.search(r"object has no attribute '(\w+)'", error) and not missing:
		facts.append(
			"An object was asked for something it does not have. NVDA's controls have: name, role, states, value, "
			"description, location, parent, children, firstChild, next, previous, appModule, windowClassName, "
			"windowControlID. Check for None before using a control.")
	if "NoneType" in error:
		facts.append("Something was None. Check that the control and its properties are not None before using them.")
	return facts


def _older(source, minimum):
	"""An add-on's code made to run in older versions of NVDA too (claw/oldnvda.py): (the code, the oldest it reaches, why not the one
	asked for). Where what comes of it does not pass VisionClaw's own check, it stays as it was."""
	made, reached, why = oldnvda.fit(source, minimum)
	problems = microaddons.check(made)
	if problems:
		debuglog.log("addon", f"The code for older versions of NVDA did not pass the check: {problems}")
		return source, oldnvda.USUAL, why or "the code could not be written for it"
	return made, reached, why


def fixAddon(plugin, task, name, said=""):
	"""Have the models debug and correct an add-on VisionClaw wrote. said is what the user says is wrong; the
	errors NVDA reported while the add-on ran are added. Returns a sentence for the user."""
	store = plugin.helpers.store
	names = [meta["name"] for meta in store.list()]
	# The one the user's own words mean, whatever the model wrote (claw/finder.py): "my time add-on" is Time Announcer.
	meant = [thing.name for words in (said, getattr(task, "request", "")) for thing in finder.addon(words or "") or () if thing.name in names]
	index = names.index(meant[0]) if len(set(meant)) == 1 else match.best(name, names)
	if index is None:
		raise ToolError(f"There is no add-on called \"{name}\". Use a name from list_helpers.")
	ident = names[index]
	meta, source = store.meta(ident), store.source(ident)
	if fixes.isFixes(source):
		# Accessibility fixes are put together from fixed parts and plain data. A model must never rewrite them.
		raise ToolError(
			f"The add-on {ident} holds accessibility fixes that VisionClaw put together from tested parts, so it "
			"has no code for the models to correct. Say which of its fixes is wrong and what it should do "
			"instead, or have the add-on removed.")
	purpose = meta.get("purpose") or ident
	problems, mistakes = [], []
	if said:
		problems.append(f"The user says: {said}")
	for entry in plugin.helpers.errors.get(ident, [])[-2:]:
		problems.append(
			f"When it ran in NVDA, {entry['where']} failed with {entry['error']}. {failingLine(entry['trace'])}".strip())
		problems += debugFacts(entry["error"])
		mistakes.append(entry["error"])
	if not problems:
		raise ToolError("Say what the add-on does wrong, or what it should do instead.")
	if task.params is None:
		task.params = policy.select({"complexity": policy.COMPLEX, "needs_code": True}, task.reasoning)
	notes = plugin.knowledge.text(
		f"{purpose} {' '.join(mistakes)}", limit=2, chars=600, sources=("addon-development", "objects-and-events"))
	lessons = plugin.memory.search("NVDA add-on code mistake " + purpose, limit=3)
	if lessons:
		notes += "\nMistakes made before on this computer:\n" + "\n".join(f"- {text}" for text in lessons)
	# What a skill says, what the user asked VisionClaw to remember, their library, the notes on accessibility
	# interfaces and the lines of the developer guides that belong with the add-on come before the notes.
	notes = coderNotes(plugin, task, purpose, notes)

	def fixing(params):
		return codeplan.fixMethod(LLM(plugin.runtime, task), task, purpose, source, problems, notes, params, CODER, VISION,
			sheet=getattr(task, "sheet", None))

	fixed = None
	if meta.get("repairs", 0) >= 1 or hardcase.asked(getattr(task, "request", "")):
		# Corrected before and failing again, or asked for in the user's own words: a hard case. The model for hard cases
		# is offered first; without it, or when the user says no, the everyday models try again as before.
		why = hardcase.ASKED if hardcase.asked(getattr(task, "request", "")) else hardcase.FIX_AGAIN
		used, said = hardtools.attempt(plugin, task, why, lambda: fixing(_hardParams(task.params)))
		fixed = said if used else None
	if fixed is None:
		# As a new one: Goose where it is set up, VisionClaw's own writer, one method at a time, where it is not or did not get it through the checks.
		fixed = languagetools.addon(plugin, task, ident, purpose, "", notes, task.params, VISION, (), lambda question: None, source=source, said=" ".join(problems))
	if fixed is None:
		try:
			fixed = fixing(task.params)
		except ToolError as e:
			used, said = hardtools.attempt(plugin, task, hardcase.FIX, lambda: fixing(_hardParams(task.params)))
			if not used:
				raise ToolError(" ".join(part for part in (str(e), said) if part))
			fixed = said
	repairs = meta.get("repairs", 0) + 1
	if meta.get("minimum"):
		# Made for older versions of NVDA too: the correction is written so that they run it as well.
		fixed, reached, _why = _older(fixed, oldnvda.version(meta["minimum"]))
		store.note(ident, minimum=oldnvda.said(reached))
	store.save(ident, fixed, purpose, repairs=repairs)
	try:
		onMain(plugin.helpers.loadAddon, ident)
	except Exception as e:
		store.save(ident, source, purpose, enabled=False, repairs=repairs)
		raise ToolError(f"The corrected add-on did not start either: {type(e).__name__}: {e}")
	plugin.helpers.errors.pop(ident, None)
	for mistake in mistakes:
		plugin.memory.add(f"NVDA add-on code mistake to avoid: {mistake}", topic="add-on code")
	return f"The add-on {ident} was corrected and is on again. {microaddons.installedText(ident, onMain(plugin.helpers.install, ident))}"


def _members(obj):
	names = [n for n in dir(obj) if not n.startswith("_")]
	return uncut(", ".join(names))


_keyNotes = []


def windowsKeyNotes():
	"""The notes on Windows' own keys (claw/knowledge/windows-keyboard.md, written from Microsoft's page), as text, read
	once; "" where they cannot be read. For the check of a key a model chose (verify.keyInNotes)."""
	if not _keyNotes:
		try:
			folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "claw", "knowledge")
			_keyNotes.append(host.note(os.path.join(folder, "windows-keyboard.md")).replace("Super+", "Windows+"))
		except Exception as e:
			debuglog.error("verify", "The notes on Windows' keys could not be read", e)
			_keyNotes.append("")
	return _keyNotes[0]


# --- Building the tools ---

def build(plugin):
	"""The tools for one running VisionClaw. plugin is the global plugin."""
	registry = Registry()
	screen = plugin.clawScreen

	# Set while a tool that works the window in front runs (notOwn), in that tool's thread.
	acting = threading.local()

	def placeNow():
		"""Where VisionClaw is about to act, read from the running NVDA at this moment (gototools.spot), never taken
		from what was remembered. {} where it cannot be read."""
		from . import gototools
		return _safe(lambda: onMain(gototools.spot, False), {}) or {}

	def settled(before, *checks):
		"""The place read again after a question, until every check finds it the same as before, or
		verify.SETTLE_SECONDS have passed: NVDA's own facts may come a moment after Windows gave the window back."""
		now = placeNow()
		end = time.monotonic() + verify.SETTLE_SECONDS
		while any(check(before, now) for check in checks) and time.monotonic() < end:
			task = getattr(plugin, "clawTask", None)
			if task is not None and task.cancel.is_set():
				break
			time.sleep(verify.LOOK_SECONDS)
			now = placeNow()
		return now

	def steady(now):
		"""The place read again until the focus has stayed on one control for verify.STEADY_SECONDS, or
		verify.SETTLE_SECONDS have passed: what is done next lands where the user is, not on a focus that is still
		moving after a question (claw/verify.py, found inside NVDA on 2026-11-25). Returns the last reading."""
		start = time.monotonic()
		since = start
		while time.monotonic() - start < verify.SETTLE_SECONDS:
			task = getattr(plugin, "clawTask", None)
			if task is not None and task.cancel.is_set():
				break
			time.sleep(verify.LOOK_SECONDS)
			again = placeNow()
			if not verify.sameFocus(now, again):
				now, since = again, time.monotonic()
			elif time.monotonic() - since >= verify.STEADY_SECONDS:
				break
		return now

	def asked(question, choices, stop=None):
		"""The question, and for a tool that works the window in front the check after it: the window in front must be
		the one that was there when the question was asked (claw/verify.py; the owner, 2026-11-24). Otherwise nothing
		is done, and the sentence names both windows. Then the focus is waited for: Windows gives it back to the control
		that had it before the question a moment after the window, and nothing is done while it is still moving.
		Any choice but the first is a no; with stop, the choices in it are, and so is a question closed without a choice.
		Gives the choice."""
		before = placeNow() if getattr(acting, "on", False) else None
		choice = plugin.clawAsk(question, choices)
		if (choice != 0) if stop is None else (
				not isinstance(choice, int) or isinstance(choice, bool) or choice in stop or not 0 <= choice < len(choices)):
			raise UserSaidNo()
		if before:
			now = settled(before, verify.moved, verify.focusMoved)
			refusal = verify.moved(before, now)
			if refusal:
				debuglog.log("verify", refusal)
				raise ToolError(refusal)
			steady(now)
		return choice

	def confirm(question):
		"""Ask the user before changing something, unless they turned that off. A skill that is used with the
		request may say confirm: always (claw/skills.py): then it is asked whatever the settings say. A skill can
		add a question; it can never take one away."""
		always = bool(getattr(getattr(plugin, "clawTask", None), "confirmAlways", False))
		if not config.conf["visionClaw"]["confirmChanges"] and not always:
			return
		# A step of a task that is worked out (claw/universal.py, universaltools.granted): the user said yes to the task
		# as a whole, or was asked about this very step, and the step was said. The usual question is not asked a
		# second time; a skill's confirm: always, and every question that is always asked, stand as they are.
		if getattr(getattr(plugin, "clawTask", None), "workGrant", False) and not always:
			debuglog.log("universal", f"Covered by the yes for the task, so not asked again: {question}")
			return
		# Translators: The two choices when VisionClaw asks before it changes something.
		asked(question, [_("Yes, do it"), _("No, leave it")])

	def mustAgree(question):
		"""For anything that could take speech or braille away: always asked, whatever the settings say."""
		# Translators: The two choices when VisionClaw asks before something that could cut off speech or braille.
		asked(question, [_("Yes, do it"), _("No, leave it")])

	def guarded(fn, pointing=False):
		"""A tool function where the user saying no ends the step quietly instead of as an error.
		pointing: the tool puts the mouse on a place; while it works, the mouse is moved the way the program in
		front is known to need, as for a game that reads the mouse directly."""
		def run(task, **form):
			try:
				if pointing:
					with mousetools.directScope(plugin):
						return fn(task, **form)
				return fn(task, **form)
			except UserSaidNo:
				return "You said no, so nothing was changed."
			except Refused as e:
				return f"VisionClaw did not do this. {e}"
			except ValueError as e:
				raise ToolError(str(e))
		return run

	def notOwn(fn):
		"""A tool that works the window in front, kept away from VisionClaw's own windows: their controls always
		belong to the user."""
		def run(task, **form):
			from . import guidetools
			if _safe(lambda: onMain(guidetools.ownWindow), False) is True:
				return guide.NOT_OWN
			# Its questions are followed by the check that the window in front is still the one asked about.
			was = getattr(acting, "on", False)
			acting.on = True
			try:
				return fn(task, **form)
			finally:
				acting.on = was
		return run

	def add(name, description, fn, fields=None, **options):
		if name in guide.OFF_LIMITS:
			fn = notOwn(fn)
		if host.LINUX:
			fn = gate.gated(name, fn, plugin, registry, confirm, mustAgree)
		registry.add(Tool(name, description, guarded(fn, name in mousetools.DIRECT_TOOLS), fields, **options))

	def text(description, **extra):
		spec = {"type": "string", "description": description}
		spec.update(extra)
		return spec

	# Where the user is.
	add("focus_info", "say which program, window and control the user is in", lambda task: onMain(screen.situation),
		looks=True, title="Checking where you are", tell=VERBATIM)

	# The control the user is on (claw/focus.py): NVDA's own facts in plain words, with how it is worked; a model only
	# for a name it lacks and for what a button probably does where nothing says it, each said to be a guess.
	def aboutFocus(task, asked):
		want = focus.wish(asked) or {"object": focus.objectOf(asked) or focus.FOCUS, "asks": {focus.WHAT}, "state": None}
		obj, which, facts = onMain(_focusFacts, want["object"], getattr(plugin, "namer", None))
		task.check()
		named = facts.pop("_named", None)
		if not facts.get("name"):
			facts["named"] = named or _nameFromPicture(task, facts)
		task.check()
		if focus.needsGuess(facts, want):
			facts["does"] = _guessDoes(task, facts)
		if focus.LOOKS in want["asks"]:
			facts["looks"] = _lookAtFocus(task, facts, asked)
		facts.pop("box", None)
		result = focus.answer(facts, want, which)
		debuglog.detail("focus", f"{which}: {facts!r}")
		return result

	def _pictureOf(box):
		"""The picture of a place on the screen, or None where it cannot be taken (the screen curtain, nothing there)."""
		if not box or box[2] - box[0] < 4 or box[3] - box[1] < 4:
			return None
		try:
			return plugin._grab(box)
		except Exception:
			return None

	def _optional(task, what, work):
		"""A part of the answer a model gives. It only adds: when it cannot be had the facts are said without it."""
		try:
			return work()
		except Exception as e:
			if task.cancel.is_set():
				raise
			debuglog.error("focus", f"{what} could not be had from the model", e)
			return None

	def _nameFromPicture(task, facts):
		"""(name, sure, who gave it) for an object without a name, from the model that sees its picture, the way object
		names asks (claw/naming.py); None when there is no picture or no name came."""
		role = facts.get("role") or ""
		image = _pictureOf(naming.pictureBox(role, facts["box"]) if facts.get("box") else None)
		if image is None:
			return None

		def work():
			jpeg = prepareImage(image, config.conf["visionClaw"]["detailSize"])
			task.emit("talk", "The control has no name, so its picture is looked at for one.")
			answer = LLM(plugin.runtime, task).json(VISION, prompts.seeing(working.NAME_SYSTEM), naming.question(role),
				working.NAME_SCHEMA, maxTokens=24, image=jpeg)
			model = audit.cleanName(answer.get("name") if isinstance(answer, dict) else answer)
			lines = ocr.recognize(image) if config.conf["visionClaw"].get("useOcr", True) else []
			read = " ".join(ocr.linesText(lines).split()) if lines else ""
			# A name the model gives that is itself vague ("Edit field") is no name.
			name, sure = naming.decide("" if naming.vague(model, role) else model, read, "")
			return (name, sure, focus.PICTURE) if name else None
		return _optional(task, "A name from the picture", work)

	def _guessDoes(task, facts):
		image = _pictureOf(facts.get("box"))
		if image is None and not facts.get("name"):
			return None

		def work():
			jpeg = prepareImage(image, config.conf["visionClaw"]["detailSize"]) if image is not None else None
			task.emit("talk", "Nothing says what it does, so the model is asked for a guess from its name and picture.")
			answer = LLM(plugin.runtime, task).json(VISION, prompts.seeing(focus.DOES_SYSTEM), focus.doesQuestion(facts),
				focus.DOES_SCHEMA, maxTokens=60, image=jpeg)
			return focus.cleanGuess(answer.get("does") if isinstance(answer, dict) else "", facts) or None
		return _optional(task, "What it does", work)

	def _lookAtFocus(task, facts, asked):
		image = _pictureOf(facts.get("box"))
		if image is None:
			return None

		def work():
			prepared = prepareImage(image, config.conf["visionClaw"]["detailSize"])
			prompt = (
				f"Look at this picture of one {facts.get('roleText') or 'control'} and answer: {asked} Answer in one or two "
				f"short sentences. {pictures.rule(pictures.kindOf(asked))} If you cannot see it, say so instead of guessing.")
			return plugin.runtime.describe(prepared, prompt, 160, cancel=task.cancel, system=prompts.seeing()) or None
		return _optional(task, "What it looks like", work)

	add("about_focus",
		"say what the focused control, the item the user is on in browse mode, the navigator object or what is under the "
		"mouse is: its kind and name, what it does, its state, its value, its keys, and how it is worked",
		aboutFocus, {"asked": text("what the user asked, in their own words", maxLength=300, auto=True)},
		looks=True, title="Asking NVDA about the control you are on", tell=VERBATIM)

	# Looking, with the vision model.
	def placeBox(words):
		"""Where the place of Windows that the words name is on the screen, for a picture of it: the system tray
		or the taskbar, which are in no window. None for anything else."""
		for ident in places.named(words or ""):
			if places.always(ident) and ident != places.DESKTOP:
				return _safe(lambda: onMain(placetools.boxOf, ident))
		return None

	def look(task, target, question, whole=False):
		"""whole: the question is VisionClaw's own and is asked as it is; a question in the user's words is asked in
		its separate questions, one at a time, each with the one rule of its kind (claw/pictures.py)."""
		box = placeBox(question)
		if box is not None:
			try:
				image = plugin._grab(box)
			except Exception as e:
				raise ToolError(f"The screen could not be captured: {e}")
			target = "taskbar of Windows, where the notification area is"
		else:
			image, _box = screen.picture(target)
		task.check()
		lines = ocr.recognize(image) if config.conf["visionClaw"]["useOcr"] else []
		# What a chosen skill says about looking, such as how a photo or a chart is best described.
		guide = stepGuide(task)
		seer = policy.roleName(VISION, policy.isOneModel(plugin.runtime))
		prepared = prepareImage(image, config.conf["visionClaw"]["detailSize"])
		asks = [(pictures.kindOf(question), question)] if whole else pictures.pieces(question) or [(pictures.DESCRIBE, question)]
		if len(asks) > 1:
			task.emit("talk", f"The question is asked in {len(asks)} parts, one at a time: " + "; ".join(text for _k, text in asks) + ".")
		answers = []
		for kind, asked in asks:
			task.check()
			prompt = (
				ocr.promptPart(lines) + f"Look at this picture of the user's {target} and answer: {asked} "
				f"Answer in a few short sentences. {pictures.rule(kind)} If you cannot see it, say so instead of guessing."
			)
			if guide:
				prompt += f"\n{guide}"
			task.emit("talk", f"Asked the {seer}: {asked}")
			answer = plugin.runtime.describe(prepared, prompt, 350, cancel=task.cancel, system=prompts.seeing())
			task.check()
			task.emit("talk", f"The {seer} answered: {uncut(answer)}")
			answers.append((asked, answer or f"The {seer} gave no answer."))
		sheet = getattr(task, "sheet", None)
		if sheet is not None and len(asks) > 1:
			sheet.section("Questions about the picture", "\n".join(
				f"{number}. {asked} ({kind}): {clip(answer, 300)}" for number, ((kind, asked), (_q, answer)) in enumerate(zip(asks, answers), 1)))
		said = pictures.together(answers)
		# Kept on the descriptions scratchpad, so that a later question about the picture can be answered from it.
		from . import scratchtools
		scratchtools.describeOn(plugin, f"the {target}", said, "" if whole else question)
		return said

	add("look", "look at the screen with the vision model and answer a question about what is shown", look, {
		"target": text("what to look at", enum=_TARGETS, auto=targetOf),
		"question": text("what to find out, as a full question", maxLength=200, auto=True),
	}, looks=True, title="Looking at the screen", tell=VERBATIM)

	def readText(task, target):
		image, _box = screen.picture(target)
		found = ocr.rowsText(ocr.recognize(image)).strip()
		return found or "No text was found there."

	add("read_text", "read the exact text shown in the window, on the screen or in the focused control", readText,
		{"target": text("where to read", enum=_TARGETS, auto=targetOf)}, looks=True, title="Reading the text",
		tell=VERBATIM)

	def listItems(task, about):
		# What the words put in a place of Windows itself, as "the volume icon in the system tray", is listed from
		# there: that place is in no window, so the window in front cannot have it. Only this part's own words count:
		# in "click Options, then right-click the volume icon in the system tray" the first click is in the window.
		ident = places.within(about)
		result = placetools.itemsIn(ident, onMain) if ident else None
		if result is not None:
			result.items.sort(key=lambda item: -score(about, item["text"]))
			task.items = result
			names = [item["text"] for item in result.items]
			shown = "\n".join(f"{i}. {name}" for i, name in enumerate(names[:MAX_ITEMS_SHOWN], 1))
			more = f"\n... and {len(names) - MAX_ITEMS_SHOWN} more." if len(names) > MAX_ITEMS_SHOWN else ""
			return f"{len(names)} items in {result.title} of Windows:\n{shown}{more}"
		result = screen.items()
		isWeb = getattr(result, "web", False)
		# What is being looked for comes first, so it is among the items a small model is shown.
		result.items.sort(key=lambda item: -score(about, item["text"]))
		task.items = result
		names = [item["text"] for item in result.items]
		if not names:
			return "Nothing was found in this window."
		shown = "\n".join(f"{i}. {name}" for i, name in enumerate(names[:MAX_ITEMS_SHOWN], 1))
		more = f"\n... and {len(names) - MAX_ITEMS_SHOWN} more." if len(names) > MAX_ITEMS_SHOWN else ""
		where = f"on the web page {result.title}" if isWeb else "in the window"
		return f"{len(names)} items {where}:\n{shown}{more}"

	add("list_items",
		"list what can be clicked or filled in: the links, buttons and fields of a web page, or the buttons, texts "
		"and icons of a window, even one NVDA cannot read",
		listItems, {"about": text("what is being looked for, in a few words", maxLength=120, auto=True)},
		looks=True, title="Listing what is there")

	def onTaskbar(task, words, action):
		"""An icon of the notification area or a program on the taskbar whose name has every word the user named,
		clicked there after a question; None when there is none. The taskbar is in no window, so a click on
		"Dropbox" from any window can mean its icon there."""
		named = " ".join(match.telling(words))
		if len(named) < 3:
			return None
		for ident in (places.TRAY, places.TASKBAR):
			result = _safe(lambda: placetools.itemsIn(ident, onMain))
			if result is None:
				continue
			hits = places.found(named, [item["text"] for item in result.items])
			if len(hits) != 1:
				continue
			item = next(one for one in result.items if one["text"] == hits[0])
			# The whole screen as it is before the click, to look again afterwards: a menu of the taskbar or the
			# notification area may open anywhere (claw/readback.py).
			before = mousetools._pictureOf(plugin, None)
			# Translators: Asked when what the user named is not in the window in front, and is on the taskbar or in the notification area of Windows. {named} is what the user said, {item} what was found, {place} where.
			if plugin.clawAsk(_("Nothing in this window is called {named}. {item} is in {place} of Windows. Use it there?").format(
					named=named, item=item["text"], place=result.title), [_("Yes, do it"), _("No, leave it")]) != 0:
				raise UserSaidNo()
			if action not in pointer.ACTIONS or action in (pointer.HOLD,):
				action = pointer.CLICK
			if onMain(Screen.click, result, item, action, None, ()) is False:
				return None
			time.sleep(CLICK_SETTLE_SECONDS)
			task.items = None
			done = {pointer.CLICK: "clicked", pointer.DOUBLE: "double-clicked", pointer.RIGHT: "right-clicked",
				pointer.MIDDLE: "clicked with the middle mouse button", pointer.TRIPLE: "triple-clicked",
				pointer.HOVER: "rested the mouse pointer on"}.get(action, "clicked")
			return (f"Nothing in the window in front was called {named}, so VisionClaw {done} {item['text']} in "
				f"{result.title} of Windows.{clickLook(task, None, before)}")
		return None

	def clickBox(result, found):
		"""Where a click is looked at again (claw/readback.py): the window as it was listed, the window in front for a
		web page, and the whole screen (None) for a place of Windows, where a menu may open anywhere, or where the
		window's place is not known."""
		if getattr(result, "place", None):
			return None
		if found.get("web") is not None:
			return _safe(lambda: onMain(screen.box, "window"))
		return _safe(lambda: mousetools._windowBox(result))

	def clickLook(task, box, before):
		"""Looked at again after a click: nothing is added where the window's picture changed, so the usual sentence
		stays; where it did not, it is looked at once more after a moment, for a window that answers slowly, and that it
		may have done nothing is said; where it could not be compared, that nothing is confirmed."""
		after = mousetools._pictureOf(plugin, box)
		said = readback.clickText(before, after)
		if said and before is not None and after is not None:
			time.sleep(CLICK_SETTLE_SECONDS)
			task.check()
			said = readback.clickText(before, mousetools._pictureOf(plugin, box))
		return f" {said}" if said else ""

	def elsewhere(task, words, chosen=None, action=None):
		"""Where the thing the user named is not in the window in front: a part of Windows itself, an icon of the
		notification area or a program on the taskbar, or a program, folder or place of Windows that is opened by
		its name. Each is asked about, except a part of Windows the words are sure of. Returns the result, or None
		when nothing else fits."""
		from . import computertools
		part = computer.windowsPart(words) or computer.windowsPart(words, loose=True)
		if part is not None:
			if computer.windowsPart(words) is None:
				name = computer.windowsPartOf(part)[0]
				named = " ".join(match.telling(words)) or "that"
				# Translators: Asked when what the user named is not in the window in front, and is perhaps a part of Windows. {named} is what the user said, {part} the part of Windows.
				if plugin.clawAsk(_("Nothing in this window is called {named}. Open {part} of Windows instead?").format(
						named=named, part=name), [_("Yes, do it"), _("No, leave it")]) != 0:
					raise UserSaidNo()
			task.items = None
			return computertools.openWindowsPart(part, onMain, notInWindow=True)
		if action is not None:
			there = onTaskbar(task, words, action)
			if there is not None:
				return there
		named = " ".join(match.telling(words))
		if len(named) < 3:
			return None
		found, sure = computer.find(named, computer.places())
		if not found:
			found, sure = computer.find(named, _safe(computertools.gather, []) or [])
		if not (sure or len(found) == 1):
			return None
		thing = found[0]
		# Translators: Asked when what the user named is not in the window in front, and a program or place of that name was found. {named} is what the user said, {name} and {kind} what was found.
		if plugin.clawAsk(_("Nothing in this window is called {named}. Open {name}, {kind}, instead?").format(
				named=named, name=thing["name"], kind=thing["kind"]), [_("Yes, do it"), _("No, leave it")]) != 0:
			raise UserSaidNo()
		front = _safe(lambda: onMain(computertools.frontNow))
		try:
			computertools.shellOpen(thing["target"])
		except OSError as e:
			raise ToolError(f"{thing['name']} could not be opened. {e}")
		task.items = None
		# Looked at again: the window in front, compared with the one before (claw/readback.py), as open_thing does.
		changed, said = readback.openedText(front, computertools.watchFront(front, onMain, task.cancel))
		task.check()
		did = "opened" if changed else "asked Windows to open"
		return f"Nothing in the window in front was called {named}, so VisionClaw {did} {thing['name']}, {thing['kind']}. {uncut(said)}".strip()

	def clickItem(task, item, action, asked):
		result = getattr(task, "items", None)
		if result is None or not result.items:
			raise ToolError("Use list_items first.")
		# The part of the request this step is for, in the user's own words; a model that left it empty is not
		# checked against the whole request, which may be about other things too.
		# Checked before the step (the owner, 2026-12-05): in a plan a model wrote itself, "asked" is the model's too
		# (modelWrote). Then the user's request is what names the item: the one item it names is used, and an item it does
		# not name is clicked only after a question that says the model chose it, asked whatever the settings say.
		plan = modelWrote(task)
		request = getattr(task, "request", "") or ""
		if plan:
			asked = ""
		words = asked or ""
		reference = meant(request if plan else asked, result.items, item)
		# A model that writes that the item is not there names no item, whatever its sentence shares with one.
		none = match.saysNone(reference)
		index = None if none else pickItem(reference, result.items, ("link", "button"))
		# What the user's own words name decides: an item that has none of its words is not taken for it.
		if index is None or not match.fits(words, result.items[index]["text"]):
			other = elsewhere(task, words, action=action if action in pointer.ACTIONS else pointer.CLICK)
			if other is not None:
				return other
			named = " ".join(match.telling(words))
			where = (f"on the web page {result.title}" if getattr(result, "web", False)
				else f"in {result.title} of Windows" if getattr(result, "place", None) else "in the window in front")
			if index is None and (none or named):
				return (
					f"Nothing was clicked: nothing {where} is called {named or item}, and it is not a part of Windows "
					"or a program that VisionClaw can open by its name.")
			if index is None:
				raise ToolError(f"There is no item called \"{item}\". Use a number or a name from list_items.")
			# Translators: Asked when the item a model chose does not have the name the user said. {named} is what the user said, {item} the item that was chosen.
			if plugin.clawAsk(_("Nothing in this window is called {named}. The closest found is {item}. Use it anyway?").format(
					named=named, item=result.items[index]["text"]), [_("Yes, do it"), _("No, leave it")]) != 0:
				return f"Nothing was clicked: nothing {where} is called {named}, and you did not want {result.items[index]['text']}."
		found = result.items[index]
		if plan and not match.fits(request, found.get("plain") or found["text"]):
			debuglog.log("verify", f"The item a model chose, {found['text']}, has none of the words of the user's request.")
			# Translators: Asked when a model chose an item that the user's request does not name. {item} is the item.
			if plugin.clawAsk(_("Your request does not name {item}; the model chose it. Use it anyway?").format(
					item=found["text"]), [_("Yes, do it"), _("No, leave it")]) != 0:
				return f"Nothing was clicked: your request does not name {found['text']}, and you did not want it."
		if action not in pointer.ACTIONS:
			action = pointer.CLICK
		if action in (pointer.HOVER, pointer.HOLD):
			# Both need the real mouse on the item, also on a web page: a menu that opens when the pointer rests
			# on it, or a button that works only while it is held down, takes no notice of NVDA's own ways.
			point = onMain(Screen.pointOf, result, found)
			if point is None:
				if action == pointer.HOVER:
					return (
						f"NVDA's reading position is on {found['text']}. Where it is on the screen is not known, so the "
						"mouse pointer could not be rested on it.")
				raise ToolError(
					f"Where {found['text']} is on the screen is not known, so it could not be held down. Pointer mode "
					"lets the user put the mouse pointer on it: G holds the mouse button and G lets go.")
			# The window as it was listed; for a web page, the window in front.
			box = mousetools._windowBox(result) if found.get("web") is None else onMain(screen.box, "window")
			read = config.conf["visionClaw"]["useOcr"]
			if action == pointer.HOVER:
				# Pointing changes nothing, so nothing is asked; the pointer stays there.
				before, after = mousetools.rest(plugin._grab, box, point, task.cancel)
				task.check()
				return mousetools.restText(*mousetools.appearedText(before, after, read), found["text"])
			seconds = pointer.holdSeconds(asked or task.request)
			# Translators: Asked before VisionClaw presses the mouse button on something and keeps it down. {time} is how long.
			confirm(_("Press and hold {item} for {time}?").format(item=found["text"], time=pointer.secondsText(seconds)))
			old = mousetools.position()
			before = _safe(lambda: plugin._grab(box))
			try:
				mousetools.hold(point[0], point[1], seconds, task.cancel)
				time.sleep(CLICK_SETTLE_SECONDS)
				after = _safe(lambda: plugin._grab(box)) if before is not None else None
			finally:
				mousetools.moveTo(*old)
			task.check()
			task.items = None  # the window has probably changed
			said = f"Held the mouse button down on {found['text']} for {pointer.secondsText(seconds)}."
			if before is None or after is None:
				return f"{said} {readback.clickText(before, after)}"
			changed, shown = mousetools.appearedText(before, after, read)
			return said + (f" This appeared: {shown}" if shown else " What the window shows changed." if changed
				else " Nothing VisionClaw can see changed in the window.")
		# The window as it is before the click, before any question, to look again afterwards (claw/readback.py).
		box = clickBox(result, found)
		before = mousetools._pictureOf(plugin, box)
		# What only the user's own words can say: keys held down during the click, and where on the item it lands.
		words = asked or task.request
		keys = pointer.modifiersOf(words)
		spot = pointer.spotOf(words)
		what = found["text"]
		if spot is not None:
			what += f", {pointer.spotText(spot)}"
		if keys:
			what += " with " + " and ".join(key.capitalize() for key in keys) + " held down"
		# A button that buys, books or pays is always asked about, with what the page says is to be paid, word for
		# word, whatever the settings say (shoptools.guardPurchase). The usual question is then not asked as well.
		buys = shopping.isPurchase(found.get("plain") or found["text"])
		if buys:
			from . import shoptools
			if not shoptools.guardPurchase(plugin, onMain, found.get("plain") or found["text"]):
				return "Nothing was clicked: " + shopping.notPressed(found["text"])
		# Following a link only goes to another page; everything else is asked about.
		if not buys and (keys or spot is not None or not (found.get("kind") == "link" and action == pointer.CLICK)):
			confirm({
				# Translators: Asked before VisionClaw clicks something. {item} is what will be clicked.
				pointer.CLICK: _("Click {item}?"),
				# Translators: Asked before VisionClaw double-clicks something.
				pointer.DOUBLE: _("Double-click {item}?"),
				# Translators: Asked before VisionClaw right-clicks something.
				pointer.RIGHT: _("Right-click {item}?"),
				# Translators: Asked before VisionClaw clicks something with the middle mouse button.
				pointer.MIDDLE: _("Click {item} with the middle mouse button?"),
				# Translators: Asked before VisionClaw clicks something three times in a row.
				pointer.TRIPLE: _("Triple-click {item}?"),
			}[action].format(item=what))
		# A menu of the window's menu bar is opened with its own action, as NVDA's own keys open it, never the mouse first,
		# and what happened is said from NVDA's focus (windowlearntools.openMenu; found inside NVDA on 2026-11-25).
		if action == pointer.CLICK and not keys and spot is None and not getattr(result, "web", False):
			from . import windowlearntools
			opened = windowlearntools.openMenu(task, _safe(lambda: onMain(api.getForegroundObject)), found.get("plain") or found["text"])
			if opened is not None:
				task.items = None
				return opened
		# A plain click on an item of a web page: the way that worked on this site before comes first (claw/readback.py,
		# webWays); where the page's picture then did not change, the other way is offered (clickOtherWay).
		webClick = found.get("web") is not None and action == pointer.CLICK and not keys and spot is None
		site = webSiteNow() if webClick else ""
		first = readback.webWays(_safe(lambda: plugin.appWays.get(site, readback.WEB_CLICK)) if site else None)[0] if (
			webClick) else None
		mouseFirst = first == readback.WEB_MOUSE and onMain(Screen.click, result, found, action, readback.MIDDLE, ()) is not False
		if first == readback.WEB_MOUSE and not mouseFirst:
			first = readback.WEB_NVDA
		if not mouseFirst and onMain(Screen.click, result, found, action, spot, keys) is False:
			raise ToolError(
				f"Where {found['text']} is on the screen is not known, so the mouse could not be used on it. Pointer "
				"mode lets the user put the mouse pointer on it.")
		time.sleep(CLICK_SETTLE_SECONDS)
		task.items = None  # the window has probably changed
		done = {
			pointer.CLICK: "Clicked", pointer.DOUBLE: "Double-clicked", pointer.RIGHT: "Right-clicked",
			pointer.MIDDLE: "Clicked with the middle mouse button:", pointer.TRIPLE: "Triple-clicked"}[action]
		look = clickLook(task, box, before)
		said = (f"{done} {what} with the mouse, the way that worked on {site} before.{look}" if mouseFirst
			else f"{done} {what}.{look}")
		if webClick and readback.NO_CHANGE_IN_PICTURE in look:
			seen, other = clickOtherWay(task, result, found, first, box, site)
			return f"{readback.firstClickText(what, first)} {other}" if seen else f"{said} {other}"
		return said

	def webSiteNow():
		"""The web site the user is on, as its scratchpad is named (its address without www); "" where it cannot be read."""
		from . import scratchtools
		return _safe(lambda: onMain(scratchtools.subjectNow), "") or ""

	def clickOtherWay(task, result, found, first, box, site):
		"""An item of a web page was clicked one way (first) and the page's picture did not change: the other way is
		offered in a question at that moment, never tried by itself, since a picture that did not change is no proof
		that nothing happened and a second click could do the action twice (docs/PLAN-small-steps.md, S5). After a yes it
		is clicked that way and looked at again; the way that changed the page is kept for the site and read back, never
		in a private place. Returns (seen, sentence): seen True where the page changed, False where it did not, None
		where it was not clicked again or could not be compared."""
		way = readback.webWays(first)[1]
		item = found["text"]
		if way == readback.WEB_MOUSE:
			# Translators: Asked when clicking an item of a web page the way NVDA does changed nothing VisionClaw can see. {item} is the item.
			question = _("Clicking {item} the way NVDA does changed nothing VisionClaw can see on the page. That is no proof "
				"that nothing happened, and a second click could do it twice. Click it with the mouse, in its middle, instead?")
		else:
			# Translators: Asked when clicking an item of a web page with the mouse changed nothing VisionClaw can see. {item} is the item.
			question = _("Clicking {item} with the mouse changed nothing VisionClaw can see on the page. That is no proof "
				"that nothing happened, and a second click could do it twice. Click it the way NVDA does, as Enter does in "
				"browse mode, instead?")
		# Translators: The answers to the question whether to click an item of a web page the other way.
		if plugin.clawAsk(question.format(item=item), [_("Yes, click it that way"), _("No, leave it")]) != 0:
			return None, readback.NOT_AGAIN
		task.check()
		before = mousetools._pictureOf(plugin, box)
		if onMain(Screen.click, result, found, pointer.CLICK, readback.MIDDLE if way == readback.WEB_MOUSE else None,
				()) is False:
			return None, readback.NO_PLACE.format(item=item)
		time.sleep(CLICK_SETTLE_SECONDS)
		task.check()
		look = clickLook(task, box, before)
		seen = True if not look else False if readback.NO_CHANGE_IN_PICTURE in look else None
		kept = ""
		if seen and site:
			from . import windowlearntools
			if windowlearntools.privateReason(plugin, task):
				kept = "private"
			else:
				value = readback.WEB_MOUSE if way == readback.WEB_MOUSE else None
				_safe(lambda: plugin.appWays.set(site, readback.WEB_CLICK, value))
				kept = "kept" if _safe(lambda: plugin.appWays.kept(site, readback.WEB_CLICK, value), False) else "not kept"
		debuglog.log("click", f"{item} on {site or 'a web page'}: {first} changed nothing; {way} after a yes: seen {seen}, {kept}.")
		return seen, readback.otherClickText(item, way, seen, site, kept)

	add("click_item",
		"click, double-click, triple-click, right-click, click with the middle button, hover over, or press and hold "
		"one item from list_items: a link, a button, an item in a window; also with Control, Shift or Alt held down, "
		"or at a place on the item; hovering says what appeared",
		clickItem, {
			"item": text("the number or the name of the item, from list_items", maxLength=80),
			"action": text("what to do with the mouse", enum=pointer.ACTIONS, auto=pointer.actionOf),
			"asked": text("what the user asked for, in their own words", maxLength=300, auto=True),
		# Before the step: the item held against the user's own words (match.fits; in a plan a model wrote itself,
		# against the request), else looked for elsewhere or asked about; a button that buys always asked about.
		}, changes=True, before="list_items", title="Clicking the item", readback=PICTURE, precheck=WORDS)

	def readClipboard():
		"""The clipboard's text, or None where it could not be read."""
		return _safe(lambda: onMain(clipboardText))

	def pressKeys(task, keys):
		from keyboardHandler import KeyboardInputGesture
		names = [k.strip().replace(" ", "") for k in re.split(r",|\bthen\b", keys) if k.strip()]
		if not names:
			# No example here: a model reads this after a failure and copies an example as if it were the answer (CLAUDE.md).
			raise ToolError("Give at least one key, named as NVDA names keys.")
		gestures = []
		for name in names[:8]:
			try:
				gestures.append(KeyboardInputGesture.fromName(name))
			except Exception:
				raise ToolError(
					f"\"{name}\" is not a key. Give keys named as NVDA names them: a plus between keys held together, a comma "
					"between keys pressed one after the other. Words of the request are no keys.")
		# Checked before the step (claw/verify.py; the owner's rule of 2026-12-05). Where the keys go is read from the
		# running NVDA once the focus has stayed on one control: the program, the window, the control and its kind.
		place = steady(placeNow())
		debuglog.log("verify", verify.checked(place))
		# A key with the NVDA key is NVDA's own command: pressed by a program it never reaches NVDA.
		nvdaOwn = verify.nvdaKey(names)
		if nvdaOwn:
			raise ToolError(verify.NVDA_KEY.format(key=nvdaOwn))
		# Copying or cutting where nothing is selected copies nothing: said, and nothing is pressed (found inside NVDA on
		# 2026-11-24: "copy this" pressed Control+C in Notepad with nothing selected, and the paste after it pasted nothing).
		clipboardJob = {("control+c",): "copy", ("control+x",): "cut"}.get(
			tuple(name.lower().replace("ctrl", "control") for name in names))
		selected = None
		if clipboardJob:
			selected = _safe(lambda: onMain(selectionFacts))
			if selected is not None and not selected[1].strip():
				raise ToolError(
					f"Nothing was copied: nothing is selected in the {'document' if selected[0] == 'DOCUMENT' else 'field'} "
					f"that has the focus, so VisionClaw does not press {names[0]}, which would copy nothing. Select the text "
					"first: Shift with the arrow keys selects it, and Control+A selects all of it.")
		# The keys are held against the user's own words: a key they do not name is the model's choice (keysNote).
		note = keysNote(task, names)
		# Enter or Space on a button that buys, books or pays is asked about with what the page says is to be paid, whatever
		# the settings say, as a click on it is (shoptools.guardPurchase). The usual question is then not asked as well.
		pressed = verify.pressedByKeys(place, names)
		if pressed and shopping.isPurchase(pressed):
			from . import shoptools
			if not shoptools.guardPurchase(plugin, onMain, pressed):
				return "Nothing was pressed: " + shopping.notPressed(pressed)
		else:
			# Translators: Asked before VisionClaw presses keys for the user. {keys} are the keys.
			question = _("Press {keys} in the program?").format(keys=", ".join(names))
			if note:
				# A key the model chose is asked about whatever the settings say, and the question says so.
				mustAgree(f"{note} {question}")
			else:
				confirm(question)
		# Read again right before the keys: the window and the control must be the ones the keys were meant for.
		now = settled(place, verify.moved, verify.focusMoved)
		refusal = verify.moved(place, now) or verify.focusMoved(place, now)
		if refusal:
			debuglog.log("verify", refusal)
			raise ToolError(refusal)
		from . import gototools, windowlearntools
		before = _safe(lambda: onMain(gototools.spot, False), {}) or {}
		# Copying and cutting are read back from the clipboard (readback.clipText): what it holds right before the keys.
		clipBefore = readClipboard() if clipboardJob else None
		inMenu = lambda default: _safe(lambda: onMain(windowlearntools.inMenu), default)
		menuBefore = inMenu(False)
		for index, gesture in enumerate(gestures):
			onMain(gesture.send)
			time.sleep(0.12)
			# Alt and a letter opens a menu, and the letter after it chooses in it: the next key waits until the menu is
			# open (found inside NVDA on 2026-11-24: "alt+e, p" in Notepad left the Edit menu open on Paste, and nothing
			# was pasted).
			if index + 1 < len(gestures) and re.fullmatch(r"alt\+\w", names[index].lower()):
				end = time.monotonic() + MENU_KEYS_SECONDS
				while not inMenu(False) and time.monotonic() < end:
					time.sleep(0.05)
				time.sleep(0.15)
		# Looked at again: where the focus is now, from NVDA, compared with where it was (claw/readback.py).
		time.sleep(KEYS_SETTLE_SECONDS)
		closed = ""
		if len(gestures) > 1 and not menuBefore and inMenu(False):
			# The keys were to pass through a menu, and the focus is still in one: nothing in it was chosen. It is closed
			# with Escape, so that the user is not left in a menu, and that is said.
			for _press in range(3):
				if not inMenu(True):
					break
				_safe(lambda: onMain(computertools.pressEscape))
				time.sleep(0.2)
			closed = (" The keys left a menu open with nothing chosen in it, so VisionClaw closed it with Escape."
				if not inMenu(True) else " The keys left a menu open with nothing chosen in it: press Escape to close it.")
		after = _safe(lambda: onMain(gototools.spot, False), {}) or {}
		keysSaid = readback.keysText(before, after)
		if not clipboardJob:
			return f"Pressed {', '.join(names)}. {keysSaid}{closed}"
		# Looked at again: the clipboard. NVDA does not watch it, so "nothing NVDA can see changed" is no answer for a copy
		# (the owner's "Yes, check it", 2026-12-12). A program may put the text there a moment after the keys.
		wanted = selected[1] if selected else None
		clipAfter = readClipboard()
		end = time.monotonic() + CLIPBOARD_SECONDS
		while time.monotonic() < end and (clipAfter is None or (
				clipBefore is not None and clipAfter == clipBefore and wanted is not None
				and readback._words(clipAfter) != readback._words(wanted))):
			time.sleep(0.1)
			clipAfter = readClipboard()
		clipSaid, onClipboard = readback.clipText(wanted, clipBefore, clipAfter, cut=clipboardJob == "cut")
		debuglog.log("readback", f"{names[0]}: {clipSaid}")
		if onClipboard is False:
			raise ToolError(f"Pressed {names[0]}, but {clipSaid[:1].lower()}{clipSaid[1:]}")
		# A copy that NVDA sees no other change for says only what the clipboard holds.
		shown = "" if clipboardJob == "copy" and keysSaid == readback.KEYS_SAME else f" {keysSaid}"
		return f"Pressed {names[0]}. {clipSaid}{shown}{closed}"

	def keysNote(task, names):
		"""Checked before the step: the keys are a field a model fills in, so they are held against the user's own words.
		"" where code read them from the step's own words (the agent says so, task.codeFilled), where the request names
		every one of them, or where the notes on Windows' own keys say of the key that it does what the request asks
		(verify.unsaidKeys). Else the sentence that says the model chose them, for a question that is asked whatever the
		settings say. Never refused: "copy this" is rightly done with a key."""
		filled = getattr(task, "codeFilled", None)
		if filled is not None and "keys" in filled:
			return ""
		unsaid = verify.unsaidKeys(saidBy(task), names, windowsKeyNotes())
		if not unsaid:
			return ""
		debuglog.log("verify", f"The user's own words do not name {', '.join(unsaid)}: asked about, whatever the settings say.")
		if len(unsaid) == 1:
			# Translators: Said at the start of the question before a key is pressed that the user's request does not name. {keys} is the key.
			return _("Your request does not name {keys}; the model chose it.").format(keys=unsaid[0])
		# Translators: Said at the start of the question before keys are pressed that the user's request does not name. {keys} are the keys.
		return _("Your request does not name {keys}; the model chose them.").format(keys=", ".join(unsaid))

	add("press_keys", "press keys in the program in front, as if the user typed them", pressKeys,
		{"keys": text("the keys, separated by commas, like alt+f, enter", maxLength=120)}, changes=True,
		# Before the step: the keys held against the user's own words (keysNote), a key with the NVDA key never pressed,
		# a button that buys asked about, and the window and the control read from NVDA before the question and after it.
		title="Pressing keys", readback=STATE, precheck=PLACE)

	def typeText(task, textToType, asked=""):
		# Checked before acting (claw/verify.py): the program, the window with its class, the control that has the focus
		# with its kind, class, name and states, and browse mode or focus mode, read from NVDA now. Where they do not
		# take typed text, nothing is asked and nothing is typed.
		before = placeNow()
		# On a web page in browse mode, a field of the page the user's words name is put into focus mode first, the way
		# NVDA's Enter does, and that is said (docs/PLAN-small-steps.md, S5; the owner, 2026-12-04: "Yes, and say so").
		words = ownWords(task, asked)
		# Today's date, where the words ask for it, is the clock's and never the model's (rightNow).
		textToType, fromClock = rightNow(task, textToType, words)
		field = webField(words, textToType) if before.get("browse") is True else None
		refusal = "" if field is not None else verify.typing(before)
		if refusal:
			debuglog.log("verify", verify.checked(before))
			raise ToolError(refusal)
		# Where Windows sends keys before the question, read from Windows itself.
		keysBefore = keyboardFacts()
		way = verify.EMPTY
		# Before the step: the text a model wrote is held against the user's own words (typedNote); where it is not in
		# them, the question is asked whatever the settings say, and says so.
		note = "" if fromClock else typedNote(task, textToType, words)
		if field is not None:
			# Before the step: where the field already holds text, the user is asked what becomes of it (fieldBefore).
			way, wasAsked = fieldBefore(field, textToType, words, True, note or fromClock)
			if not wasAsked:
				typeAsk(typeQuestion(field["text"], textToType, way, True), note, fromClock)
		else:
			# Translators: Asked before VisionClaw types text for the user. {text} is the text.
			typeAsk(_("Type \"{text}\" into the program?").format(text=uncut(textToType)), note, fromClock)
		fromClock = f" {fromClock}" if fromClock else ""
		# Read again right before typing: the window and the control must be the ones asked about, and still take text.
		now = settled(before, verify.moved, verify.focusMoved)
		debuglog.log("verify", verify.checked(now))
		refusal = verify.moved(before, now) or verify.focusMoved(before, now) or (
			"" if field is not None else verify.typing(now))
		if refusal:
			raise ToolError(refusal)
		inFocus = ""
		if field is not None:
			now = intoFocusMode(task, field)
			debuglog.log("verify", verify.checked(now))
			refusal = verify.typing(now)
			if refusal:
				raise ToolError(refusal)
			inFocus = " " + verify.FOCUS_MODE_TEXT.format(field=field["text"])
			# Once the focus is in the field: read again, and what it holds selected or the caret put after it.
			way, held = fieldReady(task, field, textToType, words, way, True, keysBefore)
			if way is None:
				return "Nothing was typed, as you chose." + inFocus
			ready = readyToType(keysBefore, getattr(task, "cancel", None))
			debuglog.log("verify", f"Before typing, Windows sends keys to: {keysWhere(ready)}.")
			# After the step: the read-back is exact for a field (readback.fieldHolds).
			before, after, again = typeAndLook(task, textToType, (ready or {}).get("layout") or 0,
				lambda found: readback.fieldHolds(textToType, held, found, way), True)
			how = {verify.REPLACE: f", in place of the text the {field['text']} held",
				verify.ADD: f", after the text the {field['text']} held"}.get(way, "")
			return (f"Typed: {uncut(textToType)}{how}.{fromClock}{again} "
				f"{readback.filledText(textToType, held, after, way)}{inFocus}")
		# Windows sends typed keys to the window that has its keyboard focus: VisionClaw waits until the user's keys are up
		# and that window is the one there was before the question, and writes where it is to its log.
		ready = readyToType(keysBefore, getattr(task, "cancel", None))
		debuglog.log("verify", f"Before typing, Windows sends keys to: {keysWhere(ready)}.")
		before, after, again = typeAndLook(task, textToType, (ready or {}).get("layout") or 0)
		debuglog.log("verify", f"After typing, Windows sends keys to: {keysWhere(keyboardFacts())}.")
		return f"Typed: {uncut(textToType)}.{fromClock}{again} {readback.typedText(textToType, before, after)}{inFocus}"

	def typeAndLook(task, textToType, layout, holds=None, whole=False):
		"""The text typed into the control in focus, then looked at again (lookTyped); where the characters certainly
		reached nothing, the same text pressed as keys one by one, the way a keyboard types it. Gives (what the control held
		before, what it holds after, a sentence about the keys pressed one by one or ""). holds: what must be true of the
		control afterwards; the typed text somewhere in it unless given (for a field, exactly what it must hold). whole: the
		control is read as a field, with all its own text (_typedFacts)."""
		holds = holds or (lambda found: readback.holdsTyped(textToType, found))
		before = _safe(lambda: onMain(_typedFacts, None, whole), None)
		onMain(typeUnicode, textToType)
		# Looked at again: whether the typed text is in the control in focus; a password field is never read.
		after = lookTyped(task, holds, whole)
		again = ""
		if not holds(after) and readback.nothingArrived(before, after):
			debuglog.log("verify", f"The typed characters reached nothing; Windows sends keys to: {keysWhere(keyboardFacts())}.")
			if host.LINUX:
				again = " The characters seem not to have reached the program."  # they were keys already (onlinux/keys.py)
			elif onMain(typeKeys, textToType, layout):
				after = lookTyped(task, holds, whole)
				again = (" The characters did not reach the program, so VisionClaw pressed the keys one by one instead."
					if holds(after) else " Pressing the keys one by one reached nothing too.")
			else:
				again = " The keyboard layout has no plain key for every character, so the keys were not pressed one by one."
		return before, after, again

	# The three choices where a field already holds text, and how long Control+A may take to select it.
	SELECT_SECONDS = 0.6

	def heldCount(held):
		"""How much text a field holds, in words: only how much, never what."""
		count = len(readback.fieldText(held) or "")
		return "1 character" if count == 1 else f"{count} characters"

	def typeQuestion(fieldName, typed, way, browse):
		"""The usual question before text is typed into a field, which says what becomes of the text the field holds where
		the user's own words said it."""
		form = {"field": fieldName, "text": uncut(typed)}
		if browse:
			if way == verify.REPLACE:
				# Translators: Asked before VisionClaw puts a field of a web page into focus mode and replaces its text. {field} is the field, {text} the text.
				return _("Put the {field} into focus mode and type \"{text}\" into it, in place of the text it holds?").format(**form)
			if way == verify.ADD:
				# Translators: Asked before VisionClaw puts a field of a web page into focus mode and types after its text. {field} is the field, {text} the text.
				return _("Put the {field} into focus mode and type \"{text}\" into it, after the text it holds?").format(**form)
			# Translators: Asked before VisionClaw puts a field of a web page into focus mode and types into it. {field} is the field, {text} the text.
			return _("Put the {field} into focus mode and type \"{text}\" into it?").format(**form)
		if way == verify.REPLACE:
			# Translators: Asked before VisionClaw replaces the text of a field. {text} is the text, {field} the field.
			return _("Type \"{text}\" into {field}, in place of the text it holds?").format(**form)
		if way == verify.ADD:
			# Translators: Asked before VisionClaw types after the text of a field. {text} is the text, {field} the field.
			return _("Type \"{text}\" into {field}, after the text it holds?").format(**form)
		# Translators: Asked before VisionClaw types into a field. {text} is the text, {field} the field.
		return _("Type \"{text}\" into {field}?").format(**form)

	def saidBy(task):
		"""The user's own request: as it was understood, as it was said, and as it was before a follow-up was written out."""
		return " ".join(str(getattr(task, name, "") or "") for name in ("request", "said", "original")).strip()

	def modelWrote(task):
		"""Whether the step's "asked" was written by a model: the agent says which fields code filled in from the user's
		own words (task.codeFilled, claw/agent.py), and in a plan a model wrote itself "asked" is not among them. Where
		nothing says (a tool called without the agent), the words given are the caller's, as before."""
		filled = getattr(task, "codeFilled", None)
		return filled is not None and "asked" not in filled

	def ownWords(task, asked):
		"""The user's own words for a step: the part of the request the step is for, where code filled it in; else the
		request itself. In a plan a model wrote itself the model fills in "asked" too, and what a model wrote is never
		what its choice is held against."""
		if asked and not modelWrote(task):
			return asked
		return getattr(task, "request", "") or ""

	def nameIn(task, asked, wrote, nouns, pointed=False, own=""):
		"""The name the user's own words give to a thing (verify.nameGiven), or "": looked for in the step's own words where
		code filled them in (own: a field of the step that code filled in from the user's words; else "asked"), then in
		the request as it was understood, as it was said and as it was before a follow-up was written out; each on its
		own, so that no name runs from one wording into the next. The step's own words come first: of two things
		asked for in one request, each has its own name."""
		for words in (own, ownWords(task, asked), getattr(task, "request", ""), getattr(task, "said", ""), getattr(task, "original", "")):
			given = verify.nameGiven(words, wrote, nouns, pointed) if words else ""
			if given:
				return given
		return ""

	def typedNote(task, typed, words):
		"""Checked before the step: the text to be typed is a field a model fills in, so it is held against the user's own
		words: the request as it was understood, as it was said, and the part this step is for where the task has none. In
		them: "". Not in them: a model wrote it, and the sentence that says so, for a question that is asked whatever the
		settings say (typeAsk). Never refused: the user may have asked for text to be written. Where the caller says where the
		text is from (task.typedLead: the VisionClaw chat's answer, Group 8b, idea 14), that sentence is the note."""
		lead = str(getattr(task, "typedLead", "") or "").strip()
		if lead:
			return lead
		if verify.typedSaid(saidBy(task) or words or "", typed):
			return ""
		debuglog.log("verify", "The text to type is not in the user's own words: it is asked about, whatever the settings say.")
		# Translators: Said at the start of the question before typing, where the text is not in the user's own request.
		return _("The text to type is not in your own words; the model wrote it.")

	def rightNow(task, typed, words):
		"""Checked before the step: what plain code knows is never left to a model. Where the user's own words ask to have
		today's date typed (verify.nowAsked), the date is read from this computer's clock (todayText) and takes the place
		of whatever the model wrote. Gives (the text to type, the sentence that says where it is from, or "")."""
		if verify.nowAsked(saidBy(task) or words or "") != verify.DATE:
			return typed, ""
		known = _safe(lambda: todayText(), "")
		if not known:
			return typed, ""
		debuglog.log("verify", f"The user's words ask for today's date: {known}, from the clock; the model's text is not used.")
		# Translators: Said at the start of the question before typing and in the answer, where the user asked to have today's date typed.
		return known, _("Today's date is taken from this computer's clock, not from the model.")

	def typeAsk(question, note="", lead=""):
		"""The question before typing: the usual one, which the user can turn off; with a note (typedNote) it is asked
		whatever the settings say, and begins with the note. lead: a sentence the usual question begins with (rightNow)."""
		if note:
			mustAgree(f"{note} {question}")
		else:
			confirm(f"{lead} {question}".strip())

	def heldChoice(fieldName, typed, held, browse, note=""):
		"""Asked every time a field already holds text and the user's own words do not say what becomes of it (the owner,
		2026-12-05: "Ask every time"), whatever the settings say: replace it, add to it, or stop. Gives verify.REPLACE or
		verify.ADD; stopping, or closing the question, ends the step with nothing done (UserSaidNo)."""
		form = {"field": fieldName, "text": uncut(typed), "count": heldCount(held)}
		if browse:
			# Translators: Asked where a field of a web page already holds text. {field} is the field, {count} how much text it holds, {text} the text to type.
			question = _("The {field} already holds text, {count}. Replace that with \"{text}\", add \"{text}\" after it, or "
				"stop? It is put into focus mode for the typing. \"Undo that\" cannot put back what the field held.").format(**form)
		else:
			# Translators: Asked where a field already holds text. {field} is the field, {count} how much text it holds, {text} the text to type.
			question = _("The {field} already holds text, {count}. Replace that with \"{text}\", add \"{text}\" after it, or "
				"stop? \"Undo that\" cannot put back what the field held.").format(**form)
		if note:
			question = f"{note} {question}"
		# Translators: The three choices where a field already holds text.
		choice = asked(question, [_("Replace it"), _("Add to it"), _("Stop")], stop=(2,))
		return (verify.REPLACE, verify.ADD)[choice]

	def fieldBefore(found, typed, words, browse, note=""):
		"""Checked before the step, before the field is opened or anything is asked about the typing: what a field of a web
		page holds now, read from its object (never a password field's). Where it holds text, what becomes of it: what the
		user's own words say (verify.fillWay), else the user is asked (heldChoice). Gives (the way: verify.EMPTY, REPLACE or
		ADD; whether the user was asked here, so that the usual question is not put as well). A field that cannot be read
		yet counts as empty, and is read again once the focus is in it (fieldReady)."""
		def read():
			# On NVDA's main thread: its objects cannot be reached from the request's own thread. Found inside NVDA on
			# 2026-12-05: read from that thread, the field counted as empty, and the user was asked twice.
			obj = found["web"].obj
			return _typedFacts(obj, True) if obj is not None else None

		held = _safe(lambda: onMain(read), None)
		debuglog.log("verify", "Before the question, the field " + (
			"could not be read." if held is None else "is a password field, which is never read." if held.get("protected")
			else f"holds {heldCount(held)} of text ({'its own text' if 'text' in held else 'its value'} was read)."))
		if not readback.fieldText(held):
			return verify.EMPTY, False
		way = verify.fillWay(words, typed)
		if way:
			return way, False
		return heldChoice(found["text"], typed, held, browse, note), True

	def fieldReady(task, found, typed, words, way, onPage, keysBefore):
		"""Checked once the focus is in the field and before anything is typed: the field is read again (never a password
		field's). Empty: nothing more. Holding text that was not there, or could not be read, when the way was chosen: what
		the user's own words say, else the user is asked now. Then, to replace, Control+A in the field, checked: where NVDA
		reads the selection, all of the text must be selected (verify.allSelected), else nothing is typed; to add, the caret
		is put after the text with Control+End. Gives (the way, what the field held); the way is None where the user chose
		to stop here."""
		from keyboardHandler import KeyboardInputGesture
		held = _safe(lambda: onMain(_typedFacts, None, True), None)
		debuglog.log("verify", "Before typing, the field in focus " + (
			"could not be read." if held is None else "is a password field, which is never read." if held.get("protected")
			else f"holds {heldCount(held)} of text ({'its own text' if 'text' in held else 'its value'} was read)."))
		if not readback.fieldText(held):
			return verify.EMPTY, held
		if way == verify.EMPTY:
			way = verify.fillWay(words, typed)
			if not way:
				try:
					way = heldChoice(found["text"], typed, held, False)
				except UserSaidNo:
					return None, held
				# After the question the focus must be in the field again, in focus mode, before anything is pressed.
				now = placeNow()
				if onPage and (now.get("browse") is not False or verify.inField(now, found["text"])):
					intoFocusMode(task, found)
		readyToType(keysBefore, getattr(task, "cancel", None))
		if way == verify.REPLACE:
			onMain(KeyboardInputGesture.fromName("control+a").send)
			end = time.monotonic() + SELECT_SECONDS
			time.sleep(0.05)
			selected = _safe(lambda: onMain(_typedFacts, None, True), None)
			while verify.allSelected(selected, found["text"]) and time.monotonic() < end:
				task.check()
				time.sleep(0.1)
				selected = _safe(lambda: onMain(_typedFacts, None, True), None)
			refusal = verify.allSelected(selected, found["text"])
			if refusal:
				debuglog.log("verify", "After Control+A, not all of the field's text is selected: nothing is typed.")
				raise ToolError(refusal)
		else:
			onMain(KeyboardInputGesture.fromName("control+end").send)
			time.sleep(0.1)
		return way, held

	def fieldNamed(name, callsField, fields):
		"""Of the fields that take typed text, the one a name from the user's words fits, or the one field there is where
		the words only call it a field ("the search box"); None where none, or more than one, fits."""
		plain = [item.get("plain") or item["text"] for item in fields]
		index = match.best(name, plain) if plain else None
		if index is not None and match.fits(name, plain[index]):
			return fields[index]
		fitting = [i for i, label in enumerate(plain) if match.fits(name, label)]
		if len(fitting) == 1:
			return fields[fitting[0]]
		if callsField and len(fields) == 1:
			return fields[0]
		return None

	def webField(words, typed):
		"""The field of the web page in front that the user's words ask to type into (verify.fieldWords), or None: the
		field whose name they give, or the page's one field that takes typed text where they call it a field ("the search
		box"). A field the page does not have is never guessed, and a list to choose from is no field to type into."""
		name, callsField = verify.fieldWords(words, typed)
		if not name:
			return None
		found = _safe(lambda: onMain(webtools.pageItems))
		return fieldNamed(name, callsField, [item for item in (getattr(found, "items", None) or []) if verify.takesText(item)])

	def pageField(items, words, typed, reference):
		"""Checked before anything is done: the field of the page to type into. The one the user's own words name, among
		the fields that take typed text; where the words name none, the one a model named, by its number or name. A list to
		choose from, a button or a link is never typed into, and a field the words name that is not there is never guessed:
		each ends the step with a sentence that names the fields there are. Found inside NVDA on 2026-12-05: a model named
		"Search button", and the text went into wikipedia.org's language list."""
		typable = [item for item in items if verify.takesText(item)]
		others = "The fields to type into here are: " + ", ".join(item["text"] for item in typable) + "." if typable else (
			"VisionClaw found no field to type into on this page.")
		name, callsField = verify.fieldWords(words, typed) if words else ("", False)
		if name:
			found = fieldNamed(name, callsField, typable)
			if found is not None:
				return found
			lists = [item for item in items if item.get("kind") in webtools.FIELD_KINDS and not verify.takesText(item)]
			listed = fieldNamed(name, False, lists)
			if listed is not None:
				raise ToolError(f"Nothing was typed: the {listed['text']} is a list to choose from, and VisionClaw does not "
					f"type into it. {others}")
			raise ToolError(f"Nothing was typed: VisionClaw does not guess a field, and none on this page to type into is "
				f"called \"{name}\". {others}")
		index = match.itemIndex(reference, [item.get("plain") or item["text"] for item in items])
		if index is not None and verify.takesText(items[index]):
			return items[index]
		if index is None and verify.callsField(reference) and len(typable) == 1:
			return typable[0]
		what = f"the {items[index]['text']}" if index is not None else f"\"{reference}\""
		raise ToolError(f"Nothing was typed: {what} is no field to type into, and VisionClaw does not type there. {others}")

	def intoFocusMode(task, field):
		"""A field of the web page put into focus mode the way NVDA's Enter does (webtools.activate), checked: the place
		is read until NVDA says the page is in focus mode (gototools.spot, the page's passThrough) and the focus is on
		something that takes typed text (verify.inField), at most verify.FOCUS_MODE_SECONDS. Where it is not, nothing is
		typed and that is said."""
		onMain(webtools.activate, field)
		end = time.monotonic() + verify.FOCUS_MODE_SECONDS
		now = placeNow()
		while (now.get("browse") is not False or verify.inField(now, field["text"])) and time.monotonic() < end:
			task.check()
			time.sleep(verify.LOOK_SECONDS)
			now = placeNow()
		if now.get("browse") is not False:
			raise ToolError(verify.NOT_FOCUS_MODE.format(field=field["text"]))
		refusal = verify.inField(now, field["text"])
		if refusal:
			raise ToolError(refusal)
		return now

	def lookTyped(task, holds, whole=False):
		"""The control in focus read after typing, again for up to TYPED_SECONDS until it holds what it must (holds)."""
		time.sleep(KEYS_SETTLE_SECONDS)
		after = _safe(lambda: onMain(_typedFacts, None, whole), None)
		end = time.monotonic() + max(0.0, TYPED_SECONDS - KEYS_SETTLE_SECONDS)
		while after and not holds(after) and time.monotonic() < end:
			task.check()
			time.sleep(0.1)
			after = _safe(lambda: onMain(_typedFacts, None, whole), None)
		return after

	registry.add(Tool("type_text", "type text into the program in front", guarded(notOwn(
		lambda task, text, asked="": typeText(task, text, asked))), {
			"text": text("the text to type", maxLength=400),
			"asked": text("what the user asked for, in their own words", maxLength=300, auto=True),
		# Before the step: the place read now must take typed text (verify.typing), a field the words name is found and
		# opened, checked; the text held against the user's own words (typedNote).
		}, changes=True, title="Typing", readback=STATE, precheck=PLACE))

	def nameControl(task, name, asked=""):
		# Checked before the step (the owner's rule of 2026-12-05; his "Give each its check" of 2026-12-12): the name is a
		# field a model fills in, and it is kept as the user's own name for the object, which NVDA then says in place of
		# any label. So it is held against the user's own words (verify.nameGiven): the name they give is used whatever
		# the model wrote. Where they give none, a name a model wrote is not kept: the object is named from its picture,
		# as NVDA+Shift+Alt+B does (nametools.Namer.askHere), which checks the name and says "probably" where it is not
		# sure. Called without the agent (nothing says which fields code filled in), it is as it was.
		if getattr(task, "codeFilled", None) is not None:
			given = nameIn(task, asked, name, verify.CONTROL_NOUNS, pointed=True)
			if not given:
				debuglog.log("verify", f"The user's own words give no name; the model wrote {name!r}. It is not kept: the object is named from its picture.")
				why = onMain(plugin.namer.askHere)
				if why:
					raise ToolError(why)
				return (
					"Your request does not say what to call it, and VisionClaw keeps no name that a model wrote without "
					"looking. The object where you are is being named from its picture now. Its name is said when it "
					"comes, with probably in front where that is not sure. To give it a name of your own, say what to "
					"call it, or press NVDA+Alt+N.")
			if match.plain(given) != match.plain(name):
				debuglog.log("verify", f"The user's words give the name {given!r}; the model wrote {name!r}. The user's name is used.")
			name = given

		def work():
			# The object where the user is, or in browse mode the control at the cursor: the same as NVDA+Alt+N.
			here = plugin.namer.current()
			if not isinstance(here, dict):
				raise ToolError(here or "Nothing here can be named.")
			return plugin.namer.giveName(here, name.strip())
		# Looked at again: the file of names is read back from the disk.
		if onMain(work) is False:
			return (f"The object where you are is called {name} for now, but when the file of names was read again it "
				"did not hold the name, so NVDA will not say it after a restart.")
		return f"The object where you are is now called {name}. NVDA says that name from now on."

	add("name_control", "give the focused button, which has no useful name, a name that NVDA will say from now on",
		nameControl, {
			"name": text("the new name, 1 to 4 words", maxLength=40),
			"asked": text("what the user asked for, in their own words", maxLength=300, auto=True),
		# Before the step: the name is held against the user's own words; where they give none, no model's name is kept.
		}, changes=True, title="Naming the button", readback=FILE, precheck=WORDS)

	# Settings.
	def findSetting(task, words):
		found = onMain(_findSettings, words)
		if not found:
			# No examples here: a small model copies an example as if it were the answer.
			raise ToolError("No setting matches those words. Use the words of the request that say what the setting does.")
		return "\n".join(found)

	add("find_setting", "find NVDA settings by describing them; gives each setting's id, value now and allowed values",
		findSetting, {"words": text("2 to 4 keywords for the setting, like: speech rate", maxLength=80,
			auto=lambda part: uncut(profiles.without(part)))},
		looks=True, title="Finding the setting")

	def setSetting(task, setting, value, asked):
		# Checked before the step (the owner's rule of 2026-12-05): in a plan a model wrote itself the model fills in
		# "asked" too, and what a model wrote is never what its choice is held against. The request itself then is.
		if modelWrote(task):
			asked = getattr(task, "request", "") or ""
		# "Only in this program": read from the user's own words by plain code (claw/profiles.py). The words
		# that say so name no setting, and are left out when the setting is compared with the request.
		words = computer.own(asked or task.request)
		# The program in front, so that "in" and its name alone says for which program: "in Space Trader".
		here = _safe(lambda: onMain(profiletools.front)[1]) or {}
		scope = profiles.scopeOf(words, here)
		everywhere = profiles.everywhere(words)
		about = profiles.without(computer.own(asked), here) if asked else ""

		def work():
			found = _resolveSetting(setting)
			if found is None:
				raise ToolError(f"There is no setting with the id {setting}. Copy an id exactly from find_setting.")
			# Only the setting the user asked about may be changed, whatever a model decided.
			if about and not related(about, found.id, found.label):
				# Where no setting find_setting found is about the request, no other choice can work: said at once, and not
				# tried again (found inside NVDA on 2026-11-25: "turn on darkmode" went round three times among NVDA's
				# settings, none of which is about dark mode, and the user was asked twice whether to try again).
				listed = []
				for step in reversed(getattr(task, "steps", None) or []):
					if step.tool == "find_setting" and step.result:
						listed = shapes.idsIn(step.result)
						break
				if listed and not any(related(about, one.id, one.label) for one in
						filter(None, (_resolveSetting(ident) for ident in listed))):
					raise ToolError(
						f"Nothing was changed: none of the NVDA settings that were found is about \"{uncut(about)}\", and "
						"VisionClaw does not change a setting nobody asked about. It may not be one of NVDA's settings. If it is a "
						"setting of Windows or of the program in front, say so, as in: of Windows, or in this program.")
				raise ToolError(
					f"The user asked: \"{uncut(asked)}\". That says nothing about {found.label}. "
					"Choose the setting from find_setting that the request is about. If none is, this cannot be done.")
			new = found.parse(value)
			old = found.shown()
			# The value a model wrote is held against the user's own words (valueChecked): what the words say wins, and a
			# value they do not say is asked about whatever the settings say, in a question that says so.
			new, note = valueChecked(task, found, new, words)
			if found.id == "speech.volume":
				verdict, why = drivers.judgeVolume(new, _driverState()[drivers.DISPLAY][0])
				if verdict == drivers.REFUSE:
					raise Refused(why)
				if verdict == drivers.WARN:
					return found, new, old, found.read(), f"{note} {why} ".lstrip() + _("Change {setting} from {old} to {new}?").format(
						setting=found.label, old=old, new=found.shown(new)), True, note
			# Translators: Asked before VisionClaw changes an NVDA setting.
			return found, new, old, found.read(), f"{note} ".lstrip() + _("Change {setting} from {old} to {new}?").format(
				setting=found.label, old=old, new=found.shown(new)), bool(note), note
		found, new, old, before, question, risky, note = onMain(work)
		# A setting that already has the value asked for is not changed and not written down: said as it is (found inside
		# NVDA on 2026-12-01: "was on and is now on", and "undo that" then had nothing to put back).
		if scope is None and not everywhere and _safe(lambda: onMain(found.shown, new)) == old:
			return f"{found.label.capitalize()} is already {old}, so nothing was changed."
		if scope is not None:
			return setForProgram(task, scope, found, new, question, risky, words)
		# Everywhere, or only in the program in front? NVDA writes a change to the profile that is on. So where the
		# program in front has settings of its own, the user's words decide, and where they do not say, the user is
		# asked: the difference between everywhere and here is never left to chance.
		own, byHand, module, facts = _safe(lambda: onMain(profiletools.onTop)) or ("", "", None, {})
		if byHand and everywhere:
			return profiles.manualOn(byHand)
		if own:
			program = profiles.shown(facts)
			if not everywhere:
				# Translators: Put before the question about a change, so the user can tell if it is what they asked for.
				said = (_("You asked: {request}").format(request=uncut(asked)).rstrip(".") + ". ") if asked else ""
				said += f"{note} " if note else ""
				chosen = plugin.clawAsk(
					said + profiles.whichQuestion(found.label, old, found.shown(new), program), profiles.whichChoices(program))
				if chosen == 0:
					return setForProgram(task, {"program": "", "words": ""}, found, new, question, risky, words, agreed=True)
				if chosen != 1:
					raise UserSaidNo()
			else:
				whole = question.rstrip("?") + ", everywhere?"
				if asked:
					whole = _("You asked: {request}").format(request=uncut(asked)).rstrip(".") + ". " + whole
				mustAgree(whole) if risky else confirm(whole)
			app = (facts.get("app") or "").lower()
			profiletools.settle(lambda: onMain(profiletools.front)[1]["app"].lower() == app, task.check)

			def everywhereWork():
				_own, _byHand, module, _facts = profiletools.onTop()
				return profiletools.writeBase(module, found, raw=value)
			try:
				was, beforeBase, newBase, nowBase, kept = onMain(everywhereWork)
			except profiletools.NotPossible as e:
				return str(e)
			plugin.changes.add(found.id, found.label, beforeBase, newBase, was, nowBase, asked or task.request)
			return profiles.everywhereDone(found.label.capitalize(), was, nowBase, program, kept) + profiles.othersKeep(
				[name for name in _safe(lambda: onMain(profiletools.holders, found.path, own), []) or [] if name != program])
		if byHand:
			question += " " + profiles.manualTakes(byHand)
			risky = True
		if profiles.NARROWS.search(words):
			# The words narrow the request down, and no program could be read from them. The user is told what
			# will happen, whatever the settings say, before anything is changed everywhere.
			# Translators: Added to the question about a change when the user's words seem to narrow it down.
			question += " " + _("This will apply in every program.")
			risky = True
		if asked:
			# Translators: Put before the question about a change, so the user can tell if it is what they asked for.
			question = _("You asked: {request}").format(request=uncut(asked)).rstrip(".") + ". " + question
		mustAgree(question) if risky else confirm(question)
		onMain(found.write, new)
		now = onMain(found.shown)
		# Every change is written down, so that it can be put back.
		plugin.changes.add(found.id, found.label, before, new, old, now, asked or task.request)
		said = f"{found.label.capitalize()} was {old} and is now {now}."
		if byHand:
			return f"{said} {profiles.manualTakes(byHand)}"
		# Programs that have a value of their own for this keep it: said, so that "it did not change in Word" is
		# no surprise.
		return said + profiles.othersKeep(_safe(lambda: onMain(profiletools.holders, found.path), []) or [])

	def setForProgram(task, scope, found, new, question, risky, words, agreed=False):
		"""Change a setting for the program in front only, in NVDA's configuration profile for it."""
		try:
			_module, facts, profile = onMain(profiletools.check, scope["program"], found.id)
		except profiletools.NotPossible as e:
			return str(e)
		program = profiles.shown(facts)
		question = (
			# Translators: Put before the question about a change, so the user can tell if it is what they asked for.
			_("You asked: {request}").format(request=uncut(words)).rstrip(".") + ". "
			+ profiles.question(program, profile is None) + " " + question)
		# A new profile changes how NVDA behaves in a program from now on: always asked about. Where the user has
		# just chosen "only in this program" in a question, that was the asking.
		if not agreed:
			mustAgree(question) if (risky or profile is None) else confirm(question)
		# The question was a window of NVDA. NVDA needs a moment to see that the program is in front again.
		app = facts["app"].lower()
		profiletools.settle(lambda: onMain(profiletools.front)[1]["app"].lower() == app, task.check)

		def work():
			# The question was a window of NVDA; the program is in front again now. Everything from here to the
			# write happens in one go on NVDA's main thread, so that nothing can come in between.
			module, facts, _profile = profiletools.check(scope["program"], found.id)
			name, created = profiletools.activate(module)
			try:
				old, before = found.shown(), found.read()
				profiletools.write(name, found, new)
			except Exception:
				if created:
					profiletools.forget(name)
				raise
			return name, created, old, before, found.shown(), profiles.shown(facts)
		try:
			name, created, old, before, now, program = onMain(work)
		except profiletools.NotPossible as e:
			return str(e)
		plugin.changes.add(found.id, found.label, before, new, old, now, words, profile=name, program=program)
		return profiles.done(found.label.capitalize(), old, now, program, name, created)

	def valueChecked(task, found, new, words):
		"""Checked before the step: the value of a setting is a field a model fills in where code could not read it from
		the step's own words (the agent says which fields code filled in, task.codeFilled). It is held against the user's
		own words (claw/verify.py): on or off as the words say it, and "toggle" as the other of what it is now, win over
		what the model wrote; a number counts as said where the words hold it or the direction it goes in; a choice where
		the words hold its name. Gives (the value to write, the sentence that says the model chose it, or ""). With the
		sentence the question is asked whatever the settings say. Called without the agent, the value is the caller's, as
		before. Main thread."""
		filled = getattr(task, "codeFilled", None)
		if filled is None or "value" in filled:
			return new, ""
		shown = found.shown(new)
		if found.kind == "bool":
			said = verify.boolSaid(words, found.read(), shapes.onOffSaid(words))
			if said is not None:
				if said != new:
					debuglog.log("verify", f"The user's own words say {found.shown(said)} for {found.label}; the model wrote {shown}. The words win.")
				return said, ""
		elif found.kind == "number":
			if verify.numberSaid(words, new, found.read()):
				return new, ""
		elif verify.optionSaid(words, shown):
			return new, ""
		debuglog.log("verify", f"The user's own words do not say {shown} for {found.label}: asked about, whatever the settings say.")
		# Translators: Said at the start of the question before a setting is changed to a value that is not in the user's request. {value} is the value.
		return new, _("Your request does not say {value}; the model chose it.").format(value=shown)

	add("set_setting", "change one NVDA setting", setSetting, {
		"setting": text("the id of the setting, copied from find_setting", maxLength=80),
		"value": text("the new value: on, off, a number, +10 or -10 to change a number, or one of the allowed values",
			maxLength=60),
		"asked": text("what the user asked for, in their own words", maxLength=300, auto=True),
	# Before the step: the setting held against the user's own words (related; in a plan a model wrote itself, against
	# the request), and the value held against them too (valueChecked).
	}, changes=True, before="find_setting", title="Changing the setting", readback=STATE, precheck=WORDS)

	def undoChange(task, what, only=None):
		def known(change):
			named, also = settingWords(change["setting"], change["label"])
			return named | also
		if only is not None:
			change = only
		else:
			pending = plugin.changes.pending()
			change, reason = changes.choose(what, pending, known)
			if reason == "nothing":
				return "VisionClaw has not changed any setting, so there is nothing to put back."
			if reason == "other":
				return (
					"VisionClaw has not changed that, so it cannot put it back. What it has changed, and can put back:\n"
					+ plugin.changes.text())
			# "Undo that" puts back everything the last request changed at once, as one script that set two values
			# (claw/changes.together; found inside NVDA on 2026-11-25), each its own way and each said.
			if not changes.meant(what):
				group = changes.together(pending)
				if len(group) > 1:
					return " ".join(undoChange(task, what, only=one) for one in group)

		if str(change["setting"]).startswith("classicspeech:"):
			# What VisionClaw changed in the add-on ClassicSpeech: put back with that add-on's own calls.
			from . import partnertools
			return partnertools.undoClassic(plugin, change, confirm)
		if str(change["setting"]).startswith("ownfix:"):
			# A correction of VisionClaw's own code: the function as it was is used again (diagnosetools.py).
			from . import diagnosetools
			return diagnosetools.undoFix(plugin, change, confirm)
		if str(change["setting"]).startswith("file:"):
			# What VisionClaw did to a file of the user's: turned round by the tool that did it.
			try:
				return computertools.undoFile(plugin, change, confirm, mustAgree)
			except OSError as e:
				raise ToolError(f"It could not be put back. {e}")
		kind = changes.kindOf(change)
		if kind in (changes.PS, changes.LEARN, changes.ENGINE, changes.GOOSE, changes.ON_LINUX):
			# What a PowerShell script changed, or what VisionClaw wrote down by itself: put back by the part of
			# VisionClaw that made it, which says so to the plugin (plugin.undoers). It is never taken for a setting
			# of NVDA. Nothing records such a change yet.
			undo = (getattr(plugin, "undoers", None) or {}).get(kind)
			if undo is None:
				raise ToolError(
					f"VisionClaw cannot put {change['label']} back from here: the part of VisionClaw that changed it "
					"is not running. Nothing was changed.")
			return undo(plugin, change, confirm)

		profile = change.get("profile") or ""

		def work():
			found = _resolveSetting(change["setting"])
			if found is None:
				raise ToolError(f"The setting {change['label']} is not there any more, so it cannot be put back.")
			# A setting that was changed for one program is put back while that program's profile is the one
			# NVDA writes to, and never anywhere else.
			if profile and profiletools.top() != profile:
				return found, None, None
			return found, found.shown(), found.shown(change["old"])
		found, now, back = onMain(work)
		program = change.get("program") or profile
		if profile and now is None:
			return profiles.undoElsewhere(found.label, program)
		where = f" in {program}" if profile else ""
		if now == back:
			plugin.changes.markUndone(change)
			return f"{found.label.capitalize()}{where} is already {back}, as it was before VisionClaw changed it."
		# Translators: Asked before VisionClaw puts a setting back to what it was. {where} is empty, or says in which program.
		confirm(_("Put {setting}{where} back from {now} to {old}, as it was before VisionClaw changed it?").format(
			setting=found.label, where=where, now=now, old=back))
		if profile:
			# While the question was open NVDA had the program's profile turned off; it is on again a moment
			# after the program is in front.
			profiletools.settle(lambda: onMain(profiletools.top) == profile, task.check)

		def putBack():
			if profile:
				profiletools.write(profile, found, change["old"])
				return found.shown()
			# A change that was made everywhere is put back in NVDA's normal configuration, also while the program
			# in front has a profile of its own that is on.
			own, byHand, module, _facts = profiletools.onTop()
			if byHand:
				raise profiletools.NotPossible(profiles.manualOn(byHand))
			if own:
				return profiletools.writeBase(module, found, value=change["old"])[3]
			found.write(change["old"])
			return found.shown()
		try:
			after = onMain(putBack)
		except profiletools.NotPossible as e:
			return profiles.undoElsewhere(found.label, program) if profile else str(e)
		plugin.changes.markUndone(change)
		return f"{found.label.capitalize()}{where} was {now} and is back to {after}, as it was before."

	add("undo_change", "put a setting back to what it was before VisionClaw changed it", undoChange,
		{"what": text("which change to undo, in the user's words", maxLength=300, auto=True)},
		changes=True, title="Putting it back", readback=STATE)

	add("list_changes", "say which settings VisionClaw has changed, and from what to what",
		lambda task: plugin.changes.text() or "VisionClaw has not changed any setting.",
		looks=True, title="Looking up what was changed", tell=VERBATIM)

	# Settings that one program has for itself, in NVDA's configuration profiles (claw/profiles.py).
	def programSettings(task, asked):
		return profiles.listText(onMain(profiletools.listed, plugin.changes.pending()))

	add("program_settings", "say which programs have NVDA settings of their own, kept in NVDA's configuration profiles",
		programSettings, {"asked": text("what the user asked for, in their own words", maxLength=300, auto=True)},
		looks=True, title="Looking up which programs have their own settings", tell=VERBATIM)

	def removeProgramSettings(task, asked):
		program, profile = onMain(profiletools.profileFor, profiles.namedIn(asked or task.request))
		if profile is None:
			return profiles.noProfile(program)
		# It cannot be undone, so it is always asked about, whatever the settings say.
		mustAgree(profiles.removeQuestion(program, profile))
		try:
			onMain(profiletools.remove, profile)
		except profiletools.NotPossible as e:
			return str(e)
		# Looked at again: NVDA's profiles and triggers are read after the delete.
		listed, triggered = onMain(profiletools.stillThere, profile)
		if listed or triggered:
			raise ToolError(profiles.notRemoved(program, profile, listed, triggered))
		plugin.changes.markProfileGone(profile)
		return profiles.removed(program, profile)

	add("remove_program_settings",
		"delete the NVDA settings one program has for itself, so that NVDA behaves there as it does everywhere else",
		removeProgramSettings, {"asked": text("what the user asked for, in their own words", maxLength=300, auto=True)},
		changes=True, title="Removing the program's own settings", readback=STATE)

	# Commands.
	def commandsFor(known, words):
		"""The commands plain code finds for these words, best first. The commands NVDA lists come first; those without
		a description are looked at only when none of the listed ones fits, so that an unnamed script never pushes a
		described command aside."""
		found = []
		for documented in (True, False):
			pool = [c for c in known if c.documented == documented]
			found = [pool[i] for i in commands.find(words, [(c.scriptName, c.description, c.category) for c in pool], MAX_FOUND)]
			if found:
				break
		return found

	def findCommand(task, words):
		known = onMain(_commands)
		task.commands = known
		found = commandsFor(known, words)
		debuglog.log("command", f"Looked among {len(known)} commands for \"{words}\": found {[c.id for c in found]}")
		if not found:
			raise ToolError("No NVDA command matches those words. Use the words of the request that say what the command does.")
		return "\n".join(c.line() for c in found)

	add("find_command", "find NVDA commands by describing what they do; gives each command's id and its keys",
		findCommand, {"words": text("2 to 4 keywords for what the command does, like: window title", maxLength=80,
			auto=True)}, looks=True, title="Finding the command")

	def runCommand(task, command, asked):
		known = getattr(task, "commands", None) or onMain(_commands)
		index = match.best(command, [c.id for c in known], least=0.85)
		if index is None:
			raise ToolError(f"There is no command with the id {command}. Copy an id exactly from find_command.")
		chosen = known[index]
		# Checked before the step (the owner's rule of 2026-12-05): the command is a field a model fills in, so it is held
		# against the user's own words (commandNote). In a plan a model wrote itself, what the model wrote for "asked" is
		# put aside and the request is what counts, also for how often the key is pressed.
		words = ownWords(task, asked)
		note = commandNote(task, chosen, known, words)
		risk = _RISKY_COMMANDS.get(chosen.scriptName)
		if risk:
			# Translators: Asked before an NVDA command that can silence or close NVDA. {command} is the command.
			question = f"{risk} " + _("Run the command: {command}?").format(command=chosen.description or chosen.id)
			mustAgree(f"{note} {question}" if note else question)
		elif note:
			# A command the model chose is asked about whatever the settings say, and the question says so.
			# Translators: The end of the question before an NVDA command is run that the user's request does not name.
			mustAgree(f"{note} " + _("Run it?"))
		# Many commands do something else on a second or third press: the time once, the date twice. What the
		# user asked for decides how often, read from the command's own description by plain code.
		wanted = commands.presses(words, chosen.scriptName, chosen.description)
		# Where the user is before the command, to look again where NVDA says nothing (claw/readback.py).
		from . import gototools
		before = _safe(lambda: onMain(gototools.spot, False), {}) or {}
		with _SpeechCapture() as heard:
			start = onMain(_runCommand, chosen, wanted, heard)
			task.cancel.wait(COMMAND_SETTLE_SECONDS)
		said = " ".join(heard.texts[start:]).strip()
		debuglog.log("command", f"{chosen.id} ran. NVDA said: {said!r}")
		often = "" if wanted[-1] == 1 else f" {commands.pressText(wanted[-1])}"
		keys = f" Next time you can press {' or '.join(chosen.keys)}{often} for this." if chosen.keys else ""
		if said:
			# What NVDA said is its own report of what the command did.
			return f"NVDA said: {uncut(said).rstrip('.')}.{keys}"
		# NVDA said nothing: what the command did is read from where the user is now, never assumed.
		after = _safe(lambda: onMain(gototools.spot, False), {}) or {}
		looked = readback.keysText(before, after)
		ran = f"Ran the command: {(chosen.description or chosen.id).rstrip('.')}. NVDA said nothing"
		joined = f"{ran}, and a" + looked[1:] if looked.startswith("Afterwards NVDA reports the same") else f"{ran}. {looked}"
		return f"{joined}{keys}"

	def commandNote(task, chosen, known, words):
		"""Checked before the step: the command is a field a model fills in, so it is held against the user's own words.
		"" where nothing says which fields code filled in (a tool called without the agent: as before), where code filled
		the command in, or where the plain code that finds commands for find_command finds this one for the user's own
		words: the step's own part of the request, or the request as it was understood, as it was said, or as it was
		before a follow-up was written out. Else the sentence that says the model chose it, for a question that is asked
		whatever the settings say. Never refused: a command is asked for in many wordings."""
		filled = getattr(task, "codeFilled", None)
		if filled is None or "command" in filled:
			return ""
		said = [words] + ([str(getattr(task, name, "") or "") for name in ("request", "said", "original")] if modelWrote(task) else [])
		for own in dict.fromkeys(one for one in said if one.strip()):
			if any(c.id == chosen.id for c in commandsFor(known, own)):
				return ""
		debuglog.log("verify", f"The user's own words do not name the command {chosen.id}: asked about, whatever the settings say.")
		# Translators: Said at the start of the question before an NVDA command is run that the user's request does not name. {command} is what the command does.
		return _("Your request does not name the NVDA command \"{command}\"; the model chose it.").format(
			command=(chosen.description or chosen.id).rstrip("."))

	add("run_command", "run one NVDA command for the user", runCommand, {
		"command": text("the id of the command, copied from find_command", maxLength=60),
		"asked": text("what the user asked for, in their own words", maxLength=300, auto=True),
		# Before the step: the command held against the user's own words (commandNote); one they do not name is asked about.
	}, changes=True, before="find_command", title="Running the command", readback=STATE, precheck=WORDS)

	# Learning about NVDA.
	def searchHelp(task, words):
		found = plugin.knowledge.text(words, limit=3, chars=600)
		lessons = plugin.memory.search(words, limit=2)
		if lessons:
			found += "\n\nLearned earlier on this computer:\n" + "\n".join(f"- {t}" for t in lessons)
		# The user's own library, searched the same way.
		shelf = Knowledge(folder="")
		shelf.addSource("library", plugin.library.sections)
		inLibrary = shelf.text(words, limit=2, chars=600)
		if inLibrary:
			found = f"{found}\n\nFrom your library:\n{inLibrary}".strip()
		if not found.strip():
			raise ToolError("Nothing was found for those words. Try other words.")
		return found

	def updateGuides(task):
		# Going online is always asked about, whatever the settings say.
		# Translators: Asked before the developer guides are downloaded from the internet.
		mustAgree(_(
			"Download the latest NVDA Developer Guide from NV Access, and the NVDA Add-on Development Guide from the "
			"NVDA add-ons community on GitHub? Only these two requests are sent, with nothing about you or this "
			"computer. The guides are kept on this computer as text for the models to read."))
		result = guides.update(
			plugin.guidesDir, lambda url: net.fetchText(url, limit=guides.MAX_BYTES, hosts=guides.HOSTS), task.cancel)
		plugin.knowledge.replaceSource(guides.SOURCE, lambda: guides.load(plugin.guidesDir))
		plugin.devGuides.reload()
		return guides.summary(result)

	add("update_guides",
		"download the latest NVDA developer guide and NVDA add-on development guide from the internet and keep them "
		"for the models to read; only when the user asks for exactly this",
		updateGuides, changes=True, title="Getting the latest developer guides", tell=VERBATIM, readback=FILE)

	def guidesInfo(task, asked):
		# What VisionClaw knows, plain code says: which guides are here, from which day, and where.
		told = guides.storedText(plugin.guidesDir)
		if plugin.devGuides.here() and re.search(r"\b(open|show me the (files?|folder)|see the (files?|folder))\b", asked or "", re.IGNORECASE):
			try:
				onMain(host.startfile, plugin.guidesDir)
			except OSError as e:
				raise ToolError(f"The folder could not be opened ({e}). It is {plugin.guidesDir}.")
			told = "The folder with the developer guides is open in a window. " + told
		return told

	add("guides_info",
		"say which NVDA developer guides VisionClaw has downloaded to this computer, from which day and where they "
		"are kept, or open their folder; not for what the guides say about something",
		guidesInfo, {"asked": text("what the user asked for, in their own words", maxLength=300, auto=True)},
		looks=True, title="Looking at the developer guides", tell=VERBATIM)

	def removeGuides(task):
		if not plugin.devGuides.downloaded():
			return (
				"No developer guides were downloaded, so there is nothing to delete. "
				+ ("The copy that came with VisionClaw stays; it is part of the add-on." if plugin.devGuides.here() else "")).strip()
		# Translators: Asked before the downloaded developer guides are deleted.
		confirm(_(
			"Delete the NVDA developer guides from this computer? VisionClaw then no longer looks things up in them. "
			"They can be downloaded again at any time."))
		gone = guides.remove(plugin.guidesDir)
		plugin.knowledge.replaceSource(guides.SOURCE, lambda: guides.load(plugin.guidesDir))
		plugin.devGuides.reload()
		# Looked at again: the folder is read after the delete.
		still = guides.left(plugin.guidesDir)
		if not gone:
			raise ToolError("The developer guides could not be deleted. Their files are in the folder " + plugin.guidesDir + ".")
		if still:
			return (f"Deleted from this computer: the {' and the '.join(gone)}. When the folder was read again, the "
				f"{' and the '.join(still)} was still there; a program may have it open. Its files are in the folder "
				f"{plugin.guidesDir}.")
		return (
			f"Deleted from this computer: the {' and the '.join(gone)}. To have them again, ask VisionClaw to get the "
			"latest NVDA developer guides." + (
				" The copy that came with VisionClaw is used again." if plugin.devGuides.here() else ""))

	add("remove_guides", "delete the downloaded NVDA developer guides from this computer",
		removeGuides, changes=True, title="Deleting the developer guides", tell=VERBATIM, readback=FILE)

	# What VisionClaw can download for the user, whether it is here already, and the words that get it.
	add("downloads_info",
		"say what VisionClaw can download for the user on request, guides, lessons and notes, whether each is on this "
		"computer already, and what to say to get it; when the user asks what it can download, get or learn from",
		lambda task: offers.overview(plugin.downloadState()), looks=True,
		title="Looking at what can be downloaded", tell=VERBATIM)

	# Free material that teaches NVDA: the NVDA wiki, AFB's lessons and Hadley's workshops (claw/training.py).
	# The owner said yes to these three sources on 2026-11-18.
	def updateTraining(task):
		# Going online is always asked about, whatever the settings say. The question names every site.
		mustAgree(training.question())
		result = training.update(
			plugin.trainingDir, lambda url: net.fetchText(url, limit=training.MAX_BYTES, hosts=training.HOSTS), task.cancel)
		plugin.knowledge.replaceSource(training.SOURCE, lambda: training.load(plugin.trainingDir))
		return training.summary(result)

	add("update_training",
		"download free material that teaches NVDA from the internet, the NVDA wiki, the lessons of the American "
		"Foundation for the Blind and the workshops of Hadley, and keep it for looking things up; only when the "
		"user asks for exactly this",
		updateTraining, changes=True, title="Getting the free training material", tell=VERBATIM, readback=FILE)

	def trainingInfo(task, asked):
		# What VisionClaw has to read, said by plain code: the training material, and NVDA's own help as Markdown.
		told = training.storedText(plugin.trainingDir) + " " + helpfiles.listText(plugin.helpDir)
		if re.search(r"\b(open|show me the (files?|folder)|see the (files?|folder))\b", asked or "", re.IGNORECASE):
			folder = plugin.trainingDir if training.here(plugin.trainingDir) else plugin.helpDir
			if os.path.isdir(folder):
				try:
					onMain(host.startfile, folder)
				except OSError as e:
					raise ToolError(f"The folder could not be opened ({e}). It is {folder}.")
				told = f"The folder {folder} is open in a window. " + told
		return told

	add("training_info",
		"say which training material about NVDA VisionClaw has downloaded to this computer, from which day and "
		"where it is kept, and where NVDA's own help is kept as Markdown files, or open the folder; not for what "
		"the material says about something",
		trainingInfo, {"asked": text("what the user asked for, in their own words", maxLength=300, auto=True)},
		looks=True, title="Looking at the training material", tell=VERBATIM)

	def removeTraining(task):
		if not training.here(plugin.trainingDir):
			return "No training material is on this computer, so there is nothing to delete."
		# Translators: Asked before the downloaded training material is deleted.
		confirm(_(
			"Delete the downloaded NVDA training material from this computer? VisionClaw then no longer looks things "
			"up in it. It can be downloaded again at any time."))
		gone = training.remove(plugin.trainingDir)
		plugin.knowledge.replaceSource(training.SOURCE, lambda: training.load(plugin.trainingDir))
		# Looked at again: the folder is read after the delete, and what is still there is said.
		still = training.left(plugin.trainingDir)
		if not gone:
			raise ToolError("The training material could not be deleted. Its files are in the folder " + plugin.trainingDir + ".")
		return training.removedText(gone, still, plugin.trainingDir)

	add("remove_training", "delete the downloaded NVDA training material from this computer",
		removeTraining, changes=True, title="Deleting the training material", tell=VERBATIM, readback=FILE)

	add("search_help", "read NVDA's user guide, the developer guides and VisionClaw's notes on NVDA and its add-on system", searchHelp,
		{"words": text("2 to 4 keywords for what you need to know", maxLength=80, auto=True)}, looks=True,
		title="Reading up on it")

	def findNvda(task, words):
		found = inside.search(insideIndex(), words, MAX_FOUND)
		debuglog.log("inside", f"Looked inside NVDA for \"{words}\": found {[entry.name for entry in found]}")
		if not found:
			raise ToolError("Nothing inside NVDA matches those words. Use the words of the request that say what the thing does.")
		return "\n".join(uncut(entry.line()) for entry in found)

	add("find_nvda",
		"find functions, classes, modules, objects and values inside NVDA's own code and its add-ons' code by "
		"describing them; gives each one's dotted name and what it is",
		findNvda, {"words": text("2 to 4 keywords for what the thing does, or its name", maxLength=120, auto=True)},
		looks=True, title="Searching inside NVDA")

	add("inspect_nvda",
		"look closely at one thing inside NVDA's code: what a module, class, function or value is, how to call it, "
		"and what it holds or gives back now",
		lambda task, name: onMain(_inspect, name),
		{"name": text("its dotted name, copied from find_nvda", maxLength=120)}, looks=True, before="find_nvda",
		title="Looking inside NVDA", tell=VERBATIM)

	def objectInfo(task, object, asked):
		which = object if object in OBJECTS else objectOf(asked)

		def work():
			found = _theObject(which)
			if found is None:
				raise ToolError(f"NVDA has no such object now: {_OBJECT_NAMES[which].lower()}.")
			return objectAnswer(found, which, asked)
		result = onMain(work)
		debuglog.detail("object", result)
		return result

	add("object_info",
		"say what NVDA knows about one object: the focused control, the navigator object, the window in front, what "
		"is under the mouse, the desktop, or what the focused control is inside of; every fact, or the ones asked for",
		objectInfo, {
			"object": text("which object", enum=OBJECTS, auto=objectOf),
			"asked": text("what the user asked for, in their own words", maxLength=300, auto=True),
		}, looks=True, title="Asking NVDA about the object", tell=VERBATIM)

	def auditNvda(task, asked):
		# Everything this NVDA has, counted and listed: the commands where the user is, everything inside the
		# loaded modules, and how the synthesizer and the braille display are driven. Read only.
		known = onMain(_commands)
		task.check()
		entries = insideIndex()
		task.check()
		count = inside.counts(entries)
		described = [c for c in known if c.documented]
		withKeys = [c for c in known if c.keys]
		speechLines = onMain(lambda: nvdainfo.speech().splitlines() + nvdainfo.speechInside())
		brailleLines = onMain(lambda: nvdainfo.brailleInfo().splitlines() + nvdainfo.brailleInside())
		general = onMain(nvdainfo.general).splitlines()
		totals = [
			f"Commands that can be used where you are now: {len(known)}. {len(described)} have a description, "
			f"{len(known) - len(described)} have none, and {len(withKeys)} have a key.",
			f"Modules loaded: {count[inside.MODULE] - count['notLoaded']}. Modules that belong to NVDA and are not "
			f"loaded, such as drivers that are not in use: {count['notLoaded']}.",
			f"Classes: {count[inside.CLASS]}. Functions: {count[inside.FUNCTION]}. Methods: {count[inside.METHOD]}, "
			f"of which {count['commands']} are commands. Properties: {count[inside.PROPERTY]}. Values: {count[inside.VALUE]}.",
		]
		sections = [
			("What this is", [
				"A list of everything in the NVDA that is running on this computer, made by VisionClaw from the "
				"running program itself. Nothing was changed, and nothing was sent anywhere.",
				f"Made on {time.strftime('%Y-%m-%d at %H:%M')}."] + general),
			("Totals", totals),
			("Speech: how NVDA talks to the synthesizer", speechLines),
			("Braille: how NVDA talks to the braille display", brailleLines),
			("Commands with a description, usable where you are now", [c.line() for c in described]),
			("Commands without a description, usable where you are now", [
				f"{c.line()} From {c.source}." for c in known if not c.documented]),
		]
		path = os.path.join(os.path.dirname(plugin.guidesDir), "nvda-audit.md")
		try:
			with open(path, "w", encoding="utf-8", newline="\n") as f:
				f.write(inside.auditText("Audit of this NVDA by VisionClaw", sections, entries))
		except OSError as e:
			raise ToolError(f"The audit could not be saved: {e}")
		debuglog.log("audit", f"Audit written to {path}: {totals}")
		opened = ""
		if re.search(r"\b(open|show|read|see|view)\b", (asked or "").lower()):
			onMain(host.startfile, path)
			opened = " It is open in a window now."
		first = lambda lines: lines[0] if lines else ""  # noqa: E731
		return (
			f"VisionClaw went through all of this NVDA. {' '.join(totals)} {first(speechLines)} {first(brailleLines)} "
			f"The whole list, with every command, module, class, function and value by name, and how speech and "
			f"braille are driven, is saved as the file {path}.{opened} You can ask about any of it by describing it.")

	add("audit_nvda",
		"go through all of the running NVDA and count and list everything in it: every command, module, class, "
		"function, object and value, and how it drives the speech synthesizer and the braille display; saves the "
		"list as a file",
		auditNvda, {"asked": text("what the user asked for, in their own words", maxLength=300, auto=True)},
		looks=True, title="Going through all of NVDA", tell=VERBATIM)

	def showLog(task):
		path = debuglog.path()
		if not path or not debuglog.on():
			return "VisionClaw's log is switched off. It is switched on in VisionClaw's settings, under Debug log."
		if not os.path.isfile(path):
			return f"VisionClaw's log is still empty. It will be the file {path}."
		onMain(host.startfile, path)
		return (
			f"VisionClaw's log is open in a window. It is the file {path}. It stays on this computer and holds "
			"what VisionClaw was asked, what it did and every error.")

	add("show_log", "open VisionClaw's own debug log, the file that records what VisionClaw did and every error",
		showLog, looks=True, title="Opening VisionClaw's log", tell=VERBATIM)

	def askUserTool(task, question):
		answer = plugin.clawAskText(question)
		task.check()
		return f"The user answered: {answer}" if answer else "The user gave no answer."

	add("ask_user", "ask the user a question when something needed is not known", askUserTool,
		{"question": text("the question, in plain words", maxLength=200)}, looks=True, title="Asking you")

	# App helpers and add-ons.
	def helperChoice(task, key, item, asked, names):
		"""Checked before the step (the owner's rule of 2026-12-05; his "Give each its check" of 2026-12-12): the item and
		the key of a program's hotkey are fields a model fills in, so both are held against the user's own words. Gives
		(the item to look up, the key, the controller button or None, a sentence the usual question begins with or "",
		a sentence for a question that is asked whatever the settings say or ""). Nothing says which fields code filled
		in (a tool called without the agent): as before.
		The item: the one listed item the words name is used whatever the model wrote; where they name several, the
		model's is kept if it is one of them; an item the words do not name is the model's choice, and the sentence
		says so. Never refused: "a hotkey for the thing I use most" leaves the choice to the model.
		The key: a controller button only where the words name it; a key the words write out, or the model's key where
		the words say it; else plain code takes the first key that nothing else uses here (fixes.freeKeys), and the
		question says so. A model never chooses the key."""
		if getattr(task, "codeFilled", None) is None:
			return item, key, gamepad.buttonOf(asked or task.request) or gamepad.buttonOf(key), "", ""
		words = ownWords(task, asked)
		note = lead = ""
		said = mentioned(words, [{"name": name} for name in names])
		index = match.itemIndex(item, names)
		chosen = match.plain(names[index]) if index is not None else ""
		if len(said) == 1:
			if chosen != said[0]:
				debuglog.log("verify", f"The user's words name {said[0]!r}; the model wrote {item!r}. The one the words name is used.")
			item = said[0]
		elif index is not None and chosen not in said:
			debuglog.log("verify", f"The user's own words do not name {names[index]}: asked about, whatever the settings say.")
			# Translators: Said at the start of the question before a hotkey is made for an item that the user's request does not name. {name} is the item.
			note = _("Your request does not name {name}; the model chose it.").format(name=names[index])
		button = gamepad.buttonOf(words)
		if button is None:
			written = fixes.keyIn(words)
			if written:
				if fixes.normKey(written) != fixes.normKey(key):
					debuglog.log("verify", f"The user's words name the key {written}; the model wrote {key!r}. The user's key is used.")
				key = written
			elif not verify.keySaid(words, key):
				free = fixes.freeKeys(1, onMain(accesstools.usedKeys, plugin))
				if not free:
					raise ToolError("Your request names no key, and no key is free here for a new hotkey. Say which key to use. "
						"Nothing was made.")
				debuglog.log("verify", f"The user's own words name no key; the model wrote {key!r}. Plain code chose {free[0]}, which nothing else uses here.")
				key = free[0]
				# Translators: Said at the start of the question before a hotkey is made with a key VisionClaw chose. {key} is the key.
				lead = _("Your request names no key, so VisionClaw chose one that nothing else uses here: {key}.").format(key=key)
		return item, key, button, lead, note

	def createHelper(task, key, action, item, asked=""):
		result = getattr(task, "items", None) or screen.items()
		# Before the step: the item and the key are held against the user's own words (helperChoice).
		item, key, button, lead, note = helperChoice(task, key, item, asked, Screen.names(result))
		index = match.itemIndex(item, Screen.names(result))
		if index is None:
			raise ToolError(f"There is no item called \"{item}\" in the window. Use a name from list_items.")
		name = Screen.names(result)[index]
		app = onMain(screen.where)[0]
		# A button of a game controller can be the hotkey: the user's own words say which.
		if button is not None:
			key = f"{gamepad.buttonText(button)} of the game controller"
			keyId = gamepad.identifier(button)
		else:
			keyId = onMain(plugin.helpers.keyId, key)
		if keyId is None:
			raise ToolError(
				f"\"{key}\" is not a key. Use something like NVDA+alt+1 or NVDA+shift+p, or name a button of the game "
				"controller, such as the X button or the left shoulder button.")
		# Translators: Asked before VisionClaw saves a hotkey for a program.
		question = _("In {app}, make {key} {action} \"{item}\"?").format(app=app, key=key, action=action, item=name)
		if lead:
			question = f"{lead} {question}"
		if note:
			mustAgree(f"{note} {question}")
		else:
			confirm(question)
		plugin.helpers.add(app, key, keyId, action, name)
		# Looked at again: the file of helpers is read from the disk.
		kept = onMain(plugin.helpers.keptOnDisk, app, keyId)
		if not kept or kept.get("item") != name:
			return (f"In {app}, pressing {key} works now: {action} \"{name}\". But when the file of helpers was read "
				"again it did not hold it, so it will be gone after NVDA restarts.")
		more = {
			pointer.HOVER: " It rests the mouse pointer on it and says what appears.",
			pointer.HOLD: " The mouse button stays down on it until you press the hotkey again, or Escape.",
		}.get(action, "")
		if button is not None:
			more += (
				" It works whenever the controller is connected, in this program only, in controller mode or out of it."
				if onMain(lambda: plugin.controller.device) is not None else
				" No game controller is connected just now; it works as soon as one is.")
		return f"In {app}, pressing {key} now does this: {action} \"{name}\".{more}"

	add("create_helper",
		"give the program in front its own hotkey, a key or a button of a game controller, that clicks an item, "
		"hovers over it, holds it down, or reads the text at it, found by name each time",
		createHelper, {
			"key": text("the hotkey, like NVDA+alt+1, or the button of the game controller", maxLength=40),
			"action": text(
				"click, double click, triple click, right click or middle click the item; hover rests the mouse pointer "
				"on it and says what appears; press and hold keeps the mouse button down on it until the hotkey is "
				"pressed again; read speaks the item and the text after it",
				enum=pointer.ACTIONS + ["read"], auto=helperAction),
			"item": text("the name of the item, from list_items", maxLength=80),
			"asked": text("what the user asked for, in their own words", maxLength=300, auto=True),
		# Before the step: the item and the key are held against the user's own words; a key they do not name is plain
		# code's, never a model's (helperChoice).
		}, changes=True, before="list_items", title="Making the hotkey", readback=FILE, precheck=WORDS)

	def usedKeys():
		"""The keys VisionClaw's own add-ons and helpers already use, so that a key chosen for a new one is free."""
		keys = []
		try:
			for meta in plugin.helpers.store.list():
				keys += [key for key, _text in microaddons.gestures(plugin.helpers.store.source(meta["name"]) or "")]
			for bindings in getattr(plugin.helpers, "_bindings", {}).values():
				keys += [str(binding.get("key", "")) for binding in bindings.values() if isinstance(binding, dict)]
		except Exception as e:
			debuglog.error("codeplan", "The keys in use could not be listed", e)
		return [key for key in keys if key]

	def addonNamed(task, name, purpose):
		"""Checked before the step (the owner's rule of 2026-12-05; his "Give each its check" of 2026-12-12): the add-on's
		name is a field a model fills in, and in a plan a model wrote itself so is what the add-on is to do. Gives (the
		name, what it is to do, sentences the question begins with). Nothing says which fields code filled in (a tool
		called without the agent): as before.
		What it is to do: where a model wrote it and it is not made of the user's own words, the request itself is used.
		The name: the one the user's words give ("an add-on called ...") is used whatever the model wrote; where an
		add-on of that name exists, the question says that this one takes its place. A name a model wrote is said to be
		the model's unless it is made of the user's own words, and it never replaces an add-on that exists: plain code
		adds a number, and the question says so. The question is always asked. Never refused."""
		filled = getattr(task, "codeFilled", None)
		if filled is None:
			return name, purpose, ""
		lead = []
		request = getattr(task, "request", "") or ""
		if "purpose" not in filled and request and not verify.ownWording(request, purpose):
			debuglog.log("verify", "What the add-on is to do was written by a model and is not made of the user's own words: the request is used.")
			purpose = request
		store = plugin.helpers.store
		given = nameIn(task, "", name, verify.ADDON_NOUNS, own=purpose if "purpose" in filled else "")
		if given:
			if match.plain(given) != match.plain(name):
				debuglog.log("verify", f"The user's words call the add-on {given!r}; the model wrote {name!r}. The user's name is used.")
			name = given
			if store.meta(name) is not None:
				# Translators: Said at the start of the question before a newly written add-on is turned on, where an add-on of the name the user gave exists. {name} is the name.
				lead.append(_("An add-on called {name} exists already; this one takes its place.").format(name=microaddons.slug(name)))
			return name, purpose, " ".join(lead)
		if not verify.ownWording(request or purpose, name):
			debuglog.log("verify", f"The user's own words give the add-on no name: the question says that the model chose {name!r}.")
			# Translators: Said at the start of the question before a newly written add-on is turned on, where the user's request gives it no name. {name} is the name the model wrote.
			lead.append(_("Your request gives the add-on no name; the model chose the name {name}.").format(name=name))
		if store.meta(name) is not None:
			base, number = name, 2
			while store.meta(name) is not None:
				name, number = f"{base} {number}", number + 1
			debuglog.log("verify", f"An add-on called {base!r} exists already and the user's words do not name it: this one is called {name!r}.")
			# Translators: Said at the start of the question before a newly written add-on is turned on, where its name was taken. {old} is the name that exists, {name} the new one.
			lead.append(_("An add-on called {old} exists already, so this one is called {name}.").format(
				old=microaddons.slug(base), name=name))
		return name, purpose, " ".join(lead)

	def createAddon(task, name, purpose):
		# Before the step: the name and what the add-on is to do are held against the user's own words (addonNamed).
		name, purpose, nameLead = addonNamed(task, name, purpose)
		params = task.params
		llm = LLM(plugin.runtime, task)
		facts = onMain(screen.situation) + "\n" + onMain(screen.controlFacts)
		if _ABOUT_SCREEN.search(purpose):
			# The two models work together: the vision model says what is there, the coder writes the fix for it.
			try:
				seen = look(task, "window", "Which buttons, labels and controls does this window show? Name them briefly.", whole=True)
				facts += "\nWhat the vision model sees in the window: " + clip(seen, 500)
			except (ToolError, EngineError):
				pass
		notes = plugin.knowledge.text(purpose, limit=3, chars=700, sources=("addon-development", "objects-and-events"))
		lessons = plugin.memory.search("NVDA add-on code mistake " + purpose, limit=3)
		if lessons:
			notes += "\nMistakes made before on this computer:\n" + "\n".join(f"- {t}" for t in lessons)
		# What a skill says, what the user asked VisionClaw to remember, their library, the notes on accessibility
		# interfaces and the lines of the developer guides that belong with the add-on come before the notes.
		notes = coderNotes(plugin, task, purpose, notes)

		def notesFor(words):
			# What fits one piece's own words: the notes, skills, memories and guides chosen for them alone.
			found = plugin.knowledge.text(words, limit=2, chars=500, sources=("addon-development", "objects-and-events"))
			return coderNotes(plugin, task, words, found)

		def writing(llm, params):
			return codeplan.write(llm, task, purpose, facts, notes, params, CODER, VISION, notesFor=notesFor,
				sheet=getattr(task, "sheet", None), usedKeys=usedKeys(), name=name)

		source = None
		if hardcase.asked(getattr(task, "request", "")):
			# The user's own words ask for the model for hard cases: it writes the add-on from the start.
			used, said = hardtools.attempt(
				plugin, task, hardcase.ASKED, lambda: writing(LLM(plugin.runtime, task), _hardParams(params)))
			source = said if used else None
		if source is None:
			# Goose writes it where it is set up; VisionClaw's own writer, a piece at a time, where it is not or did not get it right.
			source = languagetools.addon(plugin, task, name, purpose, facts, notes, params, VISION, usedKeys(), confirm)
		if source is None:
			try:
				source = writing(llm, params)
			except ToolError as e:
				# A hard case: the model for hard cases may write it, after the user says yes (claw/hardcase.py).
				used, said = hardtools.attempt(
					plugin, task, hardcase.ADDON, lambda: writing(LLM(plugin.runtime, task), _hardParams(params)))
				if not used:
					raise ToolError(" ".join(part for part in (str(e), said) if part))
				source = said
		# What the code really does is read from it as it was written, before it is made to fit older versions of NVDA.
		does = microaddons.describe(source)
		minimum, madeFor = oldnvda.wanted(getattr(task, "request", "") or purpose) or oldnvda.wanted(purpose), ""
		if minimum:
			source, reached, why = _older(source, minimum)
			minimum, madeFor = reached, " " + oldnvda.madeFor(reached, minimum, why)
		keys = microaddons.gestures(source)
		keyText = " Keys: " + "; ".join(f"{k} ({d})" if d else k for k, d in keys) + "." if keys else ""
		# What the code really does, found by checking it, in plain words: nobody has to read code.
		checked = " ".join(does + list(getattr(task, "codeLimits", []))) + madeFor
		# Translators: Asked before a newly written add-on is turned on. {facts} are plain sentences about it.
		question = _(
			"VisionClaw wrote an add-on called {name}. You asked for: {purpose}. "
			"Checking the code shows: {facts} Install it in NVDA and turn it on?"
		).format(name=name, purpose=purpose.rstrip("."), facts=checked)
		if nameLead:
			question = f"{nameLead} {question}"
		if getattr(task, "codeDoubt", ""):
			if policy.isOneModel(plugin.runtime):
				# Translators: Added to the question when the one model, reading its own code again, is not sure about it.
				question = _("Reading its code again, the model has a doubt about it: {doubt} ").format(doubt=task.codeDoubt) + question
			else:
				# Translators: Added to the question when the reviewing model is not sure about the code.
				question = _("The reviewing model has a doubt about it: {doubt} ").format(doubt=task.codeDoubt) + question
		# Translators: Choices when a newly written add-on is ready.
		choices = [_("Install it"), _("Do not use it"), _("Show me the code first")]
		choice = plugin.clawAsk(question, choices)
		if choice == 2:
			wx.CallAfter(ui.browseableMessage, source, name)
			choice = plugin.clawAsk(_("Install the add-on {name} in NVDA and turn it on?").format(name=name), choices[:2])
		if choice != 0:
			raise UserSaidNo()
		state = {"source": source, "error": ""}

		def starting(llm, params, first):
			"""Turn the add-on on; where NVDA cannot start it, correct it and try again. Returns the sentence for the
			user, or None when it could not be made to start. first: the source is tried as it is first."""
			for attempt in range(params.codeRepairs + 1):
				task.check()
				if attempt or not first:
					fixed = microaddons.repair(
						llm, CODER, purpose, state["source"], [f"NVDA could not start it: {state['error']}"], params)
					problems = microaddons.check(fixed)
					if problems:
						fixed = microaddons.repair(llm, CODER, purpose, fixed, problems, params)
					if microaddons.check(fixed):
						return None
					state["source"] = _older(fixed, minimum)[0] if minimum else fixed
				plugin.helpers.store.save(name, state["source"], purpose)
				plugin.helpers.store.note(name, minimum=oldnvda.said(minimum) if minimum else "")
				try:
					onMain(plugin.helpers.loadAddon, name)
				except Exception as e:
					state["error"] = f"{type(e).__name__}: {e}"
					task.emit("detail", f"The add-on did not start: {state['error']}")
					plugin.helpers.store.remove(name)
					continue
				# Looked at again: whether it runs in NVDA now, and whether its file holds what was written.
				runs, kept = onMain(plugin.helpers.runningNow, name, state["source"])
				ident = microaddons.slug(name)
				if not runs:
					raise ToolError(
						f"The add-on {ident} was turned on, but it was not running in NVDA when VisionClaw looked again, "
						"so it does nothing now. Ask VisionClaw to list its add-ons, or to turn it on again.")
				said = f"The add-on {name} is on.{keyText}"
				if kept:
					# Like every other add-on (the owner, 2026-12-22): packed as an .nvda-addon file and installed in NVDA.
					said += " " + microaddons.installedText(name, onMain(plugin.helpers.install, name))
				else:
					said += (" But when its file was read again it did not hold what was written, so it may not start the "
						"next time NVDA starts.")
				return said
			return None

		started = starting(llm, params, True)
		if started:
			return started
		used, said = hardtools.attempt(
			plugin, task, hardcase.START, lambda: starting(LLM(plugin.runtime, task), _hardParams(params), False))
		if used and said:
			return said
		raise ToolError(" ".join(part for part in (
			"The add-on could not be made to start.", "" if used else said,
			"Try describing what it should do in a simpler way.") if part))

	add("create_addon",
		"have the coder model write a small NVDA add-on, for new behaviour that no other tool can give", createAddon, {
			"name": text("a short name for the add-on, 1 to 3 words", maxLength=40),
			"purpose": text("exactly what the add-on must do, when, in which program, and with which key", maxLength=500,
				auto=True),
		# Before the step: the name is the user's own or said to be the model's, and never replaces an add-on that
		# exists unasked; what the add-on is to do is the user's own words (addonNamed). The question is always asked.
		}, changes=True, title="Writing the add-on", readback=STATE, precheck=WORDS)

	add("list_helpers", "list the app helpers and add-ons VisionClaw has made on this computer",
		lambda task: "\n".join(part for part in (plugin.helpers.listText(), "\n".join(plugin.appWays.lines())) if part)
		or "VisionClaw has not made any helpers or add-ons yet.", looks=True,
		title="Listing what VisionClaw made", tell=VERBATIM)

	def helperChosen(task, name):
		"""Checked before the step (the owner's rule of 2026-12-05): the helper or add-on to remove is a field a model fills
		in, so it is held against the user's own words and what VisionClaw made. Gives (the name to remove, a sentence for
		the question or ""). Nothing says which fields code filled in (a tool called without the agent): as before. The one
		thing made that the request names (an add-on by its name, a helper by its key or its item, as whole words) is
		removed whatever the model wrote; one the request does not name is the model's choice, and the sentence says so,
		for a question that is asked whatever the settings say. A name code filled in is checked the same way: where one
		thing was listed, code fills it in whether or not the words name it. Never refused: "remove the add-on you made
		yesterday" names none and leaves the choice to the model."""
		if getattr(task, "codeFilled", None) is None:
			return name, ""
		made = onMain(plugin.helpers.madeNames) or []
		named = set(mentioned(saidBy(task), [{"name": spoken} for spoken, _target in made]))
		targets = list(dict.fromkeys(target for spoken, target in made if match.plain(spoken) in named))
		if len(targets) == 1:
			if match.plain(targets[0]) != match.plain(name):
				debuglog.log("verify", f"The user's words name {targets[0]}; the model wrote {name!r}. The one the words name is removed.")
			return targets[0], ""
		chosen = [target for spoken, target in made if match.plain(name) in (match.plain(spoken), match.plain(target))]
		if chosen and chosen[0] in targets:
			return chosen[0], ""
		shown = chosen[0] if chosen else name
		debuglog.log("verify", f"The user's own words do not name {shown}: asked about, whatever the settings say.")
		# Translators: Said at the start of the question before VisionClaw removes a helper or add-on that the user's request does not name. {name} is its name or key.
		return shown, _("Your request does not name {name}; the model chose it.").format(name=shown)

	def removeHelper(task, name):
		# Before the step: the helper or add-on a model chose is held against the user's own words (helperChosen).
		name, note = helperChosen(task, name)
		# Translators: Asked before VisionClaw removes a helper or add-on it made.
		question = _("Remove {name}?").format(name=name)
		if note:
			mustAgree(f"{note} {question}")
		else:
			confirm(question)
		inNvda = onMain(plugin.helpers.installer.where, name) == "installed"
		if not onMain(plugin.helpers.remove, name):
			raise ToolError(f"Nothing called \"{name}\" was found. Use a name or key from list_helpers.")
		# Looked at again: the add-on's files and the file of helpers are read from the disk.
		if onMain(plugin.helpers.stillThere, name):
			raise ToolError(f"{name} was taken out of what runs now, but when the disk was read again it was still there, "
				"so it may come back after NVDA restarts.")
		return f"Removed {name}." + (" NVDA's Add-on Store may still list it until NVDA restarts." if inNvda else "")

	add("remove_helper", "remove an app helper hotkey or an add-on that VisionClaw made", removeHelper,
		{"name": text("the add-on's name or the helper's key, from list_helpers", maxLength=60)},
		# Before the step: what is removed is held against the user's own words (helperChosen).
		changes=True, before="list_helpers", title="Removing it", readback=FILE, precheck=WORDS)

	add("repair_addon",
		"have the models debug and correct an add-on VisionClaw wrote that fails or does the wrong thing",
		lambda task, name, problem: fixAddon(plugin, task, name, problem), {
			"name": text("the add-on's name, from list_helpers", maxLength=60),
			"problem": text("what the add-on does wrong, or should do instead", maxLength=400, auto=True),
		}, before="list_helpers", title="Debugging the add-on", tell=VERBATIM)

	def exportAddon(task, name):
		names = [meta["name"] for meta in plugin.helpers.store.list()]
		index = match.best(name, names)
		if index is None:
			raise ToolError(f"There is no add-on called \"{name}\". Use a name from list_helpers.")
		folder = os.path.join(computertools.userFolders().get("documents") or os.path.join(os.path.expanduser("~"), "Documents"), "VisionClaw add-ons")
		path = plugin.helpers.export(names[index], folder)
		return (
			f"Saved the add-on {names[index]} as the file {path}. Anyone with NVDA can install it by opening that file."
		)

	def installAddon(task, name):
		names = [meta["name"] for meta in plugin.helpers.store.list()]
		if not names:
			raise ToolError("VisionClaw has written no add-on that could be installed. Other add-ons are installed from NVDA's Add-on Store: press NVDA+N, then T for Tools.")
		# Before the step: the add-on a model chose is held against the user's own words, as before a removal (helperChosen).
		name, note = helperChosen(task, name)
		index = match.best(name, names)
		if index is None:
			raise ToolError(f"VisionClaw has written no add-on called {name}. It wrote: {', '.join(names)}. Other add-ons are installed from NVDA's Add-on Store: press NVDA+N, then T for Tools.")
		ident = names[index]
		title = (plugin.helpers.store.meta(ident) or {}).get("title") or ident
		where = onMain(plugin.helpers.installer.where, ident)
		if where != "own" and onMain(plugin.helpers.runningNow, ident)[0]:
			return f"The add-on {title} is there already. {microaddons.whereText(title, where)}"
		# Translators: Asked before an add-on VisionClaw wrote is installed in NVDA. {name} is its name.
		question = _("Install the add-on {name} in NVDA and turn it on?").format(name=title)
		if note:
			mustAgree(note.replace(ident, title) + " " + question)
		else:
			confirm(question)
		if not onMain(plugin.helpers.runningNow, ident)[0]:
			try:
				onMain(plugin.helpers.loadAddon, ident)
			except Exception as e:
				raise ToolError(f"The add-on {title} did not start, so it was not installed: {type(e).__name__}: {e}")
		why = onMain(plugin.helpers.install, ident)
		if why:
			raise ToolError(f"The add-on {title} could not be installed in NVDA: {why.rstrip('.')}. VisionClaw runs it itself, as before.")
		return f"The add-on {title} is on. {microaddons.installedText(title, '')}"

	add("install_addon", "install an add-on VisionClaw wrote in NVDA, like any other add-on",
		installAddon, {"name": text("the add-on's name, from list_helpers", maxLength=60)},
		# Afterwards the add-on's own code is read in the folder NVDA unpacked it into (addoninstall.py).
		changes=True, before="list_helpers", title="Installing the add-on", tell=VERBATIM, readback=FILE, precheck=WORDS)

	add("export_addon", "save an add-on VisionClaw wrote as an .nvda-addon file, to share",
		exportAddon, {"name": text("the add-on's name, from list_helpers", maxLength=60)},
		before="list_helpers", title="Saving the add-on as a file", tell=VERBATIM)

	# Which models VisionClaw itself has and uses. Plain code reads the settings and the disk: a model does not
	# know its own name, and would make one up.
	def modelInfo(task):
		picked = _safe(lambda: plugin.modelPickText(), "") or ""
		# Translators: Added to the answer about VisionClaw's models. The key is the default one.
		return " ".join(part for part in (plugin.runtime.aboutText(), picked, _("To see, remove or choose other models, press NVDA+Alt+M.")) if part)

	# Which model fits what the user wants to do, suggested by plain code from what was measured, this computer and
	# how requests went here (claw/advice.py). Nothing is changed: the user chooses in the models window.
	def modelAdvice(task, asked):
		from . import hardware
		from .claw import advice, catalog
		runtime = plugin.runtime
		devices = _safe(lambda: runtime.devices(), []) or []
		dedicated = max((device.totalMb for device in devices if device.dedicated), default=0)
		ram = _safe(hardware.memoryGb, 0) or 0
		chosen = {role: (_safe(lambda: runtime.entry(role), {}) or {}).get("id", "") for role in (VISION, CODER)}
		stored = {ident for model in (_safe(lambda: runtime.catalog.stored(), []) or []) if not model["partial"]
			for ident in model["ids"]}
		outcomes = _safe(lambda: plugin.orchestrator.outcomes.counts(), {}) or {}
		remembered = advice.remembers(_safe(lambda: [entry.text() for entry in plugin.memories.all()], []) or [])
		one = bool(_safe(lambda: policy.isOneModel(runtime), False))
		speech = {entry["id"] for entry, _size, whole in (_safe(lambda: plugin.voice.store.stored(), []) or []) if whole}
		return advice.advise(asked or task.request, catalog.CATALOG, chosen, stored, dedicated, ram, outcomes, remembered, one,
			speech)

	add("model_advice",
		"suggest which of VisionClaw's models fits what the user wants to do: planning and carrying out tasks, describing "
		"pictures, writing add-ons, speed, stubborn programs, the larger model for hard cases, or asking by voice; from "
		"this computer, what was measured and how requests went here; changes nothing",
		modelAdvice, {"asked": text("what the user asked for, in their own words", maxLength=300, auto=True)},
		looks=True, title="Suggesting a model", tell=VERBATIM)

	add("model_info",
		"say which AI models VisionClaw itself has stored on this computer and uses, how big they are, and where "
		"they run",
		modelInfo, looks=True, title="Checking VisionClaw's models", tell=VERBATIM)

	# How fast the model wrote and read for the last answer, in tokens per second, in the words of the box "Tokens per
	# second of the last answer" (claw/speed.py): kept in memory by the plugin for every answer a model gave since NVDA
	# started. The request that asks it is not its own last answer: it is kept only when it ends.
	def answerSpeed(task):
		from .claw import speed as speedWords
		return speedWords.lastText(getattr(plugin, "speedsKept", None))

	add("answer_speed",
		"say how fast the model wrote and read for the last answer, in tokens per second, and which model it was; "
		"changes nothing",
		answerSpeed, looks=True, title="Checking how fast the last answer was", tell=VERBATIM)

	# What NVDA has and uses.
	add("nvda_info",
		"report what NVDA has and uses: the speech synthesizer, its voices and settings, the braille display and "
		"tables, the installed drivers, the add-ons, NVDA's version",
		lambda task, topic: "\n".join(
			[onMain(nvdainfo.about, topic)]
			+ (plugin.driverNotes.problems(drivers.SYNTH) if topic == nvdainfo.SPEECH else [])
			+ (plugin.driverNotes.problems(drivers.DISPLAY) if topic == nvdainfo.BRAILLE else [])),
		{"topic": text("what to report on", enum=nvdainfo.TOPICS, auto=nvdainfo.topicOf)},
		looks=True, title="Asking NVDA")

	def switchDriver(task, kind, name):
		state = onMain(_driverState)
		installed = state["installed"][kind]
		if not installed:
			raise ToolError(f"NVDA did not say which {kind} drivers are installed.")
		current, currentShown = state[kind]
		# Checked before the step (the owner's rule of 2026-12-05): the driver is a field a model fills in, so it is held
		# against the user's own words (driverChosen). The one driver they name is used whatever the model wrote; one they
		# do not name is said to be the model's choice in the question, which is asked whatever the settings say.
		checked, named = driverChosen(task, installed, current)
		index = named[0] if len(named) == 1 else None
		if index is None:
			index = match.best(name, [shown for _name, shown in installed])
		if index is None:
			index = match.best(name, [driver for driver, _shown in installed], least=0.8)
		if index is None:
			raise ToolError(
				f"There is no {kind} called \"{name}\". Installed: {', '.join(shown for _n, shown in installed[:20])}.")
		target, targetShown = installed[index]
		if len(named) == 1 and match.plain(name) not in (match.plain(targetShown), match.plain(target)):
			debuglog.log("verify", f"The user's words name the {kind} {targetShown}; the model wrote {name!r}. The one the words name is used.")
		note = ""
		if checked and index not in named:
			debuglog.log("verify", f"The user's own words do not name the {kind} {targetShown}: the question says the model chose it.")
			# Translators: Said at the start of the question before NVDA's speech synthesizer or braille display is switched to one the user's request does not name. {kind} is "synthesizer" or "braille display", {name} its name.
			note = _("Your request does not name the {kind} {name}; the model chose it.").format(kind=kind, name=targetShown)
		if target == current:
			return f"{targetShown} is already the {kind} in use."
		verdict, why = drivers.judge(
			kind, target, state[drivers.SYNTH][0], state[drivers.DISPLAY][0], plugin.driverNotes, targetShown)
		if verdict == drivers.REFUSE:
			raise Refused(why)
		# Translators: Asked before the speech synthesizer or braille display is switched.
		question = _(
			"Switch the {kind} from {old} to {new}? If {new} does not work, do nothing: "
			"VisionClaw switches back to {old} after {seconds} seconds."
		).format(kind=kind, old=currentShown, new=targetShown, seconds=KEEP_SECONDS)
		mustAgree(" ".join(part for part in (note, why, question) if part))
		if not onMain(_setDriver, kind, target, timeout=60):
			onMain(_setDriver, kind, current, timeout=60)
			plugin.driverNotes.record(kind, target, drivers.FAILED)
			plugin.memory.add(f"On this computer the {kind} {targetShown} could not be started.", topic=kind)
			return f"{targetShown} could not be started, so {currentShown} is still the {kind} in use."
		# Translators: Asked right after switching. Not answering switches back.
		kept = plugin.clawKeep(_(
			"This is {new}. Does it work? Choose Keep it within {seconds} seconds, or VisionClaw switches back to {old}."
		).format(new=targetShown, old=currentShown, seconds=KEEP_SECONDS), KEEP_SECONDS)
		if not kept:
			onMain(_setDriver, kind, current, timeout=60)
			plugin.driverNotes.record(kind, target, drivers.REVERTED)
			plugin.memory.add(
				f"On this computer the {kind} {targetShown} was switched back because it was not confirmed to work.",
				topic=kind)
			return f"Switched back to {currentShown}, because {targetShown} was not confirmed to work."
		plugin.driverNotes.record(kind, target, drivers.WORKED)
		return f"The {kind} is now {targetShown}. Before, it was {currentShown}."

	def driversNamed(words, installed):
		"""The installed drivers the user's words name, in the order they are said, by the name NVDA shows or by the
		driver's own name, each as whole words ("espeak" names eSpeak NG); a name of one letter names nothing. Where two
		names overlap, the longer is meant."""
		said = f" {match.plain(words)} "
		found = []
		for index, (driver, shown) in enumerate(installed):
			for name in dict.fromkeys(match.plain(one) for one in (shown, driver)):
				at = said.find(f" {name} ") if len(name) >= 2 else -1
				if at >= 0:
					found.append((at, at + len(name), index))
		found.sort(key=lambda span: (span[0], -(span[1] - span[0])))
		named, end = [], -1
		for start, stop, index in found:
			if start >= end and index not in named:
				named.append(index)
				end = stop
		return named

	def driverChosen(task, installed, current):
		"""Checked before the step, which driver: (whether it is checked, the installed drivers the user's own words name).
		Not checked where nothing says which fields code filled in (a tool called without the agent: as before) or where code
		filled the name in. The words are the request as it was understood, as it was said and as it was before a follow-up
		was written out, never what a model wrote. Words that name two, as "from eSpeak to OneCore", mean the one not in
		use."""
		filled = getattr(task, "codeFilled", None)
		if filled is None or "name" in filled:
			return False, []
		named = driversNamed(saidBy(task), installed)
		if len(named) > 1:
			named = [index for index in named if installed[index][0] != current] or named
		return True, named

	add("switch_driver",
		"switch NVDA to another speech synthesizer or braille display; refuses a switch that would leave the user "
		"with neither speech nor braille, and switches back if the new one is not confirmed to work",
		switchDriver, {
			"kind": text("which kind of driver", enum=drivers.KINDS, auto=drivers.kindOf),
			"name": text("the name of the synthesizer or braille display to switch to, from nvda_info", maxLength=80),
			# Before the step: the driver held against the user's own words (driverChosen); one they do not name is asked about.
		}, changes=True, before="nvda_info", title="Switching the driver", readback=STATE, precheck=WORDS)

	# The web, through the user's own browser and NVDA's browse mode.
	def pageNow():
		document = webtools.page()
		return (webtools.address(document), webtools.title(document)) if document is not None else None

	def openPage(task, url):
		before = onMain(pageNow)
		onMain(webtools.openAddress, url)
		return waitForPage(task, before)

	def waitForPage(task, before):
		"""The title of the page that is there once the browser has loaded it; "" when it was not in time."""
		time.sleep(WEB_SETTLE_SECONDS)
		deadline = time.monotonic() + WEB_WAIT_SECONDS
		while time.monotonic() < deadline:
			task.check()
			now = onMain(pageNow)
			if now is not None and now[1] and (before is None or now[0] != before[0]):
				return now[1]
			time.sleep(0.5)
		now = onMain(pageNow)
		return now[1] if now is not None else ""

	def webOpen(task, address, asked=""):
		url = web.normalizeAddress(address)
		# A browser the user names, as in "go to example.com in Chrome", is used where it is installed.
		named = computer.browserOf(asked or task.request)
		path = computertools.browserPath(named[0]) if named else None
		said = ""
		if named and path is None:
			said = f" {named[1]} was not found on this computer, so your usual browser was used."
		if path is not None:
			before = onMain(pageNow)
			try:
				computertools.shellOpen(path, url)
			except OSError as e:
				raise ToolError(f"{named[1]} could not be started. {e}")
			pageTitle = waitForPage(task, before)
			said = f" It was opened in {named[1]}."
		else:
			pageTitle = openPage(task, url)
		if not pageTitle:
			return "The address was given to the browser, but the page was not ready in time." + said
		return f"Opened the web page {pageTitle}." + said

	add("web_open", "open a web address in the user's browser, or in a browser they name", webOpen, {
		"address": text("the web address, like example.com", maxLength=300, auto=web.addressIn),
		"asked": text("what the user asked for, in their own words", maxLength=300, auto=True),
	}, title="Opening the web page", tell=VERBATIM)

	def webSearch(task, words):
		words = " ".join(str(words).split())
		if not words:
			raise ToolError("Say what to search for.")
		pageTitle = openPage(task, web.searchUrl(config.conf["visionClaw"]["searchEngine"], words))
		if not pageTitle:
			raise ToolError("The search page was not ready in time. Try again.")
		return f"Searched the web for {words}."

	add("web_search", "search the web for something, in the user's browser", webSearch,
		{"words": text("what to search for, as a few words", maxLength=200, auto=web.searchWords)},
		title="Searching the web", tell=VERBATIM)

	def readPage(task, about):
		found = onMain(webtools.pageText)
		if found is None:
			raise ToolError("The user is not in a web page. Open one first; for other windows use look or read_text.")
		pageTitle, pageBody = found
		body = web.passages(pageBody, about)
		if not body:
			return f"The web page {pageTitle} has no text."
		return f"From the web page {pageTitle or 'without a title'}:\n{body}"

	add("read_page", "read the web page the user is in: the parts of its text that matter for the question", readPage,
		{"about": text("the question, or what to look for on the page", maxLength=200, auto=True)},
		looks=True, title="Reading the web page")

	def pageOutline(task):
		found = onMain(webtools.headings)
		if found is None:
			raise ToolError("The user is not in a web page. Open one first.")
		items = onMain(webtools.pageItems)
		kinds = [item["kind"] for item in items.items] if items is not None else []
		fields = sum(kind not in ("link", "button", "heading") for kind in kinds)
		lines = [
			f"The web page {items.title if items is not None else ''} has {len(found)} headings, "
			f"{kinds.count('link')} links, {kinds.count('button')} buttons and {fields} form fields."
		]
		lines += [f"Heading level {level}: {label}" if level else f"Heading: {label}" for level, label, _node in found[:35]]
		if len(found) > 35:
			lines.append(f"... and {len(found) - 35} more headings.")
		return "\n".join(lines)

	add("page_outline",
		"say how the web page is laid out: its headings in order, and how many links, buttons and fields it has",
		pageOutline, looks=True, title="Looking at how the page is laid out", tell=VERBATIM)

	def goToItem(task, item, asked):
		result = getattr(task, "items", None)
		if result is None or not getattr(result, "web", False):
			raise ToolError("Use list_items first, in a web page.")
		index = pickItem(meant(asked, result.items, item), result.items, ("heading",))
		if index is None:
			raise ToolError(f"There is no item called \"{item}\" on the page. Use a number or a name from list_items.")
		found = result.items[index]
		onMain(webtools.moveTo, found)
		return f"NVDA is now at {found['text']}. Use NVDA's say all command to read on from there."

	add("go_to_item",
		"move NVDA's reading position to one item from list_items on the web page: a heading, a link or a field",
		goToItem, {
			"item": text("the number or the name of the item, from list_items", maxLength=80),
			"asked": text("what the user asked for, in their own words", maxLength=300, auto=True),
		}, before="list_items", title="Moving there", tell=VERBATIM)

	def pageNavigate(task, direction):
		from keyboardHandler import KeyboardInputGesture
		before = onMain(pageNow)
		if before is None:
			raise ToolError("The user is not in a web page.")
		onMain(KeyboardInputGesture.fromName(_PAGE_KEYS[direction]).send)
		time.sleep(WEB_SETTLE_SECONDS)
		deadline = time.monotonic() + WEB_WAIT_SECONDS / 2
		now = onMain(pageNow)
		findAgain = time.monotonic() + PAGE_LOST_SECONDS if host.LINUX else None
		while (direction != "reload" or host.LINUX and now is None) and time.monotonic() < deadline and (now is None or now[0] == before[0]):
			task.check()
			time.sleep(0.5)
			now = onMain(pageNow)
			if now is None and findAgain is not None and time.monotonic() > findAgain:
				findAgain = None
				debuglog.log("web", "NVDA is not in the page yet, so it was told where the focus is.")
				onMain(webtools.findAgain)
		if direction != "reload" and now is not None and now[0] == before[0]:
			return f"The browser did not go {direction}. It is still on {now[1] or 'the same page'}."
		if host.LINUX and now is None:
			return f"{_PAGE_DONE[direction]}, but NVDA is not in the page yet."
		return _PAGE_DONE[direction] + (f". The page is now {now[1]}." if now is not None and now[1] else ".")

	add("page_navigate", "go back or forward one page in the browser, or reload the page", pageNavigate,
		{"direction": text("which way", enum=list(_PAGE_KEYS), auto=directionOf)},
		title="Moving between pages", tell=VERBATIM)

	def fillField(task, field, typed, enter, asked):
		"""Text typed into one field, checked before and after (the owner, 2026-12-05: "tests and verifies each step before
		and after the step is executed"). Before: on a web page the field is the one the user's words name and takes typed
		text (pageField); it is put into focus mode the way Enter does, and the focus must be in it (intoFocusMode). After:
		the field is read again, and Enter is pressed only where the words ask for it and the text was found there."""
		from keyboardHandler import KeyboardInputGesture
		result = getattr(task, "items", None) or screen.items()
		words = ownWords(task, asked)
		# Today's date, where the words ask for it, is the clock's and never the model's (rightNow).
		typed, fromClock = rightNow(task, typed, words)
		onPage = getattr(result, "web", False)
		if onPage:
			found = pageField(result.items, words, typed, field)
		else:
			index = match.itemIndex(meant(asked, result.items, field), Screen.names(result))
			if index is None:
				raise ToolError(f"There is no field called \"{field}\". Use a number or a name from list_items.")
			found = result.items[index]
			# Checked before the step: a thing found in the window's picture that a model chose is held against what the
			# user's own words call the field (verify.fieldFits), as a click is. A thing with none of those words is typed
			# into only after a question that says so, asked whatever the settings say.
			if not verify.fieldFits(words, typed, found.get("plain") or found["text"]):
				named = verify.fieldWords(words, typed)[0]
				debuglog.log("verify", f"The thing chosen to type into, {found['text']}, has none of the words \"{named}\".")
				# Translators: Asked when the thing a model chose to type into does not have the name the user said. {named} is what the user said, {item} the thing that was chosen.
				if plugin.clawAsk(_("Nothing in this window is called {named}. The closest found is {item}. Type into it anyway?").format(
						named=named, item=found["text"]), [_("Yes, do it"), _("No, leave it")]) != 0:
					return f"Nothing was typed: nothing in the window in front is called {named}, and you did not want {found['text']}."
		# A card number, a security code, a password: never typed by VisionClaw. What is asked is written to its
		# log and spoken as it is typed, and a wrong field would show it to everyone.
		if shopping.isSecret(found.get("plain") or found["text"]):
			return shopping.SECRET_REFUSAL
		# Enter only where the user's own words ask for it; a model's yes counts only where there are no words to read.
		pressEnter = verify.pressesEnter(words, typed) if words else enter == "yes"
		browse = onPage and placeNow().get("browse") is True
		keysBefore = keyboardFacts()
		# Before the step: where the field already holds text, the user is asked what becomes of it, every time (the owner,
		# 2026-12-05), unless their own words say it; then the usual question says which.
		# The text a model wrote is held against the user's own words (typedNote): where it is not in them, the question is
		# asked whatever the settings say, and says so.
		note = "" if fromClock else typedNote(task, typed, words)
		way, wasAsked = fieldBefore(found, typed, words, browse, note or fromClock) if onPage else (verify.EMPTY, False)
		if not wasAsked:
			typeAsk(typeQuestion(found["text"], typed, way, browse), note, fromClock)
		if onPage:
			# Into the field the way Enter does, and checked: focus mode, and the focus on something that takes text.
			now = intoFocusMode(task, found)
			debuglog.log("verify", verify.checked(now))
		else:
			onMain(Screen.click, result, found)
			time.sleep(0.5)
			# Checked before anything is typed: where the click put the focus, read from NVDA now. Where letters would press,
			# toggle or choose, or move NVDA's reading position, nothing is typed (verify.typing).
			now = placeNow()
			debuglog.log("verify", verify.checked(now))
			refusal = verify.typing(now)
			if refusal:
				task.items = None
				raise ToolError(refusal)
		inFocus = " " + verify.FOCUS_MODE_TEXT.format(field=found["text"]) if browse else ""
		# Once the focus is in the field: read again, and what it holds selected or the caret put after it (fieldReady).
		way, held = fieldReady(task, found, typed, words, way, onPage, keysBefore)
		if way is None:
			task.items = None
			return "Nothing was typed, as you chose." + inFocus
		ready = readyToType(keysBefore, getattr(task, "cancel", None))
		# After the step: the read-back is exact for a field. Found inside NVDA on 2026-12-05: "cats" inside "hellocats"
		# counted as found, and Enter was pressed.
		holds = lambda facts: readback.fieldHolds(typed, held, facts, way)  # noqa: E731
		before, after, again = typeAndLook(task, typed, (ready or {}).get("layout") or 0, holds, True)
		how = {verify.REPLACE: ", in place of the text it held", verify.ADD: ", after the text it held"}.get(way, "")
		said = (f"Typed \"{uncut(typed)}\" into {found['text']}{how}.{' ' + fromClock if fromClock else ''}{again} "
			f"{readback.filledText(typed, held, after, way)}")
		if pressEnter and holds(after):
			time.sleep(0.2)
			pageBefore = _safe(lambda: onMain(pageNow)) if onPage else None
			onMain(KeyboardInputGesture.fromName("enter").send)
			time.sleep(CLICK_SETTLE_SECONDS)
			said += " Then pressed Enter."
			if pageBefore:
				# Looked at again after Enter: which page is there now, waited for up to ENTER_WAIT_SECONDS.
				pageAfter = _safe(lambda: onMain(pageNow))
				end = time.monotonic() + ENTER_WAIT_SECONDS
				while not readback.pageChanged(pageBefore, pageAfter) and time.monotonic() < end:
					task.check()
					time.sleep(0.25)
					pageAfter = _safe(lambda: onMain(pageNow))
				said += " " + readback.enterText(pageBefore, pageAfter)
				if readback.pageChanged(pageBefore, pageAfter):
					# The sentence about focus mode was about the page before: another page is in front now.
					inFocus = ""
		elif pressEnter:
			said += " " + (readback.NO_ENTER_MORE if readback.holdsTyped(typed, after) else readback.NO_ENTER)
		task.items = None
		return said + inFocus

	registry.add(Tool(
		"fill_field", "type text into one field from list_items, such as a search box or a field of a form",
		# Kept away from VisionClaw's own windows like every tool that works the window in front (guide.OFF_LIMITS), and its
		# questions are followed by the check that the window in front is still the one asked about.
		guarded(notOwn(lambda task, field, text, enter, asked: fillField(task, field, text, enter, asked)), True), {
			"field": text("the number or the name of the field, from list_items", maxLength=80),
			"text": text("the text to type into it", maxLength=400),
			"enter": text("yes to press Enter afterwards, to search or send", enum=["yes", "no"],
				auto=lambda part: "yes" if verify.pressesEnter(part) else "no"),
			"asked": text("what the user asked for, in their own words", maxLength=300, auto=True),
		# Before the step: the field held against the user's own words and its kind (pageField; in a window's picture
		# verify.fieldFits, and the focus read after the click), the text against the user's own words (typedNote).
		}, changes=True, before="list_items", title="Typing into the field", readback=STATE, precheck=PLACE))

	# The mouse from the keyboard: dragging, and pointer mode.
	shared = mousetools.register(add, plugin, text, confirm, screen, pickItem, mentioned, ownWords, modelWrote)
	# Fingers and pressure: touching the screen as a hand would, and pressing as a pen would.
	from . import touchtools
	touchtools.register(add, plugin, text, confirm, mustAgree, shared)
	# A game controller: whether one is connected, and controller mode.
	from . import padtools
	padtools.register(add, plugin, text)
	from . import controlkeys
	controlkeys.register(add, plugin, text, confirm, screen, pickItem, mentioned, ownWords, modelWrote)
	# Deep inspection, lasting fixes for a website or program, and questions about installed add-ons.
	from . import accesstools
	accesstools.register(plugin, add, text, registry, ownWords, nameIn)
	# A whole program made accessible window after window: learned, planned and fixed (appaccesstools.py, claw/appaccess.py).
	from . import appaccesstools
	appaccesstools.register(plugin, add, text)
	# How the window, dialog or page in front is laid out, learned quick or deep (windowlearntools.py, claw/windowlearn.py).
	from . import windowlearntools
	windowlearntools.register(plugin, add, text)
	# A newer version of VisionClaw itself, when the user asks for it in words.
	from . import updater
	updater.register(plugin, add, text)
	# The engine the models run in, llama.cpp, kept up to date when the user asks, and FFmpeg for it (engineupdate.py).
	from . import enginetune, engineupdate
	engineupdate.register(plugin, add, text, onMain, confirm, mustAgree)
	# Its fastest settings found on this very computer (enginetune.py).
	enginetune.register(plugin, add, text, onMain, confirm, mustAgree)
	# The Janas-LLM engine beside it, and the set-up that finds which build and which engine fit this computer.
	from . import janasupdate
	janasupdate.register(plugin, add, text, onMain, confirm, mustAgree)
	# Skills: making, listing, reading, turning off and deleting them, in words.
	from . import skilltools
	skilltools.register(plugin, add, text, onMain, confirm, mustAgree, ownWords)
	# Chains of skills: which there are, what one does, a new one made in words, one turned off or deleted
	# (claw/skillchain.py). Running a chain is no tool: the orchestrator does it.
	from . import chaintools
	chaintools.register(plugin, add, text, onMain, confirm)
	# What VisionClaw learned by itself: seeing it, undoing it, forbidding it, how much is learned (claw/curator.py).
	from . import learnedtools
	learnedtools.register(plugin, add, text, onMain, confirm, mustAgree)
	# A question: NVDA is asked, then the program, then its window, then Windows.
	from . import asktools
	asktools.register(plugin, add, text, onMain, _commands)
	# Learning about the program in front from the internet, after a question, and the notes kept of it.
	from . import learntools
	learntools.register(plugin, add, text, onMain, confirm)
	# What the user asked VisionClaw to remember, as Markdown files, and the user's library of documents.
	from . import memorytools
	memorytools.register(plugin, add, text, onMain, confirm)
	# The user's own words: a word taught to mean something else, listed and forgotten (wordtools.py).
	from . import wordtools
	wordtools.register(plugin, add, text, confirm, mustAgree)
	# The computer itself: things opened by name, the Recycle Bin, the volume, windows, files, facts, power.
	computertools.register(add, plugin, text, onMain, confirm, mustAgree, Refused, screen)
	# What takes the room on a drive, and old temporary files deleted after a question (disktools.py).
	disktools.register(add, plugin, text, mustAgree, computertools.binInfo)
	# What is in a part of Windows itself: the system tray, the taskbar, the desktop, and the parts opened first.
	placetools.register(add, plugin, text, onMain)
	# A named control of the program in front: on or off, up or down, also on another page of its dialog.
	from . import controltools
	controltools.register(add, plugin, text, onMain, confirm, screen)
	# The user put exactly where they ask to be, checked at every step (gototools.py, claw/placing.py).
	from . import gototools
	gototools.register(add, plugin, text, onMain, confirm, screen)
	# A web page as a whole, and what stops a form on it (pagetools.py). Imported here for the same reason.
	from . import pagetools
	pagetools.register(add, plugin, text, onMain)
	# A date chosen in a calendar that cannot be worked with the keyboard (datetools.py).
	from . import datetools
	datetools.register(add, plugin, text, onMain, confirm, screen)
	# Asking by voice: whether it is set up, getting the speech model, deleting it (voiceui.py).
	from . import voiceui
	voiceui.register(add, plugin, text, mustAgree)
	# The JAWS Migration Assistant and ClassicSpeech, where they are running in this NVDA (partnertools.py).
	from . import partnertools
	partnertools.register(add, plugin, text, onMain, confirm, lambda: onMain(_commands))
	# Working through a task with the user when the usual path is not clear (guidetools.py).
	from . import guidetools
	guidetools.register(add, plugin, text, onMain, screen)
	# Working a task out, the one general loop for what no other tool is made for (universaltools.py).
	from . import universaltools
	universaltools.register(add, plugin, text, onMain, screen, registry)
	# Scratchpads: a task over several requests, what was learned in each program and website, the descriptions, and
	# questions answered from them (scratchtools.py, claw/scratchpad.py).
	from . import scratchtools
	scratchtools.register(add, plugin, text, onMain, confirm, mustAgree)
	# VisionClaw's own logs read, what went wrong said, and its own code corrected, only when the user asks for exactly
	# that (diagnosetools.py, claw/diagnose.py).
	from . import diagnosetools
	diagnosetools.register(add, plugin, text, onMain, confirm, mustAgree)
	# NVDA's own log read in plain words, only when the user asks for exactly that; nothing typed or spoken is ever read
	# from it (nvdalogtools.py, claw/nvdalog.py).
	from . import nvdalogtools
	nvdalogtools.register(add, plugin, text, onMain, confirm, mustAgree)
	# What a sighted helper was needed for (docs/PLAN-ten-scenarios.md): one picture of a page or a chat looked at,
	# a form that is only a picture filled in, an installer gone through page after page, a Word document
	# formatted and its layout checked, a check that asks whether the user is a person made workable, a product's
	# options, and a seat map. Each reads what is asked from the user's own words.
	from . import checktools, doctools, papertools, picturetools, shoptools, wizardtools
	for module in (picturetools, papertools, wizardtools, doctools, checktools, shoptools):
		module.register(add, plugin, text, onMain, confirm, mustAgree, screen)

	# VisionClaw's own voice, which the user sets in NVDA's own Speech settings (ownvoice.py).
	def ownVoice(task, asked):
		from . import ownvoice
		wanted = ownvoice.wish(asked or task.request)
		now = bool(config.conf["visionClaw"]["ownVoice"])
		if wanted == ownvoice.CUSTOMISE:
			problem = onMain(ownvoice.check)
			if problem:
				return problem
			# A profile is made and NVDA's settings are opened: always asked about.
			mustAgree(ownvoice.QUESTION.format(name=onMain(ownvoice.profileName) or ownvoice.PROFILE))
			config.conf["visionClaw"]["ownVoice"] = True
			return onMain(ownvoice.customise)
		if wanted == ownvoice.REMOVE:
			name = onMain(ownvoice.profileName)
			if not name:
				return "VisionClaw has no voice of its own, so there is nothing to remove. It speaks as NVDA does."
			mustAgree(
				f"Delete the configuration profile {name}, which holds VisionClaw's own voice? VisionClaw then speaks as "
				"NVDA does. This cannot be undone.")
			onMain(ownvoice.remove)
			return f"The configuration profile {name} was deleted. VisionClaw speaks with NVDA's own voice again."
		if wanted is None or wanted == now:
			return onMain(ownvoice.stateText, now)
		config.conf["visionClaw"]["ownVoice"] = wanted
		return onMain(ownvoice.stateText, wanted)

	add("own_voice",
		"give VisionClaw a voice of its own by opening NVDA's Speech settings for it, turn that voice on or off, remove "
		"it, or say whether it has one",
		ownVoice, {"asked": text("what the user asked for, in their own words", maxLength=300, auto=True)},
		title="Looking at VisionClaw's own voice", tell=VERBATIM)

	# PowerShell with the user's final say (powershelltools.py; docs/skillschain.md, Parts 02 and 03). From Phase 3
	# of the plan the tools are among those the models are offered, each as the tool of a kind of request that is
	# offered only where plain code finds it in the user's own words (planner._NEEDS), so that a plan a model writes
	# itself gets them only for a request that asks for them.
	from . import powershelltools
	powershelltools.register(add, plugin, text, onMain, confirm, mustAgree, nameIn)
	# Tools that can be downloaded, always after a question, and removed again (tooltools.py; Part 04 of the plan).
	# Each is the tool of a kind of request that plain code reads from the user's own words (claw/toolpacks.wish).
	from . import tooltools
	tooltools.register(add, plugin, text, onMain, confirm, mustAgree)
	# An NVDA add-on VisionClaw did not write, from NVDA's Add-on Store or a GitHub releases page (addongettools.py; claw/addonget.wish reads the words).
	from . import addongettools
	addongettools.register(add, plugin, text, onMain)
	# Native deep-query helpers, the last resort (nativetools.py; Part 10 of the plan). Each is the tool of a kind of
	# request that plain code reads from the user's own words (claw/lastresort.wish), and each asks every time.
	from . import nativetools
	nativetools.register(add, plugin, text, onMain, confirm, mustAgree)
	# Goose, an AI agent of its own that writes programs, driven by VisionClaw (goosetools.py; docs/PLAN-goose.md). Each is
	# the tool of a kind of request that plain code reads from the user's own words (claw/goose.wish).
	from . import goosetools
	goosetools.register(add, plugin, text, onMain, confirm, mustAgree)
	# A program's file taken apart, and written again by Goose (taketools.py).
	from . import taketools
	taketools.register(add, plugin, text, onMain, confirm, mustAgree)
	# Work on the command line, whatever the tool, and questions about it (cmdtools.py).
	from . import cmdtools, talktools
	cmdtools.register(add, plugin, text, onMain, confirm, mustAgree)
	# Plain talk, and a question about the world that nothing on this computer answers (claw/talk.py).
	talktools.register(add, plugin, text)

	registry.add(Tool(ANSWER, "tell the user the result in plain words; always the last step", lambda task: ""))
	return registry
