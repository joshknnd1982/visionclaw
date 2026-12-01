# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""An add-on written piece by piece, and the work sheet every request is fed from (claw/codeplan.py,
claw/worksheet.py). Plain Python: scripted models, and stand-ins for NVDA's modules that the generated add-ons run
against.

  python tests/test_codeplan.py
"""
import os
import shutil
import sys
import tempfile
import time
import types

import addonstandin as standin
import harness  # noqa: F401
from visionClaw.claw import codeplan, microaddons, planner, policy, worksheet
from visionClaw.claw import task as taskModule
from visionClaw.claw.catalog import CODER, VISION
from visionClaw.claw.task import Step
from visionClaw.claw.tools import ToolError

# --- Reading a request into pieces ---

HERE = "Program: notepad. Window title: notes.txt - Notepad."


def read(text, facts=HERE):
	pieces, why = codeplan.read(text, facts)
	return pieces, why


pieces, _why = read("Say hello when I press NVDA+shift+H.")
assert [(p.kind, p.gesture, p.action) for p in pieces] == [("key", "kb:NVDA+shift+h", "Say hello")], pieces
pieces, _why = read("Beep when a link gets the focus.")
assert [(p.kind, p.event, p.role, p.action) for p in pieces] == [("event", "gainFocus", "LINK", "Beep")], pieces
pieces, _why = read("In notepad, say the name of the focused control when I press NVDA+shift+N.")
assert pieces[0].program == "notepad" and pieces[0].action == "say the name of the focused control", pieces
# A big request: two pieces, and a program for both, said in a clause of its own.
pieces, _why = read("make an addon that says heading whenever I land on a heading, says the time with nvda+alt+t, "
	"and only works in firefox")
assert [(p.kind, p.event or p.gesture, p.role, p.program, p.action) for p in pieces] == [
	("event", "gainFocus", "HEADING", "firefox", "say heading"), ("key", "kb:NVDA+alt+t", "", "firefox", "say the time")], pieces
# A key said in words is not split at its "plus", and a key and an event in one clause are two pieces.
pieces, _why = read("write an add-on that beeps when a link gets focus and says the time with NVDA plus alt plus T")
assert [(p.event or p.gesture, p.action) for p in pieces] == [("gainFocus", "beep"), ("kb:NVDA+alt+t", "say the time")], pieces
pieces, _why = read("I want a plugin: when I press nvda+shift+b it reads the battery, and it beeps when a link gets focus")
assert [(p.gesture or p.event, p.action) for p in pieces] == [("kb:NVDA+shift+b", "read the battery"), ("gainFocus", "beep")]
# What happens may be said before when: "when a dialog opens, say its title".
pieces, _why = read("when a dialog opens, say its title. Also, when I press control+alt+r, read the status bar.")
assert [(p.event or p.gesture, p.role, p.action) for p in pieces] == [
	("foreground", "DIALOG", "say its title"), ("kb:control+alt+r", "", "read the status bar")], pieces
# More of what one piece does, said after it: it belongs to that piece.
pieces, _why = read("beep when a button gets the focus, and also say its name")
assert len(pieces) == 1 and pieces[0].action == "beep and say its name", pieces
# "nvda a bit" is no key; "this program" is the program in front; "for word" is not the program Word.
pieces, _why = read("write an add-on that makes nvda a bit quieter when a button gets focus")
assert pieces[0].kind == "event" and pieces[0].action == "make nvda a bit quieter", pieces
pieces, _why = read("write an add-on for this program that says the value whenever a progress bar changes")
assert (pieces[0].event, pieces[0].role, pieces[0].program) == ("valueChange", "PROGRESSBAR", "notepad"), pieces
pieces, _why = read("say the word count for word when I press nvda+shift+w")
assert pieces[0].program == "" and pieces[0].gesture == "kb:NVDA+shift+w", pieces
pieces, _why = read("in word, say the word count when I press nvda+shift+w")
assert pieces[0].program == "winword", pieces
# Each kind of event NVDA has, read from words.
for said, event in (("each time I type a letter, beep", "typedCharacter"), ("let me know when an alert appears", "alert"),
		("say checked when a checkbox gets checked", "stateChange"), ("beep when the cursor moves", "caret"),
		("say the new title when the title of the window changes", "nameChange"),
		("say what it says when a program sends a notification", "UIA_notification")):
	pieces, _why = read(said)
	assert pieces and pieces[0].event == event, (said, pieces)
# A key command whose key is not named gets a free one from plain code, and the user is told.
pieces, _why = read("give me a key that reads the window title")
codeplan.chooseKeys(pieces, used=["NVDA+alt+1"])
assert pieces[0].gesture == "kb:NVDA+alt+2" and pieces[0].action == "read the window title", pieces
assert any("VisionClaw chose NVDA+alt+2" in line for line in codeplan.limits(pieces))
# What plain code cannot frame is written as one piece, and why is said.
for said in ("every morning say the time", "add a settings panel for the voice", "make an overlay class",
		"say the time", "say hi with nvda+shift+h and say bye with nvda+shift+h", "say hi at 9", "every 2 days say hi",
		"every few minutes beep", "beep every half second", "every 30 days say hi", "start a timer with nvda+shift+t",
		"every 5 minutes, beep when a link gets the focus", "every hour"):
	pieces, why = read(said)
	assert not pieces and why, (said, pieces)
assert "at least a second" in read("beep every half second")[1] and "cannot read for certain" in read("say hi at 9")[1]
assert "does not say what is to happen every hour" in read("every hour")[1], read("every hour")[1]

# --- A timer (one frame at a time: the timer, 2026-11-24) ---
for said, schedule, action in (
		("every 5 minutes say the time", {"every": 300000}, "say the time"),
		("say the time every hour", {"every": 3600000}, "say the time"),
		("beep hourly", {"every": 3600000}, "beep"),
		("every half an hour, remind me to stretch", {"every": 1800000}, "remind me to stretch"),
		("every thirty seconds play a low beep", {"every": 30000}, "play a low beep"),
		("beep after 10 minutes", {"after": 600000}, "beep"),
		("in 2 minutes say tea is ready", {"after": 120000}, "say tea is ready"),
		("at 9 am say good morning", {"at": (9, 0)}, "say good morning"),
		("every day at 17:30, say time to go home", {"at": (17, 30)}, "say time to go home"),
		("say lunch at noon", {"at": (12, 0)}, "say lunch"),
		("at 12 am beep", {"at": (0, 0)}, "beep"), ("at 7 pm each evening say dinner", {"at": (19, 0)}, "say dinner")):
	pieces, why = read(said)
	assert [(p.kind, p.schedule, p.action) for p in pieces] == [("timer", schedule, action)], (said, pieces, why)
pieces, _why = read("in notepad, every 30 seconds say hello")
assert pieces[0].program == "notepad" and pieces[0].when() == (
	"every 30 seconds, counted from when the add-on starts, only in the program notepad"), pieces[0].when()
assert read("at 9 am say hi")[0][0].when() == "each day at 09:00, by this computer's clock"
# A timer beside a key command and an event: three pieces, each framed.
pieces, _why = read("every 5 minutes say the time, beep with nvda+shift+b, and say heading when a heading gets the focus")
assert [p.kind for p in pieces] == ["timer", "key", "event"], pieces
codeplan.name(pieces)
pieces[0].body, pieces[0].imports = "ui.message(time.strftime('%H:%M'))", {"time"}
for piece in pieces[1:]:
	piece.body, piece.imports = codeplan.plainBody(piece.action)
timerSource = codeplan.assemble(pieces)
assert microaddons.check(timerSource) == [], (microaddons.check(timerSource), timerSource)
assert "wx.PyTimer(self.timer_sayTheTime)" in timerSource and ".Start(300000)" in timerSource and ".Stop()" in timerSource
# What checking the code says, for the user who cannot read code, and what the frame means, said before it is turned on.
assert "It acts by itself every 5 minutes." in microaddons.describe(timerSource), microaddons.describe(timerSource)
assert any("each time NVDA starts" in line for line in codeplan.limits(pieces)), codeplan.limits(pieces)
fake = standin.Fake(focus=standin.control(app="notepad"))
plugin = standin.load(timerSource, fake)
# Made with NVDA: one timer, started, every 5 minutes; nothing said until its time has come.
assert [(t.ms, t.oneShot, t.running) for t in fake.timers] == [(300000, False, True)] and fake.said == []
assert fake.timers[0].fire() and fake.timers[0].fire() and len(fake.said) == 2 and ":" in fake.said[0], fake.said
assert standin.press(plugin, timerSource, "NVDA+shift+b", fake) and fake.beeps == [880]
plugin.terminate()
assert not fake.timers[0].running and not fake.timers[0].fire()
# Once, and at a time of day: the clock is looked at, and it acts once on that day.
pieces, _why = read("say tea is ready in 2 minutes, and at 9 am say good morning")
codeplan.name(pieces)
pieces[0].body, pieces[1].body = "ui.message('tea is ready')", "ui.message('good morning')"
source = codeplan.assemble(pieces)
assert microaddons.check(source) == [], source
assert {"It acts by itself once, 2 minutes after it starts.", "It acts by itself each day at 09:00."} <= set(
	microaddons.describe(source)), microaddons.describe(source)
assert "every 20 seconds" not in " ".join(microaddons.describe(source))
fake = standin.Fake()
plugin = standin.load(source, fake)
once, clock = fake.timers
assert (once.ms, once.oneShot, clock.ms, clock.oneShot) == (120000, True, codeplan.CLOCK_MS, False)
assert once.fire() and not once.fire() and fake.said == ["tea is ready"]
realClock = time.localtime
try:
	time.localtime = lambda *a: types.SimpleNamespace(tm_hour=8, tm_min=59, tm_yday=40)
	clock.fire()
	time.localtime = lambda *a: types.SimpleNamespace(tm_hour=9, tm_min=0, tm_yday=40)
	clock.fire()
	clock.fire()
	time.localtime = lambda *a: types.SimpleNamespace(tm_hour=9, tm_min=0, tm_yday=41)
	clock.fire()
finally:
	time.localtime = realClock
assert fake.said == ["tea is ready", "good morning", "good morning"], fake.said
# In another program a timer for one program says nothing.
pieces, _why = read("in notepad, every 30 seconds say hello")
codeplan.name(pieces)
pieces[0].body, pieces[0].imports = codeplan.plainBody(pieces[0].action)
fake = standin.Fake(focus=standin.control(app="chrome"))
standin.load(codeplan.assemble(pieces), fake)
fake.timers[0].fire()
assert fake.said == [], fake.said
# A timer's lines that wait or loop are sent back: NVDA would say nothing until they ended.
piece = read("every 5 minutes say the time")[0][0]
codeplan.name([piece])
assert any("Do not wait" in p for p in codeplan.problems(piece, "while True:\n\tui.message('x')"))
assert any("Do not wait" in p for p in codeplan.problems(piece, "time.sleep(300)\nui.message('x')"))
assert codeplan.problems(piece, "ui.message(time.strftime('%H:%M'))") == []
# The instructions for a timer's lines say what runs them and what they are given; a key's are as they were measured.
assert "the timer that runs it" in codeplan._system(piece) and "api.getFocusObject()" in codeplan._system(piece)
assert codeplan._system(read("say hello with nvda+shift+h")[0][0]) == codeplan.PIECE_SYSTEM
assert "No control comes with this method" in codeplan.question(piece)
# A timer's lines that loop and wait are taken out of their loop by plain code; other lines stay as they were.
assert codeplan.unlooped("while True:\n    ui.message('x')\n    time.sleep(300)") == "ui.message('x')"
assert codeplan.unlooped("time.sleep(5)\nui.message('x')") == "ui.message('x')"
assert codeplan.unlooped("ui.message('x')") == "ui.message('x')"
assert codeplan.unlooped("while True:\n    time.sleep(1)") == "while True:\n    time.sleep(1)"
assert codeplan.unlooped("while True:\n    if x:\n        break\n    time.sleep(1)").startswith("while True:")

# --- "Say its name" where the piece has a control of its own, written by plain code ---
assert codeplan.plainBody("say its name", "self") == ("ui.message(self.name or 'no name')", {"ui"})
assert codeplan.plainBody("beep and say its value", "obj")[0] == "tones.beep(880, 80)\nui.message(obj.value or 'no value')"
assert codeplan.plainBody("say its name") == ("", set())
assert codeplan.subjectOf(read("beep when a link gets the focus")[0][0]) == "obj"
assert codeplan.subjectOf(read("say hi with nvda+shift+h")[0][0]) is None
assert codeplan.subjectOf(read("make an overlay class for buttons: say its name with nvda+shift+b")[0][0]) == "self"

# --- Something done once when NVDA has started (core.postNvdaStartup) ---
for said, action in (("say good morning when NVDA starts", "say good morning"),
		("when NVDA starts up, read the battery", "read the battery"), ("at startup, beep twice", "beep twice"),
		("as soon as nvda loads, say the date", "say the date"), ("when I start NVDA, say hello", "say hello")):
	pieces, why = read(said)
	assert [(p.kind, p.action) for p in pieces] == [("start", action)], (said, pieces, why)
for said, why in (("in notepad, say hi when NVDA starts", "NVDA starts the same in every program"),
		("when NVDA starts say hi every 5 minutes", "joins NVDA's start"),
		("when NVDA starts, say hi every 5 minutes", "does not say what is to happen once, each time NVDA has started"),
		("when NVDA starts", "does not say what is to happen once, each time NVDA has started")):
	pieces, found = read(said)
	assert not pieces and why in found, (said, found)
pieces, _why = read("say good morning when NVDA starts, and beep every hour")
assert [p.kind for p in pieces] == ["start", "timer"], pieces
codeplan.name(pieces)
pieces[0].body, pieces[0].imports = "ui.message('good morning')", {"ui"}
pieces[1].body, pieces[1].imports = codeplan.plainBody(pieces[1].action)
source = codeplan.assemble(pieces)
assert microaddons.check(source) == [], source
assert "core.postNvdaStartup.register(self.start_sayGoodMorning)" in source
assert "core.postNvdaStartup.unregister(self.start_sayGoodMorning)" in source
assert "It acts by itself once each time NVDA has started, from the next start of NVDA on." in microaddons.describe(source)
assert any("the next time NVDA starts" in line and "not now" in line for line in codeplan.limits(pieces)), codeplan.limits(pieces)
fake = standin.Fake()
plugin = standin.load(source, fake)
# Turned on now: nothing is said, since NVDA has started already. When NVDA says it has started, it is said once.
assert fake.said == [] and len(fake.started.handlers) == 1
fake.started.notify()
assert fake.said == ["good morning"] and fake.errors == [], (fake.said, fake.errors)
plugin.terminate()
assert fake.started.handlers == [] and not fake.timers[0].running
piece = read("say good morning when NVDA starts")[0][0]
assert "NVDA has just started" in codeplan.question(piece) and "what runs it once each time NVDA has started" in codeplan._system(piece)

# --- An item of NVDA's Tools menu ---
for said, label, menu, action in (
		("add an item to the tools menu that says the time", "Say the time", "tools", "say the time"),
		("add \"Read the clock\" to the Tools menu", "Read the clock", "tools", "read the clock"),
		("add a menu item called Battery to the NVDA menu that reads the battery level", "Battery", "nvda", "read the battery level"),
		("put an item labelled 'Say hi' in the tools menu. It says hello", "Say hi", "tools", "say hello"),
		("add an item to the tools menu that says 'hello there'", "Say 'hello there'", "tools", "say 'hello there'"),
		("when I choose the item \"Clock\" in the tools menu, say the time", "Clock", "tools", "say the time")):
	pieces, why = read(said)
	assert [(p.kind, p.label, p.menu, p.action) for p in pieces] == [("menu", label, menu, action)], (said, pieces, why)
for said, why in (("add an item to the tools menu with nvda+shift+t that says hi", "joins an item of NVDA's menu"),
		("in notepad add an item to the tools menu that beeps", "NVDA's menu is the same in every program"),
		("add an item to the tools menu", "does not say what is to happen when the user chooses its item"),
		("add an item called Hi to the tools menu that says hi, and an item called hi to the tools menu that beeps",
			"two items of the Tools menu the same label")):
	pieces, found = read(said)
	assert not pieces and why in found, (said, found)
pieces, _why = read("add \"Read the clock\" to the Tools menu, and beep every hour")
assert [p.kind for p in pieces] == ["menu", "timer"], pieces
codeplan.name(pieces)
pieces[0].body, pieces[0].imports = "ui.message(time.strftime('%H:%M'))", {"time"}
pieces[1].body, pieces[1].imports = codeplan.plainBody(pieces[1].action)
source = codeplan.assemble(pieces)
assert microaddons.check(source) == [], source
assert "toolsMenu.Append(wx.ID_ANY, 'Read the clock')" in source and "toolsMenu.Remove(self._menu_readTheClock.Id)" in source
assert "It adds the item \"Read the clock\" to NVDA's Tools menu." in microaddons.describe(source)
assert "It acts by itself every hour." in microaddons.describe(source), microaddons.describe(source)
assert any("press NVDA+N, then T" in line for line in codeplan.limits(pieces)), codeplan.limits(pieces)
fake = standin.Fake()
plugin = standin.load(source, fake)
assert fake.toolsMenu.labels() == ["Read the clock"] and fake.said == []
# Chosen: nothing at once; a moment later, once NVDA's menu has closed, the time is said.
assert fake.choose("Read the clock") and fake.said == [] and [ms for ms, *_rest in fake.later] == [codeplan.MENU_DELAY_MS]
assert fake.runLater() == 1 and len(fake.said) == 1 and ":" in fake.said[0], fake.said
item = fake.toolsMenu.items[0]
plugin.terminate()
assert fake.toolsMenu.labels() == [] and item.destroyed and not fake.timers[0].running
# Put into the NVDA menu by name: it goes into the Tools menu, and the user is told so.
pieces, _why = read("add a menu item called Battery to the NVDA menu that reads the battery level")
assert "It was put into NVDA's Tools menu" in codeplan.limits(pieces)[0]
assert "after NVDA's menu has closed" in codeplan.question(pieces[0]) and "Tools menu that runs it" in codeplan._system(pieces[0])

# --- A settings panel: a category of NVDA's settings with check boxes and text fields, written whole by plain code ---
for said, controls, others in (
		("beep when a link gets the focus, and add a settings panel with a check box to turn the beep on or off",
			[("check box", "Beep", True)], [("event", "beep", "beep", [])]),
		("add a settings panel called Greeter with a field for my name, and say hello and my name with nvda+shift+h",
			[("field", "Name", "")], [("key", "say hello and my name", "", [("Name", "name")])]),
		("Add a settings panel with a check box called \"Speak time\" that is off by default. Say the time every hour.",
			[("check box", "Speak time", False)], [("timer", "Say the time", "speakTime", [])]),
		("add a settings panel with a check box for announcing headings and a text field where I can type a greeting. "
			"When a heading gets the focus, say heading.",
			[("check box", "Announcing headings", True), ("field", "Greeting", "")], [("event", "say heading", "announcingHeadings", [])])):
	pieces, why = read(said)
	assert [(p.control, p.label, p.default) for p in pieces if p.kind == "setting"] == controls, (said, pieces, why)
	assert [(p.kind, p.action, p.gate, p.fields) for p in pieces if p.kind != "setting"] == others, (said, pieces, why)
for said, why in (("add a settings panel with a slider for the volume", "only check boxes and text fields are framed"),
		("add a settings panel", "without saying which check boxes or fields are in it"),
		("add a settings panel with a check box", "does not say what the check box of the settings panel is for"),
		("add a settings panel with a check box for beeps and a check box for beeps", "the same label")):
	pieces, found = read(said)
	assert not pieces and why in found, (said, found)
assert read("add a settings panel called Greeter with a field for my name")[0][0].title == "Greeter"
# "Turns X on and off" is one check box: the list of controls is not split at the "and" of "on and off" (found on
# 2026-12-01 by plain code, before a model was run on the second frame cases: "off" was left on the next piece, which
# the model was then asked to write as "off and say ..."). An "and" after "on" that starts another control still splits.
for said, controls, others in (
		("add a settings panel with a check box that turns heading beeps on and off. Beep when a heading gets the focus.",
			[("check box", "Heading beeps", True)], [("event", "beep", "headingBeeps")]),
		("add a settings panel with a check box that turns the heading beep off and on. When a heading gets the focus, beep.",
			[("check box", "Heading beep", True)], [("event", "beep", "headingBeep")]),
		("add a settings panel with a check box that turns the sound on and a field for my name. Say my name with nvda+shift+m.",
			[("check box", "Sound", True), ("field", "Name", "")], [("key", "say my name", "")])):
	pieces, why = read(said)
	assert [(p.control, p.label, p.default) for p in pieces if p.kind == "setting"] == controls, (said, pieces, why)
	assert [(p.kind, p.action.lower(), p.gate) for p in pieces if p.kind != "setting"] == others, (said, [(p.kind, p.action, p.gate) for p in pieces], why)
pieces, _why = read("beep when a link gets the focus, say the time with nvda+alt+t, and add a settings panel with a check box "
	"to turn the beep on or off and a field for my name")
codeplan.settle(pieces, "link beeper")
codeplan.name(pieces)
assert {p.title for p in pieces if p.kind == "setting"} == {"Link beeper"} and pieces[0].section == "vcAddon_link_beeper"
for piece in pieces:
	if piece.kind != "setting":
		piece.body, piece.imports = codeplan.plainBody(piece.action) if piece.action == "beep" else ("ui.message('t')", {"ui"})
source = codeplan.assemble(pieces)
assert microaddons.check(source) == [], source
assert "config.conf.spec['vcAddon_link_beeper']" in source and "class AddonSettings(gui.settingsDialogs.SettingsPanel):" in source
assert "It adds the category \"Link beeper\" to NVDA's settings, with: a check box \"Beep\"; a field \"Name\"." in (
	microaddons.describe(source)), microaddons.describe(source)
told = codeplan.limits(pieces)
assert any("press NVDA+N, then P, then S" in line for line in told), told
assert "The check box \"Beep\" turns \"beep\" on and off; it is checked at first." in told, told
assert any("Nothing else in the add-on reads its field \"Name\"" in line for line in told), told
fake = standin.Fake(focus=standin.control(app="notepad"))
plugin = standin.load(source, fake)
# Listed among NVDA's settings while it runs; its controls show what is kept, and what is saved is kept.
assert len(fake.categories) == 1 and fake.categories[0].title == "Link beeper"
panel = fake.categories[0]()
assert [(c.label, c.value) for c in panel.controls] == [("Beep", True), ("Name:", "")]
link = standin.control("Home", "LINK", app="notepad")
assert standin.event(plugin, "gainFocus", link, fake) == 1 and fake.beeps == [880]
panel.controls[0].SetValue(False)
panel.controls[1].SetValue("Josh")
panel.onSave()
assert fake.conf["vcAddon_link_beeper"] == {"beep": False, "name": "Josh"}
# Unchecked, the beep is not made, and NVDA still gets the event; the key that no check box names still works.
assert standin.event(plugin, "gainFocus", link, fake) == 1 and fake.beeps == [880]
assert standin.press(plugin, source, "NVDA+alt+t", fake) and fake.said == ["t"]
plugin.terminate()
assert fake.categories == []
# A key a check box turns off goes on to the program, as in another program.
pieces, _why = read("say hello with nvda+shift+h, and add a settings panel with a check box for saying hello")
codeplan.name(pieces)
pieces[0].body, pieces[0].imports = "ui.message('hello')", {"ui"}
source = codeplan.assemble(pieces)
fake = standin.Fake()
plugin = standin.load(source, fake)
fake.conf[pieces[0].section]["sayingHello"] = False
assert standin.press(plugin, source, "NVDA+shift+h", fake) and fake.said == [] and fake.sent == ["NVDA+shift+h"], (fake.said, fake.sent)
# The model writing a piece is told the field its words name, and nothing else of the settings.
pieces, _why = read("add a settings panel called Greeter with a field for my name, and say hello and my name with nvda+shift+h")
codeplan.name(pieces)
asked = codeplan.question(pieces[0])
assert "What the user typed in the field \"Name\" of the add-on's settings is config.conf['vcAddon_greeter']['name']." in asked, asked

# --- A class of NVDA's controls (an overlay class) ---
for said, overlay, kinds in (
		("make an overlay class for buttons in notepad that says the name when I press NVDA+shift+B", ("BUTTON", "notepad"),
			[("key", "kb:NVDA+shift+b", "say the name", None)]),
		("write an add-on with an overlay class for links: when one gets the focus, say link ahead", ("LINK", ""),
			[("event", "gainFocus", "say link ahead", None)]),
		("add a class for check boxes: when it gets checked, say checked", ("CHECKBOX", ""),
			[("event", "stateChange", "say checked", ("CHECKED", True))]),
		("make an overlay class for buttons in notepad that says the name when I press NVDA+shift+B, and beeps when a "
			"button gets the focus", ("BUTTON", "notepad"),
			[("key", "kb:NVDA+shift+b", "say the name", None), ("event", "gainFocus", "beep", None)])):
	pieces, why = read(said)
	assert [(p.kind, p.gesture or p.event, p.action, p.state) for p in pieces] == kinds, (said, pieces, why)
	assert all(p.overlay == overlay and not p.role and not p.program for p in pieces), (said, [(p.overlay, p.role) for p in pieces])
for said, why in (("make an overlay class for buttons: every 5 minutes say hi", "which takes key commands and events"),
		("make an overlay class: beep when a link gets the focus", "which kind of control the class is for was not found"),
		("make an overlay class for buttons: beep when a link gets the focus", "an event is about a link"),
		("an overlay class for links that beeps when an alert appears", "has no method for")):
	pieces, found = read(said)
	assert not pieces and why in found, (said, found)
assert codeplan.className("BUTTON", "notepad") == "ButtonInNotepad" and codeplan.className("CHECKBOX") == "CheckBox"
pieces, _why = read("make an overlay class for buttons in notepad that says the name when I press NVDA+shift+B, beeps when a "
	"button gets the focus, and says pressed when it gets pressed")
codeplan.name(pieces)
for piece in pieces:
	piece.body, piece.imports = ("ui.message(self.name)", {"ui"}) if "name" in piece.action else codeplan.plainBody(piece.action)
source = codeplan.assemble(pieces)
assert microaddons.check(source) == [], (microaddons.check(source), source)
assert "class ButtonInNotepad(NVDAObject):" in source and "clsList.insert(0, ButtonInNotepad)" in source
assert "def event_gainFocus(self):" in source and "super().event_gainFocus()" in source and "nextHandler" not in source
assert "It changes how NVDA treats button controls: it gives them a class of its own, with the keys and events above." in (
	microaddons.describe(source)) and "It works only in: notepad." in microaddons.describe(source), microaddons.describe(source)
told = codeplan.limits(pieces)
assert any("from the next time NVDA meets one" in line for line in told) and any("app module or browse mode" in line for line in told)
fake = standin.Fake()
plugin = standin.load(source, fake)
# Only a button in Notepad gets the class.
assert standin.overlaid(plugin, standin.control("OK", "BUTTON", "chrome"), fake) is None
assert standin.overlaid(plugin, standin.control("Home", "LINK", "notepad"), fake) is None
button = standin.overlaid(plugin, standin.control("OK", "BUTTON", "notepad"), fake)
# Its events: the piece first, then NVDA's own event of the control, once.
assert standin.objectEvent(button, "gainFocus", fake) == 1 and fake.beeps == [880]
assert standin.press(button, source, "NVDA+shift+b", fake) and fake.said == ["OK"]
assert standin.objectEvent(button, "stateChange", fake) == 1 and fake.said == ["OK"]
button.states = {"PRESSED"}
assert standin.objectEvent(button, "stateChange", fake) == 1 and fake.said == ["OK", "pressed"]
# Lines that fail do not keep NVDA from its own work for the event.
pieces[1].body = "tones.beep(self.missing, 80)"
plugin = standin.load(codeplan.assemble(pieces), fake)
button = standin.overlaid(plugin, standin.control("OK", "BUTTON", "notepad"), fake)
assert standin.objectEvent(button, "gainFocus", fake) == 1
# The model is told that self is the control, and a check of the program is sent back: the class decides it.
assert "self is the control this method belongs to: a button in the program notepad" in codeplan.question(pieces[0])
assert "the class of the control and the key it runs on" in codeplan._system(pieces[0])
assert any("Do not check the program" in p for p in codeplan.problems(pieces[0], "if self.appModule.appName == 'notepad':\n\tui.message(self.name)"))
# An event of a class of NVDA's controls that takes a next handler, or does not call NVDA's own, is refused by the check.
wrong = source.replace("def event_gainFocus(self):", "def event_gainFocus(self, obj, nextHandler):")
assert any("no next handler" in p for p in microaddons.check(wrong)), microaddons.check(wrong)
wrong = source.replace("\t\tsuper().event_gainFocus()\n", "")
assert any("must call super().event_gainFocus()" in p for p in microaddons.check(wrong)), microaddons.check(wrong)
# --- An app module: made as a global plugin whose pieces act only in that program ---
for said, program in (("Write an app module for Notepad that says the name of the focused control when I press NVDA+shift+N, "
		"and beeps when a button gets the focus.", "notepad"), ("make an app module for audacity: beep when a slider gets "
		"the focus", "audacity"), ("an app module for this program that says hi with nvda+shift+h", "notepad"),
		("an app module for microsoft word: say the word count with nvda+shift+w", "winword")):
	pieces, why = read(said)
	assert pieces and all(p.program == program and p.appModule == program for p in pieces), (said, pieces, why)
	assert codeplan.limits(pieces)[0].startswith(f"It is made as a global plugin that acts only in {program}, not as an app "
		"module of its own"), codeplan.limits(pieces)
assert "where that is not audacity, it does nothing there" in codeplan.limits(read("make an app module for audacity: beep "
	"when a slider gets the focus")[0])[0]
assert "it does nothing there" not in codeplan.limits(read("an app module for notepad that beeps with nvda+shift+b")[0])[0]
for said, why, facts in (("make an app module that beeps", "which program it is for was not found", HERE),
		("an app module for this program that says hi with nvda+shift+h", "which program is in front is not known", ""),
		("an app module for notepad that says hi in firefox with nvda+shift+h", "a piece of it names another program", HERE),
		("an app module for notepad: when NVDA starts say hi", "NVDA starts the same in every program", HERE),
		("an app module for notepad: add an item to the tools menu that says hi", "NVDA's menu is the same", HERE)):
	pieces, found = read(said, facts=facts)
	assert not pieces and why in found, (said, found)
pieces, _why = read("Write an app module for Notepad that says hi when I press NVDA+shift+H, and beeps when a button gets the focus.")
codeplan.name(pieces)
for piece in pieces:
	piece.body, piece.imports = codeplan.plainBody(piece.action)
source = codeplan.assemble(pieces)
assert microaddons.check(source) == [] and "It works only in: notepad." in microaddons.describe(source), source
fake = standin.Fake(focus=standin.control(app="notepad"))
plugin = standin.load(source, fake)
assert standin.press(plugin, source, "NVDA+shift+h", fake) and fake.said == ["hi"]
assert standin.event(plugin, "gainFocus", standin.control("OK", "BUTTON", "notepad"), fake) == 1 and fake.beeps == [880]
fake = standin.Fake(focus=standin.control(app="chrome"))
plugin = standin.load(source, fake)
assert standin.press(plugin, source, "NVDA+shift+h", fake) and fake.said == [] and fake.sent == ["NVDA+shift+h"]
assert standin.event(plugin, "gainFocus", standin.control("OK", "BUTTON", "chrome"), fake) == 1 and fake.beeps == []
# Only a braille display is still written whole, and said so.
pieces, why = read("write a braille display driver for my display")
assert not pieces and "braille display" in why, why
# A class of the plugin's own with no base (as the fixes add-on has) keeps the plugin's rule.
assert microaddons.check("import globalPluginHandler\n\n\nclass Mixin:\n\tdef event_gainFocus(self, obj, nextHandler):\n"
	"\t\tnextHandler()\n\n\nclass GlobalPlugin(Mixin, globalPluginHandler.GlobalPlugin):\n\tpass\n") == []
pieces, why = read("say hi in this program when I press nvda+shift+h", facts="")
assert not pieces and "not known" in why, why
assert codeplan.gestureOf("press NVDA plus shift plus F5 to read") == "kb:NVDA+shift+f5"
assert codeplan.gestureOf("alt text") == "" and codeplan.gestureOf("make nvda a bit louder") == ""
assert codeplan.gestureOf("control alt page up") == "kb:control+alt+pageUp"

# --- What plain code writes, and the add-on put together ---

assert codeplan.plainBody("beep") == ("tones.beep(880, 80)", {"tones"})
assert codeplan.plainBody("play a high beep")[0] == "tones.beep(1200, 80)"
assert codeplan.plainBody("say heading") == ("ui.message('heading')", {"ui"})
assert codeplan.plainBody("beep and say 'checked'")[0] == "tones.beep(880, 80)\nui.message('checked')"
# A word that names something that has a value is no fixed sentence: a model writes it.
assert codeplan.plainBody("say the time") == ("", set()) and codeplan.plainBody("say time") == ("", set())


def Fake(app="firefox"):
	"""Stand-ins for NVDA's modules (tests/addonstandin.py), with the focus in a program."""
	return standin.Fake(focus=standin.control(app=app))


