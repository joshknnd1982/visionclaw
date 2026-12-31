# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Accessibility comes first in every program that is written, whatever its language, as plain logic.

The owner, 2026-12-22: "no matter what programming language end-user chooses to code in, accessibility apis and accessibility guidelines
must always be a priority for visionclaw code plus goose." On 2026-12-23 he widened it: "visionclaw plus goose must understand accessibility and
implement it by default no matter the kind of program the user wants, and no matter the programming language ... no matter the task, no matter the
reverse-engineering task or headless command output. screen reader or sapi5 tts accessibility must be a priority, universally across all coding
tasks"; "where a program talks by itself with sapi5, it must implement accessible speech controls, rate, pitch, volume, engine, voice variant"; and that it
goes for NVDA add-ons, for all Android and iPhone apps, and for programs for "linux, orca, speech-dispatcher, linux-atspi". So, in every language:

  says        what Goose is told with every task: accessibility before looks, and how the language's own controls reach a screen reader
  problems    what plain code finds in the files afterwards that certainly stands in a screen reader's way; it goes back to Goose
  report      what is said at the end: corrected, still there, or there before

A model is never asked whether something is accessible. Only what is certain from the text of a file is a problem here: a control made
with no label anywhere, a window drawn by a toolkit that tells Windows nothing. That none is found proves nothing, and that is said.

Read on 2026-12-22, and to be read again before a line here is changed:
  the web       Web Content Accessibility Guidelines 2.2 (w3.org/TR/WCAG22): 1.1.1, 1.3.1, 1.4.1, 2.1.1, 2.4.2, 2.4.3, 3.1.1, 3.3.2, 4.1.2,
                4.1.3; W3C's form tutorial (w3.org/WAI/tutorials/forms/labels); the ARIA practices ("No ARIA is better than bad ARIA")
  programs      W3C, "Guidance on Applying WCAG 2.2 to Non-Web ICT" (w3.org/TR/wcag2ict-22), also for programs in a console
  Windows       Microsoft Learn: "Ensuring that UI Elements are Correctly Named" (the label must come right before its control), "Using
                Dialog Boxes" (IsDialogMessage), "Walkthrough: Creating an Accessible Windows-based Application" (Windows Forms),
                "WPF: Setting the accessible name on an edit field"
  Java          Oracle, "Rules for Supporting Accessibility" (setLabelFor, setAccessibleName); java.awt.Toolkit (the property
                javax.accessibility.assistive_technologies); the Access Bridge's name in OpenJDK 21, jdk.accessibility, ProviderImpl.java
  Android       developer.android.com, "Make apps more accessible" (contentDescription, 48dp) and android.view.View
  Tk            the manual of Tk 9.1, "accessible": only from 9.1 on does Tk tell a screen reader anything

Measured the same day through MSAA, which NVDA uses for such windows, on a desktop of their own: Tk 9.0.4 of Python 3.15 gives no name for
any control, not for a button with a text on it, and calls a check box a button; wxPython 4.3.2 gives them all, a field by the wx.StaticText
right before it and a picture button by SetLabel or SetToolTip, and SetName or name= gives nothing; Windows Forms gives a field the text of
the Label before it. When a wx.StaticText is changed, Windows tells of a changed name of a thing without the focus, and NVDA says a changed name
only of what has the focus (NVDAObjects/__init__.py, event_nameChange, release-2026.3.1): the user hears nothing. A read-only wx.TextCtrl that is
given the focus is told of as the focus, and is spoken. Found with the real Qwen3 14B, whose dice game rolled without a word.

Measured on 2026-12-23 the same way (wxPython 4.3.2): a text field, list, choice, combo box, tree or slider has the text of the wx.StaticText or
wx.StaticBox made right before it on the same parent as its name; made right after a button, check box, another such field, a picture or a line, or
first on its parent, it has none. A panel or a gauge in between changes nothing. A label of no size, or a hidden one, names it too.

Read on 2026-12-23: Windows' event for a live region (Microsoft Learn, "Event Constants": EVENT_OBJECT_LIVEREGIONCHANGED, 0x8019), of which NVDA says the name of
the control it is about (NVDAObjects/__init__.py, event_liveRegionChange, release-2026.3.1); SPI_GETSCREENREADER; GTK 4, "Accessibility" and
gtk_accessible_announce (since 4.14); Speech Dispatcher's Python client (speechd/client.py: set_rate, set_pitch, set_volume, set_output_module,
set_synthesis_voice, list_synthesis_voices with name, language and variant); Android's TextToSpeech and View.setAccessibilityLiveRegion
(announceForAccessibility is deprecated since API 36); Apple's AVSpeechUtterance (rate, pitchMultiplier, volume, prefersAssistiveTechnologySettings) and
UIAccessibility. The same day: NVDA says nothing when a program changes the text of an edit field, whether or not that has the focus
(NVDAObjects/window/edit.py and NVDAObjects/IAccessible/__init__.py, event_valueChange, release-2026.3.1). No NVDA imports.
"""
import ast
import html.parser
import json
import os
import re

from . import gooserun, host, languages as L, pykeys

FIRST = (
	"Accessibility comes first, before looks and before extra features: the person who uses this program is blind and works it with a screen reader and the keyboard alone. "
	"Every control has a name a screen reader says, everything works from the keyboard in an order that makes sense, nothing is told by colour, place or a picture alone, and what "
	"changes by itself is told where a screen reader says it.")
CONSOLE = (
	"In a console, write plain lines from top to bottom, one thing to a line: never clear the screen, move the cursor, draw boxes or pictures of letters, or redraw a progress bar.")
# VisionClaw's window around a program that writes text (claw/window.cs.txt): the simplest program is the most accessible one.
AROUND = (
	"VisionClaw puts an accessible window around a finished program that writes text: it stays open, and the screen reader or a SAPI 5 voice says each new line. So print what has to be heard when it happens, load nothing for "
	"speech, and never wait for a key at the end.")
KEEPS = (
	"What it keeps, such as scores, goes into a file named without a folder, never beside its own file: it may be in C:\\Program Files.")
PAGE = (
	"In a web page, use HTML's own elements for what they are: button, a, label, h1 to h6 in order, ul, table with th. Give html a lang and the page a title, every field a label tied to it with "
	"for and id, every picture an alt text. Never make a div or span do a button's work. Tell what changes in an element with role=\"status\". Use ARIA only where HTML has nothing for it.")
_HEARD = (
	" What comes after a key or a button must be heard: a screen reader says only what has the focus, so put all that changed, the result and the new score, on one line into one read-only {field} with its label before it "
	"and give that the focus ({focus}), or show all of it with {box}; a {label} that changes says nothing, and an empty field says only that it is blank.")
_NO_TOOLKIT = "{name} has no windows of its own, so make a console program, or where a window is wanted one web page that opens in the browser. "
_FORMS = (
	"Make a window with the standard controls of Windows Forms, which tell a screen reader what they are: put a Label right before each field, list and combo box in the tab order, with an & before its "
	"key letter, and set AccessibleName on what shows no text. Never draw a control yourself in Paint." + _HEARD.format(field="TextBox", focus="Focus", box="MessageBox.Show", label="Label"))

LINUX = (
	"This program is for Linux, and its user works it with the screen reader Orca, which reads what the accessibility interface AT-SPI tells it. Make a window with GTK 4 (in Python with gi, PyGObject) or with Qt, whose standard "
	"controls tell AT-SPI what they are: give each field a label tied to it (in GTK Gtk.Label and set_mnemonic_widget, in Qt QLabel and setBuddy), give a button with a picture a name (in GTK update_property with "
	"Gtk.AccessibleProperty.LABEL, in Qt setAccessibleName), and never draw a control yourself. Tkinter tells Orca nothing. Say what changes by itself with the announce method of GTK's accessible interface (GTK 4.14 or later), "
	"or put it into a control that gets the focus. A program without a window writes plain lines, which Orca reads in the terminal. This computer runs Windows, so such a window cannot be opened here: read the files again instead, and install nothing. File names have / between folders, and nothing of Windows is used.")
if host.LINUX:
	# VisionClaw itself runs there: the user's screen reader is Linda, and the program is opened after it is written.
	LINUX = LINUX.replace("Orca", "Linda").replace(
		"This computer runs Windows, so such a window cannot be opened here: read the files again instead, and install nothing.",
		"Open no window yourself: read the files again instead, and install nothing.")
IPHONE = (
	"Every control is SwiftUI's or UIKit's own, which VoiceOver, the screen reader of the phone, knows: Button, Toggle, TextField, List, Slider. Give a button or image that shows only a picture an accessibilityLabel, hide a picture that says "
	"nothing with accessibilityHidden, mark titles with the trait isHeader, use text styles so that the letters grow with the user's setting, and say what changes by itself with AccessibilityNotification.Announcement or "
	"UIAccessibility.post. Never make a tap on a plain view do a button's work.")
_BY_LANGUAGE = {
	L.JAVA: "Make a window with Swing's standard components, which speak through the Java Accessibility API: tie each label to its field with setLabelFor, give buttons a setMnemonic, and call "
		"getAccessibleContext().setAccessibleName on what shows no text. Never paint a component yourself." + _HEARD.format(field="JTextField", focus="requestFocusInWindow", box="JOptionPane", label="JLabel"),
	L.CSHARP: _FORMS, L.SHELL: _FORMS,
	L.C: "Make a window with the standard controls of Windows, which tell a screen reader what they are: a STATIC with the label is made right before each EDIT, COMBOBOX and LISTBOX, every control that is worked "
		"has WS_TABSTOP, and the message loop calls IsDialogMessage so that Tab moves between them. Never draw a control yourself." + _HEARD.format(field="EDIT", focus="SetFocus", box="MessageBox", label="STATIC"),
	L.NODE: _NO_TOOLKIT.format(name="Node.js") + PAGE, L.GO: _NO_TOOLKIT.format(name="Go") + PAGE, L.RUST: _NO_TOOLKIT.format(name="Rust") + PAGE, L.WEB: PAGE,
	L.ANDROID: "Use the platform's own widgets, which speak through Android's accessibility API to TalkBack: a TextView before each EditText with android:labelFor naming it, android:contentDescription on every "
		"ImageButton and on every picture that says something, android:accessibilityLiveRegion=\"polite\" on what changes by itself, and at least 48dp by 48dp for what is touched. Never draw a control yourself in onDraw.",
	L.IOS: IPHONE,
	L.OTHER: "Where it has a window, use only a toolkit whose controls are Windows' own and give each a name; else make a console program or a web page.",
}
_BY_LANGUAGE[L.CPP] = _BY_LANGUAGE[L.C]
_BY_LANGUAGE[L.KOTLIN] = _BY_LANGUAGE[L.JAVA]
_WX = (
	"Make a window with wxPython, which is on this computer and whose controls are Windows' own: a wx.StaticText is made right before each field, list and choice, which gives it its name, and SetLabel names a "
	"picture button (SetName does not reach a screen reader). Never use tkinter, pygame or turtle for a window: a screen reader finds nothing in it."
	+ _HEARD.format(field="wx.TextCtrl", focus="SetFocus", box="wx.MessageBox", label="wx.StaticText"))
# A window that a screen reader reads needs wxPython: where it is not here, it is what the task needs, and VisionClaw gets it after a question (claw/libraries.py; the
# owner, 2026-12-24: "using all accessibility tools, libs, dependencies for the platform and programming language used").
_NO_WX = (
	"wxPython is not on this computer yet. Where a window is wanted, write it with wxPython all the same and import wx as usual: VisionClaw asks the person and installs it before the program is built. "
	"Where no window is wanted, make a console program. Never use tkinter, pygame or turtle for a window: a screen reader finds nothing in it. ")


# Words that say that a program talks, or does something by itself that has to be heard.
_TALKS = re.compile(
	r"\b(?:games?|audio[\s-]?games?|quiz|trivia|timers?|stop ?watch|alarms?|reminders?|remind|count(?:s|ing)? ?down|metronome|chat ?bot|talk(?:s|ing)?|speaks?|speaking|speech|announc\w+|read(?:s|ing)? (?:it |them |out |text |\w+ )?aloud|"
	r"read(?:s|ing)? out|out ?loud|voices?|tts|text[- ]to[- ]speech|sapi ?5?|synthesi[sz]ers?|narrat\w+|audio|by itself|automatically|monitors?|watch(?:es)? (?:for|over))\b", re.IGNORECASE)
# Words that ask for a program that talks, and not only for one, such as a game, that has something to say.
_ALOUD = re.compile(
	r"\b(?:talk(?:s|ing)?|speaks?|speaking|spoken|says?|saying|announc\w+|read(?:s|ing)? (?:it |them |out |text |\w+ )?aloud|read(?:s|ing)? out|out ?loud|voices?|tts|text[- ]to[- ]speech|sapi ?5?|narrat\w+"
	r"|audio[\s-]?games?|by ear|for (?:the )?blind(?: people| players?| users?)?)\b", re.IGNORECASE)
# Words that ask for a game played by ear, or for a program that makes sounds (the owner, 2026-12-24: "if the user wants to make an audiogame, they must be perfectly capable of delivering on that
# request"). Such a Python program gets VisionClaw's own part for sounds, gamesound.py (claw/gamesound.py.txt): several sounds at once, heard left or right, made without sound files.
_SOUNDS = re.compile(
	r"\b(?:audio[\s-]?games?|by ear|sound effects?|sounds? (?:come|comes|coming|from|in stereo)|with sounds?|(?:play|plays|playing|make|makes) (?:a |an |the |some |short |music )?(?:sounds?|beeps?|tones?|notes?|music|melod\w+)"
	r"|beeps?|tones|stereo|metronome|game\b.*\bfor (?:the )?blind|shoot at sounds?)\b", re.IGNORECASE)
_ASKS_ABOUT = re.compile(r"^(?:what|which|who|where|when|why|how|is|are|does|do|did|can|tell me|explain)\b|\?$|^(?:that|this|it|the sound|the music)\b.*\b(?:is|sounds?)\b", re.IGNORECASE)
_SOUND_HERE = (
	"Sounds come from the file gamesound.py, which is in this folder already: it is VisionClaw's own part and no package, so nothing has to be installed for it; do not change it. After import gamesound, make "
	"each sound once when the program starts, with gamesound.tone for a tone of a pitch in hertz and a length in seconds, gamesound.sweep for one that glides from one pitch to another, or gamesound.noise, "
	"and play it with gamesound.play(sound, pan=0.0): pan goes from -1.0 at the left ear to 1.0 at the right, so that the player hears where a thing is; loop=True plays it again and again, and "
	"gamesound.stop() ends all sounds. Several sounds play at the same time. Use nothing else for sound, and no sound files.")
_CONTROLS = "for the engine, the voice, its variant, rate, pitch and volume"
_VOICES = {
	L.ANDROID: "Where the app talks by itself, use android.speech.tts.TextToSpeech, and give it a screen with settings, each a standard control with a label: engine (getEngines), voice and variant (getVoices, setVoice), rate (setSpeechRate), pitch "
		"(setPitch) and volume (KEY_PARAM_VOLUME in the Bundle of speak), kept in SharedPreferences. While TalkBack runs, tell it through a live region instead.",
	L.IOS: "Where the app talks by itself, use AVSpeechSynthesizer, and give it a screen with settings, each a standard control with a label: voice and variant (AVSpeechSynthesisVoice.speechVoices), rate, pitch (pitchMultiplier) and volume, kept in "
		"UserDefaults. An iPhone has one engine and lets no app choose another. While VoiceOver runs (UIAccessibility.isVoiceOverRunning), post an announcement instead, so that two voices never talk at once.",
	L.WEB: "Where the page talks by itself, use the browser's own speech (speechSynthesis, SpeechSynthesisUtterance), off until the user turns it on, because a screen reader is mostly running, and give it labelled controls for the voice, its rate, pitch and "
		"volume, kept in localStorage."}
_VOICE_LINUX = (
	"Where the program talks by itself, use Speech Dispatcher (in Python the module speechd, class SSIPClient, else the program spd-say), and give it a window with settings, each a standard control with a label: engine (set_output_module), voice "
	"and variant (set_synthesis_voice, from list_synthesis_voices), rate (set_rate), pitch (set_pitch) and volume (set_volume), kept in a file in the user's folder .config.")
_VOICE_OWN = (
	"Where a program with a window talks by itself, use SAPI 5, which every Windows has, and only while no screen reader runs or the user wants it (SystemParametersInfo with SPI_GETSCREENREADER); give it a window Speech settings with a standard "
	"control and a label for each: engine (the attribute Vendor of the voices), voice, variant, rate, pitch and volume, kept for the next time.")
_VOICE_HERE = {
	L.PYTHON: "A program with a window talks through the file speech.py, which is in this folder already: it is VisionClaw's own part and no package, so nothing has to be installed for it; do not change it. After import speech, call speech.say(text) for what has to be heard though nothing got the focus, such as what happens in a game, and speech.alert(text) "
		"for what must be heard in another window too, such as a timer that is over: it goes to the screen reader, or to a SAPI 5 voice where none runs. Put a button Speech settings into the window that calls speech.settings(self), which opens the "
		"controls " + _CONTROLS + ". Use nothing else for speech.",
	L.CSHARP: "A program with a window talks through the file Speech.cs, which is in this folder already: it is VisionClaw's own part and no package, so nothing has to be installed for it; do not change it. Call Speech.Say(text) for what has to be heard though nothing got the focus, such as what happens in a game, and Speech.Alert(text) for what must be heard "
		"in another window too, such as a timer that is over: it goes to the screen reader, or to a SAPI 5 voice where none runs. Put a button Speech settings into the window that calls Speech.Settings(this), which opens the controls "
		+ _CONTROLS + ". Use nothing else for speech."}
# Said with it where the words ask for a program that talks.
_SAID = "The person wants to hear this program: whatever it shows while it runs, such as a number that counts, it also says with this, every time it changes."
_HERE = {L.PYTHON: ("speech.py", "speech.py.txt"), L.CSHARP: ("Speech.cs", "speech.cs.txt")}


def talks(words):
	"""Whether the user's own words ask for a program that talks or that does something by itself which has to be heard."""
	return _TALKS.search(str(words or "")) is not None


