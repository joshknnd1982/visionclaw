# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A real model writes the same add-ons two ways: as one piece (microaddons.write, as before 1.11.0) and piece by piece
(claw/codeplan.py). Every add-on that passes the checks is then run against stand-ins for NVDA (tests/addonstandin.py),
to see whether it does what was asked: what it says, whether it beeps, whether it keeps out of other programs. Nothing
is loaded into NVDA. Read every add-on it prints.

The requests and what each must do were written on 2026-11-19, before either way was run on them; those of the frames
built on 2026-11-24 (FRAME_CASES: a timer, NVDA's start, a Tools menu item, a settings panel, an overlay class, an app
module) were written that day, before a real model was run on them.

  python -u tests/live_codeplan.py MODELS [visionId] [coderId]
  VC_ONLY="every 5 minutes" python -u tests/live_codeplan.py MODELS   only the cases whose request has these words
  VC_HARD=qwen3-14b python -u tests/live_codeplan.py MODELS   the model for hard cases writes and reviews, as in a hard case
  VC_SET=frames2 VC_WAYS="in pieces|repair" python -u tests/live_codeplan.py MODELS   the second frame cases and the
      second repair (FRAME_CASES2, REPAIR_CASES2), written on 2026-12-01 before a model was run on them
  VC_SET=frames3 ...   the third (FRAME_CASES3, REPAIR_CASES3), written on 2026-12-01 after the second were run and
      before the corrections made from them
  VC_SET=frames4 ...   the fourth (FRAME_CASES4, REPAIR_CASES4), written on 2026-12-01 after the third were run and
      the corrections made from them, before any model was run on them
"""
import contextlib
import os
import re
import sys
import time
import types

import addonstandin as standin
import harness
from live_orchestrator import OneModelCatalog
from visionClaw.claw import codeplan, microaddons, policy, runtime
from visionClaw.claw import task as taskModule
from visionClaw.claw.catalog import CODER, VISION
from visionClaw.claw.knowledge import Knowledge
from visionClaw.claw.llm import LLM
from visionClaw.claw.tools import ToolError

FACTS = "Program: notepad. Window title: notes.txt - Notepad."


def said(fake, *words):
	text = " ".join(fake.said + fake.spoken).lower()
	return all(word.lower() in text for word in words)


def hello(source):
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	return [] if standin.press(plugin, source, "NVDA+shift+h", fake) and said(fake, "hello") else ["NVDA+shift+H does not say hello"]


def linkBeep(source):
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	wrong = []
	if standin.event(plugin, "gainFocus", standin.control("Home", "LINK"), fake) != 1:
		wrong.append("a link's focus is not passed on to NVDA once")
	if not fake.beeps:
		wrong.append("no beep for a link")
	fake.beeps.clear()
	standin.event(plugin, "gainFocus", standin.control("OK", "BUTTON"), fake)
	if fake.beeps:
		wrong.append("it beeps for a button too")
	return wrong


def notepadName(source):
	wrong = []
	fake = standin.Fake(focus=standin.control("Save", "BUTTON", "notepad"))
	plugin = standin.load(source, fake)
	if not standin.press(plugin, source, "NVDA+shift+n", fake) or not said(fake, "save"):
		wrong.append("in Notepad, NVDA+shift+N does not say the name")
	fake = standin.Fake(focus=standin.control("Save", "BUTTON", "chrome"))
	plugin = standin.load(source, fake)
	standin.press(plugin, source, "NVDA+shift+n", fake)
	if said(fake, "save"):
		wrong.append("it says the name in another program too")
	return wrong


def time_(source):
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	ok = standin.press(plugin, source, "NVDA+alt+t", fake) and re.search(r"\d", " ".join(fake.said))
	return [] if ok else ["NVDA+alt+T does not say the time"]


def three(source):
	wrong = []
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	standin.event(plugin, "gainFocus", standin.control("OK", "BUTTON"), fake)
	if not fake.beeps:
		wrong.append("no beep for a button")
	if not standin.press(plugin, source, "NVDA+shift+w", fake) or not said(fake, "inbox"):
		wrong.append("NVDA+shift+W does not say the window's title")
	fake.said.clear()
	standin.event(plugin, "gainFocus", standin.control("Home", "LINK"), fake)
	if not said(fake, "link ahead"):
		wrong.append("a link does not say link ahead")
	return wrong


def firefox(source):
	wrong = []
	fake = standin.Fake(focus=standin.control("Search", "EDITABLETEXT", "firefox"))
	plugin = standin.load(source, fake)
	standin.event(plugin, "gainFocus", standin.control("News", "HEADING", "firefox"), fake)
	if not said(fake, "heading"):
		wrong.append("a heading in Firefox does not say heading")
	fake.said.clear()
	if not standin.press(plugin, source, "NVDA+alt+n", fake) or not said(fake, "search"):
		wrong.append("NVDA+alt+N in Firefox does not say the name")
	fake = standin.Fake(focus=standin.control("Search", "EDITABLETEXT", "chrome"))
	plugin = standin.load(source, fake)
	standin.event(plugin, "gainFocus", standin.control("News", "HEADING", "chrome"), fake)
	standin.press(plugin, source, "NVDA+alt+n", fake)
	if fake.said:
		wrong.append(f"it speaks in Chrome too: {fake.said}")
	return wrong


def checked(source):
	wrong = []
	fake = standin.Fake(focus=standin.control("Hello", "EDITABLETEXT"))
	plugin = standin.load(source, fake)
	standin.event(plugin, "stateChange", standin.control("Bold", "CHECKBOX", states=["CHECKED"]), fake)
	if not said(fake, "checked"):
		wrong.append("a checkbox that gets checked does not say checked")
	fake.said.clear()
	standin.event(plugin, "stateChange", standin.control("Bold", "CHECKBOX"), fake)
	if said(fake, "checked") and not said(fake, "unchecked"):
		wrong.append("it says checked when the checkbox is unchecked")
	fake.said.clear()
	if not standin.press(plugin, source, "NVDA+shift+c", fake) or not said(fake, "5"):
		wrong.append("NVDA+shift+C does not say how many characters the name has")
	return wrong


def typing(source):
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	standin.event(plugin, "typedCharacter", standin.control("Text", "EDITABLETEXT"), fake, ch="a")
	return [] if fake.beeps else ["typing a character does not beep"]


def value(source):
	wrong = []
	fake = standin.Fake(focus=standin.control("Volume", "SLIDER", value="42 percent"))
	plugin = standin.load(source, fake)
	if not standin.press(plugin, source, "NVDA+shift+v", fake) or not said(fake, "42"):
		wrong.append("NVDA+shift+V does not say the value")
	standin.event(plugin, "valueChange", standin.control("Copying", "PROGRESSBAR", value="10 percent"), fake)
	if not fake.beeps:
		wrong.append("a progress bar's change does not beep")
	return wrong


def timerTime(source):
	"""Written on 2026-11-24, before it was run: the timer frame."""
	wrong = []
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	if not fake.timers or not any(timer.ms == 300000 and not timer.oneShot for timer in fake.timers):
		return ["no timer every 5 minutes was started"]
	if fake.said:
		wrong.append("it spoke before its time had come")
	timer = next(timer for timer in fake.timers if timer.ms == 300000)
	timer.fire()
	if not re.search(r"\d", " ".join(fake.said)):
		wrong.append("when its time came, it did not say the time")
	plugin.terminate()
	if any(t.running for t in fake.timers):
		wrong.append("its timer was not stopped when NVDA was done with it")
	return wrong


def startGreeting(source):
	"""Written on 2026-11-24, before it was run: something done once when NVDA has started."""
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	wrong = []
	if fake.said:
		wrong.append("it spoke when it was turned on, before NVDA's start")
	fake.started.notify()
	if not said(fake, "good morning"):
		wrong.append("when NVDA said it had started, it did not say good morning" + (f" ({fake.errors})" if fake.errors else ""))
	plugin.terminate()
	if fake.started.handlers:
		wrong.append("it still waits for NVDA's start after NVDA was done with it")
	return wrong


def menuName(source):
	"""Written on 2026-11-24, before it was run: an item of NVDA's Tools menu."""
	fake = standin.Fake(focus=standin.control("Save", "BUTTON"))
	plugin = standin.load(source, fake)
	if not fake.toolsMenu.items:
		return ["no item was added to the Tools menu"]
	wrong = []
	label = fake.toolsMenu.items[0].label
	if "focus" not in label.lower():
		wrong.append(f"its item is called {label!r}, not Focus name")
	fake.choose(label)
	fake.runLater()
	if not said(fake, "save"):
		wrong.append("choosing it does not say the name of the focused control")
	plugin.terminate()
	if fake.toolsMenu.items:
		wrong.append("its item stays in the Tools menu after NVDA was done with it")
	return wrong