def run(source, fake):
	return standin.load(source, fake)


pieces, _why = read("make an addon that beeps whenever I land on a link, says heading when a heading gets focus, "
	"says hello with nvda+shift+h, and only works in firefox")
codeplan.chooseKeys(pieces)
codeplan.name(pieces)
for piece in pieces:
	piece.body, piece.imports = codeplan.plainBody(piece.action)
source = codeplan.assemble(pieces)
assert microaddons.check(source) == [], microaddons.check(source)
# Two pieces that wait for the same event share one method, each in a try of its own; NVDA is passed the event once.
assert source.count("def event_gainFocus") == 1 and source.count("try:") == 2, source
assert "script_sayHello" in source and "gesture='kb:NVDA+shift+h'" in source
# What checking the code says in words, for the user who cannot read code, names the program it is limited to.
assert "It works only in: firefox." in microaddons.describe(source), microaddons.describe(source)
fake = Fake("firefox")
plugin = run(source, fake)
calls = []
link = types.SimpleNamespace(role="LINK", appModule=types.SimpleNamespace(appName="firefox"))
plugin.event_gainFocus(link, lambda: calls.append(1))
heading = types.SimpleNamespace(role="HEADING", appModule=types.SimpleNamespace(appName="firefox"))
plugin.event_gainFocus(heading, lambda: calls.append(2))
plugin.script_sayHello(types.SimpleNamespace(send=lambda: fake.sent.append("key")))
assert fake.beeps == [880] and fake.said == ["heading", "hello"] and calls == [1, 2] and fake.sent == [], (fake.beeps, fake.said)
# In another program nothing happens: the key goes to that program, and NVDA still gets the event.
fake = Fake("chrome")
plugin = run(source, fake)
plugin.event_gainFocus(types.SimpleNamespace(role="LINK", appModule=types.SimpleNamespace(appName="chrome")), lambda: calls.append(3))
plugin.script_sayHello(types.SimpleNamespace(send=lambda: fake.sent.append("key")))
assert fake.beeps == [] and fake.said == [] and fake.sent == ["key"] and calls[-1] == 3
# A piece whose lines fail does not stop NVDA, nor the other pieces of the same event.
pieces[0].body = "tones.beep(obj.missing, 80)"
plugin = run(codeplan.assemble(pieces), Fake("firefox"))
plugin.event_gainFocus(link, lambda: calls.append(4))
assert calls[-1] == 4
# What the add-on cannot do, said before it is turned on.
assert any("browse mode" in line for line in codeplan.limits(pieces))
# "Gets checked" is only when it is now checked, not when it is unchecked.
pieces, _why = read("say checked when a checkbox gets checked")
codeplan.name(pieces)
pieces[0].body, pieces[0].imports = codeplan.plainBody(pieces[0].action)
source = codeplan.assemble(pieces)
fake = Fake("notepad")
plugin = run(source, fake)
assert standin.event(plugin, "stateChange", standin.control("Bold", "CHECKBOX", states=["CHECKED"]), fake) == 1
assert standin.event(plugin, "stateChange", standin.control("Bold", "CHECKBOX"), fake) == 1
assert fake.said == ["checked"], fake.said
pieces, _why = read("say unchecked when a check box gets unchecked")
assert pieces[0].state == ("CHECKED", False) and "no longer checked" in pieces[0].when(), pieces