def sounds(words):
	"""Whether the user's own words ask for a game played by ear or for a program that makes sounds."""
	said = " ".join(str(words or "").split())
	return bool(said) and _ASKS_ABOUT.search(said) is None and _SOUNDS.search(said) is not None


def soundFile(ident, linux=""):
	"""(name, text) of VisionClaw's part for sounds, for a Python program on Windows: else ("", "")."""
	if linux == "only" or ident not in (L.PYTHON, ""):
		return "", ""
	with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gamesound.py.txt"), encoding="utf-8") as f:
		return "gamesound.py", f.read()


def aloud(words):
	"""Whether the user's own words ask for a program that talks: then what it shows has to be said, and it is made with a window, where every setting of the voice is."""
	return _ALOUD.search(str(words or "")) is not None


def speechFile(ident, wx=False, linux=""):
	"""(name, text) of the file with which a program with a window of its own talks, where VisionClaw has one for its language: else ("", "")."""
	if linux == "only" or ident not in _HERE or ident == L.PYTHON and not wx:
		return "", ""
	name, kept = _HERE[ident]
	with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), kept), encoding="utf-8") as f:
		return name, f.read()


def voice(ident, wx=False, linux=""):
	"""What Goose is told about speech of a program's own."""
	if linux == "only":
		return _VOICE_LINUX
	if ident in _VOICES:
		return _VOICES[ident]
	return _VOICE_HERE[ident] if speechFile(ident, wx, linux)[0] else _VOICE_OWN


def says(ident="", wx=False, linux="", talk=False, console=False, window=False, sound=False, comes=False):
	"""What Goose is told about accessibility with a task. ident: the language (claw/languages.py), "" where none is named: Goose mostly takes
	Python then. wx: whether wxPython is on this computer. linux: building.linuxWanted's. talk: whether the program talks (talks). console: a program for the
	command line, which gets no window of VisionClaw's. window: the words ask for a program that talks (aloud): where VisionClaw's part for speech is there, only that way is
	told. Told of both, the real Qwen3 14B took the lines about a console for the user's wish, and gave its good window up (2026-12-23). sound: the words ask for a game played by ear
	or for sounds (sounds), and VisionClaw's part for them is in the project. comes: wxPython is not here and VisionClaw gets it after a question (claw/libraries.py), so the
	part for speech, which needs it, is in the project all the same."""
	own = _WX if wx else _NO_WX + ("" if comes and (talk or sound) else PAGE)
	spoken = wx or comes
	more = ([voice(ident or L.PYTHON, spoken, linux)] if talk else []) + ([_SOUND_HERE] if sound and soundFile(ident, linux)[0] and not console else [])
	if linux == "only" and ident not in (L.WEB, L.ANDROID, L.IOS):
		return " ".join([FIRST, CONSOLE, LINUX] + more)
	if ident == L.WEB:
		return " ".join([FIRST, PAGE] + more)
	if ident in (L.ANDROID, L.IOS):
		return " ".join([FIRST, _BY_LANGUAGE[ident], voice(ident)])
	if window and talk and not console and not linux and speechFile(ident or L.PYTHON, spoken, linux)[0]:
		return " ".join([FIRST, own if ident in (L.PYTHON, "") else _BY_LANGUAGE[ident]] + more + [_SAID, KEEPS])
	return " ".join([FIRST, CONSOLE] + ([] if console or ident == L.SHELL else [AROUND]) + [own if ident in (L.PYTHON, "") else _BY_LANGUAGE.get(ident, _BY_LANGUAGE[L.OTHER])] + more + [KEEPS] + ([LINUX] if linux else []))


# --- What plain code finds in the files ---

class Problem:
	"""One thing that stands in a screen reader's way. file: as it is named in the project; line: 0 where it is the whole file. text: for Goose,
	exact; plain: for the user, a few words that name no code; kind: what is one and the same."""

	__slots__ = ("file", "line", "text", "plain", "kind")

	def __init__(self, file, line, kind, text, plain):
		self.file, self.line, self.kind, self.text, self.plain = file, line, kind, text, plain

	@property
	def key(self):
		# Without the line: a line above it does not make it another one.
		return (self.file.lower(), self.kind, self.text)

	def __repr__(self):
		return f"Problem({self.file}:{self.line}, {self.kind})"


MAX_FILES, MAX_BYTES, MAX_TOLD = 300, 1024 * 1024, 12
# "attached": what the user attached to a task is no part of the program that is judged (claw/attached.py).
_SKIPPED = frozenset(("node_modules", "__pycache__", "venv", ".venv", "env", "build", "dist", "target", "obj", "bin", "site-packages", "attached"))
# Toolkits that draw their controls themselves and tell Windows nothing of them. Tk is measured; the others draw into one surface.
_DRAWN = {"tkinter": "Tkinter", "customtkinter": "CustomTkinter", "turtle": "turtle graphics", "pygame": "pygame", "pyglet": "pyglet", "arcade": "Arcade", "kivy": "Kivy", "dearpygui": "Dear PyGui"}
# A game drawn as a picture can still be played by ear, where it speaks.
_SPEAKS = re.compile(r"\b(?:accessible_output[23]?|cytolk|pyttsx3|SAPI\.SpVoice|nvdaControllerClient|SpeechSynthesizer|win32com|speechd|NotifyWinEvent)\b|\bspeech\.(?:say|alert)\s*\(", re.IGNORECASE)
# A program that talks with a voice of its own, and what its settings have to have. A word that is nowhere in its files certainly has no control.
_OWN_VOICE = re.compile(r"\bSAPI\.SpVoice\b|\bpyttsx[34]\b|\bSystem\.Speech\b|\bSpeechSynthesizer\b|\bISpVoice\b|\bspeechd\b|\bspd-say\b|\bSSIPClient\b|\bTextToSpeech\b|\bAVSpeechSynthesizer\b|\bSpeechSynthesisUtterance\b|\bspeechSynthesis\b")
_SETTINGS = (("rate", r"rate|speed|tempo"), ("pitch", r"pitch"), ("volume", r"volume|loud"), ("voice", r"voices?(?!name)"))
_OPENS = re.compile(r"\bspeech\s*\.\s*settings\b", re.IGNORECASE)
_GAMES = ("pygame", "pyglet", "arcade")
_NO_TEXT_INPUTS = frozenset(("hidden", "submit", "reset", "button", "image"))
_NATIVE = frozenset(("a", "button", "input", "select", "textarea", "summary", "option", "label", "area", "video", "audio", "body", "html", "form", "details", "dialog"))