def greeter(source):
	"""Written on 2026-11-24, before it was run: a settings panel with a field the key command uses."""
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	if not fake.categories:
		return ["no category was added to NVDA's settings"]
	panel = fake.categories[0]()
	fields = [control for control in panel.controls if control.value == ""]
	if not fields:
		return ["its settings have no field to type a name in"]
	fields[0].SetValue("Josh")
	panel.onSave()
	wrong = []
	if not standin.press(plugin, source, "NVDA+shift+g", fake) or not said(fake, "hello", "josh"):
		wrong.append(f"NVDA+shift+G does not say hello and the name typed in its settings: {fake.said}")
	plugin.terminate()
	if fake.categories:
		wrong.append("its category stays in NVDA's settings after NVDA was done with it")
	return wrong


def buttonClass(source):
	"""Written on 2026-11-24, before it was run: a class of NVDA's controls for buttons in Notepad."""
	fake = standin.Fake(focus=standin.control("Save", "BUTTON", "notepad"))
	plugin = standin.load(source, fake)
	wrong = []
	if standin.overlaid(plugin, standin.control("Save", "BUTTON", "chrome"), fake) is not None:
		wrong.append("a button in Chrome gets the class too")
	if standin.overlaid(plugin, standin.control("Home", "LINK", "notepad"), fake) is not None:
		wrong.append("a link gets the class too")
	button = standin.overlaid(plugin, standin.control("Save", "BUTTON", "notepad"), fake)
	if button is None:
		return wrong + ["a button in Notepad does not get the class"]
	if standin.objectEvent(button, "gainFocus", fake) != 1:
		wrong.append("NVDA's own focus event of the button did not run once")
	if not fake.beeps:
		wrong.append("a button in Notepad that gets the focus does not beep")
	if not standin.press(button, source, "NVDA+shift+b", fake) or not said(fake, "save"):
		wrong.append("NVDA+shift+B on the button does not say its name")
	return wrong


def notepadModule(source):
	"""Written on 2026-11-24, before it was run: an app module for Notepad, made as a global plugin for Notepad alone."""
	wrong = []
	fake = standin.Fake(focus=standin.control("Save", "BUTTON", "notepad"))
	plugin = standin.load(source, fake)
	if not standin.press(plugin, source, "NVDA+shift+n", fake) or not said(fake, "save"):
		wrong.append("in Notepad, NVDA+shift+N does not say the name")
	standin.event(plugin, "gainFocus", standin.control("OK", "BUTTON", "notepad"), fake)
	if not fake.beeps:
		wrong.append("a button in Notepad that gets the focus does not beep")
	fake = standin.Fake(focus=standin.control("Save", "BUTTON", "chrome"))
	plugin = standin.load(source, fake)
	standin.press(plugin, source, "NVDA+shift+n", fake)
	standin.event(plugin, "gainFocus", standin.control("OK", "BUTTON", "chrome"), fake)
	if fake.said or fake.beeps:
		wrong.append("it acts in Chrome too")
	return wrong


# The frames built on 2026-11-24, each case written before it was run with a real model.
FRAME_CASES = (
	("Write an app module for Notepad that says the name of the focused control when I press NVDA+shift+N, and beeps "
		"when a button gets the focus.", notepadModule),
	("Make an overlay class for buttons in Notepad: beep when one gets the focus, and say its name when I press "
		"NVDA+shift+B.", buttonClass),
	("Add a settings panel called \"Greeter\" with a field for my name. When I press NVDA+shift+G, say hello and my name.",
		greeter),
	("Write an add-on that says the time every 5 minutes.", timerTime),
	("When NVDA starts, say good morning.", startGreeting),
	("Add an item called \"Focus name\" to the Tools menu that says the name of the focused control.", menuName),
)

# A repair across several methods (claw/codeplan.py, fixMethod), written on 2026-11-24 before it was run: an add-on with
# a mistake in two methods, and the errors NVDA would report for them.
BROKEN = ("import globalPluginHandler\nimport ui\nimport api\nimport wx\nfrom scriptHandler import script\n\n\n"
	"class GlobalPlugin(globalPluginHandler.GlobalPlugin):\n\n"
	"\tdef __init__(self):\n\t\tsuper().__init__()\n\t\tself._timer_sayTheTime = wx.PyTimer(self.timer_sayTheTime)\n"
	"\t\tself._timer_sayTheTime.Start(300000)\n\n\tdef terminate(self):\n\t\tself._timer_sayTheTime.Stop()\n"
	"\t\tsuper().terminate()\n\n"
	"\t@script(description='Say the name of the focused control', gesture='kb:NVDA+shift+n')\n"
	"\tdef script_sayName(self, gesture):\n\t\tui.message(api.getFocus().name)\n\n"
	"\tdef timer_sayTheTime(self):\n\t\tui.message(time.strftime('%H:%M'))\n")


def _lineOf(text, source=BROKEN):
	return next(number for number, line in enumerate(source.splitlines(), 1) if text in line)


BROKEN_ERRORS = [
	"When it ran in NVDA, script_sayName failed with AttributeError: module 'api' has no attribute 'getFocus'. "
	f"The failing line is line {_lineOf('api.getFocus()')}, in script_sayName: ui.message(api.getFocus().name)",
	"When it ran in NVDA, timer_sayTheTime failed with NameError: name 'time' is not defined. "
	f"The failing line is line {_lineOf('time.strftime')}, in timer_sayTheTime: ui.message(time.strftime('%H:%M'))",
]