# A title NVDA's objects do not have, as the real model wrote it on 2026-11-19, is corrected by plain code, in a piece
# and in an add-on written as one piece.
assert microaddons.fixNames("ui.message(obj.appModule.windowTitle)") == "ui.message(api.getForegroundObject().name)"
assert microaddons.fixNames("title = api.getForegroundObject().title") == "title = api.getForegroundObject().name"
assert microaddons.fixNames("self.title = 1") == "self.title = 1"
# As Qwen2.5 Coder 1.5B wrote them on 2026-11-19: a kind of control with an underscore NVDA does not write, and now on
# the module datetime. A kind NVDA writes with an underscore, and datetime imported from the module, stay.
assert microaddons.fixNames("controlTypes.Role.PROGRESS_BAR") == "controlTypes.Role.PROGRESSBAR"
assert microaddons.fixNames("controlTypes.Role.BUSY_INDICATOR") == "controlTypes.Role.BUSY_INDICATOR"
assert microaddons.fixNames("ui.message(datetime.now().strftime('%H'))") == "ui.message(datetime.datetime.now().strftime('%H'))"
assert microaddons.fixNames("datetime.datetime.now()") == "datetime.datetime.now()"
assert microaddons.fixNames("from datetime import datetime\nx = datetime.now()").endswith("x = datetime.now()")
# Typing a character is something that happens by itself, also for the add-on written as one piece; pressing a named
# key is not.
assert microaddons._wantsEvent("Each time I type a character, beep.") and not microaddons._wantsEvent("say hi when I press NVDA+x")
tidied = microaddons.tidy(microaddons.EXAMPLE_KEY.replace("obj.name or", "obj.appModule.windowTitle or"), "say the title on NVDA+shift+f9")
assert "api.getForegroundObject().name" in tidied and "windowTitle" not in tidied, tidied