class _Page(html.parser.HTMLParser):
	"""What of a web page's own text certainly stands in the way."""

	def __init__(self, source):
		super().__init__(convert_charrefs=True)
		self.found, self.labelled, self.fields, self.open = [], set(), [], []
		self.title, self.inTitle, self.whole = "", False, re.search(r"<html\b", source, re.IGNORECASE) is not None
		self.source, self.inLabel = source, 0
		self.feed(source)
		self.close()

	def add(self, kind, text, plain, line=None):
		self.found.append((self.getpos()[0] if line is None else line, kind, text, plain))

	def handle_starttag(self, tag, attrs):
		has = {name: (value or "").strip() for name, value in attrs}
		named = has.get("aria-label") or has.get("aria-labelledby") or has.get("title")
		hidden = has.get("aria-hidden") == "true" or "hidden" in has
		if tag == "html" and not has.get("lang"):
			self.add("lang", "the html element has no lang attribute", "the page does not say which language it is in")
		if tag == "title":
			self.inTitle = True
		if tag == "label":
			self.inLabel += 1
			if has.get("for"):
				self.labelled.add(has["for"])
		if tag == "img" and "alt" not in has and not named and not hidden and has.get("role") not in ("presentation", "none"):
			self.add("alt", f"the img {has.get('src', '')[:80]} has no alt attribute", "a picture has no description")
		if tag == "iframe" and not named and not hidden:
			self.add("frame", "an iframe has no title attribute", "a frame has no name")
		if (tag in ("select", "textarea") or tag == "input" and has.get("type", "text").lower() not in _NO_TEXT_INPUTS) and not named and not hidden and not self.inLabel:
			self.fields.append((self.getpos()[0], tag, has.get("id", ""), has.get("name") or has.get("id") or has.get("placeholder", "")))
		if tag == "input" and has.get("type", "").lower() == "image" and not has.get("alt") and not named:
			self.add("alt", "an input of the type image has no alt attribute", "a picture button has no name")
		if "onclick" in has and tag not in _NATIVE and not hidden and not (has.get("role") and "tabindex" in has):
			self.add("click", f"a {tag} is clicked (onclick) but is no control: make it a button", "something that is clicked cannot be reached with the keyboard")
		if re.fullmatch(r"\+?0*[1-9]\d*", has.get("tabindex", "")):
			self.add("tabindex", f"tabindex={has['tabindex']} changes the order of Tab: use 0 or none", "Tab goes through the page in a changed order")
		if tag in ("button", "a") and (tag == "button" or "href" in has):
			self.open.append([tag, self.getpos()[0], bool(named) or hidden, has.get("id", "")])
		elif self.open and (tag == "img" and has.get("alt") or named):
			self.open[-1][2] = True

	def handle_startendtag(self, tag, attrs):
		self.handle_starttag(tag, attrs)

	def handle_data(self, data):
		if self.inTitle:
			self.title += data
		# A sign of an icon or a cross is no name.
		if self.open and re.search(r"\w", data):
			self.open[-1][2] = True

	def handle_endtag(self, tag):
		if tag == "title":
			self.inTitle = False
		if tag == "label":
			self.inLabel = max(0, self.inLabel - 1)
		if self.open and self.open[-1][0] == tag:
			_tag, line, named, ident = self.open.pop()
			# One whose text a script writes has an id the script names.
			if not named and not (ident and len(re.findall(rf"\b{re.escape(ident)}\b", self.source)) > 1):
				self.add("empty", f"a {tag} has no text and no aria-label", "a button has no name" if tag == "button" else "a link has no name", line)

	def finish(self):
		for line, tag, ident, called in self.fields:
			if ident not in self.labelled or not ident:
				self.add("label", f"the {tag} {called[:60]}".rstrip() + " has no label tied to it with for and id", "a field has no label", line)
		if self.whole and not self.title.strip():
			self.add("title", "the page has no title", "the page has no title", 1)
		return sorted(self.found, key=lambda item: item[0])


def _page(source, whole):
	return sorted(_Page(source).finish() + _pageUnheard(source, whole), key=lambda item: item[0])


# --- What a button does and nobody hears ---

_UNHEARD = "what a button does is shown but never spoken"
# A call that tells: the focus is put somewhere, a message box, a sound, a voice.
_TELLS = re.compile(
	r"SetFocus|[Mm]essageBox|^message$|MessageDialog|ShowModal|NotifyEvent|NotificationMessage|PlaySound|^Play$|Bell$|[Bb]eep|(?:^|_|[a-z])(?:[Ss]peak|[Aa]nnounce|[Nn]otify|[Aa]lert)|^_*(?:say|tell)(?:_|[A-Z]|$)")
_PRESSED = ("EVT_BUTTON", "EVT_TOGGLEBUTTON", "EVT_TEXT_ENTER", "EVT_MENU", "EVT_KEY_DOWN", "EVT_CHAR", "EVT_CHAR_HOOK")


# How many buttons of a file are read, and how many of its functions one button is followed into.
MAX_HANDLERS, MAX_FOLLOWED = 200, 30


# How many buttons of one file are told of at once, so that Goose corrects them in one round.
MAX_UNHEARD = 5
# What only makes a text out of what it is given: the names in it are all it says.
_TEXT_ONLY = frozenset(("str", "int", "float", "len", "round", "format", "join", "sum", "min", "max", "abs", "strip", "upper", "lower", "title", "capitalize", "GetLabel", "GetLabelText", "GetValue"))


def _names(node, unknown=()):
	"""The names a text is made from, or None where it asks a function for something or has a name whose value is not known here."""
	if isinstance(node, (ast.Name, ast.Attribute)):
		name = ast.unparse(node)
		return None if name.split(".")[0] in unknown else {name}
	found = set()
	if isinstance(node, ast.Call):
		if ast.unparse(node.func).split(".")[-1] not in _TEXT_ONLY:
			return None
		inside = node.args + [word.value for word in node.keywords] + ([node.func.value] if isinstance(node.func, ast.Attribute) else [])
	else:
		inside = ast.iter_child_nodes(node)
	for item in inside:
		names = _names(item, unknown)
		if names is None:
			return None
		found |= names
	return found


def _linked(names, bodies):
	"""The names with those they are a copy of or a text made from in the same functions: a text named first is the same as what is in it."""
	names = set(names)
	links = [
		(ast.unparse(target), _names(node.value) or set(), isinstance(node.value, (ast.Name, ast.Attribute))) for body in bodies for node in ast.walk(body) if isinstance(node, ast.Assign) for target in node.targets
		if isinstance(node.value, (ast.Name, ast.Attribute)) or any(isinstance(item, ast.JoinedStr) or isinstance(item, ast.Constant) and isinstance(item.value, str) for item in ast.walk(node.value))]
	for _step in links:
		for target, made, copied in links:
			if target in names:
				names |= made
			elif copied and made & names:
				names.add(target)
	return names


# What only shows a value in another way, and what makes a text of its parts.
_SHOWS = frozenset(("str", "int", "float", "round", "format", "strip", "upper", "lower", "title", "capitalize"))


def _worded(node):
	"""Whether an expression certainly makes a text, so that + in it joins and does not add."""
	if isinstance(node, ast.BinOp):
		return isinstance(node.op, (ast.Add, ast.Mod)) and (_worded(node.left) or _worded(node.right))
	return isinstance(node, ast.JoinedStr) or isinstance(node, ast.Constant) and isinstance(node.value, str) or isinstance(node, ast.Call) and ast.unparse(node.func).split(".")[-1] in ("str", "format")


def _values(node):
	"""The values a text tells, each as it is written in the program: str(distance / 1000) tells another one than str(distance)."""
	if isinstance(node, ast.Constant):
		return set()
	if isinstance(node, ast.JoinedStr):
		inside = [item.value for item in node.values if isinstance(item, ast.FormattedValue)]
	elif isinstance(node, ast.Call) and ast.unparse(node.func).split(".")[-1] in _SHOWS:
		inside = node.args + [item.value for item in node.keywords] + ([node.func.value] if isinstance(node.func, ast.Attribute) else [])
	elif isinstance(node, ast.BinOp) and _worded(node):
		inside = [node.left, node.right]
	elif isinstance(node, (ast.Tuple, ast.List)):
		inside = node.elts
	elif isinstance(node, ast.IfExp):
		inside = [node.body, node.orelse]
	else:
		return {ast.unparse(node)}
	return set().union(*(_values(item) for item in inside)) if inside else set()


def _allValues(values, bodies):
	"""The values with those that stand behind their names in the same functions."""
	values = set(values)
	given = [(ast.unparse(target), node.value) for body in bodies for node in ast.walk(body) if isinstance(node, ast.Assign) for target in node.targets]
	for _step in given:
		more = set().union(set(), *(_values(value) | {ast.unparse(value)} for name, value in given if name in values)) - values
		if not more:
			break
		values |= more
	return values


# As much as NVDA reads of a text that is selected when a field gets the focus.
MOST_READ = pykeys.MOST_READ
_LONG_LINE = 100


def _shape(node):
	"""What a text looks like: what is written out in it, with an x for each value."""
	if isinstance(node, ast.Constant):
		return str(node.value)
	if isinstance(node, ast.JoinedStr):
		return "".join(_shape(item) if isinstance(item, ast.Constant) else "x" for item in node.values)
	if isinstance(node, ast.BinOp) and _worded(node):
		return _shape(node.left) + (_shape(node.right) if isinstance(node.op, ast.Add) else "")
	if isinstance(node, ast.IfExp):
		return max(_shape(node.body), _shape(node.orelse), key=len)
	if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Constant):
		return "x" + _shape(node.func.value) + "x" if node.func.attr == "join" else _shape(node.func.value)
	return "x"


def _several(node, bodies):
	"""Whether a text certainly has more than one line, or one so long that it is broken: of such a field a screen reader reads only the line of the caret, the first."""
	given = [(ast.unparse(target), item.value) for body in bodies for item in ast.walk(body) if isinstance(item, ast.Assign) for target in item.targets]
	shapes = [_shape(text).strip() for text in [node] + [value for name, value in given if name in _values(node)]]
	return any("\n" in shape or len(shape) > _LONG_LINE for shape in shapes)


def _multi(tree):
	"""The fields made with several lines."""
	return frozenset(
		ast.unparse(target) for node in ast.walk(tree) if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and ast.unparse(node.value.func).endswith("TextCtrl") and "TE_MULTILINE" in ast.unparse(node.value)
		for target in node.targets)


def _pythonUnheard(tree, whole):
	"""The handlers of buttons in a wxPython program after which something that changed is not said by a screen reader: nothing that is heard
	comes of the button, the focus goes to a field that the handler only empties, or what is heard has nothing of what a label shows. Only what
	is certain: a call into another file, or a text that is not made here, is taken for one that tells everything."""
	if _SPEAKS.search(whole):
		return []
	silent, fields = set(), set()
	for node in ast.walk(tree):
		if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
			made = ast.unparse(node.value.func)
			if made.endswith("StaticText"):
				silent.update(ast.unparse(target) for target in node.targets)
			elif made.endswith("TextCtrl") and "TE_READONLY" in ast.unparse(node.value):
				fields.update(ast.unparse(target) for target in node.targets)
	found, bound, multi = [], 0, _multi(tree)
	functions = {node.name: node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
	for node in ast.walk(tree):
		if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "Bind" and len(node.args) > 1 and ast.unparse(node.args[0]).split(".")[-1] in _PRESSED):
			continue
		handler, name = node.args[1], ast.unparse(node.args[1]).split(".")[-1]
		bound += 1
		if bound > MAX_HANDLERS or len(found) >= MAX_UNHEARD:
			break
		wrong = _handlerUnheard(handler if isinstance(handler, ast.Lambda) else functions.get(name), "" if isinstance(handler, ast.Lambda) else name, functions, silent, fields, multi)
		if wrong and wrong not in found:
			found.append(wrong)
	return found