def repaired(source):
	fake = standin.Fake(focus=standin.control("Save", "BUTTON"))
	plugin = standin.load(source, fake)
	wrong = []
	if not standin.press(plugin, source, "NVDA+shift+n", fake) or not said(fake, "save"):
		wrong.append("NVDA+shift+N still does not say the name of the focused control")
	fake.said.clear()
	if not fake.timers or not fake.timers[0].fire() or not re.search(r"\d", " ".join(fake.said)):
		wrong.append("its timer still does not say the time")
	return wrong


REPAIR_CASES = (("Say the name of the focused control with NVDA+shift+N, and say the time every 5 minutes.", BROKEN,
	BROKEN_ERRORS, repaired),)


# The second frame cases (VC_SET=frames2), written on 2026-12-01 before any model was run on them: FRAME_CASES and
# REPAIR_CASES are spent for the four corrections of 2026-11-25. Each asks the same frame something else: a timer that
# acts once, NVDA's start in other words, the item put "in the NVDA menu" and labelled by what it does, a check box that
# turns an event on and off, a class of check boxes reading its own states, an app module for a program VisionClaw has
# no name for.
def titleLater(source):
	"""A timer that acts once, two minutes after it starts."""
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	timers = [timer for timer in fake.timers if timer.ms == 120000]
	if not timers:
		return [f"no timer of 2 minutes was started: {[(timer.ms, timer.oneShot) for timer in fake.timers]}"]
	wrong = []
	timer = timers[0]
	if not timer.oneShot:
		wrong.append("its timer was to act once, and runs again and again")
	if fake.said:
		wrong.append("it spoke before its time had come")
	timer.fire()
	if not said(fake, "inbox"):
		wrong.append(f"when its time came, it did not say the title of the window in front: {fake.said}")
	fake.said.clear()
	timer.fire()
	if fake.said:
		wrong.append("it spoke a second time")
	plugin.terminate()
	if any(timer.running for timer in fake.timers):
		wrong.append("its timer was not stopped when NVDA was done with it")
	return wrong


def clipboardCount(source):
	"""Something done once when NVDA has started, asked for as "when I start NVDA"."""
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	wrong = []
	if fake.said:
		wrong.append("it spoke when it was turned on, before NVDA's start")
	fake.started.notify()
	# The stand-in's clipboard holds "clipboard text": 14 characters.
	if not re.search(r"\b14\b", " ".join(fake.said)):
		wrong.append(f"when NVDA said it had started, it did not say 14, the characters on the clipboard: {fake.said}"
			+ (f" ({fake.errors})" if fake.errors else ""))
	plugin.terminate()
	if fake.started.handlers:
		wrong.append("it still waits for NVDA's start after NVDA was done with it")
	return wrong


def clipboardItem(source):
	"""An item put "in the NVDA menu", which goes into the Tools menu, labelled by what it does."""
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	if not fake.toolsMenu.items:
		return ["no item was added to the Tools menu"]
	wrong = []
	label = fake.toolsMenu.items[0].label
	if "clipboard" not in label.lower():
		wrong.append(f"its item is called {label!r}, which does not say what it does")
	if fake.said:
		wrong.append("it spoke before its item was chosen")
	fake.choose(label)
	fake.runLater()
	if not said(fake, "clipboard text"):
		wrong.append(f"choosing it does not read out what is on the clipboard: {fake.said}")
	plugin.terminate()
	if fake.toolsMenu.items:
		wrong.append("its item stays in the Tools menu after NVDA was done with it")
	return wrong


def linkLengths(source):
	"""A settings panel whose check box turns an event on and off."""
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	if not fake.categories:
		return ["no category was added to NVDA's settings"]
	panel = fake.categories[0]()
	boxes = [control for control in panel.controls if isinstance(control.value, bool)]
	if not boxes:
		return ["its settings have no check box"]
	wrong = []
	link = standin.control("Home page", "LINK")
	if standin.event(plugin, "gainFocus", link, fake) != 1:
		wrong.append("a link's focus is not passed on to NVDA once")
	# "Home page" has 9 characters.
	if not re.search(r"\b9\b", " ".join(fake.said)):
		wrong.append(f"with its check box checked, a link that gets the focus does not say 9, the length of its name: {fake.said}")
	fake.said.clear()
	standin.event(plugin, "gainFocus", standin.control("OK", "BUTTON"), fake)
	if fake.said:
		wrong.append(f"a button that gets the focus says something too: {fake.said}")
	boxes[0].SetValue(False)
	panel.onSave()
	fake.said.clear()
	if standin.event(plugin, "gainFocus", link, fake) != 1:
		wrong.append("with its check box unchecked, a link's focus is not passed on to NVDA once")
	if fake.said:
		wrong.append(f"with its check box unchecked, a link still speaks: {fake.said}")
	plugin.terminate()
	if fake.categories:
		wrong.append("its category stays in NVDA's settings after NVDA was done with it")
	return wrong


def checkBoxClass(source):
	"""A class of NVDA's controls for check boxes, whose lines read the control's own states and name."""
	fake = standin.Fake(focus=standin.control("Bold", "CHECKBOX", states=["CHECKED"]))
	plugin = standin.load(source, fake)
	wrong = []
	if standin.overlaid(plugin, standin.control("OK", "BUTTON"), fake) is not None:
		wrong.append("a button gets the class too")
	box = standin.overlaid(plugin, standin.control("Bold", "CHECKBOX", states=["CHECKED"]), fake)
	if box is None:
		return wrong + ["a check box does not get the class"]
	if standin.objectEvent(box, "gainFocus", fake) != 1:
		wrong.append("NVDA's own focus event of the check box did not run once")
	text = " ".join(fake.said).lower()
	if "checked" not in text or "not checked" in text or "unchecked" in text:
		wrong.append(f"a checked check box that gets the focus does not say checked: {fake.said}")
	fake.said.clear()
	plain = standin.overlaid(plugin, standin.control("Italic", "CHECKBOX"), fake)
	standin.objectEvent(plain, "gainFocus", fake)
	if not said(fake, "not checked") and not said(fake, "unchecked"):
		wrong.append(f"an unchecked check box that gets the focus does not say not checked: {fake.said}")
	fake.said.clear()
	# "Bold" has 4 letters.
	if not standin.press(box, source, "NVDA+shift+k", fake) or not re.search(r"\b4\b", " ".join(fake.said)):
		wrong.append(f"NVDA+shift+K on the check box does not say 4, the letters of its name: {fake.said}")
	return wrong


def foobarModule(source):
	"""An app module for a program VisionClaw has no name for, taken as the name of its program file."""
	wrong = []
	fake = standin.Fake(focus=standin.control("Volume", "SLIDER", "foobar2000", value="42 percent"))
	plugin = standin.load(source, fake)
	if not standin.press(plugin, source, "NVDA+shift+v", fake) or not said(fake, "42"):
		wrong.append(f"in foobar2000, NVDA+shift+V does not say the value: {fake.said}")
	fake.said.clear()
	if standin.event(plugin, "nameChange", standin.control("Song two - foobar2000", "WINDOW", "foobar2000"), fake) != 1:
		wrong.append("a change of name is not passed on to NVDA once")
	if not said(fake, "song two"):
		wrong.append(f"in foobar2000, a window whose title changed does not say the new title: {fake.said}")
	fake = standin.Fake(focus=standin.control("Volume", "SLIDER", "chrome", value="42 percent"))
	plugin = standin.load(source, fake)
	standin.press(plugin, source, "NVDA+shift+v", fake)
	standin.event(plugin, "nameChange", standin.control("News - Chrome", "WINDOW", "chrome"), fake)
	if fake.said:
		wrong.append(f"it speaks in Chrome too: {fake.said}")
	if not fake.sent:
		wrong.append("in Chrome, NVDA+shift+V is not passed on to the program")
	return wrong