# --- The lines a model writes for one piece ---

body, imports = codeplan.bodyOf("```python\nimport time\nui.message(time.strftime('%H:%M'))\n```")
assert body == "ui.message(time.strftime('%H:%M'))" and imports == {"time"}, (body, imports)
# A model that writes the whole method, or the whole add-on, anyway: its first method's lines are taken.
whole = ("```python\nimport globalPluginHandler\nimport ui\nfrom scriptHandler import script\n\nclass GlobalPlugin(globalPluginHandler.GlobalPlugin):\n"
	"\t@script(description='x', gesture='kb:NVDA+alt+t')\n\tdef script_sayTime(self, gesture):\n\t\timport time\n"
	"\t\tui.message(time.strftime('%H:%M'))\n```")
body, imports = codeplan.bodyOf(whole)
assert body == "ui.message(time.strftime('%H:%M'))" and imports == {"time"}, (body, imports)
# Lines written indented, as they stand in the method: how Qwen3.5 9B answered on 2026-11-19. Taking the first line's
# indentation alone made every answer a syntax error the model could not correct.
body, _imports = codeplan.bodyOf("```python\n\ttitle = api.getForegroundObject().title\n\tui.message(title)\n```")
assert body == "title = api.getForegroundObject().title\nui.message(title)", repr(body)
body, _imports = codeplan.bodyOf("title = x\n\tui.message(title)")
assert body == "title = x\nui.message(title)", repr(body)
body, _imports = codeplan.bodyOf("```python\n\tif x:\n\t\ty()\n```")
assert body == "if x:\n\ty()", repr(body)
body, _imports = codeplan.bodyOf("```python\ndef event_gainFocus(self, obj, nextHandler):\n    ui.message(obj.name)\n    nextHandler()\n```")
assert body == "ui.message(obj.name)", body
# A "pass" the lines need stays, as Qwen3.5 9B wrote a timer's lines on 2026-11-25; a placeholder "pass" goes.
body, imports = codeplan.bodyOf("```python\ntry:\n    import time\n    ui.message(time.strftime('%H:%M'))\nexcept Exception:\n    pass\n```")
assert body == "try:\n    ui.message(time.strftime('%H:%M'))\nexcept Exception:\n    pass" and imports == {"time"}, repr(body)
assert codeplan.bodyOf("```python\npass\nui.message('x')\n```")[0] == "ui.message('x')"
piece = codeplan.Piece("key", "x", "say the time", gesture="kb:NVDA+alt+t")
codeplan.name([piece])
assert codeplan.problems(piece, "ui.message(time.strftime('%H:%M'))") == []
assert any("not allowed" in p for p in codeplan.problems(piece, "exec('x')"))
assert any("program" in p for p in codeplan.problems(piece, "if api.getFocusObject().appModule.appName == 'x':\n\tpass"))
assert codeplan.problems(piece, "")


class FakeLLM:
	"""A scripted model: texts for what it writes, verdicts for its reviews. Every question is kept."""

	def __init__(self, texts, verdicts=()):
		self.texts, self.verdicts, self.calls = list(texts), list(verdicts), []

	def text(self, role, system, user, **options):
		self.calls.append((role, system, user))
		return self.texts.pop(0)

	def json(self, role, system, user, schema, **options):
		self.calls.append((role, system, user))
		return self.verdicts.pop(0) if self.verdicts else {"ok": True, "problem": ""}