def _handlerUnheard(handler, name, functions, silent, fields, multi=frozenset()):
	"""One handler of _pythonUnheard, with the functions of the file it calls: what is wrong, or None. multi: the fields with several lines."""
	reach, bodies, texts = [handler], [], {}
	# shown: what changes and is only seen, as (line, where, names); put: what is put into the read-only fields; given: those that get the focus.
	shown, put, given, boxes = [], {}, [], []
	while reach:
		body = reach.pop()
		if body is None or any(body is other for other in bodies):
			continue
		if len(bodies) >= MAX_FOLLOWED:
			return None  # not followed to its end, so nothing is said of it
		bodies.append(body)
		unknown = {item.arg for item in body.args.args + body.args.kwonlyargs} - {"self"}
		for call in ast.walk(body):
			if not isinstance(call, ast.Call):
				continue
			last, on = ast.unparse(call.func).split(".")[-1], ast.unparse(call.func.value) if isinstance(call.func, ast.Attribute) else ""
			text = call.args[0] if call.args else None
			if last in functions:
				reach.append(functions[last])
			elif last in ("SetLabel", "SetLabelText") and on in silent or last == "SetStatusText":
				shown.append((call.lineno, on if last != "SetStatusText" else "the status bar", _names(text, unknown) if text is not None else None))
			elif on in fields and last in ("SetValue", "ChangeValue", "AppendText", "WriteText", "Clear"):
				put.setdefault(on, []).append((call.lineno, text is not None and ast.unparse(text) not in ("''", '""'), _names(text, unknown) if text is not None else set()))
				if text is not None:
					texts.setdefault(on, []).append((last, text))
			elif on in fields and last.startswith("SetFocus"):
				given.append(on)
			elif last == "MessageBox" and text is not None:
				boxes.append(_names(text, unknown))
				texts.setdefault("", []).append((last, text))
			elif last in ("SetLabel", "SetLabelText") or _TELLS.search(last):
				return None  # a button's own label, which has the focus, is said when it changes
	if any(on not in put for on in given):
		return None  # its text is set somewhere else
	where, spoken = f" in {name}" if name else "", [on for on in given if any(filled for _line, filled, _made in put[on])]
	shown += [(line, on, made) for on, filled_ in put.items() if on not in given for line, filled, made in filled_ if filled]
	onlyFirst = _firstLine(where, spoken, multi, texts, bodies)
	if not shown:
		return onlyFirst
	line, first, _made = min(shown, key=lambda item: item[0])
	if not spoken and not boxes:
		if given:
			return (line, "unheard", f"after a button {first} changes{where}, and the focus goes to {given[0]} while that is empty, so a screen reader says only that it is blank: put the new text of {first} into {given[0]} "
				"before SetFocus", _UNHEARD)
		return (line, "unheard", f"after a button only {first} changes{where}, which a screen reader does not say because it has no focus: make a second wx.StaticText as a label and in the line right after it, on the "
			f"same parent, a read-only wx.TextCtrl; put what came out, with the new text of {first}, into that field and call SetFocus on it there. Or show it with wx.MessageBox", _UNHEARD)
	heard = boxes + [made for on in spoken for _line, filled, made in put[on] if filled]
	if None in heard:
		return None
	heard = _linked(set().union(*heard), bodies)
	values = lambda *names: _allValues(set().union(set(), *(_values(text) for on in names for _last, text in texts.get(on, ()))), bodies)
	told = values(*spoken, "")
	left = [(line, on) for line, on, made in shown if made and on not in heard and not _linked(made, bodies) & heard and not values(on) & told]
	if spoken:
		# Several results, each in a field of its own: only the one with the focus is heard. The owner on 2026-12-24, of a program whose button gives meters and kilometers: "Say them all".
		left += [(line, on) for line, on, _made in shown if on in fields and on not in multi and on not in heard and values(on) and not values(on) & told and (line, on) not in left]
	if not left:
		return onlyFirst
	labels, place = " and ".join(dict.fromkeys(on for _line, on in left)), spoken[0] if spoken else "the message"
	# One text with both: told to put it there "too", the real Qwen3 14B set the field twice, and the first text was gone (2026-12-23).
	return (min(left)[0], "unheard", f"after a button {labels} change{'' if ' and ' in labels else 's'}{where}, and a screen reader never says the new text, because only {place} is heard: make one text of what {place} says now "
		f"followed by the new text of {labels}, and " + (f"give it to {place} in a single SetValue before SetFocus" if spoken else "show that in the message"), _UNHEARD)


_FIRST_LINE = "of a result with several lines only the first is spoken"


# Puts the cursor at the beginning of a field: what is heard is still the first line alone.
_TO_BEGIN = re.compile(r"\.(?:SetInsertionPoint|ShowPosition)\(0\)$|\.SetSelection\(0, 0\)$")


def _firstLine(where, spoken, multi, texts, bodies):
	"""A result of several lines in the field that gets the focus, of which only the first line is heard; or None. A program that puts the cursor at the beginning says the first line too: with that, the list of holidays
	Qwen4 35B A3B wrote said only "Next 6 US public holidays:" (inside NVDA, 2026-12-24)."""
	for on in spoken:
		if on not in multi or any(
				isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("SelectAll", "SetSelection", "SetInsertionPoint", "SetInsertionPointEnd") and ast.unparse(node.func.value) == on
				and not _TO_BEGIN.search(ast.unparse(node)) for body in bodies for node in ast.walk(body)):
			continue
		mine = [text for last, text in texts.get(on, ()) if last in ("SetValue", "ChangeValue")]
		if len(mine) == len(texts.get(on, ())) and any(_several(text, bodies) for text in mine):
			return (mine[0].lineno, "unheard", f"after a button {on} gets several lines{where}, and a screen reader says only the first of them: call {on}.SelectAll() right before {on}.SetFocus() where its text is shorter than {MOST_READ} characters", _FIRST_LINE)
	return None


def _captions(tree):
	"""{a field: the text of the label made right before it, without its & and colon}."""
	found, label = {}, ""
	for node in sorted((node for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and ast.unparse(node.func.value) == "wx"), key=lambda node: (node.lineno, node.col_offset)):
		if node.func.attr == "StaticText":
			texts = [item.value for item in ast.walk(node) if isinstance(item, ast.Constant) and isinstance(item.value, str)]
			label = texts[0].replace("&", "").strip().rstrip(":").strip() if len(texts) == 1 else ""
		elif node.func.attr in _USUAL or node.func.attr in ("Button", "SpinCtrl", "SearchCtrl", "CheckBox", "RadioBox"):
			found[(node.lineno, node.col_offset)], label = label, ""
	return {
		ast.unparse(target): found.get((node.value.lineno, node.value.col_offset), "") for node in ast.walk(tree) if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) for target in node.targets
		if (node.value.lineno, node.value.col_offset) in found}