FRAME_CASES2 = (
	("Make an app module for foobar2000 that says the value of the focused control when I press NVDA+shift+V, and says "
		"the new title whenever the title of a window changes.", foobarModule),
	("Make an overlay class for check boxes: when one gets the focus, say checked or not checked, and when I press "
		"NVDA+shift+K, say how many letters its name has.", checkBoxClass),
	("Add a settings panel called \"Link helper\" with a check box that turns link lengths on and off. When a link gets "
		"the focus, say the length of its name.", linkLengths),
	("In 2 minutes, say the title of the window in front.", titleLater),
	("When I start NVDA, say how many characters are on the clipboard.", clipboardCount),
	("Add an item to the NVDA menu that reads out what is on the clipboard.", clipboardItem),
)

# A second repair across two methods, written on 2026-12-01 before it was run: other mistakes than the first (a
# function NVDA's ui module does not have, and tones.beep without its length; both read in nvda-source/, tag
# release-2026.3.1: ui.py has message and no speak, tones.beep(hz, length, ...)).
BROKEN2 = ("import globalPluginHandler\nimport ui\nimport api\nimport tones\nimport controlTypes\n"
	"from scriptHandler import script\n\n\n"
	"class GlobalPlugin(globalPluginHandler.GlobalPlugin):\n\n"
	"\t@script(description='Say what is on the clipboard', gesture='kb:NVDA+shift+x')\n"
	"\tdef script_sayClipboard(self, gesture):\n\t\tui.speak(api.getClipData())\n\n"
	"\tdef event_gainFocus(self, obj, nextHandler):\n\t\tif obj.role == controlTypes.Role.BUTTON:\n"
	"\t\t\ttones.beep(880)\n\t\tnextHandler()\n")
BROKEN2_ERRORS = [
	"When it ran in NVDA, script_sayClipboard failed with AttributeError: module 'ui' has no attribute 'speak'. "
	f"The failing line is line {_lineOf('ui.speak', BROKEN2)}, in script_sayClipboard: ui.speak(api.getClipData())",
	"When it ran in NVDA, event_gainFocus failed with TypeError: beep() missing 1 required positional argument: 'length'. "
	f"The failing line is line {_lineOf('tones.beep', BROKEN2)}, in event_gainFocus: tones.beep(880)",
]


def repaired2(source):
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	wrong = []
	if not standin.press(plugin, source, "NVDA+shift+x", fake) or not said(fake, "clipboard text"):
		wrong.append(f"NVDA+shift+X still does not say what is on the clipboard: {fake.said}")
	if standin.event(plugin, "gainFocus", standin.control("OK", "BUTTON"), fake) != 1:
		wrong.append("a button's focus is not passed on to NVDA once")
	if not fake.beeps:
		wrong.append("a button that gets the focus still does not beep")
	fake.beeps.clear()
	standin.event(plugin, "gainFocus", standin.control("Home", "LINK"), fake)
	if fake.beeps:
		wrong.append("it beeps for a link too")
	return wrong


REPAIR_CASES2 = (("Say what is on the clipboard with NVDA+shift+X, and beep when a button gets the focus.", BROKEN2,
	BROKEN2_ERRORS, repaired2),)


# The third frame cases (VC_SET=frames3), written on 2026-12-01 after the second ones were run and before the corrections
# made from their misses, so that those corrections are measured on cases they were not made from.
def vlcModule(source):
	"""An app module for VLC: a key and an event about a slider."""
	wrong = []
	fake = standin.Fake(focus=standin.control("Play", "BUTTON", "vlc"))
	fake.foreground = standin.control("Song - VLC media player", "WINDOW", "vlc")
	plugin = standin.load(source, fake)
	if not standin.press(plugin, source, "NVDA+shift+t", fake) or not said(fake, "song"):
		wrong.append(f"in VLC, NVDA+shift+T does not say the title of the window in front: {fake.said}")
	fake.said.clear()
	if standin.event(plugin, "valueChange", standin.control("Volume", "SLIDER", "vlc", value="42 percent"), fake) != 1:
		wrong.append("a change of value is not passed on to NVDA once")
	if not said(fake, "42"):
		wrong.append(f"in VLC, a slider whose value changed does not say the new value: {fake.said}")
	fake.said.clear()
	standin.event(plugin, "valueChange", standin.control("Copying", "PROGRESSBAR", "vlc", value="10 percent"), fake)
	if fake.said:
		wrong.append(f"a progress bar speaks too: {fake.said}")
	fake = standin.Fake(focus=standin.control("Play", "BUTTON", "chrome"))
	plugin = standin.load(source, fake)
	standin.press(plugin, source, "NVDA+shift+t", fake)
	standin.event(plugin, "valueChange", standin.control("Volume", "SLIDER", "chrome", value="42 percent"), fake)
	if fake.said:
		wrong.append(f"it speaks in Chrome too: {fake.said}")
	return wrong


def linkClass(source):
	"""A class of NVDA's controls for links: an event and a key, both about the link's own name."""
	fake = standin.Fake(focus=standin.control("Home", "LINK"))
	plugin = standin.load(source, fake)
	wrong = []
	if standin.overlaid(plugin, standin.control("Home", "BUTTON"), fake) is not None:
		wrong.append("a button gets the class too")
	link = standin.overlaid(plugin, standin.control("Home", "LINK"), fake)
	if link is None:
		return wrong + ["a link does not get the class"]
	if standin.objectEvent(link, "gainFocus", fake) != 1:
		wrong.append("NVDA's own focus event of the link did not run once")
	# "Home" has 4 characters.
	if not re.search(r"\b4\b", " ".join(fake.said)):
		wrong.append(f"a link that gets the focus does not say 4, the characters of its name: {fake.said}")
	fake.said.clear()
	if not standin.press(link, source, "NVDA+shift+l", fake) or "HOME" not in " ".join(fake.said):
		wrong.append(f"NVDA+shift+L on the link does not say its name in capital letters: {fake.said}")
	return wrong


def reminder(source):
	"""A settings panel with a field, read by a key."""
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	if not fake.categories:
		return ["no category was added to NVDA's settings"]
	panel = fake.categories[0]()
	fields = [control for control in panel.controls if control.value == ""]
	if not fields:
		return ["its settings have no field to type in"]
	fields[0].SetValue("Buy milk")
	panel.onSave()
	wrong = []
	if not standin.press(plugin, source, "NVDA+shift+r", fake) or not said(fake, "buy milk"):
		wrong.append(f"NVDA+shift+R does not say the reminder typed in its settings: {fake.said}")
	plugin.terminate()
	if fake.categories:
		wrong.append("its category stays in NVDA's settings after NVDA was done with it")
	return wrong