params = policy.select({"complexity": "complex", "needs_code": True})
folder = tempfile.mkdtemp()
try:
	task = taskModule.Task("write an add-on")
	task.sheet = worksheet.Sheet(folder, task.request)
	llm = FakeLLM([
		"```python\nui.message(time.strftime('%H:%M'))\n```",
		"```python\nexec('x')\n```", "```python\nui.message(api.getFocusObject().name or 'no name')\n```",
	])
	purpose = ("write an add-on that says the time with nvda+alt+t, beeps when a link gets the focus, and says the name of "
		"the focused control with nvda+shift+n")
	source = codeplan.write(llm, task, purpose, HERE, "WHOLE NOTES", params, CODER, VISION,
		notesFor=lambda words: f"notes for: {words}", sheet=task.sheet)
	assert microaddons.check(source) == [], source
	writes = [call for call in llm.calls if call[0] == CODER]
	reviews = [call for call in llm.calls if call[0] == VISION]
	# The beep was written by plain code: the model wrote two pieces, one of them twice.
	assert len(writes) == 3 and len(reviews) == 2, llm.calls
	first = writes[0][2]
	# A piece is given its own words, its own method and its own notes, and nothing of the other pieces.
	assert "say the time" in first and "kb:NVDA+alt+t" in first and "notes for: say the time" in first
	assert "link" not in first and "focused control" not in first and "WHOLE NOTES" not in first, first
	assert writes[0][1].startswith("You write the lines inside one method")
	# Who the add-on is for comes with every piece, as with every add-on (prompts.coding).
	assert "blind" in writes[0][1]
	# A piece that fails its check is sent back alone, with what is wrong.
	assert "exec() is not allowed" in writes[2][2] and "say the name of the focused control" in writes[2][2]
	# The work sheet holds the plan of the pieces, each piece's question word for word, and the whole add-on.
	text = open(task.sheet.path, encoding="utf-8").read()
	assert "## The add-on, piece by piece" in text and "## Piece 1: the key NVDA+alt+t" in text, text
	assert first.splitlines()[0] in text and "Written by plain code" in text and "## The whole add-on" in text
	assert os.path.isfile(task.sheet.path)
	task.sheet.close()
	assert not os.path.exists(task.sheet.path) and os.listdir(folder) == []
	# What plain code cannot read into pieces is written as one piece, as before, and the user is told why.
	task = taskModule.Task("write an add-on")
	one = "```python\n" + microaddons.EXAMPLE_KEY + "```"
	llm = FakeLLM([one] * 10)
	try:
		codeplan.write(llm, task, "say the time every morning", HERE, "WHOLE NOTES", params, CODER, VISION)
	except ToolError:
		pass  # whether the one piece passes is microaddons.write's own business (tests/test_parts.py)
	assert "WHOLE NOTES" in llm.calls[0][2] and llm.calls[0][1].startswith("You write small add-ons")
	assert any("written as one piece" in text for _s, _k, text in task.log)
	# A piece that never passes: the add-on is written as one piece instead.
	task = taskModule.Task("write an add-on")
	llm = FakeLLM(["```python\nexec('x')\n```"] * (params.codeRepairs + 1) + [one])
	source = codeplan.write(llm, task, "say the time with nvda+alt+t", HERE, "", params, CODER, VISION)
	assert "script_sayName" in source and any(call[1].startswith("You write small add-ons") for call in llm.calls)
	# A fault the reviewer finds is sent back once; lines that pass every check are kept, and the doubt is kept for
	# the user.
	task = taskModule.Task("write an add-on")
	llm = FakeLLM(["```python\nui.message('x')\n```", "```python\nui.message('x')\n```"],
		[{"ok": False, "problem": "It says x, not the time."}, {"ok": False, "problem": "Still not the time."}])
	source = codeplan.write(llm, task, "say the time with nvda+alt+t", HERE, "", params._replace(codeReviews=1), CODER, VISION)
	assert "It says x, not the time." in llm.calls[2][2] and task.codeDoubt == "It says x, not the time.", (llm.calls, task.codeDoubt)
	# With one model for both jobs it is never called two.
	task = taskModule.Task("write an add-on")
	llm = FakeLLM(["```python\nui.message('x')\n```"], [{"ok": False, "problem": "Wrong."}])
	codeplan.write(llm, task, "say the time with nvda+alt+t", HERE, "", params._replace(oneModel=True, codeRepairs=0), CODER, VISION)
	said = " ".join(text for _s, _k, text in task.log)
	assert "reviewing model" not in said and "coder model" not in said and "The model read this piece again" in said, said

	# A timer written with a scripted model: its lines alone; lines that loop and wait, as Qwen2.5 Coder 1.5B wrote them on
	# 2026-11-25, are taken out of their loop by plain code, without being sent back; then the whole is checked again and
	# run against the stand-ins.
	task = taskModule.Task("write an add-on")
	task.sheet = worksheet.Sheet(folder, task.request)
	llm = FakeLLM(["```python\nimport time\nwhile True:\n    ui.message(time.strftime('%H:%M'))\n    time.sleep(300)\n```"])
	source = codeplan.write(llm, task, "write an add-on that says the time every 5 minutes", HERE, "", params, CODER, VISION,
		sheet=task.sheet)
	writes = [call for call in llm.calls if call[0] == CODER]
	assert len(writes) == 1 and writes[0][1].startswith("You write the lines inside one method"), llm.calls
	assert "the timer that runs it" in writes[0][1] and "every 5 minutes, counted from when the add-on starts" in writes[0][2]
	assert "while" not in source and "sleep" not in source, source
	assert microaddons.check(source) == [] and "def timer_sayTheTime(self):" in source, source
	assert any("each time NVDA starts" in line for line in task.codeLimits), task.codeLimits
	text = open(task.sheet.path, encoding="utf-8").read()
	assert "## Piece 1: every 5 minutes, counted from when the add-on starts" in text, text
	task.sheet.close()
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	assert fake.timers[0].fire() and len(fake.said) == 1 and ":" in fake.said[0], fake.said
	plugin.terminate()
	assert not fake.timers[0].running
	# NVDA's start, written with a scripted model: the lines of the one piece, then the whole run against the stand-ins.
	task = taskModule.Task("write an add-on")
	llm = FakeLLM(["```python\nui.message(datetime.datetime.now().strftime('%A'))\n```"])
	source = codeplan.write(llm, task, "when NVDA starts, say what day it is", HERE, "", params, CODER, VISION)
	writes = [call for call in llm.calls if call[0] == CODER]
	assert len(writes) == 1 and "once, each time NVDA has started" in writes[0][2] and "NVDA has just started" in writes[0][2]
	assert "def start_sayWhatDayIt(self):" in source and "import datetime" in source, source
	fake = standin.Fake()
	standin.load(source, fake)
	fake.started.notify()
	assert len(fake.said) == 1 and fake.said[0].endswith("day"), (fake.said, fake.errors)
	# An item of the Tools menu, written with a scripted model: the lines of the one piece, then chosen in the stand-in menu.
	task = taskModule.Task("write an add-on")
	llm = FakeLLM(["```python\nobj = api.getFocusObject()\nui.message(obj.name)\n```"])
	source = codeplan.write(llm, task, "add an item called Focus to the tools menu that says the name of the focused control",
		HERE, "", params, CODER, VISION)
	writes = [call for call in llm.calls if call[0] == CODER]
	assert len(writes) == 1 and "when the user chooses the item \"Focus\" in NVDA's Tools menu" in writes[0][2], writes
	assert "the item in NVDA's Tools menu that runs it" in writes[0][1]
	fake = standin.Fake(focus=standin.control("Save", "BUTTON"))
	standin.load(source, fake)
	assert fake.choose("Focus") and fake.runLater() == 1 and fake.said == ["Save"], (fake.said, source)
	# A settings panel, written with a scripted model: the panel by plain code without a model, the key's lines by the
	# model, told the field; then the user types a name in NVDA's settings and presses the key.
	task = taskModule.Task("write an add-on")
	task.sheet = worksheet.Sheet(folder, task.request)
	llm = FakeLLM(["```python\nname = config.conf['vcAddon_greeter']['name']\nui.message('Hello ' + name)\n```"])
	source = codeplan.write(llm, task, "add a settings panel with a field for my name, and say hello and my name with "
		"nvda+shift+h", HERE, "", params, CODER, VISION, sheet=task.sheet, name="greeter")
	writes = [call for call in llm.calls if call[0] == CODER]
	assert len(writes) == 1 and "config.conf['vcAddon_greeter']['name']" in writes[0][2], llm.calls
	assert microaddons.check(source) == [] and "title = 'Greeter'" in source, source
	text = open(task.sheet.path, encoding="utf-8").read()
	assert "Written by plain code, without a model." in text and "the field \"Name\" of the category \"Greeter\"" in text, text
	task.sheet.close()
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	panel = fake.categories[0]()
	panel.controls[0].SetValue("Josh")
	panel.onSave()
	assert standin.press(plugin, source, "NVDA+shift+h", fake) and fake.said == ["Hello Josh"], fake.said
	# A class of NVDA's controls, written with a scripted model: the model writes the lines of the event, with self as
	# the control, sent back once for checking the program; then a link in Firefox is made with the class.
	task = taskModule.Task("write an add-on")
	llm = FakeLLM(["```python\nif self.appModule.appName == 'chrome':\n    ui.message('link ahead')\n```",
		"```python\nui.message('link ahead ' + self.name)\n```"])
	source = codeplan.write(llm, task, "make an overlay class for links in firefox that says link ahead and the link's name "
		"whenever one gets the focus", HERE, "", params, CODER, VISION)
	writes = [call for call in llm.calls if call[0] == CODER]
	assert len(writes) == 2 and "self is the control this method belongs to: a link in the program firefox" in writes[0][2]
	assert "Do not check the program" in writes[1][2], writes[1][2]
	assert microaddons.check(source) == [] and "class LinkInFirefox(NVDAObject):" in source, source
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	link = standin.overlaid(plugin, standin.control("Home", "LINK", "firefox"), fake)
	assert standin.objectEvent(link, "gainFocus", fake) == 1 and fake.said == ["link ahead Home"], fake.said

	# --- Names NVDA does not have, as Qwen3 14B wrote them on 2026-12-01 (tests/live_codeplan.py, VC_SET=frames2): plain
	# code writes the names NVDA 2026.3.1 has (controlTypes/role.py, NVDAObjects/__init__.py _get_states, api.py
	# getClipData and getForegroundObject), and a name nothing defines is sent back ---
	for wrote, right in (
			("if self.role == controlTypes.Role.checkBox:", "if self.role == controlTypes.Role.CHECKBOX:"),
			("x = controlTypes.Role.CHECK_BOX", "x = controlTypes.Role.CHECKBOX"),
			("if controlTypes.State.CHECKED in self.state:", "if controlTypes.State.CHECKED in self.states:"),
			("if controlTypes.State.CHECKED not in api.getFocusObject().state:",
				"if controlTypes.State.CHECKED not in api.getFocusObject().states:"),
			("text = api.getClipBoardText()", "text = api.getClipData()"),
			("text = clipboard.getClipboardData()", "text = api.getClipData()"),
			("ui.message(api.getClipboard())", "ui.message(api.getClipData())"),
			("if obj and obj.window:\n    ui.message(obj.window.name)",
				"if obj and api.getForegroundObject():\n    ui.message(api.getForegroundObject().name)"),
			("ui.message(api.getFocusObject().window.title)", "ui.message(api.getForegroundObject().name)")):
		assert microaddons.fixNames(wrote) == right, (wrote, microaddons.fixNames(wrote))
	# The same names as Qwen3.5 4B, and Qwen3 14B a second time, wrote them on 2026-12-01 (VC_SET=frames2): a state compared
	# with a word or tested as a bit, aria-label for the name (NVDAObjects have no ariaLabel), a window NVDA's api does not
	# get, the clipboard's text used as if it were an object (api.getClipData() gives the text), and the old ROLE_ names,
	# which NVDA 2026.3.1 keeps only as deprecated aliases and asks add-ons to write as Role (controlTypes/deprecatedAliases.py).
	for wrote, right in (
			("if self.state == \"checked\":", "if controlTypes.State.CHECKED in self.states:"),
			("if obj.state != 'pressed':", "if controlTypes.State.PRESSED not in obj.states:"),
			("if self.state == 'unchecked':", "if controlTypes.State.CHECKED not in self.states:"),
			("if self.state & controlTypes.State.CHECKED:", "if controlTypes.State.CHECKED in self.states:"),
			("if controlTypes.State.SELECTED & obj.states:", "if controlTypes.State.SELECTED in obj.states:"),
			("name = self.ariaLabel", "name = self.name"),
			("window = api.getActiveWindow()", "window = api.getForegroundObject()"),
			("clipData = api.getClipData()\nif clipData and clipData.get('text'):\n    text = clipData['text']",
				"clipData = api.getClipData()\nif clipData and clipData:\n    text = clipData"),
			("clipboard = api.getClipData()\ntext = clipboard.getData()", "clipboard = api.getClipData()\ntext = clipboard"),
			("if window.role == controlTypes.ROLE_WINDOW:", "if window.role == controlTypes.Role.WINDOW:"),
			("if controlTypes.STATE_CHECKED in obj.states:", "if controlTypes.State.CHECKED in obj.states:"),
			# A control's name and value are not called (Qwen3.5 4B kept focusObj.name() in a repair on 2026-12-01, the very
			# line NVDA said was "'str' object is not callable").
			("name = focusObj.name()", "name = focusObj.name"), ("ui.message(api.getFocusObject().value())",
				"ui.message(api.getFocusObject().value)"),
			# Qwen3.5 9B and the smallest pair, on the corrected code (2026-12-01, the last runs): Role without its module, the
			# clipboard's text asked for its text in one go, a state kept and compared, a kind looked for inside a role, ui's
			# speak (NVDA's ui has message, ui.py), and a control's checked (NVDAObjects have none: states).
			("if obj.role == Role.LINK:", "if obj.role == controlTypes.Role.LINK:"),
			("if State.CHECKED in obj.states:", "if controlTypes.State.CHECKED in obj.states:"),
			("text = api.getClipData().getText()", "text = api.getClipData()"),
			("text = api.getClipData()['text']", "text = api.getClipData()"),
			("state = self.state\nif state == controlTypes.State.CHECKED:",
				"state = self.states\nif controlTypes.State.CHECKED in state:"),
			("if self.state != controlTypes.State.CHECKED:", "if controlTypes.State.CHECKED not in self.states:"),
			("if controlTypes.Role.CHECKBOX in self.role:", "if self.role == controlTypes.Role.CHECKBOX:"),
			("ui.speak(api.getClipData())", "ui.message(api.getClipData())"),
			("ui.message('checked' if self.checked else 'not checked')",
				"ui.message('checked' if (controlTypes.State.CHECKED in self.states) else 'not checked')")):
		assert microaddons.fixNames(wrote) == right, (wrote, microaddons.fixNames(wrote))
	# What NVDA does have, and what the lines make themselves, is left as it is.
	for kept in ("if self.role == controlTypes.Role.CHECKBOX:", "if controlTypes.State.CHECKED in obj.states:",
			"ui.message(api.getClipData())", "ui.message(obj.windowText)", "ui.message(str(obj.windowHandle))",
			"clipboard = api.getClipData()\nui.message(clipboard.strip())", "x = controlTypes.Role.SomethingNVDAHasNot",
			"self.window = wx.Frame(None)\nself.window.Show()", "state = obj.states\nui.message(str(len(state)))",
			"settings = {'text': 1}\nui.message(str(settings.get('text')))", "x = controlTypes.ROLE_NOTHINGNVDAHAS",
			"self.state = 0\nif self.state == 1:", "ui.message(api.getForegroundObject().name)",
			"def name(self):\n\treturn 'x'\nui.message(self.name())",
			"from controlTypes import Role\nif obj.role == Role.LINK:", "x = myRole.LINK", "self.checked = True",
			"ui.message(str(obj.hasFocus))"):
		assert microaddons.fixNames(kept) == kept, (kept, microaddons.fixNames(kept))
	# A word that is no state of NVDA's is never made one.
	assert "State." not in microaddons.fixNames("if self.state == 'happy':")
	assert codeplan.undefinedNames("import ui\n\ndef f(obj, ch=None, **kw):\n\tnames = [c.name for c in obj.children]\n"
		"\tui.message(str(len(names)) + ch + str(kw) + str(len(set())))\n") == []
	found = codeplan.undefinedNames("import ui\n\ndef f():\n\tui.message(pyperclip.paste())\n")
	assert len(found) == 1 and "pyperclip, which nothing defines" in found[0], found
	# Read with ast and Python's own rules of scope, since NVDA's Python has no symtable (VisionClaw 1.23.0 and 1.23.1
	# imported it, and NVDA loaded none of VisionClaw). NVDA's _ is no unknown name; a class's own name is not seen from
	# its methods; a global set in one function is seen in another; a name of one function is not seen in another.
	for source, names in (("import ui\nui.message(_('Hello'))\n", []),
			("class C:\n\tx = 1\n\tdef f(self):\n\t\treturn x\n", ["x"]),
			("def a():\n\tglobal count\n\tcount = 0\ndef b():\n\treturn count\n", []),
			("def a():\n\ty = 1\ndef b():\n\treturn y\n", ["y"]),
			("def outer():\n\tz = 1\n\tdef inner():\n\t\treturn z\n\treturn inner\n", []),
			("def f():\n\tif (n := 3):\n\t\treturn [w for w in range(n)]\n", []),
			("f = lambda q, r=s: q + r\n", ["s"]), ("from wx import *\nFrame(None)\n", []),
			("class C(Base):\n\tpass\n", ["Base"]), ("try:\n\tpass\nexcept Exception as e:\n\tprint(e)\n", [])):
		found = codeplan.undefinedNames(source)
		assert [line.split()[3].rstrip(",") for line in found] == names, (source, found)
	assert "symtable" not in open(codeplan.__file__, encoding="utf-8").read().split('"""', 1)[0]
	# Whole pieces with the 14B's own answers: corrected by plain code, they do what was asked.
	task = taskModule.Task("write an add-on")
	llm = FakeLLM(["```python\nif controlTypes.State.CHECKED in self.state:\n    ui.message('Checked')\nelse:\n"
		"    ui.message('Not checked')\n```",
		"```python\nif self.role == controlTypes.Role.checkBox and self.hasFocus:\n"
		"    ui.message(f'The name has {len(self.name)} letters.')\n```"])
	source = codeplan.write(llm, task, "Make an overlay class for check boxes: when one gets the focus, say checked or not "
		"checked, and when I press NVDA+shift+K, say how many letters its name has.", HERE, "", params, CODER, VISION)
	assert len([call for call in llm.calls if call[0] == CODER]) == 2 and "Role.CHECKBOX and self.hasFocus" in source, source
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	box = standin.overlaid(plugin, standin.control("Bold", "CHECKBOX", states=["CHECKED"]), fake)
	assert standin.objectEvent(box, "gainFocus", fake) == 1 and fake.said == ["Checked"], fake.said
	assert standin.press(box, source, "NVDA+shift+k", fake) and fake.said[-1] == "The name has 4 letters.", fake.said
	for request, answer, run in (
			("When I start NVDA, say how many characters are on the clipboard.",
				"text = clipboard.getClipboardData()\nui.message(f'{len(text)} characters on clipboard.')",
				lambda fake, plugin: fake.started.notify()),
			("Add an item to the NVDA menu that reads out what is on the clipboard.",
				"text = api.getClipBoardText()\nui.message('Clipboard content: ' + text)",
				lambda fake, plugin: (fake.choose(fake.toolsMenu.items[0].label), fake.runLater())),
			("In 2 minutes, say the title of the window in front.",
				"obj = api.getFocusObject()\nif obj and obj.window:\n    ui.message(obj.window.name)\nelse:\n"
				"    ui.message('No window title')", lambda fake, plugin: fake.timers[0].fire())):
		task = taskModule.Task("write an add-on")
		llm = FakeLLM([f"```python\n{answer}\n```"])
		source = codeplan.write(llm, task, request, HERE, "", params, CODER, VISION)
		assert len([call for call in llm.calls if call[0] == CODER]) == 1 and microaddons.check(source) == [], (request, source)
		fake = standin.Fake()
		plugin = standin.load(source, fake)
		run(fake, plugin)
		assert fake.said in (["14 characters on clipboard."], ["Clipboard content: clipboard text"], ["Inbox - Mail"]), (
			request, fake.said, fake.errors, source)
	# A beep nobody asked for is taken out of a piece's lines (Qwen3 14B added tones.beep(500, 200) after saying the time
	# every 5 minutes on 2026-12-01); a beep the words ask for, and one alone in a block, stay.
	assert codeplan.unaskedBeeps("now = time.strftime('%H:%M')\nui.message(now)\ntones.beep(500, 200)", "say the time") == (
		"now = time.strftime('%H:%M')\nui.message(now)")
	assert codeplan.unaskedBeeps("ui.message('x')\ntones.beep(500, 200)", "say x and beep") == "ui.message('x')\ntones.beep(500, 200)"
	assert codeplan.unaskedBeeps("if x:\n    tones.beep(500, 200)\nui.message('x')", "say x") == "if x:\n    tones.beep(500, 200)\nui.message('x')"
	assert codeplan.unaskedBeeps("tones.beep(500, 200)", "say x") == "tones.beep(500, 200)"
	task = taskModule.Task("write an add-on")
	llm = FakeLLM(["```python\ncurrent_time = datetime.datetime.now().strftime('%H:%M:%S')\n"
		"ui.message(f'Current time is {current_time}')\ntones.beep(500, 200)\n```"])
	source = codeplan.write(llm, task, "Write an add-on that says the time every 5 minutes.", HERE, "", params, CODER, VISION)
	assert "tones" not in source and "Current time is" in source, source
	fake = standin.Fake()
	standin.load(source, fake)
	assert fake.timers[0].fire() and fake.said[0].startswith("Current time is") and fake.beeps == [], (fake.said, fake.beeps)
	# A review that asks for what the frame does already is not sent back: Qwen3 14B, reviewing, said a timer's lines
	# "lack a timer or scheduling mechanism" and that a class's key "does not check if the target is a check box or if it
	# has focus" on 2026-12-01, and the writer then added a check of its own. A real fault is still sent back.
	for request, fault in (
			("Write an add-on that says the time every 5 minutes.",
				"The code lacks a timer or scheduling mechanism to run the method every 5 minutes."),
			("Make an overlay class for check boxes: when I press NVDA+shift+K, say how many letters its name has.",
				"The code does not check if the target is a check box or if it has focus, which are required conditions."),
			("When NVDA starts, say how many characters are on the clipboard.",
				"The code does not register the method with postNvdaStartup, so it never runs at startup."),
			("say the name of the focused control in notepad when I press nvda+shift+n",
				"The code does not check that the program is Notepad.")):
		task = taskModule.Task("write an add-on")
		llm = FakeLLM(["```python\nui.message(str(len(api.getClipData())))\n```"] * 3, [{"ok": False, "problem": fault}])
		codeplan.write(llm, task, request, HERE, "", params._replace(codeReviews=1), CODER, VISION)
		writes = [call for call in llm.calls if call[0] == CODER]
		assert len(writes) == 1 and task.codeDoubt == "", (request, len(writes), task.codeDoubt)
		assert any("does already" in text for _s, _k, text in task.log), task.log
	boxes = codeplan.read("Make an overlay class for check boxes: when one gets the focus, say checked or not checked")[0][0]
	timer = codeplan.read("Write an add-on that says the time every 5 minutes.")[0][0]
	for piece, fault in ((boxes, "It does not check whether the check box is checked; it always says checked."),
			(boxes, "It does not say checked or not checked."), (boxes, "The lines raise an error because self.state does not exist."),
			(timer, "It says x, not the time; the timer is fine."), (timer, "It does not say the time, only a beep.")):
		assert not codeplan.frameDoes(piece, fault), fault
	# "Is on a link" as well as "is a link" (Qwen3 14B, 2026-12-01, VC_SET=frames3).
	links = codeplan.read("Make an overlay class for links: when I press NVDA+shift+L, say its name in capital letters.")[0][0]
	assert codeplan.frameDoes(links, "The code does not check if the focus is on a link as required.")
	assert not codeplan.frameDoes(links, "It does not say the name in capital letters, only as it is.")
	# A check of the kind of control that a key, a timer, NVDA's start or a menu item does not ask for is sent back: Qwen3.5
	# 4B wrote controlTypes.Role(obj) == "textbox" around "say the value of the focused control" twice on 2026-12-01, and
	# the key then said nothing on a slider.
	value = codeplan.read("say the value of the focused control when I press nvda+shift+v")[0][0]
	slider = codeplan.read("say the value of the focused slider when I press nvda+shift+v")[0][0]
	codeplan.name([value])
	codeplan.name([slider])
	assert any("kind of control" in p for p in codeplan.problems(value,
		"obj = api.getFocusObject()\nif controlTypes.Role(obj) == 'textbox':\n    ui.message(obj.value)"))
	assert any("kind of control" in p for p in codeplan.problems(value,
		"obj = api.getFocusObject()\nif obj.role == controlTypes.Role.EDITABLETEXT:\n    ui.message(obj.value)"))
	assert codeplan.problems(value, "ui.message(api.getFocusObject().value)") == []
	assert codeplan.problems(slider, "obj = api.getFocusObject()\nif obj.role == controlTypes.Role.SLIDER:\n    ui.message(obj.value)") == []
	# The frame passes a key on in another program; Qwen3.5 4B, reviewing, took that for the lines' fault on 2026-12-01.
	vlc = codeplan.read("say the value of the focused control in vlc when I press nvda+shift+v")[0][0]
	fault = "The code re-sends the gesture when the condition fails, causing an infinite loop instead of exiting the script."
	assert codeplan.frameDoes(vlc, fault, "ui.message(api.getFocusObject().value)")
	assert not codeplan.frameDoes(vlc, fault, "gesture.send()\nui.message(api.getFocusObject().value)")
	task = taskModule.Task("write an add-on")
	llm = FakeLLM(["```python\nui.message('x')\n```"] * 3, [{"ok": False, "problem": "It says x, not the time; the timer is fine."}])
	codeplan.write(llm, task, "Write an add-on that says the time every 5 minutes.", HERE, "", params._replace(codeReviews=1),
		CODER, VISION)
	assert len([call for call in llm.calls if call[0] == CODER]) == 2, llm.calls
	# A name plain code cannot correct is sent back, in general words, and the next lines are kept.
	task = taskModule.Task("write an add-on")
	llm = FakeLLM(["```python\nui.message(pyperclip.paste())\n```", "```python\nui.message(api.getClipData())\n```"])
	source = codeplan.write(llm, task, "say what is on the clipboard with nvda+shift+x", HERE, "", params, CODER, VISION)
	writes = [call for call in llm.calls if call[0] == CODER]
	assert len(writes) == 2 and "pyperclip, which nothing defines" in writes[1][2] and "api.getClipData()" in source, writes

	# --- Correcting only the method where an add-on failed ---
	failing = ("import globalPluginHandler\nimport ui\nimport api\nfrom scriptHandler import script\n\n\n"
		"class GlobalPlugin(globalPluginHandler.GlobalPlugin):\n\n"
		"\t@script(description='Say the focus', gesture='kb:NVDA+shift+j')\n\tdef script_sayFocus(self, gesture):\n"
		"\t\tui.message(api.getFocus().name)\n\n\tdef event_gainFocus(self, obj, nextHandler):\n\t\tui.message(obj.name)\n"
		"\t\tnextHandler()\n")
	assert codeplan.methodAt(failing, 11) == (9, 11) and codeplan.methodAt(failing, 13) == (13, 15)
	task = taskModule.Task("fix")
	llm = FakeLLM(["```python\n@script(description='Say the focus', gesture='kb:NVDA+shift+j')\ndef script_sayFocus(self, gesture):\n"
		"    ui.message(api.getFocusObject().name)\n```"])
	fixed = codeplan.fixMethod(llm, task, "say the focus", failing, [
		"When it ran in NVDA, script_sayFocus failed with AttributeError: module 'api' has no attribute 'getFocus'. "
		"The failing line is line 11, in script_sayFocus: ui.message(api.getFocus().name)"], "", params, CODER, VISION)
	sent = llm.calls[0][2]
	assert "script_sayFocus" in sent and "event_gainFocus" not in sent, sent
	assert "api.getFocusObject().name" in fixed and "def event_gainFocus" in fixed and microaddons.check(fixed) == [], fixed
	# Two methods that failed, or the user's own words: the whole add-on is corrected, as before.
	task = taskModule.Task("fix")
	llm = FakeLLM(["```python\n" + failing.replace("getFocus()", "getFocusObject()") + "```"] * 4)
	codeplan.fixMethod(llm, task, "say the focus on NVDA+shift+j, and say the name when the focus moves", failing,
		["The user says: it should beep too."], "", params, CODER, VISION)
	assert llm.calls[0][1].startswith("You write small add-ons") and "event_gainFocus" in llm.calls[0][2]

	# --- A repair across several methods: each corrected alone, one at a time, checked, then the whole ---
	twoFailing = ("import globalPluginHandler\nimport ui\nimport api\nimport wx\nfrom scriptHandler import script\n\n\n"
		"class GlobalPlugin(globalPluginHandler.GlobalPlugin):\n\n"
		"\tdef __init__(self):\n\t\tsuper().__init__()\n\t\tself._timer_sayTheTime = wx.PyTimer(self.timer_sayTheTime)\n"
		"\t\tself._timer_sayTheTime.Start(300000)\n\n"
		"\t@script(description='Say the focus', gesture='kb:NVDA+shift+j')\n\tdef script_sayFocus(self, gesture):\n"
		"\t\tui.message(api.getFocus().name)\n\n"
		"\tdef timer_sayTheTime(self):\n\t\tui.message(time.strftime('%H:%M'))\n")
	errors = [
		"When it ran in NVDA, script_sayFocus failed with AttributeError: module 'api' has no attribute 'getFocus'. "
		"The failing line is line 15, in script_sayFocus: ui.message(api.getFocus().name)",
		"An object was asked for something it does not have.",
		"When it ran in NVDA, timer_sayTheTime failed with NameError: name 'time' is not defined."]
	groups = codeplan.failingMethods(twoFailing, errors)
	assert [key for key, _found in groups] == [("GlobalPlugin", "script_sayFocus"), ("GlobalPlugin", "timer_sayTheTime")], groups
	# A fact that names no method goes with each; the user's own words, or a line outside every method, are the whole.
	assert all("An object was asked for something it does not have." in found for _key, found in groups)
	assert codeplan.failingMethods(twoFailing, errors + ["The user says: it should beep too."]) is None
	assert codeplan.failingMethods(twoFailing, ["Something failed on line 2."]) is None
	task = taskModule.Task("fix")
	task.sheet = worksheet.Sheet(folder, task.request)
	llm = FakeLLM([
		"```python\n@script(description='Say the focus', gesture='kb:NVDA+shift+j')\ndef script_sayFocus(self, gesture):\n"
		"    ui.message(api.getFocusObject().name)\n```",
		# Renamed: sent back, with the method's name.
		"```python\ndef timer_time(self):\n    import time\n    ui.message(time.strftime('%H:%M'))\n```",
		"```python\ndef timer_sayTheTime(self):\n    ui.message(time.strftime('%H:%M'))\n```"])
	fixed = codeplan.fixMethod(llm, task, "say the focus on NVDA+shift+j, and the time every 5 minutes", twoFailing, errors,
		"", params, CODER, VISION, sheet=task.sheet)
	sent = [call[2] for call in llm.calls]
	assert len(sent) == 3 and all(call[1].startswith("You correct one method") for call in llm.calls), llm.calls
	# Each method alone, with its own problems and the fact about them; never the other method.
	assert "def script_sayFocus" in sent[0] and "timer_sayTheTime" not in sent[0] and "getFocus'" in sent[0]
	assert "def timer_sayTheTime" in sent[1] and "script_sayFocus" not in sent[1] and "name 'time'" in sent[1]
	assert "Keep the method's name: timer_sayTheTime." in sent[2], sent[2]
	assert "api.getFocusObject().name" in fixed and "def timer_sayTheTime(self):" in fixed and "import time" in fixed, fixed
	assert microaddons.check(fixed) == [] and fixed.count("def ") == 3, fixed
	assert any("correcting the 2 methods where it failed, one at a time" in text for _s, _k, text in task.log)
	text = open(task.sheet.path, encoding="utf-8").read()
	assert "## Correcting method 1 of 2: script_sayFocus" in text and "## Correcting method 2 of 2: timer_sayTheTime" in text
	task.sheet.close()
	fake = standin.Fake(focus=standin.control("Save", "BUTTON"))
	plugin = standin.load(fixed, fake)
	assert standin.press(plugin, fixed, "NVDA+shift+j", fake) and fake.timers[0].fire() and fake.said[0] == "Save", fake.said
	# What plain code corrects in a corrected method: the module of Python's own it uses is imported, and its lines are
	# indented with tabs, as the add-on is.
	assert "\n\t\tui.message(api.getFocusObject().name)\n" in fixed and fixed.startswith("import time\n"), fixed
	# An import the model wrote above the method goes to the top of the add-on, never into the class, where the method
	# could not see it (Qwen3.5 9B, 2026-11-25: the add-on then failed with NameError).
	task = taskModule.Task("fix")
	llm = FakeLLM([
		"```python\n@script(description='Say the focus', gesture='kb:NVDA+shift+j')\ndef script_sayFocus(self, gesture):\n"
		"\tui.message(api.getFocusObject().name)\n```",
		"```python\nimport time\n\ndef timer_sayTheTime(self):\n\tui.message(time.strftime('%H:%M'))\n```"])
	fixed = codeplan.fixMethod(llm, task, "say the focus on NVDA+shift+j, and the time every 5 minutes", twoFailing, errors,
		"", params, CODER, VISION)
	assert fixed.startswith("import time\n") and "\timport time" not in fixed and fixed.count("import time") == 1, fixed
	fake = standin.Fake()
	plugin = standin.load(fixed, fake)
	assert fake.timers[0].fire() and ":" in fake.said[0], fake.said
	# A method in a class of NVDA's controls is found and put back in its class.
	classFailing = ("import globalPluginHandler\nimport ui\nimport controlTypes\nfrom NVDAObjects import NVDAObject\n\n\n"
		"class LinkInFirefox(NVDAObject):\n\n\tdef event_gainFocus(self):\n\t\ttry:\n\t\t\tui.message(self.nme)\n"
		"\t\texcept Exception:\n\t\t\tpass\n\t\tsuper().event_gainFocus()\n\n\n"
		"class GlobalPlugin(globalPluginHandler.GlobalPlugin):\n\n\tdef chooseNVDAObjectOverlayClasses(self, obj, clsList):\n"
		"\t\tif obj.role == controlTypes.Role.LINK:\n\t\t\tclsList.insert(0, LinkInFirefox)\n")
	assert codeplan.failingMethods(classFailing, ["It says nothing: line 11 asks for self.nme."]) == [
		(("LinkInFirefox", "event_gainFocus"), ["It says nothing: line 11 asks for self.nme."])]
	# A method that cannot be corrected alone: the whole add-on is corrected, as before.
	task = taskModule.Task("fix")
	llm = FakeLLM(["```python\nnot code\n```"] * (params.codeRepairs + 1) + ["```python\n" + twoFailing.replace(
		"getFocus()", "getFocusObject()").replace("import wx\n", "import wx\nimport time\n") + "```"] * 4)
	codeplan.fixMethod(llm, task, "say the focus on NVDA+shift+j, and the time every 5 minutes", twoFailing, errors, "",
		params, CODER, VISION)
	assert any(call[1].startswith("You write small add-ons") for call in llm.calls), [call[1][:40] for call in llm.calls]
	# A call that failed for what it was given is kept and only corrected: Qwen3.5 4B, asked to correct tones.beep(880)
	# ("beep() missing 1 required positional argument"), put ui.message('button got focus') in its place on 2026-12-01,
	# and the button no longer beeped. Such a method is sent back; one that keeps the call is taken.
	beepFailing = ("import globalPluginHandler\nimport ui\nimport api\nimport tones\nimport controlTypes\n"
		"from scriptHandler import script\n\n\nclass GlobalPlugin(globalPluginHandler.GlobalPlugin):\n\n"
		"\t@script(description='Say the clipboard', gesture='kb:NVDA+shift+x')\n\tdef script_sayClipboard(self, gesture):\n"
		"\t\tui.message(api.getClipData())\n\n\tdef event_gainFocus(self, obj, nextHandler):\n"
		"\t\tif obj.role == controlTypes.Role.BUTTON:\n\t\t\ttones.beep(880)\n\t\tnextHandler()\n")
	beepError = ["When it ran in NVDA, event_gainFocus failed with TypeError: beep() missing 1 required positional argument: "
		"'length'. The failing line is line 17, in event_gainFocus: tones.beep(880)"]
	task = taskModule.Task("fix")
	llm = FakeLLM(["```python\ndef event_gainFocus(self, obj, nextHandler):\n    if obj.role == controlTypes.Role.BUTTON:\n"
		"        ui.message('button got focus')\n    nextHandler()\n```",
		"```python\ndef event_gainFocus(self, obj, nextHandler):\n    if obj.role == controlTypes.Role.BUTTON:\n"
		"        tones.beep(880, 80)\n    nextHandler()\n```"])
	fixed = codeplan.fixMethod(llm, task, "beep when a button gets the focus, and say the clipboard with NVDA+shift+X",
		beepFailing, beepError, "", params, CODER, VISION)
	assert len(llm.calls) == 2 and "no longer calls tones.beep" in llm.calls[1][2], [call[2][-300:] for call in llm.calls]
	assert "tones.beep(880, 80)" in fixed and "button got focus" not in fixed, fixed
	# A corrected method gets what plain code corrects in a piece's lines, a kind of control written as a word included:
	# Qwen3.5 4B's own answer to the third repair of 2026-12-01 (tests/live_codeplan.py, VC_SET=frames3).
	nameFailing = ("import globalPluginHandler\nimport ui\nimport api\nimport controlTypes\nfrom scriptHandler import script\n\n\n"
		"class GlobalPlugin(globalPluginHandler.GlobalPlugin):\n\n"
		"\t@script(description='Say the name in capital letters', gesture='kb:NVDA+shift+u')\n"
		"\tdef script_sayNameInCapitals(self, gesture):\n\t\tui.message(api.getFocusObject().name().upper())\n\n"
		"\tdef event_gainFocus(self, obj, nextHandler):\n\t\tif obj.role == Role.LINK:\n\t\t\tui.message('link')\n"
		"\t\tnextHandler()\n")
	task = taskModule.Task("fix")
	llm = FakeLLM(["```python\ndef script_sayNameInCapitals(self, gesture):\n    focusObj = api.getFocusObject()\n"
		"    name = focusObj.name()\n    ui.message(name.upper())\n```",
		"```python\ndef event_gainFocus(self, obj, nextHandler):\n    if obj.role == \"Link\":\n        ui.message(\"LINK\")\n"
		"    nextHandler()\n```"])
	fixed = codeplan.fixMethod(llm, task, "say the name in capital letters with NVDA+shift+U, and say link when a link gets the "
		"focus", nameFailing, ["When it ran in NVDA, script_sayNameInCapitals failed with TypeError: 'str' object is not "
		"callable. The failing line is line 12, in script_sayNameInCapitals: ui.message(api.getFocusObject().name().upper())",
		"When it ran in NVDA, event_gainFocus failed with NameError: name 'Role' is not defined. The failing line is line 15, "
		"in event_gainFocus: if obj.role == Role.LINK:"], "", params, CODER, VISION)
	assert "name = focusObj.name\n" in fixed and "obj.role == controlTypes.Role.LINK" in fixed, fixed
	# Role imported from a module NVDA does not have, as Qwen3.5 9B answered the same repair on 2026-12-01: the import is
	# left out (Role and State come from controlTypes alone, controlTypes/__init__.py of NVDA 2026.3.1), and Role is
	# written with its module.
	task = taskModule.Task("fix")
	llm = FakeLLM(["```python\n@script(description='Say the name in capital letters', gesture='kb:NVDA+shift+u')\n"
		"def script_sayNameInCapitals(self, gesture):\n    ui.message(api.getFocusObject().name.upper())\n```",
		"```python\nfrom NVDAObjects.IA2 import Role\n\ndef event_gainFocus(self, obj, nextHandler):\n    if obj.role == Role.LINK:\n"
		"        ui.message(\"LINK\")\n    nextHandler()\n```"])
	nineB = codeplan.fixMethod(llm, task, "say the name in capital letters with NVDA+shift+U, and say link when a link gets the "
		"focus", nameFailing, ["When it ran in NVDA, script_sayNameInCapitals failed with TypeError: 'str' object is not "
		"callable. The failing line is line 12, in script_sayNameInCapitals: ui.message(api.getFocusObject().name().upper())",
		"When it ran in NVDA, event_gainFocus failed with NameError: name 'Role' is not defined. The failing line is line 15, "
		"in event_gainFocus: if obj.role == Role.LINK:"], "", params, CODER, VISION)
	assert "IA2" not in nineB and "obj.role == controlTypes.Role.LINK" in nineB, nineB
	fake = standin.Fake(focus=standin.control("Save", "BUTTON"))
	plugin = standin.load(nineB, fake)
	assert standin.event(plugin, "gainFocus", standin.control("Home", "LINK"), fake) == 1 and fake.said == ["LINK"], fake.said
	# An answer without the method's @script line keeps the method's own: without it the key would be gone (found on
	# 2026-12-01 while this test was written).
	assert "@script(description='Say the name in capital letters', gesture='kb:NVDA+shift+u')\n\tdef script_sayNameInCapitals" in fixed, fixed
	fake = standin.Fake(focus=standin.control("Save", "BUTTON"))
	plugin = standin.load(fixed, fake)
	assert standin.press(plugin, fixed, "NVDA+shift+u", fake) and fake.said == ["SAVE"], fake.said
	assert standin.event(plugin, "gainFocus", standin.control("Home", "LINK"), fake) == 1 and fake.said[-1] == "LINK", fake.said

	# --- The fourth frame cases of 2026-12-01 (tests/live_codeplan.py, VC_SET=frames4), with Qwen3.5 9B, Qwen3.5 4B writing
	# and the 9B reviewing, and Qwen2.5 Coder 1.5B writing and Qwen3.5 2B reviewing: what plain code corrects, each with the
	# models' own lines ---
	# A state asked of a control as if it were an attribute or a method of its own: NVDA's controls have none of these, only
	# their states (NVDAObjects/__init__.py of NVDA 2026.3.1, _get_states). The 4B wrote obj.expanded and
	# control.isCheckState(). A state under a kind NVDA does not have, and a kind of control without Role: the 9B wrote
	# focus.states & controlTypes.TreeNodeState.Expanded and focus.role == controlTypes.Window (controlTypes/__init__.py has
	# Role and State). A control's place in its list: NVDA's controls have no position, their place is positionInfo's
	# indexInGroup, counted from 1 (IAccessible/__init__.py); the 9B wrote str(obj.position).
	for wrote, right in (
			("if obj.expanded:", "if (controlTypes.State.EXPANDED in obj.states):"),
			("if control and control.isCheckState():", "if control and (controlTypes.State.CHECKED in control.states):"),
			("if obj.isChecked():", "if (controlTypes.State.CHECKED in obj.states):"),
			("ui.message('on' if self.isPressed else 'off')",
				"ui.message('on' if (controlTypes.State.PRESSED in self.states) else 'off')"),
			("if focus.states & controlTypes.TreeNodeState.Expanded:", "if controlTypes.State.EXPANDED in focus.states:"),
			("if focus.role == controlTypes.Window:", "if focus.role == controlTypes.Role.WINDOW:"),
			("x = (controlTypes.CheckBox, controlTypes.Checkbox)", "x = (controlTypes.Role.CHECKBOX, controlTypes.Role.CHECKBOX)"),
			("ui.message('Position: ' + str(obj.position))",
				"ui.message('Position: ' + str(obj.positionInfo.get('indexInGroup')))")):
		assert microaddons.fixNames(wrote) == right, (wrote, microaddons.fixNames(wrote))
	# What NVDA has, or the lines make themselves, stays: a text range's isCollapsed, an Excel sheet's index, the
	# submodule controlTypes.role, a state the add-on keeps of its own.
	for kept in ("self.expanded = True\nif self.expanded:", "if info.isCollapsed:", "if obj.hasFocus:", "n = sheet.index",
			"x = controlTypes.OutputReason.FOCUS", "if obj.role == controlTypes.Role.WINDOW:", "x = controlTypes.role.Role.LINK",
			"if position > 2:", "x = controlTypes.State.EXPANDED", "obj.parent.children.index(obj)"):
		assert microaddons.fixNames(kept) == kept, (kept, microaddons.fixNames(kept))
	# What is left of controlTypes that NVDA's controlTypes does not have is sent back, and so is controlTypes.Role itself
	# compared with something (the 9B wrote controlTypes.Role in (controlTypes.CheckBox, controlTypes.Checkbox) for "say
	# whether the focused control is checked").
	found = codeplan.missingNames("import controlTypes\nx = controlTypes.Checkered\n")
	assert len(found) == 1 and "controlTypes.Checkered" in found[0], found
	assert codeplan.missingNames("import controlTypes\nx = controlTypes.Role.LINK\ny = controlTypes.OutputReason.FOCUS\n"
		"z = controlTypes.ROLE_LINK\nw = controlTypes.role.Role\n") == []
	timer = codeplan.read("Every 10 minutes, say whether the focused control is checked.")[0][0]
	codeplan.name([timer])
	assert any("controlTypes.Role itself" in p for p in codeplan.problems(timer, "focus = api.getFocusObject()\n"
		"if focus and controlTypes.Role in (controlTypes.Role.CHECKBOX,):\n    ui.message('checked')")), codeplan.problems(
		timer, "focus = api.getFocusObject()\nif focus and controlTypes.Role in (controlTypes.Role.CHECKBOX,):\n    ui.message('checked')")
	assert any("controlTypes.Gadget" in p for p in codeplan.problems(timer, "ui.message(str(controlTypes.Gadget))"))
	# A state the lines look at that the piece's words do not name, where the words name another: all three wrote
	# controlTypes.State.CHECKED for "say pressed or not pressed" in a class of toggle buttons, and NVDA gives a toggle button
	# that is pressed the state PRESSED (UIA/__init__.py and IAccessibleHandler of NVDA 2026.3.1).
	toggle = codeplan.read("Make an overlay class for toggle buttons in Word: when one gets the focus, say pressed or not "
		"pressed, and when I press NVDA+shift+T, say how many words its name has.")[0]
	lines = "ui.message(\"pressed\" if controlTypes.State.CHECKED in self.states else \"not pressed\")"
	assert codeplan.namedState(toggle[0], lines) == lines.replace("CHECKED", "PRESSED"), codeplan.namedState(toggle[0], lines)
	checks = codeplan.read("Make an overlay class for check boxes: when one gets the focus, say checked or not checked")[0][0]
	assert codeplan.namedState(checks, lines) == lines
	both = "if controlTypes.State.EXPANDED in obj.states:\n    ui.message('expanded')\nelse:\n    ui.message('collapsed')"
	thunderbird = codeplan.read("Make an app module for Thunderbird: when I press NVDA+shift+E, say whether the focused control "
		"is expanded or collapsed, and when a list item gets selected, say its name and its position in the list.")[0]
	assert codeplan.namedState(thunderbird[0], both) == both
	assert codeplan.namedState(thunderbird[0], "ui.message(api.getFocusObject().name)") == "ui.message(api.getFocusObject().name)"
	task = taskModule.Task("write an add-on")
	llm = FakeLLM([f"```python\n{lines}\n```", "```python\nui.message(str(len(self.name.split())))\n```"])
	source = codeplan.write(llm, task, "Make an overlay class for toggle buttons in Word: when one gets the focus, say pressed or "
		"not pressed, and when I press NVDA+shift+T, say how many words its name has.", HERE, "", params, CODER, VISION)
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	bold = standin.overlaid(plugin, standin.control("Bold", "TOGGLEBUTTON", "winword", states=["PRESSED"]), fake)
	assert standin.objectEvent(bold, "gainFocus", fake) == 1 and fake.said == ["pressed"], (fake.said, source)
	# A check of the kind of control that the piece does not ask for is taken off by plain code where it only wraps the
	# lines: Qwen2.5 Coder 1.5B kept one around "say whether the focused control is expanded or collapsed" and "say
	# whether the focused control is checked" five times each though it was sent back, and both were then written as one
	# piece, which failed. What was inside the check stays; what was said for another kind goes.
	wrapped = ("obj = api.getFocusObject()\nif obj.role == controlTypes.Role.LISTITEM:\n    if controlTypes.State.EXPANDED in "
		"obj.states:\n        ui.message('expanded')\n    else:\n        ui.message('collapsed')\nelse:\n    ui.message('not a list item')")
	codeplan.name(thunderbird)
	unwrapped = codeplan.unaskedKind(thunderbird[0], wrapped)
	assert "role" not in unwrapped and "not a list item" not in unwrapped and "'expanded'" in unwrapped, unwrapped
	assert codeplan.problems(thunderbird[0], unwrapped) == [], codeplan.problems(thunderbird[0], unwrapped)
	joined = "obj = api.getFocusObject()\nif obj.role == controlTypes.Role.CHECKBOX and controlTypes.State.CHECKED in obj.states:\n    ui.message('checked')\nelse:\n    ui.message('not checked')"
	assert codeplan.unaskedKind(timer, joined) == ("obj = api.getFocusObject()\nif controlTypes.State.CHECKED in obj.states:\n"
		"    ui.message('checked')\nelse:\n    ui.message('not checked')"), codeplan.unaskedKind(timer, joined)
	# A piece that names a kind keeps its check, and so do a check written the other way round and one inside other lines.
	slider = codeplan.read("say the value of the focused slider when I press nvda+shift+v")[0][0]
	codeplan.name([slider])
	sliderLines = "obj = api.getFocusObject()\nif obj.role == controlTypes.Role.SLIDER:\n    ui.message(obj.value)"
	assert codeplan.unaskedKind(slider, sliderLines) == sliderLines
	other = "obj = api.getFocusObject()\nif obj.role != controlTypes.Role.LISTITEM:\n    return\nui.message('x')"
	assert codeplan.unaskedKind(thunderbird[0], other) == other
	task = taskModule.Task("write an add-on")
	llm = FakeLLM([f"```python\n{wrapped}\n```", "```python\nui.message(obj.name + ' ' + str(obj.positionInfo.get('indexInGroup')))\n```"])
	source = codeplan.write(llm, task, "Make an app module for Thunderbird: when I press NVDA+shift+E, say whether the focused "
		"control is expanded or collapsed, and when a list item gets selected, say its name and its position in the list.",
		HERE, "", params, CODER, VISION)
	assert len([call for call in llm.calls if call[0] == CODER]) == 2, llm.calls
	fake = standin.Fake(focus=standin.control("Inbox", "TREEVIEWITEM", "thunderbird", states=["COLLAPSED"]))
	plugin = standin.load(source, fake)
	assert standin.press(plugin, source, "NVDA+shift+e", fake) and fake.said == ["collapsed"], (fake.said, source)
	# A field of the add-on's own settings holds text, and tones.beep takes numbers (tones.py of NVDA 2026.3.1: hz: float,
	# length: int): all three passed the field "pitch" as it is. Plain code makes a number of it where it is given to a beep,
	# also through a name it was put into; a number already made stays.
	beeper = codeplan.read("Add a settings panel called \"Beeper\" with a field for a pitch and a check box that turns button "
		"beeps on and off. When a button gets the focus, beep at that pitch.")[0]
	codeplan.name(beeper)
	event = beeper[0]
	assert codeplan.fieldNumbers(event, "tones.beep(config.conf['vcAddon_beeper']['pitch'], 100)") == (
		"tones.beep(float(config.conf['vcAddon_beeper']['pitch']), 100)"), codeplan.fieldNumbers(event,
		"tones.beep(config.conf['vcAddon_beeper']['pitch'], 100)")
	assert codeplan.fieldNumbers(event, "pitch = config.conf[\"vcAddon_beeper\"][\"pitch\"]\ntones.beep(pitch, 100)") == (
		"pitch = config.conf[\"vcAddon_beeper\"][\"pitch\"]\ntones.beep(float(pitch), 100)")
	for kept in ("tones.beep(int(config.conf['vcAddon_beeper']['pitch']), 100)", "tones.beep(880, 100)",
			"ui.message(config.conf['vcAddon_beeper']['pitch'])"):
		assert codeplan.fieldNumbers(event, kept) == kept, kept
	task = taskModule.Task("write an add-on")
	llm = FakeLLM(["```python\ntones.beep(config.conf['vcAddon_beeper']['pitch'], 100)\n```"])
	source = codeplan.write(llm, task, "Add a settings panel called \"Beeper\" with a field for a pitch and a check box that "
		"turns button beeps on and off. When a button gets the focus, beep at that pitch.", HERE, "", params, CODER, VISION)
	fake = standin.Fake()
	plugin = standin.load(source, fake)
	panel = fake.categories[0]()
	next(control for control in panel.controls if control.value == "").SetValue("600")
	panel.onSave()
	assert standin.event(plugin, "gainFocus", standin.control("OK", "BUTTON"), fake) == 1 and fake.beeps == [600], (
		fake.beeps, source)
	# Modules imported on one line, as the 9B wrote "import api, controlTypes" inside a menu item's lines: taken out of the
	# lines like a module imported alone; the frame imports them.
	assert codeplan.bodyOf("```python\nimport api, controlTypes\nfocus = api.getFocusObject()\nui.message(focus.name)\n```") == (
		"focus = api.getFocusObject()\nui.message(focus.name)", {"api", "controlTypes"})
	# A class's program is the frame's too: the 9B, reviewing the 4B's key of the class of toggle buttons in Word, said "The
	# code lacks any check to ensure the script runs only when the specific toggle button in winword has focus", and the
	# 4B then compared the window's name with "winword", and the key said nothing.
	codeplan.name(toggle)
	assert codeplan.frameDoes(toggle[1], "The code lacks any check to ensure the script runs only when the specific toggle "
		"button in winword has focus.")
	assert not codeplan.frameDoes(toggle[1], "It does not count the words of the name, only its letters.")
	# Found on the second run of the fourth set, with the corrections above: the 9B, reviewing, said the 4B's key "fails to
	# check if the toggle button has focus", though a class's key runs only while its control has the focus, and the 4B
	# then wrote self.hasFocus(), which NVDA keeps as a fact, true or false, not a function (NVDAObjects/__init__.py of NVDA
	# 2026.3.1, _get_hasFocus): "'bool' object is not callable", and the key said nothing.
	assert codeplan.frameDoes(toggle[1], "The code fails to check if the toggle button has focus before executing the script, "
		"violating the specific condition required for the gesture to trigger.")
	assert not codeplan.frameDoes(toggle[1], "The code fails to count the words; it counts the letters.")
	for wrote, right in (("if not self.hasFocus():\n    return", "if not self.hasFocus:\n    return"),
			("n = obj.childCount()", "n = obj.childCount"), ("if obj.isFocusable():", "if obj.isFocusable:")):
		assert microaddons.fixNames(wrote) == right, (wrote, microaddons.fixNames(wrote))
	assert microaddons.fixNames("def hasFocus(self):\n\treturn True\nx = self.hasFocus()") == (
		"def hasFocus(self):\n\treturn True\nx = self.hasFocus()")

	# --- The work sheet of a request ---
	stale = os.path.join(folder, "request-old.md")
	open(stale, "w").write("left over")
	keep = os.path.join(folder, "notes.md")
	open(keep, "w").write("not a work sheet")
	assert worksheet.clean(folder) == 1 and not os.path.exists(stale) and os.path.exists(keep)
	os.remove(keep)
	steps = [
		Step("Finding the setting", "find_setting", "speak faster", "speak faster", recipe="change_setting"),
		Step("Changing it", "set_setting", "speak faster", "speak faster", recipe="change_setting"),
		Step("Typing", "type_text", "type hello", "type hello", recipe="type_text"),
		Step("Pressing it", "click_item", "click it", "click it", recipe="click"),
		Step("Planned by a model", "press_keys", "x", "do something", recipe=None),
		planner.answerStep(),
	]
	steps[0].status, steps[0].result = taskModule.STEP_DONE, "rate: 50"
	steps[1].status, steps[1].result = taskModule.STEP_DONE, "The rate is now 60."
	steps[2].status, steps[2].result = taskModule.STEP_DONE, "Typed."
	sheet = worksheet.Sheet(folder, "speak faster, type hello and click it")
	sheet.plan(steps, ["change_setting", "type_text", "click"])
	# A step is given what its own part found; one that speaks of "it", and one a model planned, are given all.
	assert sheet.feed(steps, 1) == "1. Finding the setting: rate: 50"
	assert sheet.feed(steps, 2) == "Nothing yet."
	assert "1. Finding the setting" in sheet.feed(steps, 3) and "3. Typing" in sheet.feed(steps, 3)
	assert "2. Changing it" in sheet.feed(steps, 4)
	text = open(sheet.path, encoding="utf-8").read()
	assert "## Plan" in text and "1. [x] Finding the setting (find_setting): done." in text and "Step 2 was given: step 1." in text, text
	assert "deleted" in text and "Request: \"speak faster, type hello and click it\"" in text
	sheet.close()
	assert os.listdir(folder) == []
	# Without a folder the sheet is kept in memory, and writes nothing.
	sheet = worksheet.Sheet(None, "x")
	sheet.section("A", "b")
	assert "## A" in sheet.text() and sheet.path is None
	sheet.close()
finally:
	shutil.rmtree(folder, ignore_errors=True)
print("OK")