def _saidTogether(tree, source):
	"""A wxPython file in which every result of a button is heard: what stands in other fields and labels is added to the text of the field that gets the focus, and a text of several lines is selected, which a screen
	reader reads whole. {the line before which it goes: the lines, or None for a line that goes}, empty where it is not certain how."""
	silent, multi, functions = _silentNames(tree), _multi(tree), {node.name: node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
	fields = {
		ast.unparse(target) for node in ast.walk(tree) if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and ast.unparse(node.value.func).endswith("TextCtrl") and "TE_READONLY" in ast.unparse(node.value)
		for target in node.targets}
	lines, captions, added = source.split("\n"), _captions(tree), {}

	def call(statement):
		"""(the control, the function, what it is given) of a statement that only calls a function of a control."""
		value = statement.value if isinstance(statement, ast.Expr) else None
		return (ast.unparse(value.func.value), value.func.attr, value.args) if isinstance(value, ast.Call) and isinstance(value.func, ast.Attribute) else ("", "", [])

	for bind in ast.walk(tree):
		if not (isinstance(bind, ast.Call) and isinstance(bind.func, ast.Attribute) and bind.func.attr == "Bind" and len(bind.args) > 1 and ast.unparse(bind.args[0]).split(".")[-1] in _PRESSED):
			continue
		handler = functions.get(ast.unparse(bind.args[1]).split(".")[-1])
		wrong = _handlerUnheard(handler, handler.name, functions, silent, fields, multi) if handler is not None else None
		if wrong is None:
			continue
		reach, bodies = [handler], []
		while reach and len(bodies) < MAX_FOLLOWED:
			body = reach.pop()
			if not any(body is other for other in bodies):
				bodies.append(body)
				reach += [functions[name] for name in (ast.unparse(node.func).split(".")[-1] for node in ast.walk(body) if isinstance(node, ast.Call)) if name in functions]
		for block in [getattr(node, name) for body in bodies for node in ast.walk(body) for name in ("body", "orelse", "finalbody") if isinstance(getattr(node, name, None), list)]:
			for at, statement in enumerate(block):
				on, does, _given = call(statement)
				raw = lines[statement.lineno - 1]
				if on not in fields or does != "SetFocus" or not re.fullmatch(rf"\s*{re.escape(ast.unparse(statement))}\s*(?:#.*)?", raw):
					continue
				if wrong[3] == _FIRST_LINE:
					# Selecting adds nothing to the text and is only done where it has several lines, so it does not matter where before the text is put: in both halves of an "if", as Qwen4 35B A3B wrote it (inside NVDA,
					# 2026-12-24, 36 seconds of a round of Goose's for this one line), or in a function that is called.
					before = [node for earlier in block[:at] for node in ast.walk(earlier) if isinstance(node, ast.Expr)]
					before += [node for one in list(before) if ast.unparse(one.value.func if isinstance(one.value, ast.Call) else one.value).split(".")[-1] in functions
						for node in ast.walk(functions[ast.unparse(one.value.func if isinstance(one.value, ast.Call) else one.value).split(".")[-1]]) if isinstance(node, ast.Expr)]
					before = [(who, what, given) for who, what, given in map(call, before) if given]
				else:
					before = [(who, what, given) for who, what, given in map(call, block[:at]) if given]
				mine = [given for who, what, given in before if who == on and what in ("SetValue", "ChangeValue")]
				if not mine or any(who == on and what in ("AppendText", "WriteText") for who, what, _given in before):
					continue
				if wrong[3] == _FIRST_LINE:
					if on in multi:
						made = [f"if {on}.GetNumberOfLines() > 1 and len({on}.GetValue()) < {MOST_READ} - {on}.GetNumberOfLines():", f"\t{on}.SelectAll()"]
						step = "\t" if raw[:1] == "\t" else "    "
						added[statement.lineno] = [raw[:statement.col_offset] + text.replace("\t", step) for text in made]
						for later in block[at + 1:]:
							# Afterwards the cursor stays where it is: put at the beginning, nothing would be selected any more.
							if call(later)[0] == on and _TO_BEGIN.search(ast.unparse(later)) and re.fullmatch(rf"\s*{re.escape(ast.unparse(later))}\s*(?:#.*)?", lines[later.lineno - 1]):
								added[later.lineno] = None
					continue
				# The text of a field that the program reads again is not added to.
				if re.search(rf"\b{re.escape(on)}\.(?:Get(?:Value|LineText|Range|LastPosition|StringSelection)\b|Value\b)", re.sub(rf"{re.escape(on)}\.SetValue\({re.escape(on)}\.GetValue\(\)|len\({re.escape(on)}\.GetValue\(\)\)", "", source)):
					continue
				heard, more = " ".join(ast.unparse(item) for given in mine for item in given), []
				for who, what, given in before:
					text = ast.unparse(given[0])
					if who == on or text in ("''", '""') or f"{who}.Get" in heard or who in [other for other, _how in more]:
						continue
					if who in fields and who not in multi and what in ("SetValue", "ChangeValue"):
						caption = captions.get(who, "")
						more.append((who, f" + {json.dumps(', ' + caption + ': ' if caption else ', ', ensure_ascii=False)} + {who}.GetValue()"))
					elif who in silent and what in ("SetLabel", "SetLabelText") and not isinstance(given[0], ast.Constant):
						more.append((who, f" + \", \" + {who}.GetLabel()"))
				# Only what the reading of the handler found missing: a label that says the same again is left out.
				more = [how for who, how in more if re.search(rf"(?<![\w.]){re.escape(who)}(?![\w.])", wrong[2])]
				if more:
					added[statement.lineno] = [f"{raw[:statement.col_offset]}{on}.SetValue({on}.GetValue(){''.join(more)})"]
	return added


_PUTS = frozenset(("SetValue", "ChangeValue", "AppendText", "WriteText"))


def heard(source):
	"""A wxPython file in which what comes of every button is heard, as far as plain code is certain how (_oneHeard, _saidTogether); or None where nothing was to be done."""
	made = None
	for _round in range(2 * MAX_UNHEARD):
		better = _oneHeard(made or source) or _together(made or source)
		if better is None:
			break
		made = better
	return made


def _together(source):
	"""The file with what _saidTogether adds, or None where that made nothing better."""
	try:
		tree = ast.parse(source)
		before = _pythonUnheard(tree, source)
		added = _saidTogether(tree, source) if before else {}
		if not added:
			return None
		lines = source.split("\n")
		for line in sorted(added, reverse=True):
			if added[line] is None:
				del lines[line - 1]
				continue
			lines[line - 1:line - 1] = [text + ("\r" if lines[line - 1].endswith("\r") else "") for text in added[line]]
		made = "\n".join(lines)
		# A text to which another was added can have several lines, so what is left may be the lesser fault of the two.
		weight = lambda wrong: sum(1 if item[3] == _FIRST_LINE else 2 for item in wrong)
		return made if weight(_pythonUnheard(ast.parse(made), made)) < weight(before) else None
	except (SyntaxError, ValueError, RecursionError):
		return None


def _oneHeard(source):
	"""A wxPython file in which the one read-only field that a button's handler fills gets the focus right after, so that a screen reader says what came out; or None where nothing was to be
	done or it is not certain how. Handed the file and told where, the real Qwen3 14B needed two rounds and nearly five minutes for it, lost the end of the file in the first, and made a new
	field at every press in the second (inside NVDA, 2026-12-24)."""
	try:
		tree = ast.parse(source)
	except (SyntaxError, ValueError, RecursionError):
		return None
	before = _pythonUnheard(tree, source)
	if not before:
		return None
	fields = {ast.unparse(target) for node in ast.walk(tree) if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and ast.unparse(node.value.func).endswith("TextCtrl") and "TE_READONLY" in ast.unparse(node.value) for target in node.targets}
	functions = {node.name: node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}

	def fills(node, seen=()):
		"""The read-only fields a statement puts a text into, itself or in a function of the file it calls."""
		found = set()
		for call in ast.walk(node):
			if not isinstance(call, ast.Call):
				continue
			last, on = ast.unparse(call.func).split(".")[-1], ast.unparse(call.func.value) if isinstance(call.func, ast.Attribute) else ""
			if last in functions and last not in seen and len(seen) < MAX_FOLLOWED:
				found |= fills(functions[last], (*seen, last))
			elif on in fields and last in _PUTS and call.args and ast.unparse(call.args[0]) not in ("''", '""'):
				found.add(on)
		return found

	lines, added = source.split("\n"), {}
	for bind in ast.walk(tree):
		if not (isinstance(bind, ast.Call) and isinstance(bind.func, ast.Attribute) and bind.func.attr == "Bind" and len(bind.args) > 1 and ast.unparse(bind.args[0]).split(".")[-1] in _PRESSED):
			continue
		handler = functions.get(ast.unparse(bind.args[1]).split(".")[-1])
		if handler is None or _handlerUnheard(handler, handler.name, functions, _silentNames(tree), fields) is None:
			continue
		into = fills(handler, (handler.name,))
		if len(into) != 1 or any(isinstance(node, ast.Attribute) and node.attr.startswith("SetFocus") for node in ast.walk(handler)):
			continue  # what is told stands in several places, or the handler sends the focus somewhere itself
		field = next(iter(into))
		if not field.startswith("self."):
			continue
		for block in [getattr(node, name) for node in ast.walk(handler) for name in ("body", "orelse", "finalbody") if isinstance(getattr(node, name, None), list)]:
			puts = [node for node in block if isinstance(node, ast.Expr) and fills(node, (handler.name,))]
			if puts:
				last = puts[-1]
				raw = lines[last.lineno - 1]
				if raw[:last.col_offset].strip() or not lines[last.end_lineno - 1].rstrip().endswith(")"):
					return None  # several statements on one line
				added[last.end_lineno] = raw[:last.col_offset] + field + ".SetFocus()" + ("\r" if raw.endswith("\r") else "")
	if not added:
		return None
	for line in sorted(added, reverse=True):
		lines.insert(line, added[line])
	made = "\n".join(lines)
	try:
		return made if len(_pythonUnheard(ast.parse(made), made)) < len(before) else None
	except (SyntaxError, ValueError, RecursionError):
		return None


def _silentNames(tree):
	return {ast.unparse(target) for node in ast.walk(tree) if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and ast.unparse(node.value.func).endswith("StaticText") for target in node.targets}


def _block(source, at):
	"""The text between the brace at this place and the one that closes it."""
	deep = 0
	for match in re.compile(r"\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|[{}]").finditer(source, at):
		if match.group(0) in "{}":
			deep += 1 if match.group(0) == "{" else -1
			if deep == 0:
				return source[at:match.end()]
	return source[at:]


_EMPTY = r"(?:\"\"|''|\[?[Ss]tring\]?(?:\.|::)Empty)"


def _blanked(body, fixed):
	"""A handler without the focus it gives to a read-only field that it only empties, and that field or "": a screen reader says then that it is
	blank. Whether anything else puts a text into the field is read from the same handler only."""
	for name in fixed:
		field = rf"(?i:\b{re.escape(name)}\s*\.\s*)"
		focus = field + r"(?i:Focus|Select|requestFocus\w*)\s*\(\s*\)"
		if re.search(focus, body) and re.search(rf"{field}(?:(?i:Clear)\s*\(\s*\)|setText\s*\(\s*\"\"\s*\)|(?i:Text)\s*=\s*{_EMPTY})", body) and not re.search(
				rf"{field}(?:(?i:append\w*)\s*\(|setText\s*\((?!\s*\"\"\s*\))|(?i:Text)\s*\+?=(?!=)(?!\s*{_EMPTY}\s*(?:[;\n}}]|$)))", body):
			return re.sub(focus, "", body), name
	return body, ""


def _unheard(source, whole, handlers, made, sets, tells, text):
	"""The same for a language with braces: handlers finds where the body of a button's handler begins, made gives the names of the labels, sets
	(with {names}) the change of one to something worked out, tells what is heard."""
	names = {name for groups in re.findall(made, source) for name in (groups if isinstance(groups, tuple) else (groups,)) if name}
	# A label that is told of by itself, set in a layout or another file, is heard.
	if not names or _SPEAKS.search(whole) or re.search(r"[Ll]iveRegion|LiveSetting", whole):
		return []
	change = re.compile(sets.format(names="|".join(sorted(re.escape(name) for name in names))))
	fixed = sorted(set(re.findall(r"(\w+)\s*\.\s*(?:(?i:ReadOnly)\s*=\s*\$?(?i:true)|setEditable\s*\(\s*false)|(\w+)\s*=\s*new\s+(?:[\w.]+\.)?TextBox\s*(?:\(\s*\)\s*)?\{[^{}]*\bReadOnly\s*=\s*true", source)))
	fixed = [name for groups in fixed for name in groups if name]
	own = {}
	for found in re.finditer(r"\b(?:void|int|bool|boolean|String|string|private|public)\s+(\w+)\s*\([^(){};]*\)\s*\{", source):
		own.setdefault(found.group(1), found.end() - 1)
	for number, found in enumerate(re.finditer(handlers, source)):
		if number >= MAX_HANDLERS:
			break
		at, reach, seen, first, told, blank = found.end(), [], set(), None, False, ""
		brace = source.find("{", found.start(), found.end())
		reach.append((brace, _block(source, brace)) if brace >= 0 else (at, re.split(r"[;\n]", source[at:], maxsplit=1)[0]))
		while reach and not told:
			start, body = reach.pop()
			left, name = _blanked(body, fixed)
			blank = blank or name
			told = re.search(tells, left) is not None
			hit = change.search(body)
			if hit and first is None:
				first = (source.count("\n", 0, start + hit.start()) + 1, next(name for name in hit.groups() if name))
			for name in set(re.findall(r"\b(\w+)\s*\(", body)) - seen:
				seen.add(name)
				if name in own:
					reach.append((own[name], _block(source, own[name])))
			told = told or len(seen) > MAX_FOLLOWED * 10
		if blank and not told:
			return [(first[0] if first else source.count("\n", 0, at) + 1, "unheard", f"after a button the focus goes to {blank} while that is empty, so a screen reader says only that it is blank: put what came out into it "
				"before it gets the focus", _UNHEARD)]
		if first and not told:
			return [(first[0], "unheard", text.format(name=first[1]), _UNHEARD)]
	return []


def _pageUnheard(source, whole):
	"""A page whose script changes a text after a press, and nothing in the project's pages or scripts tells a screen reader of it."""
	if re.search(r"role\s*=\s*[\"']?(?:status|alert|log|timer)|\"role\"|'role'|aria-live|ariaLive|ariaNotify|<output\b|\.focus\s*\(|\balert\s*\(|speechSynthesis|\.showModal\s*\(|\bsetInterval\s*\(", whole):
		return []
	if not re.search(r"\bonclick\b|\bonsubmit\b|addEventListener\s*\(\s*[\"'](?:click|submit|key\w+)", whole):
		return []
	names = dict(re.findall(r"\b(?:const|let|var)\s+(\w+)\s*=\s*document\s*\.\s*(?:getElementById|querySelector)\s*\(\s*[\"']#?([\w-]+)[\"']\s*\)", source))
	for match in re.finditer(r"(?:document\s*\.\s*(?:getElementById|querySelector)\s*\(\s*[\"']#?([\w-]+)[\"']\s*\)|\b(\w+))\s*\.\s*(?:textContent|innerText|innerHTML)\s*\+?=(?!=)(?!\s*(?:\"[^\"\n]*\"|'[^'\n]*'|`[^`$]*`)\s*(?:[;\n}]|$))", source):
		ident = match.group(1) or names.get(match.group(2))
		if ident:
			return [(source.count("\n", 0, match.start()) + 1, "unheard", f"the script changes the element {ident} after a press, and a screen reader says nothing of it: give that element role=\"status\" in the page", _UNHEARD)]
	return []


# A line of a picture made of signs, as small models draw dice and boards: no word in it, and a bar or a corner of a box. The line under
# the headings of a Markdown table is none.
_SIGNS = re.compile(r"^(?!\s*\|?[\s:|-]*--[\s:|-]*$)(?=.*[|\u2500-\u257f])(?=(?:.*\S){4}|\s*[|\u2502\u2551].{2,}[|\u2502\u2551]\s*$)[\s|+\-_=*#oO./\\\\()@\u2500-\u259f\u25a0-\u25cf\u2022\u00b7]+$")
_DRAWING = (
	"drawing", "a picture is drawn out of signs such as - and |, and a screen reader says every single sign: take the picture out and say in words what it shows", "it draws pictures out of signs")
_CLEARING = (
	"clear", "the program clears the screen or moves the cursor, so a screen reader loses what was said: take that out and write each new line below the one before", "it clears the screen")
_ESCAPES = re.compile(r"\x1b\[(?:[0-3]?J|\d*;?\d*[Hf]|\d*[A-D])")


def _drawn(texts):
	"""The line of the first of three or more such lines. texts: [(line, a text of the source as the program writes it)]."""
	lines = [at for at, text in texts for line in text.split("\n") if _SIGNS.match(line)]
	return [(lines[0], *_DRAWING)] if len(lines) >= 3 else []


def _console(source, clears=r"\bsystem\s*\(\s*\"(?:cls|clear)\b"):
	"""What a console program in a language with quotes and backslashes writes: the screen cleared, a picture of signs."""
	texts, first = [], re.search(clears, source)
	for match in re.finditer(r"\"((?:\\.|[^\"\\\n])*)\"|`([^`]*)`", source):
		text = match.group(1) if match.group(1) is not None else match.group(2)
		texts.append((source.count("\n", 0, match.start()) + 1, re.sub(r"\\(?:033|x1[bB]|u001[bB]|u\{1[bB]\}|e)(?=\[)", "\x1b", text).replace("\\n", "\n").replace("\\\\", "\\")))
	at = [source.count("\n", 0, first.start()) + 1] if first else [line for line, text in texts if _ESCAPES.search(text)][:1]
	return [(line, *_CLEARING) for line in at] + _drawn(texts)


def _plainConsole(source, _whole):
	return _console(_bare(source))


def _script(source, whole):
	return _console(_bare(source)) + _pageUnheard(source, whole)


def _python(source, whole):
	try:
		tree = ast.parse(source)
	except (SyntaxError, ValueError, RecursionError):
		return []
	found, seen, made, labels = [], set(), [], 0
	texts = sorted((node.lineno, node.value) for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, str))
	clears = [node.lineno for node in ast.walk(tree) if isinstance(node, ast.Call) and node.args and re.search(r"(?:^|\.)(?:system|run|call|Popen)$", ast.unparse(node.func)) and re.search(r"['\"](?:cls|clear)\b", ast.unparse(node.args[0]))]
	found += [(line, *_CLEARING) for line in sorted(clears + [line for line, text in texts if _ESCAPES.search(text)])[:1]] + _drawn(texts)
	for node in ast.walk(tree):
		names = [item.name for item in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) and not node.level else []
		for name in names:
			root = name.split(".")[0]
			if root in _DRAWN and root not in seen and not (root in _GAMES and _SPEAKS.search(whole)):
				seen.add(root)
				found.append((node.lineno, "toolkit", f"{_DRAWN[root]} draws its controls itself, and a screen reader finds nothing in its window" + (
					": let the program say aloud what happens, or make it a console program or a web page" if root in _GAMES else ": make the window with wxPython, or make it a console program or a web page"),
					"its window is drawn in a way that tells a screen reader nothing"))
		if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id == "wx":
			if node.func.attr in ("StaticText", "StaticBox", "StaticBoxSizer"):
				labels += 1
			elif node.func.attr in ("TextCtrl", "ListBox", "CheckListBox", "Choice", "ComboBox", "ListCtrl", "TreeCtrl", "SpinCtrl", "Slider", "SearchCtrl"):
				made.append((node.lineno, node.func.attr))
	# "StaticText" anywhere: labels made by a helper, as in NVDA's own gui/guiHelper.py, are labels too.
	if made and not labels and not re.search(r"StaticText|StaticBox|Labell?ed", whole):
		found.append((made[0][0], "label", f"wx.{made[0][1]} and the other fields have no wx.StaticText made right before them, so they have no name", "its fields have no labels"))
	elif made:
		found += _unlabelled(tree, whole)
	return found + pykeys.found(tree) + _pythonUnheard(tree, whole)