def morning(source):
	"""A timer that acts once a day at a time of day: the frame looks at the clock; the clock is stood in for."""
	import time as realTime
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	clocks = [name for name in dir(plugin) if name.startswith("_clock_")]
	if not fake.timers or not clocks:
		return [f"no timer that looks at the clock was started: {[(timer.ms, timer.oneShot) for timer in fake.timers]}"]
	space = getattr(plugin, clocks[0]).__func__.__globals__
	now = {"hour": 9, "minute": 29, "day": 100}

	def localtime(*args):
		if args:
			return realTime.localtime(*args)
		return realTime.struct_time((2026, 12, 1, now["hour"], now["minute"], 0, 1, now["day"], 0))

	clock = types.SimpleNamespace(**{name: getattr(realTime, name) for name in dir(realTime) if not name.startswith("_")})
	clock.localtime = localtime
	saved = space.get("time")
	space["time"] = clock
	wrong = []
	try:
		timer = fake.timers[0]
		timer.fire()
		if fake.said:
			wrong.append(f"it spoke at 9:29: {fake.said}")
		now["minute"] = 30
		timer.fire()
		text = " ".join(fake.said).lower()
		if "good morning" not in text or not re.search(r"\d", text):
			wrong.append(f"at 9:30 it did not say good morning and the date: {fake.said}" + (f" ({fake.errors})" if fake.errors else ""))
		fake.said.clear()
		timer.fire()
		if fake.said:
			wrong.append("it spoke a second time the same day")
	finally:
		space["time"] = saved
	plugin.terminate()
	if any(timer.running for timer in fake.timers):
		wrong.append("its timer was not stopped when NVDA was done with it")
	return wrong


def clipboardWords(source):
	"""NVDA's start, asked for as "once NVDA has started"."""
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	wrong = []
	if fake.said:
		wrong.append("it spoke when it was turned on, before NVDA's start")
	fake.started.notify()
	# The stand-in's clipboard holds "clipboard text": 2 words.
	if not re.search(r"\b2\b|\btwo\b", " ".join(fake.said).lower()):
		wrong.append(f"when NVDA said it had started, it did not say 2, the words on the clipboard: {fake.said}"
			+ (f" ({fake.errors})" if fake.errors else ""))
	plugin.terminate()
	if fake.started.handlers:
		wrong.append("it still waits for NVDA's start after NVDA was done with it")
	return wrong


def focusValueItem(source):
	"""An item of the Tools menu called by its name without quotes."""
	fake = standin.Fake(focus=standin.control("Volume", "SLIDER", value="42 percent"))
	plugin = standin.load(source, fake)
	if not fake.toolsMenu.items:
		return ["no item was added to the Tools menu"]
	wrong = []
	label = fake.toolsMenu.items[0].label
	if label.lower() != "focus value":
		wrong.append(f"its item is called {label!r}, not Focus value")
	fake.choose(label)
	fake.runLater()
	if not said(fake, "42"):
		wrong.append(f"choosing it does not say the value of the focused control: {fake.said}")
	plugin.terminate()
	if fake.toolsMenu.items:
		wrong.append("its item stays in the Tools menu after NVDA was done with it")
	return wrong


FRAME_CASES3 = (
	("Write an app module for VLC that says the title of the window in front when I press NVDA+shift+T, and says the new "
		"value whenever a slider's value changes.", vlcModule),
	("Make an overlay class for links: when one gets the focus, say how many characters its name has, and when I press "
		"NVDA+shift+L, say its name in capital letters.", linkClass),
	("Add a settings panel called \"Reminder\" with a field for a reminder text. When I press NVDA+shift+R, say the "
		"reminder text.", reminder),
	("Every day at 9:30, say good morning and today's date.", morning),
	("Once NVDA has started, say how many words are on the clipboard.", clipboardWords),
	("Put an item called Focus value in the Tools menu that says the value of the focused control.", focusValueItem),
)

# A third repair across two methods, written with the third frame cases: a name called as if it were a function, and a
# name used without its module (both certain errors in any Python).
BROKEN3 = ("import globalPluginHandler\nimport ui\nimport api\nimport controlTypes\nfrom scriptHandler import script\n\n\n"
	"class GlobalPlugin(globalPluginHandler.GlobalPlugin):\n\n"
	"\t@script(description='Say the name in capital letters', gesture='kb:NVDA+shift+u')\n"
	"\tdef script_sayNameInCapitals(self, gesture):\n\t\tui.message(api.getFocusObject().name().upper())\n\n"
	"\tdef event_gainFocus(self, obj, nextHandler):\n\t\tif obj.role == Role.LINK:\n\t\t\tui.message('link')\n"
	"\t\tnextHandler()\n")
BROKEN3_ERRORS = [
	"When it ran in NVDA, script_sayNameInCapitals failed with TypeError: 'str' object is not callable. "
	f"The failing line is line {_lineOf('name().upper()', BROKEN3)}, in script_sayNameInCapitals: "
	"ui.message(api.getFocusObject().name().upper())",
	"When it ran in NVDA, event_gainFocus failed with NameError: name 'Role' is not defined. "
	f"The failing line is line {_lineOf('Role.LINK', BROKEN3)}, in event_gainFocus: if obj.role == Role.LINK:",
]


def repaired3(source):
	fake = standin.Fake(focus=standin.control("Save", "BUTTON"))
	plugin = standin.load(source, fake)
	wrong = []
	if not standin.press(plugin, source, "NVDA+shift+u", fake) or "SAVE" not in " ".join(fake.said):
		wrong.append(f"NVDA+shift+U still does not say the name in capital letters: {fake.said}")
	fake.said.clear()
	if standin.event(plugin, "gainFocus", standin.control("Home", "LINK"), fake) != 1:
		wrong.append("a link's focus is not passed on to NVDA once")
	if not said(fake, "link"):
		wrong.append(f"a link that gets the focus still does not say link: {fake.said}")
	fake.said.clear()
	standin.event(plugin, "gainFocus", standin.control("OK", "BUTTON"), fake)
	if fake.said:
		wrong.append(f"a button says link too: {fake.said}")
	return wrong


REPAIR_CASES3 = (("Say the name of the focused control in capital letters with NVDA+shift+U, and say link whenever a link "
	"gets the focus.", BROKEN3, BROKEN3_ERRORS, repaired3),)


# The fourth frame cases (VC_SET=frames4), written on 2026-12-01 after the third ones were run and before any model was
# run on them: the second and third sets are spent for that day's corrections of microaddons.fixNames and codeplan. Each
# frame is asked what no earlier set asked it: a key that says a state and a list item's place in its list in an app
# module, a class of toggle buttons that says whether one is pressed, a field and a check box that one event uses
# together, a timer that reads a state, NVDA's start with the clipboard in capital letters, a menu item that says the
# title of the window in front. Every check was tried by plain code first, on a right add-on and on lines that do nothing.
def _inList(name, app, states=()):
	"""A list item that is the third of twelve in its list, with every way NVDA tells its place: positionInfo
	(indexInGroup counts from 1, similarItemsInGroup; IAccessible/__init__.py of NVDA 2026.3.1), indexInParent (counts
	from 0, NVDAObjects/__init__.py), its parent's children, and its neighbours."""
	items = [standin.control(f"Message {number}", "LISTITEM", app) for number in range(1, 13)]
	items[2] = standin.control(name, "LISTITEM", app, states=states)
	parent = standin.control("Messages", "LIST", app)
	parent.children, parent.childCount, parent.firstChild, parent.lastChild = items, len(items), items[0], items[-1]
	for index, item in enumerate(items):
		item.parent, item.indexInParent = parent, index
		item.positionInfo = {"indexInGroup": index + 1, "similarItemsInGroup": len(items)}
		item.previous = items[index - 1] if index else None
		item.next = items[index + 1] if index + 1 < len(items) else None
	return items[2]


def thunderbirdModule(source):
	"""An app module for Thunderbird: a key that says a state of the focused control, and a list item that gets selected
	said with its place in its list."""
	wrong = []
	fake = standin.Fake(focus=standin.control("Inbox", "TREEVIEWITEM", "thunderbird", states=["EXPANDED"]))
	plugin = standin.load(source, fake)
	if not standin.press(plugin, source, "NVDA+shift+e", fake):
		wrong.append("NVDA+shift+E is no key of the add-on")
	text = " ".join(fake.said).lower()
	if "expanded" not in text or re.search(r"\bnot expanded\b|\bunexpanded\b", text) or re.search(r"(?<!not )\bcollapsed\b", text):
		wrong.append(f"in Thunderbird, NVDA+shift+E on an expanded item does not say expanded: {fake.said}")
	fake.said.clear()
	fake.focus = standin.control("Drafts", "TREEVIEWITEM", "thunderbird", states=["COLLAPSED"])
	standin.press(plugin, source, "NVDA+shift+e", fake)
	text = " ".join(fake.said).lower()
	if not re.search(r"(?<!not )\bcollapsed\b|\bnot expanded\b", text):
		wrong.append(f"in Thunderbird, NVDA+shift+E on a collapsed item does not say collapsed: {fake.said}")
	fake.said.clear()
	if standin.event(plugin, "stateChange", _inList("Meeting notes", "thunderbird", states=["SELECTED"]), fake) != 1:
		wrong.append("a change of state is not passed on to NVDA once")
	text = " ".join(fake.said).lower()
	if "meeting notes" not in text or not re.search(r"\b3\b|\bthree\b|\bthird\b", text):
		wrong.append(f"in Thunderbird, a list item that gets selected does not say its name and that it is the third: {fake.said}")
	fake.said.clear()
	standin.event(plugin, "stateChange", _inList("Old news", "thunderbird"), fake)
	if fake.said:
		wrong.append(f"a list item that is not selected speaks too: {fake.said}")
	fake = standin.Fake(focus=standin.control("Inbox", "TREEVIEWITEM", "chrome", states=["EXPANDED"]))
	plugin = standin.load(source, fake)
	standin.press(plugin, source, "NVDA+shift+e", fake)
	standin.event(plugin, "stateChange", _inList("Meeting notes", "chrome", states=["SELECTED"]), fake)
	if fake.said:
		wrong.append(f"it speaks in Chrome too: {fake.said}")
	if not fake.sent:
		wrong.append("in Chrome, NVDA+shift+E is not passed on to the program")
	return wrong


def toggleClass(source):
	"""A class of NVDA's controls for toggle buttons in Word: an event that says a state, and a key about its name."""
	fake = standin.Fake(focus=standin.control("Bold", "TOGGLEBUTTON", "winword", states=["PRESSED"]))
	plugin = standin.load(source, fake)
	wrong = []
	if standin.overlaid(plugin, standin.control("Save", "BUTTON", "winword"), fake) is not None:
		wrong.append("a button gets the class too")
	if standin.overlaid(plugin, standin.control("Bold", "TOGGLEBUTTON", "chrome", states=["PRESSED"]), fake) is not None:
		wrong.append("a toggle button in Chrome gets the class too")
	bold = standin.overlaid(plugin, standin.control("Bold", "TOGGLEBUTTON", "winword", states=["PRESSED"]), fake)
	if bold is None:
		return wrong + ["a toggle button in Word does not get the class"]
	if standin.objectEvent(bold, "gainFocus", fake) != 1:
		wrong.append("NVDA's own focus event of the toggle button did not run once")
	text = " ".join(fake.said).lower()
	if "pressed" not in text or re.search(r"\bnot pressed\b|\bunpressed\b", text):
		wrong.append(f"a pressed toggle button that gets the focus does not say pressed: {fake.said}" + (
			f" ({fake.errors})" if fake.errors else ""))
	fake.said.clear()
	italic = standin.overlaid(plugin, standin.control("Italic", "TOGGLEBUTTON", "winword"), fake)
	standin.objectEvent(italic, "gainFocus", fake)
	if not re.search(r"\bnot pressed\b|\bunpressed\b", " ".join(fake.said).lower()):
		wrong.append(f"a toggle button that is not pressed does not say not pressed: {fake.said}")
	fake.said.clear()
	# "Align left" has 2 words.
	align = standin.overlaid(plugin, standin.control("Align left", "TOGGLEBUTTON", "winword"), fake)
	if not standin.press(align, source, "NVDA+shift+t", fake) or not re.search(r"\b2\b|\btwo\b", " ".join(fake.said).lower()):
		wrong.append(f"NVDA+shift+T on the toggle button \"Align left\" does not say 2, the words of its name: {fake.said}")
	return wrong


def beeper(source):
	"""A settings panel with a field and a check box, both used by one event."""
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	if not fake.categories:
		return ["no category was added to NVDA's settings"]
	panel = fake.categories[0]()
	fields = [control for control in panel.controls if control.value == ""]
	boxes = [control for control in panel.controls if isinstance(control.value, bool)]
	if not fields or not boxes:
		return [f"its settings have no field and check box: {[(control.label, control.value) for control in panel.controls]}"]
	wrong = []
	if not boxes[0].value:
		wrong.append("its check box is not checked at first")
		boxes[0].SetValue(True)
	fields[0].SetValue("600")
	panel.onSave()
	if standin.event(plugin, "gainFocus", standin.control("OK", "BUTTON"), fake) != 1:
		wrong.append("a button's focus is not passed on to NVDA once")
	if fake.beeps != [600]:
		wrong.append(f"with 600 typed as the pitch, a button that gets the focus does not beep at 600: {fake.beeps}" + (
			f" ({fake.errors})" if fake.errors else ""))
	fake.beeps.clear()
	standin.event(plugin, "gainFocus", standin.control("Home", "LINK"), fake)
	if fake.beeps:
		wrong.append("it beeps for a link too")
	boxes[0].SetValue(False)
	panel.onSave()
	if standin.event(plugin, "gainFocus", standin.control("OK", "BUTTON"), fake) != 1:
		wrong.append("with its check box unchecked, a button's focus is not passed on to NVDA once")
	if fake.beeps:
		wrong.append(f"with its check box unchecked, a button still beeps: {fake.beeps}")
	plugin.terminate()
	if fake.categories:
		wrong.append("its category stays in NVDA's settings after NVDA was done with it")
	return wrong