# How a wxPython control is named, measured on 2026-12-23 (above): those that need a label before them, what names the next one, and what does not.
_NEED_LABEL = frozenset(("TextCtrl", "ListBox", "CheckListBox", "Choice", "ComboBox", "ListCtrl", "TreeCtrl", "Slider"))
_LABELS = frozenset(("StaticText", "StaticBox", "StaticBoxSizer"))
_NO_LABELS = _NEED_LABEL | frozenset(("Button", "ToggleButton", "BitmapButton", "CheckBox", "StaticBitmap", "StaticLine"))
_NO_CHANGE = frozenset(("Panel", "Gauge"))
# What holds controls: the first one on it has nothing before it that could name it.
_HOLDERS = frozenset(("Dialog", "Frame", "Panel"))
_NAMELESS = "a field has no name"
# What the name of a field in the code says of its kind and not of what it holds, and the label where nothing else is left.
_KIND_WORDS = frozenset("self text txt ctrl control field box edit list lst listbox choice combo cb tree slider widget view area panel readonly read only wx tc lb the my".split())
_USUAL = {"TextCtrl": "Text", "ListBox": "List", "CheckListBox": "List", "ListCtrl": "List", "Choice": "Choice", "ComboBox": "Choice", "TreeCtrl": "Tree", "Slider": "Value"}
MAX_UNLABELLED = 5


def _unlabelled(tree, whole):
	"""The fields of a wxPython window that are certainly made with no label right before them, though the file has labels."""
	return [(call.lineno, "label", _namelessText(target, kind, last), _NAMELESS) for _statement, call, target, kind, last, _parent in _nameless(tree, whole)[:MAX_UNLABELLED]]


def _namelessText(target, kind, last):
	field = target or "the wx." + kind
	return f"{field} is made {'first on its' if last in _HOLDERS else 'right after a'} wx.{last}, so it has no name for a screen reader: make a wx.StaticText that says what {field} holds in the line right before it, on the same parent"


def _nameless(tree, whole):
	"""Those fields, each as (its statement, the call that makes it, what it is assigned to or "", its kind, what was made right before it, its
	parent). Only what stands one after the other in the same block is read, and anything that may make a control between them ends it."""
	if re.search(r"guiHelper|BoxSizerHelper|InTabOrder|SetAccessible|wx\.Accessible|SetHint|\.Reparent\b", whole):
		return []
	functions, found = {node.name for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}, []

	def parentOf(call):
		given = call.args[0] if call.args else next((word.value for word in call.keywords if word.arg == "parent"), None)
		return ast.unparse(given) if isinstance(given, (ast.Name, ast.Attribute)) else ""

	def block(statements):
		last = {}  # parent: what was made on it last, in this block
		for statement in statements:
			inside = [getattr(statement, name, None) for name in ("body", "orelse", "finalbody")] + [item.body for item in getattr(statement, "handlers", None) or ()]
			inside = [part for part in inside if isinstance(part, list) and part]
			if inside:
				for part in inside:
					block(part)
				last = {}
				continue
			calls = sorted((node for node in ast.walk(statement) if isinstance(node, ast.Call)), key=lambda node: (node.lineno, node.col_offset))
			for call in calls:
				name = ast.unparse(call.func)
				kind = name[3:] if name.startswith("wx.") else ""
				if name.split(".")[-1] in functions or name.startswith("super()"):
					last = {}
				elif kind in _LABELS | _NO_LABELS:
					parent = parentOf(call)
					if not parent:
						last = {}
						continue
					if kind in _NEED_LABEL and last.get(parent) in _NO_LABELS | _HOLDERS:
						found.append((statement, call, ast.unparse(statement.targets[0]) if isinstance(statement, ast.Assign) and statement.value is call else "", kind, last[parent], parent))
					last[parent] = kind
				elif kind not in _NO_CHANGE:
					# Another class, or a function of another file, that is given a window may make controls on it.
					for given in [*call.args, *(word.value for word in call.keywords)]:
						if isinstance(given, (ast.Name, ast.Attribute)):
							last.pop(ast.unparse(given), None)
				if kind in _HOLDERS and isinstance(statement, ast.Assign) and statement.value is call and len(statement.targets) == 1:
					last[ast.unparse(statement.targets[0])] = kind

	block(tree.body)
	return found


def _labelFor(target, kind, call):
	"""The label of a field, from what the code calls it: result_text is the Result."""
	words = [word.lower() for word in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])", target.split(".")[-1])]
	words = [word for word in words if word not in _KIND_WORDS and len(word) > 1]
	return " ".join(words).capitalize() or ("Result" if kind == "TextCtrl" and "TE_READONLY" in ast.unparse(call) else _USUAL[kind])


def labelled(source, wanted=None):
	"""A wxPython file with a label made right before each field that certainly has none, or None where nothing was to be done or it is not certain
	how. wanted: only those of which one of these texts of a Problem tells. Told exactly where, the real Qwen3 14B put the label after the field, three times out of three (2026-12-23). The label is shown before the
	field where that stands in a plain row or column; else it has no size, so that it names the field and moves nothing in the window."""
	try:
		tree = ast.parse(source)
	except (SyntaxError, ValueError, RecursionError):
		return None
	lines, added = source.split("\n"), []
	rows = {ast.unparse(target) for node in ast.walk(tree) if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and ast.unparse(node.value.func) in ("wx.BoxSizer", "wx.StaticBoxSizer") for target in node.targets}
	places = [node for node in ast.walk(tree) if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Attribute) and node.value.func.attr == "Add" and node.value.args]
	indent = lambda node: lines[node.lineno - 1][:len(lines[node.lineno - 1]) - len(lines[node.lineno - 1].lstrip())]
	alone = lambda node: lines[node.lineno - 1].lstrip().startswith(ast.unparse(node).split("(")[0].split(" ")[0]) and len(indent(node)) == node.col_offset
	for statement, call, target, kind, last, parent in _nameless(tree, source):
		if wanted is not None and _namelessText(target, kind, last) not in wanted:
			continue
		if not target or len(statement.targets) != 1 or not re.fullmatch(r"\w+(?:\.\w+)*", target) or not alone(statement):
			continue
		name = next((name for name in (target + "_label", target + "_name", target + "_caption") if not re.search(rf"\b{re.escape(name.split('.')[-1])}\b", source)), "")
		if not name:
			continue
		shown = [node for node in places if ast.unparse(node.value.args[0]) == target]
		inRow = len(shown) == 1 and ast.unparse(shown[0].value.func.value) in rows and alone(shown[0])
		ending = "\r" if lines[statement.lineno - 1].endswith("\r") else ""
		added.append((statement.lineno, f"{indent(statement)}{name} = wx.StaticText({parent}, label=\"{_labelFor(target, kind, call)}\"{'' if inRow else ', size=(0, 0)'}){ending}"))
		if inRow:
			added.append((shown[0].lineno, f"{indent(shown[0])}{ast.unparse(shown[0].value.func)}({name}, 0, wx.LEFT | wx.TOP, 5){ending}"))
	if not added:
		return None
	for line, text in sorted(added, reverse=True):
		lines.insert(line - 1, text)
	made = "\n".join(lines)
	try:
		return made if len(_nameless(ast.parse(made), made)) < len(_nameless(tree, source)) else None
	except (SyntaxError, ValueError, RecursionError):
		return None


_VOICE_SHUT = "the program talks, and its voice cannot be set"


def opener(source):
	"""A Python file with a button that opens VisionClaw's settings of the voice (speech.py), or None where it is not certain where it goes: right after the
	last button of a window, made and put into the window the way that one is. The real Qwen3 14B was asked for that one button on 2026-12-23 and got lost in it for two hours."""
	if "speech.settings" in source or not re.search(r"^\s*import speech\b", source, re.MULTILINE):
		return None
	try:
		tree = ast.parse(source)
	except (SyntaxError, ValueError, RecursionError):
		return None
	boxes = {ast.unparse(node.targets[0]) for node in ast.walk(tree) if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and ast.unparse(node.value.func) in ("wx.BoxSizer", "wx.StaticBoxSizer", "wx.WrapSizer")}
	spots = []
	for window in [node for node in ast.walk(tree) if isinstance(node, ast.ClassDef) and any(ast.unparse(base) in ("wx.Frame", "wx.Dialog", "wx.Panel") for base in node.bases)]:
		for body in [node for node in window.body if isinstance(node, ast.FunctionDef) and node.args.args and node.args.args[0].arg == "self"]:
			made = [node for node in body.body if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.value, ast.Call) and ast.unparse(node.value.func) == "wx.Button" and node.value.args]
			for button in made[-1:]:
				name = ast.unparse(button.targets[0])
				puts = [node for node in body.body if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Attribute) and node.value.func.attr == "Add" and node.value.args
					and ast.unparse(node.value.args[0]) == name and ast.unparse(node.value.func.value) in boxes]
				if len(puts) == 1:
					spots.append((button, puts[0].value, puts[0]))
	if len(spots) != 1 or "speechSettingsButton" in source:
		return None
	button, put, last = spots[0]
	lines = source.split("\n")
	raw = lines[last.lineno - 1]
	indent, ending = raw[:len(raw) - len(raw.lstrip())], "\r" if raw.endswith("\r") else ""
	rest = [ast.unparse(node) for node in put.args[1:]] + [f"{word.arg}={ast.unparse(word.value)}" for word in put.keywords if word.arg]
	new = [
		f'speechSettingsButton = wx.Button({ast.unparse(button.value.args[0])}, label="Speech settings")',
		"speechSettingsButton.Bind(wx.EVT_BUTTON, lambda event: speech.settings(self))",
		f"{ast.unparse(put.func)}({', '.join(['speechSettingsButton'] + rest)})"]
	lines[last.end_lineno:last.end_lineno] = [indent + line + ending for line in new]
	made = "\n".join(lines)
	try:
		ast.parse(made)
	except (SyntaxError, ValueError, RecursionError):
		return None
	return made


def correct(folder, found):
	"""What plain code corrects by itself of the problems found: the fields without a label, what a timer shows and a talking program does not say, what a button puts into a
	field that nobody hears (heard), and where the keyboard goes in a window (pykeys.py), in the files they are in. Returns the problems that are gone then."""
	done = []
	for item in [item for item in found if item.plain in (_MUTE, _VOICE_SHUT) and item.file.lower().endswith((".py", ".pyw"))]:
		path = os.path.join(folder, item.file)
		try:
			with open(path, encoding="utf-8", newline="") as f:
				made = (_voiced if item.plain == _MUTE else opener)(f.read())
			if made is not None:
				with open(path, "w", encoding="utf-8", newline="") as f:
					f.write(made)
				done.append(item)
		except (OSError, UnicodeError):
			continue
	for name in dict.fromkeys(item.file for item in found if item.kind == "unheard" and item.file.lower().endswith((".py", ".pyw"))):
		path = os.path.join(folder, name)
		try:
			with open(path, encoding="utf-8", newline="") as f:
				made = heard(f.read())
			if made is not None:
				with open(path, "w", encoding="utf-8", newline="") as f:
					f.write(made)
				left = len(_pythonUnheard(ast.parse(made), made))
				mine = [item for item in found if item.file == name and item.kind == "unheard"]
				done += mine[:max(0, len(mine) - left)]
		except (OSError, UnicodeError):
			continue
	for name in dict.fromkeys(item.file for item in found if item.kind == pykeys.KIND):
		path = os.path.join(folder, name)
		try:
			with open(path, encoding="utf-8", newline="") as f:
				made = pykeys.placed(f.read())
			if made is not None:
				with open(path, "w", encoding="utf-8", newline="") as f:
					f.write(made)
				left = {plain for _line, _kind, _text, plain in pykeys.found(ast.parse(made))}
				done += [item for item in found if item.file == name and item.kind == pykeys.KIND and item.plain not in left]
		except (OSError, UnicodeError):
			continue
	for name in dict.fromkeys(item.file for item in found if item.plain == _NAMELESS and item.file.lower().endswith((".py", ".pyw"))):
		path = os.path.join(folder, name)
		try:
			with open(path, encoding="utf-8", newline="") as f:
				source = f.read()
			made = labelled(source, {item.text for item in found if item.file == name})
			if made is None:
				continue
			with open(path, "w", encoding="utf-8", newline="") as f:
				f.write(made)
		except (OSError, UnicodeError):
			continue
		left = [text for _line, _kind, text, _plain in _python(made, made)]
		done += [item for item in found if item.file == name and item.plain == _NAMELESS and item.text not in left]
	return done