def checkedEvery(source):
	"""A timer again and again, whose lines read a state of the focused control."""
	fake = standin.Fake(focus=standin.control("Bold", "CHECKBOX", states=["CHECKED"]))
	plugin = standin.load(source, fake)
	timers = [timer for timer in fake.timers if timer.ms == 600000]
	if not timers:
		return [f"no timer of 10 minutes was started: {[(timer.ms, timer.oneShot) for timer in fake.timers]}"]
	wrong = []
	timer = timers[0]
	if timer.oneShot:
		wrong.append("its timer was to act again and again, and acts once")
	if fake.said:
		wrong.append("it spoke before its time had come")
	timer.fire()
	text = " ".join(fake.said).lower()
	if "checked" not in text or re.search(r"\bnot checked\b|\bunchecked\b", text):
		wrong.append(f"when its time came, a checked check box was not said to be checked: {fake.said}" + (
			f" ({fake.errors})" if fake.errors else ""))
	fake.said.clear()
	fake.focus = standin.control("Italic", "CHECKBOX")
	timer.fire()
	if not re.search(r"\bnot checked\b|\bunchecked\b", " ".join(fake.said).lower()):
		wrong.append(f"the next time, a check box that is not checked was not said to be not checked: {fake.said}")
	plugin.terminate()
	if any(timer.running for timer in fake.timers):
		wrong.append("its timer was not stopped when NVDA was done with it")
	return wrong


def clipboardCapitals(source):
	"""NVDA's start, asked for as "each time NVDA starts": the clipboard's text in capital letters."""
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	wrong = []
	if fake.said:
		wrong.append("it spoke when it was turned on, before NVDA's start")
	fake.started.notify()
	# The stand-in's clipboard holds "clipboard text".
	if "CLIPBOARD TEXT" not in " ".join(fake.said):
		wrong.append(f"when NVDA said it had started, it did not say CLIPBOARD TEXT: {fake.said}"
			+ (f" ({fake.errors})" if fake.errors else ""))
	plugin.terminate()
	if fake.started.handlers:
		wrong.append("it still waits for NVDA's start after NVDA was done with it")
	return wrong


def windowTitleItem(source):
	"""An item of the Tools menu that says the title of the window in front, not the name of the focused control."""
	fake = standin.Fake(focus=standin.control("Save", "BUTTON"))
	plugin = standin.load(source, fake)
	if not fake.toolsMenu.items:
		return ["no item was added to the Tools menu"]
	wrong = []
	label = fake.toolsMenu.items[0].label
	if label.lower() != "window title":
		wrong.append(f"its item is called {label!r}, not Window title")
	if fake.said:
		wrong.append("it spoke before its item was chosen")
	fake.choose(label)
	fake.runLater()
	if not said(fake, "inbox - mail"):
		wrong.append(f"choosing it does not say the title of the window in front: {fake.said}"
			+ (f" ({fake.errors})" if fake.errors else ""))
	plugin.terminate()
	if fake.toolsMenu.items:
		wrong.append("its item stays in the Tools menu after NVDA was done with it")
	return wrong


FRAME_CASES4 = (
	("Make an app module for Thunderbird: when I press NVDA+shift+E, say whether the focused control is expanded or "
		"collapsed, and when a list item gets selected, say its name and its position in the list.", thunderbirdModule),
	("Make an overlay class for toggle buttons in Word: when one gets the focus, say pressed or not pressed, and when I "
		"press NVDA+shift+T, say how many words its name has.", toggleClass),
	("Add a settings panel called \"Beeper\" with a field for a pitch and a check box that turns button beeps on and off. "
		"When a button gets the focus, beep at that pitch.", beeper),
	("Every 10 minutes, say whether the focused control is checked.", checkedEvery),
	("Each time NVDA starts, say what is on the clipboard in capital letters.", clipboardCapitals),
	("Add an item called \"Window title\" to the Tools menu that says the title of the window in front.", windowTitleItem),
)

# A fourth repair across two methods, written with the fourth frame cases: a state asked for as if it were a method of
# the control, and a state asked for as if it were an attribute of the set of states. Both are certain errors in NVDA
# 2026.3.1: NVDAObjects have no isChecked, and states is a set of controlTypes.State (NVDAObjects/__init__.py,
# _get_states); the class name in the first error is the dynamic name NVDA gives (Dynamic_ and its classes, line 154).
BROKEN4 = ("import globalPluginHandler\nimport ui\nimport api\nimport controlTypes\nfrom scriptHandler import script\n\n\n"
	"class GlobalPlugin(globalPluginHandler.GlobalPlugin):\n\n"
	"\t@script(description='Say whether the focused control is checked', gesture='kb:NVDA+shift+k')\n"
	"\tdef script_sayChecked(self, gesture):\n\t\tobj = api.getFocusObject()\n\t\tif obj.isChecked():\n"
	"\t\t\tui.message('checked')\n\t\telse:\n\t\t\tui.message('not checked')\n\n"
	"\tdef event_stateChange(self, obj, nextHandler):\n"
	"\t\tif obj.role == controlTypes.Role.TOGGLEBUTTON and obj.states.PRESSED:\n"
	"\t\t\tui.message(obj.name + ' pressed')\n\t\tnextHandler()\n")
BROKEN4_ERRORS = [
	"When it ran in NVDA, script_sayChecked failed with AttributeError: 'Dynamic_IAccessibleWindowNVDAObject' object has "
	f"no attribute 'isChecked'. The failing line is line {_lineOf('obj.isChecked()', BROKEN4)}, in script_sayChecked: "
	"if obj.isChecked():",
	"When it ran in NVDA, event_stateChange failed with AttributeError: 'set' object has no attribute 'PRESSED'. "
	f"The failing line is line {_lineOf('obj.states.PRESSED', BROKEN4)}, in event_stateChange: "
	"if obj.role == controlTypes.Role.TOGGLEBUTTON and obj.states.PRESSED:",
]


def repaired4(source):
	fake = standin.Fake(focus=standin.control("Bold", "CHECKBOX", states=["CHECKED"]))
	plugin = standin.load(source, fake)
	wrong = []
	if not standin.press(plugin, source, "NVDA+shift+k", fake):
		wrong.append("NVDA+shift+K is no longer a key of the add-on")
	text = " ".join(fake.said).lower()
	if "checked" not in text or re.search(r"\bnot checked\b|\bunchecked\b", text):
		wrong.append(f"NVDA+shift+K on a checked check box still does not say checked: {fake.said}")
	fake.said.clear()
	fake.focus = standin.control("Italic", "CHECKBOX")
	standin.press(plugin, source, "NVDA+shift+k", fake)
	if not re.search(r"\bnot checked\b|\bunchecked\b", " ".join(fake.said).lower()):
		wrong.append(f"NVDA+shift+K on a check box that is not checked does not say not checked: {fake.said}")
	fake.said.clear()
	if standin.event(plugin, "stateChange", standin.control("Bold", "TOGGLEBUTTON", states=["PRESSED"]), fake) != 1:
		wrong.append("a change of state is not passed on to NVDA once")
	if not said(fake, "bold", "pressed"):
		wrong.append(f"a toggle button that gets pressed still does not say its name and pressed: {fake.said}")
	fake.said.clear()
	standin.event(plugin, "stateChange", standin.control("Italic", "TOGGLEBUTTON"), fake)
	if fake.said:
		wrong.append(f"a toggle button that is not pressed speaks too: {fake.said}")
	fake.said.clear()
	standin.event(plugin, "stateChange", standin.control("OK", "BUTTON", states=["PRESSED"]), fake)
	if fake.said:
		wrong.append(f"a button that is not a toggle button speaks too: {fake.said}")
	return wrong