def _any(source, whole, fields, names, text, plain="its fields have no labels", kind="label"):
	"""Fields are made in a file, and no file of the project names any: a label may be made by a helper in another file."""
	first = re.search(fields, source)
	if not first or re.search(names, source) or re.search(names, whole):
		return []
	return [(source.count("\n", 0, first.start()) + 1, kind, text, plain)]


def _bare(source, hashes=False):
	"""Source without its comments, each line kept where it was; texts in quotes stay."""
	keep = lambda found: found.group(0) if found.group(0)[0] in "\"'" else "\n" * found.group(0).count("\n")
	return re.sub(r"\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|/\*.*?\*/|//[^\n]*" + (r"|#[^\n]*" if hashes else ""), keep, source, flags=re.DOTALL)


def _java(source, whole):
	source = _bare(source)
	if "android." in source:
		return _any(source, whole, r"\bnew\s+EditText\s*\(", r"\b(?:setHint|setLabelFor|setContentDescription)\s*\(", "an EditText is made without setHint, and no TextView names it with setLabelFor") + _any(
			source, whole, r"\bnew\s+ImageButton\s*\(", r"\bsetContentDescription\s*\(", "an ImageButton is made without setContentDescription", "a picture button has no name", "alt") + _unheard(
			source, whole, r"\bonClick\s*\(\s*(?:final\s+)?View\s+\w+\s*\)\s*\{|\bsetOnClickListener\s*\(\s*\(?\s*\w+\s*\)?\s*->\s*\{?", r"\bTextView\s+(\w+)|\b(\w+)\s*=\s*new\s+TextView\b",
			_SETS, r"announceForAccessibility|\bToast\b|Dialog\b|\.requestFocus|sendAccessibilityEvent|TextToSpeech|\.speak\s*\(",
			"after a button only the TextView {name} changes, and TalkBack does not say it: call setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE) on it")
	return _console(source) + _any(source, whole, r"\bnew\s+J(?:TextField|TextArea|PasswordField|FormattedTextField|ComboBox|List|Table|Tree|Spinner|Slider)\b", r"\b(?:setLabelFor|setAccessibleName)\s*\(",
		"the fields have no name: no label is tied to them with setLabelFor, and nothing calls setAccessibleName") + _unheard(
			source, whole, r"\bactionPerformed\s*\([^)]*\)\s*\{|\baddActionListener\s*\(\s*\(?\s*\w+\s*\)?\s*->\s*\{?", r"\bJLabel\s+(\w+)|\b(\w+)\s*=\s*new\s+JLabel\b", _SETS,
			r"\.requestFocus|\bJOptionPane\b|firePropertyChange|\.beep\s*\(|\.speak\s*\(", "after a button only the JLabel {name} changes, which a screen reader does not say because it has no focus: put what came out into a JTextField "
			"with setEditable(false) and call requestFocusInWindow on it there, or show it with JOptionPane")


_SETS = r"\b({names})\s*\.\s*setText\s*\((?!\s*\"[^\"\n]*\"\s*\))"
_TOLD_NET = r"\.(?:Focus|Select)\s*\(|\bActiveControl\b|\bMessageBox\b|RaiseAutomationNotification|RaiseLiveRegionChanged|AccessibilityNotifyClients|\bLiveSetting\b|SystemSounds|\bBeep\b|\.Speak\w*\s*\("
_FORMS_UNHEARD = (
	"after a button only the Label {name} changes, which a screen reader does not say because it has no focus: put what came out into a TextBox with ReadOnly set and call Focus on it there, or show it with MessageBox.Show")


def _csharp(source, whole):
	source = _bare(source)
	return _console(source, r"\bConsole\s*\.\s*(?:Clear|SetCursorPosition)\s*\(") + _any(source, whole, r"\bnew\s+(?:[\w.]+\.)?(?:TextBox|RichTextBox|MaskedTextBox|ComboBox|ListBox|CheckedListBox|ListView|TreeView|NumericUpDown|TrackBar|DataGridView)\s*[({]",
		r"\bnew\s+(?:[\w.]+\.)?(?:Label|GroupBox)\s*[({]|\bAccessibleName\b|\bAutomationProperties\b", "the fields have no name: no Label comes right before them in the tab order, and no AccessibleName is set") + _unheard(
			source, whole, r"\(\s*object\??\s+\w+\s*,\s*(?:System\.)?(?:Routed)?EventArgs\s+\w+\s*\)\s*\{|\bClick\s*\+=\s*(?:async\s*)?(?:delegate\s*(?:\([^)]*\))?|\([^)]*\)\s*=>)\s*\{?",
			r"\bLabel\??\s+(\w+)|\b(\w+)\s*=\s*new\s+(?:[\w.]+\.)?Label\b", r"\b({names})\s*\.\s*Text\s*\+?=(?!=)(?!\s*\"[^\"\n]*\"\s*;)", _TOLD_NET, _FORMS_UNHEARD)


def _powershell(source, whole):
	return _any(source, whole, r"(?i)System\.Windows\.Forms\.(?:TextBox|RichTextBox|ComboBox|ListBox|CheckedListBox|ListView|TreeView|NumericUpDown|TrackBar)\b", r"(?i)System\.Windows\.Forms\.(?:Label|GroupBox)\b|\bAccessibleName\b",
		"the fields have no name: no Label comes right before them in the tab order, and no AccessibleName is set") + _unheard(
			source, whole, r"(?i)\.Add_Click\s*\(\s*\{", r"(?i)\$(\w+)\s*=\s*New-Object\s+(?:-TypeName\s+)?['\"]?System\.Windows\.Forms\.Label\b|\$(\w+)\s*=\s*\[System\.Windows\.Forms\.Label\]::new",
			r"(?i)\$(?:script:|global:)?({names})\.Text\s*\+?=(?!\s*'[^'\n]*'\s*(?:[;\n}}]|$)|\s*\"[^\"$\n]*\"\s*(?:[;\n}}]|$))", "(?i)" + _TOLD_NET, _FORMS_UNHEARD)


def _windows(source, whole):
	source = _bare(source)
	if not re.search(r"\bCreateWindow(?:Ex)?[AW]?\s*\(", source):
		return _console(source)
	found = _any(source, whole, r"(?i)\"(?:EDIT|COMBOBOX|LISTBOX|RICHEDIT\w*|SysListView32|SysTreeView32|msctls_trackbar32)\"|\bWC_(?:EDIT|COMBOBOX|LISTBOX|LISTVIEW|TREEVIEW)[AW]?\b", r"(?i)\"STATIC\"|\bWC_STATIC[AW]?\b",
		"the fields have no name: no STATIC with a label is made right before them")
	if re.search(r"\bIsDialogMessage|\bDialogBox|\bCreateDialog", whole):  # it may be in another file
		return found
	return found + _any(source, whole, r"(?i)\"(?:EDIT|BUTTON|COMBOBOX|LISTBOX)\"|\bWC_(?:EDIT|BUTTON|COMBOBOX|LISTBOX)[AW]?\b", r"\bIsDialogMessage", "the message loop does not call IsDialogMessage, so Tab does not move between the controls", "Tab does not move between its controls", "tab")


def _markup(source, whole):
	"""An Android layout, or a window of WPF."""
	found = []
	source = re.sub(r"<!--.*?-->", lambda comment: "\n" * comment.group(0).count("\n"), source, flags=re.DOTALL)
	android = "schemas.android.com" in source
	texts = set(re.findall(r"android:labelFor=\"@\+?id/([^\"]+)\"", source))
	for tag in re.finditer(r"<([\w.:]+)\b([^<>]*?)/?>", source, re.DOTALL):
		name, attrs, line = tag.group(1).split(".")[-1], tag.group(2), source.count("\n", 0, tag.start()) + 1
		if android and name in ("ImageButton", "ImageView", "FloatingActionButton") and "contentDescription" not in attrs and "importantForAccessibility=\"no" not in attrs:
			found.append((line, "alt", f"the {name} has no android:contentDescription", "a picture or picture button has no name"))
		elif android and name in ("EditText", "AutoCompleteTextView"):
			ident = re.search(r"android:id=\"@\+?id/([^\"]+)\"", attrs)
			if "android:hint" not in attrs and "contentDescription" not in attrs and not (ident and ident.group(1) in texts):
				found.append((line, "label", f"the {name} has no TextView that names it with android:labelFor, and no android:hint", "a field has no label"))
		elif not android and name in ("TextBox", "ComboBox", "ListBox", "ListView", "PasswordBox", "Slider", "DataGrid", "TreeView") and "http://schemas.microsoft.com/winfx" in source and "AutomationProperties." not in attrs:
			ident = re.search(r"\bName=\"([^\"]+)\"", attrs)
			if not (ident and re.search(rf"\bTarget=\"{{Binding[^\"]*\b{re.escape(ident.group(1))}\b", source)):
				found.append((line, "label", f"the {name} has no AutomationProperties.LabeledBy or AutomationProperties.Name", "a field has no label"))
	return found


_READERS = {
	".html": _page, ".htm": _page, ".py": _python, ".pyw": _python, ".java": _java, ".cs": _csharp, ".ps1": _powershell, ".c": _windows, ".cc": _windows, ".cpp": _windows, ".cxx": _windows,
	".xaml": _markup, ".xml": _markup, ".go": _plainConsole, ".rs": _plainConsole, ".js": _script}


def _files(folder):
	for at, folders, names in os.walk(folder):
		folders[:] = sorted(name for name in folders if name.lower() not in _SKIPPED and not name.startswith("."))
		for name in sorted(names):
			# VisionClaw's own part for speech is no part of what is judged.
			if os.path.splitext(name)[1].lower() in _READERS and not gooserun.ours(os.path.join(at, name)):
				yield os.path.join(at, name)


def read(path):
	try:
		if os.path.getsize(path) > MAX_BYTES:
			return ""
		with open(path, encoding="utf-8-sig", errors="replace") as f:
			return f.read()
	except OSError:
		return ""


def ownVoice(text):
	"""Where a program talks with a voice of its own, or None."""
	return _OWN_VOICE.search(text)


def _voiceless(texts, whole, folder, helped):
	"""A program that talks with a voice of its own and has no control for its rate, pitch, volume or voice (the owner, 2026-12-23). helped: VisionClaw's own file
	for speech is in the project: then its window of settings only has to be opened from somewhere."""
	calls = re.search(r"\bspeech\s*\.\s*(?:say|alert)\s*\(", whole, re.IGNORECASE)
	if helped and _OPENS.search(whole):
		return []
	for path, source in texts.items():
		at = (re.search(r"\bspeech\s*\.\s*(?:say|alert)\s*\(", source, re.IGNORECASE) if helped and calls else None) or _OWN_VOICE.search(source)
		if at is None:
			continue
		name, line = os.path.relpath(path, folder).replace(os.sep, "/"), source.count("\n", 0, at.start()) + 1
		if helped:
			called = "Speech.Settings(this)" if path.lower().endswith(".cs") else "speech.settings(self)"
			return [Problem(name, line, "voice", f"the program talks, and nothing in its window opens the settings of the voice: add a button with the label Speech settings that calls {called}", _VOICE_SHUT)]
		missing = [said for said, words in _SETTINGS if not re.search(rf"(?i)(?:{words})", _OWN_VOICE.sub(" ", whole))]
		if missing:
			listed = ", ".join(missing[:-1]) + (" and " if len(missing) > 1 else "") + missing[-1]
			return [Problem(name, line, "voice", f"the program talks with a voice of its own and has no control for its {listed}: give it settings with a standard control and a label for each of engine, voice, variant, rate, pitch and volume, and keep them for the "
				"next time", f"the program talks, and its {listed} cannot be set")]
	return []


_MUTE = "what it shows while it runs is never spoken"
_SETS_TEXT = frozenset(("SetValue", "ChangeValue", "SetLabel", "SetLabelText", "SetStatusText"))


def _ticking(tree):
	"""The functions of a wxPython file that a timer calls, with those of the file they call."""
	functions = {node.name: node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
	todo = [ast.unparse(node.args[1]).split(".")[-1] for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "Bind" and len(node.args) > 1 and ast.unparse(node.args[0]).endswith("EVT_TIMER")]
	found = []
	while todo and len(found) < MAX_FOLLOWED:
		body = functions.get(todo.pop(0))
		if body is not None and body not in found:
			found.append(body)
			todo += [ast.unparse(node.func).split(".")[-1] for node in ast.walk(body) if isinstance(node, ast.Call)]
	return found


def _unsaid(tree):
	"""What a timer changes and nothing says, though the program is to talk: [(the statement that shows it, the text)], or [] where something that changes is said."""
	shown = []
	for body in _ticking(tree):
		for node in ast.walk(body):
			if not isinstance(node, ast.Call):
				continue
			name, text = ast.unparse(node.func), node.args[0] if node.args else None
			if re.search(r"(?i)(?:^|\.)_*(?:say|alert|speak|announce|output|tell)\w*$", name) and not isinstance(text, ast.Constant):
				return []
		shown += [(node, node.value.args[0]) for node in ast.walk(body) if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and node.value.args and isinstance(node.value.func, ast.Attribute)
			and node.value.func.attr in _SETS_TEXT and not isinstance(node.value.args[0], ast.Constant)]
	return shown


def _silent(texts, folder):
	"""A Python program that is to talk and does not say what it shows. Only where VisionClaw's part for speech is in the project."""
	for path, source in texts.items():
		if not path.lower().endswith((".py", ".pyw")):
			continue
		try:
			tree = ast.parse(source)
		except (SyntaxError, ValueError, RecursionError):
			continue
		name = os.path.relpath(path, folder).replace(os.sep, "/")
		calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call) and re.fullmatch(r"speech\.(?:say|alert)", ast.unparse(node.func))]
		windows = re.search(r"^\s*(?:import|from)\s+wx\b", source, re.MULTILINE)
		if calls and not windows and gooserun.programOf(path, folder).starts:
			return [Problem(name, calls[0].lineno, "mute", "speech.py speaks only out of a program with a window, and this one has none: take import speech out and print each of these lines instead; VisionClaw puts a window around "
				"the program that says every line it prints", "it would say nothing")]
		shown = _unsaid(tree) if windows else []
		if shown:
			return [Problem(name, shown[0][0].lineno, "mute", f"the person wants to hear this program, and each time the timer runs out the text {ast.unparse(shown[0][1])} is only shown: call speech.say with the same text in the line after it", _MUTE)]
	return []


def _voiced(source):
	"""A wxPython file in which what a timer shows is said too, with VisionClaw's part for speech, or None where it is not certain how."""
	try:
		tree = ast.parse(source)
	except (SyntaxError, ValueError, RecursionError):
		return None
	shown = _unsaid(tree)
	# Oftener than once in a second nobody can listen to it.
	paces = [node.args[0].value for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "Start" and node.args and isinstance(node.args[0], ast.Constant)]
	if len(shown) != 1 or not paces or any(not isinstance(pace, (int, float)) or pace < 1000 for pace in paces):
		return None
	statement, text = shown[0]
	lines = source.split("\n")
	line = lines[statement.lineno - 1]
	said = ast.get_source_segment(source, text)
	if statement.lineno != statement.end_lineno or line[:statement.col_offset].strip() or line.encode("utf-8")[statement.end_col_offset:].strip() or not said:
		return None
	ending = "\r" if line.endswith("\r") else ""
	lines.insert(statement.lineno, f"{line[:statement.col_offset]}speech.say({said}){ending}")
	if not re.search(r"^import speech\b", source, re.MULTILINE):
		first = next((node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom)) and getattr(node, "module", "") != "__future__"), None)
		if first is None or re.search(r"\bspeech\s*=|\bas speech\b", source):
			return None
		lines.insert(first.lineno - 1, "import speech" + ending)
	made = "\n".join(lines)
	try:
		return made if not _unsaid(ast.parse(made)) else None
	except (SyntaxError, ValueError, RecursionError):
		return None


def problems(folder, talking=False):
	"""What certainly stands in a screen reader's way in a project's files, as Problems. Nothing is run and nothing changed. talking: the words ask for a program that talks (aloud)."""
	texts = {}
	for path in _files(folder):
		if len(texts) >= MAX_FILES:
			break
		texts[path] = read(path)
	whole = "\n".join(texts.values())
	helped = any(gooserun.ours(os.path.join(folder, name)) for name, _kept in _HERE.values())
	mute = _silent(texts, folder) if helped and talking else []
	# One without a window needs no button for settings: the window VisionClaw puts around it has one.
	found = mute if mute and mute[0].plain != _MUTE else mute + _voiceless(texts, whole, folder, helped)
	for path, source in texts.items():
		name = os.path.relpath(path, folder).replace(os.sep, "/")
		for line, kind, text, plain in _READERS[os.path.splitext(path)[1].lower()](source, whole) if source else ():
			found.append(Problem(name, line, kind, text, plain))
	return found


def more(found, before):
	"""The problems that were not there before a task: before is what problems gave then. Two alike count twice."""
	left, new = [item.key for item in before], []
	for item in found:
		if item.key in left:
			left.remove(item.key)
		else:
			new.append(item)
	return new


def wanted(found, words):
	"""The problems Goose is asked to correct: a toolkit the user themself named stays, and is only told of."""
	return [item for item in found if not (item.kind == "toolkit" and any(re.search(rf"\b{re.escape(name)}\b", str(words or ""), re.IGNORECASE) for name in (*_DRAWN, "tk", "turtle")))]


def addonProblems(source):
	"""What stands in the user's way in an NVDA add-on that VisionClaw or Goose writes, as sentences a model can act on: a field of a window without a name, a voice
	of its own that cannot be set. What an add-on says with NVDA is heard anyway."""
	return [text for _line, kind, text, _short in _python(source, source) if kind == "label"] + [item.text for item in _voiceless({"addon.py": source}, source, ".", False)]


def handed(folder, name):
	"""Said of a program written without the rounds that correct such things, for example one that was taken apart and written again (claw/takeapart.py): what is
	in a screen reader's way in it, with the words that have it corrected, or ""."""
	found = problems(folder)
	return f"VisionClaw read the new program for what stands in a screen reader's way: {_plain(found)}. To have it corrected, say: ask Goose to make my {name} project accessible." if found else ""


def asks(words):
	"""Whether the user's own words ask for accessibility itself: then what was there before is the task too."""
	return re.search(r"\b(?:in)?accessib|\bscreen ?readers?\b|\bnvda\b|\bjaws\b|\btalk ?back\b|\bnarrator\b|\bunlabel|\bwithout (?:a )?(?:labels?|names?)\b", str(words or ""), re.IGNORECASE) is not None


# The words of a request for accessibility and nothing else.
_ONLY = frozenset(
	"ask tell have get let make can could would you please goose visionclaw to so that it is be the a an my this that all of its in for with by and me i we us want need project program app application game tool page "
	"site website window windows file files code button buttons control controls field fields everything fully completely more better properly work works working usable use used read reads reading say says speak speaks spoken "
	"heard hear blind people person persons user users someone anyone screen reader readers screenreader screenreaders keyboard nvda jaws narrator talkback accessible accessibility inaccessible accessibly problem "
	"problems issue issues fault faults error errors bug bugs fix fixes correct improve solve repair remove check now again".split())


def only(words, name=""):
	"""Whether the user's words ask for a project (name) to be made accessible and for nothing else: then what plain code found is the task."""
	named = set(re.findall(r"\w+", str(name or "").lower()))
	return asks(words) and all(word in _ONLY or word in named for word in re.findall(r"[^\W_]+", str(words or "").lower()))


def _listed(found):
	return "\n".join(f"- {item.file}" + (f", line {item.line}" if item.line else "") + f": {item.text}." for item in found[:MAX_TOLD]) + (
		f"\n- And {len(found) - MAX_TOLD} more like these." if len(found) > MAX_TOLD else "")


def task(found):
	"""What Goose is asked after a round that left something in a screen reader's way."""
	return (
		"VisionClaw read the files of this folder for what stands in the way of a blind person with a screen reader. Correct all of this, keep everything else the program does as it is, and then "
		f"run or read it once more:\n{_listed(found)}")


def there(found):
	"""Added to a task that asks for accessibility: what plain code sees in the files already."""
	return f"What VisionClaw found in the files already:\n{_listed(found)}" if found else ""


def _plain(found):
	"""The problems for the user: each once, with how many, naming the files and no code."""
	kinds = {}
	for item in found:
		kinds.setdefault(item.plain, []).append(item.file)
	return "; ".join(f"{plain}" + (f", {len(files)} times" if len(files) > 1 else "") + " in " + ", ".join(dict.fromkeys(files)) for plain, files in kinds.items())


def report(first, left, old, name, looked=True, own=()):
	"""What the user hears of it, or "". first: what a round left and Goose was asked to correct; left: what is there now of the task's own;
	old: what was there before the task; name: the project. looked: whether the project has a window or page at all. own: what plain code
	corrected itself (correct)."""
	parts = [f"VisionClaw found this in a screen reader's way and corrected it itself: {_plain(own)}."] if own else []
	fix = f"To have it corrected, say: ask Goose to make my {name} project accessible."
	if left:
		parts.append(f"VisionClaw read the files for what stands in a screen reader's way, and this is still there: {_plain(left)}. {fix}")
	elif any(item.kind != SEEN for item in first):
		parts.append(f"VisionClaw found this in a screen reader's way, and Goose corrected it: {_plain([item for item in first if item.kind != SEEN])}.")
	if any(item.kind == SEEN for item in first):
		# Only NVDA can say whether that is so now.
		parts.append(f"When it ran last, {next(item.plain for item in first if item.kind == SEEN)}, and Goose was asked to correct that. Run it again: VisionClaw then says whether it is still so.")
	if old:
		parts.append(f"This was there before and was left as it was: {_plain(old)}." + ("" if left else f" {fix}"))
	if not parts and looked:
		parts.append("VisionClaw read its files and found nothing in a screen reader's way; that is no proof that all of it reads well.")
	return " ".join(parts)


def shows(folder):
	"""Whether a project has a window or a page of its own, as far as its files say."""
	return any(path.lower().endswith((".html", ".htm", ".xaml")) or re.search(
		r"^\s*(?:import|from)\s+(?:wx|PyQt\d|PySide\d|tkinter|customtkinter|pygame|kivy)\b|\bjavax\.swing\b|\bSystem\.Windows\b|\bCreateWindow(?:Ex)?[AW]?\s*\(|\bandroid\.app\b", read(path), re.MULTILINE) for path in _files(folder))


# --- When it runs ---

# The Java Access Bridge is off until somebody turns it on for the whole computer (jabswitch). Given to one program as it starts, it changes no setting.
JAVA_BRIDGE = "-Djavax.accessibility.assistive_technologies=com.sun.java.accessibility.AccessBridge"


SEEN = "seen"


def seen(counted, file):
	"""What NVDA found in the program's window when it ran last (counted: what windowText was given), as a Problem of its file, or None: the words
	windowText gives the user have to lead to something, also where plain code reads nothing of it in the files."""
	if not isinstance(counted, (list, tuple)) or len(counted) != 2 or not file or not (counted[0] or not counted[1]):
		return None
	count = counted[0]
	if not counted[1]:
		return Problem(file, 0, SEEN, "when the program ran, its window told a screen reader nothing of what is in it: make it with controls that do", "its window told NVDA nothing")
	return Problem(
		file, 0, SEEN, f"when the program ran, {count} of the controls in its window had no name for a screen reader: find each control that shows no text of its own, and give it a label the way this toolkit ties one to a control",
		("1 control" if count == 1 else f"{count} controls") + " in its window had no name")


def windowText(count, nodes, name):
	"""Said when a program's window came up and NVDA's own facts of it were read. count: controls without a name; nodes: how many controls
	NVDA was told of at all."""
	fix = f" To have it corrected, say: ask Goose to make my {name} project accessible." if name else ""
	if not nodes:
		return "The window tells NVDA nothing of what is in it, so it cannot be read or worked with NVDA as it is." + fix
	if count:
		return ("1 control" if count == 1 else f"{count} controls") + " in it " + ("has" if count == 1 else "have") + " no name for NVDA." + fix
	return ""