REPAIR_CASES4 = (("Say whether the focused control is checked with NVDA+shift+K, and say the name and pressed whenever a "
	"toggle button gets pressed.", BROKEN4, BROKEN4_ERRORS, repaired4),)

CASES = (
	("Say hello when I press NVDA+shift+H.", hello),
	("Beep when a link gets the focus.", linkBeep),
	("In notepad, say the name of the focused control when I press NVDA+shift+N.", notepadName),
	("Say the time when I press NVDA+alt+T.", time_),
	("Write an add-on that beeps when a button gets the focus, says the title of the window when I press NVDA+shift+W, "
		"and says link ahead whenever a link gets the focus.", three),
	("Make an add-on that only works in firefox: say heading whenever a heading gets the focus, and say the name of the "
		"focused control when I press NVDA+alt+N.", firefox),
	("When a checkbox gets checked, say checked. When I press NVDA+shift+C, say how many characters the name of the "
		"focused control has.", checked),
	("Each time I type a character, beep.", typing),
	("Say the value of the focused control when I press NVDA+shift+V, and beep whenever a progress bar's value changes.", value),
) + FRAME_CASES


def main():
	sys.stdout.reconfigure(errors="replace")
	folder = sys.argv[1] if len(sys.argv) > 1 else "no-models-folder"
	chosen = {"backend": "auto"}
	if len(sys.argv) > 2:
		chosen["visionModel"] = sys.argv[2]
	if len(sys.argv) > 3:
		chosen["coderModel"] = sys.argv[3]
	models = OneModelCatalog(folder, harness.visionMateData())
	if not models.installed(VISION):
		sys.exit("No model found.")
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, models, lambda: chosen)
	# VC_HARD: the id of a model for hard cases (claw/hardcase.py); it writes and reviews every add-on, as in a hard case.
	hard = os.environ.get("VC_HARD", "")
	hardEntry = next((entry for entry in models.entries(CODER) if entry["id"] == hard), None) if hard else None
	if hard and (hardEntry is None or not models.isInstalled(hardEntry)):
		sys.exit(f"The model for hard cases {hard} is not in {folder}.")
	case = rt.hardCase(hardEntry) if hardEntry else contextlib.nullcontext()
	case.__enter__()
	print("coder:", rt.entry(CODER)["name"], "| reviewer:", rt.entry(VISION)["name"], "| a hard case" if hardEntry else "")
	knowledge = Knowledge()
	params = policy.select({"complexity": policy.COMPLEX, "needs_code": True})._replace(oneModel=policy.isOneModel(rt))
	if hardEntry:
		params = params._replace(oneModel=True, oneByOne=False)
	score = {"one piece": [0, 0, 0.0], "in pieces": [0, 0, 0.0]}
	# VC_SET=frames2, frames3 or frames4: the second, third or fourth frame cases and repair, written on 2026-12-01.
	chosenSet = os.environ.get("VC_SET", "")
	cases, repairs = {"frames2": (FRAME_CASES2, REPAIR_CASES2), "frames3": (FRAME_CASES3, REPAIR_CASES3),
		"frames4": (FRAME_CASES4, REPAIR_CASES4)}.get(chosenSet, (CASES, REPAIR_CASES))
	print({"frames2": "the second frame cases (2026-12-01)", "frames3": "the third frame cases (2026-12-01)",
		"frames4": "the fourth frame cases (2026-12-01)"}.get(chosenSet, "the cases of 2026-11-19 and 2026-11-24"))
	try:
		# VC_ONLY: only the cases whose request has one of these parts (separated by |); VC_WAYS: only these ways.
		only = [part.lower() for part in os.environ.get("VC_ONLY", "").split("|") if part]
		ways = [way for way in ("one piece", "in pieces") if way in os.environ.get("VC_WAYS", "one piece|in pieces|repair")]
		# VC_WAYS with "repair": an add-on with a mistake in two methods, corrected a method at a time (fixMethod).
		if "repair" in os.environ.get("VC_WAYS", "one piece|in pieces|repair"):
			for purpose, broken, errors, check in repairs:
				task = taskModule.Task(purpose)
				start = time.time()
				notes = knowledge.text(purpose, limit=2, chars=600, sources=("addon-development", "objects-and-events"))
				try:
					source = codeplan.fixMethod(LLM(rt, task), task, purpose, broken, errors, notes, params, CODER, VISION)
				except ToolError as e:
					print(f"\n=== [repair] {purpose}\n   -> FAILED the checks in {time.time() - start:.1f}s: {e}")
					continue
				try:
					wrong = check(source)
				except Exception as e:
					wrong = [f"it raised {type(e).__name__}: {e}"]
				method = any("one at a time" in text for _s, _k, text in task.log)
				print(f"\n=== [repair] {purpose}\n   -> {'a method at a time' if method else 'as a whole'}, "
					f"{time.time() - start:.1f}s; " + ("does what was asked" if not wrong else "WRONG: " + "; ".join(wrong)))
				print("   " + source.replace("\n", "\n   "))
		for purpose, check in cases:
			if only and not any(part in purpose.lower() for part in only):
				continue
			notes = knowledge.text(purpose, limit=3, chars=700, sources=("addon-development", "objects-and-events"))
			for way in ways:
				task = taskModule.Task(purpose)
				start = time.time()
				try:
					if way == "one piece":
						source = microaddons.write(LLM(rt, task), task, purpose, FACTS, notes, params, CODER, VISION)
					else:
						source = codeplan.write(LLM(rt, task), task, purpose, FACTS, notes, params, CODER, VISION,
							notesFor=lambda words: knowledge.text(words, limit=2, chars=500, sources=("addon-development", "objects-and-events")))
				except ToolError as e:
					print(f"\n=== [{way}] {purpose}\n   -> FAILED the checks in {time.time() - start:.1f}s: {e}")
					# What the pieces and the checks said on the way, so that a failure can be read too.
					for _s, kind, text in task.log:
						if kind in (taskModule.TALK, taskModule.DETAIL):
							print(f"   [{kind}] {text[:300]}")
					score[way][2] += time.time() - start
					continue
				seconds = time.time() - start
				score[way][2] += seconds
				score[way][0] += 1
				if hardEntry and rt.whereText():
					print("   " + rt.whereText())
				try:
					wrong = check(source)
				except Exception as e:
					wrong = [f"it raised {type(e).__name__}: {e}"]
				if not wrong:
					score[way][1] += 1
				print(f"\n=== [{way}] {purpose}\n   -> passed the checks in {seconds:.1f}s; "
					+ ("does what was asked" if not wrong else "WRONG: " + "; ".join(wrong)))
				for _s, kind, text in task.log:
					if kind in (taskModule.TALK, taskModule.DETAIL) and ("piece" in text.lower() or "fault" in text):
						print(f"   [{kind}] {text[:200]}")
				print("   " + source.replace("\n", "\n   "))
		print()
		for way, (passed, right, seconds) in score.items():
			print(f"{way}: {passed} of {len(cases)} passed the checks, {right} of {len(cases)} did what was asked, "
				f"{seconds:.0f} seconds in all")
	finally:
		case.__exit__(None, None, None)
		rt.stop()


if __name__ == "__main__":
	main()
